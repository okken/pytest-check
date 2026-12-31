from importlib.util import find_spec

import pytest


@pytest.mark.skipif(
    int(pytest.__version__.split(".", 1)[0]) < 9 and find_spec("pytest_subtests") is None,
    reason="requires pytest subtests or pytest-subtests",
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
    args = ["-p", "pytest_check.plugin", "-v", "--tb=short"]
    if int(pytest.__version__.split(".", 1)[0]) < 9:
        args.extend(["-p", "pytest_subtests.plugin"])
    result = pytester.runpytest(*args)

    result.stdout.re_match_lines([
        r".*(?:SUBPASS.*fixture subtest|fixture subtest.*SUBPASS).*",
        r".*(?:SUBPASS.*passing|passing.*SUBPASS).*",
        r".*(?:SUBPASS.*inner|inner.*SUBPASS).*",
        r".*(?:SUBFAIL.*outer|outer.*SUBFAIL).*",
        r".*test_example:0: check 1 == 2: outer check",
        r".*test_example:0: check 1 == 2: parent check",
    ])
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    assert "the failed fixture should stop this test" not in result.stdout.str()
