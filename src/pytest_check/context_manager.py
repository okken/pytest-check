from __future__ import annotations
import warnings
import traceback
from collections.abc import Iterator
from types import TracebackType
from typing import Any, Callable, Type

from . import check_log
from .check_log import (
    _describe_exception,
    _is_control_flow_exception,
    _is_stop_signal,
    log_failure,
)

_stop_on_fail = False


def _format_exception_lazily(
    exc_type: Type[BaseException],
    exc_val: BaseException | None,
    exc_tb: TracebackType | None,
) -> Iterator[str]:
    """traceback.format_exception(), but only does the work if it's iterated.

    Formatting is slow, and most failures past the first few don't show it.
    """
    yield from traceback.format_exception(exc_type, exc_val, exc_tb)


# This class has grown into much more than just a context manager.
# it's really the interface into the system.
# TODO: maybe rename it
# TODO: maybe pull in extra functionality here instead of in plugin.py


class CheckContextManager:
    def __init__(self) -> None:
        self.msg: object = None

    def __enter__(self) -> "CheckContextManager":
        return self

    def __exit__(
        self,
        exc_type: Type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool | None:
        __tracebackhide__ = True
        if exc_type is not None:
            if _is_control_flow_exception(exc_type) or _is_stop_signal(exc_val):
                self.msg = None
                return False
            if _stop_on_fail:
                self.msg = None
                return None
            else:
                fmt_tb = _format_exception_lazily(exc_type, exc_val, exc_tb)
                failure = _describe_exception(exc_val)
                if self.msg is not None:
                    failure = f"{failure}, {self.msg}"
                log_failure(failure, tb=fmt_tb, exc_type=exc_type)
                self.msg = None
                return True
        self.msg = None
        return None

    def __call__(self, msg: object = None) -> "CheckContextManager":
        # Same result as copy.copy(self), but several times faster.
        cls = type(self)
        configured = cls.__new__(cls)
        configured.__dict__ = self.__dict__.copy()
        configured.msg = msg
        return configured

    def __getattr__(self, name: str) -> Any:
        """Allow type-checkers to accept dynamically attached helper attributes."""
        raise AttributeError(name)

    def set_no_tb(self) -> None:
        warnings.warn(
            "set_no_tb() is deprecated; use set_max_tb(0)", DeprecationWarning
        )
        check_log._current_state().max_tb = 0

    def set_max_fail(self, x: int) -> None:
        check_log._current_state().max_fail = x

    def set_max_report(self, x: int) -> None:
        check_log._current_state().set_max_report(x)

    def set_max_tb(self, x: int) -> None:
        check_log._current_state().max_tb = x

    def call_on_fail(self, func: Callable[[str], None]) -> None:
        """Experimental feature - may change with any release"""
        check_log._current_state().fail_function = func

check = CheckContextManager()
