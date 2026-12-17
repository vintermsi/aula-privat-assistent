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
