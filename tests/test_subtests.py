import pytest


@pytest.mark.skipif(
    int(pytest.__version__.split(".", 1)[0]) < 9, reason="requires built-in subtests"
)
def test_checks_are_isolated_from_parent_and_nested_subtests(pytester, monkeypatch):
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    pytester.makepyfile(
        """
        from pytest_check import check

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
        r".*SUBPASS.*passing.*",
        r".*SUBPASS.*inner.*",
        r".*SUBFAIL.*outer.*",
        r".*test_example:0: check 1 == 2: outer check",
        r".*test_example:0: check 1 == 2: parent check",
    ])
    assert result.ret == pytest.ExitCode.TESTS_FAILED
