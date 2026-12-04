"""EVREN UI Fabrika Yardımcıları ve Ortak Canlı İndirici (ortak/ üzerinden)."""

from __future__ import annotations

import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional

from ortak.arayuz import duz_buton as buton_olustur, kart_olustur, pencereyi_ortala
from ortak.arkaplan import arkaplanda_calistir
from uygulamalar.evren.sabitler import (
    BG_KART,
    BG_PANEL,
    BORDER,
    FG_DANGER,
    FG_METIN,
    FG_MUTED,
    FG_SUCCESS,
    FG_VURGU,
)


def kpi_karti_olustur(
    parent: tk.Misc,
    baslik: str,
    deger: str = "-",
    renk: str = FG_VURGU,
) -> tuple[tk.Frame, tk.Label]:
    """Başlık + büyük değer gösteren KPI kartı oluşturur; (kart, deger_label) döner."""
    kart = kart_olustur(parent, bg=BG_KART, border=BORDER, padx=12, pady=10)
    tk.Label(kart, text=baslik, bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
    lbl_val = tk.Label(kart, text=deger, bg=BG_KART, fg=renk, font=("Segoe UI", 14, "bold"))
    lbl_val.pack(anchor="w", pady=(2, 0))
    return kart, lbl_val


class CanliIndiriciPenceresi:
    """Model ve Veri Seti indirmeleri için ortak canlı ilerleme / hız / ETA / iptal penceresi."""

    def __init__(
        self,
        parent: tk.Misc,
        baslik: str,
        alt_baslik: str,
        indirme_fn: Callable[[Callable[[int, int], None], threading.Event], Any],
        on_bitti: Optional[Callable[[Any], None]] = None,
        on_hata: Optional[Callable[[Exception], None]] = None,
    ):
        self.parent = parent
        self.iptal_event = threading.Event()
        self._baslangic = time.monotonic()

        self.win = tk.Toplevel(parent)
        self.win.title(baslik)
        self.win.geometry("500x210")
        self.win.resizable(False, False)
        self.win.configure(bg=BG_PANEL)
        self.win.transient(parent)
        pencereyi_ortala(self.win, parent)

        kart = kart_olustur(self.win, bg=BG_KART, border=BORDER, padx=20, pady=16)
        kart.pack(fill="both", expand=True, padx=12, pady=12)

        tk.Label(kart, text=baslik, bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        tk.Label(kart, text=alt_baslik, bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(2, 10))

        self.pb = ttk.Progressbar(kart, mode="determinate", maximum=100)
        self.pb.pack(fill="x", pady=(0, 8))

        self.lbl_durum = tk.Label(kart, text="Bağlanıyor...", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9))
        self.lbl_durum.pack(anchor="w")

        alt = tk.Frame(kart, bg=BG_KART)
        alt.pack(fill="x", pady=(12, 0))
        self.btn_iptal = buton_olustur(alt, "İptal Et", command=self._iptal_et, bg=FG_DANGER, fg="#ffffff")
        self.btn_iptal.pack(side="right")

        self.win.protocol("WM_DELETE_WINDOW", self._iptal_et)

        def _prog(indirilen: int, toplam: int):
            gecen = max(time.monotonic() - self._baslangic, 0.01)
            hiz_mb = (indirilen / (1024 * 1024)) / gecen
            yuzde = (indirilen * 100.0 / toplam) if toplam > 0 else 0.0
            eta_sn = int((toplam - indirilen) / (indirilen / gecen)) if indirilen > 0 and toplam > indirilen else 0
            metin = (
                f"%{yuzde:.1f}  ·  {indirilen / (1024 * 1024):.1f} / {toplam / (1024 * 1024):.1f} MB"
                f"  ·  {hiz_mb:.1f} MB/sn  ·  ~{eta_sn}sn"
                if toplam > 0
                else f"{indirilen / (1024 * 1024):.1f} MB  ·  {hiz_mb:.1f} MB/sn"
            )
            def _u():
                if self.win.winfo_exists():
                    self.pb["value"] = min(100.0, yuzde)
                    self.lbl_durum.config(text=metin)
            self.win.after(0, _u)

        def _ok(res: Any):
            if self.win.winfo_exists():
                self.pb["value"] = 100
                self.lbl_durum.config(text="✔ İndirme tamamlandı!", fg=FG_SUCCESS)
                self.win.after(500, self.win.destroy)
            if on_bitti: on_bitti(res)

        def _err(exc: Exception):
            if self.win.winfo_exists(): self.win.destroy()
            if on_hata and not self.iptal_event.is_set(): on_hata(exc)

        arkaplanda_calistir(self.win, lambda: indirme_fn(_prog, self.iptal_event), on_ok=_ok, on_err=_err)

    def _iptal_et(self):
        self.iptal_event.set()
        if self.win.winfo_exists(): self.win.destroy()
