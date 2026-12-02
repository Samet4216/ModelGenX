"""İki YOLO modelini video üzerinde yan yana karşılaştırma ekranı."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from arayuz.embedded import create_tk_panel
from arayuz.tema import get_module_theme
from etiket_islemleri.model_karsilastir_video_motor import modelleri_videoda_karsilastir
from ortak.arkaplan import arkaplanda_baslat
from ortak.arayuz import pencereyi_ortala
from ortak.log import gunluk_yaz

TEMA = get_module_theme("purple")
BG_PANEL = "#101d2c"
BG_KART = "#0c1724"
BG_ENTRY = "#21364a"
BG_BTN_SEC = TEMA["btn"]
BG_BTN_SEC_HOVER = TEMA["btn_hover"]
BG_BASLAT = TEMA["btn_action"]
BG_BASLAT_AKTIF = TEMA["btn_action_hover"]
FG_VURGU = TEMA["accent"]
FG_METIN = "#e8f1f8"
FG_ALT = "#8faabd"


def karsilastir_modeller(
    video_path, sol_model_path, sag_model_path, sol_model_adi, sag_model_adi,
    conf_threshold=0.35, frame_boyutu=(640, 640), parent=None,
):
    """Programatik veya harici çağrılar için geriye dönük uyumlu fonksiyon."""
    try:
        modelleri_videoda_karsilastir(
            video_path, sol_model_path, sag_model_path,
            sol_model_adi, sag_model_adi, conf_threshold, frame_boyutu, parent,
        )
        return True
    except Exception as hata:
        gunluk_yaz(parent, f"[HATA] Model karşılaştırması başarısız: {hata}")
        return False


class ModelKarsilastirVideoPaneli:
    def __init__(self, parent):
        self.parent = parent
        self.pencere = create_tk_panel(parent)
        self.pencere.title("Model Karşılaştır (Video)")
        self.pencere.geometry("960x650")
        self.pencere.configure(bg=BG_PANEL)
        pencereyi_ortala(self.pencere, parent)

        # Değişkenler
        self.sol_model = tk.StringVar()
        self.sag_model = tk.StringVar()
        self.sol_ad = tk.StringVar(value="Model A")
        self.sag_ad = tk.StringVar(value="Model B")

        self.video = tk.StringVar()
        self.guven = tk.DoubleVar(value=0.35)

        self._kur()

    def _kur(self):
        govde = tk.Frame(self.pencere, bg=BG_PANEL, padx=20, pady=16)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)

        # =========================================================================
        # KART 1: MODEL A & MODEL B (YAN YANA 2 SÜTUN)
        # =========================================================================
        kart1 = tk.LabelFrame(
            govde,
            text=" 1. Karşılaştırılacak YOLO Modelleri ",
            bg=BG_KART,
            fg=FG_VURGU,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=12,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#1e2c3a",
        )
        kart1.pack(fill="x", pady=(0, 12))
        kart1.columnconfigure(0, weight=1)
        kart1.columnconfigure(1, weight=1)

        # SOL MODEL (Model A) - Mor Tema
        sol_kutu = tk.Frame(kart1, bg="#190d2e", padx=12, pady=10, bd=1, relief="flat", highlightthickness=1, highlightbackground="#6b21a8")
        sol_kutu.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        sol_kutu.columnconfigure(1, weight=1)

        baslik_a = tk.Frame(sol_kutu, bg="#190d2e")
        baslik_a.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tk.Label(baslik_a, text="●  Sol Model (Model A)", bg="#190d2e", fg="#c084fc", font=("Segoe UI", 9, "bold")).pack(side="left")

        tk.Label(sol_kutu, text="Dosya (.pt):", bg="#190d2e", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", pady=3)
        tk.Entry(
            sol_kutu, textvariable=self.sol_model, bg=BG_ENTRY, fg="white", insertbackground="#c084fc",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#6b21a8",
        ).grid(row=1, column=1, sticky="ew", ipady=4, padx=6, pady=3)
        tk.Button(
            sol_kutu, text="Seç", command=self._sol_model_sec, bg="#7c3aed", activebackground="#9333ea",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=2,
        ).grid(row=1, column=2, pady=3)

        tk.Label(sol_kutu, text="Görünür Ad:", bg="#190d2e", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=2, column=0, sticky="w", pady=3)
        tk.Entry(
            sol_kutu, textvariable=self.sol_ad, bg=BG_ENTRY, fg="white", insertbackground="#c084fc",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#6b21a8",
        ).grid(row=2, column=1, columnspan=2, sticky="ew", ipady=4, padx=(6, 0), pady=3)

        # SAĞ MODEL (Model B) - Kapalı Mora Yakın Pembe Tema
        sag_kutu = tk.Frame(kart1, bg="#240a20", padx=12, pady=10, bd=1, relief="flat", highlightthickness=1, highlightbackground="#86198f")
        sag_kutu.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        sag_kutu.columnconfigure(1, weight=1)

        baslik_b = tk.Frame(sag_kutu, bg="#240a20")
        baslik_b.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tk.Label(baslik_b, text="●  Sağ Model (Model B)", bg="#240a20", fg="#f472b6", font=("Segoe UI", 9, "bold")).pack(side="left")

        tk.Label(sag_kutu, text="Dosya (.pt):", bg="#240a20", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", pady=3)
        tk.Entry(
            sag_kutu, textvariable=self.sag_model, bg=BG_ENTRY, fg="white", insertbackground="#f472b6",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#86198f",
        ).grid(row=1, column=1, sticky="ew", ipady=4, padx=6, pady=3)
        tk.Button(
            sag_kutu, text="Seç", command=self._sag_model_sec, bg="#9d174d", activebackground="#be185d",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=2,
        ).grid(row=1, column=2, pady=3)

        tk.Label(sag_kutu, text="Görünür Ad:", bg="#240a20", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=2, column=0, sticky="w", pady=3)
        tk.Entry(
            sag_kutu, textvariable=self.sag_ad, bg=BG_ENTRY, fg="white", insertbackground="#f472b6",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#86198f",
        ).grid(row=2, column=1, columnspan=2, sticky="ew", ipady=4, padx=(6, 0), pady=3)

        # =========================================================================
        # KART 2: VİDEO KAYNAĞI VE PARAMETRELER
        # =========================================================================
        kart2 = tk.LabelFrame(
            govde,
            text=" 2. Test Videosu & Çözünürlük ",
            bg=BG_KART,
            fg=FG_VURGU,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=12,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#1e2c3a",
        )
        kart2.pack(fill="x", pady=(0, 12))
        kart2.columnconfigure(1, weight=1)

        # Video Satırı
        tk.Label(kart2, text="Test Videosu:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")).grid(
            row=0, column=0, sticky="w", pady=6, padx=(0, 10)
        )
        tk.Entry(
            kart2, textvariable=self.video, bg=BG_ENTRY, fg="white", insertbackground="white",
            relief="flat", font=("Segoe UI", 9), bd=0, highlightthickness=0,
        ).grid(row=0, column=1, sticky="ew", ipady=5, padx=(0, 8), pady=6)
        tk.Button(
            kart2, text="Video Seç", command=self._video_sec, bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER,
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2", bd=0, padx=12, pady=4,
        ).grid(row=0, column=2, pady=6)

        # Güven Eşiği (Conf)
        guven_ust_bar = tk.Frame(kart2, bg=BG_KART)
        guven_ust_bar.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 2))
        guven_ust_bar.columnconfigure(0, weight=1)

        tk.Label(
            guven_ust_bar, text="Güven Eşiği (Conf):", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 9, "bold")
        ).pack(side="left")

        self.guven_kutu = tk.Label(
            guven_ust_bar, text=f"{self.guven.get():.2f}", bg="#240c47", fg="#c084fc",
            font=("Consolas", 10, "bold"), padx=14, pady=2, bd=1, relief="solid", highlightthickness=1, highlightbackground="#7c3aed"
        )
        self.guven_kutu.pack(side="right")
        self.guven_rozet = self.guven_kutu

        self.guven_slider = tk.Scale(
            kart2, from_=0.05, to=0.95, resolution=0.01, orient="horizontal",
            variable=self.guven, bg=BG_KART, fg=FG_VURGU, troughcolor=BG_ENTRY,
            activebackground=FG_VURGU, highlightthickness=0, bd=0, showvalue=0,
            command=self._guven_guncelle,
        )
        self.guven_slider.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(2, 6))

        # =========================================================================
        # BİLGİ & KISAYOL ŞERİDİ
        # =========================================================================
        bilgi_bar = tk.Frame(govde, bg="#1d162b", padx=12, pady=8, bd=1, relief="flat")
        bilgi_bar.pack(fill="x", pady=(0, 12))

        tk.Label(
            bilgi_bar,
            text="⚖️ İKİLİ EKRAN: Sol ve Sağ model aynı video üzerinde yan yana senkron oynatılır.   |   Kapatmak için: [ESC]",
            bg="#1d162b", fg="#E879F9", font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        # =========================================================================
        # AKSİYON BUTONU
        # =========================================================================
        self.baslat_btn = tk.Button(
            govde,
            text="⚖️  Video Karşılaştırmasını Başlat",
            command=self._baslat,
            bg=BG_BASLAT,
            activebackground=BG_BASLAT_AKTIF,
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=20,
            pady=10,
        )
        self.baslat_btn.pack(fill="x")

    def _guven_guncelle(self, val):
        deger = float(val)
        metin = f"{deger:.2f}"
        if hasattr(self, "guven_kutu"):
            self.guven_kutu.config(text=metin)
        elif hasattr(self, "guven_rozet"):
            self.guven_rozet.config(text=metin)

    def _sol_model_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere, title="Sol Model (Model A) Seçin",
            filetypes=[("YOLO Modeli", "*.pt")],
        )
        if yol:
            self.sol_model.set(yol)
            if self.sol_ad.get() in ("Model A", ""):
                self.sol_ad.set(Path(yol).stem)

    def _sag_model_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere, title="Sağ Model (Model B) Seçin",
            filetypes=[("YOLO Modeli", "*.pt")],
        )
        if yol:
            self.sag_model.set(yol)
            if self.sag_ad.get() in ("Model B", ""):
                self.sag_ad.set(Path(yol).stem)

    def _video_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere, title="Test Videosunu Seçin",
            filetypes=[("Video Dosyaları", "*.mp4 *.avi *.mkv *.mov *.webm")],
        )
        if yol:
            self.video.set(yol)

    def _baslat(self):
        if not Path(self.sol_model.get()).is_file():
            messagebox.showerror("Hata", "Lütfen geçerli bir Sol Model (.pt) seçin.", parent=self.pencere)
            return
        if not Path(self.sag_model.get()).is_file():
            messagebox.showerror("Hata", "Lütfen geçerli bir Sağ Model (.pt) seçin.", parent=self.pencere)
            return
        if not Path(self.video.get()).is_file():
            messagebox.showerror("Hata", "Lütfen geçerli bir test videosu seçin.", parent=self.pencere)
            return

        sol_ad = self.sol_ad.get().strip() or Path(self.sol_model.get()).stem
        sag_ad = self.sag_ad.get().strip() or Path(self.sag_model.get()).stem

        boyut = None

        video = self.video.get()
        sol_m = self.sol_model.get()
        sag_m = self.sag_model.get()
        guven = float(self.guven.get())

        self.pencere.destroy()
        arkaplanda_baslat(
            lambda: modelleri_videoda_karsilastir(
                video, sol_m, sag_m, sol_ad, sag_ad,
                guven_esigi=guven, frame_boyutu=boyut, parent=self.parent,
            ),
            parent=self.parent,
            baslangic_mesaji="[BİLGİ] Model karşılaştırması başlıyor...",
            bitis_mesaji="[OK] Model karşılaştırması tamamlandı.",
            hata_mesaji="[HATA] Model karşılaştırması çöktü: {e}",
        )


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    ModelKarsilastirVideoPaneli(parent)
    return True


