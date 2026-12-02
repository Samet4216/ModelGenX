"""İki YOLO modelini hem video hem de görüntü klasöründe karşılaştırma ekranı."""

import json
import os
import shutil
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from arayuz.embedded import create_tk_panel
from arayuz.tema import get_module_theme
from etiket_islemleri.model_karsilastir_frame_motor import frame_modellerini_karsilastir
from etiket_islemleri.model_karsilastir_video_motor import modelleri_videoda_karsilastir
from ortak.arkaplan import arkaplanda_baslat
from ortak.arayuz import pencereyi_ortala
from ortak.dosya import dosya_listesi_al
from ortak.log import gunluk_yaz

# =============================================================================
# TEMA VE RENK PALETİ (ModelGenX Mavi / Canlı Siber Kobalt & OLED Siyah Estetiği)
# =============================================================================
TEMA = get_module_theme("blue")
BG_PANEL = "#030712"          # Derin OLED Siyah Zemin
BG_KART = "#081322"           # Şık Koyu Lacivert Kart Gövdesi
BG_KART_BORDER = "#142c44"    # Kart Kenarlık Rengi
BG_ENTRY = "#040b15"          # Zifiri Siyah Girdi Kutusu
BORDER_ENTRY = "#162e4a"      # Girdi Kenarlığı

# Model A (Sol Model - Çok Açık Mavi / Cyan Vurgu)
BG_MODEL_A = "#061e38"
BORDER_MODEL_A = "#0284c7"
FG_MODEL_A = "#38bdf8"
BTN_MODEL_A = "#0284c7"
BTN_MODEL_A_HOVER = "#0ea5e9"

# Model B (Sağ Model - Kapalı Lacivert / Koyu Gece Mavisi Vurgu)
BG_MODEL_B = "#030c18"
BORDER_MODEL_B = "#172d47"
FG_MODEL_B = "#94a3b8"
BTN_MODEL_B = "#0f233a"
BTN_MODEL_B_HOVER = "#173659"

# Sekme & Aksiyon Renkleri (Siber Mavi / Cyan)
BLUE_BASE = "#0284c7"
BLUE_HOVER = "#0ea5e9"
BLUE_ACTIVE = "#38bdf8"
BLUE_BG_INACTIVE = "#061220"
BLUE_BORDER = "#1e3a5f"

FG_METIN = "#ffffff"
FG_MUTED = "#cbd5e1"
FG_DIM = "#94a3b8"


def karsilastir_modeller(
    video_path, sol_model_path, sag_model_path, sol_model_adi="Model A", sag_model_adi="Model B",
    conf_threshold=0.35, frame_boyutu=(640, 640), parent=None,
):
    """Geriye dönük uyumluluk için video karşılaştırma fonksiyonu."""
    try:
        modelleri_videoda_karsilastir(
            video_path, sol_model_path, sag_model_path,
            sol_model_adi, sag_model_adi, conf_threshold, frame_boyutu, parent,
        )
        return True
    except Exception as hata:
        gunluk_yaz(parent, f"[HATA] Model karşılaştırması başarısız: {hata}")
        return False


class ModelKarsilastirPaneli:
    def __init__(self, parent):
        self.parent = parent
        self.pencere = create_tk_panel(parent)
        self.pencere.title("Model Karşılaştır")
        if getattr(self.pencere, "_panel_host", None) is None:
            self.pencere.geometry("980x720")
        self.pencere.configure(bg=BG_PANEL)
        pencereyi_ortala(self.pencere, parent)

        # Aktif Sekme ("video" veya "frame")
        self.aktif_mod = "video"

        # Model Aktiflik Durumları (Açma / Kapatma)
        self.sol_aktif = tk.BooleanVar(value=True)
        self.sag_aktif = tk.BooleanVar(value=True)

        # Ortak Model Değişkenleri
        self.sol_model = tk.StringVar()
        self.sag_model = tk.StringVar()
        self.sol_ad = tk.StringVar(value="Model A")
        self.sag_ad = tk.StringVar(value="Model B")

        # Video Modu Değişkenleri
        self.video_yolu = tk.StringVar()

        # Frame Modu Değişkenleri
        self.resim_klasoru = tk.StringVar()
        self.bulunan_resim_sayisi = 0

        # Güven Eşiği (Ortak) & Analiz Modu
        self.guven = tk.DoubleVar(value=0.35)
        self.analiz_modu = tk.StringVar(value="otonom")

        # Görsel Katmanlar & Dışa Aktarma Seçenekleri
        self.takip_cizgisi = tk.BooleanVar(value=True)
        self.skor_goster = tk.BooleanVar(value=True)
        self.hud_goster = tk.BooleanVar(value=True)
        self.video_kaydet = tk.BooleanVar(value=False)
        self.kayit_klasor_yolu = tk.StringVar(value=str(Path(os.path.expanduser("~")) / "Downloads" / "ModelGenX_Ciktilar"))

        # Silinme ve İnceleme Durumu & Önbellek
        self.model_a_silindi = False
        self.model_b_silindi = False
        self.model_a_cache = {}
        self.model_b_cache = {}

        self._kur()

    def _kur(self):
        self.pencere.get_content_req_height = lambda: 560

        govde = tk.Frame(self.pencere, bg=BG_PANEL, padx=22, pady=16)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)

        # Izgara konfigürasyonu (Dikey Akış: 3 Kart orantılı doldurur, Buton altta sabitlenir)
        govde.rowconfigure(0, weight=1)  # 1. KART: Model A & Model B
        govde.rowconfigure(1, weight=1)  # 2. KART: Test Kaynağı & Girdi Seçimi
        govde.rowconfigure(2, weight=1)  # 3. KART: Model Tespit Güven Eşiği
        govde.rowconfigure(3, weight=0)  # 4. BAŞLAT BUTONU (En Alt)

        # =========================================================================
        # 1. KART: MODEL A & MODEL B (ORTAK MODEL SEÇİMİ)
        # =========================================================================
        kart1 = tk.LabelFrame(
            govde,
            text=" 1. YOLO Modelleri (.pt) ",
            bg=BG_KART,
            fg=BLUE_ACTIVE,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=10,
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BG_KART_BORDER,
        )
        kart1.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        kart1.columnconfigure(0, weight=1)
        kart1.columnconfigure(1, weight=1)
        kart1.rowconfigure(0, weight=1)

        # SOL MODEL (Model A) - Mor / Magenta Siber Kutu
        self.sol_kutu = tk.Frame(
            kart1,
            bg=BG_MODEL_A,
            padx=14,
            pady=10,
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BORDER_MODEL_A,
        )
        self.sol_kutu.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.sol_kutu.columnconfigure(1, weight=1)
        self.sol_kutu.rowconfigure(0, weight=0)
        self.sol_kutu.rowconfigure(1, weight=1)
        self.sol_kutu.rowconfigure(2, weight=1)

        self.baslik_a = tk.Frame(self.sol_kutu, bg=BG_MODEL_A)
        self.baslik_a.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        self.lbl_baslik_a = tk.Label(self.baslik_a, text="●  Sol Model (Model A)", bg=BG_MODEL_A, fg=FG_MODEL_A, font=("Segoe UI", 9, "bold"))
        self.lbl_baslik_a.pack(side="left")

        self.lbl_silindi_a = tk.Label(
            self.baslik_a,
            text="[ ❌ SİLİNDİ ]",
            bg=BG_MODEL_A,
            fg="#ef4444",
            font=("Segoe UI", 9, "bold"),
        )

        self.btn_toggle_a = tk.Button(
            self.baslik_a,
            text="✓ Açık",
            command=self._toggle_sol_model,
            bg="#10b981",
            activebackground="#059669",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=8,
            pady=1,
        )
        self.btn_toggle_a.pack(side="right", padx=(4, 0))

        self.btn_sil_a = tk.Button(
            self.baslik_a,
            text="🗑️ Sil",
            command=lambda: self._modeli_sil("A"),
            bg="#3b111a",
            activebackground="#ef4444",
            fg="#f87171",
            activeforeground="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=8,
            pady=1,
        )
        self.btn_sil_a.pack(side="right", padx=(4, 0))

        self.btn_incele_a = tk.Button(
            self.baslik_a,
            text="🔍 İncele",
            command=lambda: self._modeli_incele("A"),
            bg="#0f2942",
            activebackground="#0284c7",
            fg="#38bdf8",
            activeforeground="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=8,
            pady=1,
        )
        self.btn_incele_a.pack(side="right")

        self.lbl_sol_dosya = tk.Label(self.sol_kutu, text="Dosya (.pt):", bg=BG_MODEL_A, fg=FG_MUTED, font=("Segoe UI", 8, "bold"))
        self.lbl_sol_dosya.grid(row=1, column=0, sticky="w", pady=3)
        self.ent_sol_model = tk.Entry(
            self.sol_kutu,
            textvariable=self.sol_model,
            bg=BG_ENTRY,
            fg=FG_METIN,
            insertbackground=FG_MODEL_A,
            relief="flat",
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_MODEL_A,
        )
        self.ent_sol_model.grid(row=1, column=1, sticky="ew", ipady=4, padx=6, pady=3)
        self.btn_sol_sec = tk.Button(
            self.sol_kutu,
            text="Seç",
            command=self._sol_model_sec,
            bg=BTN_MODEL_A,
            activebackground=BTN_MODEL_A_HOVER,
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=14,
            pady=3,
        )
        self.btn_sol_sec.grid(row=1, column=2, pady=3)

        self.lbl_sol_ad = tk.Label(self.sol_kutu, text="Görünür Ad:", bg=BG_MODEL_A, fg=FG_MUTED, font=("Segoe UI", 8, "bold"))
        self.lbl_sol_ad.grid(row=2, column=0, sticky="w", pady=3)
        self.ent_sol_ad = tk.Entry(
            self.sol_kutu,
            textvariable=self.sol_ad,
            bg=BG_ENTRY,
            fg=FG_METIN,
            insertbackground=FG_MODEL_A,
            relief="flat",
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_MODEL_A,
        )
        self.ent_sol_ad.grid(row=2, column=1, columnspan=2, sticky="ew", ipady=4, padx=(6, 0), pady=3)

        # SAĞ MODEL (Model B) - Pembe / Kırmızı Siber Kutu
        self.sag_kutu = tk.Frame(
            kart1,
            bg=BG_MODEL_B,
            padx=14,
            pady=10,
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BORDER_MODEL_B,
        )
        self.sag_kutu.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.sag_kutu.columnconfigure(1, weight=1)
        self.sag_kutu.rowconfigure(0, weight=0)
        self.sag_kutu.rowconfigure(1, weight=1)
        self.sag_kutu.rowconfigure(2, weight=1)

        self.baslik_b = tk.Frame(self.sag_kutu, bg=BG_MODEL_B)
        self.baslik_b.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        self.lbl_baslik_b = tk.Label(self.baslik_b, text="●  Sağ Model (Model B)", bg=BG_MODEL_B, fg=FG_MODEL_B, font=("Segoe UI", 9, "bold"))
        self.lbl_baslik_b.pack(side="left")

        self.lbl_silindi_b = tk.Label(
            self.baslik_b,
            text="[ ❌ SİLİNDİ ]",
            bg=BG_MODEL_B,
            fg="#ef4444",
            font=("Segoe UI", 9, "bold"),
        )

        self.btn_toggle_b = tk.Button(
            self.baslik_b,
            text="✓ Açık",
            command=self._toggle_sag_model,
            bg="#10b981",
            activebackground="#059669",
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=8,
            pady=1,
        )
        self.btn_toggle_b.pack(side="right", padx=(4, 0))

        self.btn_sil_b = tk.Button(
            self.baslik_b,
            text="🗑️ Sil",
            command=lambda: self._modeli_sil("B"),
            bg="#3b111a",
            activebackground="#ef4444",
            fg="#f87171",
            activeforeground="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=8,
            pady=1,
        )
        self.btn_sil_b.pack(side="right", padx=(4, 0))

        self.btn_incele_b = tk.Button(
            self.baslik_b,
            text="🔍 İncele",
            command=lambda: self._modeli_incele("B"),
            bg="#0f2942",
            activebackground="#0284c7",
            fg="#38bdf8",
            activeforeground="#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=8,
            pady=1,
        )
        self.btn_incele_b.pack(side="right")

        self.lbl_sag_dosya = tk.Label(self.sag_kutu, text="Dosya (.pt):", bg=BG_MODEL_B, fg=FG_MUTED, font=("Segoe UI", 8, "bold"))
        self.lbl_sag_dosya.grid(row=1, column=0, sticky="w", pady=3)
        self.ent_sag_model = tk.Entry(
            self.sag_kutu,
            textvariable=self.sag_model,
            bg=BG_ENTRY,
            fg=FG_METIN,
            insertbackground=FG_MODEL_B,
            relief="flat",
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_MODEL_B,
        )
        self.ent_sag_model.grid(row=1, column=1, sticky="ew", ipady=4, padx=6, pady=3)
        self.btn_sag_sec = tk.Button(
            self.sag_kutu,
            text="Seç",
            command=self._sag_model_sec,
            bg=BTN_MODEL_B,
            activebackground=BTN_MODEL_B_HOVER,
            fg="white",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=14,
            pady=3,
        )
        self.btn_sag_sec.grid(row=1, column=2, pady=3)

        self.lbl_sag_ad = tk.Label(self.sag_kutu, text="Görünür Ad:", bg=BG_MODEL_B, fg=FG_MUTED, font=("Segoe UI", 8, "bold"))
        self.lbl_sag_ad.grid(row=2, column=0, sticky="w", pady=3)
        self.ent_sag_ad = tk.Entry(
            self.sag_kutu,
            textvariable=self.sag_ad,
            bg=BG_ENTRY,
            fg=FG_METIN,
            insertbackground=FG_MODEL_B,
            relief="flat",
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_MODEL_B,
        )
        self.ent_sag_ad.grid(row=2, column=1, columnspan=2, sticky="ew", ipady=4, padx=(6, 0), pady=3)

        # =========================================================================
        # 2. KART: TEST KAYNAĞI & GÖRSEL KATMANLAR (YAN YANA 2 SÜTUNLU YERLEŞİM)
        # =========================================================================
        kart2 = tk.LabelFrame(
            govde,
            text=" 2. Test Kaynağı & Girdi Seçimi ",
            bg=BG_KART,
            fg=BLUE_ACTIVE,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=10,
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BG_KART_BORDER,
        )
        kart2.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        kart2.columnconfigure(0, weight=1, uniform="kart2_sutun")
        kart2.columnconfigure(1, weight=1, uniform="kart2_sutun")
        kart2.rowconfigure(0, weight=1)

        # -------------------------------------------------------------------------
        # SOL SÜTUN: Girdi Türü, Dosya Seçimi, Kayıt Hedef Klasörü ve Durum Bilgisi
        # -------------------------------------------------------------------------
        sol_kolon = tk.Frame(kart2, bg=BG_KART)
        sol_kolon.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        sol_kolon.columnconfigure(0, weight=1)

        # Mod Değiştirici Buton Barı (Modern Segmented Pill Kontrolü)
        mod_secici_bar = tk.Frame(sol_kolon, bg=BG_KART)
        mod_secici_bar.pack(anchor="w", pady=(0, 4))

        tk.Label(
            mod_secici_bar,
            text="Girdi Türü:",
            bg=BG_KART,
            fg=FG_METIN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 8))

        # Modern Hap (Pill) Kapsayıcı
        self.mod_kapsayici = tk.Frame(
            mod_secici_bar,
            bg="#061220",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#1e293b",
            padx=2,
            pady=2,
        )
        self.mod_kapsayici.pack(side="left")

        self.btn_mod_video = tk.Button(
            self.mod_kapsayici,
            text="🎬 Video Dosyası",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=14,
            pady=3,
            command=lambda: self._mod_degistir("video"),
        )
        self.btn_mod_video.pack(side="left", padx=1)

        self.btn_mod_frame = tk.Button(
            self.mod_kapsayici,
            text="🖼️ Görseller Klasörü",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=14,
            pady=3,
            command=lambda: self._mod_degistir("frame"),
        )
        self.btn_mod_frame.pack(side="left", padx=1)

        # 1. Satır: Test Kaynağı Seçim Kapsayıcısı
        girdi_satir = tk.Frame(sol_kolon, bg=BG_KART)
        girdi_satir.pack(fill="x", pady=(3, 2))
        girdi_satir.columnconfigure(0, weight=1)

        self.lbl_girdi_ad = tk.Label(
            girdi_satir,
            text="Test Kaynağı:",
            anchor="w",
            bg=BG_KART,
            fg=FG_MUTED,
            font=("Segoe UI", 8, "bold"),
        )
        self.lbl_girdi_ad.pack(fill="x", pady=(0, 2))

        girdi_kutu = tk.Frame(girdi_satir, bg=BG_KART)
        girdi_kutu.pack(fill="x")
        girdi_kutu.columnconfigure(0, weight=1)

        self.entry_girdi = tk.Entry(
            girdi_kutu,
            textvariable=self.video_yolu,
            bg=BG_ENTRY,
            fg="white",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER_ENTRY,
        )
        self.entry_girdi.grid(row=0, column=0, sticky="ew", ipady=4, padx=(0, 8))

        self.btn_girdi_sec = tk.Button(
            girdi_kutu,
            text="Video Seç",
            width=12,
            command=self._video_sec,
            bg=BLUE_BASE,
            activebackground=BLUE_HOVER,
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            pady=3,
        )
        self.btn_girdi_sec.grid(row=0, column=1)

        # 2. Satır: Kayıt Hedef Klasörü (Videoyu Kaydet açıkken aktif, kapalıyken gri pasif)
        self.kayit_satir = tk.Frame(sol_kolon, bg=BG_KART)
        self.kayit_satir.pack(fill="x", pady=(3, 2))
        self.kayit_satir.columnconfigure(0, weight=1)

        self.lbl_kayit_baslik = tk.Label(
            self.kayit_satir,
            text="Kayıt Hedef Klasörü (MP4):",
            anchor="w",
            bg=BG_KART,
            fg="#64748b",
            font=("Segoe UI", 8, "bold"),
        )
        self.lbl_kayit_baslik.pack(fill="x", pady=(0, 2))

        self.kayit_kutu = tk.Frame(self.kayit_satir, bg=BG_KART)
        self.kayit_kutu.pack(fill="x")
        self.kayit_kutu.columnconfigure(0, weight=1)

        self.entry_kayit = tk.Entry(
            self.kayit_kutu,
            textvariable=self.kayit_klasor_yolu,
            bg="#030712",
            fg="#475569",
            insertbackground="#38bdf8",
            relief="flat",
            font=("Segoe UI", 9),
            bd=0,
            highlightthickness=1,
            highlightbackground="#1e293b",
            state="disabled",
        )
        self.entry_kayit.grid(row=0, column=0, sticky="ew", ipady=4, padx=(0, 8))

        self.btn_kayit_sec = tk.Button(
            self.kayit_kutu,
            text="Klasör Seç",
            width=12,
            command=self._kayit_klasoru_sec,
            bg="#1e293b",
            activebackground="#334155",
            fg="#64748b",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="arrow",
            bd=0,
            pady=3,
            state="disabled",
        )
        self.btn_kayit_sec.grid(row=0, column=1)

        # Durum ve Bilgilendirme Metni
        self.lbl_girdi_durum = tk.Label(
            sol_kolon,
            text="",
            bg=BG_KART,
            fg="#34d399",
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        )
        self.lbl_girdi_durum.pack(fill="x", pady=(1, 0))

        # Geriye dönük uyumluluk referansları
        self.lbl_video_durum = self.lbl_girdi_durum
        self.lbl_sayac = self.lbl_girdi_durum

        # -------------------------------------------------------------------------
        # SAĞ SÜTUN: Görsel Katmanlar & Dışa Aktarma (2x2 Buton Matrisi)
        # -------------------------------------------------------------------------
        self.katmanlar_kapsayici = tk.Frame(kart2, bg=BG_KART)
        self.katmanlar_kapsayici.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.katmanlar_kapsayici.columnconfigure(0, weight=1)
        self.katmanlar_kapsayici.columnconfigure(1, weight=1)
        self.katmanlar_kapsayici.rowconfigure(0, weight=1)
        self.katmanlar_kapsayici.rowconfigure(1, weight=1)

        self.btn_takip = self._toggle_buton_olustur(self.katmanlar_kapsayici, "İzleme Çizgisi (Track)", self.takip_cizgisi)
        self.btn_takip.grid(row=0, column=0, sticky="nsew", padx=(0, 4), pady=(0, 4))

        self.btn_skor = self._toggle_buton_olustur(self.katmanlar_kapsayici, "Güven Skoru Göster", self.skor_goster)
        self.btn_skor.grid(row=0, column=1, sticky="nsew", padx=(4, 0), pady=(0, 4))

        self.btn_hud = self._toggle_buton_olustur(self.katmanlar_kapsayici, "Canlı Telemetri HUD", self.hud_goster)
        self.btn_hud.grid(row=1, column=0, sticky="nsew", padx=(0, 4), pady=(4, 0))

        self.btn_kaydet = self._toggle_buton_olustur(
            self.katmanlar_kapsayici,
            "💾 Videoyu Kaydet (.mp4)",
            self.video_kaydet,
            on_degisim=self._kayit_toggle_tetiklendi,
        )
        self.btn_kaydet.grid(row=1, column=1, sticky="nsew", padx=(4, 0), pady=(4, 0))

        # =========================================================================
        # 3. KART: ANALİZ MODU & MODEL TESPİT GÜVEN EŞİĞİ
        # =========================================================================
        kart3 = tk.LabelFrame(
            govde,
            text=" 3. Analiz Modu & Model Tespit Güven Eşiği ",
            bg=BG_KART,
            fg=BLUE_ACTIVE,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=12,
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BG_KART_BORDER,
        )
        kart3.grid(row=2, column=0, sticky="nsew", pady=(0, 12))
        kart3.columnconfigure(0, weight=1)
        kart3.rowconfigure(0, weight=1)

        kart3_ic = tk.Frame(kart3, bg=BG_KART)
        kart3_ic.grid(row=0, column=0, sticky="ew")

        # Analiz Modu Segmented Pill (Otonom vs Manuel)
        mod_satir = tk.Frame(kart3_ic, bg=BG_KART)
        mod_satir.pack(fill="x", pady=(0, 6))

        tk.Label(
            mod_satir,
            text="Karşılaştırma Modu:",
            bg=BG_KART,
            fg=FG_METIN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 10))

        mod_pill = tk.Frame(mod_satir, bg=BG_ENTRY, bd=1, relief="solid", highlightthickness=1, highlightbackground=BORDER_ENTRY)
        mod_pill.pack(side="left", fill="x", expand=True)
        mod_pill.columnconfigure(0, weight=1)
        mod_pill.columnconfigure(1, weight=1)

        self.btn_analiz_otonom = tk.Button(
            mod_pill,
            text="🤖  Otonom Mod (BoT-SORT + Köprü + Ayna + Kritik Onay)",
            command=lambda: self._analiz_modu_degistir("otonom"),
            bg=BLUE_BASE,
            activebackground=BLUE_HOVER,
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            pady=6,
        )
        self.btn_analiz_otonom.grid(row=0, column=0, sticky="ew", padx=2, pady=2)

        self.btn_analiz_manuel = tk.Button(
            mod_pill,
            text="⚖️  Manuel Mod (Tüm Bloklar Hakeme Sorulur)",
            command=lambda: self._analiz_modu_degistir("manuel"),
            bg="#061220",
            activebackground="#0f1f33",
            fg=FG_DIM,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            pady=6,
        )
        self.btn_analiz_manuel.grid(row=0, column=1, sticky="ew", padx=2, pady=2)

        self.lbl_analiz_mod_bilgi = tk.Label(
            kart3_ic,
            text="🤖 OTONOM MOD: Video tek seferde BoT-SORT, Köprü ve Ayna testleriyle çözülür; en sonda yalnızca ≤ 5 kritik olay onayınıza sunulur.",
            bg=BG_KART,
            fg="#38bdf8",
            font=("Segoe UI", 8),
            anchor="w",
        )
        self.lbl_analiz_mod_bilgi.pack(fill="x", pady=(0, 10))

        # Barın üstünde başlık ve değer kutusu (0.35 gibi)
        guven_ust_bar = tk.Frame(kart3_ic, bg=BG_KART)
        guven_ust_bar.pack(fill="x", pady=(0, 6))

        tk.Label(
            guven_ust_bar,
            text="Güven Eşiği (Conf):",
            bg=BG_KART,
            fg=FG_METIN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        self.guven_kutu = tk.Label(
            guven_ust_bar,
            text=f"{self.guven.get():.2f}",
            bg="#082038",
            fg=BLUE_ACTIVE,
            font=("Consolas", 11, "bold"),
            padx=16,
            pady=4,
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground=BLUE_BASE,
        )
        self.guven_kutu.pack(side="right")
        self.guven_rozet = self.guven_kutu

        # Slider Çubuğu
        self.guven_slider = tk.Scale(
            kart3_ic,
            from_=0.05,
            to=0.95,
            resolution=0.01,
            orient="horizontal",
            variable=self.guven,
            bg=BG_KART,
            fg=BLUE_ACTIVE,
            troughcolor=BG_ENTRY,
            activebackground=BLUE_ACTIVE,
            highlightthickness=0,
            bd=0,
            showvalue=0,
            width=16,
            sliderlength=28,
            command=self._guven_guncelle,
        )
        self.guven_slider.pack(fill="x", pady=(2, 2))

        # =========================================================================
        # 4. AKSİYON BUTONU (EN ALT)
        # =========================================================================
        self.baslat_btn = tk.Button(
            govde,
            text="",
            command=self._baslat,
            bg=BLUE_BASE,
            activebackground=BLUE_HOVER,
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=20,
            pady=13,
        )
        self.baslat_btn.grid(row=3, column=0, sticky="ew")

        # Hakemlik Konsolu Yeniden Açma Butonu
        self.btn_hakem_konsolu = tk.Button(
            govde,
            text="⚖️  Son Analizin Hakem Konsolunu Aç (Zaman Çizelgesi & Karar)",
            command=self._son_hakemlik_konsolunu_ac,
            bg="#0f2942",
            activebackground="#1b4975",
            fg="#38bdf8",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            cursor="hand2",
            bd=1,
            highlightthickness=1,
            highlightbackground="#0284c7",
            padx=16,
            pady=9,
            state="disabled",
        )
        self.btn_hakem_konsolu.grid(row=4, column=0, sticky="ew", pady=(8, 0))

        # Model isim değişikliklerini dinle
        self.sol_ad.trace_add("write", lambda *_: self._buton_metnini_guncelle())
        self.sag_ad.trace_add("write", lambda *_: self._buton_metnini_guncelle())

        # İlk görünümü video modu olarak aç ve kart durumlarını güncelle
        self._mod_degistir("video")
        self._analiz_modu_degistir(self.analiz_modu.get())
        self._kart_durumlarini_guncelle()

    def _kayit_toggle_tetiklendi(self):
        """Videoyu Kaydet seçeneği açıldığında/kapandığında kayıt klasörü kutusunu aktif/pasif yapar."""
        cift_model = bool(self.sol_aktif.get() and self.sag_aktif.get())
        aktif = self.video_kaydet.get() and (not cift_model)
        if aktif:
            if hasattr(self, "lbl_kayit_baslik"):
                self.lbl_kayit_baslik.configure(fg=BLUE_ACTIVE)
            if hasattr(self, "entry_kayit"):
                self.entry_kayit.configure(state="normal", bg=BG_ENTRY, fg="white", highlightbackground=BLUE_ACTIVE)
            if hasattr(self, "btn_kayit_sec"):
                self.btn_kayit_sec.configure(state="normal", bg=BLUE_BASE, fg="white", cursor="hand2")
        else:
            if hasattr(self, "lbl_kayit_baslik"):
                self.lbl_kayit_baslik.configure(fg="#64748b")
            if hasattr(self, "entry_kayit"):
                self.entry_kayit.configure(state="disabled", bg="#030712", fg="#475569", highlightbackground="#1e293b")
            if hasattr(self, "btn_kayit_sec"):
                self.btn_kayit_sec.configure(state="disabled", bg="#1e293b", fg="#64748b", cursor="arrow")

    def _kayit_klasoru_sec(self):
        """Kayıt edilecek MP4 videosunun hedef klasörünü seçtirir."""
        secilen = filedialog.askdirectory(parent=self.pencere, title="Kaydedilecek Video Çıktı Klasörünü Seçin")
        if secilen:
            self.kayit_klasor_yolu.set(secilen)

    def _toggle_buton_olustur(self, parent, metin, degisken, on_degisim=None):
        def _tikla():
            if not getattr(btn, "_kullanici_etkin", True):
                return
            degisken.set(not degisken.get())
            _gorsel_guncelle()
            if on_degisim:
                on_degisim()

        def _gorsel_guncelle():
            etkin = getattr(btn, "_kullanici_etkin", True)
            aktif = degisken.get()
            if not etkin:
                btn.configure(
                    text=("✓  " if aktif else "○  ") + metin,
                    bg="#050c18",
                    fg="#475569",
                    highlightbackground="#142334",
                    font=("Segoe UI", 9, "normal"),
                    cursor="arrow",
                )
            else:
                btn.configure(
                    text=("✓  " if aktif else "○  ") + metin,
                    bg="#0d2948" if aktif else BG_ENTRY,
                    fg="#38bdf8" if aktif else FG_MUTED,
                    highlightbackground="#0284c7" if aktif else BORDER_ENTRY,
                    font=("Segoe UI", 9, "bold" if aktif else "normal"),
                    cursor="hand2",
                )

        btn = tk.Button(
            parent,
            text=("✓  " if degisken.get() else "○  ") + metin,
            command=_tikla,
            bg="#0d2948" if degisken.get() else BG_ENTRY,
            activebackground="#143c68",
            fg="#38bdf8" if degisken.get() else FG_MUTED,
            font=("Segoe UI", 9, "bold" if degisken.get() else "normal"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground="#0284c7" if degisken.get() else BORDER_ENTRY,
            cursor="hand2",
            padx=10,
            pady=7,
        )
        btn._gorsel_guncelle = _gorsel_guncelle
        btn._kullanici_etkin = True
        return btn

    def _toggle_sol_model(self):
        """Sol model kartını açar veya kapatır."""
        yeni = not self.sol_aktif.get()
        if not yeni and not self.sag_aktif.get():
            messagebox.showwarning("Model Gerekli", "En az bir model açık olmalıdır. İki modeli de aynı anda kapatamazsınız.", parent=self.pencere)
            return
        self.sol_aktif.set(yeni)
        self._kart_durumlarini_guncelle()

    def _toggle_sag_model(self):
        """Sağ model kartını açar veya kapatır."""
        yeni = not self.sag_aktif.get()
        if not yeni and not self.sol_aktif.get():
            messagebox.showwarning("Model Gerekli", "En az bir model açık olmalıdır. İki modeli de aynı anda kapatamazsınız.", parent=self.pencere)
            return
        self.sag_aktif.set(yeni)
        self._kart_durumlarini_guncelle()

    def _kart_durumlarini_guncelle(self):
        """Kartların aktif/pasif görsel durumlarını ve form bileşenlerini günceller."""
        sol_on = self.sol_aktif.get()
        sag_on = self.sag_aktif.get()

        # Sol Kart (Model A)
        if self.model_a_silindi:
            self.lbl_silindi_a.pack(side="left", padx=(6, 0))
            self.btn_toggle_a.configure(text="✕ Silindi", bg="#1f2937", activebackground="#1f2937", state="disabled")
            self.sol_kutu.configure(bg="#0f172a", highlightbackground="#374151")
            self.baslik_a.configure(bg="#0f172a")
            self.lbl_baslik_a.configure(bg="#0f172a", fg="#94a3b8")
            self.lbl_sol_dosya.configure(bg="#0f172a", fg="#475569")
            self.lbl_sol_ad.configure(bg="#0f172a", fg="#475569")
            self.ent_sol_model.configure(state="disabled", bg="#020617", fg="#475569", highlightbackground="#374151")
            self.ent_sol_ad.configure(state="disabled", bg="#020617", fg="#475569", highlightbackground="#374151")
            self.btn_sol_sec.configure(state="disabled", bg="#1e293b", fg="#475569")
            self.btn_sil_a.configure(state="disabled", bg="#1e293b", fg="#475569")
        elif sol_on:
            if hasattr(self, "lbl_silindi_a"):
                self.lbl_silindi_a.pack_forget()
            self.btn_toggle_a.configure(text="✓ Açık", bg="#10b981", activebackground="#059669", state="normal")
            self.sol_kutu.configure(bg=BG_MODEL_A, highlightbackground=BORDER_MODEL_A)
            self.baslik_a.configure(bg=BG_MODEL_A)
            self.lbl_baslik_a.configure(bg=BG_MODEL_A, fg=FG_MODEL_A)
            self.lbl_sol_dosya.configure(bg=BG_MODEL_A, fg=FG_MUTED)
            self.lbl_sol_ad.configure(bg=BG_MODEL_A, fg=FG_MUTED)
            self.ent_sol_model.configure(state="normal", bg=BG_ENTRY, fg=FG_METIN, highlightbackground=BORDER_MODEL_A)
            self.ent_sol_ad.configure(state="normal", bg=BG_ENTRY, fg=FG_METIN, highlightbackground=BORDER_MODEL_A)
            self.btn_sol_sec.configure(state="normal", bg=BTN_MODEL_A, fg="white")
            self.btn_sil_a.configure(state="normal", bg="#3b111a", fg="#f87171")
        else:
            if hasattr(self, "lbl_silindi_a"):
                self.lbl_silindi_a.pack_forget()
            self.btn_toggle_a.configure(text="✕ Kapalı", bg="#334155", activebackground="#475569", state="normal")
            self.sol_kutu.configure(bg="#070a12", highlightbackground="#1e293b")
            self.baslik_a.configure(bg="#070a12")
            self.lbl_baslik_a.configure(bg="#070a12", fg="#475569")
            self.lbl_sol_dosya.configure(bg="#070a12", fg="#334155")
            self.lbl_sol_ad.configure(bg="#070a12", fg="#334155")
            self.ent_sol_model.configure(state="disabled", bg="#04060a", fg="#475569", highlightbackground="#1e293b")
            self.ent_sol_ad.configure(state="disabled", bg="#04060a", fg="#475569", highlightbackground="#1e293b")
            self.btn_sol_sec.configure(state="disabled", bg="#1e293b", fg="#475569")
            self.btn_sil_a.configure(state="disabled", bg="#1e293b", fg="#475569")

        # Sağ Kart (Model B)
        if self.model_b_silindi:
            self.lbl_silindi_b.pack(side="left", padx=(6, 0))
            self.btn_toggle_b.configure(text="✕ Silindi", bg="#1f2937", activebackground="#1f2937", state="disabled")
            self.sag_kutu.configure(bg="#0f172a", highlightbackground="#374151")
            self.baslik_b.configure(bg="#0f172a")
            self.lbl_baslik_b.configure(bg="#0f172a", fg="#94a3b8")
            self.lbl_sag_dosya.configure(bg="#0f172a", fg="#475569")
            self.lbl_sag_ad.configure(bg="#0f172a", fg="#475569")
            self.ent_sag_model.configure(state="disabled", bg="#020617", fg="#475569", highlightbackground="#374151")
            self.ent_sag_ad.configure(state="disabled", bg="#020617", fg="#475569", highlightbackground="#374151")
            self.btn_sag_sec.configure(state="disabled", bg="#1e293b", fg="#475569")
            self.btn_sil_b.configure(state="disabled", bg="#1e293b", fg="#475569")
        elif sag_on:
            if hasattr(self, "lbl_silindi_b"):
                self.lbl_silindi_b.pack_forget()
            self.btn_toggle_b.configure(text="✓ Açık", bg="#10b981", activebackground="#059669", state="normal")
            self.sag_kutu.configure(bg=BG_MODEL_B, highlightbackground=BORDER_MODEL_B)
            self.baslik_b.configure(bg=BG_MODEL_B)
            self.lbl_baslik_b.configure(bg=BG_MODEL_B, fg=FG_MODEL_B)
            self.lbl_sag_dosya.configure(bg=BG_MODEL_B, fg=FG_MUTED)
            self.lbl_sag_ad.configure(bg=BG_MODEL_B, fg=FG_MUTED)
            self.ent_sag_model.configure(state="normal", bg=BG_ENTRY, fg=FG_METIN, highlightbackground=BORDER_MODEL_B)
            self.ent_sag_ad.configure(state="normal", bg=BG_ENTRY, fg=FG_METIN, highlightbackground=BORDER_MODEL_B)
            self.btn_sag_sec.configure(state="normal", bg=BTN_MODEL_B, fg="white")
            self.btn_sil_b.configure(state="normal", bg="#3b111a", fg="#f87171")
        else:
            if hasattr(self, "lbl_silindi_b"):
                self.lbl_silindi_b.pack_forget()
            self.btn_toggle_b.configure(text="✕ Kapalı", bg="#334155", activebackground="#475569", state="normal")
            self.sag_kutu.configure(bg="#070a12", highlightbackground="#1e293b")
            self.baslik_b.configure(bg="#070a12")
            self.lbl_baslik_b.configure(bg="#070a12", fg="#475569")
            self.lbl_sag_dosya.configure(bg="#070a12", fg="#334155")
            self.lbl_sag_ad.configure(bg="#070a12", fg="#334155")
            self.ent_sag_model.configure(state="disabled", bg="#04060a", fg="#475569", highlightbackground="#1e293b")
            self.ent_sag_ad.configure(state="disabled", bg="#04060a", fg="#475569", highlightbackground="#1e293b")
            self.btn_sag_sec.configure(state="disabled", bg="#1e293b", fg="#475569")
            self.btn_sil_b.configure(state="disabled", bg="#1e293b", fg="#475569")

        # Sağ Menü (Görsel Katmanlar & Dışa Aktarma) Etkinlik Kontrolü:
        # İki model de açıkken karşılaştırma (hakem) modu devrededir; katmanlar/kayıt menüsü kapalı gri olur.
        # Tek model açıkken izleme modu aktiftir; sağ menü açılır/etkin olur.
        cift_model = bool(sol_on and sag_on)
        for btn in (getattr(self, "btn_takip", None), getattr(self, "btn_skor", None),
                    getattr(self, "btn_hud", None), getattr(self, "btn_kaydet", None)):
            if btn is not None:
                btn._kullanici_etkin = not cift_model
                if hasattr(btn, "_gorsel_guncelle"):
                    btn._gorsel_guncelle()

        # Kayıt kutusu durumunu da güncelle
        if cift_model:
            if hasattr(self, "lbl_kayit_baslik"):
                self.lbl_kayit_baslik.configure(fg="#475569")
            if hasattr(self, "entry_kayit"):
                self.entry_kayit.configure(state="disabled", bg="#030712", fg="#334155", highlightbackground="#142334")
            if hasattr(self, "btn_kayit_sec"):
                self.btn_kayit_sec.configure(state="disabled", bg="#142334", fg="#475569", cursor="arrow")
        else:
            self._kayit_toggle_tetiklendi()

        self._analiz_modu_butonlarini_guncelle()
        self._buton_metnini_guncelle()

    def _analiz_modu_degistir(self, mod):
        """Karşılaştırma modunu (`otonom` veya `manuel`) günceller ve arayüzü senkronize eder."""
        if not (self.sol_aktif.get() and self.sag_aktif.get() and self.aktif_mod == "video"):
            return
        self.analiz_modu.set("otonom" if str(mod).lower().strip() == "otonom" else "manuel")
        self._analiz_modu_butonlarini_guncelle()
        self._buton_metnini_guncelle()

    def _analiz_modu_butonlarini_guncelle(self):
        """Otonom / Manuel mod seçici pill düğmelerinin görünümünü aktiflik durumuna göre boyar."""
        if not hasattr(self, "btn_analiz_otonom") or not hasattr(self, "btn_analiz_manuel"):
            return
        etkin = bool(self.sol_aktif.get() and self.sag_aktif.get() and self.aktif_mod == "video")
        secili = self.analiz_modu.get()

        if not etkin:
            for btn in (self.btn_analiz_otonom, self.btn_analiz_manuel):
                btn.configure(bg="#050c18", fg="#475569", activebackground="#050c18", cursor="arrow", state="disabled")
            if hasattr(self, "lbl_analiz_mod_bilgi"):
                self.lbl_analiz_mod_bilgi.configure(
                    text="ℹ️  Otonom / Manuel karşılaştırma modları çift model ve Video Dosyası seçiliyken aktif olur.",
                    fg="#64748b",
                )
            return

        self.btn_analiz_otonom.configure(state="normal", cursor="hand2")
        self.btn_analiz_manuel.configure(state="normal", cursor="hand2")
        if secili == "otonom":
            self.btn_analiz_otonom.configure(bg=BLUE_BASE, fg="#ffffff", activebackground=BLUE_HOVER)
            self.btn_analiz_manuel.configure(bg="#061220", fg=FG_DIM, activebackground="#0f1f33")
            if hasattr(self, "lbl_analiz_mod_bilgi"):
                self.lbl_analiz_mod_bilgi.configure(
                    text="🤖 OTONOM MOD: Video tek seferde BoT-SORT, Köprü ve Ayna testleriyle çözülür; en sonda yalnızca ≤ 5 kritik olay onayınıza sunulur.",
                    fg="#38bdf8",
                )
        else:
            self.btn_analiz_manuel.configure(bg=BLUE_BASE, fg="#ffffff", activebackground=BLUE_HOVER)
            self.btn_analiz_otonom.configure(bg="#061220", fg=FG_DIM, activebackground="#0f1f33")
            if hasattr(self, "lbl_analiz_mod_bilgi"):
                self.lbl_analiz_mod_bilgi.configure(
                    text="⚖️ MANUEL MOD: Videodaki tüm sıkıntılı bloklar tek tek ekranınıza getirilip sizin hakem onayınızla puanlanır.",
                    fg=FG_MUTED,
                )

    def _buton_metnini_guncelle(self):
        """Aktif model sayısına ve seçili moda göre ana başlatma butonunun metnini ve rengini dinamik ayarlar."""
        if not hasattr(self, "baslat_btn") or not self.pencere.winfo_exists():
            return

        sol_on = self.sol_aktif.get()
        sag_on = self.sag_aktif.get()
        sol_ad = self.sol_ad.get().strip() or "Model A"
        sag_ad = self.sag_ad.get().strip() or "Model B"

        if self.aktif_mod == "video":
            if sol_on and sag_on:
                otonom_mu = (self.analiz_modu.get() == "otonom")
                buton_metin = (
                    "🤖   Otonom Karşılaştır (BoT-SORT + Köprü + Ayna + Kritik Onay)"
                    if otonom_mu
                    else "⚖️   Videoda Modelleri Karşılaştır (Manuel Hakem Modu)"
                )
                self.baslat_btn.configure(
                    text=buton_metin,
                    bg=BLUE_BASE,
                    activebackground=BLUE_HOVER,
                    state="normal",
                )
                if hasattr(self, "lbl_bilgi"):
                    self.lbl_bilgi.configure(
                        text=(
                            "🤖 OTONOM MOD: Tek geçişte 7 analiz metriği çıkarılır; bariz olaylar otomatik çözülüp sadece kritik kararlar sorulur."
                            if otonom_mu
                            else "⚖️ CANLI HAKEMLİ ANALİZ: İki model tek ekranda izlenir; tüm bloklar tek tek sizin onayınıza sunulur."
                        )
                    )
            elif sol_on:
                self.baslat_btn.configure(
                    text=f"🎥   Videoda Modeli İzle & Test Et (Tek Model: {sol_ad})",
                    bg="#0284c7",
                    activebackground="#0ea5e9",
                    state="normal",
                )
                if hasattr(self, "lbl_bilgi"):
                    self.lbl_bilgi.configure(
                        text=f"🎥 TEK MODEL İZLEME: Sadece {sol_ad} video üzerinde gerçek zamanlı test edilir ve telemetriyle canlı oynatılır."
                    )
            elif sag_on:
                self.baslat_btn.configure(
                    text=f"🎥   Videoda Modeli İzle & Test Et (Tek Model: {sag_ad})",
                    bg="#0f2942",
                    activebackground="#1e3a5f",
                    state="normal",
                )
                if hasattr(self, "lbl_bilgi"):
                    self.lbl_bilgi.configure(
                        text=f"🎥 TEK MODEL İZLEME: Sadece {sag_ad} video üzerinde gerçek zamanlı test edilir ve telemetriyle canlı oynatılır."
                    )
            else:
                self.baslat_btn.configure(
                    text="⚠️   En az bir modeli açık bırakın",
                    bg="#334155",
                    state="disabled",
                )
        else:
            # Görseller Klasörü Modu
            if sol_on and sag_on:
                self.baslat_btn.configure(
                    text="⚖️   Görsellerde Modelleri Karşılaştır",
                    bg=BLUE_BASE,
                    activebackground=BLUE_HOVER,
                    state="normal",
                )
            elif sol_on:
                self.baslat_btn.configure(
                    text=f"🎯   Görsellerde Modeli Uygula ({sol_ad})",
                    bg="#0284c7",
                    activebackground="#0ea5e9",
                    state="normal",
                )
            elif sag_on:
                self.baslat_btn.configure(
                    text=f"🎯   Görsellerde Modeli Uygula ({sag_ad})",
                    bg="#0f2942",
                    activebackground="#1e3a5f",
                    state="normal",
                )
            else:
                self.baslat_btn.configure(
                    text="⚠️   En az bir modeli açık bırakın",
                    bg="#334155",
                    state="disabled",
                )

    def _mod_degistir(self, mod):
        """Aktif girdi modunu (video / frame) değiştirir ve UI'ı yeniler."""
        self.aktif_mod = mod

        # Her iki modda da girdi etiketi sabit 'Test Kaynağı:' olarak kalır
        if hasattr(self, "lbl_girdi_ad"):
            self.lbl_girdi_ad.configure(text="Test Kaynağı:")

        if mod == "video":
            # Buton stilleri (Modern Segmented Pill renkleri)
            if hasattr(self, "btn_mod_video"):
                self.btn_mod_video.configure(bg=BLUE_BASE, fg="#ffffff", activebackground=BLUE_HOVER)
            if hasattr(self, "btn_mod_frame"):
                self.btn_mod_frame.configure(bg="#061220", fg=FG_DIM, activebackground="#0f1f33")

            # Giriş alanı metin ve bağlamını güncelle
            if hasattr(self, "entry_girdi"):
                self.entry_girdi.configure(textvariable=self.video_yolu)
            if hasattr(self, "btn_girdi_sec"):
                self.btn_girdi_sec.configure(text="Video Seç", command=self._video_sec, bg=BLUE_BASE, activebackground=BLUE_HOVER)

            # Durum metni
            if hasattr(self, "lbl_girdi_durum"):
                yol = self.video_yolu.get().strip()
                if yol and Path(yol).exists():
                    self.lbl_girdi_durum.configure(
                        text=f"✓  Seçildi: {Path(yol).name}",
                        fg="#34d399",
                        font=("Segoe UI", 8, "bold"),
                    )
                else:
                    self.lbl_girdi_durum.configure(text="")

            self._analiz_modu_butonlarini_guncelle()
            self._buton_metnini_guncelle()

        else:
            # Buton stilleri (Modern Segmented Pill renkleri)
            if hasattr(self, "btn_mod_frame"):
                self.btn_mod_frame.configure(bg=BLUE_BASE, fg="#ffffff", activebackground=BLUE_HOVER)
            if hasattr(self, "btn_mod_video"):
                self.btn_mod_video.configure(bg="#061220", fg=FG_DIM, activebackground="#0f1f33")

            # Giriş alanı metin ve bağlamını güncelle
            if hasattr(self, "entry_girdi"):
                self.entry_girdi.configure(textvariable=self.resim_klasoru)
            if hasattr(self, "btn_girdi_sec"):
                self.btn_girdi_sec.configure(text="Klasör Seç", command=self._resim_klasoru_sec, bg=BLUE_BASE, activebackground=BLUE_HOVER)

            # Durum metni
            if hasattr(self, "lbl_girdi_durum"):
                yol = self.resim_klasoru.get().strip()
                if yol and Path(yol).is_dir():
                    adet = getattr(self, "bulunan_resim_sayisi", 0)
                    if adet == 0:
                        try:
                            adet = len(dosya_listesi_al(yol))
                            self.bulunan_resim_sayisi = adet
                        except Exception:
                            adet = 0
                    self.lbl_girdi_durum.configure(
                        text=f"✓  {adet} adet görsel tespit edildi ({Path(yol).name})",
                        fg="#34d399",
                        font=("Segoe UI", 8, "bold"),
                    )
                else:
                    self.lbl_girdi_durum.configure(text="")

            self._analiz_modu_butonlarini_guncelle()
            self._buton_metnini_guncelle()

    def _guven_guncelle(self, val):
        deger = float(val)
        metin = f"{deger:.2f}"
        if hasattr(self, "guven_kutu"):
            self.guven_kutu.config(text=metin)
        elif hasattr(self, "guven_rozet"):
            self.guven_rozet.config(text=metin)

    def _guven_ayarla(self, val):
        self.guven.set(val)
        self._guven_guncelle(val)

    def _sol_model_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere,
            title="Sol Model (Model A) Seçin",
            filetypes=[("YOLO Modeli", "*.pt"), ("Tüm Dosyalar", "*.*")],
        )
        if yol:
            self.model_a_silindi = False
            self.sol_model.set(yol)
            if self.sol_ad.get() in ("Model A", "", "Model 1"):
                self.sol_ad.set(Path(yol).stem)
            self._kart_durumlarini_guncelle()

    def _sag_model_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere,
            title="Sağ Model (Model B) Seçin",
            filetypes=[("YOLO Modeli", "*.pt"), ("Tüm Dosyalar", "*.*")],
        )
        if yol:
            self.model_b_silindi = False
            self.sag_model.set(yol)
            if self.sag_ad.get() in ("Model B", "", "Model 2"):
                self.sag_ad.set(Path(yol).stem)
            self._kart_durumlarini_guncelle()

    def _video_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere,
            title="Karşılaştırma Yapılacak Test Videosunu Seçin",
            filetypes=[
                ("Video Dosyaları", "*.mp4 *.avi *.mov *.mkv *.webm"),
                ("Tüm Dosyalar", "*.*"),
            ],
        )
        if yol:
            self.video_yolu.set(yol)
            if hasattr(self, "lbl_girdi_durum"):
                ad = Path(yol).name
                self.lbl_girdi_durum.configure(
                    text=f"✓  Seçildi: {ad}",
                    fg="#34d399",
                    font=("Segoe UI", 8, "bold"),
                )

    def _resim_klasoru_sec(self):
        yol = filedialog.askdirectory(parent=self.pencere, title="Görsellerin Bulunduğu Klasörü Seçin")
        if yol:
            self.resim_klasoru.set(yol)
            try:
                resimler = dosya_listesi_al(yol)
                self.bulunan_resim_sayisi = len(resimler)
                if hasattr(self, "lbl_girdi_durum"):
                    self.lbl_girdi_durum.configure(
                        text=f"✓  {len(resimler)} adet görsel tespit edildi ({Path(yol).name})",
                        fg="#34d399",
                        font=("Segoe UI", 8, "bold"),
                    )
            except Exception:
                if hasattr(self, "lbl_girdi_durum"):
                    self.lbl_girdi_durum.configure(
                        text=f"✓  Klasör seçildi: {Path(yol).name}",
                        fg="#38bdf8",
                        font=("Segoe UI", 8, "bold"),
                    )

    def _son_hakemlik_konsolunu_ac(self):
        """Son yapılan karşılaştırma analizinin Anlaşmazlık Zaman Çizelgesi ve Hakemlik Konsolunu açar."""
        sonuc = getattr(self, "_son_analiz_sonucu", None)
        if not sonuc:
            messagebox.showinfo(
                "Analiz Bulunamadı",
                "Henüz tamamlanmış bir fikir ayrılığı analizi bulunmuyor.\nÖnce yukarıdaki butonla modelleri karşılaştırın.",
                parent=self.pencere,
            )
            return

        anlasmazliklar = sonuc.get("anlasmazliklar", [])
        png_yolu = sonuc.get("png_yolu")
        if not anlasmazliklar and png_yolu and Path(png_yolu).is_file():
            cevap = messagebox.askyesno(
                "Hakem Raporu",
                f"Son canlı video karşılaştırması tamamlandı ve rapor oluşturuldu.\n\n"
                f"• Sol Model Skoru: {sonuc.get('skor_a', 0.0):+.1f}\n"
                f"• Sağ Model Skoru: {sonuc.get('skor_b', 0.0):+.1f}\n\n"
                f"Rapor görselini ({Path(png_yolu).name}) açmak ister misiniz?",
                parent=self.pencere,
            )
            if cevap:
                try:
                    os.startfile(png_yolu)
                except Exception:
                    pass
            return

        if not anlasmazliklar:
            messagebox.showinfo(
                "Mükemmel Mutabakat",
                f"Son yapılan analizde incelenen {sonuc.get('islenen_frame', 0)} karenin tamamında iki model tamamen aynı kararı vermiştir.\nİhtilaf bulunmadığı için hakem konsolu açılmadı.",
                parent=self.pencere,
            )
            return

        from etiket_islemleri.model_karsilastir_hakem import AnlasmazlikZamanCizelgesiPaneli
        AnlasmazlikZamanCizelgesiPaneli(
            parent=self.pencere,
            anlasmazliklar=anlasmazliklar,
            sol_model_adi=sonuc.get("sol_ad", "Model A"),
            sag_model_adi=sonuc.get("sag_ad", "Model B"),
            toplam_kare=sonuc.get("toplam_kare", 0),
            fps=sonuc.get("fps", 30.0),
        )

    def _baslat(self):
        # 1. Model A ve Model B Doğrulaması
        sol_on = self.sol_aktif.get()
        sag_on = self.sag_aktif.get()

        if not sol_on and not sag_on:
            messagebox.showwarning("Model Gerekli", "En az bir model açık olmalıdır. Lütfen en az bir kartı 'Açık' duruma getirin.", parent=self.pencere)
            return

        sol_m = self.sol_model.get().strip() if sol_on else None
        sag_m = self.sag_model.get().strip() if sag_on else None

        if sol_on and (self.model_a_silindi or not sol_m or not Path(sol_m).is_file()):
            messagebox.showerror("Model Eksik / Silindi", "Sol Model (Model A) silinmiş veya geçerli bir .pt dosyası bulunamadı.", parent=self.pencere)
            return

        if sag_on and (self.model_b_silindi or not sag_m or not Path(sag_m).is_file()):
            messagebox.showerror("Model Eksik / Silindi", "Sağ Model (Model B) silinmiş veya geçerli bir .pt dosyası bulunamadı.", parent=self.pencere)
            return

        sol_ad = self.sol_ad.get().strip() or (Path(sol_m).stem if sol_m else "Model A")
        sag_ad = self.sag_ad.get().strip() or (Path(sag_m).stem if sag_m else "Model B")
        guven = float(self.guven.get())

        if self.aktif_mod == "video":
            # Video Modu Kontrolleri
            video = self.video_yolu.get().strip()
            if not video or not Path(video).is_file():
                messagebox.showerror("Video Eksik", "Lütfen geçerli bir test videosu seçin.", parent=self.pencere)
                return

            secilen_analiz_modu = self.analiz_modu.get() if (sol_on and sag_on) else "manuel"
            baslangic_btn_metni = (
                (
                    "⏳  Aşama 1/3 — Video & BoT-SORT Taranıyor... (%0)"
                    if secilen_analiz_modu == "otonom"
                    else "⏳  Video Analiz Ediliyor... (%0)"
                )
                if (sol_on and sag_on)
                else "⏳  Video Başlatılıyor... (Kapatmak için [Q])"
            )
            self.baslat_btn.configure(text=baslangic_btn_metni, state="disabled")

            def gorev_video():
                try:
                    from etiket_islemleri.model_karsilastir_video_motor import canli_video_karsilastir_veya_izle

                    def _ilerleme_guncelle(asama, mevcut, toplam, sorunlu, blok_sayisi=None):
                        def _ui():
                            if not self.pencere.winfo_exists():
                                return
                            if asama == "analiz":
                                yuzde = int(round((mevcut / max(1, toplam)) * 100))
                                if secilen_analiz_modu == "otonom":
                                    if blok_sayisi is not None:
                                        txt = f"⏳  Aşama 1/3 — Video & BoT-SORT Taranıyor: {mevcut}/{toplam} (%{yuzde}) | Blok: {blok_sayisi} ({sorunlu} kare)"
                                    else:
                                        txt = f"⏳  Aşama 1/3 — Video & BoT-SORT Taranıyor: {mevcut}/{toplam} (%{yuzde}) | {sorunlu} kare"
                                else:
                                    if blok_sayisi is not None:
                                        txt = f"⏳  Analiz Ediliyor: {mevcut}/{toplam} (%{yuzde}) | Sıkıntılı: {blok_sayisi} blok ({sorunlu} kare)"
                                    else:
                                        txt = f"⏳  Analiz Ediliyor: {mevcut}/{toplam} (%{yuzde}) | Sıkıntılı: {sorunlu} kare"
                            elif asama == "otonom":
                                txt = f"🤖  Aşama 2/3 — Köprü & Ayna Testi Çalışıyor: {mevcut}/{toplam} blok..."
                            elif asama == "hakem":
                                if secilen_analiz_modu == "otonom":
                                    txt = f"⚖️  Aşama 3/3 — Kritik Olay Onayı: {mevcut}/{toplam} ([Q]: Otonom Bitir)"
                                else:
                                    txt = f"⚖️  Sıkıntılı Blok Puanlama: {mevcut}/{toplam} ([Q]: Bitir)"
                            elif asama == "rapor":
                                txt = "📊  Detaylı Performans Raporu (PNG) Oluşturuluyor..."
                            else:
                                return
                            self.baslat_btn.configure(text=txt)

                        try:
                            self.pencere.after(0, _ui)
                        except Exception:
                            pass

                    def _tamamlandi(stats):
                        def _ui_goster():
                            self._buton_metnini_guncelle()
                            png_yolu = stats.get("png_yolu")
                            if png_yolu and Path(png_yolu).is_file():
                                skor_a = stats.get("skor_a", 0.0)
                                skor_b = stats.get("skor_b", 0.0)
                                otonom = stats.get("otonom_analiz")
                                if otonom:
                                    bil_a = float(otonom.get("bilesik_skor_a", 0.0))
                                    bil_b = float(otonom.get("bilesik_skor_b", 0.0))
                                    kazanan = (
                                        sol_ad if (bil_a > bil_b or (abs(bil_a - bil_b) < 0.05 and skor_a > skor_b))
                                        else (sag_ad if (bil_b > bil_a or skor_b > skor_a) else "Berabere")
                                    )
                                    ko = otonom.get("kaynak_ozet", {})
                                    teshisler = otonom.get("teshisler") or []
                                    teshis_metni = "\n".join(f"  • {t}" for t in teshisler[:2])
                                    if teshis_metni:
                                        teshis_metni = f"\n\n🔬 Öne Çıkan Tespitler:\n{teshis_metni}"
                                    msg = (
                                        f"🤖 Otonom Model Karşılaştırması Tamamlandı!\n\n"
                                        f"• Kazanan Model: {kazanan} (Bileşik Skor: {bil_a:.1f} vs {bil_b:.1f} / 100)\n"
                                        f"• Köprü / Ayna / Kritik Onay: {ko.get('kopru_kare', 0)}k köprü | {ko.get('ayna_hal_kare', 0)}k ayna | {ko.get('insan_blok', 0)} kritik onay | Mutabakat: {stats.get('mutabakat_sayisi', 0)}\n"
                                        f"• {sol_ad}: Bileşik {bil_a:.1f}/100 | Olay {skor_a:+.1f} | Doğruluk %{stats.get('dogruluk_a', 0):.1f}\n"
                                        f"• {sag_ad}: Bileşik {bil_b:.1f}/100 | Olay {skor_b:+.1f} | Doğruluk %{stats.get('dogruluk_b', 0):.1f}"
                                        f"{teshis_metni}\n\n"
                                        f"📊 Detaylı Otonom Rapor Kaydedildi:\n{png_yolu}\n\n"
                                        f"Rapor görselini şimdi ekranda açmak ister misiniz?"
                                    )
                                else:
                                    kazanan = sol_ad if skor_a > skor_b else (sag_ad if skor_b > skor_a else "Berabere")
                                    fark = abs(skor_a - skor_b)
                                    top_blok = stats.get("toplam_blok", 0)
                                    inc_blok = stats.get("incelenen_blok", top_blok)
                                    blok_bilgi = f"{inc_blok}/{top_blok} blok (" if top_blok > 0 else ""
                                    blok_bilgi_kapa = ")" if top_blok > 0 else ""
                                    msg = (
                                        f"🏆 Hakemli Model Karşılaştırması Tamamlandı!\n\n"
                                        f"• Kazanan Model: {kazanan} (Fark: {fark:+.1f} Net Puan)\n"
                                        f"• İncelenen Sıkıntılı Alanlar: {blok_bilgi}{stats.get('ayrilik_sayisi', 0)}/{stats.get('toplam_ayrilik_bulunan', stats.get('ayrilik_sayisi', 0))} kare{blok_bilgi_kapa} | Mutabakat: {stats.get('mutabakat_sayisi', 0)}\n"
                                        f"• {sol_ad}: {skor_a:+.1f} Net Skor | Doğruluk: %{stats.get('dogruluk_a', 0):.1f} | Ödül: +{stats.get('odul_a', 0)} | Ceza: -{stats.get('toplam_ceza_a', 0.0):.1f}\n"
                                        f"• {sag_ad}: {skor_b:+.1f} Net Skor | Doğruluk: %{stats.get('dogruluk_b', 0):.1f} | Ödül: +{stats.get('odul_b', 0)} | Ceza: -{stats.get('toplam_ceza_b', 0.0):.1f}\n\n"
                                        f"📊 Yüksek Çözünürlüklü Karşılaştırma Raporu Kaydedildi:\n{png_yolu}\n\n"
                                        f"Rapor grafiğini şimdi ekranda açmak ister misiniz?"
                                    )
                                cevap = messagebox.askyesno("Karşılaştırma Raporu Hazır", msg, parent=self.pencere)
                                if cevap:
                                    try:
                                        os.startfile(png_yolu)
                                    except Exception as ex:
                                        gunluk_yaz(self.parent, f"[UYARI] Rapor dosyası açılamadı: {ex}")
                            elif not (sol_on and sag_on):
                                secili_ad = sol_ad if sol_on else sag_ad
                                messagebox.showinfo(
                                    "Video Testi Tamamlandı",
                                    f"'{secili_ad}' modeli ile video izleme testi başarıyla tamamlandı.\nToplam İşlenen Kare: {stats.get('islenen_frame', 0)}",
                                    parent=self.pencere,
                                )

                        try:
                            self.pencere.after(0, _ui_goster)
                        except Exception:
                            pass

                    stats = canli_video_karsilastir_veya_izle(
                        video_yolu=video,
                        sol_model_yolu=sol_m,
                        sag_model_yolu=sag_m,
                        sol_model_adi=sol_ad,
                        sag_model_adi=sag_ad,
                        guven_esigi=guven,
                        frame_boyutu=(1280, 720),
                        parent=self.parent,
                        duraklat_ayrilikta=True,
                        rapor_kaydet=True,
                        on_tamamlandi_cb=_tamamlandi,
                        takip_cizgisi=self.takip_cizgisi.get(),
                        skor_goster=self.skor_goster.get(),
                        hud_goster=self.hud_goster.get(),
                        video_kaydet=self.video_kaydet.get(),
                        kayit_klasoru=self.kayit_klasor_yolu.get().strip(),
                        on_ilerleme_cb=_ilerleme_guncelle,
                        analiz_modu=secilen_analiz_modu,
                        kritik_soru_limiti=5,
                    )
                    self._son_analiz_sonucu = stats

                except Exception as ex:
                    gunluk_yaz(self.parent, f"[HATA] Video analizi çöktü: {ex}")
                    def _hata_goster(hata_metni=str(ex)):
                        messagebox.showerror(
                            "Model Analiz Hatası",
                            f"Video oynatılırken bir hata oluştu:\n\n{hata_metni}",
                            parent=self.pencere,
                        )
                    try:
                        self.pencere.after(0, _hata_goster)
                    except Exception:
                        pass
                finally:
                    def _bitti():
                        self._buton_metnini_guncelle()
                    try:
                        self.pencere.after(0, _bitti)
                    except Exception:
                        pass

            arkaplanda_baslat(
                gorev_video,
                parent=self.parent,
                baslangic_mesaji=f"[BİLGİ] Canlı video analizi başlatılıyor...",
                bitis_mesaji="[OK] Canlı video analizi tamamlandı.",
                hata_mesaji="[HATA] Video analizi çöktü: {e}",
            )

        else:
            # Frame Modu Kontrolleri
            if not (sol_on and sag_on):
                messagebox.showwarning(
                    "İki Model Gerekli",
                    "Görseller Klasörü modunda karşılaştırma yapabilmek için iki modelin de açık olması gerekir.\n\n"
                    "Tek bir model izlemek veya test etmek istiyorsanız 'Video Dosyası' moduna geçebilir ya da diğer modeli açabilirsiniz.",
                    parent=self.pencere,
                )
                return

            resim_yol = self.resim_klasoru.get().strip()
            if not resim_yol or not Path(resim_yol).is_dir():
                messagebox.showerror("Görsel Klasörü Eksik", "Lütfen geçerli bir görsel klasörü seçin.", parent=self.pencere)
                return

            self.baslat_btn.configure(text="⏳  Görsellerde Fikir Ayrılıkları Taranıyor...", state="disabled")

            def gorev_frame():
                try:
                    from etiket_islemleri.model_karsilastir_hakem import (
                        frame_klasorunde_madencilik,
                        AnlasmazlikZamanCizelgesiPaneli,
                    )
                    sonuc = frame_klasorunde_madencilik(
                        resim_klasoru=resim_yol,
                        sol_model_yolu=sol_m,
                        sag_model_yolu=sag_m,
                        sol_model_adi=sol_ad,
                        sag_model_adi=sag_ad,
                        guven_esigi=guven,
                        parent=self.parent,
                    )
                    self._son_analiz_sonucu = sonuc

                    def _hakem_ac():
                        if hasattr(self, "baslat_btn") and self.pencere.winfo_exists():
                            self.baslat_btn.configure(text="Karşılaştır", state="normal")
                        if hasattr(self, "btn_hakem_konsolu") and self.pencere.winfo_exists():
                            self.btn_hakem_konsolu.configure(state="normal")

                        anlasmazliklar = sonuc.get("anlasmazliklar", [])
                        if anlasmazliklar:
                            AnlasmazlikZamanCizelgesiPaneli(
                                parent=self.pencere,
                                anlasmazliklar=anlasmazliklar,
                                sol_model_adi=sol_ad,
                                sag_model_adi=sag_ad,
                                toplam_kare=sonuc.get("toplam_kare", 0),
                                fps=1.0,
                            )
                        else:
                            messagebox.showinfo(
                                "Mükemmel Mutabakat",
                                f"İncelenen {sonuc.get('islenen_frame', 0)} görselin tamamında iki model de tamamen aynı tespitleri yaptı!\nHiçbir fikir ayrılığı bulunamadı.",
                                parent=self.pencere,
                            )
                    try:
                        self.pencere.after(0, _hakem_ac)
                    except Exception:
                        pass
                except Exception as ex:
                    gunluk_yaz(self.parent, f"[HATA] Frame karşılaştırma çöktü: {ex}")
                    def _hata_goster(hata_metni=str(ex)):
                        messagebox.showerror(
                            "Model Karşılaştırma Hatası",
                            f"Görsel analizi sırasında bir hata oluştu:\n\n{hata_metni}",
                            parent=self.pencere,
                        )
                    try:
                        self.pencere.after(0, _hata_goster)
                    except Exception:
                        pass
                finally:
                    def _bitti():
                        if hasattr(self, "baslat_btn") and self.pencere.winfo_exists():
                            self.baslat_btn.configure(text="Karşılaştır", state="normal")
                    try:
                        self.pencere.after(0, _bitti)
                    except Exception:
                        pass

            arkaplanda_baslat(
                gorev_frame,
                parent=self.parent,
                baslangic_mesaji=f"[BİLGİ] '{sol_ad}' ve '{sag_ad}' modelleri görsellerde karşılaştırılıyor...",
                bitis_mesaji="[OK] Frame model karşılaştırması tamamlandı.",
                hata_mesaji="[HATA] Frame karşılaştırması çöktü: {e}",
            )

    def _model_bilgilerini_cikar(self, model_yolu: str, model_adi: str) -> dict:
        """Model dosyasından (.pt) ve varsa komşu Excel/JSON dosyalarından eğitim parametrelerini çıkarır."""
        info = {
            "name": model_adi or (Path(model_yolu).stem if model_yolu else "Model"),
            "path": model_yolu,
            "architecture": "yolo11s",
            "size": "s",
            "date": "-",
            "dataset_name": "-",
            "epochs": 100,
            "batch": 16,
            "imgsz": 640,
            "lr0": 0.001,
            "optimizer": "auto",
            "hyperparams": {},
            "metrics": {},
        }

        p_pt = Path(model_yolu) if model_yolu else None
        stem = p_pt.stem if p_pt else model_adi

        # 1. Komşu Excel dosyalarını incele (model_ismi-param.xlsx vb.)
        if p_pt and p_pt.parent.exists():
            parent_dir = p_pt.parent
            aday_param_dosyalari = [
                parent_dir / f"{stem}-param.xlsx",
                parent_dir / f"{stem}_param.xlsx",
                parent_dir / "hiperparametreler.xlsx",
            ]
            for ap in aday_param_dosyalari:
                if ap.is_file():
                    try:
                        from uygulamalar.evren_platformu import hiperparametreleri_excelden_oku
                        hp_excel = hiperparametreleri_excelden_oku(ap)
                        if hp_excel:
                            info["hyperparams"].update(hp_excel)
                            if hp_excel.get("_architecture"):
                                info["architecture"] = hp_excel["_architecture"]
                            if hp_excel.get("arch"):
                                info["architecture"] = hp_excel["arch"]
                            if hp_excel.get("size"):
                                info["size"] = hp_excel["size"]
                            if hp_excel.get("_project_name"):
                                info["project_name"] = hp_excel["_project_name"]
                            if hp_excel.get("_run_name"):
                                info["name"] = hp_excel["_run_name"]
                            if hp_excel.get("epochs"):
                                info["epochs"] = hp_excel["epochs"]
                            if hp_excel.get("batch"):
                                info["batch"] = hp_excel["batch"]
                            if hp_excel.get("imgsz"):
                                info["imgsz"] = hp_excel["imgsz"]
                            if hp_excel.get("optimizer"):
                                info["optimizer"] = hp_excel["optimizer"]
                            if hp_excel.get("lr0"):
                                info["lr0"] = hp_excel["lr0"]
                            break
                    except Exception:
                        pass

        # 2. PyTorch .pt dosyasından metadata oku
        if p_pt and p_pt.is_file():
            try:
                import torch
                ckpt = torch.load(str(p_pt), map_location="cpu", weights_only=False)
                if isinstance(ckpt, dict):
                    if ckpt.get("date"):
                        raw_date = str(ckpt["date"])
                        info["date"] = raw_date.replace("T", " ")[:19]
                    train_args = ckpt.get("train_args")
                    if isinstance(train_args, dict):
                        info["hyperparams"].update(train_args)
                        if train_args.get("model"):
                            m_str = Path(str(train_args["model"])).stem
                            info["architecture"] = m_str
                            for sz in ("n", "s", "m", "l", "x"):
                                if m_str.endswith(sz):
                                    info["size"] = sz
                                    break
                        if train_args.get("data"):
                            d_str = str(train_args["data"]).replace("\\", "/")
                            # /content/dataset/18agustos/data.yaml -> 18agustos
                            d_parts = [p for p in d_str.split("/") if p and not p.endswith((".yaml", ".yml"))]
                            info["dataset_name"] = d_parts[-1] if d_parts else d_str
                        if train_args.get("epochs") is not None:
                            info["epochs"] = train_args["epochs"]
                        if train_args.get("batch") is not None:
                            info["batch"] = train_args["batch"]
                        if train_args.get("imgsz") is not None:
                            info["imgsz"] = train_args["imgsz"]
                        if train_args.get("lr0") is not None:
                            info["lr0"] = train_args["lr0"]
                        if train_args.get("optimizer") is not None:
                            info["optimizer"] = train_args["optimizer"]
                    if isinstance(ckpt.get("train_metrics"), dict):
                        info["metrics"].update(ckpt["train_metrics"])
            except Exception as e:
                gunluk_yaz(self.parent, f"[MODEL İNCELE] .pt okuma notu ({p_pt.name}): {e}")

        return info

    def _modeli_sil(self, taraf: str):
        """Modeli hem yerel diskten (.pt ve yanındaki excel/analiz dosyaları) hem de EVREN platformundan siler."""
        taraf = taraf.upper()
        yol = self.sol_model.get().strip() if taraf == "A" else self.sag_model.get().strip()
        ad = self.sol_ad.get().strip() if taraf == "A" else self.sag_ad.get().strip()
        ad_gosterim = ad or (Path(yol).stem if yol else f"Model {taraf}")

        if not yol and (taraf == "A" and not self.model_a_cache) and (taraf == "B" and not self.model_b_cache):
            messagebox.showwarning("Model Yok", f"Model {taraf} için seçilmiş herhangi bir model dosyası bulunmuyor.", parent=self.pencere)
            return

        onay = messagebox.askyesno(
            "Modeli Kalıcı Olarak Sil",
            f"'{ad_gosterim}' modelini KALICI OLARAK silmek istediğinize emin misiniz?\n\n"
            f"Bu işlem sonucunda:\n"
            f"1. Model dosyası (.pt) ve ilgili analiz/parametre dosyaları bilgisayarınızdan silinecektir.\n"
            f"2. Model EVREN Cloud platformunda kayıtlı ise EVREN sunucusundan da tamamen silinecektir.\n\n"
            f"İşlemi onaylıyor musunuz?",
            icon="warning",
            parent=self.pencere,
        )
        if not onay:
            return

        # Silmeden önce parametreleri önbelleğe al (İncele & Tekrar Eğit için)
        if yol and Path(yol).is_file():
            cached = self._model_bilgilerini_cikar(yol, ad_gosterim)
            if taraf == "A":
                self.model_a_cache = cached
            else:
                self.model_b_cache = cached

        silinen_dosyalar = []
        hata_listesi = []

        # 1. YEREL DİSKTEN SİLME (.pt ve komşu -param.xlsx, -sonuçlar.xlsx, onnx)
        if yol and Path(yol).exists():
            p = Path(yol)
            stem = p.stem
            parent_dir = p.parent
            adaylar = [
                p,
                parent_dir / f"{stem}.onnx",
                parent_dir / f"{stem}-param.xlsx",
                parent_dir / f"{stem}_param.xlsx",
                parent_dir / f"{stem}-sonuçlar.xlsx",
                parent_dir / f"{stem}_sonuclar.xlsx",
            ]
            for f in adaylar:
                if f.is_file():
                    try:
                        f.unlink()
                        silinen_dosyalar.append(f.name)
                    except Exception as ex:
                        hata_listesi.append(f"{f.name}: {ex}")

        # Son modeller listesinden temizle (ayarlar_son_modeller.json)
        try:
            cfg_son = Path("ayarlar_son_modeller.json")
            if cfg_son.exists():
                m_list = json.loads(cfg_son.read_text(encoding="utf-8"))
                if isinstance(m_list, list):
                    yeni_list = [x for x in m_list if str(x) != yol and Path(str(x)).stem != stem]
                    cfg_son.write_text(json.dumps(yeni_list, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

        # 2. EVREN PLATFORMUNDAN SİLME (EvrenApiClient)
        evren_sonuc = "EVREN bağlantısı bulunamadı (yerel silindi)"
        try:
            cfg_evren = Path("config_evren.local.json")
            if cfg_evren.exists():
                ev_data = json.loads(cfg_evren.read_text(encoding="utf-8"))
                api_key = ev_data.get("api_key")
                base_url = ev_data.get("api_url")
                if api_key:
                    from uygulamalar.evren_api import EvrenApiClient
                    client = EvrenApiClient(api_key=api_key, base_url=base_url)
                    # Modelleri listele ve eşleşeni bul
                    evren_modelleri = client.list_models(limit=100)
                    items = evren_modelleri.get("items", []) if isinstance(evren_modelleri, dict) else []
                    silindi_evren = False
                    for m in items:
                        m_id = m.get("id")
                        m_name = str(m.get("name", "")).strip().lower()
                        if m_name in (ad_gosterim.lower(), stem.lower()) or (m_id and m_id == stem):
                            try:
                                client.delete_model(m_id)
                                silindi_evren = True
                                evren_sonuc = f"EVREN üzerinden '{m.get('name')}' modeli başarıyla silindi."
                                break
                            except Exception as ex:
                                evren_sonuc = f"EVREN silme hatası: {ex}"
                    if not silindi_evren:
                        evren_sonuc = "Model EVREN sunucusunda kayıtlı bulunamadı (Yerel başarıyla silindi)."
        except Exception as ex:
            evren_sonuc = f"EVREN bağlantı hatası: {ex}"

        # 3. KARTI GRİ YAP VE "SİLİNDİ" ROZETİNİ GÖSTER
        if taraf == "A":
            self.model_a_silindi = True
        else:
            self.model_b_silindi = True

        self._kart_durumlarini_guncelle()
        self._buton_metnini_guncelle()

        detay = f"✅ Bilgisayarınızdan Silindi:\n• " + "\n• ".join(silinen_dosyalar) if silinen_dosyalar else "Yerel dosya bulunamadı."
        detay += f"\n\n☁️ EVREN Durumu:\n{evren_sonuc}"
        if hata_listesi:
            detay += f"\n\n⚠️ Bazı dosyalar silinemedi:\n" + "\n".join(hata_listesi)

        messagebox.showinfo("Model Başarıyla Silindi", detay, parent=self.pencere)

    def _modeli_incele(self, taraf: str):
        """Modelin eğitim tarihini, eğitildiği dataseti ve hiperparametrelerini gösteren inceleme penceresini açar."""
        taraf = taraf.upper()
        yol = self.sol_model.get().strip() if taraf == "A" else self.sag_model.get().strip()
        ad = self.sol_ad.get().strip() if taraf == "A" else self.sag_ad.get().strip()
        ad_gosterim = ad or (Path(yol).stem if yol else f"Model {taraf}")

        # Eğer silinmişse önbellekten oku, değilse taze çıkar
        cache = self.model_a_cache if taraf == "A" else self.model_b_cache
        if not cache and yol:
            cache = self._model_bilgilerini_cikar(yol, ad_gosterim)
            if taraf == "A":
                self.model_a_cache = cache
            else:
                self.model_b_cache = cache

        if not cache and not yol:
            messagebox.showwarning("Model Seçilmedi", "Lütfen önce incelenecek bir model seçin.", parent=self.pencere)
            return

        info = cache or self._model_bilgilerini_cikar(yol, ad_gosterim)

        # Popup Dialog
        top = tk.Toplevel(self.pencere)
        top.title(f"Model İncele — {ad_gosterim}")
        top.geometry("640x560")
        top.configure(bg="#030712")
        top.transient(self.pencere)
        top.grab_set()
        pencereyi_ortala(top, self.pencere)

        # Başlık Çubuğu
        hdr = tk.Frame(top, bg="#061220", padx=16, pady=12, bd=1, relief="solid", highlightthickness=1, highlightbackground="#0284c7")
        hdr.pack(fill="x", padx=12, pady=(12, 8))
        tk.Label(hdr, text=f"🔍 Model İnceleme Kartı: {ad_gosterim}", bg="#061220", fg="#38bdf8", font=("Segoe UI", 11, "bold")).pack(side="left")
        
        silindi_mi = (self.model_a_silindi if taraf == "A" else self.model_b_silindi)
        if silindi_mi:
            tk.Label(hdr, text="[ ❌ SİLİNDİ ]", bg="#061220", fg="#ef4444", font=("Segoe UI", 9, "bold")).pack(side="right")

        # Gövde Kartı
        body = tk.Frame(top, bg="#081322", padx=16, pady=12, bd=1, relief="solid", highlightthickness=1, highlightbackground="#142c44")
        body.pack(fill="both", expand=True, padx=12, pady=4)

        # Temel Bilgiler Grid
        tk.Label(body, text="📋 Genel Eğitim Özeti", bg="#081322", fg="#38bdf8", font=("Segoe UI", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        genel_bilgiler = [
            ("Model Adı / Sürüm:", info.get("name", "-")),
            ("Dosya Konumu:", info.get("path", "-") + (" (DİSKTEN SİLİNDİ)" if silindi_mi else "")),
            ("Eğitim Tarihi (Zaman):", info.get("date", "-")),
            ("Eğitildiği Dataset:", info.get("dataset_name", "-")),
            ("Model Mimarisi & Boyut:", f"{info.get('architecture', 'yolo11')}{info.get('size', 's')}"),
            ("Toplam Epoch:", str(info.get("epochs", "-"))),
            ("Batch Boyutu:", str(info.get("batch", "-"))),
            ("Görsel Çözünürlüğü (imgsz):", f"{info.get('imgsz', 640)}px"),
            ("Optimizer:", str(info.get("optimizer", "auto"))),
            ("Öğrenme Oranı (lr0):", str(info.get("lr0", "-"))),
        ]

        for idx, (label_t, val_t) in enumerate(genel_bilgiler, start=1):
            tk.Label(body, text=label_t, bg="#081322", fg="#94a3b8", font=("Segoe UI", 8, "bold"), anchor="w").grid(row=idx, column=0, sticky="w", pady=2)
            lbl_v = tk.Label(body, text=str(val_t), bg="#081322", fg="#ffffff", font=("Segoe UI", 8), anchor="w", wraplength=400)
            lbl_v.grid(row=idx, column=1, sticky="w", padx=(10, 0), pady=2)

        # Alt Butonlar Barı (Tekrar Eğit & Kapat)
        btn_bar = tk.Frame(top, bg="#030712", padx=12, pady=12)
        btn_bar.pack(fill="x")

        def _tekrar_egit_tetikle():
            top.destroy()
            self._modeli_tekrar_egit(info)

        btn_egit = tk.Button(
            btn_bar,
            text="🔁  Bu Modeli Tekrar Eğit (EVREN H200 GPU)",
            command=_tekrar_egit_tetikle,
            bg="#d97706",
            activebackground="#b45309",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=16,
            pady=8,
        )
        btn_egit.pack(side="left", fill="x", expand=True, padx=(0, 8))

        btn_kapat = tk.Button(
            btn_bar,
            text="Kapat",
            command=top.destroy,
            bg="#1e293b",
            activebackground="#334155",
            fg="#94a3b8",
            font=("Segoe UI", 9),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=16,
            pady=8,
        )
        btn_kapat.pack(side="right")

    def _modeli_tekrar_egit(self, model_info: dict):
        """Modelin tüm parametrelerini ve mimarisini EVREN Platformu Eğitim Kokpitine aktararak başlatır."""
        try:
            from uygulamalar.evren_platformu import disaridan_model_tekrar_egit
            top_app = getattr(self, "parent", None)
            basarili = disaridan_model_tekrar_egit(model_info, parent_uygulama=top_app)
            if not basarili:
                # Doğrudan EVREN panelini açmayı dene
                from uygulamalar.evren_platformu import EvrenPlatformuPaneli
                EvrenPlatformuPaneli(self.pencere)
                disaridan_model_tekrar_egit(model_info, parent_uygulama=top_app)
        except Exception as e:
            messagebox.showerror("EVREN Başlatma Hatası", f"EVREN platformu açılamadı:\n{e}", parent=self.pencere)



def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    ModelKarsilastirPaneli(parent)
    return True


