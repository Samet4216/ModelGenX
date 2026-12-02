"""10×10 bölge kurallarıyla bölgesel veri madenciliği modern siber ayar ekranı."""

import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk

from arayuz.embedded import create_tk_panel
from arayuz.tema import get_module_theme
from ortak.arkaplan import arkaplanda_baslat
from ortak.arayuz import pencereyi_ortala
from ortak.donanim import gpu_bilgisi_al
from ortak.dosya import klasorleri_dogrula
from ortak.log import gunluk_yaz
from veriseti_olusturma.bolgesel_veri_madencisi_motor import (
    MadenciAyarlari,
    bolgesel_madenciyi_calistir,
)

# =============================================================================
# TEMA VE RENK PALETİ (ModelGenX OLED Siyah & Koyu Siber Mavi)
# =============================================================================
TEMA = get_module_theme("blue")
BG_PANEL = "#030712"       # OLED Saf Siyah Zemin
BG_KART = "#081322"        # Derin Lacivert Kart
BG_KART_ALT = "#0d1c30"    # İç Kart Zemini
BG_ENTRY = "#040b15"       # Zifiri Siyah Girdi
BORDER = "#142c44"         # Kart Çerçevesi
BORDER_ACTIVE = "#0284c7"  # Vurgulu Çerçeve
BORDER_HOVER = "#38bdf8"

FG_VURGU = "#38bdf8"       # Canlı Gök Mavisi
FG_METIN = "#ffffff"       # Saf Beyaz
FG_ALT = "#94a3b8"         # Açık Slate Gri
FG_MUTED = "#385273"       # Kapalı / Mat Lacivert

COLOR_AKTIF = "#10b981"    # Neon Zümrüt Yeşili: Bulunsun / Ara
COLOR_YASAKLI = "#f43f5e"  # Canlı Mercan Kırmızı: Yasakla
COLOR_PASIF = "#0b1928"    # Koyu Nötr Lacivert Zemin

BG_BASLAT = "#0284c7"
BG_BASLAT_AKTIF = "#0ea5e9"

SON_MODELLER_DOSYASI = Path("ayarlar_son_modeller.json")


def klasor_dogrula(yol):
    """Eski yardımcı adını korur; varsa images alt klasörünü döndürür."""
    return klasorleri_dogrula(yol, olustur=False, labels_zorunlu=False)[0]


class BolgeselMadenciPaneli:
    def __init__(self, parent):
        self.parent = parent
        self.pencere = create_tk_panel(parent)
        self.pencere.title("Bölgesel Veri Madencisi")
        self.pencere.geometry("1240x870")
        self.pencere.minsize(1160, 800)
        self.pencere.configure(bg=BG_PANEL)
        pencereyi_ortala(self.pencere, parent)

        # Temel Değişkenler
        self.kaynak = tk.StringVar()
        self.model = tk.StringVar()
        varsayilan_cikis = str(Path.home() / "Downloads" / "ModelGenX_Madenci_Ciktilari")
        self.cikis = tk.StringVar(value=varsayilan_cikis)

        # Güven Eşikleri
        self.min_guven = tk.DoubleVar(value=0.10)
        self.max_guven = tk.DoubleVar(value=0.65)

        # Seçenekler
        self.imgsz = tk.IntVar(value=0)  # 0: Orijinal boyut (otomatik)
        self.kutusuz = tk.BooleanVar(value=False)
        self.kayit_modu = tk.StringVar(value="manuel")
        self.etiket_modu = tk.StringVar(value="yok")

        # Izgara Durumu & Boyutları
        self.izgara_satir = tk.StringVar(value="10")
        self.izgara_sutun = tk.StringVar(value="10")
        self.firca = tk.StringVar(value="aktif")  # aktif, yasakli, pasif
        self.oncelik = tk.StringVar(value="yesil")  # yesil, kirmizi
        self.aktif = {(0, 0), (0, 9), (9, 0), (9, 9)}
        self.yasakli = set()
        self._surukle_eylem = None  # Sürükleme başlangıcındaki eylem: "aktif_yap", "yasakli_yap" veya "temizle"
        self._ornek_resim_pil = None
        self._onizleme_foto = None
        self._grid_dims = None
        self.kaynak_tipi = tk.StringVar(value="klasor")  # "klasor" veya "video"

        self._kur()

        # Spinbox / StringVar değişimini arayüz kurulduktan sonra dinle
        self.izgara_satir.trace_add("write", lambda *_a: self._izgara_boyutunu_guncelle())
        self.izgara_sutun.trace_add("write", lambda *_a: self._izgara_boyutunu_guncelle())

    # =========================================================================
    # SON KULLANILAN MODELLER HAFIZASI
    # =========================================================================
    def _son_modelleri_yukle(self):
        if SON_MODELLER_DOSYASI.exists():
            try:
                modeller = json.loads(SON_MODELLER_DOSYASI.read_text(encoding="utf-8"))
                return [m for m in modeller if Path(m).exists()]
            except Exception:
                pass
        return []

    def _son_modeli_kaydet(self, yol):
        try:
            mevcut = self._son_modelleri_yukle()
            yol_str = str(Path(yol).resolve())
            if yol_str in mevcut:
                mevcut.remove(yol_str)
            mevcut.insert(0, yol_str)
            mevcut = mevcut[:6]
            SON_MODELLER_DOSYASI.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _son_modelleri_goster(self):
        modeller = self._son_modelleri_yukle()
        if not modeller:
            messagebox.showinfo("Bilgi", "Henüz kayıtlı son model geçmişi bulunmuyor.", parent=self.pencere)
            return

        menu = tk.Menu(
            self.pencere, tearoff=0, bg="#081726", fg="#ffffff",
            activebackground="#0284c7", activeforeground="#ffffff",
            font=("Segoe UI", 9),
        )
        for m in modeller:
            p = Path(m)
            etiket = f"🧠  {p.name}   ({p.parent.name})"
            menu.add_command(label=etiket, command=lambda yol=m: self._model_belirle(yol))

        try:
            x = self.son_modeller_btn.winfo_rootx()
            y = self.son_modeller_btn.winfo_rooty() + self.son_modeller_btn.winfo_height() + 2
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    # =========================================================================
    # ARAYÜZ OLUŞTURMA
    # =========================================================================
    def _kur(self):
        govde = tk.Frame(self.pencere, bg=BG_PANEL, padx=22, pady=16)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)
        govde.rowconfigure(0, weight=1)  # Kartlar dikeyde tüm boşluğu doldursun

        # ---------------------------------------------------------------------
        # İKİ SÜTUNLU KART DÜZENİ (DİKEYDE UZAYAN 50/50 SİMETRİK GRID)
        # ---------------------------------------------------------------------
        sutunlar = tk.Frame(govde, bg=BG_PANEL)
        sutunlar.grid(row=0, column=0, sticky="nsew", pady=(0, 12))
        sutunlar.columnconfigure(0, weight=1, uniform="grup")
        sutunlar.columnconfigure(1, weight=1, uniform="grup")
        sutunlar.rowconfigure(0, weight=1)

        # =====================================================================
        # SOL SÜTUN: AYARLAR (KAYNAKLAR, GÜVEN EŞİKLERİ VE PARAMETRELER - TAM BOYUTLANDIRILMIŞ)
        # =====================================================================
        sol_kart = tk.LabelFrame(
            sutunlar,
            text=" Ayarlar ",
            bg=BG_KART,
            fg=FG_VURGU,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=12,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        sol_kart.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        sol_kart.columnconfigure(0, weight=1)
        sol_kart.rowconfigure(0, weight=1)  # Kaynak Klasör
        sol_kart.rowconfigure(1, weight=1)  # YOLO Modeli
        sol_kart.rowconfigure(2, weight=1)  # Çıkış Klasörü
        sol_kart.rowconfigure(3, weight=1)  # Güven Eşikleri
        sol_kart.rowconfigure(4, weight=2)  # Kayıt Modu ve Parametreler

        # --- A) DOSYA VE KLASÖR SEÇİCİ KARTLARI ---
        # 1. Kaynak Kartı (Görsel Klasörü veya Video Dosyası)
        self.kaynak_kart = tk.Frame(
            sol_kart, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=14, pady=10,
        )
        self.kaynak_kart.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        self.kaynak_kart.columnconfigure(1, weight=1)
        self.kaynak_kart.rowconfigure(0, weight=1)
        self.kaynak_kart.rowconfigure(1, weight=1)

        tk.Label(self.kaynak_kart, text="🎬", font=("Segoe UI", 13), bg=BG_ENTRY, fg=FG_VURGU).grid(
            row=0, column=0, rowspan=2, padx=(0, 8), sticky="w"
        )

        kaynak_ust_satir = tk.Frame(self.kaynak_kart, bg=BG_ENTRY)
        kaynak_ust_satir.grid(row=0, column=1, sticky="w")

        self.kaynak_baslik_lbl = tk.Label(
            kaynak_ust_satir, text="Kaynak Seçimi:", bg=BG_ENTRY, fg=FG_METIN,
            font=("Segoe UI", 10, "bold"), anchor="w",
        )
        self.kaynak_baslik_lbl.pack(side="left")

        # Mod Seçici (Klasör / Video)
        self.btn_kaynak_klasor = tk.Button(
            kaynak_ust_satir, text="📁 Resim Klasörü", command=lambda: self._kaynak_tipi_belirle("klasor"),
            bg="#0284c7", activebackground="#0ea5e9", fg="white", font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, padx=6, pady=2, cursor="hand2",
        )
        self.btn_kaynak_klasor.pack(side="left", padx=(8, 2))

        self.btn_kaynak_video = tk.Button(
            kaynak_ust_satir, text="🎥 Video (.mp4)", command=lambda: self._kaynak_tipi_belirle("video"),
            bg="#081b2e", activebackground="#163554", fg=FG_ALT, font=("Segoe UI", 8),
            relief="flat", bd=0, padx=6, pady=2, cursor="hand2",
        )
        self.btn_kaynak_video.pack(side="left")

        self.kaynak_detay_lbl = tk.Label(
            self.kaynak_kart, text="Henüz kaynak seçilmedi", bg=BG_ENTRY,
            fg=FG_MUTED, font=("Segoe UI", 8), anchor="w",
        )
        self.kaynak_detay_lbl.grid(row=1, column=1, sticky="w")

        self.kaynak_btn = tk.Button(
            self.kaynak_kart, text="📂 Seç", command=self._kaynak_sec, bg="#162e45",
            activebackground="#204363", fg="white", font=("Segoe UI", 8, "bold"),
            relief="flat", cursor="hand2", bd=0, padx=12, pady=5,
        )
        self.kaynak_btn.grid(row=0, column=2, rowspan=2, padx=(8, 0))

        # 2. YOLO Modeli (.pt)
        self.model_kart = tk.Frame(
            sol_kart, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=14, pady=10, cursor="hand2",
        )
        self.model_kart.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        self.model_kart.columnconfigure(1, weight=1)
        self.model_kart.rowconfigure(0, weight=1)
        self.model_kart.rowconfigure(1, weight=1)
        self.model_kart.bind("<Button-1>", lambda _e: self._model_sec())

        tk.Label(self.model_kart, text="🧠", font=("Segoe UI", 13), bg=BG_ENTRY, fg=FG_VURGU).grid(
            row=0, column=0, rowspan=2, padx=(0, 8), sticky="w"
        )
        self.model_baslik_lbl = tk.Label(
            self.model_kart, text="YOLO Modeli (.pt)", bg=BG_ENTRY, fg=FG_METIN,
            font=("Segoe UI", 10, "bold"), anchor="w",
        )
        self.model_baslik_lbl.grid(row=0, column=1, sticky="w")
        self.model_baslik_lbl.bind("<Button-1>", lambda _e: self._model_sec())

        self.model_detay_lbl = tk.Label(
            self.model_kart, text="Henüz model seçilmedi", bg=BG_ENTRY,
            fg=FG_MUTED, font=("Segoe UI", 8), anchor="w",
        )
        self.model_detay_lbl.grid(row=1, column=1, sticky="w")
        self.model_detay_lbl.bind("<Button-1>", lambda _e: self._model_sec())

        m_btn_box = tk.Frame(self.model_kart, bg=BG_ENTRY)
        m_btn_box.grid(row=0, column=2, rowspan=2, padx=(8, 0))

        self.son_modeller_btn = tk.Button(
            m_btn_box, text="⚡ Son Modeller ▾", command=self._son_modelleri_goster,
            bg="#0f2238", activebackground="#1a3a5e", fg=FG_VURGU, font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, padx=8, pady=4, cursor="hand2",
        )
        self.son_modeller_btn.pack(side="left", padx=(0, 4))

        self.model_btn = tk.Button(
            m_btn_box, text="🧠 Model Seç", command=self._model_sec, bg="#162e45",
            activebackground="#204363", fg="white", font=("Segoe UI", 8, "bold"),
            relief="flat", cursor="hand2", bd=0, padx=10, pady=4,
        )
        self.model_btn.pack(side="left")

        # 3. Çıkış Klasörü
        self.cikis_kart = tk.Frame(
            sol_kart, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=14, pady=10, cursor="hand2",
        )
        self.cikis_kart.grid(row=2, column=0, sticky="nsew", pady=(0, 8))
        self.cikis_kart.columnconfigure(1, weight=1)
        self.cikis_kart.rowconfigure(0, weight=1)
        self.cikis_kart.rowconfigure(1, weight=1)
        self.cikis_kart.bind("<Button-1>", lambda _e: self._cikis_sec())

        tk.Label(self.cikis_kart, text="📁", font=("Segoe UI", 13), bg=BG_ENTRY, fg=FG_VURGU).grid(
            row=0, column=0, rowspan=2, padx=(0, 8), sticky="w"
        )
        self.cikis_baslik_lbl = tk.Label(
            self.cikis_kart, text="Hedef Çıkış Klasörü", bg=BG_ENTRY, fg=FG_METIN,
            font=("Segoe UI", 10, "bold"), anchor="w",
        )
        self.cikis_baslik_lbl.grid(row=0, column=1, sticky="w")
        self.cikis_baslik_lbl.bind("<Button-1>", lambda _e: self._cikis_sec())

        self.cikis_detay_lbl = tk.Label(
            self.cikis_kart, text=self.cikis.get(), bg=BG_ENTRY,
            fg=FG_VURGU, font=("Segoe UI", 8), anchor="w",
        )
        self.cikis_detay_lbl.grid(row=1, column=1, sticky="w")
        self.cikis_detay_lbl.bind("<Button-1>", lambda _e: self._cikis_sec())

        self.cikis_btn = tk.Button(
            self.cikis_kart, text="📁 Hedef Seç", command=self._cikis_sec, bg="#162e45",
            activebackground="#204363", fg="white", font=("Segoe UI", 8, "bold"),
            relief="flat", cursor="hand2", bd=0, padx=12, pady=5,
        )
        self.cikis_btn.grid(row=0, column=2, rowspan=2, padx=(8, 0))

        # --- B) GÜVEN EŞİKLERİ (KOMPAKT MODERN SATIR) ---
        guven_kart = tk.Frame(sol_kart, bg=BG_KART_ALT, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=14, pady=8)
        guven_kart.grid(row=3, column=0, sticky="nsew", pady=(0, 8))
        guven_kart.columnconfigure(1, weight=1)

        g_hdr = tk.Frame(guven_kart, bg=BG_KART_ALT)
        g_hdr.pack(fill="x", pady=(0, 2))

        tk.Label(g_hdr, text="Güven Aralığı:", bg=BG_KART_ALT, fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(side="left")
        
        g_deger_kutu = tk.Frame(g_hdr, bg=BG_KART_ALT)
        g_deger_kutu.pack(side="right")

        tk.Label(g_deger_kutu, text="Min:", bg=BG_KART_ALT, fg=FG_ALT, font=("Segoe UI", 8)).pack(side="left", padx=(0, 2))
        self.min_lbl = tk.Label(g_deger_kutu, text=f"{self.min_guven.get():.2f}", bg="#0f2d4a", fg=FG_VURGU, font=("Segoe UI", 8, "bold"), padx=5, pady=1)
        self.min_lbl.pack(side="left", padx=(0, 8))

        tk.Label(g_deger_kutu, text="Max:", bg=BG_KART_ALT, fg=FG_ALT, font=("Segoe UI", 8)).pack(side="left", padx=(0, 2))
        self.max_lbl = tk.Label(g_deger_kutu, text=f"{self.max_guven.get():.2f}", bg="#0f2d4a", fg=FG_VURGU, font=("Segoe UI", 8, "bold"), padx=5, pady=1)
        self.max_lbl.pack(side="left")

        # Tek satırda yan yana çift slider bar
        sliders_row = tk.Frame(guven_kart, bg=BG_KART_ALT)
        sliders_row.pack(fill="x", pady=(2, 0))
        sliders_row.columnconfigure(0, weight=1)
        sliders_row.columnconfigure(1, weight=1)

        self.scale_min = tk.Scale(
            sliders_row, from_=0.0, to=0.95, resolution=0.01, orient="horizontal",
            variable=self.min_guven, bg=BG_KART_ALT, fg=FG_VURGU, troughcolor=BG_ENTRY,
            activebackground=FG_VURGU, highlightthickness=0, bd=0, showvalue=0,
            command=self._min_degisti_cmd,
        )
        self.scale_min.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.scale_max = tk.Scale(
            sliders_row, from_=0.05, to=1.0, resolution=0.01, orient="horizontal",
            variable=self.max_guven, bg=BG_KART_ALT, fg=FG_VURGU, troughcolor=BG_ENTRY,
            activebackground=FG_VURGU, highlightthickness=0, bd=0, showvalue=0,
            command=self._max_degisti_cmd,
        )
        self.scale_max.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        # --- C) KAYIT MODU, TARAMA ÇÖZÜNÜRLÜĞÜ & ÇIKTI AYARLARI ---
        param_kart = tk.Frame(
            sol_kart, bg=BG_KART_ALT, bd=1, relief="flat", highlightthickness=1,
            highlightbackground=BORDER, padx=14, pady=12
        )
        param_kart.grid(row=4, column=0, sticky="nsew", pady=0)
        param_kart.columnconfigure(0, weight=1)
        param_kart.rowconfigure(0, weight=0)
        param_kart.rowconfigure(1, weight=1)
        param_kart.rowconfigure(2, weight=1)

        # 1. Kayıt Modu (Modern Kapsül / Radyo Hapları)
        km_ust = tk.Frame(param_kart, bg=BG_KART_ALT)
        km_ust.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        tk.Label(km_ust, text="Kayıt Modu:", bg=BG_KART_ALT, fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(side="left")

        km_bar = tk.Frame(param_kart, bg="#030812", bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=3, pady=3)
        km_bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        km_bar.columnconfigure(0, weight=1)
        km_bar.columnconfigure(1, weight=1)
        km_bar.columnconfigure(2, weight=1)

        self.km_butonlar = {}
        for idx, (km_val, km_txt, km_ico) in enumerate([
            ("manuel", "Manuel Onay", "✋"),
            ("otomatik", "Tam Otomatik", "⚡"),
            ("yari_otomatik", "Yarı Otomatik", "🎯"),
        ]):
            btn = tk.Button(
                km_bar, text=f"{km_ico} {km_txt}", command=lambda v=km_val: self._kayit_modu_sec(v),
                bg="#0284c7" if self.kayit_modu.get() == km_val else "#030812",
                activebackground="#0ea5e9" if self.kayit_modu.get() == km_val else "#0a1828",
                fg="#ffffff" if self.kayit_modu.get() == km_val else FG_ALT,
                activeforeground="#ffffff",
                font=("Segoe UI", 8, "bold" if self.kayit_modu.get() == km_val else "normal"),
                relief="flat", bd=0, cursor="hand2", pady=5,
            )
            btn.grid(row=0, column=idx, sticky="ew", padx=2)
            self.km_butonlar[km_val] = btn

        # 2. Etiket Çıktısı (Ortalanmış Özel Karanlık Seçim Menüsü)
        alt_param_grid = tk.Frame(param_kart, bg=BG_KART_ALT)
        alt_param_grid.grid(row=2, column=0, sticky="ew")
        alt_param_grid.columnconfigure(0, weight=1)
        alt_param_grid.columnconfigure(1, weight=2)
        alt_param_grid.columnconfigure(2, weight=1)

        # Haritalandırmalar
        self.et_map = {"Yalnızca Resim": "yok", "Boş TXT": "bos", "YOLO TXT": "yolo"}
        self.et_map_rev = {"yok": "Yalnızca Resim", "bos": "Boş TXT", "yolo": "YOLO TXT"}

        # Ortalanmış Etiket Çıktısı Kutusu
        orta_et = tk.Frame(alt_param_grid, bg=BG_KART_ALT)
        orta_et.grid(row=0, column=1, sticky="ew", pady=(2, 0))

        tk.Label(orta_et, text="Etiket Çıktısı:", bg=BG_KART_ALT, fg=FG_METIN, font=("Segoe UI", 8, "bold")).pack(anchor="w", pady=(0, 4))

        self.btn_et_menu = tk.Button(
            orta_et,
            text=f"  {self.et_map_rev.get(self.etiket_modu.get(), 'Yalnızca Resim')}   ▾",
            command=self._et_menusu_ac,
            bg=BG_ENTRY,
            activebackground="#0a1928",
            fg=FG_METIN,
            activeforeground="#38bdf8",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            cursor="hand2",
            anchor="w",
            padx=10,
            pady=7,
        )
        self.btn_et_menu.pack(fill="x")
        # =====================================================================
        # SAĞ SÜTUN: FİLTRE IZGARASI
        # =====================================================================
        sag_kart = tk.LabelFrame(
            sutunlar,
            text=" Filtre Izgarası ",
            bg=BG_KART,
            fg=FG_VURGU,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=12,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        sag_kart.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        sag_kart.columnconfigure(0, weight=1)

        # --- A) SATIR 1: BÖLGE SAYAÇLARI VE ÖNCELİK (KIRMIZI / YEŞİL AYARI) ---
        durum_bar = tk.Frame(sag_kart, bg=BG_KART_ALT, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=14, pady=10)
        durum_bar.pack(fill="x", pady=(0, 8))

        # Sol: Canlı Sayaç
        self.bolge_sayac_lbl = tk.Label(
            durum_bar, text="🎯 4 Ara  |  🚫 0 Yasak",
            bg=BG_KART_ALT, fg=FG_VURGU, font=("Segoe UI", 10, "bold"),
        )
        self.bolge_sayac_lbl.pack(side="left")

        # Sağ: Öncelik Rozeti ve Değiştir Butonu (Tam ve net görünür)
        oncelik_kutu = tk.Frame(durum_bar, bg=BG_KART_ALT)
        oncelik_kutu.pack(side="right")

        tk.Label(oncelik_kutu, text="Öncelik:", bg=BG_KART_ALT, fg=FG_ALT, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.oncelik_lbl = tk.Label(
            oncelik_kutu, text="1. YEŞİL  ➔  2. KIRMIZI", bg="#082b1c", fg=COLOR_AKTIF,
            font=("Segoe UI", 9, "bold"), padx=10, pady=3, bd=1, relief="flat", highlightthickness=1, highlightbackground=COLOR_AKTIF,
        )
        self.oncelik_lbl.pack(side="left", padx=(0, 8))

        tk.Button(
            oncelik_kutu, text="⇄ Değiştir", command=self._onceligi_degistir,
            bg="#162e45", activebackground="#204363", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=10, pady=3, cursor="hand2",
        ).pack(side="left")

        # --- B) SATIR 2: SATIR & SÜTUN AYARI VE HIZLI EYLEMLER ---
        ayar_bar = tk.Frame(sag_kart, bg="#061220", bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=14, pady=8)
        ayar_bar.pack(fill="x", pady=(0, 8))

        # Sol: Izgara Boyutu (Satır & Sütun)
        boyut_kutu = tk.Frame(ayar_bar, bg="#061220")
        boyut_kutu.pack(side="left")

        tk.Label(boyut_kutu, text="Izgara Boyutu:", bg="#061220", fg=FG_ALT, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 10))

        tk.Label(boyut_kutu, text="Satır:", bg="#061220", fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 4))
        sp_satir = tk.Spinbox(
            boyut_kutu, from_=2, to=20, textvariable=self.izgara_satir,
            width=4, bg=BG_ENTRY, fg=FG_VURGU, buttonbackground="#0c253d",
            insertbackground="white", relief="flat", font=("Segoe UI", 10, "bold"),
            justify="center", bd=1, highlightthickness=1, highlightbackground=BORDER,
            command=self._izgara_boyutunu_guncelle,
        )
        sp_satir.pack(side="left", padx=(0, 14), ipady=2)
        sp_satir.bind("<KeyRelease>", lambda _e: self._izgara_boyutunu_guncelle())
        sp_satir.bind("<Return>", lambda _e: self._izgara_boyutunu_guncelle())

        tk.Label(boyut_kutu, text="Sütun:", bg="#061220", fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 4))
        sp_sutun = tk.Spinbox(
            boyut_kutu, from_=2, to=20, textvariable=self.izgara_sutun,
            width=4, bg=BG_ENTRY, fg=FG_VURGU, buttonbackground="#0c253d",
            insertbackground="white", relief="flat", font=("Segoe UI", 10, "bold"),
            justify="center", bd=1, highlightthickness=1, highlightbackground=BORDER,
            command=self._izgara_boyutunu_guncelle,
        )
        sp_sutun.pack(side="left", padx=(0, 14), ipady=2)
        sp_sutun.bind("<KeyRelease>", lambda _e: self._izgara_boyutunu_guncelle())
        sp_sutun.bind("<Return>", lambda _e: self._izgara_boyutunu_guncelle())

        # Sağ: Hızlı Eylemler (Tümünü Temizle, 4 Köşe)
        eylem_kutu = tk.Frame(ayar_bar, bg="#061220")
        eylem_kutu.pack(side="right")

        tk.Button(
            eylem_kutu, text="✕ Temizle", command=self._temizle,
            bg="#2a0f18", activebackground="#3d1423", fg="#fca5a5", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=10, pady=3, cursor="hand2",
        ).pack(side="right")

        tk.Button(
            eylem_kutu, text="4 Köşe", command=self._desen_dort_kose,
            bg="#0c253d", activebackground="#163859", fg=FG_VURGU, font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=10, pady=3, cursor="hand2",
        ).pack(side="right", padx=(0, 8))

        # --- C) BÖLGESEL FILTRE IZGARASI (ÖNİZLEME ARKA PLANLI) ---
        self.izgara_dis_kutu = tk.Frame(sag_kart, bg=BG_KART)
        self.izgara_dis_kutu.pack(fill="both", expand=True, pady=(2, 4))
        self.izgara_dis_kutu.bind("<Configure>", lambda _e: self._onizleme_boyutlandir_ve_ciz())

        # Arka Plan Canvas (Örnek Görsel ve Etkileşimli Izgara için)
        self.izgara_canvas = tk.Canvas(
            self.izgara_dis_kutu, bg="#040b15", bd=0, highlightthickness=1,
            highlightbackground=BORDER_ACTIVE, cursor="crosshair",
        )
        self.izgara_canvas.place(relx=0.5, rely=0.5, anchor="center")
        self.izgara_canvas.bind("<Button-1>", lambda e: self._canvas_tiklandi(e, "sol"))
        self.izgara_canvas.bind("<B1-Motion>", lambda e: self._canvas_suruklendi(e, "sol"))
        self.izgara_canvas.bind("<Button-3>", lambda e: self._canvas_tiklandi(e, "sag"))
        self.izgara_canvas.bind("<B3-Motion>", lambda e: self._canvas_suruklendi(e, "sag"))

        # --- D) HIZLI HAZIR ŞABLON BUTONLARI (Kaldırıldı) ---

        # ---------------------------------------------------------------------
        # 3. KONTROL VE KISAYOL ŞERİDİ (BELİRGİN & MODERN PANEL)
        # ---------------------------------------------------------------------
        bilgi_bar = tk.Frame(govde, bg="#08182b", padx=16, pady=8, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER_ACTIVE)
        bilgi_bar.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        tk.Label(bilgi_bar, text="⚡ MANUEL KONTROLLER:", bg="#08182b", fg="#fbbf24", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 12))

        for k_tus, k_aciklama, k_renk in [
            ("A", "Kaydet / Onayla", "#10b981"),
            ("D", "Atla / Sonraki", "#38bdf8"),
            ("Q", "Durdur / Çıkış", "#f43f5e")
        ]:
            k_kutu = tk.Frame(bilgi_bar, bg="#08182b")
            k_kutu.pack(side="left", padx=10)

            tk.Label(
                k_kutu, text=f" {k_tus} ", bg="#030812", fg=k_renk, font=("Consolas", 10, "bold"),
                padx=6, pady=2, bd=1, relief="flat", highlightthickness=1, highlightbackground=k_renk,
            ).pack(side="left", padx=(0, 6))

            tk.Label(k_kutu, text=k_aciklama, bg="#08182b", fg=FG_METIN, font=("Segoe UI", 9, "bold")).pack(side="left")

        # ---------------------------------------------------------------------
        # 4. BÜYÜK BAŞLATMA AKSİYON BUTONU
        # ---------------------------------------------------------------------
        self.baslat_btn = tk.Button(
            govde,
            text="⛏️   Bölgesel Veri Madenciliğini Başlat",
            command=self._baslat,
            bg=BG_BASLAT,
            activebackground=BG_BASLAT_AKTIF,
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=20,
            pady=11,
        )
        self.baslat_btn.grid(row=3, column=0, sticky="ew")

        self._hucreleri_yenile()

    # =========================================================================
    # FORM ETKİLEŞİM VE GÜNCELLEME METODLARI
    # =========================================================================
    def _kayit_modu_sec(self, mod):
        self.kayit_modu.set(mod)
        for k_val, btn in self.km_butonlar.items():
            aktif = (k_val == mod)
            btn.configure(
                bg="#0284c7" if aktif else "#030812",
                activebackground="#0ea5e9" if aktif else "#0a1828",
                fg="#ffffff" if aktif else FG_ALT,
                font=("Segoe UI", 8, "bold" if aktif else "normal"),
            )

    def _et_menusu_ac(self):
        menu = tk.Menu(
            self.pencere, tearoff=0, bg="#081726", fg="#ffffff",
            activebackground="#0284c7", activeforeground="#ffffff",
            font=("Segoe UI", 9),
        )
        for opt_str, opt_val in [("Yalnızca Resim", "yok"), ("Boş TXT", "bos"), ("YOLO TXT", "yolo")]:
            menu.add_command(
                label=opt_str,
                command=lambda s=opt_str, v=opt_val: self._etiket_modu_sec(v, s)
            )
        try:
            x = self.btn_et_menu.winfo_rootx()
            y = self.btn_et_menu.winfo_rooty() + self.btn_et_menu.winfo_height() + 2
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def _etiket_modu_sec(self, val, opt_str=None):
        self.etiket_modu.set(val)
        if opt_str is None:
            opt_str = self.et_map_rev.get(val, "Yalnızca Resim")
        if hasattr(self, "btn_et_menu") and self.btn_et_menu.winfo_exists():
            self.btn_et_menu.configure(text=f"  {opt_str}   ▾")

    def _min_degisti_cmd(self, val):
        v = float(val)
        self.min_lbl.config(text=f"{v:.2f}")
        if self.min_guven.get() >= self.max_guven.get():
            self.max_guven.set(min(1.0, round(self.min_guven.get() + 0.05, 2)))
            self.max_lbl.config(text=f"{self.max_guven.get():.2f}")

    def _max_degisti_cmd(self, val):
        v = float(val)
        self.max_lbl.config(text=f"{v:.2f}")
        if self.max_guven.get() <= self.min_guven.get():
            self.min_guven.set(max(0.0, round(self.max_guven.get() - 0.05, 2)))
            self.min_lbl.config(text=f"{self.min_guven.get():.2f}")

    def _guven_preset_uygula(self, mn, mx):
        self.min_guven.set(mn)
        self.max_guven.set(mx)
        self.min_lbl.config(text=f"{mn:.2f}")
        self.max_lbl.config(text=f"{mx:.2f}")

    def _kaynak_tipi_belirle(self, tip: str):
        self.kaynak_tipi.set(tip)
        if tip == "video":
            self.btn_kaynak_video.configure(bg="#0284c7", fg="#ffffff", font=("Segoe UI", 8, "bold"))
            self.btn_kaynak_klasor.configure(bg="#081b2e", fg=FG_ALT, font=("Segoe UI", 8))
            self.kaynak_baslik_lbl.configure(text="Kaynak Video:")
            self.kaynak_btn.configure(text="🎥 Video Seç")
            if not self.kaynak.get() or Path(self.kaynak.get()).is_dir():
                self.kaynak_detay_lbl.configure(text="Henüz video seçilmedi (.mp4, .avi...)", fg=FG_MUTED)
        else:
            self.btn_kaynak_klasor.configure(bg="#0284c7", fg="#ffffff", font=("Segoe UI", 8, "bold"))
            self.btn_kaynak_video.configure(bg="#081b2e", fg=FG_ALT, font=("Segoe UI", 8))
            self.kaynak_baslik_lbl.configure(text="Kaynak Resim Klasörü:")
            self.kaynak_btn.configure(text="📁 Klasör Seç")
            if not self.kaynak.get() or Path(self.kaynak.get()).is_file():
                self.kaynak_detay_lbl.configure(text="Henüz klasör seçilmedi", fg=FG_MUTED)

    def _ornek_gorsel_yukle_ve_guncelle(self, yol: str, is_video: bool = False):
        try:
            if is_video:
                import cv2
                cap = cv2.VideoCapture(yol)
                basarili, frame = cap.read()
                cap.release()
                if basarili and frame is not None:
                    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    self._ornek_resim_pil = Image.fromarray(rgb_frame)
                else:
                    self._ornek_resim_pil = None
            else:
                self._ornek_resim_pil = Image.open(yol).convert("RGB")
        except Exception:
            self._ornek_resim_pil = None
        self._onizleme_boyutlandir_ve_ciz()

    def _onizleme_boyutlandir_ve_ciz(self):
        """Görseli ve ızgarayı dış kutunun boyutlarına göre ölçeklendirip çizer."""
        if not hasattr(self, "izgara_dis_kutu") or not self.izgara_dis_kutu.winfo_exists():
            return

        kutu_w = self.izgara_dis_kutu.winfo_width()
        kutu_h = self.izgara_dis_kutu.winfo_height()

        if kutu_w < 50 or kutu_h < 50:
            kutu_w, kutu_h = 420, 360

        padding = 12
        max_w = max(100, kutu_w - padding)
        max_h = max(100, kutu_h - padding)

        if self._ornek_resim_pil is not None:
            orig_w, orig_h = self._ornek_resim_pil.size
            if orig_w > 0 and orig_h > 0:
                oran = min(max_w / orig_w, max_h / orig_h)
                target_w = max(80, int(orig_w * oran))
                target_h = max(80, int(orig_h * oran))
                try:
                    resized = self._ornek_resim_pil.resize((target_w, target_h), Image.Resampling.LANCZOS)
                    self._onizleme_foto = ImageTk.PhotoImage(resized)
                except Exception:
                    self._onizleme_foto = None
            else:
                target_w, target_h = min(max_w, 400), min(max_h, 360)
                self._onizleme_foto = None
        else:
            boyut = min(max_w, max_h, 380)
            target_w = target_h = max(100, boyut)
            self._onizleme_foto = None

        self.izgara_canvas.config(width=target_w, height=target_h)
        self._izgara_ciz(target_w, target_h)

    def _izgara_ciz(self, target_w=None, target_h=None):
        if not hasattr(self, "izgara_canvas") or not self.izgara_canvas.winfo_exists():
            return

        if target_w is None or target_h is None:
            target_w = self.izgara_canvas.winfo_width()
            target_h = self.izgara_canvas.winfo_height()
            if target_w <= 1 or target_h <= 1:
                return

        self.izgara_canvas.delete("all")

        # 1. Arka plan görseli veya boş zemin
        if self._onizleme_foto is not None:
            self.izgara_canvas.create_image(0, 0, image=self._onizleme_foto, anchor="nw")
        else:
            self.izgara_canvas.create_rectangle(0, 0, target_w, target_h, fill="#040b15", outline="#142c44")
            self.izgara_canvas.create_text(
                target_w // 2, target_h // 2,
                text="🖼️ Kaynak seçildiğinde ilk görsel / kare\narka planda görüntülenecektir.",
                fill="#475569", font=("Segoe UI", 9, "bold"), justify="center",
            )

        # 2. Hücre boyutları
        try:
            r_count = max(2, min(20, int(self.izgara_satir.get())))
        except Exception:
            r_count = 10
        try:
            c_count = max(2, min(20, int(self.izgara_sutun.get())))
        except Exception:
            c_count = 10

        cell_w = target_w / c_count
        cell_h = target_h / r_count
        self._grid_dims = (target_w, target_h, r_count, c_count, cell_w, cell_h)

        # 3. Hücreleri çiz
        has_bg = (self._onizleme_foto is not None)
        for r in range(r_count):
            for c in range(c_count):
                x1 = c * cell_w
                y1 = r * cell_h
                x2 = (c + 1) * cell_w
                y2 = (r + 1) * cell_h
                hucre = (r, c)

                if hucre in self.aktif:
                    # Yeşil arama bölgesi
                    self.izgara_canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill=COLOR_AKTIF, outline=COLOR_AKTIF, width=2,
                        stipple="gray50" if has_bg else "",
                    )
                elif hucre in self.yasakli:
                    # Kırmızı yasaklı bölge
                    self.izgara_canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill=COLOR_YASAKLI, outline=COLOR_YASAKLI, width=2,
                        stipple="gray50" if has_bg else "",
                    )
                else:
                    # Pasif hücre
                    self.izgara_canvas.create_rectangle(
                        x1, y1, x2, y2,
                        fill="" if has_bg else "#081322",
                        outline="#38bdf8" if has_bg else "#102438",
                        width=1,
                    )

    def _canvas_tiklandi(self, event, tus):
        if not hasattr(self, "_grid_dims") or not self._grid_dims:
            return
        target_w, target_h, r_count, c_count, cell_w, cell_h = self._grid_dims
        if cell_w <= 0 or cell_h <= 0:
            return
        c = int(event.x // cell_w)
        r = int(event.y // cell_h)
        if 0 <= r < r_count and 0 <= c < c_count:
            self._hucre_tiklandi(r, c, tus)

    def _canvas_suruklendi(self, event, _tus):
        if not hasattr(self, "_grid_dims") or not self._grid_dims:
            return
        target_w, target_h, r_count, c_count, cell_w, cell_h = self._grid_dims
        if cell_w <= 0 or cell_h <= 0:
            return
        c = int(event.x // cell_w)
        r = int(event.y // cell_h)
        if 0 <= r < r_count and 0 <= c < c_count:
            hucre = (r, c)
            if self._surukle_eylem == "temizle":
                self.aktif.discard(hucre)
                self.yasakli.discard(hucre)
            elif self._surukle_eylem == "aktif_yap":
                self.aktif.add(hucre)
                self.yasakli.discard(hucre)
            elif self._surukle_eylem == "yasakli_yap":
                self.yasakli.add(hucre)
                self.aktif.discard(hucre)
            self._hucreleri_yenile()

    def _hucre_tiklandi(self, satir, sutun, tus):
        hucre = (satir, sutun)
        if tus == "sol":
            if hucre in self.aktif:
                self.aktif.discard(hucre)
                self._surukle_eylem = "temizle"
            else:
                self.aktif.add(hucre)
                self.yasakli.discard(hucre)
                self._surukle_eylem = "aktif_yap"
        elif tus == "sag":
            if hucre in self.yasakli:
                self.yasakli.discard(hucre)
                self._surukle_eylem = "temizle"
            else:
                self.yasakli.add(hucre)
                self.aktif.discard(hucre)
                self._surukle_eylem = "yasakli_yap"
        self._hucreleri_yenile()

    def _hucreleri_yenile(self):
        if hasattr(self, "bolge_sayac_lbl") and self.bolge_sayac_lbl.winfo_exists():
            self.bolge_sayac_lbl.configure(
                text=f"🎯 {len(self.aktif)} Ara  |  🚫 {len(self.yasakli)} Yasak"
            )
        self._izgara_ciz()

    def _izgara_boyutunu_guncelle(self):
        try:
            r_count = max(2, min(20, int(self.izgara_satir.get())))
        except Exception:
            r_count = 10
        try:
            c_count = max(2, min(20, int(self.izgara_sutun.get())))
        except Exception:
            c_count = 10
        self.aktif = {(r, c) for r, c in self.aktif if r < r_count and c < c_count}
        self.yasakli = {(r, c) for r, c in self.yasakli if r < r_count and c < c_count}
        self._hucreleri_yenile()

    def _desen(self, aktif, yasakli=()):
        self.aktif, self.yasakli = set(aktif), set(yasakli)
        self._hucreleri_yenile()

    def _desen_dort_kose(self):
        try:
            r = max(2, min(20, int(self.izgara_satir.get())))
        except Exception:
            r = 10
        try:
            c = max(2, min(20, int(self.izgara_sutun.get())))
        except Exception:
            c = 10
        self._desen({(0, 0), (0, c - 1), (r - 1, 0), (r - 1, c - 1)})

    def _koseler(self):
        self._desen_dort_kose()

    def _kenarlar(self):
        try:
            r = max(2, min(20, int(self.izgara_satir.get())))
            c = max(2, min(20, int(self.izgara_sutun.get())))
        except Exception:
            r = c = 10
        self._desen({(ri, ci) for ri in range(r) for ci in range(c)
                     if ri in (0, r - 1) or ci in (0, c - 1)})

    def _tumunu_sec(self):
        try:
            r = max(2, min(20, int(self.izgara_satir.get())))
            c = max(2, min(20, int(self.izgara_sutun.get())))
        except Exception:
            r = c = 10
        self._desen({(ri, ci) for ri in range(r) for ci in range(c)})

    def _temizle(self):
        self._desen(set())

    def _onceligi_degistir(self):
        yeni = "kirmizi" if self.oncelik.get() == "yesil" else "yesil"
        self.oncelik.set(yeni)
        if yeni == "kirmizi":
            self.oncelik_lbl.configure(
                text="1. KIRMIZI  ➔  2. YEŞİL",
                bg="#2a0812", fg=COLOR_YASAKLI, highlightbackground=COLOR_YASAKLI,
            )
        else:
            self.oncelik_lbl.configure(
                text="1. YEŞİL  ➔  2. KIRMIZI",
                bg="#082b1c", fg=COLOR_AKTIF, highlightbackground=COLOR_AKTIF,
            )

    def _kaynak_sec(self):
        tip = self.kaynak_tipi.get()
        if tip == "video":
            yol = filedialog.askopenfilename(
                parent=self.pencere,
                title="Kaynak Video Dosyası Seçin",
                filetypes=[
                    ("Video Dosyaları", "*.mp4 *.avi *.mov *.mkv *.webm *.flv *.ts"),
                    ("Tüm Dosyalar", "*.*"),
                ],
            )
            if yol:
                self.kaynak.set(yol)
                p = Path(yol)
                boyut_mb = p.stat().st_size / (1024 * 1024)
                if hasattr(self, "kaynak_detay_lbl"):
                    self.kaynak_detay_lbl.grid()
                    self.kaynak_detay_lbl.configure(text=f"🎥 {p.name} ({boyut_mb:.1f} MB)", fg=FG_VURGU)
                if hasattr(self, "kaynak_kart"):
                    self.kaynak_kart.configure(highlightbackground=BORDER_ACTIVE)
                if hasattr(self, "kaynak_btn"):
                    self.kaynak_btn.configure(text="🔄 Değiştir")
                self._ornek_gorsel_yukle_ve_guncelle(yol, is_video=True)
        else:
            yol = filedialog.askdirectory(parent=self.pencere, title="Kaynak Resim Klasörünü Seçin")
            if yol:
                self.kaynak.set(yol)
                p = Path(yol)
                try:
                    img_uzantilar = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
                    gorseller = [f for f in p.glob("*") if f.suffix.lower() in img_uzantilar]
                    toplam_resim = len(gorseller)
                    if hasattr(self, "kaynak_detay_lbl"):
                        self.kaynak_detay_lbl.grid()
                        self.kaynak_detay_lbl.configure(text=f"{toplam_resim} görsel bulundu ({p.name})", fg=FG_VURGU)
                    if gorseller:
                        self._ornek_gorsel_yukle_ve_guncelle(str(gorseller[0]), is_video=False)
                    else:
                        self._ornek_resim_pil = None
                        self._onizleme_boyutlandir_ve_ciz()
                except Exception:
                    if hasattr(self, "kaynak_detay_lbl"):
                        self.kaynak_detay_lbl.grid()
                        self.kaynak_detay_lbl.configure(text=p.name, fg=FG_VURGU)
                if hasattr(self, "kaynak_kart"):
                    self.kaynak_kart.configure(highlightbackground=BORDER_ACTIVE)
                if hasattr(self, "kaynak_btn"):
                    self.kaynak_btn.configure(text="📂 Değiştir")

    def _model_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere, title="YOLO Modeli Seçin",
            filetypes=[("YOLO Modeli", "*.pt")],
        )
        if yol:
            self._model_belirle(yol)

    def _model_belirle(self, yol):
        self.model.set(yol)
        self._son_modeli_kaydet(yol)
        p = Path(yol)
        boyut_mb = p.stat().st_size / (1024 * 1024)
        self.model_baslik_lbl.configure(text=f"🧠  {p.name}", fg=FG_METIN)
        self.model_detay_lbl.grid()
        self.model_detay_lbl.configure(text=f"{boyut_mb:.1f} MB  ·  YOLO Ağırlık Dosyası", fg=FG_VURGU)
        self.model_kart.configure(highlightbackground=BORDER_ACTIVE)
        self.model_btn.configure(text="🔄 Değiştir")

    def _cikis_sec(self):
        yol = filedialog.askdirectory(parent=self.pencere, title="Çıkış Klasörünü Seçin")
        if yol:
            self.cikis.set(yol)
            if hasattr(self, "cikis_kart"):
                self.cikis_kart.configure(highlightbackground=BORDER_ACTIVE)
            if hasattr(self, "cikis_btn"):
                self.cikis_btn.configure(text="📂 Değiştir")

    def _baslat(self):
        tip = self.kaynak_tipi.get()
        if tip == "video":
            if not Path(self.kaynak.get()).is_file():
                messagebox.showerror("Hata", "Lütfen geçerli bir kaynak video dosyası seçin.", parent=self.pencere)
                return
        else:
            if not Path(self.kaynak.get()).is_dir():
                messagebox.showerror("Hata", "Lütfen geçerli bir kaynak görsel klasörü seçin.", parent=self.pencere)
                return
        if not Path(self.model.get()).is_file():
            messagebox.showerror("Hata", "Lütfen geçerli bir YOLO modeli (.pt) seçin.", parent=self.pencere)
            return
        if not self.cikis.get().strip():
            messagebox.showerror("Hata", "Lütfen geçerli bir hedef çıkış klasörü seçin.", parent=self.pencere)
            return
        if self.min_guven.get() >= self.max_guven.get():
            messagebox.showerror("Hata", "Minimum güven eşiği maksimumdan küçük olmalıdır.", parent=self.pencere)
            return
        if not self.aktif and not self.kutusuz.get():
            messagebox.showerror("Hata", "En az bir aranacak (yeşil) bölge seçmelisiniz.", parent=self.pencere)
            return

        if tip != "video":
            try:
                kaynak_images = Path(klasor_dogrula(self.kaynak.get())).resolve()
                cikis_ana = (Path(self.cikis.get()) / "cikis").resolve()
                if kaynak_images == cikis_ana:
                    messagebox.showerror("Hata", "Kaynak ve çıkış klasörü aynı olamaz.", parent=self.pencere)
                    return
            except ValueError as hata:
                messagebox.showerror("Hata", str(hata), parent=self.pencere)
                return

        ayarlar = MadenciAyarlari(
            min_guven=self.min_guven.get(),
            max_guven=self.max_guven.get(),
            imgsz=self.imgsz.get(),
            kutusuz_goster=self.kutusuz.get(),
            kayit_modu=self.kayit_modu.get(),
            etiket_modu=self.etiket_modu.get(),
            aktif_bolgeler=frozenset(self.aktif),
            yasakli_bolgeler=frozenset(self.yasakli),
            oncelik=self.oncelik.get(),
            izgara_satir=int(self.izgara_satir.get()),
            izgara_sutun=int(self.izgara_sutun.get()),
        )
        kaynak, model, cikis = self.kaynak.get(), self.model.get(), self.cikis.get()
        self.baslat_btn.configure(text="⏳  Madenci Çalışıyor (Arka Planda)...", state="disabled")
        gunluk_yaz(self.parent, "[BÖLGESEL MADENCİ] İşlem arka planda başlatıldı...")

        def gorev():
            try:
                bolgesel_madenciyi_calistir(kaynak, model, cikis, ayarlar, self.parent)
            finally:
                def _bitti():
                    if hasattr(self, "baslat_btn") and self.pencere.winfo_exists():
                        self.baslat_btn.configure(text="⛏️  Bölgesel Madenciyi Başlat", state="normal")
                try: self.pencere.after(0, _bitti)
                except Exception: pass

        arkaplanda_baslat(
            gorev,
            parent=self.parent,
            hata_mesaji="[HATA] Bölgesel madenci çöktü: {e}",
        )


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    BolgeselMadenciPaneli(parent)
    return True


