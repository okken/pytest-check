"""Time pytest-check against an earlier version of itself.

Run from a checkout, with a Python that has pytest installed:

    python bench/bench.py                      # this checkout against the latest release
    python bench/bench.py --against main       # ...against any branch, tag or commit
    python bench/bench.py --rev my-branch      # time a git ref instead of this checkout
    python bench/bench.py --max-slowdown 10    # fail if any case is more than 10% slower

It exits with 1 if any case is slower than allowed.

There are no stored timings to go stale: both versions are timed on the same
machine, in the same run, with their pytest processes interleaved. The default
is to compare with the latest release, not the previous commit, so several
small slowdowns can't each slip under the limit and add up.

Each case is a test in a generated file, run by real pytest. The time is for the
whole test, including building its failure report. The fastest of many runs
counts, because other work on the machine can only make a run slower.

Standard library only, apart from pytest.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from collections.abc import Iterator
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Only use API that's in every release worth comparing with.
#
# "bench" markers are (number of checks, should the test fail?). Passing cases
# go over the vectors many times, so the checks far outweigh pytest's own work.
SUITE = '''
import threading
import pytest
from pytest_check import check, check_func

SIZE = 1000
LOOPS = 50
A = [float(i) for i in range(SIZE)]
B = list(A)
WRONG = [a + 1 for a in A]


@check_func
def is_same(a, b):
    assert a == b


@pytest.mark.bench(1, False)
def test_one_check_per_test():
    check.equal(1, 1)


@pytest.mark.bench(SIZE * LOOPS, False)
def test_pass_equal():
    for _ in range(LOOPS):
        for a, b in zip(A, B):
            check.equal(a, b)


@pytest.mark.bench(SIZE * LOOPS, False)
def test_pass_almost_equal():
    for _ in range(LOOPS):
        for a, b in zip(A, B):
            check.almost_equal(a, b, abs=0.1)


@pytest.mark.bench(SIZE * LOOPS, False)
def test_pass_between():
    for _ in range(LOOPS):
        for a in A:
            check.between(a, -1, SIZE)


@pytest.mark.bench(SIZE * LOOPS, False)
def test_pass_check_func():
    for _ in range(LOOPS):
        for a, b in zip(A, B):
            is_same(a, b)


@pytest.mark.bench(SIZE * LOOPS, False)
def test_pass_with_check():
    for _ in range(LOOPS):
        for a, b in zip(A, B):
            with check:
                assert a == b


@pytest.mark.bench(SIZE * 5, False)
def test_pass_with_check_msg():
    for _ in range(5):
        for a, b in zip(A, B):
            with check("message"):
                assert a == b


@pytest.mark.bench(SIZE * 5, False)
def test_pass_raises():
    for _ in range(5):
        for _ in A:
            with check.raises(ValueError):
                raise ValueError


@pytest.mark.bench(SIZE * 5, False)
def test_pass_any_failures():
    for _ in range(5):
        for a, b in zip(A, B):
            check.equal(a, b)
            assert not check.any_failures()


@pytest.mark.bench(SIZE, True)
def test_fail_equal():
    for a, b in zip(A, WRONG):
        check.equal(a, b)


@pytest.mark.bench(SIZE, True)
def test_fail_equal_max_report():
    check.set_max_report(10)
    for a, b in zip(A, WRONG):
        check.equal(a, b)


@pytest.mark.bench(SIZE, True)
def test_fail_with_check():
    for a, b in zip(A, WRONG):
        with check:
            assert a == b


@pytest.mark.bench(100, True)
def test_fail_equal_whole_vector():
    check.set_max_report(10)
    for _ in range(100):
        check.equal(A, WRONG)


@pytest.mark.bench(SIZE * 4, True)
def test_fail_in_threads():
    def compare():
        for a, b in zip(A, WRONG):
            check.equal(a, b)

    for _ in range(4):
        thread = threading.Thread(target=compare)
        thread.start()
        thread.join()
'''

CONFTEST = '''
import gc, json, os, time
import pytest
import pytest_check

REPEATS = 10
best = {}
outcomes = {}


def pytest_configure(config):
    config.addinivalue_line("markers", "bench(checks, fails): a timed case")


def pytest_generate_tests(metafunc):
    metafunc.fixturenames.append("repeat")
    metafunc.parametrize("repeat", range(REPEATS))


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_protocol(item):
    gc.collect()
    gc.disable()
    start = time.perf_counter()
    yield
    seconds = time.perf_counter() - start
    gc.enable()
    checks, fails = item.get_closest_marker("bench").args
    name = item.originalname[len("test_"):]
    # A case that doesn't do what it says isn't worth timing.
    if outcomes[item.nodeid] != ("failed" if fails else "passed"):
        pytest.exit(f"{name}: test {outcomes[item.nodeid]}", returncode=99)
    best[name] = min(best.get(name, seconds / checks), seconds / checks)


def pytest_runtest_logreport(report):
    if report.when == "call":
        outcomes[report.nodeid] = report.outcome


def pytest_sessionfinish():
    with open(os.environ["BENCH_OUT"], "w") as f:
        json.dump({"source": pytest_check.__file__, "best": best}, f)
'''


def git(*args: str) -> bytes:
    done = subprocess.run(["git", "-C", str(REPO), *args], capture_output=True)
    if done.returncode:
        sys.exit(f"git {' '.join(args)}: {done.stderr.decode().strip()}")
    return done.stdout


def latest_release() -> str:
    return git("describe", "--tags", "--abbrev=0").decode().strip()


@contextlib.contextmanager
def source_of(ref: str | None) -> Iterator[Path]:
    """The src directory of a git ref, or of this checkout if ref is None."""
    if ref is None:
        yield REPO / "src"
        return
    with tempfile.TemporaryDirectory(prefix="check-bench-src-") as d:
        with tarfile.open(fileobj=io.BytesIO(git("archive", ref, "src"))) as tar:
            tar.extractall(d, filter="data")
        yield Path(d).resolve() / "src"


def run_once(suite: Path, src: Path, only: str | None) -> dict[str, float]:
    """Seconds per check, for each case, from one pytest process."""
    out = suite / "out.json"
    out.unlink(missing_ok=True)
    env = {
        **os.environ,
        "PYTHONPATH": str(src),
        "PYTHONHASHSEED": "0",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "BENCH_OUT": str(out),
    }
    env.pop("PYTEST_ADDOPTS", None)
    cmd = [sys.executable, "-m", "pytest", "-q", "--tb=no", "-p", "pytest_check.plugin"]
    cmd += ["-p", "no:cacheprovider", "-c", "pytest.ini", "test_bench.py"]
    if only:
        cmd += ["-k", only]
    done = subprocess.run(cmd, cwd=suite, env=env, capture_output=True, text=True)
    # 1 is expected: some cases are failing tests.
    if done.returncode not in (0, 1):
        sys.exit(f"pytest failed with {src}:\n{done.stdout[-2000:]}{done.stderr[-2000:]}")
    result = json.loads(out.read_text())
    if not Path(result["source"]).resolve().is_relative_to(src.resolve()):
        sys.exit(f"timed the wrong pytest-check: {result['source']}, not {src}")
    best: dict[str, float] = result["best"]
    return best


def keep_best(best: dict[str, float], new: dict[str, float]) -> None:
    for name, seconds in new.items():
        best[name] = min(best.get(name, seconds), seconds)


def show(seconds: float) -> str:
    return f"{seconds * 1e6:.1f} us" if seconds >= 1e-6 else f"{seconds * 1e9:.0f} ns"


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--against", metavar="REF", help="compare with this git ref (default: latest release)")
    parser.add_argument("--rev", metavar="REF", help="time this git ref instead of this checkout")
    parser.add_argument("--max-slowdown", type=float, default=20, metavar="PCT", help="allowed slowdown, in percent (default: %(default)s)")
    parser.add_argument("--runs", type=int, default=5, help="pytest runs of each version (default: %(default)s)")
    parser.add_argument("--retries", type=int, default=2, help="more rounds of runs to try if a case looks slow (default: %(default)s)")
    parser.add_argument("-k", metavar="EXPR", dest="only", help="only these cases, as in pytest -k")
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be at least 1")

    against = args.against or latest_release()
    old: dict[str, float] = {}
    new: dict[str, float] = {}

    def slow() -> list[str]:
        return [n for n in new if new[n] > old[n] * (1 + args.max_slowdown / 100)]

    with source_of(against) as old_src, source_of(args.rev) as new_src, tempfile.TemporaryDirectory(prefix="check-bench-") as d:
        suite = Path(d)
        (suite / "test_bench.py").write_text(SUITE)
        (suite / "conftest.py").write_text(CONFTEST)
        (suite / "pytest.ini").write_text("[pytest]\n")
        for attempt in range(1 + args.retries):
            if attempt:
                print(f"{', '.join(slow())}: looks slow, timing again", file=sys.stderr)
            for i in range(args.runs):
                # Swap who goes first, so neither always gets the warmer machine.
                pair = [(old, old_src), (new, new_src)]
                for best, src in pair if i % 2 else pair[::-1]:
                    keep_best(best, run_once(suite, src, args.only))
            if not slow():
                break

    width = max(map(len, new))
    print(f"{'time per check':{width}}  {against[:12]:>12}  {(args.rev or 'checkout')[:12]:>12}  change")
    for name in new:
        change = (new[name] / old[name] - 1) * 100
        flag = "  SLOWER" if name in slow() else ""
        print(f"{name:{width}}  {show(old[name]):>12}  {show(new[name]):>12}  {change:+5.0f}%{flag}")
    if slow():
        print(f"\nMore than {args.max_slowdown:g}% slower than {against}: {', '.join(slow())}")
        return 1
    print(f"\nNothing is more than {args.max_slowdown:g}% slower than {against}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
