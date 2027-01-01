def test_passing_check_helper_functions(pytester):
    pytester.copy_example("examples/test_example_check_func_decorator.py")
    result = pytester.runpytest("-k", "test_pass")
    result.assert_outcomes(passed=2)


def test_failing_check_helper_functions(pytester):
    pytester.copy_example("examples/test_example_check_func_decorator.py")
    result = pytester.runpytest("-s", "-k", "test_all_four")
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.fnmatch_lines(
        [
            "*should_be_True=True*",
            "*should_be_False=False*",
            "*FAILURE: assert 1 == 4*",
            "*FAILURE: assert 2 == 4*",
            "*FAILURE: assert 3 == 4*",
            "*Failed Checks: 3*",
        ],
    )


def test_async_check_helper_functions(pytester):
    pytester.makepyfile(
        """
        import asyncio
        import inspect

        import pytest

        from pytest_check import check, check_func

        @check_func
        async def is_four(actual, *, expected=4):
            await asyncio.sleep(0)
            assert actual == expected, "async check mismatch"

        @check.check_func
        async def raises_value_error():
            raise ValueError("async error")

        def test_helpers():
            assert inspect.iscoroutinefunction(is_four)
            assert asyncio.run(is_four(5, expected=5)) is True
            assert asyncio.run(is_four(3)) is False

        def test_exception():
            with pytest.raises(ValueError, match="async error"):
                asyncio.run(raises_value_error())
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(passed=1, failed=1)
    result.stdout.fnmatch_lines(["*FAILURE: *async check mismatch*", "*Failed Checks: 1*"])


def test_async_callable_instance(pytester):
    pytester.makepyfile(
        """
        import asyncio
        from pytest_check import check_func

        class Matches:
            def __init__(self, expected):
                self.expected = expected

            async def __call__(self, actual):
                await asyncio.sleep(0)
                assert actual == self.expected, "wrong value"

        def test_matches():
            matches = check_func(Matches(4))
            assert asyncio.run(matches(4)) is True
            assert asyncio.run(matches(3)) is False
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*FAILURE: *wrong value*", "*Failed Checks: 1*"])


def test_async_check_helper_respects_the_check_failure_limit(pytester):
    pytester.makepyfile(
        """
        import asyncio
        from pytest_check import check, check_func

        @check_func
        async def helper():
            check.equal(1, 2, "stop at this check")
            raise RuntimeError("should not continue in the helper")

        def test_helper():
            asyncio.run(helper())
            raise RuntimeError("should not continue in the test")
        """
    )
    result = pytester.runpytest("--check-max-fail=1")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*stop at this check*", "*Failed Checks: 1*"])
    assert "RuntimeError: should not continue" not in result.stdout.str()
