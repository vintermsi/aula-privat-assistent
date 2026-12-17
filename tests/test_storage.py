import asyncio
import stat
import sys

import pytest

from aula_privat.storage import ProtectedFileTokenStorage

DATA = {"tokens": {"access_token": "a", "refresh_token": "r"}, "cookies": {"c": "1"}}


def test_roundtrip(tmp_path):
    storage = ProtectedFileTokenStorage(tmp_path / "data" / "login.bin")
    assert asyncio.run(storage.load()) is None
    asyncio.run(storage.save(DATA))
    assert asyncio.run(storage.load()) == DATA
    assert asyncio.run(storage.clear()) is True
    assert asyncio.run(storage.load()) is None
    assert asyncio.run(storage.clear()) is False


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX-rettigheder")
def test_only_owner_can_read(tmp_path):
    storage = ProtectedFileTokenStorage(tmp_path / "login.bin")
    storage.save_sync(DATA)
    assert stat.S_IMODE(storage.path.stat().st_mode) == 0o600


def test_garbage_is_ignored(tmp_path):
    path = tmp_path / "login.bin"
    path.write_bytes(b"not a token file")
    assert ProtectedFileTokenStorage(path).load_sync() is None
    path.write_bytes(b"APA1P{not json")
    assert ProtectedFileTokenStorage(path).load_sync() is None


@pytest.mark.skipif(sys.platform == "win32", reason="kun relevant uden for Windows")
def test_windows_encrypted_file_cannot_be_read_elsewhere(tmp_path):
    path = tmp_path / "login.bin"
    path.write_bytes(b"APA1D\x01\x02\x03")
    assert ProtectedFileTokenStorage(path).load_sync() is None


def test_windows_falls_back_when_encryption_fails(tmp_path, monkeypatch):
    from aula_privat import storage as storage_module

    def broken(_data):
        raise OSError("DPAPI ikke tilgængelig")

    monkeypatch.setattr(storage_module.sys, "platform", "win32")
    monkeypatch.setattr(storage_module, "_protect", broken)
    store = ProtectedFileTokenStorage(tmp_path / "login.bin")
    store.save_sync(DATA)
    assert store.path.read_bytes().startswith(b"APA1P")
    assert store.load_sync() == DATA


def test_windows_uses_encryption_when_it_works(tmp_path, monkeypatch):
    from aula_privat import storage as storage_module

    monkeypatch.setattr(storage_module.sys, "platform", "win32")
    monkeypatch.setattr(storage_module, "_protect", lambda data: data[::-1])
    monkeypatch.setattr(storage_module, "_unprotect", lambda data: data[::-1])
    store = ProtectedFileTokenStorage(tmp_path / "login.bin")
    store.save_sync(DATA)
    assert store.path.read_bytes().startswith(b"APA1D")
    assert store.load_sync() == DATA
