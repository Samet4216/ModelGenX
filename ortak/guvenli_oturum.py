"""Windows kullanicisina bagli sifreli ekip oturumu deposu."""

import ctypes
import hashlib
import os
import tempfile
from ctypes import wintypes
from pathlib import Path


class _VeriBlogu(ctypes.Structure): _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


class WindowsOturumDeposu:
    """Refresh token'i Windows DPAPI ile yalnizca gecerli kullaniciya acar."""

    def __init__(self, klasor=None):
        if os.name != "nt": raise RuntimeError("Windows guvenli oturum deposu kullanilamaz.")
        yerel = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        self.klasor = Path(klasor) if klasor else Path(yerel) / "Poyraz Dataset Generator" / "oturum"
        self._crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        for fonksiyon in (self._crypt32.CryptProtectData, self._crypt32.CryptUnprotectData):
            fonksiyon.argtypes = [
                ctypes.POINTER(_VeriBlogu), wintypes.LPCWSTR,
                ctypes.POINTER(_VeriBlogu), ctypes.c_void_p, ctypes.c_void_p,
                wintypes.DWORD, ctypes.POINTER(_VeriBlogu),
            ]
            fonksiyon.restype = wintypes.BOOL
        self._kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        self._kernel32.LocalFree.restype = ctypes.c_void_p

    def _yol(self, servis, kullanici):
        kimlik = hashlib.sha256(f"{servis}:{kullanici}".encode()).hexdigest()
        return self.klasor / f"{kimlik}.bin"

    def _donustur(self, veri, sifrele):
        tampon = ctypes.create_string_buffer(veri)
        kaynak = _VeriBlogu(len(veri), ctypes.cast(tampon, ctypes.POINTER(ctypes.c_ubyte)))
        sonuc = _VeriBlogu()
        fonksiyon = self._crypt32.CryptProtectData if sifrele else self._crypt32.CryptUnprotectData
        if not fonksiyon(ctypes.byref(kaynak), None, None, None, None, 0x1, ctypes.byref(sonuc)):
            hata = ctypes.get_last_error()
            if not (sifrele and hata == 2 and fonksiyon(
                ctypes.byref(kaynak), None, None, None, None, 0x5, ctypes.byref(sonuc)
            )):
                raise ctypes.WinError(ctypes.get_last_error() if sifrele and hata == 2 else hata)
        try: return ctypes.string_at(sonuc.pbData, sonuc.cbData)
        finally: self._kernel32.LocalFree(sonuc.pbData)

    def get_password(self, servis, kullanici):
        yol = self._yol(servis, kullanici)
        return self._donustur(yol.read_bytes(), False).decode() if yol.exists() else None

    def set_password(self, servis, kullanici, deger):
        self.klasor.mkdir(parents=True, exist_ok=True)
        sifreli = self._donustur(deger.encode(), True)
        gecici = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.klasor, delete=False) as dosya:
                gecici = Path(dosya.name)
                dosya.write(sifreli)
            os.replace(gecici, self._yol(servis, kullanici))
        finally:
            if gecici: gecici.unlink(missing_ok=True)

    def delete_password(self, servis, kullanici): self._yol(servis, kullanici).unlink(missing_ok=True)
