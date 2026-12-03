"""
Ordinary failures (pytest.fail() and normal exceptions) inside a check context
stay soft: the test keeps running, and every failure is reported
("Failed Checks: 2" below: the one in the context plus check.equal).
"""

from _pytest.pytester import Pytester


# ---------- check (plain) ----------


def test_plain_pytest_fail_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_failures():
            with check:
                pytest.fail('soft failure')
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


def test_plain_exception_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_failures():
            with check:
                raise TypeError('ordinary failure')
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


# ---------- configured context: check('message') ----------


def test_configured_pytest_fail_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        configured = check('context message')

        def test_failures():
            with configured:
                pytest.fail('soft failure')
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


def test_configured_exception_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        configured = check('context message')

        def test_failures():
            with configured:
                raise TypeError('ordinary failure')
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


# ---------- with check.raises(ValueError) ----------


def test_raises_context_pytest_fail_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_failures():
            with check.raises(ValueError):
                pytest.fail('soft failure')
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


def test_raises_context_exception_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_failures():
            with check.raises(ValueError):
                raise TypeError('ordinary failure')
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


# ---------- check.raises(ValueError, callable) ----------


def test_raises_callable_pytest_fail_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_failures():
            def action():
                pytest.fail('soft failure')

            check.raises(ValueError, action)
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])


def test_raises_callable_exception_is_soft(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_failures():
            def action():
                raise TypeError('ordinary failure')

            check.raises(ValueError, action)
            check.equal(1, 2, 'second failure')
            print('continued after normal failure')
        """
    )
    result = pytester.runpytest("-q", "-s")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*continued after normal failure*", "*Failed Checks: 2*"])
