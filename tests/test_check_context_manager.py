from typing import Callable

from pytest_check.context_manager import CheckContextManager


def test_context_manager_passes_when_assertions_pass(
    run_example_test: Callable,
) -> None:
    result = run_example_test("test_example_context_manager_pass.py")
    result.assert_outcomes(passed=2)
    # Verify no failures were reported
    result.stdout.no_fnmatch_line("*FAILURE*")
    result.stdout.no_fnmatch_line("*Failed Checks*")


def test_context_manager_collects_multiple_failures(run_example_test: Callable) -> None:
    result = run_example_test(
        "test_example_context_manager_fail.py", "test_3_failed_checks"
    )
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: assert 1 == 0*",
            "*FAILURE: assert 1 > 2*",
            "*FAILURE: assert 5 < 4*",
            "*Failed Checks: 3*",
        ],
    )
    # Verify that all three failures were reported
    failure_count = str(result.stdout).count("FAILURE:")
    assert (
        failure_count >= 3
    ), f"Expected at least 3 failures, but found {failure_count}"


def test_context_manager_shows_custom_messages_on_failure(
    run_example_test: Callable,
) -> None:
    result = run_example_test("test_example_context_manager_fail.py", "test_messages")
    result.assert_outcomes(failed=1, passed=0)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: assert 1 == 0, first fail*",
            "*FAILURE: assert 1 > 2, second fail*",
            "*FAILURE: assert 5 < 4, third fail*",
            "*Failed Checks: 3*",
        ],
    )
    # Verify that all custom messages were included
    assert "first fail" in str(result.stdout)
    assert "second fail" in str(result.stdout)
    assert "third fail" in str(result.stdout)


def test_nested_context_messages_remain_separate(run_example_test: Callable) -> None:
    result = run_example_test("test_example_context_manager_messages.py", "nested_messages")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["*FAILURE: inner failure, inner message*", "*FAILURE: outer failure, outer message*"]
    )


def test_saved_context_messages_remain_separate(run_example_test: Callable) -> None:
    result = run_example_test("test_example_context_manager_messages.py", "saved_messages")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["*FAILURE: first failure, first message*", "*FAILURE: second failure, second message*"]
    )


def test_thread_context_messages_remain_separate(run_example_test: Callable) -> None:
    result = run_example_test("test_example_context_manager_messages.py", "thread_messages")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["*FAILURE: first failure, first message*", "*FAILURE: second failure, second message*"]
    )


def test_configured_context_keeps_bound_helpers(run_example_test: Callable) -> None:
    result = run_example_test("test_example_context_manager_messages.py", "bound_helpers")
    result.assert_outcomes(passed=1)


def test_configured_context_keeps_attributes_and_leaves_original_alone():
    original = CheckContextManager()
    setattr(original, "helper", len)
    configured = original("message")
    assert configured is not original
    assert configured.msg == "message"
    assert original.msg is None
    assert getattr(configured, "helper") is len
    setattr(configured, "extra", 1)
    assert not hasattr(original, "extra")


def test_tracebacks_are_only_formatted_if_shown(pytester):
    # Formatting a traceback is slow, and adds up with thousands of failures.
    pytester.makepyfile(
        """
        import traceback
        from pytest_check import check

        def test_many(monkeypatch):
            formatted = []
            original = traceback.format_exception

            def spy(*args, **kwargs):
                formatted.append(args)
                return original(*args, **kwargs)

            monkeypatch.setattr(traceback, "format_exception", spy)
            for i in range(10):
                with check:
                    assert i == -1
            monkeypatch.undo()
            print("formatted:", len(formatted))
        """
    )
    result = pytester.runpytest("--check-max-tb=2", "--check-max-tb-line=5")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*Failed Checks: 10*", "formatted: 5"])
