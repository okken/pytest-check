from typing import Callable

import pytest

from pytest_check import any_failures, check


def test_any_failures_returns_true_when_checks_fail(run_example_test: Callable) -> None:
    result = run_example_test("test_example_any_failures.py", "test_any_failures_false")
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.fnmatch_lines(
        [
            "*check 1 == 2*",
            "*check 1 == 3*",
            "*check 1 == 4*",
            "*Failed Checks: 3",
        ],
    )


def test_any_failures_returns_true_when_single_check_fails(
    run_example_test: Callable,
) -> None:
    result = run_example_test("test_example_any_failures.py", "test_any_failures_true")
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.fnmatch_lines(
        [
            "*check 2 == 3*",
            "*Failed Checks: 1",
        ],
    )


def test_top_level():
    assert not any_failures()


def test_from_imported_check():
    assert not check.any_failures()


def test_from_check_fixture(check):
    assert not check.any_failures()


@pytest.mark.parametrize("set_locally", [False, True])
@pytest.mark.parametrize("in_thread", [False, True])
def test_any_failures_with_reporting_disabled(pytester, set_locally, in_thread):
    configure = "check.set_max_report(0)" if set_locally else "pass"
    pytester.makepyfile(
        f"""
        from threading import Thread

        from pytest_check import any_failures, check

        def fail_check():
            check.equal(1, 2)

        def test_conditional_checks():
            {configure}
            if {in_thread}:
                thread = Thread(target=fail_check)
                thread.start()
                thread.join()
            else:
                fail_check()
            if not any_failures():
                check.equal(2, 3)
            if not check.any_failures():
                check.equal(3, 4)

        def test_no_failures():
            assert not any_failures()
            assert not check.any_failures()
        """
    )
    args = [] if set_locally else ["--check-max-report=0"]
    result = pytester.runpytest(*args)
    result.assert_outcomes(failed=1, passed=1)
    result.stdout.fnmatch_lines(["Failed Checks: 1"])
    result.stdout.no_fnmatch_line("*FAILURE:*")
