import gc
import threading
from threading import Barrier, Event, Thread, Timer
import weakref

import pytest

from pytest_check import check, check_log


@pytest.mark.parametrize("timer", [False, True])
def test_finished_threads_do_not_need_garbage_collection(timer):
    was_enabled = gc.isenabled()
    gc.disable()
    try:
        thread = Timer(60, lambda: None) if timer else Thread(target=lambda: None)
        reference = weakref.ref(thread)
        thread.start()
        if isinstance(thread, Timer):
            thread.cancel()
        thread.join()
        del thread
        assert reference() is None
    finally:
        if was_enabled:  # pragma: no branch
            gc.enable()


def test_thread_run_override_is_restored():
    thread = Thread()

    def original_run():
        pass
    thread.__dict__["run"] = original_run
    thread.start()
    thread.join()
    assert thread.run is original_run


def test_failed_thread_start_does_not_leave_wrapper():
    thread = Thread(target=lambda: None)
    thread.start()
    thread.join()
    with pytest.raises(RuntimeError, match="once"):
        thread.start()
    assert "run" not in thread.__dict__


def test_thread_run_is_restored_after_error(monkeypatch):
    errors = []
    monkeypatch.setattr(threading, "excepthook", lambda args: errors.append(args.exc_type))

    def fail():
        raise ValueError("thread failed")

    thread = Thread(target=fail)
    thread.start()
    thread.join()
    assert errors == [ValueError]
    assert "run" not in thread.__dict__


def test_failing_threaded_testcode(pytester):
    pytester.copy_example("examples/test_example_fail_in_thread.py")
    result = pytester.runpytest()
    result.assert_outcomes(failed=2, passed=0)
    result.stdout.fnmatch_lines(["*1 + 1 is 2, not 3*"])
    result.stdout.fnmatch_lines(["*1 + 1 is 2, not 4*"])


def test_passing_threaded_testcode(pytester):
    pytester.copy_example("examples/test_example_pass_in_thread.py")
    result = pytester.runpytest()
    result.assert_outcomes(failed=0, passed=2)


def test_xfailed_state_is_aggregated_from_child_thread():
    # The test report reads the root state, which must include xfail reasons
    # recorded by helper threads as well as failures recorded by the root.
    parent = check_log._CheckState()
    child = parent.new_child()

    child.xfailed_failure = "failure in child thread"

    assert parent.all_xfailed_failure() == "failure in child thread"


def test_thread_tracking_is_idempotent():
    # check_log installs the Thread.start() wrapper when imported. Calling the
    # installer again must not wrap Thread.start() repeatedly.
    check_log._track_checks_in_new_threads()


def test_concurrent_check_failures_are_tracked_per_thread():
    """
    Each thread's check failures should be tracked independently, so
    that concurrent threads (standing in for separate tests run by a
    thread-based parallel runner, e.g. pytest-run-parallel) never see each
    other's failures. Two threads each log a different, known number of
    failures at the same time; each should see only its own count.
    test_parallel_threads.py demonstrates this behavior also, but requires
    the pytest-run-parallel plugin to run tests concurrently in multiple threads.
    Having this test ensures that even without the pytest-run-parallel plugin,
    the per-thread isolation of check failures is verified.
    """
    # Barriers force both threads to log failures at the same time, so the
    # race is hit reliably instead of depending on scheduling luck.
    start_checks = Barrier(2)
    finish_checks = Barrier(2)

    # Threads don't have return values, so collect results here instead,
    # keyed by each thread's own failure count.
    observed_failures = {}

    def run_checks(num_failures):
        check_log.clear_failures()  # normally done once per test
        start_checks.wait()  # wait for the other thread to be ready
        for _ in range(num_failures):
            check.equal(1, 2)  # always fails, so this logs num_failures failures
        finish_checks.wait()  # wait for the other thread to finish logging
        observed_failures[num_failures] = len(check_log.get_failures())

    threads = [Thread(target=run_checks, args=(count,)) for count in (3, 5)]
    try:
        for thread in threads:
            thread.start()  # schedules run_checks() to run concurrently
        for thread in threads:
            thread.join()  # wait for both threads to finish before asserting
        # Isolated per-thread state would give {3: 3, 5: 5}; shared global
        # state instead lets both threads see each other's failures too.
        assert observed_failures == {3: 3, 5: 5}
    finally:
        check_log.clear_failures()


def test_reused_worker_failures_are_reported(pytester):
    # https://github.com/okken/pytest-check/issues/234
    # A worker started in one phase or test is still tracked in later ones.
    pytester.makepyfile(
        """
        from concurrent.futures import ThreadPoolExecutor
        import pytest
        from pytest_check import check

        @pytest.fixture
        def pool():
            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(lambda: None).result()
                yield executor

        @pytest.fixture(scope="module")
        def module_pool():
            with ThreadPoolExecutor(max_workers=1) as executor:
                yield executor

        def test_started_in_setup(pool):
            assert pool.submit(check.equal, 1, 2).result() is False
            assert check.any_failures()

        def test_module_first(module_pool):
            module_pool.submit(check.equal, 1, 1).result()

        def test_module_fails(module_pool):
            module_pool.submit(check.equal, 3, 4).result()

        def test_module_passes_after_failure(module_pool):
            module_pool.submit(check.equal, 1, 1).result()
            assert not check.any_failures()
        """
    )
    result = pytester.runpytest_subprocess("-v")
    result.assert_outcomes(failed=2, passed=2)
    result.stdout.fnmatch_lines(
        [
            "*::test_started_in_setup FAILED*",
            "*::test_module_first PASSED*",
            "*::test_module_fails FAILED*",
            "*::test_module_passes_after_failure PASSED*",
        ]
    )


def test_max_report_across_threads(pytester):
    # https://github.com/okken/pytest-check/issues/236
    pytester.makepyfile(
        """
        from concurrent.futures import ThreadPoolExecutor
        import pytest
        from pytest_check import check

        @pytest.fixture(scope="module")
        def pool():
            with ThreadPoolExecutor(max_workers=1) as executor:
                yield executor

        def test_worker_first(pool):
            pool.submit(check.equal, 1, 2).result()
            check.equal(3, 4)

        def test_local_limit_with_reused_worker(pool):
            check.set_max_report(2)
            pool.submit(check.equal, 5, 6).result()
            pool.submit(check.equal, 7, 8).result()
            check.equal(9, 10)

        def test_parent_first(pool):
            check.equal(11, 12)
            pool.submit(check.equal, 13, 14).result()
        """
    )
    result = pytester.runpytest_subprocess("--check-max-report=1", "--check-max-tb=0")
    result.assert_outcomes(failed=3)
    result.stdout.fnmatch_lines(
        [
            "*FAILURE: *check 1 == 2",
            "Failed Checks: 2",
            "*FAILURE: *check 5 == 6",
            "*FAILURE: *check 7 == 8",
            "Failed Checks: 3",
            "*FAILURE: *check 11 == 12",
            "Failed Checks: 2",
        ]
    )
    result.stdout.no_fnmatch_line("*FAILURE: *check 3 == 4")
    result.stdout.no_fnmatch_line("*FAILURE: *check 9 == 10")
    result.stdout.no_fnmatch_line("*FAILURE: *check 13 == 14")


def test_running_thread_is_tracked_after_its_parent_finishes():
    ready = Event()
    release = Event()
    inner = []

    def fail_when_released():
        ready.set()
        release.wait()
        check.equal(1, 2)

    def outer():
        thread = Thread(target=fail_when_released)
        inner.append(thread)
        thread.start()

    try:
        parent = Thread(target=outer)
        parent.start()
        parent.join()
        ready.wait()
        check_log.clear_failures()
        release.set()
        inner[0].join()
        num_failures = check_log.get_num_failures()
    finally:
        release.set()
        check_log.clear_failures()
    assert num_failures == 1
    # Finished threads are dropped, so states don't pile up over a session.
    assert check_log._current_state()._children == []


def test_thread_that_reports_its_own_tests_is_not_counted_by_parent():
    # Workers of a parallel runner report their own tests. The main thread
    # must neither count their failures nor clear them.
    failed = Event()
    release = Event()
    seen_by_worker = []

    def worker():
        check_log.clear_failures()  # the plugin does this in the worker
        check.equal(1, 2)
        failed.set()
        release.wait()
        seen_by_worker.append(check_log.get_num_failures())

    thread = Thread(target=worker)
    thread.start()
    failed.wait()
    seen_by_parent = check_log.get_num_failures()
    check_log.clear_failures()
    release.set()
    thread.join()
    assert seen_by_parent == 0
    assert seen_by_worker == [1]
