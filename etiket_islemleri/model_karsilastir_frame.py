"""İki YOLO modelini görüntü klasöründe yan yana karşılaştırma ekranı."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from arayuz.embedded import create_tk_panel
from arayuz.tema import get_module_theme
from etiket_islemleri.model_karsilastir_frame_motor import frame_modellerini_karsilastir
from ortak.arkaplan import arkaplanda_baslat
from ortak.arayuz import pencereyi_ortala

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


class ModelKarsilastirFramePaneli:
    def __init__(self, parent):
        self.parent = parent
        self.pencere = create_tk_panel(parent)
        self.pencere.title("Model Karşılaştır (Frame)")
        self.pencere.geometry("960x650")
        self.pencere.configure(bg=BG_PANEL)
        pencereyi_ortala(self.pencere, parent)

        # Değişkenler
        self.model1 = tk.StringVar()
        self.model2 = tk.StringVar()
        self.m1_ad = tk.StringVar(value="Model 1")
        self.m2_ad = tk.StringVar(value="Model 2")

        self.resimler = tk.StringVar()

        self.guven = tk.DoubleVar(value=0.25)
        self.resim_sayisi_etiket = None

        self._kur()

    def _kur(self):
        govde = tk.Frame(self.pencere, bg=BG_PANEL, padx=20, pady=16)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)

        # =========================================================================
        # KART 1: MODEL 1 & MODEL 2 (YAN YANA 2 SÜTUN)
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

        # MODEL 1 (Sol) - Mor Tema
        sol_kutu = tk.Frame(kart1, bg="#190d2e", padx=12, pady=10, bd=1, relief="flat", highlightthickness=1, highlightbackground="#6b21a8")
        sol_kutu.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        sol_kutu.columnconfigure(1, weight=1)

        baslik_1 = tk.Frame(sol_kutu, bg="#190d2e")
        baslik_1.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tk.Label(baslik_1, text="●  1. Model (Model A)", bg="#190d2e", fg="#c084fc", font=("Segoe UI", 9, "bold")).pack(side="left")

        tk.Label(sol_kutu, text="Dosya (.pt):", bg="#190d2e", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", pady=3)
        tk.Entry(
            sol_kutu, textvariable=self.model1, bg=BG_ENTRY, fg="white", insertbackground="#c084fc",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#6b21a8",
        ).grid(row=1, column=1, sticky="ew", ipady=4, padx=6, pady=3)
        tk.Button(
            sol_kutu, text="Seç", command=self._model1_sec, bg="#7c3aed", activebackground="#9333ea",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=2,
        ).grid(row=1, column=2, pady=3)

        tk.Label(sol_kutu, text="Görünür Ad:", bg="#190d2e", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=2, column=0, sticky="w", pady=3)
        tk.Entry(
            sol_kutu, textvariable=self.m1_ad, bg=BG_ENTRY, fg="white", insertbackground="#c084fc",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#6b21a8",
        ).grid(row=2, column=1, columnspan=2, sticky="ew", ipady=4, padx=(6, 0), pady=3)

        # MODEL 2 (Sağ) - Kapalı Mora Yakın Pembe Tema
        sag_kutu = tk.Frame(kart1, bg="#240a20", padx=12, pady=10, bd=1, relief="flat", highlightthickness=1, highlightbackground="#86198f")
        sag_kutu.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        sag_kutu.columnconfigure(1, weight=1)

        baslik_2 = tk.Frame(sag_kutu, bg="#240a20")
        baslik_2.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        tk.Label(baslik_2, text="●  2. Model (Model B)", bg="#240a20", fg="#f472b6", font=("Segoe UI", 9, "bold")).pack(side="left")

        tk.Label(sag_kutu, text="Dosya (.pt):", bg="#240a20", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", pady=3)
        tk.Entry(
            sag_kutu, textvariable=self.model2, bg=BG_ENTRY, fg="white", insertbackground="#f472b6",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#86198f",
        ).grid(row=1, column=1, sticky="ew", ipady=4, padx=6, pady=3)
        tk.Button(
            sag_kutu, text="Seç", command=self._model2_sec, bg="#9d174d", activebackground="#be185d",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=2,
        ).grid(row=1, column=2, pady=3)

        tk.Label(sag_kutu, text="Görünür Ad:", bg="#240a20", fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=2, column=0, sticky="w", pady=3)
        tk.Entry(
            sag_kutu, textvariable=self.m2_ad, bg=BG_ENTRY, fg="white", insertbackground="#f472b6",
            relief="flat", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#86198f",
        ).grid(row=2, column=1, columnspan=2, sticky="ew", ipady=4, padx=(6, 0), pady=3)

        # =========================================================================
        # KART 2: GÖRÜNTÜ KLASÖRÜ
        # =========================================================================
        kart2 = tk.Frame(
            govde, bg=BG_KART, padx=12, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1e2c3a",
        )
        kart2.pack(fill="x", pady=(0, 10))
        kart2.columnconfigure(1, weight=1)

        k2_baslik = tk.Frame(kart2, bg=BG_KART)
        k2_baslik.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        tk.Label(
            k2_baslik, text="📁  2. Görseller Klasörü",
            bg=BG_KART, fg=FG_VURGU, font=("Segoe UI", 9, "bold")
        ).pack(side="left")

        tk.Label(kart2, text="Kaynak:", bg=BG_KART, fg=FG_METIN, font=("Segoe UI", 8, "bold")).grid(row=1, column=0, sticky="w", padx=(0, 6))
        self.entry_resimler = tk.Entry(
            kart2, textvariable=self.resimler, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9), bd=0, highlightthickness=1, highlightbackground="#132c42",
        )
        self.entry_resimler.grid(row=1, column=1, sticky="ew", ipady=4, padx=(0, 6))
        tk.Button(
            kart2, text="📂 Seç", command=self._resim_sec, bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER,
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=10, pady=3,
        ).grid(row=1, column=2)

        # =========================================================================
        # KART 3: GÜVEN EŞİĞİ VE HASSASİYET
        # =========================================================================
        kart3 = tk.LabelFrame(
            govde,
            text=" 3. Tespit Güven Eşiği ",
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
        kart3.pack(fill="x", pady=(0, 12))
        kart3.columnconfigure(1, weight=1)

        # Güven Eşiği (Conf)
        guven_ust_bar = tk.Frame(kart3, bg=BG_KART)
        guven_ust_bar.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(4, 2))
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
            kart3, from_=0.05, to=0.95, resolution=0.01, orient="horizontal",
            variable=self.guven, bg=BG_KART, fg=FG_VURGU, troughcolor=BG_ENTRY,
            activebackground=FG_VURGU, highlightthickness=0, bd=0, showvalue=0,
            command=self._guven_guncelle,
        )
        self.guven_slider.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(2, 6))

        # =========================================================================
        # BİLGİ & KISAYOL ŞERİDİ
        # =========================================================================
        bilgi_bar = tk.Frame(govde, bg="#1d162b", padx=12, pady=8, bd=1, relief="flat")
        bilgi_bar.pack(fill="x", pady=(0, 12))

        tk.Label(
            bilgi_bar,
            text="🖼️ İNCELEME KONTROLLERİ:   [→] Sonraki Kare   |   [←] Önceki Kare   |   [ESC] Çıkış",
            bg="#1d162b", fg="#E879F9", font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        # =========================================================================
        # AKSİYON BUTONU
        # =========================================================================
        self.baslat_btn = tk.Button(
            govde,
            text="🖼️  Frame Karşılaştırmasını Başlat",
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

    def _guven_ayarla(self, g):
        self.guven.set(g)
        self._guven_guncelle(g)

    def _model1_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere, title="1. Modeli Seçin (.pt)",
            filetypes=[("YOLO Modeli", "*.pt")],
        )
        if yol:
            self.model1.set(yol)
            if self.m1_ad.get() in ("Model 1", ""):
                self.m1_ad.set(Path(yol).stem)

    def _model2_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.pencere, title="2. Modeli Seçin (.pt)",
            filetypes=[("YOLO Modeli", "*.pt")],
        )
        if yol:
            self.model2.set(yol)
            if self.m2_ad.get() in ("Model 2", ""):
                self.m2_ad.set(Path(yol).stem)

    def _resim_sec(self):
        yol = filedialog.askdirectory(parent=self.pencere, title="Resim Klasörünü Seçin")
        if yol:
            self.resimler.set(yol)

    def _baslat(self):
        if not Path(self.model1.get()).is_file() or not Path(self.model2.get()).is_file():
            messagebox.showerror("Hata", "Lütfen iki geçerli YOLO modeli (.pt) seçin.", parent=self.pencere)
            return
        if not Path(self.resimler.get()).is_dir():
            messagebox.showerror("Hata", "Lütfen geçerli bir resim klasörü belirleyin.", parent=self.pencere)
            return

        m1_yol = self.model1.get()
        m2_yol = self.model2.get()
        resim_yol = self.resimler.get()
        guven = float(self.guven.get())
        m1_ad = self.m1_ad.get().strip() or Path(m1_yol).stem
        m2_ad = self.m2_ad.get().strip() or Path(m2_yol).stem

        self.pencere.destroy()
        arkaplanda_baslat(
            lambda: frame_modellerini_karsilastir(
                m1_yol, m2_yol, resim_yol, guven,
                parent=self.parent, m1_adi=m1_ad, m2_adi=m2_ad,
            ),
            parent=self.parent,
            hata_mesaji="[HATA] Frame karşılaştırması çöktü: {e}",
        )


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    ModelKarsilastirFramePaneli(parent)
    return True


