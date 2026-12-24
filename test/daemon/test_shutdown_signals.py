"""Tests for a clean stop of the Jukebox service

The tests run in separate processes, because they are about real signals and real process IDs
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# systemd may deliver a second SIGTERM while the handler is still busy with the first one.
# Simulate this by raising the second signal from within the first log call of the handler
SECOND_SIGNAL_DURING_FIRST = """
import signal
import sys
import time
from unittest.mock import MagicMock

# ZMQ is not needed here and may not be available
sys.modules['jukebox.publishing'] = MagicMock()
sys.modules['jukebox.rpc.server'] = MagicMock()
import jukebox.daemon as daemon

box = daemon.JukeBox.__new__(daemon.JukeBox)
daemon.JukeBox.__init__(box, sys.argv[1], False)
box.exit_gracefully = lambda esignal, timeout: print('CLOSED DOWN', flush=True)

pending = [signal.SIGTERM]


def log_and_interrupt(msg):
    if pending:
        signal.raise_signal(pending.pop())


daemon.logger.debug = log_and_interrupt
signal.raise_signal(signal.SIGTERM)
time.sleep(0.2)
print('STILL RUNNING', flush=True)
"""


def test_second_sigterm_does_not_prevent_shutdown(tmp_path):
    config = tmp_path / 'jukebox.yaml'
    config.write_text('system:\n  box_name: Test\n')

    result = subprocess.run([sys.executable, '-c', SECOND_SIGNAL_DURING_FIRST, str(config)],
                            cwd=tmp_path, env={**os.environ, 'PYTHONPATH': str(PROJECT_ROOT / 'src' / 'jukebox')},
                            capture_output=True, text=True, timeout=30)

    assert 'CLOSED DOWN' in result.stdout, result.stderr
    assert 'STILL RUNNING' not in result.stdout
    assert result.returncode == 0


def test_run_script_is_replaced_by_python_process(tmp_path):
    """With a remaining shell as parent process, systemd sends SIGTERM twice to the Python process"""
    shutil.copy(PROJECT_ROOT / 'run_jukebox.sh', tmp_path)
    venv_bin = tmp_path / '.venv' / 'bin'
    venv_bin.mkdir(parents=True)
    (venv_bin / 'python').symlink_to(sys.executable)
    (venv_bin / 'activate').write_text(f'export PATH="{venv_bin}:$PATH"\n')
    app_dir = tmp_path / 'src' / 'jukebox'
    app_dir.mkdir(parents=True)
    (app_dir / 'run_jukebox.py').write_text('import os\nprint(os.getpid())\n')

    process = subprocess.Popen(['bash', str(tmp_path / 'run_jukebox.sh')], stdout=subprocess.PIPE, text=True)
    stdout, _ = process.communicate(timeout=30)

    assert int(stdout) == process.pid
