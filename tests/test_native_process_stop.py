"""Native process cleanup tolerates Darwin's transient signal denial only after the leader exited."""
import os
import signal
import subprocess
import sys

import pytest

from prosaic_runtime import native_process

pytestmark = pytest.mark.skipif(os.name != 'posix', reason='POSIX process groups')


def exited_leader():
    process = subprocess.Popen([sys.executable, '-c', 'pass'], start_new_session=True)
    process.wait()
    return process


def patched_killpg(monkeypatch, replies):
    calls = []
    real = os.killpg

    def killpg(pid, sig):
        calls.append(sig)
        reply = replies.pop(0) if replies else None
        if reply is None:
            return real(pid, sig)
        raise reply
    monkeypatch.setattr(native_process.os, 'killpg', killpg)
    return calls


@pytest.mark.parametrize('settled', [ProcessLookupError(), None])
def test_an_exited_leader_whose_group_briefly_denies_signals_is_stopped(monkeypatch, settled):
    process = exited_leader()
    calls = patched_killpg(monkeypatch, [PermissionError('denied'), PermissionError('denied'), settled])
    native_process._stop(process)
    assert calls[:3] == [signal.SIGTERM] * 3 and calls[-1] == signal.SIGKILL


def test_a_denial_that_outlasts_the_allowance_is_raised(monkeypatch):
    process = exited_leader()
    denial = PermissionError('denied')
    monkeypatch.setattr(native_process, '_GROUP_SETTLE_S', .05)
    calls = patched_killpg(monkeypatch, [denial] + [PermissionError('again')] * 1000)
    with pytest.raises(PermissionError) as caught:
        native_process._stop(process)
    assert caught.value is denial and len(calls) > 1


def test_an_exiting_leader_is_reaped_and_its_group_signalled_again(monkeypatch):
    # The CI case: output ended, the leader is still exiting when cleanup is denied.
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(.2)'], start_new_session=True)
    calls = patched_killpg(monkeypatch, [PermissionError('denied')])
    native_process._stop(process)
    assert process.returncode == 0 and calls[0] == signal.SIGTERM and len(calls) >= 2


def test_a_denial_while_the_leader_keeps_running_is_raised(monkeypatch):
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True)
    try:
        denial = PermissionError('denied')
        monkeypatch.setattr(native_process, '_GROUP_SETTLE_S', .05)
        calls = patched_killpg(monkeypatch, [denial])
        with pytest.raises(PermissionError) as caught:
            native_process._stop(process)
        assert caught.value is denial and calls == [signal.SIGTERM]
    finally:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def test_a_quick_native_run_succeeds_when_cleanup_is_briefly_denied(monkeypatch, tmp_path):
    script = tmp_path / 'agent'
    script.write_text(f'#!{sys.executable}\nimport sys\nsys.stdin.read()\nprint(\'{{"type": "result"}}\')\n')
    script.chmod(0o755)
    patched_killpg(monkeypatch, [PermissionError('denied')])
    outcome = native_process.run_process(
        [str(script)], 'task', cwd=tmp_path, env=dict(os.environ),
        deadline=native_process.time.monotonic() + 10, max_output_bytes=4096, on_message=lambda message: None)
    assert outcome.returncode == 0 and outcome.failure is None
