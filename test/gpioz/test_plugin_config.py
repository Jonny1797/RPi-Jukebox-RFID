"""Tests for building GPIO devices from the configuration file"""
import sys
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
    import components.gpio.gpioz.plugin as gpioz


@pytest.mark.parametrize('section, build_all', [('output_devices', gpioz._build_all_output_devices),
                                                ('input_devices', gpioz._build_all_input_devices)])
def test_section_without_entries_is_ignored(section, build_all):
    """A section header with all entries removed is loaded from YAML as None"""
    gpioz.cfg_gpio.config_dict({section: None})
    build_all()
