"""
pytest.skip() and pytest.xfail() inside a check context must skip/xfail the
test immediately, with and without -x. Nothing after them runs, and no
check failure is recorded.
"""

from _pytest.pytester import Pytester


# ---------- check (plain) ----------


def test_plain_skip(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_outcome():
            with check:
                pytest.skip('control flow reason')
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


def test_plain_xfail(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_outcome():
            with check:
                pytest.xfail('control flow reason')
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


# ---------- configured context: check('message') ----------


def test_configured_skip(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        configured = check('context message')

        def test_outcome():
            with configured:
                pytest.skip('control flow reason')
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


def test_configured_xfail(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        configured = check('context message')

        def test_outcome():
            with configured:
                pytest.xfail('control flow reason')
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


# ---------- with check.raises(ValueError) ----------


def test_raises_context_skip(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_outcome():
            with check.raises(ValueError):
                pytest.skip('control flow reason')
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


def test_raises_context_xfail(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_outcome():
            with check.raises(ValueError):
                pytest.xfail('control flow reason')
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


# ---------- check.raises(ValueError, callable) ----------


def test_raises_callable_skip(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_outcome():
            def action():
                pytest.skip('control flow reason')

            check.raises(ValueError, action)
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(skipped=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")


def test_raises_callable_xfail(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_outcome():
            def action():
                pytest.xfail('control flow reason')

            check.raises(ValueError, action)
            pytest.fail('continued after control flow')
        """
    )

    result = pytester.runpytest("-q")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")

    result = pytester.runpytest("-q", "-x")
    result.assert_outcomes(xfailed=1)
    result.stdout.no_fnmatch_line("*FAILURE:*")
    result.stdout.no_fnmatch_line("*continued after control flow*")
