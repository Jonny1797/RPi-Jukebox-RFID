"""Tests for the idle shutdown timer"""
import sys
import threading
from unittest.mock import MagicMock, patch

import pytest

import jukebox.plugs as plugin


def dummy_decorator(*args, **kwargs):
    if args and callable(args[0]):
        return args[0]
    return lambda func: func


# ZMQ is not needed here and may not be available
sys.modules['jukebox.publishing'] = MagicMock()

# The plugin decorators only work while the plugin system loads a package
with patch.multiple(plugin, register=dummy_decorator, initialize=dummy_decorator,
                    finalize=dummy_decorator, atexit=dummy_decorator):
    from components.timers import idle_shutdown_timer
    from jukebox.multitimer import GenericMultiTimerClass


class PluginCalls:
    """Record the plugin calls and signal when the host shutdown is requested"""
    def __init__(self, timer):
        self.timer = timer
        self.shutdown_requested = threading.Event()

    def __call__(self, package, plugin_name, method=None, args=(), kwargs=None):
        if (package, plugin_name) == ('host', 'shutdown'):
            self.shutdown_requested.set()
        elif plugin_name == 'private_timer_idle_shutdown':
            return getattr(self.timer, method)(*args)


@pytest.fixture
def timer():
    return GenericMultiTimerClass(name='test', iterations=1, wait_seconds_per_iteration=0.05,
                                  callee=idle_shutdown_timer.IdleShutdown)


def test_shuts_down_after_idle_timeout(timer):
    calls = PluginCalls(timer)
    with patch.object(idle_shutdown_timer.plugin, 'call_ignore_errors', calls), \
            patch.object(idle_shutdown_timer.IdleShutdown, '_has_active_ssh_sessions', return_value=False):
        timer.start()
        assert calls.shutdown_requested.wait(timeout=2)


def test_active_ssh_session_prevents_shutdown_and_keeps_timeout(timer):
    calls = PluginCalls(timer)
    with patch.object(idle_shutdown_timer.plugin, 'call_ignore_errors', calls), \
            patch.object(idle_shutdown_timer.IdleShutdown, '_has_active_ssh_sessions', return_value=True) as ssh_check:
        timer.start()
        timer.timer_thread.join(timeout=2)

    ssh_check.assert_called_once()
    assert not calls.shutdown_requested.is_set()
    # The configured timeout must still apply after the SSH session has ended
    assert timer.get_timeout() == 0.05
