"""Gorsel benzerlik ile mukerrer frame temizleme ve kalite kontrol ekrani."""

import logging
import os
import threading
import time
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from analiz.mukerrer_temizleme_motor import (
    analiz_et,
    dataset_istatistikleri,
    hizli_resim_boyutu,
    roboflow_ismi_temizle,
    run_dedupe,
)
from arayuz.tema import get_module_theme
from ortak.log import gunluk_yaz

# Analiz & Temizlik -> Canlı Zümrüt Yeşil Tema
TEMA = get_module_theme("green")
BG_BTN_SEC = TEMA["btn"]
BG_BTN_SEC_HOVER = TEMA["btn_hover"]
BG_BASLAT = TEMA["btn_action"]
BG_BASLAT_AKTIF = TEMA["btn_action_hover"]
FG_VURGU = TEMA["accent"]
BG_PANEL = "#0a1f33"
BG_KUTU = "#061320"
BG_ENTRY = "#0f2d4a"

LOGGER = logging.getLogger("MukerrerTemizleme")
_OTURUM_KILIDI = threading.Lock()
_AKTIF_OTURUM = None
_BEKLEYEN_AKTARIM = None


@dataclass
class _TemizlikOturumu:
    """Temizlik işini panel ömründen bağımsız tutar."""

    giris: str
    cikis: str
    ilerleme: int = 0
    toplam: int = 0
    durum: str = "çalışıyor"
    mesaj: str = "Benzerlik ve kalite analizi çalışıyor; lütfen bekleyin..."
    hata: str = ""


class DedupeApp:
    SON_UYGULAMA = None

    def __init__(self, root, app_parent=None):
        self.root = root
        self.app_parent = app_parent
        self._oturum = None
        self._tarama_sonrasi_otomatik_analiz = False
        root.title("Veriseti Temizleyici - Görsel Benzerlik & Kalite Denetimi")
        if getattr(root, "_panel_host", None) is None:
            root.geometry("1160x780")
            root.resizable(True, True)
        root.configure(bg=BG_PANEL)

        # ttk Progressbar koyu zümrüt tema ayarı
        try:
            stil = ttk.Style()
            if "clam" in stil.theme_names():
                stil.theme_use("clam")
            stil.configure(
                "Green.Horizontal.TProgressbar",
                troughcolor="#06121e",
                bordercolor="#06121e",
                background="#10b981",
                lightcolor="#34d399",
                darkcolor="#059669",
            )
        except Exception:
            pass

        # Ana Kapsayıcı Kart Düzeni (Tam Boyut)
        ana_kapsayici = tk.Frame(root, bg=BG_PANEL, padx=14, pady=10)
        ana_kapsayici.pack(fill="both", expand=True)
        ana_kapsayici.columnconfigure(0, weight=1)
        ana_kapsayici.rowconfigure(0, weight=0)  # Klasör kartı
        ana_kapsayici.rowconfigure(1, weight=1)  # 2 Sütunlu Orta Gövde (Dikeyde Tam Boyuta Uzanır)

        # =========================================================================
        # 1. ADIM: KAYNAK VE HEDEF KLASÖRLERİ (Kompakt 2 Sütunlu Bar)
        # =========================================================================
        klasor_kart = tk.Frame(
            ana_kapsayici, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=12, pady=6,
        )
        klasor_kart.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        klasor_kart.columnconfigure(0, weight=1, uniform="klasor_col")
        klasor_kart.columnconfigure(1, weight=0)
        klasor_kart.columnconfigure(2, weight=1, uniform="klasor_col")

        klasor_baslik = tk.Frame(klasor_kart, bg=BG_KUTU)
        klasor_baslik.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        tk.Label(
            klasor_baslik, text="📁  Adım 1: Dizin Yapılandırması",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 10, "bold")
        ).pack(side="left")

        # Sol Kolon: Kaynak Veriseti (Giriş)
        self.input_var = tk.StringVar()
        sol_kutu = tk.Frame(klasor_kart, bg=BG_KUTU)
        sol_kutu.grid(row=1, column=0, sticky="ew", padx=(0, 4))
        sol_kutu.columnconfigure(1, weight=1)

        tk.Label(sol_kutu, text="Kaynak:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 6))

        self.input_entry = tk.Entry(
            sol_kutu, textvariable=self.input_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), bd=0, highlightthickness=1,
            highlightbackground="#132c42",
        )
        self.input_entry.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 6))

        tk.Button(
            sol_kutu, text="📂 Seç", bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER,
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
            command=self.pick_input,
        ).grid(row=0, column=2)

        # Orta Bağlantı Oku
        tk.Label(klasor_kart, text="➔", bg=BG_KUTU, fg="#38bdf8", font=("Segoe UI", 11, "bold")).grid(row=1, column=1, padx=6)

        # Sağ Kolon: Hedef Klasör (Çıkış)
        self.output_var = tk.StringVar()
        sag_kutu = tk.Frame(klasor_kart, bg=BG_KUTU)
        sag_kutu.grid(row=1, column=2, sticky="ew", padx=(4, 0))
        sag_kutu.columnconfigure(1, weight=1)

        tk.Label(sag_kutu, text="Hedef:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 6))

        self.output_entry = tk.Entry(
            sag_kutu, textvariable=self.output_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), bd=0, highlightthickness=1,
            highlightbackground="#132c42",
        )
        self.output_entry.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 6))

        tk.Button(
            sag_kutu, text="📂 Seç", bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER,
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
            command=self.pick_output,
        ).grid(row=0, column=2)

        # =========================================================================
        # 2 SÜTUNLU MODERN GÖVDE (DİKEYDE TÜM BOŞLUĞA UZANAN 50/50 DENGELİ GRID)
        # =========================================================================
        orta_govde = tk.Frame(ana_kapsayici, bg=BG_PANEL)
        orta_govde.grid(row=1, column=0, sticky="nsew")
        orta_govde.columnconfigure(0, weight=1, uniform="orta")
        orta_govde.columnconfigure(1, weight=1, uniform="orta")
        orta_govde.rowconfigure(0, weight=1)

        sol_kolon = tk.Frame(orta_govde, bg=BG_PANEL)
        sol_kolon.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sol_kolon.columnconfigure(0, weight=1)
        sol_kolon.rowconfigure(0, weight=1)

        sag_kolon = tk.Frame(orta_govde, bg=BG_PANEL)
        sag_kolon.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        sag_kolon.columnconfigure(0, weight=1)
        sag_kolon.rowconfigure(0, weight=0)
        sag_kolon.rowconfigure(1, weight=1)

        # Sabit motor parametreleri (Arka planda daima aktif ve otonom)
        self.roboflow_var = tk.BooleanVar(value=True)
        self.netlik_var = tk.BooleanVar(value=True)
        self.ssim_var = tk.BooleanVar(value=True)
        self.bozuk_etiket_var = tk.BooleanVar(value=True)
        self.mutlak_netlik_var = tk.BooleanVar(value=True)
        self.roi_netlik_var = tk.BooleanVar(value=True)
        self.pozlama_var = tk.BooleanVar(value=True)
        self.aykiri_kutu_var = tk.BooleanVar(value=True)

        # -------------------------------------------------------------------------
        # SOL KOLON: VERİSETİ ÖN ANALİZ & VİDEO BAZLI DAĞILIM KARTI
        # -------------------------------------------------------------------------
        self.istatistik_frame = tk.Frame(
            sol_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=16, pady=14,
        )
        self.istatistik_frame.grid(row=0, column=0, sticky="nsew")
        self.istatistik_frame.columnconfigure(0, weight=1)
        self.istatistik_frame.rowconfigure(3, weight=1)

        ist_baslik = tk.Frame(self.istatistik_frame, bg=BG_KUTU)
        ist_baslik.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        tk.Label(
            ist_baslik, text="📊  Veri Seti Dağılımı & Video Kare Analizi",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        # Tara Butonu ve Durum
        ist_ust = tk.Frame(self.istatistik_frame, bg=BG_KUTU)
        ist_ust.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        self.tara_btn = tk.Button(
            ist_ust, text="🔍  Verisetini Tara (Yenile)",
            bg=BG_BTN_SEC, fg="white", font=("Segoe UI", 9, "bold"),
            activebackground=BG_BTN_SEC_HOVER, activeforeground="white",
            relief="flat", cursor="hand2", bd=0, highlightthickness=0,
            padx=12, pady=4, command=self.dataset_tara_tetikle,
        )
        self.tara_btn.pack(side="left")

        # 3'lü Mini Metrik Kartları
        metrikler_frame = tk.Frame(self.istatistik_frame, bg=BG_KUTU)
        metrikler_frame.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        metrikler_frame.columnconfigure(0, weight=1, uniform="metrik")
        metrikler_frame.columnconfigure(1, weight=1, uniform="metrik")
        metrikler_frame.columnconfigure(2, weight=1, uniform="metrik")

        def _metrik_kutu(parent, col, baslik):
            k = tk.Frame(
                parent, bg="#071724", bd=1, relief="flat",
                highlightthickness=1, highlightbackground="#122a3d",
                padx=8, pady=8,
            )
            k.grid(row=0, column=col, sticky="nsew", padx=3)
            tk.Label(k, text=baslik, bg="#071724", fg="#8fa3bf", font=("Segoe UI", 8, "bold")).pack()
            val_lbl = tk.Label(k, text="-", bg="#071724", fg="#38BDF8", font=("Segoe UI", 16, "bold"))
            val_lbl.pack(pady=(2, 0))
            return val_lbl

        self.metric_resim_val = _metrik_kutu(metrikler_frame, 0, "TOPLAM RESİM")
        self.metric_kutu_val = _metrik_kutu(metrikler_frame, 1, "TOPLAM KUTU")
        self.metric_bozuk_val = _metrik_kutu(metrikler_frame, 2, "BOZUK ETİKET")

        self.dagilim_konteyner = tk.Frame(
            self.istatistik_frame, bg="#071724", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#122a3d",
            padx=10, pady=8,
        )
        self.dagilim_konteyner.grid(row=3, column=0, sticky="nsew")
        self.dagilim_konteyner.columnconfigure(0, weight=1)
        self.dagilim_konteyner.rowconfigure(1, weight=1)

        self.kutu_bilgi_label = tk.Label(
            self.dagilim_konteyner, text="Kutu Dağılımı: -",
            bg="#071724", fg="#34D399", font=("Segoe UI", 9, "bold"), anchor="w",
        )
        self.kutu_bilgi_label.grid(row=0, column=0, sticky="ew", padx=4, pady=(2, 6))

        # Video Frame ve Benzerlik Listesi (Treeview Tablosu)
        tablo_frame = tk.Frame(self.dagilim_konteyner, bg="#071724")
        tablo_frame.grid(row=1, column=0, sticky="nsew", padx=4, pady=2)
        tablo_frame.columnconfigure(0, weight=1)
        tablo_frame.rowconfigure(0, weight=1)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass

        style.configure(
            "VideoTree.Treeview",
            background="#071724",
            foreground="#e2e8f0",
            fieldbackground="#071724",
            rowheight=26,
            font=("Segoe UI", 9),
            borderwidth=0,
            relief="flat",
        )
        style.configure(
            "VideoTree.Treeview.Heading",
            background="#0a1f33",
            foreground="#38bdf8",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            borderwidth=0,
            padding=4,
        )
        style.map(
            "VideoTree.Treeview.Heading",
            background=[("active", "#102c47"), ("pressed", "#0f263d")],
            foreground=[("active", "#38bdf8")],
        )
        style.map(
            "VideoTree.Treeview",
            background=[("selected", "#0d3552")],
            foreground=[("selected", "#ffffff")],
        )

        self.video_tree = ttk.Treeview(
            tablo_frame,
            columns=("video", "toplam", "benzer", "durum"),
            show="headings",
            style="VideoTree.Treeview",
            selectmode="browse",
        )
        self.video_tree.heading("video", text="Video Adı / Grubu", anchor="w")
        self.video_tree.heading("toplam", text="Toplam Frame", anchor="center")
        self.video_tree.heading("benzer", text="Benzer / Silinecek", anchor="center")
        self.video_tree.heading("durum", text="Kalan Frame", anchor="center")

        self.video_tree.column("video", width=180, minwidth=120, anchor="w")
        self.video_tree.column("toplam", width=95, minwidth=80, anchor="center")
        self.video_tree.column("benzer", width=120, minwidth=100, anchor="center")
        self.video_tree.column("durum", width=95, minwidth=80, anchor="center")

        tree_scroll = ttk.Scrollbar(tablo_frame, orient="vertical", command=self.video_tree.yview)
        self.video_tree.configure(yscrollcommand=tree_scroll.set)

        self.video_tree.grid(row=0, column=0, sticky="nsew")
        tree_scroll.grid(row=0, column=1, sticky="ns")

        self._son_analiz_sonucu = None
        self._analiz_calisiyor = False
        self._son_istatistik = None
        self._hash_onbellegi = {}

        # -------------------------------------------------------------------------
        # SAĞ KOLON 1: BENZERLİK EŞİĞİ KARTI
        # -------------------------------------------------------------------------
        esik_kart = tk.Frame(
            sag_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=16, pady=14,
        )
        esik_kart.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        esik_baslik = tk.Frame(esik_kart, bg=BG_KUTU)
        esik_baslik.pack(fill="x", pady=(0, 8))
        tk.Label(
            esik_baslik, text="🎯  Benzerlik Eşiği & Hassasiyet",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        self.esik_label = tk.Label(
            esik_baslik, text="%80", bg=BG_KUTU, fg="#38BDF8",
            font=("Segoe UI", 13, "bold"),
        )
        self.esik_label.pack(side="right")

        self.esik_var = tk.DoubleVar(value=0.80)

        # Slider Çubuğu
        slider_frame = tk.Frame(esik_kart, bg=BG_KUTU)
        slider_frame.pack(fill="x", pady=(2, 0))
        tk.Scale(
            slider_frame, from_=0.50, to=0.99, resolution=0.01,
            orient="horizontal", variable=self.esik_var,
            bg=BG_KUTU, fg="white", troughcolor=BG_ENTRY,
            activebackground=BG_BTN_SEC, highlightthickness=0, bd=0,
            showvalue=0, sliderlength=24, width=15,
        ).pack(fill="x")
        self.esik_var.trace_add("write", self._esik_guncelle)

        # -------------------------------------------------------------------------
        # SAĞ KOLON 2: İŞLEM VE ÇALIŞTIRMA KARTI
        # -------------------------------------------------------------------------
        islem_kart = tk.Frame(
            sag_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=16, pady=14,
        )
        islem_kart.grid(row=1, column=0, sticky="nsew")
        islem_kart.columnconfigure(0, weight=1)

        islem_baslik = tk.Frame(islem_kart, bg=BG_KUTU)
        islem_baslik.pack(fill="x", pady=(0, 8))
        tk.Label(
            islem_baslik, text="🚀  Temizleme İşlemi",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        # Canlı Durum Bildirimi
        self.durum_label = tk.Label(
            islem_kart, text="", bg=BG_KUTU, fg="#38bdf8",
            font=("Segoe UI", 9), anchor="w"
        )
        self.durum_label.pack(fill="x", pady=(4, 4))
        self.istatistik_ozet_label = self.durum_label

        # Büyük Butonlar: 1) Analiz Et, 2) Kopyaları Temizle (Başlangıçta pasif gri)
        self.btn_analiz = tk.Button(
            islem_kart, text="🔍   Analiz Et", bg="#0284c7", fg="white",
            font=("Segoe UI", 11, "bold"), command=self.start_analiz,
            activebackground="#0369a1", activeforeground="white",
            relief="flat", cursor="hand2",
            highlightthickness=0, bd=0, takefocus=False,
            height=2,
        )
        self.btn_analiz.bind("<FocusIn>", lambda e: self.root.focus_set())
        self.btn_analiz.pack(fill="x", pady=(4, 6))

        self.btn_temizle = tk.Button(
            islem_kart, text="🗑️   Temizle", bg="#1e293b", fg="#64748b",
            font=("Segoe UI", 11, "bold"), command=self.start_temizle,
            activebackground="#1e293b", activeforeground="#64748b",
            relief="flat", cursor="arrow", state="disabled",
            highlightthickness=0, bd=0, takefocus=False,
            height=2,
        )
        self.btn_temizle.bind("<FocusIn>", lambda e: self.root.focus_set())
        self.btn_temizle.pack(fill="x", pady=(0, 8))

        # Geriye dönük uyumluluk için run_btn referansı
        self.run_btn = self.btn_temizle

        # İlerleme Çubuğu
        self.progress = ttk.Progressbar(
            islem_kart, orient="horizontal", mode="determinate",
            style="Green.Horizontal.TProgressbar"
        )
        self.progress.pack(fill="x", pady=(0, 4))

        self._aktif_oturuma_baglan()
        DedupeApp.SON_UYGULAMA = self

        global _BEKLEYEN_AKTARIM
        if _BEKLEYEN_AKTARIM is not None:
            bekleyen = _BEKLEYEN_AKTARIM
            _BEKLEYEN_AKTARIM = None
            self.root.after(150, lambda cfg=bekleyen: self.harici_klasor_uygula(**cfg))

    def harici_klasor_uygula(self, giris, cikis=None, esik=None, otomatik_temizle=False, otomatik_analiz=False):
        """Dış modüllerden gelen klasörü ve benzerlik eşiğini yükler."""
        if not self.root.winfo_exists():
            return
        self.input_var.set(str(giris))
        self.output_var.set(str(cikis or giris))
        if esik is not None:
            try:
                esik_clamped = max(0.50, min(0.99, float(esik)))
                self.esik_var.set(esik_clamped)
                self._esik_guncelle()
            except (TypeError, ValueError):
                pass
        self._son_analiz_sonucu = None
        self._hash_onbellegi.clear()
        self._tarama_sonrasi_otomatik_analiz = bool(otomatik_analiz and not otomatik_temizle)
        self.dataset_tara_tetikle()
        if otomatik_temizle:
            self.root.after(300, self.start_otomatik_analiz_ve_temizle)

    def start_otomatik_analiz_ve_temizle(self):
        """Ön analiz beklemeden doğrudan analiz ve benzer temizliğini peş peşe başlatır."""
        global _AKTIF_OTURUM
        if not self.root.winfo_exists():
            return
        with _OTURUM_KILIDI:
            if _AKTIF_OTURUM is not None and _AKTIF_OTURUM.durum == "çalışıyor":
                self._oturum = _AKTIF_OTURUM
                self._oturum_durumunu_izle()
                return
        giris = self.input_var.get().strip()
        cikis = self.output_var.get().strip()
        if not giris or not cikis:
            return

        self._son_analiz_sonucu = None
        self._oturum = _TemizlikOturumu(giris, cikis)
        with _OTURUM_KILIDI:
            _AKTIF_OTURUM = self._oturum
        self.btn_analiz.config(state="disabled")
        self.btn_temizle.config(state="disabled")
        self._set_istatistik_ozet(
            text="Otomatik benzerlik analizi ve temizlik başlatıldı..."
        )
        self.progress.configure(value=0)
        threading.Thread(
            target=self._run_worker,
            args=(
                giris,
                cikis,
                self.esik_var.get(),
                self.netlik_var.get(),
                self.ssim_var.get(),
                self.bozuk_etiket_var.get(),
                None,
                self.roboflow_var.get(),
            ),
            daemon=True,
        ).start()

    def _aktif_oturuma_baglan(self):
        with _OTURUM_KILIDI:
            oturum = _AKTIF_OTURUM
        if oturum is None:
            return
        self._oturum = oturum
        self.input_var.set(oturum.giris)
        self.output_var.set(oturum.cikis)
        self._oturum_durumunu_goster()
        if oturum.durum == "çalışıyor":
            self._oturum_durumunu_izle()

    def _oturum_durumunu_goster(self):
        oturum = self._oturum
        if oturum is None:
            return
        self.progress.configure(maximum=max(oturum.toplam, 1), value=oturum.ilerleme)
        self._set_istatistik_ozet(text=oturum.mesaj)
        self.run_btn.config(state="disabled" if oturum.durum == "çalışıyor" else "normal")
        if hasattr(self, "durum_label"):
            if oturum.toplam > 0:
                yuzde = int((oturum.ilerleme / oturum.toplam) * 100)
                self.durum_label.config(text=f"%{yuzde} - {oturum.mesaj}")
            else:
                self.durum_label.config(text=oturum.mesaj)

    def _oturum_durumunu_izle(self):
        try:
            if not self.root.winfo_exists():
                return
            self._oturum_durumunu_goster()
            if self._oturum is not None and self._oturum.durum == "çalışıyor":
                self.root.after(500, self._oturum_durumunu_izle)
        except tk.TclError:
            return

    def _set_istatistik_ozet(self, **kwargs):
        if hasattr(self, 'istatistik_ozet_label') and self.istatistik_ozet_label is not None:
            try:
                self.istatistik_ozet_label.config(**kwargs)
            except Exception:
                pass

    def _esik_guncelle(self, *_args):
        val = self.esik_var.get()
        self.esik_label.config(text=f"%{val * 100:.0f}")
        # Eşik değiştirildiğinde, önceki analiz geçersiz kalır (kullanıcı yeni eşikle 'Analiz Et'e basmalıdır)
        if self._son_analiz_sonucu is not None:
            self._son_analiz_sonucu = None
            self.btn_temizle.config(
                state="disabled",
                bg="#1e293b",
                fg="#64748b",
                activebackground="#1e293b",
                activeforeground="#64748b",
                cursor="arrow",
                text="🗑️   Temizle",
            )

    def start_analiz(self):
        """Kullanıcı 'Analiz Et' butonuna bastığında belirtilen eşikte analiz yapar ve tabloyu doldurur."""
        giris = self.input_var.get().strip()
        if not giris or not os.path.exists(giris):
            messagebox.showwarning("Uyarı", "Lütfen geçerli bir kaynak veriseti klasörü seçin.", parent=self.root)
            return
        if self._analiz_calisiyor:
            return

        self.btn_analiz.config(state="disabled", text="⏳   Analiz Ediliyor...")
        self.btn_temizle.config(
            state="disabled",
            bg="#1e293b",
            fg="#64748b",
            activebackground="#1e293b",
            activeforeground="#64748b",
            cursor="arrow",
            text="🗑️   Temizle",
        )
        self.progress.configure(value=0)
        self.durum_label.config(text=f"Eşik (%{self.esik_var.get()*100:.0f}) ve kalite filtreleri için analiz yapılıyor...")

        # Tablo satırlarını aktif hesaplama durumuna geçir
        if hasattr(self, "video_tree") and self.video_tree.winfo_exists():
            for item in self.video_tree.get_children():
                vals = list(self.video_tree.item(item, "values"))
                if len(vals) >= 4 and vals[2] == "Analiz bekleniyor":
                    vals[2] = "⏳ Hesaplanıyor..."
                    self.video_tree.item(item, values=vals)

        threading.Thread(target=self._analiz_worker, args=(giris,), daemon=True).start()

    def _analiz_worker(self, giris):
        self._analiz_calisiyor = True
        esik = self.esik_var.get()
        try:
            analiz_sonucu = analiz_et(
                giris,
                esik,
                log_fn=self.log,
                progress_fn=self.set_progress,
                netlik_filtresi=self.netlik_var.get(),
                ssim_dogrulama=self.ssim_var.get(),
                bozuk_etiket_filtresi=self.bozuk_etiket_var.get(),
                elenen_cozunurlukler=None,
                roboflow_isim_duzelt=self.roboflow_var.get(),
                hash_onbellegi=self._hash_onbellegi,
                mutlak_netlik_filtresi=self.mutlak_netlik_var.get(),
                min_netlik_esigi=18.0,
                roi_netlik=self.roi_netlik_var.get(),
                pozlama_filtresi=self.pozlama_var.get(),
                aykiri_kutu_filtresi=self.aykiri_kutu_var.get(),
            )
            self._son_analiz_sonucu = analiz_sonucu
            self._ui_after(lambda: self._analiz_tamamlandi_ui(analiz_sonucu))
        except Exception as e:
            LOGGER.exception("Analiz hatası:")
            self.log(f"[!!] Analiz hatası: {e}")
            self._ui_after(lambda err=str(e): self._analiz_hata_ui(err))
        finally:
            self._analiz_calisiyor = False

    def _analiz_hata_ui(self, hata_mesaji):
        self.btn_analiz.config(state="normal", text="🔍   Analiz Et")
        self.durum_label.config(text=f"Analiz hatası: {hata_mesaji}")
        messagebox.showerror("Analiz Hatası", hata_mesaji, parent=self.root)

    def _analiz_tamamlandi_ui(self, analiz_sonucu):
        self.btn_analiz.config(state="normal", text="🔍   Analiz Et")
        self._tablo_ve_ozet_guncelle(analiz_sonucu)

        # Analiz başarıyla bitti, artık 'Temizle' butonu aktif ve renkli hale gelir
        elenen_sayisi = len(analiz_sonucu.get("elenenler", []))
        self.btn_temizle.config(
            state="normal",
            bg=BG_BASLAT,
            fg="white",
            activebackground=BG_BASLAT_AKTIF,
            activeforeground="white",
            cursor="hand2",
            text="🗑️   Temizle",
        )
        self.progress.configure(value=0)

    def _tablo_ve_ozet_guncelle(self, analiz_sonucu):
        if not hasattr(self, "video_tree") or not self.video_tree.winfo_exists():
            return
        for item in self.video_tree.get_children():
            self.video_tree.delete(item)

        video_stats = analiz_sonucu.get("video_istatistikleri", {})
        toplam_resim = analiz_sonucu.get("toplam_resim", 0)
        toplam_elenen = len(analiz_sonucu.get("elenenler", []))
        toplam_tutulan = len(analiz_sonucu.get("tutulanlar", []))

        for v_adi, info in video_stats.items():
            toplam_kare = info.get("toplam", 0)
            elenen = info.get("elenen", 0)
            kalan = info.get("tutulan", toplam_kare - elenen)
            oran = f"%{int((elenen / toplam_kare) * 100)}" if toplam_kare > 0 else "%0"
            self.video_tree.insert(
                "", "end",
                values=(
                    v_adi or "Genel / Tanımsız",
                    f"{toplam_kare:,}",
                    f"{elenen:,} ({oran})",
                    f"{kalan:,}",
                )
            )

        # Durum özetini güncelle
        esik_yuzde = int(self.esik_var.get() * 100)
        self.durum_label.config(
            text=f"Eşik: %{esik_yuzde} | Toplam: {toplam_resim:,} | Elenen (Kopya/Bulanık/Pozlama): {toplam_elenen:,} | Temiz Kalan: {toplam_tutulan:,}"
        )

    def pick_input(self):
        secilen = filedialog.askdirectory(title="Giris klasorunu sec", parent=self.root)
        if secilen:
            self.input_var.set(secilen)
            self.dataset_tara_tetikle()

    def pick_output(self):
        secilen = filedialog.askdirectory(title="Cikis klasorunu sec", parent=self.root)
        if secilen:
            self.output_var.set(secilen)

    def log(self, mesaj):
        """Mesajı sadece sağdan açılan ana Terminal paneline ve diske yazar."""
        LOGGER.info(mesaj)
        target = self.app_parent
        if target is None:
            parent_host = getattr(self.root, "_panel_host", None)
            target = getattr(parent_host, "root", None) or getattr(self.root, "master", None) or self.root
        gunluk_yaz(target, mesaj)

    def set_progress(self, tamamlanan, toplam):
        if self._oturum is not None:
            self._oturum.ilerleme = tamamlanan
            self._oturum.toplam = toplam

        # UI güncellemesini saniyede maksimum 10 kere sınırla (throttle) - UI thread donmasını önler
        simdi = time.time()
        son_guncelleme = getattr(self, "_son_progress_zamani", 0)
        if tamamlanan < toplam and (simdi - son_guncelleme < 0.1):
            return
        self._son_progress_zamani = simdi

        def guncelle():
            if not self.root.winfo_exists():
                return
            self.progress.configure(maximum=max(toplam, 1), value=tamamlanan)
            if hasattr(self, "durum_label") and toplam > 0:
                yuzde = int((tamamlanan / toplam) * 100)
                self.durum_label.config(text=f"%{yuzde} Tamamlandı ({tamamlanan}/{toplam})")
        self._ui_after(guncelle)

    def _ui_after(self, callback):
        try:
            if self.root.winfo_exists():
                self.root.after(0, callback)
        except (tk.TclError, RuntimeError):
            pass

    def dataset_tara_tetikle(self):
        giris = self.input_var.get().strip()
        if not giris or not os.path.exists(giris):
            return
        self.tara_btn.config(state="disabled")
        self._set_istatistik_ozet(text="Veriseti taranıyor (boyutlar ve etiketler okunuyor)...")
        self.log(f">> Veriseti taranıyor: {giris}")
        threading.Thread(target=self._tara_worker, args=(giris,), daemon=True).start()

    def _tara_worker(self, giris):
        try:
            ist = dataset_istatistikleri(giris, progress_fn=self.set_progress)
            self.root.after(0, lambda: self._istatistik_arayuz_guncelle(ist))
            self.log(
                f"[OK] Tarama tamamlandı: {ist['toplam_resim']} resim, "
                f"{ist['toplam_kutu']} kutu, {ist['bozuk_etiket_sayisi']} bozuk etiket tespit edildi."
            )
        except Exception as e:
            hata_mesaji = str(e)
            self.log(f"[!!] Tarama hatası: {hata_mesaji}")
            self.root.after(
                0,
                lambda err=hata_mesaji: self._set_istatistik_ozet(text=f"Tarama hatası: {err}"),
            )
        finally:
            self.root.after(0, lambda: self.tara_btn.config(state="normal"))

    def _istatistik_arayuz_guncelle(self, ist):
        self._son_istatistik = ist
        toplam = ist["toplam_resim"]
        toplam_kutu = ist["toplam_kutu"]
        bozuk = ist["bozuk_etiket_sayisi"]
        self._set_istatistik_ozet(
            text=f"Toplam {toplam:,} resim tarandı",
        )
        if hasattr(self, "metric_resim_val"):
            self.metric_resim_val.config(text=f"{toplam:,}")
            self.metric_kutu_val.config(text=f"{toplam_kutu:,}")
            self.metric_bozuk_val.config(
                text=f"{bozuk:,}",
                fg="#f43f5e" if bozuk > 0 else "#34D399"
            )

        kutu_parcalar = []
        for k, v in ist["kutu_dagilimi"].items():
            if k == 0:
                kutu_parcalar.append(f"0 Kutu (Negatif): {v}")
            else:
                kutu_parcalar.append(f"{k} Kutu: {v}")
        self.kutu_bilgi_label.config(text="Kutu Dağılımı:  " + "  |  ".join(kutu_parcalar))

        # Video listesini doldur (Kullanıcı 'Analiz Et'e basana kadar Analiz bekleniyor yazar)
        if hasattr(self, "video_tree") and self.video_tree.winfo_exists():
            for item in self.video_tree.get_children():
                self.video_tree.delete(item)
            for v_adi, frame_sayisi in ist.get("video_frame_sayilari", {}).items():
                self.video_tree.insert(
                    "", "end",
                    values=(
                        v_adi or "Genel / Tanımsız",
                        f"{frame_sayisi:,}",
                        "Analiz bekleniyor",
                        f"{frame_sayisi:,}",
                    )
                )

        # Yeni veri tarandığında temizle butonu pasif kalmalı ve önceki analiz sıfırlanmalıdır
        self._son_analiz_sonucu = None
        self.btn_temizle.config(
            state="disabled",
            bg="#1e293b",
            fg="#64748b",
            activebackground="#1e293b",
            activeforeground="#64748b",
            cursor="arrow",
            text="🗑️   Temizle",
        )
        if getattr(self, "_tarama_sonrasi_otomatik_analiz", False):
            self._tarama_sonrasi_otomatik_analiz = False
            self.root.after(50, self.start_analiz)

    def start_temizle(self):
        """Kullanıcı 'Temizle' butonuna bastığında elenen kopyaları temizler ve hedef klasöre kaydeder."""
        global _AKTIF_OTURUM
        with _OTURUM_KILIDI:
            if _AKTIF_OTURUM is not None and _AKTIF_OTURUM.durum == "çalışıyor":
                self._oturum = _AKTIF_OTURUM
                self._oturum_durumunu_izle()
                return
        giris = self.input_var.get().strip()
        cikis = self.output_var.get().strip()
        if not giris or not cikis:
            messagebox.showerror("Hata", "Lütfen giriş ve çıkış klasörlerini seçin.", parent=self.root)
            return

        if self._son_analiz_sonucu is None:
            messagebox.showwarning("Uyarı", "Lütfen önce 'Analiz Et' butonuna basarak analizi tamamlayın.", parent=self.root)
            return

        self._oturum = _TemizlikOturumu(giris, cikis)
        with _OTURUM_KILIDI:
            _AKTIF_OTURUM = self._oturum
        self.btn_analiz.config(state="disabled")
        self.btn_temizle.config(state="disabled")
        self._set_istatistik_ozet(
            text="Temizlik işlemi ve dosya aktarımı çalışıyor; lütfen bekleyin..."
        )
        self.progress.configure(value=0)
        threading.Thread(
            target=self._run_worker,
            args=(
                giris,
                cikis,
                self.esik_var.get(),
                self.netlik_var.get(),
                self.ssim_var.get(),
                self.bozuk_etiket_var.get(),
                None,
                self.roboflow_var.get(),
            ),
            daemon=True,
        ).start()

    def start_run(self):
        """Geriye dönük uyumluluk için."""
        self.start_temizle()

    def _run_worker(self, giris, cikis, esik, netlik, ssim, bozuk_etiket, elenen_cozunurlukler, roboflow_temizle):
        try:
            self.log("[INFO] Veriseti analiz ediliyor ve kopyalar temizleniyor...")
            self.root.after(
                0,
                lambda: self._set_istatistik_ozet(
                    text="Veriseti analiz ediliyor ve kopyalar temizleniyor..."
                ),
            )
            if roboflow_temizle:
                self.log("[INFO] Roboflow uzantı temizleyici aktif: Dosyalar orijinal video ve kare yapılarına göre gruplanıyor.")

            # Eğer mevcut eşikte hazır dinamik analiz varsa onu kullan, yoksa analiz et
            hazir_analiz = self._son_analiz_sonucu
            if hazir_analiz is None:
                analiz_sonucu = analiz_et(
                    giris,
                    esik,
                    log_fn=self.log,
                    progress_fn=self.set_progress,
                    netlik_filtresi=netlik,
                    ssim_dogrulama=ssim,
                    bozuk_etiket_filtresi=bozuk_etiket,
                    elenen_cozunurlukler=None,
                    roboflow_isim_duzelt=roboflow_temizle,
                    hash_onbellegi=self._hash_onbellegi,
                    mutlak_netlik_filtresi=self.mutlak_netlik_var.get(),
                    min_netlik_esigi=18.0,
                    roi_netlik=self.roi_netlik_var.get(),
                    pozlama_filtresi=self.pozlama_var.get(),
                    aykiri_kutu_filtresi=self.aykiri_kutu_var.get(),
                )
            else:
                analiz_sonucu = hazir_analiz

            self._ui_after(lambda res=analiz_sonucu: self._tablo_ve_ozet_guncelle(res))

            elenen_sayisi = len(analiz_sonucu["elenenler"])
            self.log(f"[OK] Ön analiz tamamlandı: {len(analiz_sonucu['tutulanlar'])} tutuldu, {elenen_sayisi} elendi.")
            self.log(">> Temizlenmiş veri seti yazılıyor...")
            tutulan, elenen, kopyalanan = run_dedupe(
                giris,
                cikis,
                esik,
                log_fn=self.log,
                progress_fn=self.set_progress,
                netlik_filtresi=netlik,
                ssim_dogrulama=ssim,
                bozuk_etiket_filtresi=bozuk_etiket,
                elenen_cozunurlukler=elenen_cozunurlukler,
                roboflow_isim_duzelt=roboflow_temizle,
                onceden_hesaplanan_analiz=analiz_sonucu,
                mutlak_netlik_filtresi=self.mutlak_netlik_var.get(),
                min_netlik_esigi=18.0,
                roi_netlik=self.roi_netlik_var.get(),
                pozlama_filtresi=self.pozlama_var.get(),
                aykiri_kutu_filtresi=self.aykiri_kutu_var.get(),
            )

            mesaj = (
                f"Tutulan: {tutulan}\nElenen: {elenen}\n"
                f"Kopyalanan: {kopyalanan}\n\nRapor: {os.path.join(cikis, 'rapor.txt')}"
            )
            self.log(f"[OK] Temizlik tamamlandı! {tutulan} benzersiz resim kopyalandı, {elenen} resim elendi.")
            if self._oturum is not None:
                self._oturum.durum = "tamamlandı"
                self._oturum.mesaj = "İşlem tamamlandı. Yeni bir işlem başlatabilirsiniz."
            self._ui_after(lambda: messagebox.showinfo("Tamamlandi", mesaj, parent=self.root))

        except Exception as hata:
            self.log(f"[!!] HATA: {hata}")
            LOGGER.exception("Temizlik sırasında beklenmeyen hata:")
            if self._oturum is not None:
                self._oturum.durum = "hata"
                self._oturum.hata = str(hata)
                self._oturum.mesaj = f"Temizlik hatası: {hata}"
            self._ui_after(lambda mesaj=str(hata): messagebox.showerror("Hata", mesaj, parent=self.root))
        finally:
            def islem_sonrasi():
                if self.root.winfo_exists():
                    self.btn_analiz.config(state="normal")
                    self.btn_temizle.config(state="normal")
                    self.progress.configure(value=0)
                    self._set_istatistik_ozet(
                        text="İşlem tamamlandı. Yeni bir işlem başlatabilirsiniz."
                    )
                if self.app_parent is not None:
                    tamamlandi = getattr(self.app_parent, "modul_islemi_tamamlandi", None)
                    if tamamlandi is not None:
                        tamamlandi(__name__)

            self._ui_after(islem_sonrasi)


def disaridan_klasor_yukle(
    klasor_yolu: str,
    hedef_yolu: str = None,
    benzerlik_esigi: float = None,
    otomatik_temizle: bool = True,
    otomatik_analiz: bool = False,
    parent_uygulama=None,
) -> bool:
    """Başka modüllerden (ör. Canlı Video Etiketle) gelen klasörü Cloud Temizliğe yükler ve isteğe bağlı başlatır."""
    global _BEKLEYEN_AKTARIM
    if not klasor_yolu or not os.path.isdir(str(klasor_yolu)):
        return False

    cfg = {
        "giris": str(klasor_yolu),
        "cikis": str(hedef_yolu or klasor_yolu),
        "esik": benzerlik_esigi,
        "otomatik_temizle": bool(otomatik_temizle),
        "otomatik_analiz": bool(otomatik_analiz),
    }
    _BEKLEYEN_AKTARIM = cfg

    if parent_uygulama is not None and hasattr(parent_uygulama, "open_item_by_text"):
        parent_uygulama.open_item_by_text("Cloud Temizlik")

    if _BEKLEYEN_AKTARIM is not None and DedupeApp.SON_UYGULAMA is not None:
        app = DedupeApp.SON_UYGULAMA
        try:
            if app.root.winfo_exists():
                _BEKLEYEN_AKTARIM = None
                app.harici_klasor_uygula(**cfg)
                return True
        except Exception:
            pass
    return True


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    from arayuz.embedded import create_tk_panel
    panel = create_tk_panel(parent)
    # grab_set() çağrısı diğer modüllere ve menülere tıklanmasını kilitlediği için kaldırıldı
    DedupeApp(panel, app_parent=parent)
    return True

