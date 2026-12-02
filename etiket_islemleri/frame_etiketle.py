"""Frame Etiketle 2.0 — Active Learning, Süper Öğretmen, ROI Hızlı Eleme & Pro Editör Stüdyosu."""

from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Dict, List, Optional

from arayuz.embedded import create_tk_panel
from arayuz.tema import get_module_theme
from etiket_islemleri.frame_etiketle_benchmark import modelleri_degerlendir_ve_puanla
from etiket_islemleri.frame_etiketle_editor import FrameEtiketleEditor
from etiket_islemleri.frame_etiketle_galeri import FrameEtiketleGaleri
from etiket_islemleri.frame_etiketle_modeller import ModelHavuzuBileseni
from etiket_islemleri.frame_etiketle_motor import (
    EtiketlemeAyarlari,
    calistir_otomatik_etiketleme,
)
from etiket_islemleri.frame_etiketle_oturum import (
    ESKI_INCELEME_KLASORU,
    IMG_EXTS,
    KOVA_KLASORLERI,
    KararGecmisi,
    OturumYoneticisi,
    mevcut_oturum_bilgisi,
)
from etiket_islemleri.frame_etiketle_triage import FrameEtiketleTriage
from ortak.arayuz import pencereyi_ortala
from ortak.log import gunluk_yaz

TEMA = get_module_theme("purple")
BG_PANEL = "#030712"
BG_KUTU = "#0b1728"
BG_ENTRY = "#05101d"
BG_BTN_SEC = TEMA["btn"]
BG_BTN_SEC_HOVER = TEMA["btn_hover"]
BG_BASLAT = TEMA["btn_action"]
BG_BASLAT_AKTIF = TEMA["btn_action_hover"]
FG_VURGU = TEMA["accent"]
PURPLE_BASE = "#7c3aed"
PURPLE_HOVER = "#9333ea"
PURPLE_INACTIVE = "#0c1b2f"


class FrameEtiketlePaneli:
    SON_PANEL = None

    def __init__(self, parent):
        self.parent = parent
        FrameEtiketlePaneli.SON_PANEL = self
        self.dialog = create_tk_panel(parent)
        self.pencere = self.dialog
        self.dialog._controller = self
        self.dialog.get_content_req_height = self._hesapla_icerik_yuksekligi
        self.dialog.title("Frame Etiketle 2.0 — Akıllı Active Learning Stüdyosu")
        if getattr(self.dialog, "_panel_host", None) is None:
            self.dialog.geometry("1220x820")
            pencereyi_ortala(self.dialog, parent)
        self.dialog.configure(bg=BG_PANEL)

        # Dizin & Oturum Değişkenleri
        self.giris_var = tk.StringVar()
        varsayilan_cikis = str(Path.home() / "Downloads" / "ModelGenX_Etiketli_Veriseti")
        self.cikis_var = tk.StringVar(value=varsayilan_cikis)
        self.karar_gecmisi = KararGecmisi(maks_adim=200)
        self._son_cikis_dizini: Optional[Path] = Path(varsayilan_cikis)

        # Model & Eşik Değişkenleri
        self.model_yollari: List[str] = []
        self.model_bilgileri: Dict[str, dict] = {}
        self.sam_model_var = tk.StringVar(value="")
        self.mod_var = tk.StringVar(value="oto_etiket")
        self.eminlik_var = tk.DoubleVar(value=0.70)
        self.min_esik_var = tk.DoubleVar(value=0.20)
        self.ayrilik_esik_var = tk.DoubleVar(value=0.35)
        self.max_tespit_var = tk.IntVar(value=0)
        self.ogrenci_kolay_var = tk.DoubleVar(value=0.60)
        self.sifir_ceza_var = tk.BooleanVar(value=False)  # Varsayılan KAPALI (tuzak önlendi)
        self.fp16_var = tk.BooleanVar(value=True)

        # Süper Öğretmen Değişkenleri (Arka planda daima otomatik ve aktif çalışır)
        self.sahi_aktif_var = tk.BooleanVar(value=True)
        self.tta_aktif_var = tk.BooleanVar(value=True)  # Bütün modlar arka planda daima aktif
        self.takip_aktif_var = tk.BooleanVar(value=True)
        self.phash_aktif_var = tk.BooleanVar(value=True)
        self.negatif_yuzde_var = tk.IntVar(value=0)

        # Çalışma Durumu
        self._etiketleme_aktif = False
        self._duraklatildi = False
        self._durdur_event = threading.Event()
        self._duraklat_event = threading.Event()
        self._duraklat_event.set()
        self.aktif_sekme = "otomatik"

        self._kur()
        self._mod_degistir("oto_etiket")
        self.dialog.after(120, self._resume_kontrol_et)

        self.giris_var.trace_add("write", lambda *_a: self._resume_kontrol_et())
        self.cikis_var.trace_add("write", lambda *_a: self._resume_kontrol_et())

    def _kur(self):
        govde = tk.Frame(self.dialog, bg=BG_PANEL, padx=14, pady=10)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)
        govde.rowconfigure(1, weight=1)

        # 1. ÜST SEKME BARİ (4 Sekmeli Akıllı Stüdyo)
        ust_bar = tk.Frame(govde, bg=BG_PANEL)
        ust_bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ust_bar.columnconfigure(0, weight=1)

        sekme_kapsayici = tk.Frame(
            ust_bar, bg="#071526", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        sekme_kapsayici.pack(side="left")

        self.btn_sekme_oto = tk.Button(
            sekme_kapsayici, text="🤖  Otomatik Motor",
            bg=PURPLE_BASE, fg="white", activebackground=PURPLE_HOVER,
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=14, pady=6,
            command=lambda: self._sekme_degistir("otomatik"),
        )
        self.btn_sekme_oto.pack(side="left")

        self.btn_sekme_triage = tk.Button(
            sekme_kapsayici, text="⚡  Hızlı Eleme (Crop)",
            bg=PURPLE_INACTIVE, fg="#94a3b8", activebackground="#162b45",
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=14, pady=6,
            command=lambda: self._sekme_degistir("triage"),
        )
        self.btn_sekme_triage.pack(side="left")

        self.btn_sekme_editor = tk.Button(
            sekme_kapsayici, text="✏️  Pro Editör",
            bg=PURPLE_INACTIVE, fg="#94a3b8", activebackground="#162b45",
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=14, pady=6,
            command=lambda: self._sekme_degistir("editor"),
        )
        self.btn_sekme_editor.pack(side="left")

        self.btn_sekme_galeri = tk.Button(
            sekme_kapsayici, text="🖼️  Galeri & Dışa Aktar",
            bg=PURPLE_INACTIVE, fg="#94a3b8", activebackground="#162b45",
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=14, pady=6,
            command=lambda: self._sekme_degistir("galeri"),
        )
        self.btn_sekme_galeri.pack(side="left")

        self.sayac_rozet = tk.Label(
            ust_bar, text="İnceleme: 0 kare",
            bg="#180e29", fg="#c084fc", font=("Segoe UI", 8, "bold"),
            padx=10, pady=4, bd=1, relief="flat", highlightthickness=1, highlightbackground="#4c1d95",
        )
        self.sayac_rozet.pack(side="right")

        self.btn_yeni_islem = tk.Button(
            ust_bar, text="🔄  Yeni İşleme Hazırla",
            bg="#059669", fg="white", activebackground="#10b981", activeforeground="white",
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=12, pady=4,
            command=self._yeni_isleme_hazirla,
        )
        self.btn_yeni_islem.pack(side="right", padx=(0, 8))

        # 2. ÇALIŞMA SAYFALARI
        self.sayfalar_frame = tk.Frame(govde, bg=BG_PANEL)
        self.sayfalar_frame.grid(row=1, column=0, sticky="nsew")
        self.sayfalar_frame.columnconfigure(0, weight=1)
        self.sayfalar_frame.rowconfigure(0, weight=1)

        self.sayfa_otomatik = tk.Frame(self.sayfalar_frame, bg=BG_PANEL)
        self.sayfa_otomatik.grid(row=0, column=0, sticky="nsew")
        self.sayfa_otomatik.columnconfigure(0, weight=1)
        self.sayfa_otomatik.rowconfigure(1, weight=1)

        self.sayfa_triage = tk.Frame(self.sayfalar_frame, bg=BG_PANEL)
        self.sayfa_triage.grid(row=0, column=0, sticky="nsew")

        self.sayfa_editor = tk.Frame(self.sayfalar_frame, bg=BG_PANEL)
        self.sayfa_editor.grid(row=0, column=0, sticky="nsew")

        self.sayfa_galeri = tk.Frame(self.sayfalar_frame, bg=BG_PANEL)
        self.sayfa_galeri.grid(row=0, column=0, sticky="nsew")

        self._kur_sayfa_otomatik()
        self.triage = FrameEtiketleTriage(self.sayfa_triage, panel=self)
        self.editor = FrameEtiketleEditor(self.sayfa_editor, panel=self)
        self.galeri = FrameEtiketleGaleri(self.sayfa_galeri, panel=self)

        # Tuş yönlendirme (Triage kısayolları)
        self.dialog.bind("<space>", self._panel_kisayol_space)
        self.dialog.bind("<Key-n>", self._panel_kisayol_n)
        self.dialog.bind("<Key-x>", self._panel_kisayol_x)
        self.dialog.bind("<Control-z>", self._panel_kisayol_undo)

        self._sekme_degistir("otomatik")

    def _odak_yazi_kutusu_mu(self) -> bool:
        try:
            f = self.dialog.focus_get()
            return isinstance(f, (tk.Entry, tk.Spinbox, ttk.Combobox, tk.Text))
        except Exception:
            return False

    def _panel_kisayol_space(self, _e=None):
        if self._odak_yazi_kutusu_mu():
            return
        if self.aktif_sekme == "triage":
            self.triage.isaretlenmeyenleri_onayla()
            return "break"

    def _panel_kisayol_n(self, _e=None):
        if self._odak_yazi_kutusu_mu():
            return
        if self.aktif_sekme == "triage":
            self.triage.secilenleri_negatif_yap()
            return "break"

    def _panel_kisayol_x(self, _e=None):
        if self._odak_yazi_kutusu_mu():
            return
        if self.aktif_sekme == "triage":
            self.triage.secilenleri_karantinaya_al()
            return "break"

    def _panel_kisayol_undo(self, _e=None):
        if self._odak_yazi_kutusu_mu():
            return
        if self.aktif_sekme == "triage":
            self.triage.son_karari_geri_al()
            return "break"

    # =========================================================================
    # SEKME 1: OTOMATİK VE ÇOKLU MODEL ETİKETLEME
    # =========================================================================
    def _kur_sayfa_otomatik(self):
        root_oto = self.sayfa_otomatik

        # ADIM 1: DİZİN YAPILANDIRMASI + RESUME BANDI
        klasor_kart = tk.Frame(
            root_oto, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
            padx=12, pady=6,
        )
        klasor_kart.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        klasor_kart.columnconfigure(0, weight=1, uniform="klasor_col")
        klasor_kart.columnconfigure(1, weight=0)
        klasor_kart.columnconfigure(2, weight=1, uniform="klasor_col")

        k_baslik = tk.Frame(klasor_kart, bg=BG_KUTU)
        k_baslik.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        tk.Label(
            k_baslik, text="📁  Adım 1: Dizin Yapılandırması",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        self.lbl_giris_durum = tk.Label(k_baslik, text="", bg=BG_KUTU, fg="#64748b", font=("Segoe UI", 8))
        self.lbl_giris_durum.pack(side="right")

        sol_kutu = tk.Frame(klasor_kart, bg=BG_KUTU)
        sol_kutu.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=(0, 2))
        sol_kutu.columnconfigure(1, weight=1)
        tk.Label(sol_kutu, text="Kaynak:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.entry_giris = tk.Entry(
            sol_kutu, textvariable=self.giris_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), bd=0,
            highlightthickness=1, highlightbackground="#132c42",
        )
        self.entry_giris.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 6))
        tk.Button(
            sol_kutu, text="📂 Seç", bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER,
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
            command=self._giris_sec,
        ).grid(row=0, column=2)

        tk.Label(klasor_kart, text="➔", bg=BG_KUTU, fg="#38bdf8", font=("Segoe UI", 11, "bold")).grid(row=1, column=1, padx=6)

        sag_kutu = tk.Frame(klasor_kart, bg=BG_KUTU)
        sag_kutu.grid(row=1, column=2, sticky="ew", padx=(4, 0), pady=(0, 2))
        sag_kutu.columnconfigure(1, weight=1)
        tk.Label(sag_kutu, text="Hedef:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 6))
        self.entry_cikis = tk.Entry(
            sag_kutu, textvariable=self.cikis_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), bd=0,
            highlightthickness=1, highlightbackground="#132c42",
        )
        self.entry_cikis.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 6))
        tk.Button(
            sag_kutu, text="📂 Seç", bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER,
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
            command=self._cikis_sec,
        ).grid(row=0, column=2)

        # Resume Bilgi Bandı (Yarım kalmış oturum varsa görünür)
        self.resume_banner = tk.Frame(
            klasor_kart, bg="#062e24", padx=10, pady=4,
            highlightthickness=1, highlightbackground="#0f766e",
        )
        self.lbl_resume_ozet = tk.Label(
            self.resume_banner, text="", bg="#062e24", fg="#6ee7b7",
            font=("Segoe UI", 8, "bold"), anchor="w",
        )
        self.lbl_resume_ozet.pack(side="left", fill="x", expand=True)
        tk.Button(
            self.resume_banner, text="🗑️ Oturumu Sıfırla", bg="#451217", activebackground="#7f1d1d",
            fg="#fca5a5", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=8, pady=2,
            command=self._oturumu_sifirla_onay,
        ).pack(side="right")

        # 2 SÜTUNLU GÖVDE
        orta = tk.Frame(root_oto, bg=BG_PANEL)
        orta.grid(row=1, column=0, sticky="nsew")
        orta.columnconfigure(0, weight=1, uniform="oto")
        orta.columnconfigure(1, weight=1, uniform="oto")
        orta.rowconfigure(0, weight=1)

        # SOL KOLON: MODEL HAVUZU + OPSİYONEL SAM
        sol_kart = tk.Frame(
            orta, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
            padx=10, pady=6,
        )
        sol_kart.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sol_kart.columnconfigure(0, weight=1)
        sol_kart.rowconfigure(1, weight=1)

        m_baslik = tk.Frame(sol_kart, bg=BG_KUTU)
        m_baslik.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(m_baslik, text="🎯  Adım 2: YOLO Model(ler) Havuzu", bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 11, "bold")).pack(side="left")
        self.lbl_model_durum = tk.Label(m_baslik, text="Henüz model eklenmedi", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"))
        self.lbl_model_durum.pack(side="right")

        kart_liste_frame = tk.Frame(sol_kart, bg="#040b15", bd=1, relief="solid", highlightthickness=1, highlightbackground="#162e4a")
        kart_liste_frame.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        kart_liste_frame.columnconfigure(0, weight=1)
        kart_liste_frame.rowconfigure(0, weight=1)

        self.model_canvas = tk.Canvas(kart_liste_frame, bg="#040b15", bd=0, highlightthickness=0)
        self.model_canvas.grid(row=0, column=0, sticky="nsew")
        self.model_scrollbar = ttk.Scrollbar(kart_liste_frame, orient="vertical", command=self.model_canvas.yview)
        self.model_scrollbar.grid(row=0, column=1, sticky="ns")
        self.model_canvas.configure(yscrollcommand=self.model_scrollbar.set)

        self.model_kartlar_kapsayici = tk.Frame(self.model_canvas, bg="#040b15")
        self.model_canvas_window = self.model_canvas.create_window((0, 0), window=self.model_kartlar_kapsayici, anchor="nw")
        self.model_canvas.bind("<Configure>", lambda e: self.model_canvas.itemconfig(self.model_canvas_window, width=e.width))
        self.model_kartlar_kapsayici.bind("<Configure>", lambda _e: self.model_canvas.configure(scrollregion=self.model_canvas.bbox("all")))
        self.model_canvas.bind("<MouseWheel>", self._on_model_canvas_mousewheel)
        self.model_kartlar_kapsayici.bind("<MouseWheel>", self._on_model_canvas_mousewheel)

        self.model_havuzu = ModelHavuzuBileseni(
            kartlar_kapsayici=self.model_kartlar_kapsayici,
            canvas=self.model_canvas,
            durum_etiketi=self.lbl_model_durum,
            parent_window=self.dialog,
        )
        self.model_yollari = self.model_havuzu.model_yollari
        self.model_bilgileri = self.model_havuzu.model_bilgileri
        self.model_havuzu.guncelle()

        m_btn_bar = tk.Frame(sol_kart, bg=BG_KUTU)
        m_btn_bar.grid(row=2, column=0, sticky="ew", pady=(0, 6))
        tk.Button(
            m_btn_bar, text="➕ Model Ekle (.pt)", bg="#059669", activebackground="#10b981",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self._model_ekle,
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            m_btn_bar, text="🎯 Test Setiyle Puanla", bg="#0284c7", activebackground="#0ea5e9",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self._test_setiyle_modelleri_puanla,
        ).pack(side="left", padx=(0, 4))
        tk.Button(
            m_btn_bar, text="🗑️ Temizle", bg="#1e293b", activebackground="#334155",
            fg="#94a3b8", font=("Segoe UI", 8), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            command=self._model_temizle,
        ).pack(side="right")

        # Opsiyonel SAM Kutu Sıkılaştırma Satırı
        sam_bar = tk.Frame(sol_kart, bg="#071726", padx=8, pady=5, highlightthickness=1, highlightbackground="#122a3d")
        sam_bar.grid(row=3, column=0, sticky="ew")
        tk.Label(sam_bar, text="🪄 SAM Kutu Sıkılaştır:", bg="#071726", fg="#38bdf8", font=("Segoe UI", 8, "bold")).pack(side="left")
        self.lbl_sam_durum = tk.Label(sam_bar, text="Kapalı (Opsiyonel)", bg="#071726", fg="#64748b", font=("Segoe UI", 8), anchor="w")
        self.lbl_sam_durum.pack(side="left", fill="x", expand=True, padx=6)
        tk.Button(
            sam_bar, text="✕", bg="#1e293b", fg="#94a3b8", font=("Segoe UI", 8),
            relief="flat", bd=0, cursor="hand2", padx=6, pady=1,
            command=self._sam_temizle,
        ).pack(side="right", padx=(2, 0))
        tk.Button(
            sam_bar, text="SAM .pt Seç", bg="#0c2d48", fg="#7dd3fc", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, cursor="hand2", padx=8, pady=2,
            command=self._sam_sec,
        ).pack(side="right")

        # SAĞ KOLON: 2 MOD, SÜPER ÖĞRETMEN, EŞİKLER, 5'Lİ METRİK & AKSİYON
        sag_kart = tk.Frame(
            orta, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
            padx=10, pady=6,
        )
        sag_kart.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        sag_kart.columnconfigure(0, weight=1)
        sag_kart.rowconfigure(1, weight=1)

        e_baslik = tk.Frame(sag_kart, bg=BG_KUTU)
        e_baslik.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tk.Label(e_baslik, text="⚖️  Adım 3: Strateji & Eşikler", bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 10, "bold")).pack(side="left")

        orta_ayar = tk.Frame(sag_kart, bg=BG_KUTU)
        orta_ayar.grid(row=1, column=0, sticky="nsew", pady=(0, 4))
        orta_ayar.columnconfigure(0, weight=1)

        # 0. 2 ÇALIŞMA MODU SEÇİCİ (Kompakt)
        mod_kutu = tk.Frame(orta_ayar, bg="#071726", padx=4, pady=3, highlightthickness=1, highlightbackground="#122a3d")
        mod_kutu.pack(fill="x", pady=(0, 2))
        mod_row = tk.Frame(mod_kutu, bg="#071726")
        mod_row.pack(fill="x")
        mod_row.columnconfigure((0, 1), weight=1, uniform="mod2")

        self.btn_mod_oto = tk.Button(
            mod_row, text="⚡ Hızlı Etiketle", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, cursor="hand2", pady=3,
            command=lambda: self._mod_degistir("oto_etiket"),
        )
        self.btn_mod_oto.grid(row=0, column=0, sticky="ew", padx=(0, 2))

        self.btn_mod_aktif = tk.Button(
            mod_row, text="🎯 Aktif Öğrenme", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, cursor="hand2", pady=3,
            command=lambda: self._mod_degistir("aktif_ogrenme"),
        )
        self.btn_mod_aktif.grid(row=0, column=1, sticky="ew", padx=(2, 0))

        self.lbl_mod_aciklama = tk.Label(
            mod_kutu, text="", bg="#071726", fg="#94a3b8", font=("Segoe UI", 8), anchor="w",
        )
        self.lbl_mod_aciklama.pack(fill="x", pady=(2, 0))

        # Öğrenci Kolay Kare (Yalnızca Aktif Öğrenme modunda görünür)
        self.ogrenci_esik_kutu = tk.Frame(orta_ayar, bg="#082032", padx=8, pady=3, highlightthickness=1, highlightbackground="#0284c7")
        ogr_ic = tk.Frame(self.ogrenci_esik_kutu, bg="#082032")
        ogr_ic.pack(fill="both", expand=True)
        tk.Label(ogr_ic, text="🎯 Öğrenci Kolay Kare Eşiği:", bg="#082032", fg="#38bdf8", font=("Segoe UI", 8, "bold")).pack(side="left")
        self.lbl_ogr_kolay_val = tk.Label(ogr_ic, text="%60", bg="#082032", fg="#38bdf8", font=("Segoe UI", 9, "bold"), width=4, anchor="e")
        self.lbl_ogr_kolay_val.pack(side="right")
        tk.Scale(
            ogr_ic, from_=0.30, to=0.90, resolution=0.05, orient="horizontal", variable=self.ogrenci_kolay_var,
            bg="#082032", fg="white", troughcolor=BG_ENTRY, highlightthickness=0, bd=0, showvalue=0, sliderlength=18, width=12,
            command=lambda v: self.lbl_ogr_kolay_val.config(text=f"%{float(v)*100:.0f}"),
        ).pack(side="right", fill="x", expand=True, padx=6)

        # Kesin Eminlik Eşiği
        self._esik_kutu_ref = tk.Frame(orta_ayar, bg="#071726", padx=8, pady=3, highlightthickness=1, highlightbackground="#122a3d")
        self._esik_kutu_ref.pack(fill="both", expand=True, pady=3)
        esik_ic = tk.Frame(self._esik_kutu_ref, bg="#071726")
        esik_ic.pack(fill="both", expand=True)
        self.lbl_eminlik_baslik = tk.Label(esik_ic, text="Kesin Eminlik Eşiği (Doğrulanan):", bg="#071726", fg="#34d399", font=("Segoe UI", 8, "bold"))
        self.lbl_eminlik_baslik.pack(side="left")
        self.lbl_eminlik_val = tk.Label(esik_ic, text="%70", bg="#071726", fg="#38bdf8", font=("Segoe UI", 9, "bold"), width=4, anchor="e")
        self.lbl_eminlik_val.pack(side="right")
        self.scale_eminlik = tk.Scale(
            esik_ic, from_=0.40, to=0.95, resolution=0.01, orient="horizontal", variable=self.eminlik_var,
            bg="#071726", fg="white", troughcolor=BG_ENTRY, highlightthickness=0, bd=0, showvalue=0, sliderlength=18, width=12,
            command=lambda v: self.lbl_eminlik_val.config(text=f"%{float(v)*100:.0f}"),
        )
        self.scale_eminlik.pack(side="right", fill="x", expand=True, padx=6)

        # Minimum Şüphe Eşiği
        min_kutu = tk.Frame(orta_ayar, bg="#071726", padx=8, pady=3, highlightthickness=1, highlightbackground="#122a3d")
        min_kutu.pack(fill="both", expand=True, pady=3)
        min_ic = tk.Frame(min_kutu, bg="#071726")
        min_ic.pack(fill="both", expand=True)
        tk.Label(min_ic, text="Minimum Şüphe Eşiği (Alt Sınır):", bg="#071726", fg="#f59e0b", font=("Segoe UI", 8, "bold")).pack(side="left")
        self.lbl_min_val = tk.Label(min_ic, text="%20", bg="#071726", fg="#f59e0b", font=("Segoe UI", 9, "bold"), width=4, anchor="e")
        self.lbl_min_val.pack(side="right")
        tk.Scale(
            min_ic, from_=0.05, to=0.60, resolution=0.01, orient="horizontal", variable=self.min_esik_var,
            bg="#071726", fg="white", troughcolor=BG_ENTRY, highlightthickness=0, bd=0, showvalue=0, sliderlength=18, width=12,
            command=lambda v: self.lbl_min_val.config(text=f"%{float(v)*100:.0f}"),
        ).pack(side="right", fill="x", expand=True, padx=6)

        # Model Ayrılık Eşiği
        ayrilik_kutu = tk.Frame(orta_ayar, bg="#071726", padx=8, pady=3, highlightthickness=1, highlightbackground="#122a3d")
        ayrilik_kutu.pack(fill="both", expand=True, pady=3)
        ayr_ic = tk.Frame(ayrilik_kutu, bg="#071726")
        ayr_ic.pack(fill="both", expand=True)
        tk.Label(ayr_ic, text="Maks. Model Ayrılık Eşiği:", bg="#071726", fg="#c084fc", font=("Segoe UI", 8, "bold")).pack(side="left")
        self.lbl_ayrilik_val = tk.Label(ayr_ic, text="%35", bg="#071726", fg="#c084fc", font=("Segoe UI", 9, "bold"), width=4, anchor="e")
        self.lbl_ayrilik_val.pack(side="right")
        tk.Scale(
            ayr_ic, from_=0.15, to=0.70, resolution=0.01, orient="horizontal", variable=self.ayrilik_esik_var,
            bg="#071726", fg="white", troughcolor=BG_ENTRY, highlightthickness=0, bd=0, showvalue=0, sliderlength=18, width=12,
            command=lambda v: self.lbl_ayrilik_val.config(text=f"%{float(v)*100:.0f}"),
        ).pack(side="right", fill="x", expand=True, padx=6)

        # Maks Uçak + Sıfır Cezalı Kural (Yan Yana Kompakt Satır)
        alt_kucuk = tk.Frame(orta_ayar, bg=BG_KUTU)
        alt_kucuk.pack(fill="both", expand=True, pady=3)
        alt_kucuk.columnconfigure(0, weight=1)
        alt_kucuk.columnconfigure(1, weight=1)
        alt_kucuk.rowconfigure(0, weight=1)

        max_k = tk.Frame(alt_kucuk, bg="#071726", padx=6, pady=3, highlightthickness=1, highlightbackground="#122a3d")
        max_k.grid(row=0, column=0, sticky="nsew", padx=(0, 2))
        tk.Label(max_k, text="Maks. Uçak:", bg="#071726", fg="#38bdf8", font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Spinbox(
            max_k, from_=0, to=50, width=3, textvariable=self.max_tespit_var,
            bg="#040b15", fg="white", relief="flat", bd=1, highlightthickness=1, highlightbackground="#1e293b",
            font=("Segoe UI", 8, "bold"), justify="center",
        ).pack(side="right")
        self.lbl_max_tespit_val = tk.Label(max_k, text="Sınırsız", bg="#071726", fg="#c084fc", font=("Segoe UI", 8, "bold"))
        self.lbl_max_tespit_val.pack(side="left", padx=4)

        def _guncelle_max(*_a):
            try:
                v = int(self.max_tespit_var.get())
            except Exception:
                v = 0
            self.lbl_max_tespit_val.config(text="Sınırsız" if v == 0 else f"Maks {v}")

        self.max_tespit_var.trace_add("write", _guncelle_max)

        ceza_k = tk.Frame(alt_kucuk, bg="#071726", padx=6, pady=3, highlightthickness=1, highlightbackground="#122a3d", cursor="hand2")
        ceza_k.grid(row=0, column=1, sticky="nsew", padx=(2, 0))
        tk.Checkbutton(
            ceza_k, text="Sıfır Cezalı Kural (Katı)", variable=self.sifir_ceza_var,
            bg="#071726", fg="#cbd5e1", selectcolor="#040b15",
            activebackground="#071726", activeforeground="white", font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=4)

        # 5'Lİ CANLI METRİK KARTI + İLERLEME + AKSİYON BAR
        islem_kutu = tk.Frame(sag_kart, bg=BG_KUTU)
        islem_kutu.grid(row=2, column=0, sticky="sew", pady=(2, 0))

        metrik_frame = tk.Frame(islem_kutu, bg=BG_KUTU)
        metrik_frame.pack(fill="x", pady=(0, 4))
        metrik_frame.columnconfigure((0, 1, 2, 3, 4), weight=1, uniform="met5")

        def _metrik(col, baslik, renk):
            f = tk.Frame(metrik_frame, bg="#071726", bd=1, relief="flat", highlightthickness=1, highlightbackground="#122a3d", padx=2, pady=2)
            f.grid(row=0, column=col, sticky="nsew", padx=1)
            tk.Label(f, text=baslik, bg="#071726", fg="#8faabd", font=("Segoe UI", 7, "bold")).pack()
            val = tk.Label(f, text="-", bg="#071726", fg=renk, font=("Segoe UI", 10, "bold"))
            val.pack(pady=(1, 0))
            return val

        self.val_m_toplam = _metrik(0, "TOPLAM", "#ffffff")
        self.val_m_emin = _metrik(1, "✅ DOĞRU", "#10b981")
        self.val_m_supheli = _metrik(2, "⚠️ İNCELEME", "#f59e0b")
        self.val_m_negatif = _metrik(3, "🚫 NEGATİF", "#fb923c")
        self.val_m_atlanan = _metrik(4, "⏭️ ATLANAN", "#94a3b8")

        self.lbl_oto_durum = tk.Label(islem_kutu, text="", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"))

        self.progress_oto = ttk.Progressbar(islem_kutu, orient="horizontal", mode="determinate")
        self.progress_oto.pack(fill="x", pady=(0, 4))

        btn_aksiyon_bar = tk.Frame(islem_kutu, bg=BG_KUTU)
        btn_aksiyon_bar.pack(fill="x")

        self.btn_baslat = tk.Button(
            btn_aksiyon_bar, text="🚀  Başlat",
            bg=BG_BASLAT, activebackground=BG_BASLAT_AKTIF, fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=5,
            command=self._etiketlemeyi_baslat,
        )
        self.btn_baslat.pack(side="left", fill="x", expand=True)

        self.btn_duraklat = tk.Button(
            btn_aksiyon_bar, text="⏸️",
            bg="#334155", activebackground="#f59e0b", fg="#94a3b8",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            state="disabled", command=self._etiketlemeyi_duraklat_devam,
        )
        self.btn_duraklat.pack(side="left", padx=(3, 0))

        self.btn_iptal = tk.Button(
            btn_aksiyon_bar, text="⏹️ Durdur",
            bg="#334155", activebackground="#dc2626", fg="#94a3b8",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            state="disabled", command=self._etiketlemeyi_iptal_et,
        )
        self.btn_iptal.pack(side="left", padx=(3, 0))

        self.btn_editor_gec = tk.Button(
            btn_aksiyon_bar, text="⚡ Hızlı Eleme ▶",
            bg="#3b0764", activebackground=PURPLE_BASE, fg="#e9d5ff",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            command=lambda: self._sekme_degistir("triage"),
        )
        self.btn_editor_gec.pack(side="right", padx=(3, 0))

        self.btn_galeri_gec = tk.Button(
            btn_aksiyon_bar, text="📦 Paketle",
            bg="#064e3b", activebackground="#059669", fg="#6ee7b7",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=5,
            command=lambda: self.galeri.disa_aktar_diyalogu_ac(),
        )
        self.btn_galeri_gec.pack(side="right", padx=(3, 0))

    # =========================================================================
    # MOD, OTURUM & SEKME YÖNETİMİ
    # =========================================================================
    def _mod_degistir(self, yeni_mod: str):
        yeni_mod = "aktif_ogrenme" if yeni_mod == "aktif_ogrenme" else "oto_etiket"
        self.mod_var.set(yeni_mod)
        aktif_renk = {"oto_etiket": PURPLE_BASE, "aktif_ogrenme": "#0284c7"}

        self.btn_mod_oto.config(
            bg=aktif_renk["oto_etiket"] if yeni_mod == "oto_etiket" else PURPLE_INACTIVE,
            fg="white" if yeni_mod == "oto_etiket" else "#94a3b8",
        )
        self.btn_mod_aktif.config(
            bg=aktif_renk["aktif_ogrenme"] if yeni_mod == "aktif_ogrenme" else PURPLE_INACTIVE,
            fg="white" if yeni_mod == "aktif_ogrenme" else "#94a3b8",
        )

        self.scale_eminlik.config(state="normal")
        self.lbl_eminlik_baslik.config(text="Kesin Eminlik Eşiği (Doğrulanan):", fg="#34d399")

        if yeni_mod == "aktif_ogrenme":
            if not self.ogrenci_esik_kutu.winfo_ismapped():
                self.ogrenci_esik_kutu.pack(before=self._esik_kutu_ref, fill="both", expand=True, pady=3)
            self.lbl_mod_aciklama.config(
                text="🎯 Öğretmen vs Öğrenci: Zor/kaçırılan pozitifler ve Hard Negative adayları ayrıştırılır.",
                fg="#7dd3fc",
            )
        else:
            if self.ogrenci_esik_kutu.winfo_ismapped():
                self.ogrenci_esik_kutu.pack_forget()
            self.lbl_mod_aciklama.config(
                text="⚡ Hızlı Etiketle: Yüksek güvenli + tracker onaylı kareler direkt Doğrulanmış olur.",
                fg="#c084fc",
            )

        if hasattr(self, "model_havuzu"):
            self.model_havuzu.rol_gorunumu_ayarla(yeni_mod == "aktif_ogrenme")

    def _resume_kontrol_et(self):
        cikis = self.cikis_var.get().strip()
        giris = self.giris_var.get().strip()
        if not cikis:
            if self.resume_banner.winfo_ismapped():
                self.resume_banner.grid_forget()
            return
        bilgi = mevcut_oturum_bilgisi(Path(cikis), Path(giris) if giris else None)
        if bilgi and bilgi["islenen"] > 0:
            ek = "" if bilgi["ayni_kaynak"] else " (Farklı kaynak klasör seçili)"
            self.lbl_resume_ozet.config(
                text=f"💾 Önceki oturum: {bilgi['islenen']}/{bilgi['toplam_hedef']} kare tamamlandı — Başlat ile kaldığı yerden devam eder{ek}"
            )
            if not self.resume_banner.winfo_ismapped():
                self.resume_banner.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(4, 0))
            if not self._etiketleme_aktif:
                self.btn_baslat.config(text="▶️  Kaldığı Yerden Devam Et")
        else:
            if self.resume_banner.winfo_ismapped():
                self.resume_banner.grid_forget()
            if not self._etiketleme_aktif:
                self.btn_baslat.config(text="🚀  Başlat")

    def _oturumu_sifirla_onay(self):
        cikis = self.cikis_var.get().strip()
        if not cikis:
            return
        cevap = messagebox.askyesnocancel(
            "Oturumu Sıfırla",
            "Sadece 'session.json' oturum kaydını silip klasörleri koruyayım mı?\n\n"
            "• EVET: Klasörlerdeki (Doğrulanmış/İnceleme) mevcut resimler de dahil TÜM çıktıyı temizler.\n"
            "• HAYIR: Sadece session.json kaydını siler (resimlere dokunmaz).",
            parent=self.dialog,
        )
        if cevap is None:
            return
        ot = OturumYoneticisi(Path(cikis))
        ot.sifirla(klasorleri_sil=bool(cevap))
        self.karar_gecmisi.temizle()
        self._resume_kontrol_et()
        self.sayaclari_guncelle(0)

    def _yeni_isleme_hazirla(self):
        if getattr(self, "_etiketleme_aktif", False):
            messagebox.showinfo(
                "İşlem Sürüyor",
                "Devam eden etiketleme işlemi var. Önce duraklatın veya durdurun.",
                parent=self.dialog,
            )
            return

        for v in (self.val_m_toplam, self.val_m_emin, self.val_m_supheli, self.val_m_negatif, self.val_m_atlanan):
            v.config(text="-")
        self.progress_oto.config(maximum=100, value=0)
        self._oto_durum_guncelle("", "#94a3b8")
        self.sayac_rozet.config(text="İnceleme: 0 kare")
        self._etiketleme_aktif = False
        self._duraklatildi = False
        self._durdur_event.clear()
        self.giris_var.set("")
        self.lbl_giris_durum.config(text="", fg="#64748b")
        self._resume_kontrol_et()
        if self.aktif_sekme != "otomatik":
            self._sekme_degistir("otomatik")
        self.log("[BİLGİ] Sayaçlar sıfırlandı; yeni işleme hazır.")

    def _hesapla_icerik_yuksekligi(self):
        host = getattr(self.dialog, "_panel_host", None) or getattr(self.parent, "panel_host", None)
        if host and getattr(host, "_content_canvas", None) and host._content_canvas.winfo_exists():
            c_h = host._content_canvas.winfo_height()
            if c_h > 200:
                return c_h - 4
        if hasattr(self, "sayfa_otomatik") and self.sayfa_otomatik.winfo_exists():
            return self.sayfa_otomatik.winfo_reqheight()
        return self.dialog.winfo_reqheight()

    def _sekme_degistir(self, hedef: str):
        self.aktif_sekme = hedef
        for ad, btn in [
            ("otomatik", self.btn_sekme_oto),
            ("triage", self.btn_sekme_triage),
            ("editor", self.btn_sekme_editor),
            ("galeri", self.btn_sekme_galeri),
        ]:
            btn.configure(
                bg=PURPLE_BASE if hedef == ad else PURPLE_INACTIVE,
                fg="white" if hedef == ad else "#94a3b8",
            )

        self.sayfa_otomatik.grid_remove()
        self.sayfa_triage.grid_remove()
        self.sayfa_editor.grid_remove()
        self.sayfa_galeri.grid_remove()

        cikis_metin = self.cikis_var.get().strip()
        hedef_dizin = Path(cikis_metin) if cikis_metin else self._son_cikis_dizini

        if hedef == "otomatik":
            self.sayfa_otomatik.grid()
        elif hedef == "triage":
            self.sayfa_triage.grid()
            self.triage.tara(ozel_dizin=hedef_dizin if (hedef_dizin and hedef_dizin.exists()) else None)
            self.triage.canvas.focus_set()
        elif hedef == "editor":
            self.sayfa_editor.grid()
            self.editor.tara()
        elif hedef == "galeri":
            self.sayfa_galeri.grid()
            self.galeri.tara(ozel_dizin=hedef_dizin if (hedef_dizin and hedef_dizin.exists()) else None)

        host = getattr(self.dialog, "_panel_host", None) or getattr(self.parent, "panel_host", None)
        if host:
            self.dialog.update_idletasks()
            if hasattr(host, "_update_scroll_region"):
                host._update_scroll_region()
            if getattr(host, "_content_canvas", None) and host._content_canvas.winfo_exists():
                host._content_canvas.yview_moveto(0)
            if hedef == "editor":
                self.dialog.after_idle(self.editor.kareyi_ciz)

    def editor_kare_ac(self, stem: str):
        """Triage veya Galeri'den seçilen kareyi doğrudan Pro Editör sekmesinde açar."""
        self._sekme_degistir("editor")
        self.editor.kare_ac_stem(stem)

    def sayaclari_guncelle(self, inceleme_sayisi: Optional[int] = None):
        if inceleme_sayisi is None:
            cikis_metin = self.cikis_var.get().strip()
            d = Path(cikis_metin) if cikis_metin else self._son_cikis_dizini
            inceleme_sayisi = 0
            if d and d.exists():
                for alt in (KOVA_KLASORLERI["inceleme"], ESKI_INCELEME_KLASORU):
                    img_d = d / alt / "images"
                    if img_d.is_dir():
                        inceleme_sayisi += sum(1 for p in img_d.iterdir() if p.is_file() and p.suffix.lower() in IMG_EXTS)
        if hasattr(self, "sayac_rozet") and self.sayac_rozet.winfo_exists():
            self.sayac_rozet.config(text=f"İnceleme: {inceleme_sayisi} kare")

    def _giris_sec(self):
        yol = filedialog.askdirectory(parent=self.dialog, title="Kaynak Görsel/Frame Klasörünü Seçin")
        if yol:
            self.giris_var.set(yol)
            adet = sum(1 for f in Path(yol).rglob("*") if f.is_file() and f.suffix.lower() in IMG_EXTS)
            self.lbl_giris_durum.config(text=f"✓ {adet:,} görsel tespit edildi", fg="#34d399")

    def _cikis_sec(self):
        yol = filedialog.askdirectory(parent=self.dialog, title="Hedef Etiketli Dataset Klasörünü Seçin")
        if yol:
            self.cikis_var.set(yol)

    def _sam_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.dialog,
            title="Opsiyonel SAM / FastSAM Modeli (.pt) Seçin",
            filetypes=[("PyTorch Model (*.pt)", "*.pt"), ("Tüm Dosyalar (*.*)", "*.*")],
        )
        if yol:
            self.sam_model_var.set(yol)
            self.lbl_sam_durum.config(text=f"✓ {Path(yol).name}", fg="#34d399")

    def _sam_temizle(self):
        self.sam_model_var.set("")
        self.lbl_sam_durum.config(text="Kapalı (Opsiyonel)", fg="#64748b")

    def _on_model_canvas_mousewheel(self, event):
        if hasattr(self, "model_havuzu"):
            self.model_havuzu.on_mousewheel(event)

    def _model_ekle(self):
        if hasattr(self, "model_havuzu"):
            self.model_havuzu.model_ekle()

    def _model_temizle(self):
        if hasattr(self, "model_havuzu"):
            self.model_havuzu.model_temizle()

    def _test_setiyle_modelleri_puanla(self):
        if not self.model_yollari:
            messagebox.showwarning("Model Yok", "Lütfen önce değerlendirilecek model(ler) ekleyin.", parent=self.dialog)
            return
        test_dizini = filedialog.askdirectory(parent=self.dialog, title="Model Test/Doğrulama Klasörünü Seçin")
        if not test_dizini:
            return
        self._oto_durum_guncelle(text="Modeller test setinde sınanıyor...")
        self.log(f"[BENCHMARK] Başlatılıyor: {test_dizini}")

        def _is():
            try:
                sonuclar = modelleri_degerlendir_ve_puanla(
                    self.model_yollari,
                    test_dizini,
                    iou_esigi=0.45,
                    conf_esigi=float(self.min_esik_var.get()),
                    cihaz="auto",
                    ilerleme_cb=lambda _t, _top, msg: self.dialog.after(
                        0, lambda m=msg: self._oto_durum_guncelle(text=f"Benchmark: {m}")
                    ),
                )

                def _guncelle():
                    rapor = []
                    for m_yol, res in sonuclar.items():
                        self.model_havuzu.agirlik_ata(m_yol, res.onerilen_agirlik, f"F1: %{res.f1*100:.0f} | FP: {res.fp}")
                        rapor.append(f"• {res.model_adi}: Ağırlık {res.onerilen_agirlik:.2f}x (TP={res.tp}, FP={res.fp}, F1=%{res.f1*100:.1f})")
                    self.model_havuzu.guncelle()
                    self._oto_durum_guncelle(text="✓ Benchmark tamamlandı!", fg="#34d399")
                    messagebox.showinfo("Benchmark Tamamlandı", "\n".join(rapor), parent=self.dialog)

                self.dialog.after(0, _guncelle)
            except Exception as e:
                self.dialog.after(0, lambda err=e: messagebox.showerror("Benchmark Hatası", str(err), parent=self.dialog))

        threading.Thread(target=_is, daemon=True).start()

    def log(self, mesaj: str):
        gunluk_yaz(self.parent, mesaj)

    def _etiketlemeyi_duraklat_devam(self):
        if not self._etiketleme_aktif:
            return
        if not self._duraklatildi:
            self._duraklatildi = True
            self._duraklat_event.clear()
            self.btn_duraklat.config(text="▶️", bg="#059669", fg="white")
            self._oto_durum_guncelle(text="⏸️ İşlem duraklatıldı.")
        else:
            self._duraklatildi = False
            self._duraklat_event.set()
            self.btn_duraklat.config(text="⏸️", bg="#d97706", fg="white")
            self._oto_durum_guncelle(text="İşleme devam ediliyor...")

    def _etiketlemeyi_iptal_et(self):
        if not self._etiketleme_aktif:
            return
        if not messagebox.askyesno(
            "İşlemi Durdur (İlerleme Kaydedilir)",
            "Etiketleme durdurulsun mu?\n\n"
            "✓ Şu ana kadar tamamlanan kareler ve oturum kaydı (session.json) KORUNUR.\n"
            "✓ İstediğiniz zaman kaldığınız kareden devam edebilirsiniz.",
            parent=self.dialog,
        ):
            return
        self._oto_durum_guncelle(text="⏹️ Güvenli şekilde durduruluyor (ilerleme kaydediliyor)...")
        self._durdur_event.set()
        self._duraklat_event.set()
        self.btn_duraklat.config(state="disabled")
        self.btn_iptal.config(state="disabled")

    def _oto_durum_guncelle(self, text="", fg=None):
        if not text:
            self.lbl_oto_durum.config(text="")
            if self.lbl_oto_durum.winfo_ismapped():
                self.lbl_oto_durum.pack_forget()
            return
        kwargs = {"text": text}
        if fg is not None:
            kwargs["fg"] = fg
        self.lbl_oto_durum.config(**kwargs)
        if not self.lbl_oto_durum.winfo_ismapped():
            self.lbl_oto_durum.pack(before=self.progress_oto, anchor="w", pady=(0, 4))

    def _etiketlemeyi_baslat(self):
        giris = self.giris_var.get().strip()
        cikis = self.cikis_var.get().strip()
        if not giris or not os.path.exists(giris):
            messagebox.showerror("Hata", "Lütfen geçerli bir giriş görselleri klasörü seçin.", parent=self.dialog)
            return
        if not cikis:
            messagebox.showerror("Hata", "Lütfen bir çıkış klasörü belirleyin.", parent=self.dialog)
            return
        if not self.model_yollari:
            messagebox.showerror("Hata", "Lütfen en az bir adet YOLO model dosyası (.pt) ekleyin.", parent=self.dialog)
            return

        agirlik_haritasi = self.model_havuzu.agirlik_haritasi_al() if hasattr(self, "model_havuzu") else {}
        model_agirliklari = [agirlik_haritasi.get(yol, 1.0) for yol in self.model_yollari]
        rol_haritasi = self.model_havuzu.rol_haritasi_al() if hasattr(self, "model_havuzu") else {}
        model_rolleri = [rol_haritasi.get(yol, "ogretmen") for yol in self.model_yollari]

        try:
            secili_max = int(self.max_tespit_var.get())
        except Exception:
            secili_max = 0
        try:
            neg_yuzde = max(0, min(100, int(self.negatif_yuzde_var.get())))
        except Exception:
            neg_yuzde = 10

        ayarlar = EtiketlemeAyarlari(
            eminlik_esigi=float(self.eminlik_var.get()),
            min_esik=float(self.min_esik_var.get()),
            ayrilik_esigi=float(self.ayrilik_esik_var.get()),
            sifir_cezali=self.sifir_ceza_var.get(),
            fp16=self.fp16_var.get(),
            model_agirliklari=model_agirliklari,
            max_tespit_sayisi=secili_max,
            mod=self.mod_var.get(),
            model_rolleri=model_rolleri,
            ogrenci_kolay_esik=float(self.ogrenci_kolay_var.get()),
            cozunurluk_modu="original",
            sahi_aktif=self.sahi_aktif_var.get(),
            tta_aktif=self.tta_aktif_var.get(),
            takip_aktif=self.takip_aktif_var.get(),
            phash_dedup_aktif=self.phash_aktif_var.get(),
            negatif_orani=neg_yuzde / 100.0,
            sam_model_yolu=self.sam_model_var.get().strip(),
            devam_et=True,
        )

        self._etiketleme_aktif = True
        self._duraklatildi = False
        self._durdur_event.clear()
        self._duraklat_event.set()
        self._son_cikis_dizini = Path(cikis)

        self.btn_baslat.config(state="disabled", text="⏳ Etiketleniyor...", bg="#1e293b")
        self.btn_duraklat.config(state="normal", text="⏸️", bg="#d97706", fg="white")
        self.btn_iptal.config(state="normal", text="⏹️ Durdur", bg="#991b1b", fg="white")
        self.btn_yeni_islem.config(state="disabled", bg="#334155", fg="#94a3b8")
        self._oto_durum_guncelle(text="Süper Öğretmen motoru hazırlanıyor...")

        def _isci():
            try:
                def _ilerleme(tamam, top, msg, ist=None):
                    if self.dialog.winfo_exists():
                        self.dialog.after(0, lambda: self._ilerleme_guncelle(tamam, top, msg, ist))

                ist = calistir_otomatik_etiketleme(
                    giris, cikis, self.model_yollari, ayarlar,
                    ilerleme_cb=_ilerleme, log_cb=self.log,
                    durdur_event=self._durdur_event,
                    duraklat_event=self._duraklat_event,
                )

                def _bitti():
                    if not self.dialog.winfo_exists():
                        return
                    self._etiketleme_aktif = False
                    self._duraklatildi = False
                    self._resume_kontrol_et()

                    self.val_m_toplam.config(text=f"{ist.get('toplam', 0):,}")
                    self.val_m_emin.config(text=f"{ist.get('emin', 0):,}")
                    inc_say = ist.get("inceleme", ist.get("supheli", 0))
                    self.val_m_supheli.config(text=f"{inc_say:,}")
                    self.val_m_negatif.config(text=f"{ist.get('negatif_kaydedilen', 0):,}")
                    self.val_m_atlanan.config(text=f"{ist.get('atlanan', 0):,}")
                    self.sayaclari_guncelle(inc_say)

                    if ist.get("durduruldu"):
                        self._oto_durum_guncelle(
                            text=f"⏹️ Durduruldu — {ist.get('islenen', 0)}/{ist.get('toplam', 0)} kare oturuma kaydedildi.",
                            fg="#fbbf24",
                        )
                        return

                    if inc_say > 0:
                        cevap = messagebox.askyesno(
                            "Etiketleme Tamamlandı",
                            f"İşlem başarıyla tamamlandı!\n\n"
                            f"• Doğrulanan (Pozitif): {ist.get('emin', 0):,}\n"
                            f"• İnceleme Kuyruğu: {inc_say:,} (Yörünge kurtarılan: {ist.get('yorunge_kurtarilan', 0)})\n"
                            f"• Arka Plan Negatif (0-byte TXT): {ist.get('negatif_kaydedilen', 0):,}\n"
                            f"• Tekrar Elenen (pHash): {ist.get('tekrar_elenen', 0):,}\n\n"
                            f"İnceleme kuyruğunu 3x büyütülmüş '⚡ Hızlı Eleme (Crop)' ile 2 dakikada temizlemek ister misiniz?",
                            parent=self.dialog,
                        )
                        if cevap:
                            self._sekme_degistir("triage")
                    else:
                        if messagebox.askyesno(
                            "Etiketleme Tamamlandı",
                            f"Tüm kareler işlendi!\n\n"
                            f"• Doğrulanan: {ist.get('emin', 0):,}\n"
                            f"• Negatif (Boş TXT): {ist.get('negatif_kaydedilen', 0):,}\n\n"
                            f"Sonuçları Galeri & Dışa Aktar ekranında incelemek ister misiniz?",
                            parent=self.dialog,
                        ):
                            self._sekme_degistir("galeri")

                self.dialog.after(0, _bitti)
            except Exception as e:
                self.log(f"[!!] Etiketleme hatası: {e}")
                self.dialog.after(0, lambda err=e: messagebox.showerror("Hata", f"İşlem başarısız:\n{err}", parent=self.dialog))
            finally:
                def _garanti_coz():
                    if hasattr(self, "btn_baslat") and self.dialog.winfo_exists():
                        self._etiketleme_aktif = False
                        self._duraklatildi = False
                        self.btn_baslat.config(state="normal", bg=BG_BASLAT)
                        self.btn_duraklat.config(state="disabled", text="⏸️", bg="#334155", fg="#94a3b8")
                        self.btn_iptal.config(state="disabled", text="⏹️ Durdur", bg="#334155", fg="#94a3b8")
                        self.btn_yeni_islem.config(state="normal", bg="#059669", fg="white")
                        self._resume_kontrol_et()
                try:
                    self.dialog.after(0, _garanti_coz)
                except Exception:
                    pass

        threading.Thread(target=_isci, daemon=True).start()

    def _ilerleme_guncelle(self, tamam, top, msg, ist=None):
        self.progress_oto.config(maximum=max(top, 1), value=tamam)
        self._oto_durum_guncelle(text=msg, fg="#94a3b8")
        if ist and isinstance(ist, dict):
            try:
                self.val_m_toplam.config(text=f"{ist.get('toplam', 0):,}")
                self.val_m_emin.config(text=f"{ist.get('emin', 0):,}")
                self.val_m_supheli.config(text=f"{ist.get('inceleme', ist.get('supheli', 0)):,}")
                self.val_m_negatif.config(text=f"{ist.get('negatif_kaydedilen', 0):,}")
                self.val_m_atlanan.config(text=f"{ist.get('atlanan', 0):,}")
            except Exception:
                pass


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    FrameEtiketlePaneli(parent)
    return True


def disaridan_klasor_yukle(klasor_yolu: str, parent_uygulama=None) -> bool:
    """Başka modüllerden (ör. Videodan Frame Çek) üretilen kareleri tek tıkla Frame Etiketle'ye yükler."""
    if not klasor_yolu or not os.path.isdir(klasor_yolu):
        return False
    if parent_uygulama and hasattr(parent_uygulama, "open_item_by_text"):
        parent_uygulama.open_item_by_text("Frame Etiketle")
    panel = FrameEtiketlePaneli.SON_PANEL
    if panel and hasattr(panel, "giris_var"):
        panel.giris_var.set(str(klasor_yolu))
        try:
            adet = sum(1 for f in Path(klasor_yolu).rglob("*") if f.is_file() and f.suffix.lower() in IMG_EXTS)
            if hasattr(panel, "lbl_giris_durum"):
                panel.lbl_giris_durum.config(text=f"✓ {adet:,} görsel tespit edildi", fg="#34d399")
            if hasattr(panel, "entry_giris"):
                panel.entry_giris.config(fg="#38bdf8")
        except Exception:
            pass
        return True
    return False


if __name__ == "__main__":
    print("frame_etiketle.py - baslat.py uzerinden calistirin.")
