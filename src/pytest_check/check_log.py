from __future__ import annotations
import threading
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from time import perf_counter_ns
from typing import Callable, NoReturn

import pytest

from .pseudo_traceback import _build_pseudo_trace_str, _build_single_line_trace_str

should_use_color: bool = False
COLOR_RED = "\x1b[31m"
COLOR_RESET = "\x1b[0m"
_stop_on_fail = False
_STOP_MARK = "_pytest_check_stop"

# Session-wide config, set once in pytest_configure() before any test runs.
# Safe to keep as plain globals - never mutated per-test.
_default_max_fail = None
_default_max_report = None
_default_max_tb: int = 1
_default_max_tb_line: int | None = None

_showlocals: bool = False


def _is_control_flow_exception(exc_type: type[BaseException]) -> bool:
    # pytest.fail is a soft failure even though it inherits BaseException.
    # xfail subclasses pytest.fail; pytest.exit inherits Exception. Both
    # still control execution rather than recording a normal check failure.
    return issubclass(exc_type, (pytest.xfail.Exception, pytest.exit.Exception)) or not issubclass(
        exc_type, (Exception, pytest.fail.Exception)
    )


def _stop_test(msg: str) -> NoReturn:
    """Raise the AssertionError that ends a test early.

    It's marked, rather than being a subclass, so it still shows up as a plain
    AssertionError in pytest's output.
    """
    __tracebackhide__ = True
    stop = AssertionError(msg)
    setattr(stop, _STOP_MARK, True)
    raise stop


def _is_stop_signal(exc: BaseException | None) -> bool:
    """True if exc came from _stop_test().

    The failed check behind it is already recorded, so code that catches
    exceptions has to let it through without recording it again.
    """
    return getattr(exc, _STOP_MARK, False) is True


def _exception_message(exc: BaseException | None) -> str:
    """Obtain a message without letting broken exception formatting abort a check."""
    try:
        return str(exc).strip()
    except Exception:
        return ""


def _describe_exception(exc: BaseException | None) -> str:
    """The exception's message, or its type if it has no message."""
    return _exception_message(exc) or type(exc).__name__


class _CheckState:
    """Failure bookkeeping for a single, currently-running test, or for a
    single thread spawned from one (see _track_checks_in_new_threads).

    Each state tracks its own failures only, and keeps a list of any child
    states registered by threads spawned while it was current. The
    all_*() methods walk that tree to answer "how many failures happened
    in this test, including every thread it (transitively) spawned?",
    while a thread reading its own state directly (via get_failures() from
    inside that thread) sees only the failures it logged itself.
    """

    def __init__(self) -> None:
        # Each message has the time it failed, so a report can keep the first N
        # across threads. A shared counter would need a lock on every failure.
        self.failures: list[tuple[int, str]] = []
        # Key by identity because a custom exception metaclass can be unhashable.
        self.failure_types: dict[int, type[BaseException]] = {}
        self.num_failures = 0
        self.max_fail: int | None = _default_max_fail
        self.max_report: int | None = _default_max_report
        self.max_tb: int = _default_max_tb
        self.max_tb_line: int | None = _default_max_tb_line
        self.fail_function: Callable[[str], None] | None = None
        # Track checks with xfail reasons
        self.xfailed_failure: str | None = None
        self._children: list[_CheckState] = []
        # Set when the thread using this state ends, or never started.
        self.finished = False
        # Set when the thread using this state runs pytest items itself, as
        # the workers of a thread-based parallel runner do. It reports its own
        # failures, so its parent must not count them too.
        self.reports_itself = False
        # Guards _children: multiple sibling threads may spawn further
        # threads of their own concurrently.
        self._children_lock = threading.Lock()

    def new_child(self) -> _CheckState:
        """Create a state for a newly spawned thread, inheriting this
        state's config (max_fail, fail_function, ...), and register it so
        this state's all_*() methods pick up its failures too.
        """
        child = _CheckState()
        child.max_fail = self.max_fail
        child.max_tb = self.max_tb
        child.max_tb_line = self.max_tb_line
        child.fail_function = self.fail_function
        with self._children_lock:
            child.max_report = self.max_report
            self._children.append(child)
        return child

    def set_max_report(self, limit: int) -> None:
        # A pool can reuse workers created before this test set its limit.
        self.max_report = limit
        for child in self._snapshot_children():
            child.set_max_report(limit)

    def clear(self) -> None:
        """Reset per-test data, here and in threads that are still running.

        A thread keeps its state for as long as it runs, which can be longer
        than one test phase: a ThreadPoolExecutor created in a fixture reuses
        its workers. Those states have to stay in the tree, or later failures
        in them would never be reported.
        """
        self.failures = []
        self.failure_types.clear()
        self.num_failures = 0
        self.max_fail = _default_max_fail
        self.max_report = _default_max_report
        self.max_tb = _default_max_tb
        self.max_tb_line = _default_max_tb_line
        self.xfailed_failure = None
        for child in self._snapshot_children():
            child.clear()
        self.forget_finished_children()

    def forget_finished_children(self) -> None:
        with self._children_lock:
            self._children = [c for c in self._children if c._is_needed()]

    def _is_needed(self) -> bool:
        # Even if the thread has finished, it may have failed a check since it
        # was cleared, or have started a thread that is still running. Check
        # finished first: neither can change once it is set.
        return not self.reports_itself and (
            not self.finished
            or self.num_failures > 0
            or bool(self._snapshot_children())
        )

    def _snapshot_children(self) -> list[_CheckState]:
        # Most tests have no helper threads, so don't pay for the lock.
        if not self._children:
            return []
        with self._children_lock:
            return [c for c in self._children if not c.reports_itself]

    def all_failures(self) -> list[tuple[int, str]]:
        failures = list(self.failures)
        for child in self._snapshot_children():
            failures.extend(child.all_failures())
        return failures

    def all_failure_types(self) -> list[type[BaseException]]:
        types = list(self.failure_types.values())
        for child in self._snapshot_children():
            types.extend(child.all_failure_types())
        return types

    def all_num_failures(self) -> int:
        total = self.num_failures
        for child in self._snapshot_children():
            total += child.all_num_failures()
        return total

    def all_xfailed_failure(self) -> str | None:
        if self.xfailed_failure is not None:
            return self.xfailed_failure
        for child in self._snapshot_children():
            found = child.all_xfailed_failure()
            if found is not None:
                return found
        return None


# One _CheckState tree per *currently executing test*, rooted at whichever
# state was bound when the real pytest test item's call phase began.
#
# threading.local() isolates state between OS threads, which is exactly
# what's needed when a thread-based parallel runner (pytest-swarm,
# pytest-run-parallel, pytest-freethreaded, ...) executes several *different*
# tests concurrently in separate worker threads - each worker must get its
# own failure list.
#
# But pytest-check also documents and tests a different pattern: a *single*
# test spawning helper threads (via threading.Thread or ThreadPoolExecutor)
# and expecting check failures raised inside them to count against that one
# test (see tests/test_thread.py). threading.local() alone breaks that,
# because the helper thread would get its own empty state that the main
# thread's test report never sees.
#
# _CheckState's parent/child tree reconciles both: every new OS thread gets
# its own, private _CheckState (so each thread can answer "how many of
# *these* failures are mine?" correctly), but that state is also registered
# as a child of whichever state was current in the thread that spawned it.
# Reading failures via the all_*() methods walks the whole tree, so the
# thread (or real test) at the root of the tree still sees every failure
# logged by every thread it transitively spawned - preserving the "helper
# thread's checks belong to the test that spawned it" behaviour that
# pytest-check's global-state implementation used to provide for free.
#
# This is deliberately not a ContextVar. Code under test can run checks in an
# empty contextvars.Context, where a ContextVar would be unset and the failures
# lost, and passing one to new threads means changing the context they run in.
_local = threading.local()


def _current_state() -> _CheckState:
    # Runs on every failure. try is faster than getattr() with a default.
    try:
        state: _CheckState = _local.state
    except AttributeError:
        state = _local.state = _CheckState()
    return state


@contextmanager
def subtest_scope() -> Generator[None, None, None]:
    """Give a subtest its own failures, but the enclosing test's settings."""
    parent = _current_state()
    state = _local.state = parent.new_child()
    try:
        yield
    finally:
        # The subtest has been reported. If a thread it started is still
        # running, later failures there count against the enclosing test.
        state.reports_itself = False
        state.finished = True
        parent.forget_finished_children()
        _local.state = parent


_thread_tracking_installed = False


def _track_checks_in_new_threads() -> None:
    """Give new threads their own _CheckState, registered as a child of
    whichever state is current in the spawning thread.

    A new thread starts with nothing in _local, so its failures would not be
    visible to the test that started it. Patching Thread.start() to bind a
    freshly-created child _CheckState, parented to the spawning thread's
    current state, gives the new thread private bookkeeping while keeping its
    failures visible to the spawning thread's all_*() queries.

    This is a process-wide, one-time patch applied when pytest-check is
    loaded. The thread's contextvars.Context is left alone.
    """
    global _thread_tracking_installed
    if _thread_tracking_installed:
        return
    _thread_tracking_installed = True

    original_start = threading.Thread.start

    def start_with_state(self: threading.Thread) -> None:
        child_state = _current_state().new_child()
        original_run = self.run
        had_run_override = "run" in self.__dict__

        def restore_run() -> None:
            if had_run_override:
                self.__dict__["run"] = original_run
            else:
                self.__dict__.pop("run", None)

        def run_with_state() -> None:
            _local.state = child_state
            try:
                original_run()
            finally:
                child_state.finished = True
                # The wrapper closes over the thread's bound run method.
                # Remove that reference even if its body raises.
                restore_run()

        self.run = run_with_state  # type: ignore[method-assign]  
        try:
            original_start(self)
        except BaseException:
            child_state.finished = True
            restore_run()
            raise

    threading.Thread.start = start_with_state  # type: ignore[method-assign]


_track_checks_in_new_threads()


def clear_failures() -> None:
    # gets called after each test phase, in the thread that reports it
    state = _current_state()
    state.reports_itself = True
    state.clear()


def any_failures() -> bool:
    state = _current_state()
    return state.num_failures > 0 or state.all_num_failures() > 0


def get_failures() -> list[str]:
    state = _current_state()
    failures = state.all_failures()
    # The per-thread cap avoids building unnecessary tracebacks. Apply the
    # report's cap once more after including the threads that belong to it.
    limit = state.max_report
    if limit is not None and len(failures) > len(state.failures):
        failures.sort(key=lambda failure: failure[0])
        failures = failures[: max(0, limit)]
    return [message for _, message in failures]


def get_failure_types() -> list[type[BaseException]]:
    return _current_state().all_failure_types()


def get_num_failures() -> int:
    return _current_state().all_num_failures()


def log_failure(
    msg: object = "",
    check_str: str = "",
    tb: Iterable[str] | None = None,
    xfail: str | None = None,
    exc_type: type[BaseException] = AssertionError,
) -> None:
    __tracebackhide__ = True
    state = _current_state()
    state.failure_types[id(exc_type)] = exc_type
    state.num_failures += 1

    if xfail and state.xfailed_failure is None:
        state.xfailed_failure = xfail

    msg = str(msg).strip()

    if check_str:
        msg = f"{msg}: {check_str}"

    limit = state.max_report
    if limit is None or state.num_failures <= limit:
        failed_at = perf_counter_ns()
        if state.num_failures <= state.max_tb:
            pseudo_trace_str = _build_pseudo_trace_str(
                _showlocals, tb, should_use_color
            )
            msg = f"{msg}\n{pseudo_trace_str}"
        elif (
            state.max_tb_line is not None
            and state.num_failures <= state.max_tb_line
        ):
            pseudo_trace_str = _build_single_line_trace_str(tb, should_use_color)
            if pseudo_trace_str:
                msg = f"{msg}, {pseudo_trace_str}"

        if should_use_color:
            msg = f"{COLOR_RED}FAILURE: {COLOR_RESET}{msg}"
        else:
            msg = f"FAILURE: {msg}"
        state.failures.append((failed_at, msg))

        if state.fail_function:
            state.fail_function(str(msg))

    if state.max_fail and (state.num_failures >= state.max_fail):
        _stop_test(f"pytest-check max fail of {state.max_fail} reached")

    if _stop_on_fail:
        _stop_test("Stopping on first failure")


def get_xfailed_failure() -> str | None:
    """Return the xfail reason for the first check that failed with xfail."""
    return _current_state().all_xfailed_failure()
