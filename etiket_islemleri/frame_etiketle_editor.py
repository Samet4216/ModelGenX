"""Frame Etiketle 2.0 — İmleç Odaklı Zoom/Pan, 8 Tutamaçlı Boyutlandırma,
Canlı Büyüteç, Hayalet Yörünge Katmanı ve 4 Kova Kararlı Pro Editör.
"""

from __future__ import annotations

import copy
import os
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageTk

from etiket_islemleri.frame_etiketle_motor import yolo_txt_oku
from etiket_islemleri.frame_etiketle_oturum import (
    ESKI_INCELEME_KLASORU,
    IMG_EXTS,
    KOVA_KLASORLERI,
    kare_kova_tasi,
    meta_oku,
    sebep_bilgisi_al,
)

BG_PANEL = "#030712"
BG_KUTU = "#061320"
FG_VURGU = "#38bdf8"

TUTAMAC_YARICAP = 5
MIN_KUTU_PX = 4.0


class FrameEtiketleEditor:
    """İnceleme kuyruğundaki kareleri yüksek hassasiyetle düzenleyen ve 4 kovaya ayıran pro editör."""

    def __init__(self, container: tk.Frame, panel: Any):
        self.container = container
        self.panel = panel

        self._tum_dosyalar: List[Dict[str, Any]] = []
        self.supheli_dosyalar: List[Path] = []
        self.editor_indeks = 0
        self.aktif_tespitler: List[Dict[str, Any]] = []
        self.aktif_meta: Dict[str, Any] = {}
        self.secili_kutu_indeks: Optional[int] = None
        self._kare_ici_undo_yigini: List[Tuple[List[Dict[str, Any]], Optional[int]]] = []

        # Zoom / Pan durumu
        self._zoom_faktoru = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._base_olcek = 1.0
        self._tuval_olcek = 1.0
        self._tuval_resim_x = 0.0
        self._tuval_resim_y = 0.0
        self._resim_orijinal_w = 1
        self._resim_orijinal_h = 1

        # Etkileşim durumu
        self._etkilesim_modu: Optional[str] = None  # "ciz" | "tasi" | "tutamac" | "pan"
        self._aktif_tutamac: Optional[str] = None
        self._baslangic_fare: Optional[Tuple[float, float]] = None
        self._baslangic_kutu: Optional[List[float]] = None
        self._baslangic_pan: Tuple[float, float] = (0.0, 0.0)
        self._cizim_gecici_id = None
        self._hayalet_katman_acik = True
        self._son_imlec_img_xy: Optional[Tuple[float, float]] = None

        self._aktif_pil_img: Optional[Image.Image] = None
        self._tuval_fotolari: List[ImageTk.PhotoImage] = []
        self._buyutec_foto: Optional[ImageTk.PhotoImage] = None

        self._filtre_map = {
            "Tümü": "tumu",
            "🔴 Yörünge Kopması": "yorunge_kopmasi",
            "🟠 Yanlış Alarm": "ogrenci_yanlis_alarmi",
            "✨ Hayalet (Flicker)": "hayalet_tespit",
            "🟡 Güven / Ayrılık": "diger_suphe",
        }

        self._arayuz_olustur()

    def _arayuz_olustur(self):
        root_ed = self.container
        root_ed.columnconfigure(0, weight=1)
        root_ed.rowconfigure(1, weight=1)

        # 1. ÜST BİLGİ & ARAÇ BARI
        ed_ust = tk.Frame(
            root_ed, bg=BG_KUTU, padx=10, pady=6, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        ed_ust.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        self.lbl_ed_sayac = tk.Label(
            ed_ust, text="İncelenecek kare yok",
            bg=BG_KUTU, fg="#ffffff", font=("Segoe UI", 10, "bold"),
        )
        self.lbl_ed_sayac.pack(side="left")

        self.lbl_ed_dosya = tk.Label(
            ed_ust, text="", bg=BG_KUTU, fg="#38bdf8", font=("Segoe UI", 8),
        )
        self.lbl_ed_dosya.pack(side="left", padx=(10, 10))

        self.ed_filtre_var = tk.StringVar(value="Tümü")
        cb_flt = ttk.Combobox(
            ed_ust,
            textvariable=self.ed_filtre_var,
            values=tuple(self._filtre_map.keys()),
            state="readonly", width=18, font=("Segoe UI", 8),
        )
        cb_flt.pack(side="left", padx=(0, 8))
        cb_flt.bind("<<ComboboxSelected>>", lambda _e: self._filtre_uygula_ve_yukle())

        tk.Button(
            ed_ust, text="📂 Çıkış Klasörü", bg="#1e293b", activebackground="#334155",
            fg="#cbd5e1", font=("Segoe UI", 8), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
            command=self._klasoru_ac,
        ).pack(side="right", padx=(4, 0))

        tk.Button(
            ed_ust, text="🔄 Yenile", bg="#1e293b", activebackground="#334155",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
            command=self.tara,
        ).pack(side="right", padx=4)

        self.btn_hayalet_toggle = tk.Button(
            ed_ust, text="👻 Yörünge Katmanı: Açık (G)", bg="#0c4a6e", activebackground="#0284c7",
            fg="#7dd3fc", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
            command=self._hayalet_katman_degistir,
        )
        self.btn_hayalet_toggle.pack(side="right", padx=4)

        tk.Button(
            ed_ust, text="⊡ Sığdır (R)", bg="#1e293b", activebackground="#334155",
            fg="#e2e8f0", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
            command=self.zoom_sifirla,
        ).pack(side="right", padx=2)

        tk.Button(
            ed_ust, text="🎯 Odaklan (F)", bg="#1e293b", activebackground="#334155",
            fg="#34d399", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
            command=self.kutuya_odaklan,
        ).pack(side="right", padx=2)

        self.lbl_zoom_bilgi = tk.Label(
            ed_ust, text="1.0x", bg="#040d18", fg="#94a3b8",
            font=("Consolas", 8, "bold"), padx=6, pady=2,
        )
        self.lbl_zoom_bilgi.pack(side="right", padx=(4, 4))

        # 2. ORTA GÖVDE: SOL TUVAL + SAĞ TEŞHİS & BÜYÜTEÇ PANELİ
        govde = tk.Frame(root_ed, bg=BG_PANEL)
        govde.grid(row=1, column=0, sticky="nsew", pady=(0, 6))
        govde.columnconfigure(0, weight=1)
        govde.columnconfigure(1, weight=0, minsize=265)
        govde.rowconfigure(0, weight=1)

        self.tuval_frame = tk.Frame(
            govde, bg="#050c17", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        self.tuval_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.tuval_frame.columnconfigure(0, weight=1)
        self.tuval_frame.rowconfigure(0, weight=1)

        self.tuval = tk.Canvas(self.tuval_frame, bg="#030712", highlightthickness=0, bd=0, cursor="crosshair")
        self.tuval.grid(row=0, column=0, sticky="nsew")

        self.tuval.bind("<ButtonPress-1>", self._tuval_fare_basildi)
        self.tuval.bind("<B1-Motion>", self._tuval_fare_surukle)
        self.tuval.bind("<ButtonRelease-1>", self._tuval_fare_birakildi)
        self.tuval.bind("<Motion>", self._tuval_fare_hareket)
        self.tuval.bind("<ButtonPress-3>", self._pan_basla)
        self.tuval.bind("<B3-Motion>", self._pan_surukle)
        self.tuval.bind("<ButtonRelease-3>", self._pan_bitir)
        self.tuval.bind("<ButtonPress-2>", self._pan_basla)
        self.tuval.bind("<B2-Motion>", self._pan_surukle)
        self.tuval.bind("<ButtonRelease-2>", self._pan_bitir)
        self.tuval.bind("<Configure>", lambda _e: self.kareyi_ciz())
        self.tuval.bind("<MouseWheel>", self._on_tuval_mousewheel)
        self.tuval.bind("<Button-4>", self._on_tuval_mousewheel)
        self.tuval.bind("<Button-5>", self._on_tuval_mousewheel)

        # Sağ Teşhis & Büyüteç Paneli
        sag_panel = tk.Frame(
            govde, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
            padx=10, pady=10, width=265,
        )
        sag_panel.grid(row=0, column=1, sticky="nsew")
        sag_panel.grid_propagate(False)
        sag_panel.columnconfigure(0, weight=1)

        tk.Label(
            sag_panel, text="🔍 Canlı Büyüteç (ROI)",
            bg=BG_KUTU, fg="#38bdf8", font=("Segoe UI", 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 4))

        self.buyutec_canvas = tk.Canvas(
            sag_panel, width=240, height=165, bg="#030712",
            highlightthickness=1, highlightbackground="#16324d", bd=0,
        )
        self.buyutec_canvas.pack(fill="x", pady=(0, 10))

        tk.Label(
            sag_panel, text="📌 İnceleme Sebebi",
            bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"), anchor="w",
        ).pack(fill="x")
        self.lbl_sebep_rozet = tk.Label(
            sag_panel, text="-", bg="#0c1b2f", fg="#fbbf24",
            font=("Segoe UI", 9, "bold"), anchor="w", wraplength=235, justify="left", padx=8, pady=6,
        )
        self.lbl_sebep_rozet.pack(fill="x", pady=(3, 8))

        tk.Label(
            sag_panel, text="⚖️ Model Oyları & Yörünge",
            bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"), anchor="w",
        ).pack(fill="x")
        self.txt_model_oylari = tk.Text(
            sag_panel, height=8, bg="#040b15", fg="#cbd5e1",
            font=("Consolas", 8), relief="flat", bd=0, padx=6, pady=6,
            highlightthickness=1, highlightbackground="#16324d", wrap="word", state="disabled",
        )
        self.txt_model_oylari.pack(fill="x", pady=(3, 8))

        tk.Label(
            sag_panel, text="📦 Seçili Kutu & Kısayollar",
            bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"), anchor="w",
        ).pack(fill="x")
        self.lbl_kutu_bilgi = tk.Label(
            sag_panel, text="Kutu seçilmedi\n\nSpace: Onayla | N: Negatif (Boş)\nX: Karantina | Ctrl+Z: Geri Al\nTekerlek: Zoom | Sağ Tık: Kaydır",
            bg="#040b15", fg="#94a3b8", font=("Segoe UI", 8),
            anchor="nw", justify="left", wraplength=235, padx=8, pady=6,
        )
        self.lbl_kutu_bilgi.pack(fill="both", expand=True, pady=(3, 0))

        # 3. ALT KONTROL & 4 KOVA KARAR BARI
        ed_alt = tk.Frame(
            root_ed, bg=BG_KUTU, padx=10, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        ed_alt.grid(row=2, column=0, sticky="ew")

        ed_alt_sol = tk.Frame(ed_alt, bg=BG_KUTU)
        ed_alt_sol.pack(side="left")

        self.btn_ed_onceki = tk.Button(
            ed_alt_sol, text="◀ Önceki (A)", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self.onceki_kare,
        )
        self.btn_ed_onceki.pack(side="left", padx=(0, 4))

        self.btn_ed_sonraki = tk.Button(
            ed_alt_sol, text="Sonraki (D) ▶", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self.sonraki_kare,
        )
        self.btn_ed_sonraki.pack(side="left", padx=(0, 10))

        ed_alt_orta = tk.Frame(ed_alt, bg=BG_KUTU)
        ed_alt_orta.pack(side="left")

        tk.Label(ed_alt_orta, text="Sınıf:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8)).pack(side="left", padx=(4, 4))
        self.ed_sinif_var = tk.StringVar(value="0")
        self.ed_sinif_spin = tk.Spinbox(
            ed_alt_orta, from_=0, to=999, textvariable=self.ed_sinif_var, width=4,
            bg="#0b1726", fg="#38bdf8", insertbackground="white", relief="flat", bd=0,
            font=("Segoe UI", 9, "bold"), highlightthickness=1, highlightbackground="#1e3a5f",
        )
        self.ed_sinif_spin.pack(side="left", padx=(0, 6))

        tk.Button(
            ed_alt_orta, text="🗑️ Sil (Del)", bg="#3f1418", activebackground="#5a1a21",
            fg="#fca5a5", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            command=self.secili_kutuyu_sil,
        ).pack(side="left", padx=2)

        tk.Button(
            ed_alt_orta, text="🧹 Temizle", bg="#1e293b", activebackground="#334155",
            fg="#cbd5e1", font=("Segoe UI", 8), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            command=self.tum_kutulari_temizle,
        ).pack(side="left", padx=2)

        self.btn_ed_undo = tk.Button(
            ed_alt_orta, text="↩️ Geri Al (Ctrl+Z)", bg="#1e293b", activebackground="#334155",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            command=self.son_islemi_geri_al,
        )
        self.btn_ed_undo.pack(side="left", padx=4)

        ed_alt_sag = tk.Frame(ed_alt, bg=BG_KUTU)
        ed_alt_sag.pack(side="right")

        tk.Button(
            ed_alt_sag, text="📦 Karantina (X)", bg="#451217", activebackground="#7f1d1d",
            fg="#fca5a5", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self.kareyi_karantinaya_al,
        ).pack(side="left", padx=(0, 6))

        tk.Button(
            ed_alt_sag, text="🚫 Hard Negative (N)", bg="#7c2d12", activebackground="#b45309",
            fg="#fed7aa", font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self.hard_negative_yap,
        ).pack(side="left", padx=(0, 6))

        self.btn_ed_onayla = tk.Button(
            ed_alt_sag, text="✔ Onayla & Doğrula (SPACE)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=14, pady=5,
            command=self.onayla_ve_aktar,
        )
        self.btn_ed_onayla.pack(side="left")

        # Klavye kısayolları (Widget girişi koruyuculu)
        self.tuval.bind("<Key-Delete>", self._key_guard(self.secili_kutuyu_sil))
        self.tuval.bind("<Key-space>", self._key_guard(self.onayla_ve_aktar))
        self.tuval.bind("<Key-a>", self._key_guard(self.onceki_kare))
        self.tuval.bind("<Key-d>", self._key_guard(self.sonraki_kare))
        self.tuval.bind("<Key-n>", self._key_guard(self.hard_negative_yap))
        self.tuval.bind("<Key-x>", self._key_guard(self.kareyi_karantinaya_al))
        self.tuval.bind("<Key-f>", self._key_guard(self.kutuya_odaklan))
        self.tuval.bind("<Key-r>", self._key_guard(self.zoom_sifirla))
        self.tuval.bind("<Key-g>", self._key_guard(self._hayalet_katman_degistir))
        self.tuval.bind("<Control-z>", lambda _e: self.son_islemi_geri_al())

    def _key_guard(self, fn):
        def _handler(event):
            if isinstance(event.widget, (tk.Entry, tk.Spinbox, ttk.Combobox, tk.Text)):
                return
            fn()
            return "break"
        return _handler

    def _cikis_kok_bul(self) -> Optional[Path]:
        cikis_metin = self.panel.cikis_var.get().strip() if hasattr(self.panel, "cikis_var") else ""
        if cikis_metin:
            return Path(cikis_metin)
        return getattr(self.panel, "_son_cikis_dizini", None)

    def _hayalet_katman_degistir(self):
        self._hayalet_katman_acik = not self._hayalet_katman_acik
        self.btn_hayalet_toggle.config(
            text=f"👻 Yörünge Katmanı: {'Açık' if self._hayalet_katman_acik else 'Kapalı'} (G)",
            bg="#0c4a6e" if self._hayalet_katman_acik else "#1e293b",
        )
        self.kareyi_ciz()

    def tara(self):
        cikis_yolu = self._cikis_kok_bul()
        if not cikis_yolu or not cikis_yolu.exists():
            self.lbl_ed_sayac.config(text="Çıkış klasörü henüz oluşturulmadı")
            self._tum_dosyalar = []
            self.supheli_dosyalar = []
            return

        toplanan: List[Dict[str, Any]] = []
        for klasor_ad in (KOVA_KLASORLERI["inceleme"], ESKI_INCELEME_KLASORU):
            img_dir = cikis_yolu / klasor_ad / "images"
            meta_dir = cikis_yolu / klasor_ad / "meta"
            if not img_dir.is_dir():
                continue
            for f in sorted(img_dir.glob("*")):
                if not f.is_file() or f.suffix.lower() not in IMG_EXTS:
                    continue
                m = meta_oku(meta_dir / f"{f.stem}.json")
                sebep = m.get("sebep_kodu", "genel")
                oncelik, _, _ = sebep_bilgisi_al(sebep)
                toplanan.append({
                    "path": f,
                    "sebep": sebep,
                    "oncelik": int(m.get("oncelik", oncelik)),
                })

        toplanan.sort(key=lambda x: (x["oncelik"], x["path"].name))
        self._tum_dosyalar = toplanan

        if hasattr(self.panel, "sayaclari_guncelle"):
            self.panel.sayaclari_guncelle(len(toplanan))
        elif hasattr(self.panel, "sayac_rozet") and self.panel.sayac_rozet.winfo_exists():
            self.panel.sayac_rozet.config(text=f"İnceleme: {len(toplanan)} kare")

        self._filtre_uygula_ve_yukle()

    def _filtre_uygula_ve_yukle(self):
        anahtar = self._filtre_map.get(self.ed_filtre_var.get(), "tumu")
        if anahtar == "tumu":
            self.supheli_dosyalar = [x["path"] for x in self._tum_dosyalar]
        elif anahtar == "diger_suphe":
            self.supheli_dosyalar = [
                x["path"] for x in self._tum_dosyalar if x["sebep"] in ("ayrilik", "dusuk_guven", "genel")
            ]
        else:
            self.supheli_dosyalar = [x["path"] for x in self._tum_dosyalar if x["sebep"] == anahtar]

        toplam = len(self.supheli_dosyalar)
        if toplam == 0:
            self.lbl_ed_sayac.config(text="✓ İncelenecek kare kalmadı!")
            self.lbl_ed_dosya.config(text="")
            self._aktif_pil_img = None
            self.aktif_tespitler = []
            self.aktif_meta = {}
            self.tuval.delete("all")
            self.buyutec_canvas.delete("all")
            self.lbl_sebep_rozet.config(text="-", bg="#0c1b2f", fg="#94a3b8")
            self.tuval.create_text(
                self.tuval.winfo_width() // 2 or 400,
                self.tuval.winfo_height() // 2 or 250,
                text="Harika! Bu filtrede incelenecek kare kalmadı.",
                fill="#34d399", font=("Segoe UI", 12, "bold"), justify="center",
            )
            return

        if self.editor_indeks >= toplam:
            self.editor_indeks = 0
        self.kare_yukle()

    def kare_ac_stem(self, stem: str) -> bool:
        """Verilen dosya stem'ine sahip kareyi bulup hemen editörde açar."""
        self.ed_filtre_var.set("Tümü")
        self.tara()
        for idx, p in enumerate(self.supheli_dosyalar):
            if p.stem == stem:
                self.editor_indeks = idx
                self.kare_yukle()
                return True
        return False

    def kare_yukle(self):
        if not self.supheli_dosyalar:
            return
        toplam = len(self.supheli_dosyalar)
        self.editor_indeks = max(0, min(self.editor_indeks, toplam - 1))
        resim_yolu = self.supheli_dosyalar[self.editor_indeks]

        self.lbl_ed_sayac.config(text=f"Kare {self.editor_indeks + 1} / {toplam}")
        self.lbl_ed_dosya.config(text=resim_yolu.name)

        try:
            with Image.open(str(resim_yolu)) as img_fp:
                self._resim_orijinal_w, self._resim_orijinal_h = img_fp.size
                self._aktif_pil_img = img_fp.convert("RGB")
        except Exception:
            return

        lbl_yolu = resim_yolu.parent.parent / "labels" / f"{resim_yolu.stem}.txt"
        meta_yolu = resim_yolu.parent.parent / "meta" / f"{resim_yolu.stem}.json"
        self.aktif_meta = meta_oku(meta_yolu)

        ham_tespitler = yolo_txt_oku(lbl_yolu, self._resim_orijinal_w, self._resim_orijinal_h)
        self.aktif_tespitler = []
        for t in ham_tespitler:
            if "xyxy" in t:
                x1, y1, x2, y2 = t["xyxy"]
            else:
                x1, y1 = t.get("x1", 0.0), t.get("y1", 0.0)
                x2, y2 = t.get("x2", 0.0), t.get("y2", 0.0)
            x_min, x_max = min(float(x1), float(x2)), max(float(x1), float(x2))
            y_min, y_max = min(float(y1), float(y2)), max(float(y1), float(y2))
            cid = int(t.get("cls", t.get("class_id", 0)))
            k_kayit = dict(t)
            k_kayit.update({
                "x1": x_min,
                "y1": y_min,
                "x2": x_max,
                "y2": y_max,
                "xyxy": [x_min, y_min, x_max, y_max],
                "class_id": cid,
                "cls": cid,
                "conf": float(t.get("conf", 1.0)),
            })
            self.aktif_tespitler.append(k_kayit)

        self._kare_ici_undo_yigini.clear()
        self.secili_kutu_indeks = 0 if self.aktif_tespitler else None
        self._zoom_faktoru = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._teshis_panelini_guncelle()
        self.kareyi_ciz()

    def _teshis_panelini_guncelle(self):
        sebep_kodu = self.aktif_meta.get("sebep_kodu", "genel")
        _onc, sebep_baslik, sebep_renk = sebep_bilgisi_al(sebep_kodu)
        tam_metin = self.aktif_meta.get("sebep_metin") or sebep_baslik
        self.lbl_sebep_rozet.config(text=f"{sebep_baslik}\n{tam_metin}", fg=sebep_renk, bg="#081b2e")

        satirlar: List[str] = []
        kutular = self.aktif_tespitler
        if not kutular:
            satirlar.append("Bu karede aktif kutu yok.")
        else:
            hedef = (
                kutular[self.secili_kutu_indeks]
                if (self.secili_kutu_indeks is not None and 0 <= self.secili_kutu_indeks < len(kutular))
                else kutular[0]
            )
            if hedef.get("yorunge_id") is not None:
                gozlem = hedef.get("yorunge_gozlem_sayisi", "?")
                satirlar.append(f"🛰️ Yörünge ID: #{hedef['yorunge_id']} ({gozlem} kare)")
            if hedef.get("interpolasyon"):
                satirlar.append("✨ Kayıp Kare İnterpolasyonu")
            if hedef.get("hayalet_tespit"):
                satirlar.append("⚠️ Tek Kare Hayalet (Flicker)")
            if hedef.get("kaynak") == "ogrenci_fp":
                satirlar.append("🟠 Öğrenci Yanlış Alarm Adayı")
            if "ayrilik_skoru" in hedef and hedef.get("model_sayisi", 1) > 1:
                satirlar.append(f"⚖️ Ayrılık Skoru: %{float(hedef['ayrilik_skoru'])*100:.0f}")
            if "tta_teyit" in hedef:
                satirlar.append(f"🪞 TTA Teyidi: {'✓ Onaylı' if hedef['tta_teyit'] else '✕ Tek Yön'}")

            oylar = hedef.get("model_oylari")
            if isinstance(oylar, list) and oylar:
                satirlar.append("── Model Oyları ──")
                for oy in oylar:
                    ikon = "✓" if oy.get("gordu") else "✕"
                    satirlar.append(f"{ikon} {str(oy.get('model', 'Model'))[:18]}: %{float(oy.get('conf', 0))*100:.0f}")

        self.txt_model_oylari.config(state="normal")
        self.txt_model_oylari.delete("1.0", "end")
        self.txt_model_oylari.insert("1.0", "\n".join(satirlar))
        self.txt_model_oylari.config(state="disabled")

        self._kutu_bilgi_etiketini_guncelle()

    def _kutu_bilgi_etiketini_guncelle(self):
        if self.secili_kutu_indeks is not None and 0 <= self.secili_kutu_indeks < len(self.aktif_tespitler):
            k = self.aktif_tespitler[self.secili_kutu_indeks]
            kw = int(k["x2"] - k["x1"])
            kh = int(k["y2"] - k["y1"])
            txt = (
                f"Seçili Kutu #{self.secili_kutu_indeks + 1} | Sınıf [{k['cls']}]\n"
                f"Boyut: {kw}×{kh} px  |  Güven: %{int(k.get('conf', 1.0)*100)}\n\n"
                f"Space: Onayla | N: Hard Negative\n"
                f"X: Karantina | Ctrl+Z: Geri Al\n"
                f"F: Odaklan | R: Sığdır | Del: Sil"
            )
        else:
            txt = (
                f"Toplam Kutu: {len(self.aktif_tespitler)}\n\n"
                f"Sol Tık Sürükle: Yeni Kutu / Taşı\n"
                f"Tekerlek: Zoom | Sağ Tık: Kaydır\n"
                f"Space: Onayla | N: Negatif | X: Karantina"
            )
        self.lbl_kutu_bilgi.config(text=txt)
        self._buyutec_ciz()

    def _buyutec_ciz(self):
        if not self._aktif_pil_img or not self.buyutec_canvas.winfo_exists():
            return
        bw, bh = 240, 165
        self.buyutec_canvas.delete("all")

        # Merkez koordinatı seçili kutu veya imleç veya ilk kutu veya resim merkezi olsun
        hedef_kutu = None
        if self.secili_kutu_indeks is not None and 0 <= self.secili_kutu_indeks < len(self.aktif_tespitler):
            hedef_kutu = self.aktif_tespitler[self.secili_kutu_indeks]
        elif self.aktif_tespitler:
            hedef_kutu = self.aktif_tespitler[0]

        if self._son_imlec_img_xy is not None and self._etkilesim_modu in ("ciz", "tasi", "tutamac"):
            cx, cy = self._son_imlec_img_xy
            yarim = 70.0
        elif hedef_kutu is not None:
            cx = (hedef_kutu["x1"] + hedef_kutu["x2"]) / 2.0
            cy = (hedef_kutu["y1"] + hedef_kutu["y2"]) / 2.0
            k_max = max(hedef_kutu["x2"] - hedef_kutu["x1"], hedef_kutu["y2"] - hedef_kutu["y1"])
            yarim = max(50.0, k_max * 1.4)
        else:
            cx = self._resim_orijinal_w / 2.0
            cy = self._resim_orijinal_h / 2.0
            yarim = min(self._resim_orijinal_w, self._resim_orijinal_h) / 3.0

        roi_oran = bw / bh
        rw = min(float(self._resim_orijinal_w), yarim * 2.0 * roi_oran)
        rh = min(float(self._resim_orijinal_h), yarim * 2.0)
        x1 = max(0.0, min(float(self._resim_orijinal_w) - rw, cx - rw / 2.0))
        y1 = max(0.0, min(float(self._resim_orijinal_h) - rh, cy - rh / 2.0))
        x2 = min(float(self._resim_orijinal_w), x1 + rw)
        y2 = min(float(self._resim_orijinal_h), y1 + rh)

        crop = self._aktif_pil_img.crop((int(x1), int(y1), max(int(x1) + 1, int(x2)), max(int(y1) + 1, int(y2))))
        cw, ch = crop.size
        olcek = min(bw / max(1, cw), bh / max(1, ch))
        gw, gh = max(1, int(cw * olcek)), max(1, int(ch * olcek))
        resample = getattr(Image, "Resampling", Image).NEAREST if olcek > 2.5 else getattr(Image, "Resampling", Image).LANCZOS
        tk_b = ImageTk.PhotoImage(crop.resize((gw, gh), resample))
        self._buyutec_foto = tk_b

        ox, oy = (bw - gw) // 2, (bh - gh) // 2
        self.buyutec_canvas.create_image(ox, oy, anchor="nw", image=tk_b)

        for idx, k in enumerate(self.aktif_tespitler):
            dx1 = ox + (k["x1"] - x1) * olcek
            dy1 = oy + (k["y1"] - y1) * olcek
            dx2 = ox + (k["x2"] - x1) * olcek
            dy2 = oy + (k["y2"] - y1) * olcek
            renk = "#f59e0b" if idx == self.secili_kutu_indeks else "#10b981"
            self.buyutec_canvas.create_rectangle(dx1, dy1, dx2, dy2, outline=renk, width=2)

    def kareyi_ciz(self):
        if not self._aktif_pil_img or not self.tuval.winfo_exists():
            return
        tw = self.tuval.winfo_width()
        th = self.tuval.winfo_height()
        if tw < 50 or th < 50:
            return

        self.tuval.delete("all")
        img_w, img_h = self._resim_orijinal_w, self._resim_orijinal_h
        self._base_olcek = max(0.01, min((tw - 20) / img_w, (th - 20) / img_h))
        self._tuval_olcek = self._base_olcek * self._zoom_faktoru

        gw = img_w * self._tuval_olcek
        gh = img_h * self._tuval_olcek
        self._tuval_resim_x = (tw - gw) / 2.0 + self._pan_x
        self._tuval_resim_y = (th - gh) / 2.0 + self._pan_y

        # Yalnızca ekranda görünen bölgeyi crop edip çiz (12x zoom'da bile anında render & 0 VRAM şişmesi)
        vis_ix1 = max(0.0, (0.0 - self._tuval_resim_x) / self._tuval_olcek)
        vis_iy1 = max(0.0, (0.0 - self._tuval_resim_y) / self._tuval_olcek)
        vis_ix2 = min(float(img_w), (tw - self._tuval_resim_x) / self._tuval_olcek)
        vis_iy2 = min(float(img_h), (th - self._tuval_resim_y) / self._tuval_olcek)

        self._tuval_fotolari.clear()
        if vis_ix2 > vis_ix1 + 1 and vis_iy2 > vis_iy1 + 1:
            c_x1, c_y1 = int(vis_ix1), int(vis_iy1)
            c_x2, c_y2 = min(img_w, int(vis_ix2) + 1), min(img_h, int(vis_iy2) + 1)
            parca = self._aktif_pil_img.crop((c_x1, c_y1, c_x2, c_y2))
            hedef_w = max(1, int(round((c_x2 - c_x1) * self._tuval_olcek)))
            hedef_h = max(1, int(round((c_y2 - c_y1) * self._tuval_olcek)))
            resample = (
                getattr(Image, "Resampling", Image).LANCZOS
                if self._zoom_faktoru <= 3.0
                else getattr(Image, "Resampling", Image).BILINEAR
            )
            tk_img = ImageTk.PhotoImage(parca.resize((hedef_w, hedef_h), resample))
            self._tuval_fotolari.append(tk_img)
            ekran_x = self._tuval_resim_x + c_x1 * self._tuval_olcek
            ekran_y = self._tuval_resim_y + c_y1 * self._tuval_olcek
            self.tuval.create_image(ekran_x, ekran_y, anchor="nw", image=tk_img)

        # Hayalet Yörünge Katmanı (Onion Skinning: t-1 turkuaz, t+1 eflatun)
        if self._hayalet_katman_acik and self.aktif_meta:
            for onc in self.aktif_meta.get("onceki_kutular", []):
                ox1, oy1, ox2, oy2 = onc.get("xyxy", [0, 0, 0, 0])
                self.tuval.create_rectangle(
                    self._tuval_resim_x + ox1 * self._tuval_olcek,
                    self._tuval_resim_y + oy1 * self._tuval_olcek,
                    self._tuval_resim_x + ox2 * self._tuval_olcek,
                    self._tuval_resim_y + oy2 * self._tuval_olcek,
                    outline="#06b6d4", width=1, dash=(4, 3),
                )
            for son in self.aktif_meta.get("sonraki_kutular", []):
                sx1, sy1, sx2, sy2 = son.get("xyxy", [0, 0, 0, 0])
                self.tuval.create_rectangle(
                    self._tuval_resim_x + sx1 * self._tuval_olcek,
                    self._tuval_resim_y + sy1 * self._tuval_olcek,
                    self._tuval_resim_x + sx2 * self._tuval_olcek,
                    self._tuval_resim_y + sy2 * self._tuval_olcek,
                    outline="#e879f9", width=1, dash=(3, 4),
                )

        # Ana Tespit Kutuları
        for idx, kutu in enumerate(self.aktif_tespitler):
            x1 = self._tuval_resim_x + kutu["x1"] * self._tuval_olcek
            y1 = self._tuval_resim_y + kutu["y1"] * self._tuval_olcek
            x2 = self._tuval_resim_x + kutu["x2"] * self._tuval_olcek
            y2 = self._tuval_resim_y + kutu["y2"] * self._tuval_olcek

            secili_mi = (idx == self.secili_kutu_indeks)
            if secili_mi:
                renk = "#f59e0b"
            elif kutu.get("interpolasyon"):
                renk = "#06b6d4"
            elif kutu.get("kaynak") == "ogrenci_fp":
                renk = "#f97316"
            elif kutu.get("hayalet_tespit"):
                renk = "#eab308"
            else:
                renk = "#10b981"

            kenar_kalinlik = 3 if secili_mi else 2
            dash_opt = (5, 3) if kutu.get("interpolasyon") else ()
            self.tuval.create_rectangle(x1, y1, x2, y2, outline=renk, width=kenar_kalinlik, dash=dash_opt)

            guven_str = f" %{int(kutu['conf']*100)}" if kutu.get("conf", 0) > 0 else ""
            onek = "✨" if kutu.get("interpolasyon") else ""
            etiket_text = f"{onek}[{kutu.get('class_id', 0)}]{guven_str}"
            self.tuval.create_rectangle(x1, max(0, y1 - 18), x1 + len(etiket_text) * 8 + 8, y1, fill=renk, outline="")
            self.tuval.create_text(
                x1 + 3, max(0, y1 - 18) + 2, anchor="nw", text=etiket_text,
                fill="#030712", font=("Segoe UI", 8, "bold"),
            )

            # Seçili kutunun 8 tutamaç noktasını çiz
            if secili_mi:
                mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0
                for hx, hy in [
                    (x1, y1), (mx, y1), (x2, y1),
                    (x2, my), (x2, y2), (mx, y2),
                    (x1, y2), (x1, my),
                ]:
                    self.tuval.create_rectangle(
                        hx - 4, hy - 4, hx + 4, hy + 4,
                        fill="#ffffff", outline="#f59e0b", width=1.5,
                    )

        self.lbl_zoom_bilgi.config(text=f"{self._zoom_faktoru:.1f}x")
        self._kutu_bilgi_etiketini_guncelle()

    def _on_tuval_mousewheel(self, event):
        if not self._aktif_pil_img:
            return
        if getattr(event, "delta", 0) > 0 or getattr(event, "num", 0) == 4:
            carpan = 1.25
        else:
            carpan = 0.80

        yeni_zoom = max(0.5, min(12.0, self._zoom_faktoru * carpan))
        if abs(yeni_zoom - self._zoom_faktoru) < 1e-4:
            return

        tw = max(1, self.tuval.winfo_width())
        th = max(1, self.tuval.winfo_height())
        cx, cy = float(event.x), float(event.y)

        # İmlecin altındaki görüntü pikselini zoom sonrası sabit tut
        ix = (cx - self._tuval_resim_x) / max(1e-6, self._tuval_olcek)
        iy = (cy - self._tuval_resim_y) / max(1e-6, self._tuval_olcek)

        self._zoom_faktoru = yeni_zoom
        yeni_olcek = self._base_olcek * self._zoom_faktoru
        base_rx = (tw - self._resim_orijinal_w * yeni_olcek) / 2.0
        base_ry = (th - self._resim_orijinal_h * yeni_olcek) / 2.0

        self._pan_x = (cx - ix * yeni_olcek) - base_rx
        self._pan_y = (cy - iy * yeni_olcek) - base_ry
        self.kareyi_ciz()

    def zoom_sifirla(self):
        self._zoom_faktoru = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.kareyi_ciz()

    def kutuya_odaklan(self):
        if not self.aktif_tespitler or not self._aktif_pil_img:
            return
        idx = self.secili_kutu_indeks if (self.secili_kutu_indeks is not None and 0 <= self.secili_kutu_indeks < len(self.aktif_tespitler)) else 0
        self.secili_kutu_indeks = idx
        k = self.aktif_tespitler[idx]
        tw = max(100, self.tuval.winfo_width())
        th = max(100, self.tuval.winfo_height())
        kw = max(16.0, k["x2"] - k["x1"])
        kh = max(16.0, k["y2"] - k["y1"])

        hedef_olcek = min(tw / (kw * 4.5), th / (kh * 4.5))
        yeni_zoom = max(1.5, min(10.0, hedef_olcek / max(1e-6, self._base_olcek)))
        self._zoom_faktoru = yeni_zoom
        olcek = self._base_olcek * self._zoom_faktoru

        kx = (k["x1"] + k["x2"]) / 2.0
        ky = (k["y1"] + k["y2"]) / 2.0
        base_rx = (tw - self._resim_orijinal_w * olcek) / 2.0
        base_ry = (th - self._resim_orijinal_h * olcek) / 2.0
        self._pan_x = (tw / 2.0 - kx * olcek) - base_rx
        self._pan_y = (th / 2.0 - ky * olcek) - base_ry
        self.kareyi_ciz()

    def _pan_basla(self, event):
        self._etkilesim_modu = "pan"
        self._baslangic_fare = (float(event.x), float(event.y))
        self._baslangic_pan = (self._pan_x, self._pan_y)
        self.tuval.config(cursor="fleur")

    def _pan_surukle(self, event):
        if self._etkilesim_modu != "pan" or not self._baslangic_fare:
            return
        dx = float(event.x) - self._baslangic_fare[0]
        dy = float(event.y) - self._baslangic_fare[1]
        self._pan_x = self._baslangic_pan[0] + dx
        self._pan_y = self._baslangic_pan[1] + dy
        self.kareyi_ciz()

    def _pan_bitir(self, _event):
        if self._etkilesim_modu == "pan":
            self._etkilesim_modu = None
            self._baslangic_fare = None
            self.tuval.config(cursor="crosshair")

    def _kare_ici_snapshot_al(self):
        snap = (copy.deepcopy(self.aktif_tespitler), self.secili_kutu_indeks)
        self._kare_ici_undo_yigini.append(snap)
        if len(self._kare_ici_undo_yigini) > 50:
            self._kare_ici_undo_yigini.pop(0)

    def _tutamac_bul(self, cx: float, cy: float) -> Optional[Tuple[int, str]]:
        if self.secili_kutu_indeks is None or not (0 <= self.secili_kutu_indeks < len(self.aktif_tespitler)):
            return None
        k = self.aktif_tespitler[self.secili_kutu_indeks]
        x1 = self._tuval_resim_x + k["x1"] * self._tuval_olcek
        y1 = self._tuval_resim_y + k["y1"] * self._tuval_olcek
        x2 = self._tuval_resim_x + k["x2"] * self._tuval_olcek
        y2 = self._tuval_resim_y + k["y2"] * self._tuval_olcek
        mx, my = (x1 + x2) / 2.0, (y1 + y2) / 2.0

        noktalar = [
            ("nw", x1, y1), ("n", mx, y1), ("ne", x2, y1),
            ("e", x2, my), ("se", x2, y2), ("s", mx, y2),
            ("sw", x1, y2), ("w", x1, my),
        ]
        for kod, hx, hy in noktalar:
            if abs(cx - hx) <= (TUTAMAC_YARICAP + 3) and abs(cy - hy) <= (TUTAMAC_YARICAP + 3):
                return self.secili_kutu_indeks, kod
        return None

    def _kutu_bul(self, cx: float, cy: float) -> Optional[int]:
        for idx in reversed(range(len(self.aktif_tespitler))):
            k = self.aktif_tespitler[idx]
            x1 = self._tuval_resim_x + k["x1"] * self._tuval_olcek
            y1 = self._tuval_resim_y + k["y1"] * self._tuval_olcek
            x2 = self._tuval_resim_x + k["x2"] * self._tuval_olcek
            y2 = self._tuval_resim_y + k["y2"] * self._tuval_olcek
            if (x1 - 4) <= cx <= (x2 + 4) and (y1 - 4) <= cy <= (y2 + 4):
                return idx
        return None

    def _tuval_fare_hareket(self, event):
        if self._aktif_pil_img and self._tuval_olcek > 0:
            ix = (event.x - self._tuval_resim_x) / self._tuval_olcek
            iy = (event.y - self._tuval_resim_y) / self._tuval_olcek
            self._son_imlec_img_xy = (ix, iy)
        tut = self._tutamac_bul(event.x, event.y)
        if tut:
            self.tuval.config(cursor="sizing")
        elif self._kutu_bul(event.x, event.y) is not None:
            self.tuval.config(cursor="hand2")
        else:
            self.tuval.config(cursor="crosshair")

    def _tuval_fare_basildi(self, event):
        self.tuval.focus_set()
        tut = self._tutamac_bul(event.x, event.y)
        if tut is not None:
            idx, kod = tut
            self._kare_ici_snapshot_al()
            k = self.aktif_tespitler[idx]
            self._etkilesim_modu = "tutamac"
            self._aktif_tutamac = kod
            self._baslangic_fare = (float(event.x), float(event.y))
            self._baslangic_kutu = [k["x1"], k["y1"], k["x2"], k["y2"]]
            return

        tiklanan = self._kutu_bul(event.x, event.y)
        if tiklanan is not None:
            self.secili_kutu_indeks = tiklanan
            self._kare_ici_snapshot_al()
            k = self.aktif_tespitler[tiklanan]
            self._etkilesim_modu = "tasi"
            self._baslangic_fare = (float(event.x), float(event.y))
            self._baslangic_kutu = [k["x1"], k["y1"], k["x2"], k["y2"]]
            self._teshis_panelini_guncelle()
            self.kareyi_ciz()
            return

        self.secili_kutu_indeks = None
        self._etkilesim_modu = "ciz"
        self._baslangic_fare = (float(event.x), float(event.y))
        if self._cizim_gecici_id:
            self.tuval.delete(self._cizim_gecici_id)
            self._cizim_gecici_id = None
        self.kareyi_ciz()

    def _tuval_fare_surukle(self, event):
        if not self._baslangic_fare or not self._etkilesim_modu:
            return
        dx_img = (float(event.x) - self._baslangic_fare[0]) / max(1e-6, self._tuval_olcek)
        dy_img = (float(event.y) - self._baslangic_fare[1]) / max(1e-6, self._tuval_olcek)

        if self._etkilesim_modu == "tasi" and self.secili_kutu_indeks is not None and self._baslangic_kutu:
            ox1, oy1, ox2, oy2 = self._baslangic_kutu
            w, h = ox2 - ox1, oy2 - oy1
            nx1 = max(0.0, min(float(self._resim_orijinal_w) - w, ox1 + dx_img))
            ny1 = max(0.0, min(float(self._resim_orijinal_h) - h, oy1 + dy_img))
            k = self.aktif_tespitler[self.secili_kutu_indeks]
            k["x1"], k["y1"], k["x2"], k["y2"] = nx1, ny1, nx1 + w, ny1 + h
            k["xyxy"] = [nx1, ny1, nx1 + w, ny1 + h]
            k["interpolasyon"] = False
            self.kareyi_ciz()

        elif self._etkilesim_modu == "tutamac" and self.secili_kutu_indeks is not None and self._baslangic_kutu and self._aktif_tutamac:
            ox1, oy1, ox2, oy2 = self._baslangic_kutu
            nx1, ny1, nx2, ny2 = ox1, oy1, ox2, oy2
            kod = self._aktif_tutamac
            if "w" in kod:
                nx1 = max(0.0, min(ox2 - MIN_KUTU_PX, ox1 + dx_img))
            if "e" in kod:
                nx2 = min(float(self._resim_orijinal_w), max(ox1 + MIN_KUTU_PX, ox2 + dx_img))
            if "n" in kod:
                ny1 = max(0.0, min(oy2 - MIN_KUTU_PX, oy1 + dy_img))
            if "s" in kod:
                ny2 = min(float(self._resim_orijinal_h), max(oy1 + MIN_KUTU_PX, oy2 + dy_img))

            k = self.aktif_tespitler[self.secili_kutu_indeks]
            k["x1"], k["y1"], k["x2"], k["y2"] = nx1, ny1, nx2, ny2
            k["xyxy"] = [nx1, ny1, nx2, ny2]
            k["interpolasyon"] = False
            self.kareyi_ciz()

        elif self._etkilesim_modu == "ciz":
            x0, y0 = self._baslangic_fare
            if self._cizim_gecici_id:
                self.tuval.delete(self._cizim_gecici_id)
            self._cizim_gecici_id = self.tuval.create_rectangle(
                x0, y0, event.x, event.y, outline="#38bdf8", width=2, dash=(4, 2)
            )

    def _tuval_fare_birakildi(self, event):
        mod = self._etkilesim_modu
        bas = self._baslangic_fare
        self._etkilesim_modu = None
        self._aktif_tutamac = None
        self._baslangic_fare = None
        self._baslangic_kutu = None

        if mod in ("tasi", "tutamac"):
            # Değişiklik olmadıysa gereksiz undo snapshot'ını atabilir veya bırakabiliriz
            self._teshis_panelini_guncelle()
            return

        if mod != "ciz" or not bas:
            return

        x0, y0 = bas
        if self._cizim_gecici_id:
            self.tuval.delete(self._cizim_gecici_id)
            self._cizim_gecici_id = None

        min_x, max_x = min(x0, event.x), max(x0, event.x)
        min_y, max_y = min(y0, event.y), max(y0, event.y)
        if (max_x - min_x) < 6 or (max_y - min_y) < 6:
            return

        img_x1 = max(0.0, min(float(self._resim_orijinal_w), (min_x - self._tuval_resim_x) / self._tuval_olcek))
        img_y1 = max(0.0, min(float(self._resim_orijinal_h), (min_y - self._tuval_resim_y) / self._tuval_olcek))
        img_x2 = max(0.0, min(float(self._resim_orijinal_w), (max_x - self._tuval_resim_x) / self._tuval_olcek))
        img_y2 = max(0.0, min(float(self._resim_orijinal_h), (max_y - self._tuval_resim_y) / self._tuval_olcek))
        if (img_x2 - img_x1) < MIN_KUTU_PX or (img_y2 - img_y1) < MIN_KUTU_PX:
            return

        self._kare_ici_snapshot_al()
        try:
            cid = int(self.ed_sinif_var.get())
        except Exception:
            cid = 0

        yeni_kutu = {
            "class_id": cid,
            "cls": cid,
            "conf": 1.0,
            "x1": img_x1,
            "y1": img_y1,
            "x2": img_x2,
            "y2": img_y2,
            "xyxy": [img_x1, img_y1, img_x2, img_y2],
            "kaynak": "insan_cizim",
        }
        self.aktif_tespitler.append(yeni_kutu)
        self.secili_kutu_indeks = len(self.aktif_tespitler) - 1
        self._teshis_panelini_guncelle()
        self.kareyi_ciz()

    def secili_kutuyu_sil(self):
        if self.secili_kutu_indeks is not None and 0 <= self.secili_kutu_indeks < len(self.aktif_tespitler):
            self._kare_ici_snapshot_al()
            del self.aktif_tespitler[self.secili_kutu_indeks]
            self.secili_kutu_indeks = 0 if self.aktif_tespitler else None
            self._teshis_panelini_guncelle()
            self.kareyi_ciz()

    def tum_kutulari_temizle(self):
        if not self.aktif_tespitler:
            return
        self._kare_ici_snapshot_al()
        self.aktif_tespitler = []
        self.secili_kutu_indeks = None
        self._teshis_panelini_guncelle()
        self.kareyi_ciz()

    def son_islemi_geri_al(self):
        """Önce aktif kare içindeki kutu düzenlemelerini, yoksa son kova taşıma kararını geri alır."""
        if self._kare_ici_undo_yigini:
            eski_liste, eski_secili = self._kare_ici_undo_yigini.pop()
            self.aktif_tespitler = eski_liste
            self.secili_kutu_indeks = eski_secili
            self._teshis_panelini_guncelle()
            self.kareyi_ciz()
            return

        if hasattr(self.panel, "karar_gecmisi") and not self.panel.karar_gecmisi.bos_mu():
            adet, yollar = self.panel.karar_gecmisi.geri_al()
            if adet > 0:
                if hasattr(self.panel, "log"):
                    self.panel.log(f"[UNDO] Editörde son kova kararı geri alındı ({adet} kare).")
                self.tara()
                if yollar:
                    st = yollar[-1].stem
                    for i, p in enumerate(self.supheli_dosyalar):
                        if p.stem == st:
                            self.editor_indeks = i
                            self.kare_yukle()
                            break

    def _kova_karari_uygula(self, hedef_kova: str, guncel_tespitler: Optional[List[Dict[str, Any]]]):
        if not self.supheli_dosyalar or self.editor_indeks >= len(self.supheli_dosyalar):
            return
        resim_yolu = self.supheli_dosyalar[self.editor_indeks]
        cikis_kok = self._cikis_kok_bul() or resim_yolu.parent.parent.parent

        kayit = kare_kova_tasi(
            resim_yolu=resim_yolu,
            kaynak_kova="inceleme",
            hedef_kova=hedef_kova,
            cikis_kok=cikis_kok,
            guncel_tespitler=guncel_tespitler,
            img_w=self._resim_orijinal_w,
            img_h=self._resim_orijinal_h,
        )
        if kayit and hasattr(self.panel, "karar_gecmisi"):
            self.panel.karar_gecmisi.ekle(kayit)

        self._tum_dosyalar = [x for x in self._tum_dosyalar if x["path"] != resim_yolu]
        self.supheli_dosyalar.pop(self.editor_indeks)

        if hasattr(self.panel, "sayaclari_guncelle"):
            self.panel.sayaclari_guncelle(len(self._tum_dosyalar))
        elif hasattr(self.panel, "sayac_rozet") and self.panel.sayac_rozet.winfo_exists():
            self.panel.sayac_rozet.config(text=f"İnceleme: {len(self._tum_dosyalar)} kare")

        if not self.supheli_dosyalar:
            self.tara()
        else:
            if self.editor_indeks >= len(self.supheli_dosyalar):
                self.editor_indeks = 0
            self.kare_yukle()

    def onayla_ve_aktar(self):
        # İnterpolasyon bayrağını insan onayıyla temizle
        temiz_kutular = []
        for k in self.aktif_tespitler:
            kk = dict(k)
            kk.pop("interpolasyon", None)
            kk.pop("hayalet_tespit", None)
            kk["conf"] = max(float(kk.get("conf", 1.0)), 0.90) if kk.get("kaynak") in ("insan_cizim", "yorunge_interpolasyon") else float(kk.get("conf", 1.0))
            temiz_kutular.append(kk)
        self._kova_karari_uygula("emin", temiz_kutular)

    def hard_negative_yap(self):
        """Kareyi uçaksız / Hard Negative (0-byte boş .txt) olarak ArkaPlan_Negatif kovasına taşır."""
        self._kova_karari_uygula("negatif", [])

    def kareyi_karantinaya_al(self):
        """Kareyi geri alınabilir şekilde Karantina klasörüne taşır (kalıcı silmez)."""
        self._kova_karari_uygula("karantina", None)

    def kareyi_reddet_sil(self):
        """Geriye dönük uyumluluk: Kalıcı silme yerine geri alınabilir karantinaya alır."""
        self.kareyi_karantinaya_al()

    def onceki_kare(self):
        if self.supheli_dosyalar and self.editor_indeks > 0:
            self.editor_indeks -= 1
            self.kare_yukle()

    def sonraki_kare(self):
        if self.supheli_dosyalar and self.editor_indeks < len(self.supheli_dosyalar) - 1:
            self.editor_indeks += 1
            self.kare_yukle()

    def _klasoru_ac(self):
        cikis_yolu = self._cikis_kok_bul()
        if not cikis_yolu or not cikis_yolu.exists():
            return
        if os.name == "nt":
            os.startfile(str(cikis_yolu))
        else:
            subprocess.Popen(["xdg-open", str(cikis_yolu)])
