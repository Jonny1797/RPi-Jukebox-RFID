"""Tests for the PulseAudio monitor thread"""
import sys
import threading
from unittest.mock import MagicMock, patch

import pulsectl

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
    import components.volume as volume


class PulseWithEventDuringStop:
    """PulseAudio connection, where an event arrives just when listening is requested to stop"""
    def __init__(self):
        self.listening = threading.Event()
        self.stop_requested = threading.Event()
        self.callback = None

    def event_mask_set(self, *masks):
        pass

    def event_callback_set(self, callback):
        self.callback = callback

    def event_listen(self, timeout=None):
        self.listening.set()
        self.stop_requested.wait()
        try:
            self.callback(MagicMock())
        except pulsectl.PulseLoopStop:
            pass

    def event_listen_stop(self):
        self.stop_requested.set()


def test_stop_returns_if_event_arrives_at_the_same_time():
    pulse = PulseWithEventDuringStop()
    with patch.object(volume.pulsectl, 'Pulse', return_value=pulse):
        monitor = volume.PulseMonitor()

    with patch.object(monitor, '_handle_event'):
        monitor.start()
        assert pulse.listening.wait(timeout=2)
        stopper = threading.Thread(target=monitor.stop, daemon=True)
        stopper.start()
        stopper.join(timeout=2)

    assert not monitor.is_alive()
    assert not stopper.is_alive(), 'stop() is still waiting for the monitor thread, which has already ended'
