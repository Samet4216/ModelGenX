"""Menü modüllerini gecikmeli ve thread-güvenli yükler."""

import importlib.util
import sys
import threading
from importlib import import_module

from arayuz.menu import menu_ogelerini_dolas


class ModulYukleyici:
    def __init__(self):
        self._cache = {}
        self._kilit = threading.Lock()

    def kullanilabilir_mi(self, modul_adi):
        try: return importlib.util.find_spec(modul_adi) is not None
        except (ImportError, ModuleNotFoundError, AttributeError): return False

    def cacheden_al(self, modul_adi):
        with self._kilit: return self._cache.get(modul_adi)

    def yukle(self, modul_adi):
        mevcut = self.cacheden_al(modul_adi)
        if mevcut is not None: return mevcut
        modul = import_module(modul_adi)
        with self._kilit: return self._cache.setdefault(modul_adi, modul)

    def sifirla(self, modul_adi):
        """Tamamlanan modülün önbelleğini ve Python modül referansını temizler."""
        with self._kilit:
            self._cache.pop(modul_adi, None)

        silinecekler = [
            ad for ad in tuple(sys.modules)
            if ad == modul_adi or ad.startswith(f"{modul_adi}.")
        ]
        for ad in silinecekler:
            sys.modules.pop(ad, None)
        importlib.invalidate_caches()

    def onceden_yukle(self, menu_data):
        import time
        toplam = 0
        yuklenen = 0
        for oge in menu_ogelerini_dolas(menu_data):
            toplam += 1
            modul_adi = oge.get("module", "")
            if not modul_adi or not self.kullanilabilir_mi(modul_adi): continue
            try:
                self.yukle(modul_adi)
                yuklenen += 1
                # GIL ve islemciyi ana arayuze birakmak icin kisa mola ver (kasma/donma engeli)
                time.sleep(0.12)
            except Exception: continue
        return yuklenen, toplam
