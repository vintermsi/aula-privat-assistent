"""Gemmer dit Aula-login beskyttet på din egen computer.

På Windows krypteres loginnet med Windows' egen beskyttelse (DPAPI), så det kun
kan læses af din Windows-bruger på denne computer. På Mac og Linux gemmes det i
en fil, som kun din bruger må læse.
"""

import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

from aula.token_storage import TokenStorage

_MAGIC = b"APA1"
_DPAPI = b"D"
_PLAIN = b"P"
_ENTROPY = b"aula-privat-assistent"
_LOGGER = logging.getLogger(__name__)


class ProtectedFileTokenStorage(TokenStorage):
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    async def load(self) -> dict[str, Any] | None:
        return await asyncio.to_thread(self.load_sync)

    async def save(self, data: dict[str, Any]) -> None:
        await asyncio.to_thread(self.save_sync, data)

    async def clear(self) -> bool:
        return await asyncio.to_thread(self.clear_sync)

    def exists(self) -> bool:
        return self._path.is_file()

    def load_sync(self) -> dict[str, Any] | None:
        try:
            blob = self._path.read_bytes()
        except OSError:
            return None
        if not blob.startswith(_MAGIC) or len(blob) < 5:
            return None
        mode, payload = blob[4:5], blob[5:]
        try:
            if mode == _DPAPI:
                payload = _unprotect(payload)
            elif mode != _PLAIN:
                return None
            data = json.loads(payload.decode("utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict) or "tokens" not in data:
            return None
        return data

    def save_sync(self, data: dict[str, Any]) -> None:
        payload = json.dumps(data).encode("utf-8")
        blob = _MAGIC + _PLAIN + payload
        if sys.platform == "win32":
            try:
                blob = _MAGIC + _DPAPI + _protect(payload)
            except (OSError, AttributeError, ValueError) as e:
                # Hellere et login, der virker, end intet login. Mappen under
                # %LOCALAPPDATA% kan i forvejen kun læses af din egen Windows-bruger.
                _LOGGER.warning("Windows-kryptering fejlede (%s); gemmer uden", type(e).__name__)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(blob)
        os.replace(tmp, self._path)
        if sys.platform != "win32":
            os.chmod(self._path, 0o600)

    def clear_sync(self) -> bool:
        try:
            self._path.unlink()
        except FileNotFoundError:
            return False
        return True


# --- Windows DPAPI --------------------------------------------------------------


def _blob_api():
    import ctypes
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    sig = [
        ctypes.POINTER(DataBlob),
        wintypes.LPCWSTR,
        ctypes.POINTER(DataBlob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(DataBlob),
    ]
    crypt32.CryptProtectData.argtypes = sig
    crypt32.CryptProtectData.restype = wintypes.BOOL
    unprotect_sig = list(sig)
    unprotect_sig[1] = ctypes.POINTER(wintypes.LPWSTR)
    crypt32.CryptUnprotectData.argtypes = unprotect_sig
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    return ctypes, DataBlob, crypt32, kernel32


def _make_blob(ctypes, DataBlob, data: bytes):
    buf = ctypes.create_string_buffer(data, len(data))
    return DataBlob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _protect(data: bytes) -> bytes:
    ctypes, DataBlob, crypt32, kernel32 = _blob_api()
    blob_in, _keep_in = _make_blob(ctypes, DataBlob, data)
    entropy, _keep_entropy = _make_blob(ctypes, DataBlob, _ENTROPY)
    blob_out = DataBlob()
    ok = crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        "Aula Privat Assistent",
        ctypes.byref(entropy),
        None,
        None,
        0x01,  # CRYPTPROTECT_UI_FORBIDDEN
        ctypes.byref(blob_out),
    )
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def _unprotect(data: bytes) -> bytes:
    if sys.platform != "win32":
        raise OSError("Loginnet er krypteret på en anden computer.")
    ctypes, DataBlob, crypt32, kernel32 = _blob_api()
    blob_in, _keep_in = _make_blob(ctypes, DataBlob, data)
    entropy, _keep_entropy = _make_blob(ctypes, DataBlob, _ENTROPY)
    blob_out = DataBlob()
    ok = crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        ctypes.byref(entropy),
        None,
        None,
        0x01,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))
