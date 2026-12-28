"""The vault when something else happens at the same moment, or when a file is damaged."""

import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time

import pytest

from secrets_webui import client as tool
from secrets_webui import crypto, vault

PASSWORD, OTHER = "correct horse battery", "another password"


@pytest.fixture
def filled(tmp_path):
    v = vault.Vault(tmp_path / "vault")
    for n in range(4):
        v.set("test", "shop", "key", f"VALUE{n}")
    return v


@pytest.mark.parametrize("when", ["before", "after"])
def test_a_damaged_log_does_not_lock_anyone_out(filled, when):
    if when == "after":
        filled.protect("test", PASSWORD)
        filled.lock("test")
    with open(filled.log.file, "ab") as log:
        log.write(b'{"at": "2026\xff\xfe\n')
    if when == "before":
        filled.protect("test", PASSWORD)
        filled.lock("test")
    filled.unlock("test", PASSWORD)
    assert filled.read("test", "shop", "key") == "VALUE3"
    assert "read" in [e["what"] for e in filled.log.read()]


def test_a_full_disk_does_not_stop_unlocking(filled, monkeypatch):
    filled.protect("test", PASSWORD)
    filled.lock("test")
    with pytest.raises(vault.WrongPassword):
        filled.unlock("test", "wrong")  # leaves a line that unlocking wants to encrypt

    def full(*args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(vault, "write_private", full)
    filled.unlock("test", PASSWORD)
    assert filled.read("test", "shop", "key") == "VALUE3"


def test_a_full_disk_does_not_keep_the_readable_file(filled, monkeypatch):
    real, left = vault.write_private, [1]

    def full_after_the_vault(*args):
        left[0] -= 1
        if left[0] < 0:
            raise OSError(28, "No space left on device")
        real(*args)

    with monkeypatch.context() as broken:
        broken.setattr(vault, "write_private", full_after_the_vault)
        filled.protect("test", PASSWORD)
    assert not filled.file.exists()
    assert filled.plain_copies()  # the backups are still readable, and the page says so
    filled.lock("test")
    filled.unlock("test", PASSWORD)
    assert filled.plain_copies() == [] and len(filled.versions()) == 3


@pytest.mark.parametrize("action", ["unprotect", "change_password"])
@pytest.mark.parametrize("moment", range(1, 8))
def test_locking_waits_for_a_running_change(filled, monkeypatch, action, moment):
    """Ask for a lock at the start of write number `moment` and while the password is checked."""
    filled.protect("test", PASSWORD)
    left, waiting = [moment], []

    def lock():
        with contextlib.suppress(vault.Conflict):  # the password may be gone by the time it is our turn
            filled.lock("other")

    def interrupted(real):
        def run(*args):
            left[0] -= 1
            if left[0] == 0:
                waiting.append(threading.Thread(target=lock))
                waiting[0].start()
                time.sleep(0.05)
            return real(*args)
        return run

    with monkeypatch.context() as busy:
        busy.setattr(vault, "write_private", interrupted(vault.write_private))
        busy.setattr(crypto, "lock_key", interrupted(crypto.lock_key))
        busy.setattr(crypto, "unlock_key", interrupted(crypto.unlock_key))
        if action == "unprotect":
            filled.unprotect("test", PASSWORD)
        else:
            filled.change_password("test", PASSWORD, OTHER)
        for thread in waiting:
            thread.join(5)
            assert not thread.is_alive()
    if action == "change_password":
        filled.unlock("test", OTHER)
    assert filled.read("test", "shop", "key") == "VALUE3"
    assert len(filled.versions()) == 3


def test_reading_while_someone_locks_says_locked(filled):
    filled.protect("test", PASSWORD)
    stop, wrong = threading.Event(), []

    def read():
        while not stop.is_set():
            try:
                filled.read("test", "shop", "key")
                filled.versions()
                filled.log.read()
            except vault.Locked:
                pass
            except Exception as err:
                wrong.append(repr(err))
                return

    readers = [threading.Thread(target=read) for _ in range(3)]
    for r in readers:
        r.start()
    for _ in range(25):
        filled.lock("test")
        filled.unlock("test", PASSWORD)
    stop.set()
    for r in readers:
        r.join(5)
    assert wrong == []


def test_restoring_with_backups_off_keeps_the_other_versions(filled):
    filled.set_preferences("test", backups=0)
    filled.restore("test", filled.versions()[-1]["id"])
    assert filled.read("test", "shop", "key") == "VALUE0"
    assert len(filled.versions()) == 4


# --------------------------------------------------------------- commands


def test_a_chatty_background_process_does_not_outlast_the_timeout():
    out, start = [], time.monotonic()
    code = tool.run(["sh", "-c", "(for i in $(seq 200); do echo x; sleep 0.1; done) & echo ready"], {}, {}, out.append, out.append, timeout=2)
    assert code == 0 and "ready" in "".join(out)
    assert time.monotonic() - start < 9
    time.sleep(0.3)
    count = len(out)
    time.sleep(0.5)
    assert len(out) == count  # and nothing piles up afterwards


def test_an_ignored_hangup_stays_ignored():
    code = ("import signal, os, time\nfrom secrets_webui.client import tidy_stop\nsignal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
            "with tidy_stop():\n    os.kill(os.getpid(), signal.SIGHUP)\n    time.sleep(0.1)\nprint('finished')")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=10)
    assert (done.returncode, done.stdout.strip()) == (0, "finished")


def test_a_second_stop_signal_still_ends_a_stubborn_command(tmp_path):
    code = ("import json, sys\nfrom secrets_webui.client import run, tidy_stop\n"
            "with tidy_stop():\n    run(json.loads(sys.argv[1]), {}, {}, print, print)")
    pid = tmp_path / "pid"
    command = ["sh", "-c", f"trap '' TERM HUP; echo $$ > {pid}; while :; do sleep 0.1; done"]
    proc = subprocess.Popen([sys.executable, "-c", code, json.dumps(command)])
    while not pid.exists() or not pid.read_text().strip():
        time.sleep(0.05)
    proc.send_signal(signal.SIGTERM)
    time.sleep(0.5)
    proc.send_signal(signal.SIGTERM)
    proc.wait(8)
    time.sleep(0.2)
    with pytest.raises(ProcessLookupError):
        os.kill(int(pid.read_text()), 0)
