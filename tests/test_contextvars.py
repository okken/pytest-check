import sys

import pytest


def test_failure_in_empty_context_is_reported(pytester):
    # https://github.com/okken/pytest-check/issues/239
    pytester.makepyfile(
        """
        from contextvars import Context
        from pytest_check import check

        def test_empty_context():
            assert Context().run(check.equal, 1, 2) is False
            assert check.any_failures()
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*FAILURE: *check 1 == 2*", "*Failed Checks: 1*"])


@pytest.mark.skipif(
    sys.version_info < (3, 11), reason="create_task(context=) is new in 3.11"
)
def test_failure_in_task_with_empty_context_is_reported(pytester):
    # https://github.com/okken/pytest-check/issues/239
    pytester.makepyfile(
        """
        import asyncio
        from contextvars import Context
        from pytest_check import check

        async def worker():
            check.equal(1, 2)

        async def main():
            await asyncio.create_task(worker(), context=Context())

        def test_empty_context():
            asyncio.run(main())
            assert check.any_failures()
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*FAILURE: *check 1 == 2*", "*Failed Checks: 1*"])


def test_thread_gets_the_context_python_gives_it(pytester):
    # https://github.com/okken/pytest-check/issues/235
    # Free-threaded Python 3.14+ inherits the caller's context by default.
    pytester.makepyfile(
        """
        import sys
        from contextvars import ContextVar
        from threading import Thread

        label = ContextVar("label", default="empty")

        def test_default_context():
            label.set("parent")
            values = []
            thread = Thread(target=lambda: values.append(label.get()))
            thread.start()
            thread.join()
            inherits = getattr(sys.flags, "thread_inherit_context", False)
            assert values == ["parent" if inherits else "empty"]
        """
    )
    pytester.runpytest().assert_outcomes(passed=1)


@pytest.mark.skipif(
    sys.version_info < (3, 14), reason="Thread(context=) is new in 3.14"
)
def test_explicit_thread_context_is_kept(pytester):  # pragma: no cover
    # https://github.com/okken/pytest-check/issues/235
    # Coverage runs on 3.13.
    pytester.makepyfile(
        """
        from contextvars import Context, ContextVar
        from threading import Thread
        from pytest_check import check

        label = ContextVar("label", default="empty")

        def run(context):
            values = []

            def target():
                values.append(label.get())
                check.equal(1, 2)

            thread = Thread(target=target, context=context)
            thread.start()
            thread.join()
            return values

        def test_explicit_context():
            label.set("parent")
            custom = Context()
            custom.run(label.set, "custom")
            before = dict(custom)
            assert run(Context()) == ["empty"]
            assert run(custom) == ["custom"]
            assert dict(custom) == before
        """
    )
    result = pytester.runpytest()
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*Failed Checks: 2*"])
    result.stdout.no_fnmatch_line("*AssertionError: assert*")
