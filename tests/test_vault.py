import multiprocessing
import os
import stat
from concurrent.futures import ThreadPoolExecutor

import pytest

from local_agent_hub import vault


def _write(args):
    folder, n = args
    vault.Vault(folder).set("test", "race", f"k{n}", "v")


def test_parallel_threads_keep_every_write(tmp_path):
    v = vault.Vault(tmp_path)
    v.set("test", "demo", "old", "keep me")
    with ThreadPoolExecutor(20) as pool:
        list(pool.map(lambda n: v.set("test", "race", f"k{n}", "v"), range(60)))
    assert len(v._content()["secrets"]["race"]) == 60
    assert v._content()["secrets"]["demo"] == {"old": "keep me"}


def test_parallel_processes_keep_every_write(tmp_path):
    with multiprocessing.get_context("spawn").Pool(4) as pool:
        pool.map(_write, [(tmp_path, n) for n in range(40)], chunksize=1)
    assert len(vault.Vault(tmp_path)._content()["secrets"]["race"]) == 40


def test_failed_save_leaves_the_old_file_intact(tmp_path):
    v = vault.Vault(tmp_path)
    v.set("test", "s", "k", "good")
    with pytest.raises(UnicodeEncodeError):
        v.set("test", "s", "k", "\ud800")
    assert v._content()["secrets"] == {"s": {"k": "good"}}
    assert [p.name for p in tmp_path.glob("*.tmp")] == []


def test_every_change_keeps_a_private_backup_of_the_previous_version(tmp_path):
    v = vault.Vault(tmp_path)
    v.set("test", "s", "k", "one")
    v.set("test", "s", "k", "two")
    v.delete_section("test", "s")
    backups = sorted((tmp_path / "backups").glob("secrets-*.md"))
    assert "k: one" in backups[0].read_text()
    assert "k: two" in backups[-1].read_text()
    assert all(stat.S_IMODE(b.stat().st_mode) == 0o600 for b in backups)
    assert stat.S_IMODE((tmp_path / "backups").stat().st_mode) == 0o700


def test_only_the_newest_backups_are_kept(tmp_path):
    v = vault.Vault(tmp_path, keep=3)
    for n in range(8):
        v.set("test", "s", "k", f"v{n}")
    texts = [b.read_text() for b in sorted((tmp_path / "backups").glob("secrets-*.md"))]
    assert len(texts) == 3 and "v6" in texts[-1]


def test_zero_turns_backups_off(tmp_path):
    v = vault.Vault(tmp_path, keep=0)
    v.set("test", "s", "k", "a")
    v.set("test", "s", "k", "b")
    assert not (tmp_path / "backups").exists()


def test_store_file_is_private_even_with_an_open_umask(tmp_path):
    old = os.umask(0)
    try:
        v = vault.Vault(tmp_path / "new")
        v.set("test", "s", "k", "v")
    finally:
        os.umask(old)
    assert stat.S_IMODE(v.file.stat().st_mode) == 0o600
    assert stat.S_IMODE((tmp_path / "new").stat().st_mode) == 0o700


def test_symlinked_store_stays_a_symlink(tmp_path):
    real = tmp_path / "real.md"
    real.write_text("## s\nk: v\n")
    folder = tmp_path / "d"
    folder.mkdir()
    (folder / "secrets.md").symlink_to(real)
    vault.Vault(folder).set("test", "s", "k2", "v2")
    assert (folder / "secrets.md").is_symlink()
    assert "k2: v2" in real.read_text()
