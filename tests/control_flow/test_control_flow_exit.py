"""
pytest.exit() inside a check context must stop the whole pytest session
(return code 4): the rest of the test and later tests do not run.
These run in a subprocess because the session really exits.
"""

from _pytest.pytester import Pytester


def test_plain_exit_stops_the_session(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_stop():
            with check:
                pytest.exit('stop the session', returncode=4)
            pytest.fail('continued after session exit')

        def test_after():
            print('ran after session exit')
        """
    )
    result = pytester.runpytest_subprocess("-q", "-s")
    assert result.ret == 4
    result.stdout.no_fnmatch_line("*continued after session exit*")
    result.stdout.no_fnmatch_line("*ran after session exit*")


def test_configured_exit_stops_the_session(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        configured = check('context message')

        def test_stop():
            with configured:
                pytest.exit('stop the session', returncode=4)
            pytest.fail('continued after session exit')

        def test_after():
            print('ran after session exit')
        """
    )
    result = pytester.runpytest_subprocess("-q", "-s")
    assert result.ret == 4
    result.stdout.no_fnmatch_line("*continued after session exit*")
    result.stdout.no_fnmatch_line("*ran after session exit*")


def test_raises_context_exit_stops_the_session(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_stop():
            with check.raises(ValueError):
                pytest.exit('stop the session', returncode=4)
            pytest.fail('continued after session exit')

        def test_after():
            print('ran after session exit')
        """
    )
    result = pytester.runpytest_subprocess("-q", "-s")
    assert result.ret == 4
    result.stdout.no_fnmatch_line("*continued after session exit*")
    result.stdout.no_fnmatch_line("*ran after session exit*")


def test_raises_callable_exit_stops_the_session(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import check

        def test_stop():
            def action():
                pytest.exit('stop the session', returncode=4)

            check.raises(ValueError, action)
            pytest.fail('continued after session exit')

        def test_after():
            print('ran after session exit')
        """
    )
    result = pytester.runpytest_subprocess("-q", "-s")
    assert result.ret == 4
    result.stdout.no_fnmatch_line("*continued after session exit*")
    result.stdout.no_fnmatch_line("*ran after session exit*")
