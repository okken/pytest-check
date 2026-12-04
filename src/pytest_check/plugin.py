import sys
import os
import re
from typing import Generator, TYPE_CHECKING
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
    failures = check_log.get_failures()
    check_log.clear_failures()

    if num_failures:
        is_xfailed_raises_matched_or_no_raises = _is_failure_matching_xfail_raises(
            item=item, failures=failures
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
                raise AssertionError(report.longrepr)
            except AssertionError as e:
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

            call.excinfo = excinfo


def _is_failure_matching_xfail_raises(item: Item, failures: list[str]) -> bool:
    """
    Check if any check failures match the expected exception type(s) from xfail marks.

    Returns True if:
    - No xfail marks have a 'raises' parameter (backward compatibility)
    - Any xfail mark's 'raises' exception matches any failure

    Returns False if:
    - At least one xfail mark has 'raises' but none match the failures
    """

    has_xfail_with_raises = False

    for mark in item.iter_markers(name="xfail"):
        raises = mark.kwargs.get("raises", None)

        if raises is None:
            continue

        has_xfail_with_raises = True

        if isinstance(raises, tuple):
            for exc in raises:
                if _match_exception(exc_name=exc.__name__, failures=failures):
                    return True

        if isinstance(raises, type) and issubclass(raises, BaseException):
            if _match_exception(exc_name=raises.__name__, failures=failures):
                return True

    if not has_xfail_with_raises:
        return True

    return False


def _match_exception(exc_name: str, failures: list[str]) -> bool:
    # Use word boundary matching to avoid false positives
    # e.g., "AssertionError" won't match "MyCustomAssertionError"
    # Strip ANSI color codes before matching to avoid interference
    ansi_pattern = r"\x1b\[[0-9;]*m"
    pattern = r"\b" + re.escape(exc_name) + r"\b"
    for failure in failures:
        # Remove ANSI color codes before matching
        clean_failure = re.sub(ansi_pattern, "", failure)
        if re.search(pattern=pattern, string=clean_failure):
            return True

    return False


def pytest_configure(config: Config) -> None:
    # IsolatedAsyncioTestCase snapshots the current context when its test case
    # is created during collection. Seed the state before that snapshot.
    check_log.clear_failures()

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
