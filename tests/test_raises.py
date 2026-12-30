import pytest
from packaging import version

from pytest_check import raises


class BaseTestException(Exception):
    pass


class _TestException(BaseTestException):
    pass


class AnotherTestException(BaseTestException):
    pass


BASE_IMPORTS_AND_EXCEPTIONS = """
from pytest_check import raises

class BaseTestException(Exception):
    pass


class _TestException(BaseTestException):
    pass


class AnotherTestException(BaseTestException):
    pass
"""


def test_raises():
    with raises(_TestException):
        raise _TestException


@pytest.mark.parametrize("expected", [int, (ValueError, int), (ValueError, "not a type")])
def test_raises_rejects_non_exception_types(expected):
    with pytest.raises(TypeError, match="expected_exception must contain only exception classes"):
        raises(expected)


def test_raises_with_assertion_error():
    with raises(AssertionError):
        assert 0


@pytest.mark.parametrize('callable_form', [False, True])
def test_raises_with_exception_iterator(testdir, callable_form):
    testdir.makepyfile(
        """
        from pytest_check import raises

        def raise_error():
            raise ValueError('expected')

        def test_expected():
            expected = iter([TypeError, ValueError])
            if CALLABLE_FORM:
                raises(expected, raise_error)
            else:
                with raises(expected):
                    raise_error()

        def test_unexpected():
            with raises(iter([TypeError])):
                raise_error()
        """.replace('CALLABLE_FORM', repr(callable_form))
    )
    result = testdir.runpytest()
    result.assert_outcomes(passed=1, failed=1)


def test_raises_with_multiple_errors(testdir):
    with raises((_TestException, AnotherTestException)):
        raise _TestException

    with raises((_TestException, AnotherTestException)):
        raise AnotherTestException

    testdir.makepyfile(
        BASE_IMPORTS_AND_EXCEPTIONS
        + """
def test_failures():
  with raises((_TestException, AnotherTestException)):
      raise AssertionError
""",
    )

    result = testdir.runpytest()
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.re_match_lines(
        [
            "FAILURE: ",
            # Python < 3.10 reports error at `raise` but 3.10 reports at `with`
            r".*raise AssertionError.*"
            r"|.*with raises\(\(_TestException, AnotherTestException\)\):.*",
        ],
        consecutive=True,
    )


def test_raises_with_parents_and_children(testdir):
    with raises(BaseTestException):
        raise _TestException

    with raises((BaseTestException, _TestException)):
        raise BaseTestException

    with raises((BaseTestException, _TestException)):
        raise _TestException

    # Children shouldn't catch their parents, only vice versa.
    testdir.makepyfile(
        BASE_IMPORTS_AND_EXCEPTIONS
        + """
def test_failures():
    with raises((_TestException, AnotherTestException)):
        raise BaseTestException
""",
    )

    result = testdir.runpytest()
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.re_match_lines(
        [
            "FAILURE: ",
            # Python < 3.10 reports error at `raise` but 3.10 reports at `with`
            r".*raise BaseTestException.*"
            r"|.*with raises\(\(_TestException, AnotherTestException\)\):.*",
        ],
        consecutive=True,
    )


@pytest.mark.parametrize(
    "run_flags,match_lines",
    [
        ("--exitfirst", ["test_raises_stop_on_fail.py:19: ValueError"]),
        ("", ["*Failed Checks: 2*"]),
    ],
)
def test_raises_stop_on_fail(run_flags, match_lines, testdir):
    """
    Test multiple failures with and without `--exitfirst`

    With `--exitfirst`, first error is the only one reported, and without,
    multiple errors are accumulated.
    """
    # test_failures below includes one passed check, two checked failures, and
    # a final passed check.  `--exitfirst` should result in only the first
    # error reported, and subsequent errors and successes are ignored.  Without
    # that flag, two failures should be counted and reported, and the last
    # success should be executed.
    testdir.makepyfile(
        BASE_IMPORTS_AND_EXCEPTIONS
        + """
def test_failures():
    with raises(BaseTestException):
        raise BaseTestException

    with raises(BaseTestException):
        raise ValueError

    with raises(BaseTestException):
        raise ValueError

    with raises(BaseTestException):
        raise BaseTestException
    """,
    )

    result = testdir.runpytest(run_flags)
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(match_lines)


def test_can_mix_assertions_and_checks(pytester):
    """
    You can mix checks and asserts, but a failing assert stops test execution.
    """
    pytester.copy_example("examples/test_example_mix_checks_and_assertions.py")
    result = pytester.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE:*",
            "*Failed Checks: 1*",
            "*assert 1 == 2*",
        ],
    )


def test_msg_kwarg_with_raises_context_manager(testdir):
    testdir.makepyfile(
        """
        from pytest_check import raises

        def raise_value_error():
            raise ValueError

        def test():
            with raises(AssertionError, msg="hello, world!"):
                raise_value_error()
    """,
    )

    result = testdir.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["FAILURE: hello, world!"])


def test_raises_function(testdir):
    def raise_error():
        raise _TestException

    # Single exception
    raises(_TestException, raise_error)

    # Multiple exceptions
    raises((_TestException, AnotherTestException), raise_error)

    def assert_foo_equals_bar(foo, bar=None):
        assert foo == bar

    # Test args and kwargs are passed to callable
    raises(AssertionError, assert_foo_equals_bar, 1, bar=2)

    # Kwarg `msg` is special and can be found in failure output.
    testdir.makepyfile(
        """
        from pytest_check import raises

        def raise_value_error():
            raise ValueError

        def test():
            raises(AssertionError, raise_value_error, msg="hello, world!")
    """,
    )

    result = testdir.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["FAILURE: hello, world!"])


def test_raises_context_manager_with_xfail(testdir):
    testdir.makepyfile(
        """
        from pytest_check import raises

        def test():
            with raises(AssertionError, xfail="known issue"):
                raise ValueError
    """,
    )

    result = testdir.runpytest("-rx")
    result.assert_outcomes(xfailed=1, failed=0, passed=0, xpassed=0)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_raises_function_with_xfail(testdir):
    testdir.makepyfile(
        """
        from pytest_check import raises

        def raise_value_error():
            raise ValueError

        def test():
            raises(AssertionError, raise_value_error, xfail="known issue")
    """,
    )

    result = testdir.runpytest("-rx")
    result.assert_outcomes(xfailed=1, failed=0, passed=0, xpassed=0)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_raises_xfail_pass_does_not_xpass(testdir):
    testdir.makepyfile(
        """
        from pytest_check import raises

        def raise_value_error():
            raise ValueError

        def test_context_manager():
            with raises(ValueError, xfail="known issue"):
                raise_value_error()

        def test_function_call():
            raises(ValueError, raise_value_error, xfail="known issue")
    """,
    )

    result = testdir.runpytest()
    result.assert_outcomes(passed=2, failed=0, xfailed=0, xpassed=0)


def test_raises_with_exception_value():
    with raises(_TestException) as e:
        raise _TestException("This is a _TestException")
    assert str(e.value) == "This is a _TestException"


def test_raises_with_empty_exception_value():
    with raises(_TestException) as e:
        raise _TestException
    assert str(e.value) == ""


def test_raises_with_none_exception_value(testdir):
    testdir.makepyfile(
        """
        from pytest_check import raises

        def test():
            with raises(AssertionError) as e:
                x = 1
                assert x == 1
            
            assert str(e.value) == "None"
    """,
    )

    result = testdir.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["FAILURE: Expected AssertionError, got no exception"])
    result.stdout.no_fnmatch_line("*assert str(e.value) == 'None'*")
    result.stdout.no_fnmatch_line("*AssertionError: assert 'None'*")


def test_raises_custom_msg(run_example_test):
    result = run_example_test("test_example_raises.py", "test_raises_msg_fail", "-ra")
    result.assert_outcomes(failed=1)
    expected_line = "FAILED test_example_raises.py::test_raises_msg_fail"
    if version.parse(pytest.__version__) >= version.parse("7.3.0"):  # pragma: no branch
        expected_line += " - Custom error message"
    result.stdout.fnmatch_lines([expected_line])


@pytest.mark.parametrize("style", ["context", "callable"])
def test_raises_missing_exception_with_exitfirst(
    pytester: pytest.Pytester, style: str
) -> None:
    # raises() can be used as a context manager or called directly with a
    # callable; -x needs to stop execution the same way for both styles.
    if style == "context":
        pytester.makepyfile(
            """
            from pytest_check import raises

            def test_missing_exception():
                with raises(ValueError):
                    pass
                print("CONTINUED")

            def test_next():
                print("NEXT-TEST")
        """,
        )
    else:
        pytester.makepyfile(
            """
            from pytest_check import raises

            def test_missing_exception():
                raises(ValueError, lambda: None)
                print("CONTINUED")

            def test_next():
                print("NEXT-TEST")
        """,
        )
    result = pytester.runpytest_subprocess("-x", "-s")
    result.assert_outcomes(failed=1)
    assert result.ret == 1
    # -x should abort test_missing_exception right at the failed raises(),
    # so the print after it should never run.
    result.stdout.no_fnmatch_line("*CONTINUED*")
    # -x should also stop the session before test_next ever runs.
    result.stdout.no_fnmatch_line("*NEXT-TEST*")
