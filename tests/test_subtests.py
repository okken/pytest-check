import pytest


def test_checks_are_isolated_from_parent_and_nested_subtests(pytester, monkeypatch):
    plugins = ["-p", "pytest_check.plugin"]
    if int(pytest.__version__.split(".", 1)[0]) < 9:
        pytest.importorskip("pytest_subtests")
        plugins.extend(["-p", "pytest_subtests.plugin"])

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
    result = pytester.runpytest(*plugins, "-v", "--tb=short")

    result.stdout.re_match_lines([
        r".*(?:SUBPASS.*passing|passing.*SUBPASS).*",
        r".*(?:SUBPASS.*inner|inner.*SUBPASS).*",
        r".*(?:SUBFAIL.*outer|outer.*SUBFAIL).*",
        r".*test_example:0: check 1 == 2: outer check",
        r".*test_example:0: check 1 == 2: parent check",
    ])
    assert result.ret == pytest.ExitCode.TESTS_FAILED
