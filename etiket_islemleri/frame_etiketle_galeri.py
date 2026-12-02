"""Frame Etiketle 2.0 — 4 Kova Veri Seti Galerisi, Zoom'lu Hızlı Düzenleyici ve Video-Gruplu Paketleme Sihirbazı."""

from __future__ import annotations

import os
import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageTk

from etiket_islemleri.frame_etiketle_motor import yolo_txt_oku, yolo_txt_yaz
from etiket_islemleri.frame_etiketle_oturum import (
    ESKI_INCELEME_KLASORU,
    IMG_EXTS,
    KOVA_KLASORLERI,
    disa_aktar_veriseti,
    kare_kova_tasi,
    meta_oku,
)
from etiket_islemleri.frame_etiketle_triage import roi_crop_gorsel_olustur
from ortak.arayuz import pencereyi_ortala

BG_PANEL = "#030712"
BG_KUTU = "#0b1728"
BG_KART = "#071426"
BG_KART_HOVER = "#0e223d"
BORDER_KART = "#152a45"
PURPLE_BASE = "#7c3aed"
PURPLE_INACTIVE = "#0c1b2f"


def _etiket_yolunu_bul(resim_yolu: Path) -> Path:
    """Bir görselin karşılık gelen YOLO .txt etiket dosyasını bulur."""
    if resim_yolu.parent.name.lower() == "images":
        return resim_yolu.parent.parent / "labels" / f"{resim_yolu.stem}.txt"
    ayni_dizin = resim_yolu.with_suffix(".txt")
    if ayni_dizin.exists():
        return ayni_dizin
    ust_lbl = resim_yolu.parent / "labels" / f"{resim_yolu.stem}.txt"
    if ust_lbl.parent.exists():
        return ust_lbl
    return ayni_dizin


def _kutu_sayisi_oku(lbl_yolu: Path) -> int:
    if not lbl_yolu.is_file():
        return 0
    try:
        say = 0
        with open(str(lbl_yolu), "r", encoding="utf-8") as f:
            for satir in f:
                if len(satir.strip().split()) >= 5:
                    say += 1
        return say
    except Exception:
        return 0


class GaleriKareDuzenlePenceresi:
    """Galeriden tıklanan bir kareyi Zoom + Karantina + Hard Negative destekleriyle düzenleyen modal pencere."""

    def __init__(
        self,
        parent: tk.Widget,
        ogeler: List[Dict],
        baslangic_idx: int,
        cikis_kok: Optional[Path],
        on_degisiklik: Optional[Callable[[], None]] = None,
    ):
        self.parent = parent
        self.ogeler = ogeler
        self.idx = max(0, min(baslangic_idx, len(ogeler) - 1))
        self.cikis_kok = cikis_kok
        self.on_degisiklik = on_degisiklik
        self._degisti = False

        self.aktif_tespitler: List[Dict] = []
        self.secili_kutu: Optional[int] = None
        self._pil_img: Optional[Image.Image] = None
        self._tk_img: Optional[ImageTk.PhotoImage] = None
        self._orig_w = 1
        self._orig_h = 1
        self._base_olcek = 1.0
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._olcek = 1.0
        self._rx = 0.0
        self._ry = 0.0
        self._cizim_bas: Optional[Tuple[int, int]] = None
        self._pan_bas: Optional[Tuple[int, int]] = None
        self._pan_orig: Tuple[float, float] = (0.0, 0.0)
        self._cizim_id = None

        self.win = tk.Toplevel(parent)
        self.win.title("Galeri Kare Düzenleyici")
        self.win.configure(bg=BG_PANEL)
        self.win.geometry("1040x740")
        self.win.transient(parent.winfo_toplevel())
        self.win.grab_set()
        pencereyi_ortala(self.win, parent.winfo_toplevel())
        self.win.protocol("WM_DELETE_WINDOW", self._kapat)

        self._kur()
        self._kare_yukle()

    def _kur(self):
        self.win.columnconfigure(0, weight=1)
        self.win.rowconfigure(1, weight=1)

        # Üst Bar
        ust = tk.Frame(
            self.win, bg=BG_KUTU, padx=14, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        ust.grid(row=0, column=0, sticky="ew", padx=10, pady=(10, 6))

        self.lbl_baslik = tk.Label(ust, text="", bg=BG_KUTU, fg="white", font=("Segoe UI", 10, "bold"))
        self.lbl_baslik.pack(side="left")

        self.lbl_kategori = tk.Label(ust, text="", bg="#064e3b", fg="#6ee7b7", font=("Segoe UI", 8, "bold"), padx=8, pady=2)
        self.lbl_kategori.pack(side="left", padx=10)

        tk.Button(
            ust, text="✕ Kapat (ESC)", bg="#1e293b", activebackground="#334155",
            fg="#cbd5e1", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._kapat,
        ).pack(side="right")

        tk.Button(
            ust, text="⊡ Sığdır (R)", bg="#1e293b", activebackground="#334155",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=4,
            command=self._zoom_sifirla,
        ).pack(side="right", padx=(0, 6))

        # Tuval
        tuval_wrap = tk.Frame(
            self.win, bg="#050c17", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        tuval_wrap.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 6))
        tuval_wrap.columnconfigure(0, weight=1)
        tuval_wrap.rowconfigure(0, weight=1)

        self.tuval = tk.Canvas(tuval_wrap, bg="#030712", highlightthickness=0, bd=0, cursor="crosshair")
        self.tuval.grid(row=0, column=0, sticky="nsew")
        self.tuval.bind("<ButtonPress-1>", self._fare_basildi)
        self.tuval.bind("<B1-Motion>", self._fare_surukle)
        self.tuval.bind("<ButtonRelease-1>", self._fare_birakildi)
        self.tuval.bind("<ButtonPress-3>", self._pan_basla)
        self.tuval.bind("<B3-Motion>", self._pan_surukle)
        self.tuval.bind("<ButtonRelease-3>", self._pan_bitir)
        self.tuval.bind("<MouseWheel>", self._mousewheel_zoom)
        self.tuval.bind("<Button-4>", self._mousewheel_zoom)
        self.tuval.bind("<Button-5>", self._mousewheel_zoom)
        self.tuval.bind("<Configure>", lambda _e: self._ciz())

        # Alt Bar
        alt = tk.Frame(
            self.win, bg=BG_KUTU, padx=12, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        alt.grid(row=2, column=0, sticky="ew", padx=10, pady=(0, 10))

        tk.Button(
            alt, text="◀ Önceki (A)", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self._onceki,
        ).pack(side="left", padx=(0, 4))

        tk.Button(
            alt, text="Sonraki (D) ▶", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self._sonraki,
        ).pack(side="left", padx=(0, 10))

        tk.Label(alt, text="Sınıf:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left", padx=(4, 4))
        self.sinif_var = tk.StringVar(value="0")
        tk.Spinbox(
            alt, from_=0, to=999, textvariable=self.sinif_var, width=4,
            bg="#05101d", fg="#38bdf8", insertbackground="white", relief="flat", bd=0,
            font=("Segoe UI", 9, "bold"), highlightthickness=1, highlightbackground="#1e3a5f",
        ).pack(side="left", padx=(0, 8))

        tk.Button(
            alt, text="🗑️ Kutuyu Sil (Del)", bg="#3f1418", activebackground="#5a1a21",
            fg="#fca5a5", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=5,
            command=self._secili_sil,
        ).pack(side="left", padx=(0, 4))

        tk.Button(
            alt, text="🧹 Temizle", bg="#1e293b", activebackground="#334155",
            fg="#cbd5e1", font=("Segoe UI", 8), relief="flat", bd=0, cursor="hand2", padx=8, pady=5,
            command=self._tumunu_sil,
        ).pack(side="left")

        self.btn_kaydet = tk.Button(
            alt, text="✔ Kaydet & Onayla (SPACE)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=5,
            command=self._kaydet,
        )
        self.btn_kaydet.pack(side="right")

        tk.Button(
            alt, text="🚫 Hard Negative (N)", bg="#7c2d12", activebackground="#b45309",
            fg="#fed7aa", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self._hard_negative_yap,
        ).pack(side="right", padx=(0, 6))

        tk.Button(
            alt, text="📦 Karantina (X)", bg="#451217", activebackground="#7f1d1d",
            fg="#fca5a5", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self._kareyi_karantinaya_al,
        ).pack(side="right", padx=(0, 6))

        self.win.bind("<Escape>", lambda _e: self._kapat())
        self.win.bind("<Delete>", self._key_guard(self._secili_sil))
        self.win.bind("<space>", self._key_guard(self._kaydet))
        self.win.bind("<a>", self._key_guard(self._onceki))
        self.win.bind("<d>", self._key_guard(self._sonraki))
        self.win.bind("<n>", self._key_guard(self._hard_negative_yap))
        self.win.bind("<x>", self._key_guard(self._kareyi_karantinaya_al))
        self.win.bind("<r>", self._key_guard(self._zoom_sifirla))
        self.win.bind("<Left>", self._key_guard(self._onceki))
        self.win.bind("<Right>", self._key_guard(self._sonraki))

    def _key_guard(self, fn):
        def _h(event):
            if isinstance(event.widget, (tk.Entry, tk.Spinbox)):
                return
            fn()
            return "break"
        return _h

    def _kare_yukle(self):
        if not self.ogeler or self.idx < 0 or self.idx >= len(self.ogeler):
            self._kapat()
            return

        oge = self.ogeler[self.idx]
        resim_yolu: Path = oge["resim"]
        lbl_yolu: Path = oge["etiket"]
        kat = oge["kategori"]

        self.lbl_baslik.config(text=f"{self.idx + 1} / {len(self.ogeler)}  ·  {resim_yolu.name}")
        kat_etiket = {
            "inceleme": ("⚠️ İnceleme Kuyruğu", "#451a03", "#fbbf24"),
            "negatif": ("🚫 Arka Plan (Negatif)", "#3b1706", "#fdba74"),
            "karantina": ("📦 Karantina", "#3f1418", "#fca5a5"),
        }.get(kat, ("✅ Doğrulanmış", "#064e3b", "#6ee7b7"))
        self.lbl_kategori.config(text=kat_etiket[0], bg=kat_etiket[1], fg=kat_etiket[2])

        try:
            with Image.open(str(resim_yolu)) as fp:
                self._orig_w, self._orig_h = fp.size
                self._pil_img = fp.convert("RGB")
        except Exception:
            self._pil_img = None
            return

        ham = yolo_txt_oku(lbl_yolu, self._orig_w, self._orig_h)
        self.aktif_tespitler = []
        for t in ham:
            if "xyxy" in t:
                x1, y1, x2, y2 = t["xyxy"]
            else:
                x1, y1 = t.get("x1", 0), t.get("y1", 0)
                x2, y2 = t.get("x2", 0), t.get("y2", 0)
            cid = int(t.get("cls", t.get("class_id", 0)))
            self.aktif_tespitler.append({
                "xyxy": [min(float(x1), float(x2)), min(float(y1), float(y2)), max(float(x1), float(x2)), max(float(y1), float(y2))],
                "cls": cid,
                "conf": float(t.get("conf", 1.0)),
            })
        self.secili_kutu = None
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.win.after_idle(self._ciz)

    def _mousewheel_zoom(self, event):
        if not self._pil_img:
            return
        carpan = 1.25 if (getattr(event, "delta", 0) > 0 or getattr(event, "num", 0) == 4) else 0.80
        yeni_z = max(0.5, min(10.0, self._zoom * carpan))
        tw = max(1, self.tuval.winfo_width())
        th = max(1, self.tuval.winfo_height())
        ix = (float(event.x) - self._rx) / max(1e-6, self._olcek)
        iy = (float(event.y) - self._ry) / max(1e-6, self._olcek)
        self._zoom = yeni_z
        olcek_yeni = self._base_olcek * self._zoom
        self._pan_x = (float(event.x) - ix * olcek_yeni) - (tw - self._orig_w * olcek_yeni) / 2.0
        self._pan_y = (float(event.y) - iy * olcek_yeni) - (th - self._orig_h * olcek_yeni) / 2.0
        self._ciz()

    def _zoom_sifirla(self):
        self._zoom = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._ciz()

    def _pan_basla(self, event):
        self._pan_bas = (event.x, event.y)
        self._pan_orig = (self._pan_x, self._pan_y)

    def _pan_surukle(self, event):
        if not self._pan_bas:
            return
        self._pan_x = self._pan_orig[0] + (event.x - self._pan_bas[0])
        self._pan_y = self._pan_orig[1] + (event.y - self._pan_bas[1])
        self._ciz()

    def _pan_bitir(self, _event):
        self._pan_bas = None

    def _ciz(self):
        if not self._pil_img or not self.tuval.winfo_exists():
            return
        tw = self.tuval.winfo_width()
        th = self.tuval.winfo_height()
        if tw < 40 or th < 40:
            return

        self.tuval.delete("all")
        self._base_olcek = max(0.01, min((tw - 20) / self._orig_w, (th - 20) / self._orig_h))
        self._olcek = self._base_olcek * self._zoom
        self._rx = (tw - self._orig_w * self._olcek) / 2.0 + self._pan_x
        self._ry = (th - self._orig_h * self._olcek) / 2.0 + self._pan_y

        vx1 = max(0.0, (0.0 - self._rx) / self._olcek)
        vy1 = max(0.0, (0.0 - self._ry) / self._olcek)
        vx2 = min(float(self._orig_w), (tw - self._rx) / self._olcek)
        vy2 = min(float(self._orig_h), (th - self._ry) / self._olcek)

        if vx2 > vx1 + 1 and vy2 > vy1 + 1:
            cx1, cy1 = int(vx1), int(vy1)
            cx2, cy2 = min(self._orig_w, int(vx2) + 1), min(self._orig_h, int(vy2) + 1)
            parca = self._pil_img.crop((cx1, cy1, cx2, cy2))
            gw = max(1, int(round((cx2 - cx1) * self._olcek)))
            gh = max(1, int(round((cy2 - cy1) * self._olcek)))
            resample = getattr(Image, "Resampling", Image).LANCZOS if self._zoom <= 3.0 else getattr(Image, "Resampling", Image).BILINEAR
            self._tk_img = ImageTk.PhotoImage(parca.resize((gw, gh), resample))
            self.tuval.create_image(self._rx + cx1 * self._olcek, self._ry + cy1 * self._olcek, anchor="nw", image=self._tk_img)

        for i, k in enumerate(self.aktif_tespitler):
            x1, y1, x2, y2 = k["xyxy"]
            dx1 = self._rx + x1 * self._olcek
            dy1 = self._ry + y1 * self._olcek
            dx2 = self._rx + x2 * self._olcek
            dy2 = self._ry + y2 * self._olcek

            secili = (i == self.secili_kutu)
            renk = "#f59e0b" if secili else "#10b981"
            self.tuval.create_rectangle(dx1, dy1, dx2, dy2, outline=renk, width=3 if secili else 2)
            txt = f"[{k['cls']}]"
            self.tuval.create_rectangle(dx1, max(0, dy1 - 16), dx1 + 28, dy1, fill=renk, outline="")
            self.tuval.create_text(dx1 + 3, max(0, dy1 - 16) + 1, anchor="nw", text=txt, fill="#030712", font=("Segoe UI", 8, "bold"))

    def _kutu_bul(self, cx: int, cy: int) -> Optional[int]:
        for i in reversed(range(len(self.aktif_tespitler))):
            x1, y1, x2, y2 = self.aktif_tespitler[i]["xyxy"]
            dx1 = self._rx + x1 * self._olcek
            dy1 = self._ry + y1 * self._olcek
            dx2 = self._rx + x2 * self._olcek
            dy2 = self._ry + y2 * self._olcek
            if (dx1 - 5) <= cx <= (dx2 + 5) and (dy1 - 5) <= cy <= (dy2 + 5):
                return i
        return None

    def _fare_basildi(self, event):
        bul = self._kutu_bul(event.x, event.y)
        if bul is not None:
            self.secili_kutu = bul
            self._ciz()
            return
        self.secili_kutu = None
        self._cizim_bas = (event.x, event.y)
        self._ciz()

    def _fare_surukle(self, event):
        if not self._cizim_bas:
            return
        x0, y0 = self._cizim_bas
        if self._cizim_id:
            self.tuval.delete(self._cizim_id)
        self._cizim_id = self.tuval.create_rectangle(x0, y0, event.x, event.y, outline="#38bdf8", width=2, dash=(4, 2))

    def _fare_birakildi(self, event):
        if not self._cizim_bas:
            return
        x0, y0 = self._cizim_bas
        self._cizim_bas = None
        if self._cizim_id:
            self.tuval.delete(self._cizim_id)
            self._cizim_id = None
        if abs(event.x - x0) < 6 or abs(event.y - y0) < 6:
            return
        ix1 = max(0.0, min(float(self._orig_w), (min(x0, event.x) - self._rx) / self._olcek))
        iy1 = max(0.0, min(float(self._orig_h), (min(y0, event.y) - self._ry) / self._olcek))
        ix2 = max(0.0, min(float(self._orig_w), (max(x0, event.x) - self._rx) / self._olcek))
        iy2 = max(0.0, min(float(self._orig_h), (max(y0, event.y) - self._ry) / self._olcek))
        try:
            cid = int(self.sinif_var.get())
        except Exception:
            cid = 0
        self.aktif_tespitler.append({"xyxy": [ix1, iy1, ix2, iy2], "cls": cid, "conf": 1.0})
        self.secili_kutu = len(self.aktif_tespitler) - 1
        self._ciz()

    def _secili_sil(self):
        if self.secili_kutu is not None and 0 <= self.secili_kutu < len(self.aktif_tespitler):
            del self.aktif_tespitler[self.secili_kutu]
            self.secili_kutu = None
            self._ciz()

    def _tumunu_sil(self):
        self.aktif_tespitler.clear()
        self.secili_kutu = None
        self._ciz()

    def _kova_tasi_ve_ilerle(self, hedef_kova: str, tespitler: Optional[List[Dict]]):
        if not self.ogeler:
            return
        oge = self.ogeler[self.idx]
        if self.cikis_kok and (self.cikis_kok / KOVA_KLASORLERI["emin"]).exists():
            kayit = kare_kova_tasi(
                resim_yolu=oge["resim"],
                kaynak_kova=oge["kategori"],
                hedef_kova=hedef_kova,
                cikis_kok=self.cikis_kok,
                guncel_tespitler=tespitler,
                img_w=self._orig_w,
                img_h=self._orig_h,
            )
            if kayit:
                oge["resim"] = Path(kayit["dst_img"])
                oge["etiket"] = Path(kayit["dst_lbl"])
                oge["kategori"] = hedef_kova
                oge["kutu_sayisi"] = len(tespitler) if tespitler is not None else 0
        else:
            if hedef_kova == "negatif":
                yolo_txt_yaz(oge["etiket"], [], self._orig_w, self._orig_h)
                oge["kutu_sayisi"] = 0
            elif tespitler is not None:
                yolo_txt_yaz(oge["etiket"], tespitler, self._orig_w, self._orig_h)
                oge["kutu_sayisi"] = len(tespitler)

        self._degisti = True
        if self.idx < len(self.ogeler) - 1:
            self.idx += 1
            self._kare_yukle()
        else:
            self._kapat()

    def _kaydet(self):
        self._kova_tasi_ve_ilerle("emin", self.aktif_tespitler)

    def _hard_negative_yap(self):
        self._kova_tasi_ve_ilerle("negatif", [])

    def _kareyi_karantinaya_al(self):
        self._kova_tasi_ve_ilerle("karantina", None)

    def _onceki(self):
        if self.idx > 0:
            self.idx -= 1
            self._kare_yukle()

    def _sonraki(self):
        if self.idx < len(self.ogeler) - 1:
            self.idx += 1
            self._kare_yukle()

    def _kapat(self):
        try:
            self.win.destroy()
        except Exception:
            pass
        if self._degisti and self.on_degisiklik:
            self.on_degisiklik()


class VeriSetiDisaAktarDiyalog:
    """Video-gruplu (sıfır veri sızıntısı), data.yaml + ZIP + tek tık EVREN aktarım sihirbazı."""

    def __init__(self, parent_widget: tk.Widget, cikis_kok: Path, sayilar: Dict[str, int], panel: Any = None):
        self.parent_widget = parent_widget
        self.cikis_kok = Path(cikis_kok)
        self.panel = panel
        self._son_sonuc: Optional[Dict[str, Any]] = None

        self.win = tk.Toplevel(parent_widget)
        self.win.title("📦 Veri Setini Paketle & EVREN'e Dışa Aktar")
        self.win.geometry("620x520")
        self.win.configure(bg=BG_PANEL)
        self.win.transient(parent_widget.winfo_toplevel())
        self.win.grab_set()
        pencereyi_ortala(self.win, parent_widget.winfo_toplevel())

        varsayilan_hedef = str(self.cikis_kok.parent / f"{self.cikis_kok.name}_Hazir_Dataset")
        self.hedef_var = tk.StringVar(value=varsayilan_hedef)
        self.train_var = tk.IntVar(value=70)
        self.val_var = tk.IntVar(value=20)
        self.test_var = tk.IntVar(value=10)
        self.neg_dahil_var = tk.BooleanVar(value=True)
        self.neg_limit_var = tk.StringVar(value="Tümü (Sınırsız)")
        self.gruplu_var = tk.BooleanVar(value=True)
        self.zip_var = tk.BooleanVar(value=True)

        self._kur(sayilar)

    def _kur(self, sayilar: Dict[str, int]):
        kok = tk.Frame(self.win, bg=BG_KUTU, padx=18, pady=16)
        kok.pack(fill="both", expand=True)
        kok.columnconfigure(0, weight=1)

        tk.Label(
            kok, text="📦  Veri Seti Paketleme & Sızıntısız Split Sihirbazı",
            bg=BG_KUTU, fg="#38bdf8", font=("Segoe UI", 12, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 8))

        ozet_txt = (
            f"✅ Doğrulanmış: {sayilar.get('emin', 0):,}   ·   "
            f"🚫 Arka Plan Negatif: {sayilar.get('negatif', 0):,}"
        )
        n_inc = sayilar.get("inceleme", 0)
        if n_inc > 0:
            ozet_txt += f"\n⚠️ İnceleme kuyruğunda hâlâ {n_inc:,} kare bekliyor (paketlemeye dahil edilmeyecek)."
        tk.Label(
            kok, text=ozet_txt, bg="#040b15", fg="#fbbf24" if n_inc > 0 else "#34d399",
            font=("Segoe UI", 9, "bold"), justify="left", anchor="w", padx=10, pady=8,
            highlightthickness=1, highlightbackground="#1b2f4a",
        ).pack(fill="x", pady=(0, 12))

        # Hedef klasör
        tk.Label(kok, text="Hedef Paket Klasörü:", bg=BG_KUTU, fg="#cbd5e1", font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        h_row = tk.Frame(kok, bg=BG_KUTU)
        h_row.pack(fill="x", pady=(4, 12))
        tk.Entry(
            h_row, textvariable=self.hedef_var, bg="#040b15", fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            highlightthickness=1, highlightbackground="#1b2f4a",
        ).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))
        tk.Button(
            h_row, text="📂 Seç", bg="#1e293b", fg="white", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=12, pady=5, command=self._hedef_sec,
        ).pack(side="right")

        # Split Oranları
        sp_frame = tk.Frame(kok, bg="#071426", padx=12, pady=10, highlightthickness=1, highlightbackground="#16324d")
        sp_frame.pack(fill="x", pady=(0, 10))
        tk.Label(sp_frame, text="Küme Dağılımı Oranları (Train / Val / Test %):", bg="#071426", fg="#38bdf8", font=("Segoe UI", 9, "bold")).pack(anchor="w", pady=(0, 6))

        sp_inputs = tk.Frame(sp_frame, bg="#071426")
        sp_inputs.pack(fill="x")
        for etiket, var in [("Train %:", self.train_var), ("Val %:", self.val_var), ("Test %:", self.test_var)]:
            tk.Label(sp_inputs, text=etiket, bg="#071426", fg="#cbd5e1", font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
            tk.Spinbox(
                sp_inputs, from_=0, to=100, textvariable=var, width=4,
                bg="#040b15", fg="#34d399", font=("Segoe UI", 9, "bold"), relief="flat",
                highlightthickness=1, highlightbackground="#1b2f4a",
            ).pack(side="left", padx=(0, 10))

        for t, v, te in [(70, 20, 10), (80, 20, 0), (100, 0, 0)]:
            tk.Button(
                sp_inputs, text=f"{t}/{v}/{te}", bg="#1e293b", fg="#7dd3fc",
                font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=7, pady=3,
                command=lambda a=t, b=v, c=te: (self.train_var.set(a), self.val_var.set(b), self.test_var.set(c)),
            ).pack(side="right", padx=2)

        # Seçenekler
        opt_frame = tk.Frame(kok, bg="#071426", padx=12, pady=10, highlightthickness=1, highlightbackground="#16324d")
        opt_frame.pack(fill="x", pady=(0, 12))

        neg_row = tk.Frame(opt_frame, bg="#071426")
        neg_row.pack(fill="x", pady=(0, 6))
        tk.Checkbutton(
            neg_row, text="Arka Plan Negatif (0-byte .txt) karelerini dahil et",
            variable=self.neg_dahil_var, bg="#071426", fg="#e2e8f0",
            selectcolor="#040b15", activebackground="#071426", activeforeground="white", font=("Segoe UI", 9),
        ).pack(side="left")

        ttk.Combobox(
            neg_row, textvariable=self.neg_limit_var,
            values=("Tümü (Sınırsız)", "Maks %10 (Önerilen)", "Maks %15", "Maks %25"),
            state="readonly", width=18, font=("Segoe UI", 8),
        ).pack(side="right")

        tk.Checkbutton(
            opt_frame, text="🔒 Video / Kaynak Gruplu Bölme (Ardışık karelerin farklı split'e sızmasını önle)",
            variable=self.gruplu_var, bg="#071426", fg="#34d399",
            selectcolor="#040b15", activebackground="#071426", activeforeground="#34d399", font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 4))

        tk.Checkbutton(
            opt_frame, text="🗜️ EVREN Uyumlu ZIP Arşivi Oluştur (.zip + data.yaml + classes.txt)",
            variable=self.zip_var, bg="#071426", fg="#e2e8f0",
            selectcolor="#040b15", activebackground="#071426", activeforeground="white", font=("Segoe UI", 9),
        ).pack(anchor="w")

        self.lbl_durum = tk.Label(kok, text="Hazır", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"), anchor="w")
        self.lbl_durum.pack(fill="x", pady=(0, 4))

        self.progress = ttk.Progressbar(kok, orient="horizontal", mode="determinate")
        self.progress.pack(fill="x", pady=(0, 12))

        alt_btns = tk.Frame(kok, bg=BG_KUTU)
        alt_btns.pack(fill="x")

        self.btn_paketle = tk.Button(
            alt_btns, text="🚀 Paketlemeyi Başlat", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 10, "bold"), relief="flat", bd=0, cursor="hand2", padx=16, pady=7,
            command=self._baslat,
        )
        self.btn_paketle.pack(side="left")

        self.btn_evren = tk.Button(
            alt_btns, text="☁️ EVREN'e Gönder", bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=14, pady=7,
            state="disabled", command=self._evrene_gonder,
        )
        self.btn_evren.pack(side="right", padx=(6, 0))

        self.btn_klasor_ac = tk.Button(
            alt_btns, text="📂 Klasörü Aç", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=7,
            state="disabled", command=self._klasor_ac,
        )
        self.btn_klasor_ac.pack(side="right")

    def _hedef_sec(self):
        yol = filedialog.askdirectory(parent=self.win, title="Paketlenecek Hedef Klasörü Seçin")
        if yol:
            self.hedef_var.set(yol)

    def _baslat(self):
        t_v, v_v, te_v = self.train_var.get(), self.val_var.get(), self.test_var.get()
        if (t_v + v_v + te_v) <= 0:
            messagebox.showwarning("Oran Hatası", "En az bir split oranı sıfırdan büyük olmalıdır.", parent=self.win)
            return

        limit_str = self.neg_limit_var.get()
        neg_limit = None
        if "%10" in limit_str:
            neg_limit = 0.10
        elif "%15" in limit_str:
            neg_limit = 0.15
        elif "%25" in limit_str:
            neg_limit = 0.25

        hedef_dizin = Path(self.hedef_var.get().strip())
        self.btn_paketle.config(state="disabled", text="⏳ Paketleniyor...")

        def _worker():
            try:
                sonuc = disa_aktar_veriseti(
                    cikis_kok=self.cikis_kok,
                    hedef_dizin=hedef_dizin,
                    train_oran=float(t_v),
                    val_oran=float(v_v),
                    test_oran=float(te_v),
                    negatif_dahil=self.neg_dahil_var.get(),
                    negatif_maks_oran=neg_limit,
                    gruplu_bolme=self.gruplu_var.get(),
                    zip_olustur=self.zip_var.get(),
                    ilerleme_cb=lambda tam, top, msj: self.win.after(
                        0, lambda: (self.progress.config(maximum=max(1, top), value=tam), self.lbl_durum.config(text=msj))
                    ),
                )

                def _bitti():
                    self._son_sonuc = sonuc
                    self.btn_paketle.config(state="normal", text="✅ Yeniden Paketle")
                    self.btn_klasor_ac.config(state="normal")
                    self.btn_evren.config(state="normal")
                    dag = sonuc["dagilim"]
                    dag_str = " / ".join(f"{k.upper()}: {v}" for k, v in dag.items())
                    self.lbl_durum.config(
                        text=f"✓ Tamamlandı! ({dag_str} · {sonuc['grup_sayisi']} video/grup)",
                        fg="#34d399",
                    )
                    messagebox.showinfo(
                        "Paketleme Tamamlandı",
                        f"Veri seti başarıyla paketlendi!\n\n"
                        f"• Dağılım: {dag_str}\n"
                        f"• Pozitif: {sonuc['pozitif']} | Negatif (Boş TXT): {sonuc['negatif']}\n"
                        f"• Video/Grup Sayısı: {sonuc['grup_sayisi']} (Sızıntısız)\n"
                        f"• Klasör: {sonuc['hedef_dizin']}\n"
                        + (f"• ZIP: {sonuc['zip_yolu']}" if sonuc["zip_yolu"] else ""),
                        parent=self.win,
                    )

                self.win.after(0, _bitti)
            except Exception as exc:
                self.win.after(
                    0,
                    lambda err=exc: (
                        self.btn_paketle.config(state="normal", text="🚀 Paketlemeyi Başlat"),
                        self.lbl_durum.config(text=f"Hata: {err}", fg="#f87171"),
                        messagebox.showerror("Paketleme Hatası", str(err), parent=self.win),
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()

    def _klasor_ac(self):
        if not self._son_sonuc:
            return
        d = self._son_sonuc["hedef_dizin"]
        if os.path.exists(d):
            if os.name == "nt":
                os.startfile(d)

    def _evrene_gonder(self):
        if not self._son_sonuc:
            return
        kaynak = self._son_sonuc.get("zip_yolu") or self._son_sonuc.get("hedef_dizin")
        if not kaynak:
            return
        try:
            from uygulamalar.evren_platformu import disaridan_veriseti_yukle
            top_app = self.parent_widget.winfo_toplevel()
            self.win.destroy()
            disaridan_veriseti_yukle(kaynak, parent_uygulama=top_app)
        except Exception as e:
            messagebox.showerror("EVREN Aktarım Hatası", f"EVREN modülü açılamadı:\n{e}", parent=self.win)


class FrameEtiketleGaleri:
    """4 kova (Doğrulanmış, Negatif, İnceleme, Karantina) destekli veri seti galerisi ve paketleme ekranı."""

    SAYFA_BOYUTU = 60

    def __init__(self, container: tk.Frame, panel: Any):
        self.container = container
        self.panel = panel

        self._aktif_dizin: Optional[Path] = None
        self._tum_ogeler: List[Dict] = []
        self._filtreli_ogeler: List[Dict] = []
        self._aktif_filtre = "tumu"  # "tumu" | "emin" | "negatif" | "inceleme" | "karantina"
        self._crop_modu = False
        self._sayfa = 0
        self._sutun_sayisi = 3
        self._render_token = 0
        self._tk_refs: List[ImageTk.PhotoImage] = []

        self._arayuz_olustur()

    def _arayuz_olustur(self):
        root = self.container
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        ust = tk.Frame(
            root, bg=BG_KUTU, padx=12, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        ust.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        flt_wrap = tk.Frame(ust, bg=BG_KUTU)
        flt_wrap.pack(side="left")

        self._flt_butonlar: Dict[str, tk.Button] = {}
        for anahtar, etiket in [
            ("tumu", "Tümü"),
            ("emin", "✅ Doğrulanmış"),
            ("negatif", "🚫 Negatif (Boş)"),
            ("inceleme", "⚠️ İnceleme"),
            ("karantina", "📦 Karantina"),
        ]:
            btn = tk.Button(
                flt_wrap,
                text=etiket,
                bg=PURPLE_BASE if anahtar == "tumu" else PURPLE_INACTIVE,
                fg="white" if anahtar == "tumu" else "#94a3b8",
                activebackground="#1e3a5f", activeforeground="white",
                font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=9, pady=4,
                command=lambda k=anahtar: self._filtre_degistir(k),
            )
            btn.pack(side="left", padx=(0, 4))
            self._flt_butonlar[anahtar] = btn

        sag_wrap = tk.Frame(ust, bg=BG_KUTU)
        sag_wrap.pack(side="right")

        self.btn_crop_toggle = tk.Button(
            sag_wrap, text="🖼️ Tam Kare", bg="#1e293b", activebackground="#0284c7", fg="#e0f2fe",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=4,
            command=self._crop_modu_degistir,
        )
        self.btn_crop_toggle.pack(side="left", padx=(0, 8))

        tk.Label(sag_wrap, text="Izgara:", bg=BG_KUTU, fg="#64748b", font=("Segoe UI", 8)).pack(side="left", padx=(0, 4))
        self._sutun_butonlar: Dict[int, tk.Button] = {}
        for s in (2, 3, 4, 5, 6):
            b = tk.Button(
                sag_wrap, text=f"{s}x",
                bg="#0284c7" if s == self._sutun_sayisi else "#0c1d2e",
                fg="white" if s == self._sutun_sayisi else "#94a3b8",
                font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=6, pady=3,
                command=lambda col=s: self._sutun_degistir(col),
            )
            b.pack(side="left", padx=1)
            self._sutun_butonlar[s] = b

        tk.Button(
            sag_wrap, text="📂 Klasör Seç", bg="#1e293b", activebackground="#334155",
            fg="#e2e8f0", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=9, pady=4,
            command=self._baska_klasor_sec,
        ).pack(side="left", padx=(8, 4))

        tk.Button(
            sag_wrap, text="🔄 Yenile", bg="#1e293b", activebackground="#334155",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=9, pady=4,
            command=self.tara,
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            sag_wrap, text="📦 Paketle & Dışa Aktar", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=4,
            command=self.disa_aktar_diyalogu_ac,
        ).pack(side="left")

        grid_wrap = tk.Frame(
            root, bg="#040b15", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        grid_wrap.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        grid_wrap.columnconfigure(0, weight=1)
        grid_wrap.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(grid_wrap, bg="#040b15", highlightthickness=0, bd=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        sc = ttk.Scrollbar(grid_wrap, orient="vertical", command=self.canvas.yview)
        sc.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=sc.set)

        self.ic_frame = tk.Frame(self.canvas, bg="#040b15")
        self._win_id = self.canvas.create_window((0, 0), window=self.ic_frame, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self._win_id, width=e.width))
        self.ic_frame.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.ic_frame.bind("<MouseWheel>", self._on_mousewheel)

        alt = tk.Frame(
            root, bg=BG_KUTU, padx=12, pady=6, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        alt.grid(row=2, column=0, sticky="ew")

        self.lbl_dizin = tk.Label(alt, text="", bg=BG_KUTU, fg="#64748b", font=("Consolas", 8))
        self.lbl_dizin.pack(side="left")

        sayfa_bar = tk.Frame(alt, bg=BG_KUTU)
        sayfa_bar.pack(side="right")

        self.btn_onceki_sayfa = tk.Button(
            sayfa_bar, text="◀ Önceki", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._onceki_sayfa,
        )
        self.btn_onceki_sayfa.pack(side="left", padx=(0, 8))

        self.lbl_sayfa = tk.Label(sayfa_bar, text="Sayfa 1 / 1", bg=BG_KUTU, fg="#e2e8f0", font=("Segoe UI", 9, "bold"))
        self.lbl_sayfa.pack(side="left", padx=4)

        self.btn_sonraki_sayfa = tk.Button(
            sayfa_bar, text="Sonraki ▶", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._sonraki_sayfa,
        )
        self.btn_sonraki_sayfa.pack(side="left", padx=(8, 0))

    def _on_mousewheel(self, event):
        if self.canvas and self.canvas.winfo_exists():
            delta = int(-1 * (event.delta / 120))
            self.canvas.yview_scroll(delta * 3, "units")

    def _crop_modu_degistir(self):
        self._crop_modu = not self._crop_modu
        self.btn_crop_toggle.config(
            text="🔍 3x Crop" if self._crop_modu else "🖼️ Tam Kare",
            bg="#0c4a6e" if self._crop_modu else "#1e293b",
        )
        self._sayfayi_ciz()

    def _baska_klasor_sec(self):
        yol = filedialog.askdirectory(
            parent=self.panel.dialog,
            title="Önizlenecek Veri Seti Klasörünü Seçin",
        )
        if yol:
            self._aktif_dizin = Path(yol)
            self._sayfa = 0
            self.tara()

    def _sutun_degistir(self, sutun: int):
        self._sutun_sayisi = sutun
        for s, b in self._sutun_butonlar.items():
            b.config(bg="#0284c7" if s == sutun else "#0c1d2e", fg="white" if s == sutun else "#94a3b8")
        self._sayfayi_ciz()

    def _filtre_degistir(self, filtre: str):
        self._aktif_filtre = filtre
        self._sayfa = 0
        for k, b in self._flt_butonlar.items():
            b.config(bg=PURPLE_BASE if k == filtre else PURPLE_INACTIVE, fg="white" if k == filtre else "#94a3b8")
        self._filtre_uygula()
        self._sayfayi_ciz()

    def _cikis_kok_bul(self) -> Optional[Path]:
        if self._aktif_dizin is not None:
            return self._aktif_dizin
        cikis_metin = self.panel.cikis_var.get().strip() if hasattr(self.panel, "cikis_var") else ""
        return Path(cikis_metin) if cikis_metin else getattr(self.panel, "_son_cikis_dizini", None)

    def tara(self, ozel_dizin: Optional[Path] = None):
        if ozel_dizin is not None:
            self._aktif_dizin = Path(ozel_dizin)
        elif self._aktif_dizin is None:
            cikis_metin = self.panel.cikis_var.get().strip() if hasattr(self.panel, "cikis_var") else ""
            self._aktif_dizin = Path(cikis_metin) if cikis_metin else getattr(self.panel, "_son_cikis_dizini", None)

        self._tum_ogeler = []
        dizin = self._aktif_dizin

        if dizin and dizin.exists():
            self.lbl_dizin.config(text=f"📁 {dizin}")
            kova_tanimlari = [
                ("emin", dizin / KOVA_KLASORLERI["emin"] / "images"),
                ("negatif", dizin / KOVA_KLASORLERI["negatif"] / "images"),
                ("inceleme", dizin / KOVA_KLASORLERI["inceleme"] / "images"),
                ("inceleme", dizin / ESKI_INCELEME_KLASORU / "images"),
                ("karantina", dizin / KOVA_KLASORLERI["karantina"] / "images"),
            ]
            kova_var = any(d.is_dir() for _k, d in kova_tanimlari)

            if kova_var:
                for kat_kod, img_dir in kova_tanimlari:
                    if not img_dir.is_dir():
                        continue
                    for p in sorted(img_dir.glob("*")):
                        if p.is_file() and p.suffix.lower() in IMG_EXTS:
                            lbl = _etiket_yolunu_bul(p)
                            meta_p = p.parent.parent / "meta" / f"{p.stem}.json"
                            self._tum_ogeler.append({
                                "resim": p,
                                "etiket": lbl,
                                "meta": meta_oku(meta_p),
                                "kategori": kat_kod,
                                "kutu_sayisi": _kutu_sayisi_oku(lbl),
                            })
            else:
                tarama_koku = (dizin / "images") if (dizin / "images").is_dir() else dizin
                for p in sorted(tarama_koku.glob("*")):
                    if p.is_file() and p.suffix.lower() in IMG_EXTS:
                        lbl = _etiket_yolunu_bul(p)
                        ks = _kutu_sayisi_oku(lbl)
                        self._tum_ogeler.append({
                            "resim": p,
                            "etiket": lbl,
                            "meta": {},
                            "kategori": "emin" if ks > 0 else "negatif",
                            "kutu_sayisi": ks,
                        })
        else:
            self.lbl_dizin.config(text="Henüz klasör seçilmedi")

        self._filtre_sayaclarini_guncelle()
        self._filtre_uygula()
        self._sayfayi_ciz()

    def _filtre_sayaclarini_guncelle(self):
        n_tumu = len(self._tum_ogeler)
        n_emin = sum(1 for o in self._tum_ogeler if o["kategori"] == "emin")
        n_neg = sum(1 for o in self._tum_ogeler if o["kategori"] == "negatif")
        n_inc = sum(1 for o in self._tum_ogeler if o["kategori"] == "inceleme")
        n_kar = sum(1 for o in self._tum_ogeler if o["kategori"] == "karantina")

        self._flt_butonlar["tumu"].config(text=f"Tümü ({n_tumu:,})")
        self._flt_butonlar["emin"].config(text=f"✅ Doğrulanmış ({n_emin:,})")
        self._flt_butonlar["negatif"].config(text=f"🚫 Negatif ({n_neg:,})")
        self._flt_butonlar["inceleme"].config(text=f"⚠️ İnceleme ({n_inc:,})")
        self._flt_butonlar["karantina"].config(text=f"📦 Karantina ({n_kar:,})")

        if hasattr(self.panel, "sayaclari_guncelle"):
            self.panel.sayaclari_guncelle(n_inc)

    def _filtre_uygula(self):
        f = self._aktif_filtre
        if f == "tumu":
            self._filtreli_ogeler = list(self._tum_ogeler)
        else:
            self._filtreli_ogeler = [o for o in self._tum_ogeler if o["kategori"] == f]

    def _sayfayi_ciz(self):
        self._render_token += 1
        token = self._render_token
        self._tk_refs.clear()

        for w in self.ic_frame.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass

        toplam = len(self._filtreli_ogeler)
        if toplam == 0:
            self.lbl_sayfa.config(text="0 Görsel")
            self.btn_onceki_sayfa.config(state="disabled")
            self.btn_sonraki_sayfa.config(state="disabled")
            tk.Label(
                self.ic_frame,
                text="Görüntülenecek görsel bulunamadı.\nÜstten '📂 Klasör Seç' ile herhangi bir veri setini açabilir veya etiketleme başlatabilirsiniz.",
                bg="#040b15", fg="#64748b", font=("Segoe UI", 10, "bold"), justify="center", pady=60,
            ).pack(fill="x", expand=True)
            return

        toplam_sayfa = max(1, (toplam + self.SAYFA_BOYUTU - 1) // self.SAYFA_BOYUTU)
        self._sayfa = max(0, min(self._sayfa, toplam_sayfa - 1))

        bas = self._sayfa * self.SAYFA_BOYUTU
        bit = min(toplam, bas + self.SAYFA_BOYUTU)
        sayfa_ogeleri = self._filtreli_ogeler[bas:bit]

        self.lbl_sayfa.config(text=f"Sayfa {self._sayfa + 1} / {toplam_sayfa}  ({bas + 1}–{bit} / {toplam:,})")
        self.btn_onceki_sayfa.config(state="normal" if self._sayfa > 0 else "disabled")
        self.btn_sonraki_sayfa.config(state="normal" if self._sayfa < toplam_sayfa - 1 else "disabled")
        self.canvas.yview_moveto(0)

        sutun = self._sutun_sayisi
        for c in range(sutun):
            self.ic_frame.columnconfigure(c, weight=1, uniform="galeri_col")

        thumb_w, thumb_h = {
            2: (440, 290),
            3: (320, 215),
            4: (240, 160),
            5: (185, 125),
            6: (150, 105),
        }.get(sutun, (320, 215))

        kart_hedefleri: List[Tuple[Dict, tk.Label, tk.Label]] = []
        for idx_lokal, oge in enumerate(sayfa_ogeleri):
            r = idx_lokal // sutun
            c = idx_lokal % sutun
            genel_idx = bas + idx_lokal
            kat = oge["kategori"]
            kenar = {
                "inceleme": "#b45309",
                "negatif": "#c2410c",
                "karantina": "#7f1d1d",
            }.get(kat, BORDER_KART)

            kart = tk.Frame(
                self.ic_frame, bg=BG_KART, bd=1, relief="flat",
                highlightthickness=1, highlightbackground=kenar, padx=5, pady=5, cursor="hand2",
            )
            kart.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)

            lbl_img = tk.Label(
                kart, text="⏳", bg="#040b15", fg="#334155",
                width=thumb_w // 8, height=thumb_h // 18, cursor="hand2",
            )
            lbl_img.pack(fill="x")

            alt_satir = tk.Frame(kart, bg=BG_KART, cursor="hand2")
            alt_satir.pack(fill="x", pady=(4, 0))

            kisa_ad = oge["resim"].name
            if len(kisa_ad) > 20:
                kisa_ad = kisa_ad[:17] + "..."
            lbl_ad = tk.Label(alt_satir, text=kisa_ad, bg=BG_KART, fg="#cbd5e1", font=("Segoe UI", 8), anchor="w", cursor="hand2")
            lbl_ad.pack(side="left", fill="x", expand=True)

            k_sayi = oge["kutu_sayisi"]
            rozet_fg = "#fbbf24" if kat == "inceleme" else ("#34d399" if kat == "emin" and k_sayi > 0 else ("#fb923c" if kat == "negatif" else "#f87171"))
            rozet_txt = f"✈️ {k_sayi}" if k_sayi > 0 else ("🚫 Boş" if kat == "negatif" else "⬜ 0")
            lbl_kutu = tk.Label(
                alt_satir, text=rozet_txt,
                bg=BG_KART, fg=rozet_fg, font=("Segoe UI", 8, "bold"), cursor="hand2",
            )
            lbl_kutu.pack(side="right")

            def _tikla(_e, g_idx=genel_idx):
                self._kare_duzenle_ac(g_idx)

            def _gir(_e, fr=kart):
                fr.config(highlightbackground="#38bdf8", bg=BG_KART_HOVER)

            def _cik(_e, fr=kart, k_renk=kenar):
                fr.config(highlightbackground=k_renk, bg=BG_KART)

            for w in (kart, lbl_img, alt_satir, lbl_ad, lbl_kutu):
                w.bind("<Button-1>", _tikla)
                w.bind("<MouseWheel>", self._on_mousewheel)
            kart.bind("<Enter>", _gir)
            kart.bind("<Leave>", _cik)

            kart_hedefleri.append((oge, lbl_img, lbl_kutu))

        crop_aktif = self._crop_modu

        def _arkaplan_yukle():
            with ThreadPoolExecutor(max_workers=6) as pool:
                futures = []
                for oge, lbl_img, lbl_kutu in kart_hedefleri:
                    if token != self._render_token:
                        return
                    renk = "#f59e0b" if oge["kategori"] == "inceleme" else "#10b981"
                    fut = pool.submit(
                        roi_crop_gorsel_olustur,
                        oge["resim"],
                        oge["etiket"],
                        thumb_w,
                        thumb_h,
                        crop_aktif,
                        renk,
                        oge.get("meta"),
                    )
                    futures.append((oge, lbl_img, lbl_kutu, fut))

                for oge, lbl_img, lbl_kutu, fut in futures:
                    if token != self._render_token:
                        return
                    pil_im, k_sayi = fut.result()
                    if pil_im is None or token != self._render_token:
                        continue

                    def _yerlestir(im=pil_im, li=lbl_img, lk=lbl_kutu, ks=k_sayi, o=oge):
                        if token != self._render_token or not li.winfo_exists():
                            return
                        tk_im = ImageTk.PhotoImage(im)
                        self._tk_refs.append(tk_im)
                        li.config(image=tk_im, text="", width=thumb_w, height=thumb_h)
                        o["kutu_sayisi"] = ks
                        kat_o = o["kategori"]
                        rfg = "#fbbf24" if kat_o == "inceleme" else ("#34d399" if ks > 0 else ("#fb923c" if kat_o == "negatif" else "#f87171"))
                        lk.config(text=f"✈️ {ks}" if ks > 0 else ("🚫 Boş" if kat_o == "negatif" else "⬜ 0"), fg=rfg)

                    try:
                        self.container.after(0, _yerlestir)
                    except Exception:
                        return

        threading.Thread(target=_arkaplan_yukle, daemon=True).start()

    def _kare_duzenle_ac(self, genel_idx: int):
        if not self._filtreli_ogeler or genel_idx < 0 or genel_idx >= len(self._filtreli_ogeler):
            return
        GaleriKareDuzenlePenceresi(
            parent=self.panel.dialog,
            ogeler=self._filtreli_ogeler,
            baslangic_idx=genel_idx,
            cikis_kok=self._aktif_dizin,
            on_degisiklik=self._duzenleme_sonrasi_yenile,
        )

    def _duzenleme_sonrasi_yenile(self):
        self.tara(self._aktif_dizin)

    def disa_aktar_diyalogu_ac(self):
        dizin = self._cikis_kok_bul()
        if not dizin or not dizin.exists():
            messagebox.showwarning(
                "Klasör Yok",
                "Lütfen önce etiketleme çalıştırın veya geçerli bir çıkış klasörü seçin.",
                parent=self.panel.dialog,
            )
            return

        if not self._tum_ogeler:
            self.tara(dizin)

        sayilar = {
            "emin": sum(1 for o in self._tum_ogeler if o["kategori"] == "emin"),
            "negatif": sum(1 for o in self._tum_ogeler if o["kategori"] == "negatif"),
            "inceleme": sum(1 for o in self._tum_ogeler if o["kategori"] == "inceleme"),
        }
        if sayilar["emin"] == 0 and sayilar["negatif"] == 0:
            messagebox.showwarning(
                "Hazır Veri Yok",
                "Dışa aktarılacak 'Doğrulanmış' veya 'Arka Plan Negatif' kare bulunamadı.\n"
                "İnceleme kuyruğundaki kareleri 'Hızlı Eleme' veya 'Pro Editör' üzerinden onaylayın.",
                parent=self.panel.dialog,
            )
            return

        VeriSetiDisaAktarDiyalog(self.panel.dialog, dizin, sayilar, panel=self.panel)

    def _onceki_sayfa(self):
        if self._sayfa > 0:
            self._sayfa -= 1
            self._sayfayi_ciz()

    def _sonraki_sayfa(self):
        toplam_sayfa = max(1, (len(self._filtreli_ogeler) + self.SAYFA_BOYUTU - 1) // self.SAYFA_BOYUTU)
        if self._sayfa < toplam_sayfa - 1:
            self._sayfa += 1
            self._sayfayi_ciz()
