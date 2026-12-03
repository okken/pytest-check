"""
When check.raises() is explicitly given a control-flow exception type, it must
catch it like any other exception: the exception object is available, and
no failure is recorded.

These tests run directly (no pytester).
"""

import pytest

from pytest_check import any_failures, check


# ---------- with check.raises(expected) ----------


def test_raises_context_expects_system_exit() -> None:
    event = SystemExit(2)
    with check.raises(SystemExit) as caught:
        raise event
    assert caught.value is event
    assert not any_failures()


def test_raises_context_expects_tuple_with_system_exit() -> None:
    event = SystemExit(2)
    with check.raises((KeyboardInterrupt, SystemExit)) as caught:
        raise event
    assert caught.value is event
    assert not any_failures()


def test_raises_context_expects_base_exception_for_keyboard_interrupt() -> None:
    event = KeyboardInterrupt()
    with check.raises(BaseException) as caught:
        raise event
    assert caught.value is event
    assert not any_failures()


def test_raises_context_expects_skip_exception() -> None:
    event = pytest.skip.Exception("explicit skip")
    with check.raises(pytest.skip.Exception) as caught:
        raise event
    assert caught.value is event
    assert not any_failures()


def test_raises_context_expects_base_exception_for_xfail_exception() -> None:
    event = pytest.xfail.Exception("explicit xfail")
    with check.raises(BaseException) as caught:
        raise event
    assert caught.value is event
    assert not any_failures()


def test_raises_context_expects_exit_exception() -> None:
    event = pytest.exit.Exception("explicit exit")
    with check.raises(pytest.exit.Exception) as caught:
        raise event
    assert caught.value is event
    assert not any_failures()


# ---------- check.raises(expected, callable) ----------


def test_raises_callable_expects_system_exit() -> None:
    def raise_event() -> None:
        raise SystemExit(2)

    check.raises(SystemExit, raise_event)
    assert not any_failures()


def test_raises_callable_expects_tuple_with_system_exit() -> None:
    def raise_event() -> None:
        raise SystemExit(2)

    check.raises((KeyboardInterrupt, SystemExit), raise_event)
    assert not any_failures()


def test_raises_callable_expects_base_exception_for_keyboard_interrupt() -> None:
    def raise_event() -> None:
        raise KeyboardInterrupt()

    check.raises(BaseException, raise_event)
    assert not any_failures()


def test_raises_callable_expects_skip_exception() -> None:
    def raise_event() -> None:
        raise pytest.skip.Exception("explicit skip")

    check.raises(pytest.skip.Exception, raise_event)
    assert not any_failures()


def test_raises_callable_expects_base_exception_for_xfail_exception() -> None:
    def raise_event() -> None:
        raise pytest.xfail.Exception("explicit xfail")

    check.raises(BaseException, raise_event)
    assert not any_failures()


def test_raises_callable_expects_exit_exception() -> None:
    def raise_event() -> None:
        raise pytest.exit.Exception("explicit exit")

    check.raises(pytest.exit.Exception, raise_event)
    assert not any_failures()
