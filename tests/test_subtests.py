import pytest


@pytest.mark.skipif(
    int(pytest.__version__.split(".", 1)[0]) < 9, reason="requires built-in subtests"
)
def test_checks_are_isolated_from_parent_and_nested_subtests(pytester, monkeypatch):
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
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
