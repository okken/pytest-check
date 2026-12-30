"""Failures from exceptions with no message still say what happened.

https://github.com/okken/pytest-check/issues/240
"""

import pytest

from tests.markers import require_pytest_7_3


@pytest.mark.parametrize(
    "body, expected",
    [
        ("with check.raises(ValueError): stop()", "Expected ValueError, got StopIteration"),
        ("check.raises(ValueError, stop)", "Expected ValueError, got StopIteration"),
        (
            "check.raises((ValueError, KeyError), stop)",
            "Expected ValueError or KeyError, got StopIteration",
        ),
        ("check.raises(ValueError, int)", "Expected ValueError, got no exception"),
        ("check.raises(ValueError, stop, msg='custom')", "custom"),
        ("check.raises(ValueError, fail, 'unavailable')", "unavailable"),
        ("with check: raise KeyError()", "KeyError"),
        ("with check('custom'): raise KeyError()", "KeyError, custom"),
        ("with check: raise RuntimeError('unavailable')", "unavailable"),
        ("decorated()", "AssertionError"),
    ],
)
def test_failure_message(pytester, body, expected):
    pytester.makepyfile(
        f"""
        from pytest_check import check

        def stop():
            return next(iter([]))

        def fail(message):
            raise RuntimeError(message)

        @check.check_func
        def decorated():
            raise AssertionError

        def test_it():
            {body}
        """
    )
    result = pytester.runpytest("--color=no")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines([f"FAILURE: {expected}", "Failed Checks: 1"])


@require_pytest_7_3
def test_failure_message_is_in_junit_xml(pytester):
    pytester.makepyfile(
        """
        from pytest_check import check

        def test_it():
            check.raises(ValueError, next, iter([]))
        """
    )
    pytester.runpytest("--junitxml=report.xml").assert_outcomes(failed=1)
    report = (pytester.path / "report.xml").read_text()
    assert 'message="Expected ValueError, got StopIteration' in report
