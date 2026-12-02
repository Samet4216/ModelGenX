"""Uzun işlemler için iptal edilebilir ortak ilerleme penceresi."""

import tkinter as tk
from tkinter import ttk

from ortak.arayuz import pencereyi_ortala


class IlerlemePenceresi:
    def __init__(self, ebeveyn, baslik="İşlem Yapılıyor", maksimum=100):
        self.iptal_edildi = False
        self.ebeveyn = ebeveyn
        self.pencere = None

        has_host = (
            getattr(ebeveyn, "panel_host", None) is not None
            or getattr(ebeveyn, "_panel_host", None) is not None
        )
        if not has_host and ebeveyn is not None:
            try:
                self.pencere = tk.Toplevel(ebeveyn)
                self.pencere.title(baslik)
                self.pencere.geometry("400x150")
                self.pencere.resizable(False, False)
                self.pencere.transient(ebeveyn)
                self.pencere.protocol("WM_DELETE_WINDOW", self.iptal_et)

                self.mesaj_degiskeni = tk.StringVar(value="Lütfen bekleyin...")
                self.mesaj_etiketi = tk.Label(
                    self.pencere,
                    textvariable=self.mesaj_degiskeni,
                    font=("Segoe UI", 10),
                    wraplength=380,
                )
                self.mesaj_etiketi.pack(pady=(15, 10))
                self.ilerleme = ttk.Progressbar(
                    self.pencere,
                    orient="horizontal",
                    length=360,
                    mode="determinate",
                    maximum=maksimum,
                )
                self.ilerleme.pack(pady=5)
                self.btn_iptal = ttk.Button(
                    self.pencere,
                    text="İptal Et",
                    command=self.iptal_et,
                )
                self.btn_iptal.pack(pady=10)
                pencereyi_ortala(self.pencere, ebeveyn)
            except Exception:
                self.pencere = None

    def _arayuzde(self, callback, *args):
        if self.ebeveyn:
            try:
                self.ebeveyn.after(0, callback, *args)
            except Exception:
                pass
        else:
            try:
                callback(*args)
            except Exception:
                pass

    def _guncelle_safe(self, deger, mesaj):
        if self.pencere is None:
            return
        try:
            if mesaj and hasattr(self, "mesaj_degiskeni"):
                self.mesaj_degiskeni.set(mesaj)
            if hasattr(self, "ilerleme"):
                self.ilerleme["value"] = deger
        except Exception:
            pass

    def guncelle(self, deger, mesaj=None):
        self._arayuzde(self._guncelle_safe, deger, mesaj)

    def iptal_et(self):
        self.iptal_edildi = True
        self._arayuzde(self._iptal_safe)

    def _iptal_safe(self):
        if self.pencere is None:
            return
        try:
            if hasattr(self, "mesaj_degiskeni"):
                self.mesaj_degiskeni.set("İptal ediliyor, lütfen bekleyin...")
            if hasattr(self, "btn_iptal"):
                self.btn_iptal.config(state="disabled")
        except Exception:
            pass

    def kapat(self):
        self._arayuzde(self._kapat_safe)

    def _kapat_safe(self):
        if self.pencere is None:
            return
        try:
            self.pencere.grab_release()
            self.pencere.destroy()
        except Exception:
            pass
