"""Tests for the shuffle handling of cards that start a music folder"""
import sys
import threading
from unittest.mock import MagicMock, patch

import pytest

import jukebox.plugs as plugin
from components.rpc_command_alias import cmd_alias_definitions


def dummy_decorator(*args, **kwargs):
    if args and callable(args[0]):
        return args[0]
    return lambda func: func


# ZMQ is not needed here and may not be available
sys.modules['jukebox.publishing'] = MagicMock()

# The plugin decorators only work while the plugin system loads a package
with patch.multiple(plugin, register=dummy_decorator, initialize=dummy_decorator,
                    finalize=dummy_decorator, atexit=dummy_decorator, tag=dummy_decorator):
    import components.playermpd as playermpd


@pytest.fixture
def player():
    # Skip the constructor: it needs a running MPD
    player = playermpd.PlayerMPD.__new__(playermpd.PlayerMPD)
    player.mpd_client = MagicMock()
    player.mpd_lock = threading.RLock()
    player.music_player_status = {'player_status': {'last_played_folder': ''}, 'audio_folder_status': {}}
    player.second_swipe_action = player.play
    with patch.object(playermpd, 'play_card_callbacks', MagicMock(), create=True), \
            patch.object(playermpd.playlistgenerator, 'PlaylistCollector') as collector, \
            patch.object(playermpd.components.player, 'get_music_library_path', return_value='/music'):
        collector.return_value.__iter__.side_effect = lambda: iter(['a.mp3', 'b.mp3'])
        yield player


def called_commands(player):
    return [(c[0], *c[1]) for c in player.mpd_client.method_calls]


def test_random_card_enables_shuffle_before_playback(player):
    player.play_card_random('folder')
    assert called_commands(player) == [('random', 1), ('clear',), ('addid', 'a.mp3'), ('addid', 'b.mp3'), ('play',)]


def test_normal_card_disables_shuffle_before_playback(player):
    player.play_card('folder')
    assert called_commands(player) == [('random', 0), ('clear',), ('addid', 'a.mp3'), ('addid', 'b.mp3'), ('play',)]


@pytest.mark.parametrize('method', ['play_card', 'play_card_random'])
def test_second_swipe_only_resumes(player, method):
    getattr(player, method)('folder')
    player.mpd_client.reset_mock()
    getattr(player, method)('folder')
    assert called_commands(player) == [('play',)]


def test_normal_card_after_random_card_plays_in_order(player):
    player.play_card_random('folder')
    player.mpd_client.reset_mock()
    player.play_card('other')
    assert called_commands(player)[0] == ('random', 0)


def test_alias_points_to_existing_method():
    alias = cmd_alias_definitions['play_card_random']
    assert (alias['package'], alias['plugin']) == ('player', 'ctrl')
    assert callable(getattr(playermpd.PlayerMPD, alias['method']))
    # The card removal action must stay active, or the music does not pause
    assert 'ignore_card_removal_action' not in alias
