import pytest


@pytest.mark.skipif(
    int(pytest.__version__.split(".", 1)[0]) < 9, reason="requires built-in subtests"
)
def test_checks_are_isolated_from_parent_and_nested_subtests(pytester, monkeypatch):
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        @pytest.fixture
        def prepare(subtests):
            check.equal(1, 2, "fixture check")
            with subtests.test("fixture subtest"):
                assert not check.any_failures()
            assert check.any_failures()

        def test_fixture(prepare):
            raise AssertionError("the failed fixture should stop this test")


        def test_example(subtests):
            check.equal(1, 2, "parent check")
            assert check.any_failures()
            with subtests.test("passing"):
                assert not check.any_failures()
            assert check.any_failures()

            with subtests.test("outer"):
                check.equal(1, 2, "outer check")
                assert check.any_failures()
                with subtests.test("inner"):
                    assert not check.any_failures()
                assert check.any_failures()
            assert check.any_failures()

        def test_next_item():
            assert not check.any_failures()
        """
    )
    result = pytester.runpytest("-p", "pytest_check.plugin", "-v", "--tb=short")

    result.stdout.re_match_lines([
        r".*SUBPASS.*fixture subtest.*",
        r".*SUBPASS.*passing.*",
        r".*SUBPASS.*inner.*",
        r".*SUBFAIL.*outer.*",
        r".*test_example:0: check 1 == 2: outer check",
        r".*test_example:0: check 1 == 2: parent check",
    ])
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert "the failed fixture should stop this test" not in result.stdout.str()


def test_custom_subtests_fixture_without_a_subtests_plugin(pytester, monkeypatch):
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)
    pytester.makepyfile(
        """
        import pytest

        @pytest.fixture
        def subtests():
            return "custom fixture"

        def test_example(subtests):
            assert subtests == "custom fixture"
        """
    )
    result = pytester.runpytest("-p", "pytest_check.plugin", "-p", "no:subtests")
    result.assert_outcomes(passed=1)


@pytest.mark.skipif(
    int(pytest.__version__.split(".", 1)[0]) < 9, reason="requires built-in subtests"
)
def test_failure_in_thread_that_outlives_its_subtest(pytester):
    # The subtest has already been reported, so the enclosing test must fail.
    pytester.makepyfile(
        """
        from threading import Event, Thread
        from pytest_check import check

        def test_example(subtests):
            go = Event()

            def late():
                assert go.wait(5)
                check.equal(1, 2, "late check")

            with subtests.test("starts a thread"):
                thread = Thread(target=late)
                thread.start()
            go.set()
            thread.join()
            assert check.any_failures()
        """
    )
    result = pytester.runpytest("-v")
    result.stdout.re_match_lines([r".*SUBPASS.*starts a thread.*"])
    result.stdout.fnmatch_lines(["*FAILURE: *check 1 == 2: late check", "Failed Checks: 1"])
    assert result.ret == pytest.ExitCode.TESTS_FAILED


@pytest.mark.skipif(
    int(pytest.__version__.split(".", 1)[0]) < 9, reason="requires built-in subtests"
)
def test_subtest_uses_settings_of_enclosing_test(pytester):
    pytester.makepyfile(
        """
        from pytest_check import check, check_log

        def test_example(subtests):
            messages = []
            check.call_on_fail(messages.append)
            check.set_max_report(1)
            for _ in range(2):
                with subtests.test("limited"):
                    check.equal(1, 2, "first")
                    check.equal(3, 4, "second")
            print("callbacks:", len(messages))
            # Finished subtests don't pile up, or any_failures() would get slower.
            assert check_log._current_state()._children == []
        """
    )
    result = pytester.runpytest("-s", "--tb=short")
    result.stdout.fnmatch_lines(
        ["*callbacks: 2", "*FAILURE: *first", "Failed Checks: 2", "*FAILURE: *first", "Failed Checks: 2"]
    )
    result.stdout.no_fnmatch_line("*FAILURE: *second")
