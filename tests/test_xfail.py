
def test_xfail(pytester):
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest("test_example_xfail.py::test_xfail")
    result.assert_outcomes(xfailed=1)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_xfail_strict(pytester):
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest("test_example_xfail.py::test_xfail_strict")
    result.assert_outcomes(xfailed=1)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_xpass(pytester):
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest("test_example_xfail.py::test_xfail_pass")
    result.assert_outcomes(xpassed=1)
    result.stdout.fnmatch_lines(["* 1 xpassed *"])


def test_xpass_strict(pytester):
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest("test_example_xfail.py::test_xfail_pass_strict")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["* 1 failed *"])


def test_xfail_runxfail(pytester):
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest("--runxfail", "test_example_xfail.py")
    result.assert_outcomes(passed=2, failed=9)
    result.stdout.fnmatch_lines(["* 9 failed, 2 passed *"])


def test_xfail_raises_should_fail_check(pytester):
    """Test that xfail with raises should fail when wrong exception type in check"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_raises_should_fail_check"
    )
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["* 1 failed *"])


def test_xfail_raises_check_multiple_unmatched_marks(pytester):
    """Test that xfail with multiple unmatched raises should fail"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_raises_check_multiple_unmatched_marks"
    )
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["* 1 failed *"])


def test_xfail_raises_should_fail_check_tuple_single_value(pytester):
    """Test that xfail with tuple of single unmatched exception should fail"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_raises_should_fail_check_tuple_single_value"
    )
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["* 1 failed *"])


def test_xfail_no_raises_with_check(pytester):
    """Test backward compatibility: xfail without raises should still work with checks"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_no_raises_with_check"
    )
    result.assert_outcomes(xfailed=1)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_xfail_raises_assertion_error_matches(pytester):
    """Test that xfail works when the expected exception matches"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_raises_assertion_error_matches"
    )
    result.assert_outcomes(xfailed=1)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_xfail_raises_tuple_matches(pytester):
    """Test that xfail works when one exception in tuple matches"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_raises_tuple_matches"
    )
    result.assert_outcomes(xfailed=1)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])


def test_xfail_raises_multiple_marks_one_matches(pytester):
    """Test that xfail works when one of multiple marks matches"""
    pytester.copy_example("examples/test_example_xfail.py")
    result = pytester.runpytest(
        "test_example_xfail.py::test_xfail_raises_multiple_marks_one_matches"
    )
    result.assert_outcomes(xfailed=1)
    result.stdout.fnmatch_lines(["* 1 xfailed *"])

def test_xfail_mypy(pytester):
    pytester.copy_example("examples/test_example_mypy_fail.py")
    result = pytester.runpytest("test_example_mypy_fail.py")
    result.assert_outcomes(xfailed=5)
    result.stdout.fnmatch_lines(["* 5 xfailed *"])

def test_xfail_raises_uses_exception_types(pytester):
    pytester.makepyfile("""
        from threading import Thread
        import pytest
        from pytest_check import check

        @pytest.mark.xfail(raises=ValueError)
        def test_message():
            with check:
                raise TypeError("expected ValueError")

        @pytest.mark.xfail(raises=AssertionError)
        def test_other_exception():
            with check:
                raise TypeError("wrong type")

        @pytest.mark.xfail(raises=KeyError)
        def test_hard_exception():
            check.equal(1, 2)
            raise KeyError("missing")

        class Unhashable(type):
            __hash__ = None

        class CustomError(ValueError, metaclass=Unhashable):
            pass

        @pytest.mark.xfail(raises=(ValueError, KeyError))
        def test_subclass():
            with check("bad data"):
                raise CustomError("invalid input")

        @pytest.mark.xfail(raises=ValueError)
        def test_worker():
            def worker():
                with check:
                    raise ValueError("invalid input")
            thread = Thread(target=worker)
            thread.start()
            thread.join()

        @pytest.mark.xfail(raises=AssertionError)
        def test_helper():
            check.equal(1, 2)
    """)
    for args in ((), ("--check-max-tb=0",)):
        result = pytester.runpytest("-v", *args)
        result.assert_outcomes(failed=2, xfailed=4)
        result.stdout.fnmatch_lines([
            "*::test_message FAILED*",
            "*::test_other_exception FAILED*",
            "*::test_hard_exception XFAIL*",
            "*::test_subclass XFAIL*",
            "*::test_worker XFAIL*",
            "*::test_helper XFAIL*",
        ])


def test_check_raises_preserves_falsey_exception_type(pytester):
    pytester.makepyfile("""
        import pytest
        from pytest_check import check

        class EmptyRegistry(type):
            def __len__(cls):
                return 0

        class LookupFailed(Exception, metaclass=EmptyRegistry):
            pass

        @pytest.mark.xfail(raises=LookupFailed)
        def test_match():
            with check.raises(ValueError):
                raise LookupFailed("no result")

        @pytest.mark.xfail(raises=AssertionError)
        def test_mismatch():
            with check.raises(ValueError):
                raise LookupFailed("no result")

        @pytest.mark.xfail(raises=AssertionError)
        def test_missing():
            with check.raises(ValueError):
                pass
    """)
    result = pytester.runpytest("-v", "--check-max-tb=0")
    result.assert_outcomes(failed=1, xfailed=2)
    result.stdout.fnmatch_lines([
        "*::test_match XFAIL*",
        "*::test_mismatch FAILED*",
        "*::test_missing XFAIL*",
    ])


def test_xfail_raises_ignores_statically_inactive_marks(pytester):
    pytester.makepyfile("""
        import pytest
        from pytest_check import check

        @pytest.mark.xfail
        @pytest.mark.xfail(False, reason="inactive", raises=ValueError)
        def test_unrestricted():
            check.equal(1, 2)

        @pytest.mark.xfail(raises=ValueError)
        @pytest.mark.xfail(condition=False, reason="inactive", raises=AssertionError)
        def test_mismatch():
            check.equal(1, 2)

        @pytest.mark.xfail(raises=ValueError)
        @pytest.mark.xfail(False, False, reason="inactive", raises=AssertionError)
        def test_multiple_false():
            check.equal(1, 2)

        @pytest.mark.xfail(raises=ValueError)
        @pytest.mark.xfail(False, True, reason="active", raises=AssertionError)
        def test_one_true():
            check.equal(1, 2)
    """)
    result = pytester.runpytest("-v")
    result.assert_outcomes(failed=2, xfailed=2)
    result.stdout.fnmatch_lines([
        "*::test_unrestricted XFAIL*",
        "*::test_mismatch FAILED*",
        "*::test_multiple_false FAILED*",
        "*::test_one_true XFAIL*",
    ])
