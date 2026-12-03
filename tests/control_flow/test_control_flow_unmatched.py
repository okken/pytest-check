"""
Control-flow exceptions that a check context does not expect must propagate
unchanged (same object) and must not be recorded as check failures.

Each test writes a file with one test function per exception type:
KeyboardInterrupt, SystemExit, GeneratorExit, a custom BaseException
subclass, and pytest.exit.Exception.
"""

from _pytest.pytester import Pytester


# ---------- check (plain) ----------


def test_plain_unmatched_control_exceptions_propagate(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import any_failures, check

        class ControlFlow(BaseException):
            pass

        def test_keyboard_interrupt():
            event = KeyboardInterrupt('stop')
            with pytest.raises(KeyboardInterrupt) as caught:
                with check:
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_system_exit():
            event = SystemExit('stop')
            with pytest.raises(SystemExit) as caught:
                with check:
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_generator_exit():
            event = GeneratorExit('stop')
            with pytest.raises(GeneratorExit) as caught:
                with check:
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_custom_base_exception():
            event = ControlFlow('stop')
            with pytest.raises(ControlFlow) as caught:
                with check:
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_pytest_exit():
            event = pytest.exit.Exception('stop')
            with pytest.raises(pytest.exit.Exception) as caught:
                with check:
                    raise event
            assert caught.value is event
            assert not any_failures()
        """
    )
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=5)


# ---------- configured context: check('message') ----------


def test_configured_unmatched_control_exceptions_propagate(pytester: Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import any_failures, check

        class ControlFlow(BaseException):
            pass

        def test_keyboard_interrupt():
            event = KeyboardInterrupt('stop')
            configured = check('context message')
            with pytest.raises(KeyboardInterrupt) as caught:
                with configured:
                    raise event
            assert caught.value is event
            assert not any_failures()
            assert configured.msg is None

        def test_system_exit():
            event = SystemExit('stop')
            configured = check('context message')
            with pytest.raises(SystemExit) as caught:
                with configured:
                    raise event
            assert caught.value is event
            assert not any_failures()
            assert configured.msg is None

        def test_generator_exit():
            event = GeneratorExit('stop')
            configured = check('context message')
            with pytest.raises(GeneratorExit) as caught:
                with configured:
                    raise event
            assert caught.value is event
            assert not any_failures()
            assert configured.msg is None

        def test_custom_base_exception():
            event = ControlFlow('stop')
            configured = check('context message')
            with pytest.raises(ControlFlow) as caught:
                with configured:
                    raise event
            assert caught.value is event
            assert not any_failures()
            assert configured.msg is None

        def test_pytest_exit():
            event = pytest.exit.Exception('stop')
            configured = check('context message')
            with pytest.raises(pytest.exit.Exception) as caught:
                with configured:
                    raise event
            assert caught.value is event
            assert not any_failures()
            assert configured.msg is None
        """
    )
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=5)


# ---------- with check.raises(ValueError) ----------


def test_raises_context_unmatched_control_exceptions_propagate(
    pytester: Pytester,
) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import any_failures, check

        class ControlFlow(BaseException):
            pass

        def test_keyboard_interrupt():
            event = KeyboardInterrupt('stop')
            with pytest.raises(KeyboardInterrupt) as caught:
                with check.raises(ValueError):
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_system_exit():
            event = SystemExit('stop')
            with pytest.raises(SystemExit) as caught:
                with check.raises(ValueError):
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_generator_exit():
            event = GeneratorExit('stop')
            with pytest.raises(GeneratorExit) as caught:
                with check.raises(ValueError):
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_custom_base_exception():
            event = ControlFlow('stop')
            with pytest.raises(ControlFlow) as caught:
                with check.raises(ValueError):
                    raise event
            assert caught.value is event
            assert not any_failures()

        def test_pytest_exit():
            event = pytest.exit.Exception('stop')
            with pytest.raises(pytest.exit.Exception) as caught:
                with check.raises(ValueError):
                    raise event
            assert caught.value is event
            assert not any_failures()
        """
    )
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=5)


# ---------- check.raises(ValueError, callable) ----------


def test_raises_callable_unmatched_control_exceptions_propagate(
    pytester: Pytester,
) -> None:
    pytester.makepyfile(
        """
        import pytest
        from pytest_check import any_failures, check

        class ControlFlow(BaseException):
            pass

        def test_keyboard_interrupt():
            event = KeyboardInterrupt('stop')
            def raise_event():
                raise event
            with pytest.raises(KeyboardInterrupt) as caught:
                check.raises(ValueError, raise_event)
            assert caught.value is event
            assert not any_failures()

        def test_system_exit():
            event = SystemExit('stop')
            def raise_event():
                raise event
            with pytest.raises(SystemExit) as caught:
                check.raises(ValueError, raise_event)
            assert caught.value is event
            assert not any_failures()

        def test_generator_exit():
            event = GeneratorExit('stop')
            def raise_event():
                raise event
            with pytest.raises(GeneratorExit) as caught:
                check.raises(ValueError, raise_event)
            assert caught.value is event
            assert not any_failures()

        def test_custom_base_exception():
            event = ControlFlow('stop')
            def raise_event():
                raise event
            with pytest.raises(ControlFlow) as caught:
                check.raises(ValueError, raise_event)
            assert caught.value is event
            assert not any_failures()

        def test_pytest_exit():
            event = pytest.exit.Exception('stop')
            def raise_event():
                raise event
            with pytest.raises(pytest.exit.Exception) as caught:
                check.raises(ValueError, raise_event)
            assert caught.value is event
            assert not any_failures()
        """
    )
    result = pytester.runpytest("-q")
    result.assert_outcomes(passed=5)
