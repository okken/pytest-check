import sys
import os
from contextlib import contextmanager
from functools import wraps
from typing import Any, Generator, TYPE_CHECKING
from packaging import version

import pytest
from pytest import CallInfo, Config, Item, Parser, TestReport
from _pytest.skipping import xfailed_key
from _pytest._code.code import (
    ExceptionChainRepr,
    ExceptionInfo,
    ReprEntry,
    ReprFileLocation,
    ReprTraceback,
)

if TYPE_CHECKING:  # pragma: no cover
    from pluggy import Result

from . import check_log, check_raises, context_manager, pseudo_traceback
from .context_manager import CheckContextManager


class _SubtestsFixture:
    @pytest.fixture
    def subtests(self, subtests: Any) -> Any:
        test = subtests.test

        @wraps(test)
        @contextmanager
        def test_with_check_scope(*args: Any, **kwargs: Any) -> Generator[Any, None, None]:
            with check_log.subtest_scope(), test(*args, **kwargs) as context:
                yield context

        subtests.test = test_with_check_scope
        return subtests


@pytest.hookimpl(trylast=True)
def pytest_runtest_call(item: Item) -> None:
    # if there's not any xfailed checks, return
    xfail_reason = check_log.get_xfailed_failure()
    if xfail_reason is None:
        return

    # if there's already a mark, don't bother
    if item.get_closest_marker("xfail"):
        return

    # now we have an xfailed check and the test is not already
    # marked, so we need to add the mark
    item.add_marker(pytest.mark.xfail(reason=xfail_reason))


@pytest.hookimpl(hookwrapper=True, trylast=True)
def pytest_runtest_makereport(
    item: Item, call: CallInfo[None]
) -> "Generator[None, Result[TestReport], None]":
    outcome: "Result[TestReport]" = yield
    report: TestReport = outcome.get_result()

    num_failures = check_log.get_num_failures()
    failure_types = check_log.get_failure_types() if num_failures else []
    failures = check_log.get_failures()
    check_log.clear_failures()

    if num_failures:
        is_xfailed_raises_matched_or_no_raises = _is_failure_matching_xfail_raises(
            item=item, failure_types=failure_types
        )
        xfailed_value = item._store.get(xfailed_key, None)
        if (
            xfailed_value
            and not item.config.option.runxfail
            and is_xfailed_raises_matched_or_no_raises
        ):
            report.outcome = "skipped"
            report.wasxfail = xfailed_value.reason
        else:
            summary = f"Failed Checks: {num_failures}"
            original_longrepr = report.longrepr
            longrepr = ["\n".join(failures), "-" * 60, summary]

            if report.longrepr:
                longrepr.append("-" * 60)
                longrepr.append(report.longreprtext)
                report.longrepr = "\n".join(longrepr)
            else:
                report.longrepr = "\n".join(longrepr)
            report.outcome = "failed"
            try:
                # pytest rechecks call.excinfo after this hook. An aggregate
                # AssertionError could turn a mismatched exception into an xfail.
                # Leave pytest's own RaisesExc matchers to pytest.
                if (
                    xfailed_value
                    and isinstance(xfailed_value.raises, (type, tuple))
                    and not is_xfailed_raises_matched_or_no_raises
                ):
                    raise _UnmatchedCheck(report.longrepr)
                raise AssertionError(report.longrepr)
            except (AssertionError, _UnmatchedCheck) as e:
                excinfo = ExceptionInfo.from_current()
                if version.parse(pytest.__version__) >= version.parse(
                    "7.3.0"
                ) and not os.getenv("PYTEST_XDIST_WORKER"):
                    # Build a summary report with failure reason
                    # Depends on internals of pytest, which changed in 7.3
                    # Also, doesn't work with xdist
                    #
                    # Example: Before 7.3:
                    #   =========== short test summary info ===========
                    #   FAILED test_example_simple.py::test_fail
                    # Example after 7.3:
                    #   =========== short test summary info ===========
                    #   FAILED test_example_simple.py::test_fail - assert 1 == 2
                    #
                    # Remove only the reporting prefix from the first failure.
                    e_str = (
                        failures[0].split("FAILURE: ", 1)[-1]
                        if failures
                        else summary
                    )
                    reprcrash = ReprFileLocation(item.nodeid, 0, e_str)
                    reprentry = ReprEntry(
                            lines=[],
                            reprfuncargs=None,
                            reprlocals=None,
                            reprfileloc=reprcrash,
                            style="auto"
                    )
                    reprtraceback = ReprTraceback([reprentry], None, "auto")
                    chain_repr = ExceptionChainRepr(
                        [(reprtraceback, reprcrash, str(e))]
                    ) 
                    report.longrepr = chain_repr
                else:  # pragma: no cover
                    # coverage is run on latest pytest
                    # we'll have one test run on an older pytest just to make sure
                    # it works.
                    ...

            if isinstance(original_longrepr, ExceptionChainRepr):
                # Keep pytest's source-aware renderer for a simultaneous
                # assertion/exception instead of flattening it into text.
                checks_crash = original_longrepr.reprcrash
                if isinstance(report.longrepr, ExceptionChainRepr):
                    checks_crash = report.longrepr.reprcrash
                combined = ExceptionChainRepr(
                    [
                        (ReprTraceback([], None, "auto"), checks_crash, "\n".join(longrepr[:3])),
                        *original_longrepr.chain,
                    ]
                )
                combined.reprcrash = checks_crash
                combined.sections.extend(original_longrepr.sections)
                report.longrepr = combined

            if call.excinfo is None or not xfailed_value:
                call.excinfo = excinfo


class _UnmatchedCheck(BaseException):
    """A failed check that did not match any expected exception."""


def _is_failure_matching_xfail_raises(
    item: Item, failure_types: list[type[BaseException]]
) -> bool:
    """Match any failure against any raises restriction, if present."""
    has_raises = False
    for mark in item.iter_markers(name="xfail"):
        conditions = (
            (mark.kwargs["condition"],)
            if "condition" in mark.kwargs
            else mark.args
        )
        # An explicitly disabled mark must not provide a matching exception.
        # Do not re-evaluate dynamic conditions: pytest has already done so,
        # and evaluation may have side effects.
        if conditions and all(condition is False for condition in conditions):
            continue
        raises = mark.kwargs.get("raises")
        if raises is None:
            continue
        has_raises = True
        if isinstance(raises, (type, tuple)) and any(
            issubclass(actual, raises) for actual in failure_types
        ):
            return True
    return not has_raises


def pytest_configure(config: Config) -> None:
    plugin_manager = config.pluginmanager
    if any(
        plugin_manager.has_plugin(name)
        for name in ("subtests", "pytest_subtests", "pytest_subtests.plugin")
    ):
        # Resolve the provider's fixture only when a test asks for subtests.
        plugin_manager.register(_SubtestsFixture(), "pytest_check.subtests")

    # Add some red to the failure output, if stdout can accommodate it.
    isatty = sys.stdout.isatty()
    color = getattr(config.option, "color", None)
    check_log.should_use_color = (isatty and color == "auto") or (color == "yes")

    # If -x or --maxfail=1, then stop on the first failed check
    # Otherwise, let pytest stop on the maxfail-th test function failure
    maxfail = config.getvalue("maxfail")
    stop_on_fail = maxfail == 1

    # TODO: perhaps centralize where we're storing stop_on_fail
    context_manager._stop_on_fail = stop_on_fail
    check_raises._stop_on_fail = stop_on_fail
    check_log._stop_on_fail = stop_on_fail

    # Allow for --tb=no to turn off check's pseudo tbs
    traceback_style = config.getoption("tbstyle", default=None)
    pseudo_traceback._traceback_style = traceback_style
    check_log._showlocals = config.getoption("showlocals", default=None)
    pseudo_traceback._truncate_locals = config.getoption("verbose", default=0) <= 1

    # grab options
    check_log._default_max_fail = config.getoption("--check-max-fail")
    check_log._default_max_report = config.getoption("--check-max-report")
    check_log._default_max_tb = config.getoption("--check-max-tb")
    check_log._default_max_tb_line = config.getoption("--check-max-tb-line")

    # Apply the configured limits before the first fixture runs.
    check_log.clear_failures()


# Allow for tests to grab "check" via fixture:
# def test_a(check):
#    check.equal(a, b)
@pytest.fixture(name="check")
def check_fixture() -> CheckContextManager:
    return context_manager.check


# add some options
def pytest_addoption(parser: Parser) -> None:
    parser.addoption(
        "--check-max-report",
        action="store",
        type=int,
        help="max failures to report",
    )
    parser.addoption(
        "--check-max-fail",
        action="store",
        type=int,
        help="max failures per test",
    )
    parser.addoption(
        "--check-max-tb",
        action="store",
        type=int,
        default=1,
        help="max pseudo-tracebacks per test",
    )
    parser.addoption(
        "--check-max-tb-line",
        action="store",
        type=int,
        default=None,
        help=(
            "max failures per test to show traceback lines for; failures up to "
            "--check-max-tb use full pseudo-tracebacks, then line format is used "
            "until this threshold is reached"
        ),
    )
