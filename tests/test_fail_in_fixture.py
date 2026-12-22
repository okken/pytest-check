def test_setup_failure(pytester):
    pytester.copy_example("examples/test_example_fail_in_fixture.py")
    result = pytester.runpytest("-k", "test_setup_failure")
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(["* check.equal(1, 2)*"])


def test_teardown_failure(pytester):
    pytester.copy_example("examples/test_example_fail_in_fixture.py")
    result = pytester.runpytest("-k", "test_teardown_failure")
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(["* check.equal(1, 2)*"])


def test_first_fixture_respects_max_fail(pytester):
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        @pytest.fixture
        def setup_checks():
            check.equal(1, 2)
            check.equal(3, 4)

        def test_example(setup_checks):
            pass
        """
    )
    result = pytester.runpytest_subprocess("--check-max-fail=1")
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(["*Failed Checks: 1*", "*max fail of 1 reached*"])
