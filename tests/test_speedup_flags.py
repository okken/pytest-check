import pytest


def test_baseline(pytester):
    pytester.copy_example("examples/test_example_multiple_failures.py")
    result = pytester.runpytest("--check-max-tb=10")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: * 7 == 100",
            "*test_multiple_failures() -> check.equal(i, 100)",
            "*FAILURE: * 8 == 100",
            "*test_multiple_failures() -> check.equal(i, 100)",
            "*FAILURE: * 9 == 100",
            "*test_multiple_failures() -> check.equal(i, 100)",
            "Failed Checks: 10",
        ],
    )


def test_no_tb(pytester):
    pytester.copy_example("examples/test_example_multiple_failures.py")
    result = pytester.runpytest("--check-max-tb=0")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: * 7 == 100",
            "*FAILURE: * 8 == 100",
            "*FAILURE: * 9 == 100",
            "Failed Checks: 10",
        ],
    )
    result.stdout.no_fnmatch_line("*test_multiple_failures() -> check.equal(i, 100)")


def test_max_report(pytester):
    pytester.copy_example("examples/test_example_multiple_failures.py")
    result = pytester.runpytest("--check-max-report=5")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: * 1 == 100",
            "*FAILURE: * 2 == 100",
            "*FAILURE: * 3 == 100",
            "*FAILURE: * 4 == 100",
            "*FAILURE: * 5 == 100",
            "Failed Checks: 10",
        ],
    )
    result.stdout.no_fnmatch_line("*FAILURE: * 6 == 100")


def test_max_report_zero(pytester):
    pytester.makepyfile(
        """
        from pytest_check import check

        def test_cli_failure():
            check.equal(1, 2)

        def test_cli_xfail():
            check.equal(1, 2, xfail="known issue")

        def test_programmatic_failure():
            check.set_max_report(0)
            check.equal(1, 2)

        def test_programmatic_xfail():
            check.set_max_report(0)
            check.equal(1, 2, xfail="known issue")
        """
    )
    for selector, args in [
        ("cli", ["--check-max-report=0"]),
        ("programmatic", []),
    ]:
        result = pytester.runpytest(*args, "-k", selector, "-rx")
        result.assert_outcomes(failed=1, xfailed=1)
        result.stdout.fnmatch_lines(["Failed Checks: 1", "*known issue*"])
        assert "FAILURE:" not in str(result.stdout)


def test_max_fail(pytester):
    pytester.copy_example("examples/test_example_multiple_failures.py")
    result = pytester.runpytest("--check-max-fail=5")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: * 1 == 100",
            "*FAILURE: * 2 == 100",
            "*FAILURE: * 3 == 100",
            "*FAILURE: * 4 == 100",
            "*FAILURE: * 5 == 100",
            "Failed Checks: 5",
            "*AssertionError: pytest-check max fail of 5 reached",
        ],
    )
    result.stdout.no_fnmatch_line("*FAILURE: * 6 == 100")


def test_max_tb(pytester):
    pytester.copy_example("examples/test_example_multiple_failures.py")
    result = pytester.runpytest("--check-max-tb=2", "--show-capture=no")
    result.assert_outcomes(failed=1)
    num_tb = str(result.stdout).count("test_multiple_failures() -> check.equal(i, 100)")
    assert num_tb == 2


@pytest.mark.parametrize("args", [["--check-max-fail=1"], ["-x"]])
def test_stopping_inside_wrappers_does_not_add_a_failure(pytester, args):
    # https://github.com/okken/pytest-check/issues/238
    path = pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def fail_once():
            check.equal(1, 2)
            print("NOT STOPPED")

        @check.check_func
        def decorated():
            fail_once()

        def use_context():
            with check:
                fail_once()

        def use_context_with_message():
            with check("message"):
                fail_once()

        def use_raises():
            with check.raises(ValueError):
                fail_once()

        def use_raises_expecting_assertion_error():
            with check.raises(AssertionError):
                fail_once()

        def use_raises_callable():
            check.raises(AssertionError, fail_once)

        def use_nested():
            with check:
                decorated()

        @pytest.mark.parametrize(
            "func",
            [
                fail_once,
                decorated,
                use_context,
                use_context_with_message,
                use_raises,
                use_raises_expecting_assertion_error,
                use_raises_callable,
                use_nested,
            ],
        )
        def test_wrapper(func):
            func()
            print("NOT STOPPED")
        """
    )
    names = [
        "fail_once",
        "decorated",
        "use_context",
        "use_context_with_message",
        "use_raises",
        "use_raises_expecting_assertion_error",
        "use_raises_callable",
        "use_nested",
    ]
    for name in names:  # one at a time, since -x ends the session
        result = pytester.runpytest(*args, f"{path.name}::test_wrapper[{name}]")
        result.assert_outcomes(failed=1)
        result.stdout.fnmatch_lines(["*FAILURE: *check 1 == 2*", "Failed Checks: 1"])
        result.stdout.no_fnmatch_line("*NOT STOPPED")
        result.stdout.no_fnmatch_line("*max fail of 2 reached*")


def test_max_fail_counts_failures_before_the_wrapper(pytester):
    # https://github.com/okken/pytest-check/issues/238
    pytester.makepyfile(
        """
        from pytest_check import check

        def test_two_failures():
            check.equal(1, 2)
            with check:
                check.equal(3, 4)
                check.equal(5, 6)
        """
    )
    result = pytester.runpytest("--check-max-fail=2")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["Failed Checks: 2", "*AssertionError: pytest-check max fail of 2 reached"]
    )
