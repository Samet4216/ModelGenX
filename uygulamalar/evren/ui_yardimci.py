"""EVREN UI Fabrika Yardımcıları, Arka Plan Çalıştırıcı ve Ortak Canlı İndirici."""
from __future__ import annotations
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional
from ortak.arayuz import pencereyi_ortala
from uygulamalar.evren.sabitler import (
    BG_ENTRY,
    BG_KART,
    BG_KUTU,
    BG_PANEL,
    BORDER,
    FG_DANGER,
    FG_METIN,
    FG_MUTED,
    FG_SUCCESS,
    FG_VURGU,
)
def kart_olustur(
    parent: tk.Misc,
    bg: str = BG_KART,
    border: str = BORDER,
    padx: int = 14,
    pady: int = 12,
    **kw: Any,
) -> tk.Frame:
    """Standart EVREN kenarlıklı kart çerçevesi oluşturur."""
    return tk.Frame(
        parent,
        bg=bg,
        padx=padx,
        pady=pady,
        bd=1,
        relief="flat",
        highlightthickness=1,
        highlightbackground=border,
        **kw,
    )
def buton_olustur(
    parent: tk.Misc,
    text: str,
    command: Optional[Callable[[], Any]] = None,
    bg: str = BG_KUTU,
    fg: str = FG_METIN,
    hover_bg: Optional[str] = None,
    font: tuple = ("Segoe UI", 9, "bold"),
    padx: int = 12,
    pady: int = 6,
    **kw: Any,
) -> tk.Button:
    """Standart EVREN düz buton oluşturur ve isteğe bağlı hover efekti bağlar."""
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=hover_bg or bg,
        activeforeground=fg,
        relief="flat",
        bd=0,
        cursor="hand2",
        font=font,
        padx=padx,
        pady=pady,
        **kw,
    )
    if hover_bg:
        btn.bind("<Enter>", lambda _e: btn.config(bg=hover_bg))
        btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
    return btn
def kpi_karti_olustur(
    parent: tk.Misc,
    baslik: str,
    deger: str = "-",
    renk: str = FG_VURGU,
) -> tuple[tk.Frame, tk.Label]:
    """Başlık + büyük değer gösteren KPI kartı oluşturur; (kart, deger_label) döner."""
    kart = kart_olustur(parent, padx=12, pady=10)
    tk.Label(kart, text=baslik, bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
    lbl_val = tk.Label(kart, text=deger, bg=BG_KART, fg=renk, font=("Segoe UI", 14, "bold"))
    lbl_val.pack(anchor="w", pady=(2, 0))
    return kart, lbl_val
def form_alani_olustur(
    parent: tk.Misc,
    alanlar: list[dict[str, Any]],
) -> dict[str, tk.Variable]:
    """Veri odaklı (data-driven) form satırları üretir ve {key: tk.Variable} sözlüğü döner."""
    vars_map: dict[str, tk.Variable] = {}
    for spec in alanlar:
        key = spec["key"]
        row = tk.Frame(parent, bg=BG_KART)
        row.pack(fill="x", pady=4)
        tk.Label(
            row,
            text=spec.get("label", key),
            bg=BG_KART,
            fg=FG_METIN,
            font=("Segoe UI", 9),
            width=spec.get("label_width", 22),
            anchor="w",
        ).pack(side="left")
        tip = spec.get("type", "str")
        default = spec.get("default", "")
        if tip == "bool":
            var: tk.Variable = tk.BooleanVar(value=bool(default))
            tk.Checkbutton(
                row, variable=var, bg=BG_KART, fg=FG_METIN,
                selectcolor=BG_ENTRY, activebackground=BG_KART,
            ).pack(side="left")
        elif tip == "choice":
            var = tk.StringVar(value=str(default))
            ttk.Combobox(
                row, textvariable=var, values=spec.get("choices", ()),
                state="readonly", width=spec.get("width", 24),
            ).pack(side="left", fill="x", expand=True)
        else:
            var = tk.StringVar(value=str(default))
            tk.Entry(
                row, textvariable=var, bg=BG_ENTRY, fg=FG_METIN,
                insertbackground=FG_METIN, relief="flat",
                highlightthickness=1, highlightbackground=BORDER,
            ).pack(side="left", fill="x", expand=True, ipady=4)
        vars_map[key] = var
    return vars_map
def arkaplanda_calistir(
    widget: tk.Misc,
    fn: Callable[[], Any],
    on_ok: Optional[Callable[[Any], Any]] = None,
    on_err: Optional[Callable[[Exception], Any]] = None,
) -> threading.Thread:
    """Bir işlevi arka plan thread'inde çalıştırır; sonucu güvenle Tk ana thread'ine aktarır."""
    def _worker():
        try:
            res = fn()
            if on_ok is not None:
                def _deliver_ok():
                    try:
                        if widget.winfo_exists():
                            on_ok(res)
                    except Exception:
                        pass
                widget.after(0, _deliver_ok)
        except Exception as exc:
            if on_err is not None:
                err_obj = exc
                def _deliver_err():
                    try:
                        if widget.winfo_exists():
                            on_err(err_obj)
                    except Exception:
                        pass
                widget.after(0, _deliver_err)
    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t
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
        kart = kart_olustur(self.win, padx=20, pady=16)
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
            if on_bitti:
                on_bitti(res)
        def _err(exc: Exception):
            if self.win.winfo_exists():
                self.win.destroy()
            if on_hata and not self.iptal_event.is_set():
                on_hata(exc)
        arkaplanda_calistir(self.win, lambda: indirme_fn(_prog, self.iptal_event), on_ok=_ok, on_err=_err)
    def _iptal_et(self):
        self.iptal_event.set()
        if self.win.winfo_exists():
            self.win.destroy()
