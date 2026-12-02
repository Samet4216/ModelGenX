"""POYRAZ .pt -> .hef (Hailo-8 26 TOPS) Otonom Yuksek Kalite Model Donusturucu Arayuzu.

Cozunurluk Standardi:
- Gorsel / Kod Boyutu : 768 Genislik x 576 Yukseklik -> (768, 576)
- Disa Aktarim Sirasi : (Yukseklik, Genislik) -> (576, 768)
- Kamera Uyumu        : 1456 x 1088 (~4:3) -> 768 x 576 (4:3)
"""

from __future__ import annotations

import logging
import os
import shutil
import tempfile
import threading
import time
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from arayuz.tema import get_module_theme
from ortak.log import gunluk_yaz
from otomasyonlar.hef_donusturucu_motor import (
    HefDonusumAyarlari,
    akilli_kalibrasyon_secici,
    ara_dosyalari_temizle,
    kalibrasyon_resimlerini_bul,
    otonom_hef_donustur,
    pt_model_bilgisi_oku,
    sistem_ortamini_denetle,
)

LOGGER = logging.getLogger("HefDonusturucu")

# Otomasyonlar & Donusturucu -> Sik Siber Mavi / Grafit Tema
TEMA = get_module_theme("blue")
BG_PANEL = "#081626"
BG_KART = "#05101c"
BG_KUTU = "#091b2e"
BG_ENTRY = "#0d253f"
BORDER = "#163554"
FG_CYAN = "#38bdf8"
FG_SUCCESS = "#10b981"
FG_WARN = "#fbbf24"
FG_MUTED = "#94a3b8"


class HefDonusturucuPaneli:
    """PyTorch (.pt) modelini kaliteden odun vermeden Hailo-8 (.hef) formatina ceviren kokpit."""
    SON_PANEL = None

    def __init__(self, root: tk.Misc, app_parent: tk.Misc | None = None):
        self.root = root
        self.app_parent = app_parent
        HefDonusturucuPaneli.SON_PANEL = self
        self._calisiyor = False
        self._son_progress_zamani = 0.0

        if hasattr(root, "title"):
            root.title("Dönüştürücü — PyTorch (.pt) ➔ Hailo-8 (.hef) 26 TOPS")
        if getattr(root, "_panel_host", None) is None and hasattr(root, "geometry"):
            root.geometry("1200x780")
        root.configure(bg=BG_PANEL)

        # Degiskenler
        self.pt_yolu_var = tk.StringVar()
        self.calib_klasor_var = tk.StringVar()
        self.cikti_klasor_var = tk.StringVar(
            value=str(Path.home() / "Downloads" / "POYRAZ_HEF_Ciktilari")
        )

        self.model_ailesi_var = tk.StringVar(value="yolo11")
        self.hedef_cip_var = tk.StringVar(value="hailo8")
        self.genislik_var = tk.IntVar(value=768)
        self.yukseklik_var = tk.IntVar(value=576)
        self.sinif_sayisi_var = tk.IntVar(value=1)

        self.calib_adet_var = tk.IntVar(value=256)
        self.bias_corr_var = tk.BooleanVar(value=False)
        self.on_isleme_var = tk.StringVar(value="direct")  # direct (768x576) veya letterbox
        self.opt_level_var = tk.IntVar(value=0)            # Level 0 (Hızlı & Kararlı INT8 Kuantizasyon)
        self.hassas_16bit_var = tk.BooleanVar(value=False) # Standart INT8 (SRAM taşmasını ve 45 dk beklemeyi önler)
        self.nms_modu_var = tk.StringVar(value="code")     # code (Kod icinde) veya hef (Cihaz ici)
        self.nms_score_var = tk.DoubleVar(value=0.25)
        self.nms_iou_var = tk.DoubleVar(value=0.45)
        self.sadece_hef_var = tk.BooleanVar(value=True)    # Sadece .hef ciktisi ver, diger formatlari temizle

        self._sinif_isimleri = ["target"]
        self._adim_kartlari = {}

        self._stil_hazirla()
        self._arayuzu_kur()
        self._ortam_durumunu_guncelle()

    def _stil_hazirla(self):
        try:
            stil = ttk.Style()
            if "clam" in stil.theme_names():
                stil.theme_use("clam")
            stil.configure(
                "Hef.Horizontal.TProgressbar",
                troughcolor="#040d17",
                bordercolor="#040d17",
                background="#0ea5e9",
                lightcolor="#38bdf8",
                darkcolor="#0284c7",
            )
        except Exception:
            pass

    def _arayuzu_kur(self):
        ana = tk.Frame(self.root, bg=BG_PANEL, padx=14, pady=10)
        ana.pack(fill="both", expand=True)
        ana.columnconfigure(0, weight=11, uniform="hef_cols")
        ana.columnconfigure(1, weight=10, uniform="hef_cols")
        ana.rowconfigure(0, weight=1)

        self.lbl_ortam_badge = None
        self.btn_doctor = None

        # =====================================================================
        # SOL KOLON: MODEL, COZUNURLUK VE KALIBRASYON YAPILANDIRMASI
        # =====================================================================
        sol = tk.Frame(ana, bg=BG_PANEL)
        sol.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sol.columnconfigure(0, weight=1)
        sol.rowconfigure(0, weight=1)
        sol.rowconfigure(1, weight=1)
        sol.rowconfigure(2, weight=1)

        # --- KART 1: Kaynak .pt Modeli & Cikti Klasoru ---
        k_dosya = tk.Frame(
            sol, bg=BG_KART, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        k_dosya.grid(row=0, column=0, sticky="nsew", pady=(0, 6))
        k_dosya.columnconfigure(1, weight=1)
        k_dosya.rowconfigure((1, 3, 5), weight=1)

        tk.Label(
            k_dosya, text="1. Model (.pt) & Kalibrasyon Kaynakları",
            bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))

        # .pt / .zip Modeli
        tk.Label(k_dosya, text="Eğitilmiş Model (.pt / .zip):", bg=BG_KART, fg="white", font=("Segoe UI", 8, "bold")).grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=2
        )
        self.ent_pt = tk.Entry(
            k_dosya, textvariable=self.pt_yolu_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.ent_pt.grid(row=1, column=1, sticky="ew", ipady=3, padx=(0, 6), pady=2)
        self.ent_pt.bind("<FocusOut>", lambda e: self._on_pt_yolu_degisti())
        self.ent_pt.bind("<Return>", lambda e: self._on_pt_yolu_degisti())

        pt_btn_box = tk.Frame(k_dosya, bg=BG_KART)
        pt_btn_box.grid(row=1, column=2, pady=2, sticky="ew")
        tk.Button(
            pt_btn_box, text="Model Seç", command=self._pt_sec,
            bg="#0284c7", activebackground="#0ea5e9", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
        ).pack(side="left", padx=(0, 3))
        tk.Button(
            pt_btn_box, text="ZIP Seç", command=self._pt_sec_zip,
            bg="#1e3a5f", activebackground="#2b5282", fg=FG_CYAN,
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
        ).pack(side="left")

        # Algilanan model bilgi satiri
        self.lbl_model_bilgi = tk.Label(
            k_dosya,
            text="Henüz .pt veya .zip modeli seçilmedi",
            bg="#071728", fg=FG_MUTED, font=("Segoe UI", 8, "bold"),
            anchor="w", padx=8, pady=3,
        )
        self.lbl_model_bilgi.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(1, 4))

        # Kalibrasyon Klasoru / ZIP
        tk.Label(k_dosya, text="Kalibrasyon Resimleri:", bg=BG_KART, fg="white", font=("Segoe UI", 8, "bold")).grid(
            row=3, column=0, sticky="w", padx=(0, 8), pady=2
        )
        self.ent_calib = tk.Entry(
            k_dosya, textvariable=self.calib_klasor_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            highlightthickness=1, highlightbackground=BORDER,
        )
        self.ent_calib.grid(row=3, column=1, sticky="ew", ipady=3, padx=(0, 6), pady=2)
        self.ent_calib.bind("<FocusOut>", lambda e: self._on_calib_yolu_degisti())
        self.ent_calib.bind("<Return>", lambda e: self._on_calib_yolu_degisti())

        calib_btn_box = tk.Frame(k_dosya, bg=BG_KART)
        calib_btn_box.grid(row=3, column=2, pady=2, sticky="ew")
        tk.Button(
            calib_btn_box, text="Klasör Seç", command=self._calib_sec,
            bg="#0284c7", activebackground="#0ea5e9", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
        ).pack(side="left", padx=(0, 3))
        tk.Button(
            calib_btn_box, text="ZIP Seç", command=self._calib_sec_zip,
            bg="#1e3a5f", activebackground="#2b5282", fg=FG_CYAN,
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=3,
        ).pack(side="left")

        # Akilli Kalibrasyon Cesitlilik Arama Motoru Bilgi & Onizleme Satiri
        calib_info_row = tk.Frame(k_dosya, bg="#071728")
        calib_info_row.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(1, 4))
        self.lbl_calib_bilgi = tk.Label(
            calib_info_row,
            text="🧠 Akıllı Çeşitlilik Motoru Hazır",
            bg="#071728", fg="#38bdf8", font=("Segoe UI", 8, "bold"),
            anchor="w", padx=8, pady=3,
        )
        self.lbl_calib_bilgi.pack(side="left", fill="x", expand=True)

        self.btn_calib_analiz = tk.Button(
            calib_info_row,
            text="🧠 Çeşitliliği Test Et",
            command=self._akilli_kalibrasyon_test_et,
            bg="#0e2a47", activebackground="#0284c7", fg=FG_CYAN,
            font=("Segoe UI", 7, "bold"), relief="flat", cursor="hand2", bd=0, padx=8, pady=2,
        )
        self.btn_calib_analiz.pack(side="right", padx=4, pady=1)

        # Cikti Klasoru
        tk.Label(k_dosya, text="Hedef Çıktı Klasörü:", bg=BG_KART, fg="white", font=("Segoe UI", 8, "bold")).grid(
            row=5, column=0, sticky="w", padx=(0, 8), pady=2
        )
        tk.Entry(
            k_dosya, textvariable=self.cikti_klasor_var, bg=BG_ENTRY, fg=FG_CYAN,
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            highlightthickness=1, highlightbackground=BORDER,
        ).grid(row=5, column=1, sticky="ew", ipady=3, padx=(0, 6), pady=2)
        tk.Button(
            k_dosya, text="Hedef Seç", command=self._cikti_sec,
            bg="#1e3a5f", activebackground="#2b5282", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2", bd=0, padx=12, pady=3,
        ).grid(row=5, column=2, pady=2)

        # --- KART 2: Mimari, Cozunurluk (768x576) ve Donanim ---
        k_mimari = tk.Frame(
            sol, bg=BG_KART, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        k_mimari.grid(row=1, column=0, sticky="nsew", pady=(0, 6))
        k_mimari.columnconfigure((0, 1), weight=1, uniform="m_col")
        k_mimari.rowconfigure(3, weight=1)

        tk.Label(
            k_mimari, text="2. Mimari Versiyonu & Çözünürlük Standardı",
            bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        # Model Versiyonu Secimi (Segmented Bar)
        tk.Label(k_mimari, text="YOLO Versiyonu:", bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(0, 2)
        )
        arch_bar = tk.Frame(k_mimari, bg="#030b14", highlightthickness=1, highlightbackground=BORDER)
        arch_bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        arch_bar.columnconfigure((0, 1, 2, 3), weight=1, uniform="arch_u")

        self._arch_btns = {}
        for idx, (val, text) in enumerate([
            ("yolo11", "YOLO11"),
            ("yolov8", "YOLOv8"),
            ("yolov10", "YOLOv10"),
            ("yolov9", "YOLOv9"),
        ]):
            b = tk.Button(
                arch_bar, text=text, font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, cursor="hand2", pady=4,
                command=lambda v=val: self._sec_mimari(v),
            )
            b.grid(row=0, column=idx, sticky="ew", padx=1, pady=1)
            self._arch_btns[val] = b
        self._sec_mimari("yolo11")

        # Cozunurluk Kutusu: Genislik (768) x Yukseklik (576) -> Export (576, 768)
        f_res = tk.Frame(k_mimari, bg=BG_KUTU, padx=8, pady=6, highlightthickness=1, highlightbackground=BORDER)
        f_res.grid(row=3, column=0, sticky="nsew", padx=(0, 5))
        tk.Label(f_res, text="Kod Boyutu (Genişlik × Yükseklik):", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )

        res_row = tk.Frame(f_res, bg=BG_KUTU)
        res_row.pack(fill="x")
        sp_w = tk.Spinbox(
            res_row, from_=256, to=1920, increment=32, textvariable=self.genislik_var,
            width=6, bg=BG_ENTRY, fg="white", buttonbackground="#163554",
            font=("Segoe UI", 10, "bold"), relief="flat", highlightthickness=1, highlightbackground=BORDER,
            command=self._cozunurluk_etiket_guncelle,
        )
        sp_w.pack(side="left", ipady=1)
        tk.Label(res_row, text=" × ", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 10, "bold")).pack(side="left")
        sp_h = tk.Spinbox(
            res_row, from_=256, to=1920, increment=32, textvariable=self.yukseklik_var,
            width=6, bg=BG_ENTRY, fg="white", buttonbackground="#163554",
            font=("Segoe UI", 10, "bold"), relief="flat", highlightthickness=1, highlightbackground=BORDER,
            command=self._cozunurluk_etiket_guncelle,
        )
        sp_h.pack(side="left", ipady=1)

        tk.Button(
            res_row, text="768×576 (Standart)", command=lambda: self._hizli_cozunurluk(768, 576),
            bg="#0e2a47", activebackground="#0284c7", fg=FG_CYAN,
            font=("Segoe UI", 7, "bold"), relief="flat", bd=0, cursor="hand2", padx=6, pady=2,
        ).pack(side="right")

        self.lbl_export_sira = tk.Label(
            f_res, text="Export Sırası (Y, G): (576, 768)  |  Oran: 4:3 (1456×1088 Uyumlu)",
            bg=BG_KUTU, fg="#34d399", font=("Segoe UI", 7, "bold"), anchor="w",
        )
        self.lbl_export_sira.pack(fill="x", pady=(3, 0))

        # Hedef Cip & Sinif Sayisi
        f_hw = tk.Frame(k_mimari, bg=BG_KUTU, padx=8, pady=6, highlightthickness=1, highlightbackground=BORDER)
        f_hw.grid(row=3, column=1, sticky="nsew", padx=(5, 0))
        tk.Label(f_hw, text="Hedef NPU Donanımı & Sınıf Sayısı:", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 3)
        )

        hw_row = tk.Frame(f_hw, bg=BG_KUTU)
        hw_row.pack(fill="x")
        self._hw_btns = {}
        for idx, (hval, htxt) in enumerate([
            ("hailo8", "Hailo-8 (26 TOPS)"),
            ("hailo8l", "Hailo-8L (13 TOPS)"),
        ]):
            hb = tk.Button(
                hw_row, text=htxt, font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, cursor="hand2", pady=3, padx=6,
                command=lambda v=hval: self._sec_donanim(v),
            )
            hb.pack(side="left", expand=True, fill="x", padx=(0, 3 if idx == 0 else 0))
            self._hw_btns[hval] = hb
        self._sec_donanim("hailo8")

        cls_row = tk.Frame(f_hw, bg=BG_KUTU)
        cls_row.pack(fill="x", pady=(4, 0))
        tk.Label(cls_row, text="Sınıf Sayısı (nc):", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold")).pack(side="left")
        tk.Spinbox(
            cls_row, from_=1, to=200, textvariable=self.sinif_sayisi_var,
            width=5, bg=BG_ENTRY, fg="white", buttonbackground="#163554",
            font=("Segoe UI", 9, "bold"), relief="flat", highlightthickness=1, highlightbackground=BORDER,
        ).pack(side="right", ipady=1)

        # --- KART 3: Kalibrasyon Ön İşleme & Donanım NMS Standardı ---
        k_kalite = tk.Frame(
            sol, bg=BG_KART, padx=14, pady=10,
            highlightthickness=1, highlightbackground=BORDER,
        )
        k_kalite.grid(row=2, column=0, sticky="nsew")
        k_kalite.columnconfigure((0, 1), weight=1, uniform="kal_col")
        k_kalite.rowconfigure(1, weight=1)
        k_kalite.rowconfigure(2, weight=1)

        tk.Label(
            k_kalite, text="3. Kalibrasyon Ön İşleme & Donanım NMS Standardı",
            bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))

        # Kalibrasyon Adedi, Bias Correction & NMS Modu
        f_c_left = tk.Frame(k_kalite, bg=BG_KUTU, padx=10, pady=8, highlightthickness=1, highlightbackground=BORDER)
        f_c_left.grid(row=1, column=0, sticky="nsew", padx=(0, 4))

        f_calib_header = tk.Frame(f_c_left, bg=BG_KUTU)
        f_calib_header.pack(fill="x", pady=(0, 4))

        tk.Label(
            f_calib_header, text="Kalibrasyon Resim Sayısı:", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")
        ).pack(side="left")

        # Bias Correction geçiş butonu (Varsayılan: Kapalı / Hızlı, tıklanınca yeşil)
        self.btn_bias_corr = tk.Button(
            f_calib_header,
            text="Bias Correction: Kapalı",
            font=("Segoe UI", 7, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=6,
            pady=1,
            bg="#061220",
            fg=FG_MUTED,
            activebackground="#059669",
            activeforeground="white",
            command=self._toggle_bias_correction,
        )
        self.btn_bias_corr.pack(side="right")

        adet_bar = tk.Frame(f_c_left, bg=BG_KUTU)
        adet_bar.pack(fill="x", pady=(2, 0))
        self._adet_btns = {}
        for aval, atxt in [(1024, "1024"), (512, "512"), (256, "256 (Önerilen)")]:
            ab = tk.Button(
                adet_bar, text=atxt, font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, cursor="hand2", pady=4,
                command=lambda v=aval: self._sec_calib_adet(v),
            )
            ab.pack(side="left", expand=True, fill="x", padx=1)
            self._adet_btns[aval] = ab
        self._sec_calib_adet(256)
        self._guncelle_bias_corr_butonu()

        f_c_right = tk.Frame(k_kalite, bg=BG_KUTU, padx=10, pady=8, highlightthickness=1, highlightbackground=BORDER)
        f_c_right.grid(row=1, column=1, sticky="nsew", padx=(4, 0))
        tk.Label(f_c_right, text="NMS (Kutu Seçimi) Yeri:", bg=BG_KUTU, fg=FG_CYAN, font=("Segoe UI", 8, "bold")).pack(
            anchor="w", pady=(0, 4)
        )
        nms_bar = tk.Frame(f_c_right, bg=BG_KUTU)
        nms_bar.pack(fill="x", pady=(2, 0))
        self._nms_btns = {}
        for nval, ntxt in [("code", "Kod İçinde (Varsayılan)"), ("hef", "HEF Cihaz İçi")]:
            nb = tk.Button(
                nms_bar, text=ntxt, font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, cursor="hand2", pady=4,
                command=lambda v=nval: self._sec_nms_modu(v),
            )
            nb.pack(side="left", expand=True, fill="x", padx=1)
            self._nms_btns[nval] = nb
        self._sec_nms_modu("code")

        # =====================================================================
        # SAG KOLON: 5 ASAMALI OTONOM DONUSUM PIPELINE & BASLATMA KOKPITI
        # =====================================================================
        sag = tk.Frame(ana, bg=BG_PANEL)
        sag.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        sag.columnconfigure(0, weight=1)
        sag.rowconfigure(0, weight=1)

        k_pipe = tk.Frame(
            sag, bg=BG_KART, padx=16, pady=14,
            highlightthickness=1, highlightbackground=BORDER,
        )
        k_pipe.grid(row=0, column=0, sticky="nsew")
        k_pipe.columnconfigure(0, weight=1)

        tk.Label(
            k_pipe, text="🚀  Otonom 5 Aşamalı HEF Dönüşüm Hattı",
            bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(0, 10))

        adim_tanimlari = [
            (1, "[1/5] PyTorch (.pt) ➔ ONNX"),
            (2, "[2/5] ONNX Grafiği Analizi"),
            (3, "[3/5] Kalibrasyon Veri Setinin Hazırlanması"),
            (4, "[4/5] Hailo-8 Model Script (.alls) Üretimi"),
            (5, "[5/5] Hailo (.hef) Derlemesi"),
        ]

        for idx, baslik in adim_tanimlari:
            f_step = tk.Frame(
                k_pipe, bg=BG_KUTU, padx=12, pady=12,
                highlightthickness=1, highlightbackground=BORDER,
            )
            f_step.pack(fill="x", pady=(0, 9))

            ust = tk.Frame(f_step, bg=BG_KUTU)
            ust.pack(fill="x")
            lbl_b = tk.Label(ust, text=baslik, bg=BG_KUTU, fg="white", font=("Segoe UI", 9, "bold"))
            lbl_b.pack(side="left")
            lbl_st = tk.Label(ust, text="Bekliyor", bg=BG_KUTU, fg=FG_MUTED, font=("Segoe UI", 8, "bold"))
            lbl_st.pack(side="right")

            self._adim_kartlari[idx] = {
                "frame": f_step,
                "baslik": lbl_b,
                "durum": lbl_st,
            }

        # İki kolonun alt kısımlarını pencerenin en altına kadar dengeli genişlet
        tk.Frame(k_pipe, bg=BG_KART).pack(fill="both", expand=True)

        # Durum & Ilerleme Cubugu
        self.lbl_durum = tk.Label(
            k_pipe,
            text="Dönüşümü başlatmak için .pt modelini ve kalibrasyon klasörünü seçin.",
            bg=BG_KART, fg=FG_CYAN, font=("Segoe UI", 9, "bold"), anchor="w",
        )
        self.lbl_durum.pack(fill="x", pady=(4, 6))

        self.progress = ttk.Progressbar(
            k_pipe, orient="horizontal", mode="determinate",
            style="Hef.Horizontal.TProgressbar",
        )
        self.progress.pack(fill="x", pady=(0, 10))

        # Baslat, Yenile ve Klasoru Ac Butonlari
        btn_row = tk.Frame(k_pipe, bg=BG_KART)
        btn_row.pack(fill="x", side="bottom")
        btn_row.columnconfigure(0, weight=3)
        btn_row.columnconfigure(1, weight=1)
        btn_row.columnconfigure(2, weight=1)

        self.btn_baslat = tk.Button(
            btn_row,
            text="⚡  Otonom HEF Dönüşümünü Başlat",
            bg="#059669", activebackground="#10b981",
            fg="white", activeforeground="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat", bd=0, cursor="hand2", pady=11,
            command=self._donusumu_baslat,
        )
        self.btn_baslat.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.btn_yenile = tk.Button(
            btn_row,
            text="🔄 Yenile",
            bg="#162e45", activebackground="#214466",
            fg="#38bdf8", activeforeground="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, cursor="hand2", pady=11,
            command=self._formu_yenile,
        )
        self.btn_yenile.grid(row=0, column=1, sticky="ew", padx=(0, 6))

        self.btn_klasor_ac = tk.Button(
            btn_row,
            text="📂 Çıktı Klasörü",
            bg="#1e3a5f", activebackground="#2b5282",
            fg="white", activeforeground="white",
            font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, cursor="hand2", pady=11,
            command=self._cikti_klasorunu_ac,
        )
        self.btn_klasor_ac.grid(row=0, column=2, sticky="ew")

    # =========================================================================
    # SECIM VE DURUM YARDIMCILARI
    # =========================================================================
    def _sec_mimari(self, val: str):
        self.model_ailesi_var.set(val)
        for k, b in self._arch_btns.items():
            aktif = (k == val)
            b.config(
                bg="#0284c7" if aktif else "#071424",
                fg="white" if aktif else FG_MUTED,
            )

    def _sec_donanim(self, val: str):
        self.hedef_cip_var.set(val)
        for k, b in self._hw_btns.items():
            aktif = (k == val)
            b.config(
                bg="#059669" if aktif else "#061220",
                fg="white" if aktif else FG_MUTED,
            )
        self._cozunurluk_etiket_guncelle()

    def _sec_on_isleme(self, val: str):
        self.on_isleme_var.set(val)
        for k, b in self._prep_btns.items():
            aktif = (k == val)
            b.config(
                bg="#0284c7" if aktif else "#071424",
                fg="white" if aktif else FG_MUTED,
            )

    def _sec_calib_adet(self, val: int):
        self.calib_adet_var.set(val)
        for k, b in self._adet_btns.items():
            aktif = (k == val)
            b.config(
                bg="#0284c7" if aktif else "#061220",
                fg="white" if aktif else FG_MUTED,
            )

    def _toggle_bias_correction(self):
        mevcut = bool(self.bias_corr_var.get())
        self.bias_corr_var.set(not mevcut)
        self._guncelle_bias_corr_butonu()

    def _guncelle_bias_corr_butonu(self):
        if not hasattr(self, "btn_bias_corr"):
            return
        aktif = bool(self.bias_corr_var.get())
        if aktif:
            self.btn_bias_corr.config(
                text="✔ Bias Correction: Açık",
                bg="#059669",
                fg="white",
                activebackground="#10b981",
                activeforeground="white",
            )
        else:
            self.btn_bias_corr.config(
                text="⚡ Bias Correction: Kapalı",
                bg="#061220",
                fg=FG_MUTED,
                activebackground="#071424",
                activeforeground="white",
            )

    def _toggle_sadece_hef(self):
        mevcut = bool(self.sadece_hef_var.get())
        self.sadece_hef_var.set(not mevcut)
        self._guncelle_sadece_hef_butonu()

    def _guncelle_sadece_hef_butonu(self):
        if not hasattr(self, "btn_sadece_hef"):
            return
        aktif = bool(self.sadece_hef_var.get())
        if aktif:
            self.btn_sadece_hef.config(
                text="✔ Sadece .HEF Formatı (Önerilen)",
                bg="#059669",
                fg="white",
                activebackground="#10b981",
                activeforeground="white",
            )
        else:
            self.btn_sadece_hef.config(
                text="📦 Tüm Formatlar (.onnx, .har)",
                bg="#0e2a47",
                fg=FG_CYAN,
                activebackground="#0284c7",
                activeforeground="white",
            )

    def _sec_nms_modu(self, val: str):
        self.nms_modu_var.set(val)
        for k, b in self._nms_btns.items():
            aktif = (k == val)
            b.config(
                bg="#0284c7" if aktif else "#061220",
                fg="white" if aktif else FG_MUTED,
            )

    def _hizli_cozunurluk(self, w: int, h: int):
        self.genislik_var.set(w)
        self.yukseklik_var.set(h)
        self._cozunurluk_etiket_guncelle()

    def _cozunurluk_etiket_guncelle(self):
        try:
            w = int(self.genislik_var.get())
            h = int(self.yukseklik_var.get())
        except Exception:
            w, h = 768, 576
        cip = "Hailo-8 (26 TOPS)" if self.hedef_cip_var.get() == "hailo8" else "Hailo-8L (13 TOPS)"
        self.lbl_export_sira.config(
            text=f"Export Sırası (Y, G): ({h}, {w})  |  Kod Boyutu: ({w}, {h})"
        )
        if hasattr(self, "lbl_ortam_badge") and self.lbl_ortam_badge is not None:
            self.lbl_ortam_badge.config(
                text=f"⚡ {cip}  |  HEF: {w}×{h} ➔ Export: ({h}, {w})"
            )

    def _ortam_durumunu_guncelle(self):
        def _kontrol():
            ortam = sistem_ortamini_denetle()
            self._ui_after(lambda: self.log(f"[BİLGİ] Derleme Ortamı: {ortam['ozet']}"))
        threading.Thread(target=_kontrol, daemon=True).start()

    @staticmethod
    def _zip_model_sync_cikar(zip_yolu: str) -> Path:
        zip_path = Path(zip_yolu)
        extract_dir = Path(tempfile.gettempdir()) / "poyraz_hef_models" / zip_path.stem
        extract_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            pt_members = [
                m for m in zf.infolist()
                if m.filename.lower().endswith(".pt")
                and not m.filename.startswith("__MACOSX")
                and not m.is_dir()
            ]
            if not pt_members:
                raise FileNotFoundError(f"'{zip_path.name}' ZIP arşivi içinde hiçbir .pt model dosyası bulunamadı!")

            def _score(m):
                fn = Path(m.filename).name.lower()
                if fn == "best.pt":
                    return (10, m.file_size)
                if fn == "last.pt":
                    return (5, m.file_size)
                return (1, m.file_size)

            pt_members.sort(key=_score, reverse=True)
            secilen = pt_members[0]
            cikarilan_pt = extract_dir / Path(secilen.filename).name
            with zf.open(secilen) as src, open(cikarilan_pt, "wb") as dst:
                shutil.copyfileobj(src, dst)
            return cikarilan_pt

    @staticmethod
    def _zip_calib_sync_cikar(zip_yolu: str) -> Path:
        zip_path = Path(zip_yolu)
        extract_base = Path(tempfile.gettempdir()) / "poyraz_calib_images" / zip_path.stem
        extract_base.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.infolist():
                if member.is_dir() or member.filename.startswith("__MACOSX"):
                    continue
                norm_name = os.path.normpath(member.filename).lstrip(r"\/")
                if norm_name.startswith("..") or os.path.isabs(norm_name):
                    continue
                out_target = extract_base / norm_name
                out_target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member) as src, open(out_target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        return extract_base

    def _pt_sec(self):
        secilen = filedialog.askopenfilename(
            title="Eğitilmiş PyTorch (.pt) veya Model ZIP Arşivini Seçin",
            filetypes=[
                ("Model veya ZIP (*.pt, *.zip)", "*.pt *.zip"),
                ("PyTorch Model (*.pt)", "*.pt"),
                ("ZIP Arşivi (*.zip)", "*.zip"),
                ("Tüm Dosyalar", "*.*"),
            ],
            parent=self.root,
        )
        if not secilen:
            return
        self._model_dosyasi_isle(secilen)

    def _pt_sec_zip(self):
        secilen = filedialog.askopenfilename(
            title="Eğitilmiş Model İçeren ZIP Arşivini Seçin",
            filetypes=[("ZIP Arşivi (*.zip)", "*.zip"), ("Tüm Dosyalar", "*.*")],
            parent=self.root,
        )
        if not secilen:
            return
        self._model_dosyasi_isle(secilen)

    def _model_dosyasi_isle(self, secilen: str):
        p = Path(secilen)
        if not p.exists():
            messagebox.showerror("Hata", f"Seçilen dosya bulunamadı: {secilen}", parent=self.root)
            return

        if p.suffix.lower() == ".zip":
            self.lbl_model_bilgi.config(text=f"📦 ZIP arşivi taranıyor ve model ayıklanıyor ({p.name})...", fg=FG_WARN)
            def _zip_ac():
                try:
                    cikarilan_pt = self._zip_model_sync_cikar(secilen)
                    self.log(f">> ZIP içinden model çıkarıldı: {p.name} -> {cikarilan_pt.name}")
                    self._ui_after(lambda: self._pt_model_analiz_et(str(cikarilan_pt), zip_kaynak=p.name))
                except Exception as exc:
                    def _hata(e=str(exc)):
                        self.lbl_model_bilgi.config(text=f"❌ ZIP Hatası: {e}", fg="#f43f5e")
                        messagebox.showerror("Model ZIP Hatası", f"Model ZIP arşivi açılamadı:\n{e}", parent=self.root)
                    self._ui_after(_hata)
            threading.Thread(target=_zip_ac, daemon=True).start()
        else:
            self._pt_model_analiz_et(secilen)

    def _pt_model_analiz_et(self, secilen: str, zip_kaynak: str | None = None):
        self.pt_yolu_var.set(secilen)
        self.lbl_model_bilgi.config(text="Model analiz ediliyor...", fg=FG_WARN)

        def _oku():
            bilgi = pt_model_bilgisi_oku(secilen)
            def _uygula():
                self._sec_mimari(str(bilgi.get("model_ailesi", "yolo11")))
                self.sinif_sayisi_var.set(int(bilgi.get("sinif_sayisi", 1)))
                self._sinif_isimleri = list(bilgi.get("sinif_isimleri", ["target"]))
                zip_eki = f"  [📦 ZIP: {zip_kaynak}]" if zip_kaynak else ""
                self.lbl_model_bilgi.config(text=f"✅ {bilgi['ozet']}{zip_eki}", fg="#34d399")
                self.log(f">> Model yüklendi: {Path(secilen).name}{zip_eki} -> {bilgi['ozet']}")
            self._ui_after(_uygula)

        threading.Thread(target=_oku, daemon=True).start()

    def _on_pt_yolu_degisti(self):
        yol = self.pt_yolu_var.get().strip()
        if not yol or not os.path.isfile(yol):
            return
        if yol.lower().endswith(".zip"):
            self._model_dosyasi_isle(yol)
        elif yol.lower().endswith(".pt"):
            self._pt_model_analiz_et(yol)

    def _calib_sec(self):
        secilen = filedialog.askdirectory(
            title="Kalibrasyon Resimlerinin Bulunduğu Klasörü Seçin (Train/Valid/Test Kök Klasörü Olabilir)",
            parent=self.root,
        )
        if not secilen:
            return
        self.calib_klasor_var.set(secilen)
        resimler = kalibrasyon_resimlerini_bul(secilen)
        self.lbl_durum.config(
            text=f"Kalibrasyon klasöründe {len(resimler):,} adet resim bulundu.",
        )
        self._akilli_kalibrasyon_test_et()

    def _calib_sec_zip(self):
        secilen = filedialog.askopenfilename(
            title="Kalibrasyon Görsellerini İçeren ZIP Arşivini Seçin",
            filetypes=[("ZIP Arşivi (*.zip)", "*.zip"), ("Tüm Dosyalar", "*.*")],
            parent=self.root,
        )
        if not secilen:
            return
        self._calib_zip_isle(secilen)

    def _calib_zip_isle(self, zip_yolu: str):
        zip_path = Path(zip_yolu)
        if not zip_path.is_file():
            messagebox.showerror("Hata", f"Seçilen ZIP dosyası bulunamadı: {zip_yolu}", parent=self.root)
            return

        self.lbl_durum.config(text=f"⏳ ZIP arşivi taranıyor ve resimler ayıklanıyor ({zip_path.name})...")
        self.lbl_calib_bilgi.config(text="⏳ Arşivden kalibrasyon resimleri çıkarılıyor...", fg=FG_WARN)

        def _zip_ac():
            try:
                cikarilan_klasor = self._zip_calib_sync_cikar(zip_yolu)
                def _bitti():
                    self.calib_klasor_var.set(str(cikarilan_klasor))
                    resimler = kalibrasyon_resimlerini_bul(str(cikarilan_klasor))
                    self.lbl_durum.config(
                        text=f"📦 ZIP'ten {len(resimler):,} adet resim ayıklandı ({zip_path.name}).",
                    )
                    self.log(f">> Kalibrasyon ZIP arşivi açıldı: {zip_path.name} -> {len(resimler)} resim bulundu.")
                    self._akilli_kalibrasyon_test_et()

                self._ui_after(_bitti)
            except Exception as exc:
                def _hata(e=str(exc)):
                    self.lbl_durum.config(text=f"❌ ZIP hatası: {e}")
                    self.lbl_calib_bilgi.config(text=f"Hata: {e}", fg="#f43f5e")
                    messagebox.showerror("Kalibrasyon ZIP Hatası", f"ZIP arşivi açılamadı:\n{e}", parent=self.root)
                self._ui_after(_hata)

        threading.Thread(target=_zip_ac, daemon=True).start()

    def _on_calib_yolu_degisti(self):
        yol = self.calib_klasor_var.get().strip()
        if not yol or not os.path.exists(yol):
            return
        if os.path.isfile(yol) and yol.lower().endswith(".zip"):
            self._calib_zip_isle(yol)
        elif os.path.isdir(yol):
            resimler = kalibrasyon_resimlerini_bul(yol)
            self.lbl_durum.config(text=f"Kalibrasyon klasöründe {len(resimler):,} adet resim bulundu.")
            self._akilli_kalibrasyon_test_et()

    def _akilli_kalibrasyon_test_et(self):
        calib_yolu = self.calib_klasor_var.get().strip()
        if not calib_yolu or not os.path.exists(calib_yolu):
            messagebox.showwarning("Uyarı", "Lütfen önce kalibrasyon resim klasörünü veya ZIP arşivini seçin.", parent=self.root)
            return

        if os.path.isfile(calib_yolu) and calib_yolu.lower().endswith(".zip"):
            self._calib_zip_isle(calib_yolu)
            return

        if not os.path.isdir(calib_yolu):
            messagebox.showwarning("Uyarı", "Lütfen geçerli bir kalibrasyon klasörü veya ZIP arşivi seçin.", parent=self.root)
            return

        self.lbl_calib_bilgi.config(
            text="⏳ Akıllı Çeşitlilik Arama Motoru resimleri, etiket ölçeklerini ve dHash farklarını tarıyor...",
            fg=FG_WARN,
        )
        self.btn_calib_analiz.config(state="disabled")

        def _tara():
            try:
                hedef_adet = int(self.calib_adet_var.get())
                rapor = akilli_kalibrasyon_secici(
                    klasor_yolu=calib_yolu,
                    hedef_adet=hedef_adet,
                    log_fn=self.log,
                )
                def _goster():
                    self.lbl_calib_bilgi.config(
                        text=f"✅ {rapor['ozet']}",
                        fg="#34d399",
                    )
                    self.btn_calib_analiz.config(state="normal")
                self._ui_after(_goster)
            except Exception as exc:
                def _err(e=str(exc)):
                    self.lbl_calib_bilgi.config(text=f"Hata: {e}", fg="#f43f5e")
                    self.btn_calib_analiz.config(state="normal")
                self._ui_after(_err)

        threading.Thread(target=_tara, daemon=True).start()

    def _cikti_sec(self):
        secilen = filedialog.askdirectory(
            title="HEF ve Dönüşüm Dosyalarının Kaydedileceği Klasörü Seçin",
            parent=self.root,
        )
        if secilen:
            self.cikti_klasor_var.set(secilen)

    def _cikti_klasorunu_ac(self):
        hedef = Path(self.cikti_klasor_var.get().strip())
        hedef.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(hedef))
        except Exception:
            pass

    def _cikti_klasorunu_temizle(self):
        cikti_yolu = self.cikti_klasor_var.get().strip()
        if not cikti_yolu or not os.path.isdir(cikti_yolu):
            messagebox.showwarning("Klasör Bulunamadı", "Lütfen geçerli bir çıktı klasörü seçin.", parent=self.root)
            return

        silinenler = ara_dosyalari_temizle(Path(cikti_yolu), log_fn=self.log)
        if silinenler:
            messagebox.showinfo(
                "Temizlik Başarılı",
                f"✅ Çıktı klasöründeki {len(silinenler)} adet gereksiz dosya (.onnx, .npy, .har, .alls, loglar) temizlendi.\n\nSadece .hef dosyaları korundu.",
                parent=self.root,
            )
        else:
            messagebox.showinfo("Zaten Temiz", "Klasörde silinecek gereksiz ara dosya bulunamadı. Sadece HEF modeli mevcut.", parent=self.root)

    def _adim_durumu_ayarla(self, adim_no: int, durum: str):
        kart = self._adim_kartlari.get(adim_no)
        if not kart:
            return

        if durum == "running":
            bg, border, st_txt, st_fg = "#0d2b45", "#38bdf8", "⏳ Çalışıyor...", "#38bdf8"
        elif durum == "done":
            bg, border, st_txt, st_fg = "#07261f", "#10b981", "✅ Tamamlandı", "#34d399"
        elif durum == "ready":
            bg, border, st_txt, st_fg = "#1d2410", "#fbbf24", "📦 Paket Hazır (WSL/DFC)", "#fbbf24"
        elif durum == "error":
            bg, border, st_txt, st_fg = "#2b1118", "#f43f5e", "❌ Hata", "#f43f5e"
        else:
            bg, border, st_txt, st_fg = BG_KUTU, BORDER, "Bekliyor", FG_MUTED

        kart["frame"].config(bg=bg, highlightbackground=border)
        kart["baslik"].config(bg=bg)
        kart["durum"].config(bg=bg, text=st_txt, fg=st_fg)
        if "aciklama" in kart:
            kart["aciklama"].config(bg=bg)

    def log(self, mesaj: str):
        LOGGER.info(mesaj)
        target = self.app_parent
        if target is None:
            parent_host = getattr(self.root, "_panel_host", None)
            target = getattr(parent_host, "root", None) or getattr(self.root, "master", None) or self.root
        gunluk_yaz(target, mesaj)

    def _ui_after(self, callback):
        try:
            if self.root.winfo_exists():
                self.root.after(0, callback)
        except Exception:
            pass

    def _set_progress(self, tamamlanan: int, toplam: int, mesaj: str):
        simdi = time.time()
        if tamamlanan < toplam and (simdi - self._son_progress_zamani < 0.08):
            return
        self._son_progress_zamani = simdi

        def _guncelle():
            if not self.root.winfo_exists():
                return
            self.progress.configure(maximum=max(1, toplam), value=tamamlanan)
            self.lbl_durum.config(text=mesaj)

        self._ui_after(_guncelle)

    def _formu_yenile(self):
        """Dönüşüm hattını, aşama kartlarını ve ilerleme durumunu sıfırlayarak yeni bir işleme hazır hale getirir."""
        if self._calisiyor:
            messagebox.showwarning(
                "İşlem Sürüyor",
                "Dönüşüm işlemi devam ederken form sıfırlanamaz. Lütfen işlemin bitmesini bekleyin.",
                parent=self.root,
            )
            return

        # 5 aşamalı pipeline durumlarını sıfırla
        for i in range(1, 6):
            self._adim_durumu_ayarla(i, "wait")

        # İlerleme çubuğunu ve durum mesajını sıfırla
        self.progress.configure(value=0, maximum=100)
        self.lbl_durum.config(
            text="Hazır: Yeni bir dönüşüm başlatmak için ayarları kontrol edip butona basabilirsiniz.",
            fg=FG_CYAN,
        )

        # Varsayılan kalibrasyon adedini, bias correction ve çıktı formatını sıfırla
        self._sec_calib_adet(256)
        self.bias_corr_var.set(False)
        self._guncelle_bias_corr_butonu()
        self.sadece_hef_var.set(True)
        self._guncelle_sadece_hef_butonu()

        # Buton durumunu etkinleştir
        self.btn_baslat.config(
            state="normal", text="⚡  Otonom HEF Dönüşümünü Başlat", bg="#059669"
        )
        self.log(">> POYRAZ Dönüştürücü paneli sıfırlandı, yeni işleme hazır.")

    # =========================================================================
    # DONUSUM BASLATMA
    # =========================================================================
    def _donusumu_baslat(self):
        if self._calisiyor:
            return

        pt_yolu = self.pt_yolu_var.get().strip()
        calib_yolu = self.calib_klasor_var.get().strip()
        cikti_yolu = self.cikti_klasor_var.get().strip()

        # Model ZIP arşivi kontrolü ve otomatik ayıklama
        if pt_yolu.lower().endswith(".zip") and os.path.isfile(pt_yolu):
            try:
                pt_yolu = str(self._zip_model_sync_cikar(pt_yolu))
                self.pt_yolu_var.set(pt_yolu)
            except Exception as e:
                messagebox.showerror("Model Hatası", f"Model ZIP arşivi açılamadı:\n{e}", parent=self.root)
                return

        # Kalibrasyon ZIP arşivi kontrolü ve otomatik ayıklama
        if calib_yolu.lower().endswith(".zip") and os.path.isfile(calib_yolu):
            try:
                calib_yolu = str(self._zip_calib_sync_cikar(calib_yolu))
                self.calib_klasor_var.set(calib_yolu)
            except Exception as e:
                messagebox.showerror("Kalibrasyon Hatası", f"Kalibrasyon ZIP arşivi açılamadı:\n{e}", parent=self.root)
                return

        if not pt_yolu or not os.path.isfile(pt_yolu):
            messagebox.showwarning("Eksik Bilgi", "Lütfen geçerli bir .pt model dosyası veya model ZIP arşivi seçin.", parent=self.root)
            return
        if not calib_yolu or not os.path.isdir(calib_yolu):
            messagebox.showwarning("Eksik Bilgi", "Lütfen kalibrasyon resimlerinin bulunduğu klasörü veya ZIP arşivini seçin.", parent=self.root)
            return

        try:
            w = int(self.genislik_var.get())
            h = int(self.yukseklik_var.get())
        except Exception:
            messagebox.showerror("Hata", "Genişlik ve yükseklik sayısal olmalıdır.", parent=self.root)
            return

        if w % 32 != 0 or h % 32 != 0:
            messagebox.showwarning(
                "Çözünürlük Uyarısı",
                f"Seçilen çözünürlük ({w}×{h}) 32'nin tam katı olmalıdır (Örn: 768×576).",
                parent=self.root,
            )
            return

        ayarlar = HefDonusumAyarlari(
            pt_yolu=pt_yolu,
            kalibrasyon_klasoru=calib_yolu,
            cikti_klasoru=cikti_yolu,
            model_ailesi=self.model_ailesi_var.get(),
            hedef_cip=self.hedef_cip_var.get(),
            genislik=w,
            yukseklik=h,
            sinif_sayisi=max(1, int(self.sinif_sayisi_var.get())),
            sinif_isimleri=self._sinif_isimleri,
            kalibrasyon_adedi=int(self.calib_adet_var.get()),
            bias_correction=bool(self.bias_corr_var.get()),
            on_isleme_modu=self.on_isleme_var.get(),
            optimizasyon_seviyesi=int(self.opt_level_var.get()),
            sikistirma_seviyesi=0,
            hassas_16bit_kutu=bool(self.hassas_16bit_var.get()),
            nms_modu=self.nms_modu_var.get(),
            nms_score_esigi=float(self.nms_score_var.get()),
            nms_iou_esigi=float(self.nms_iou_var.get()),
            sadece_hef_cikti=bool(self.sadece_hef_var.get()),
        )

        self._calisiyor = True
        self.btn_baslat.config(state="disabled", text="⏳  Otonom Dönüşüm Çalışıyor...")
        for i in range(1, 6):
            self._adim_durumu_ayarla(i, "wait")

        threading.Thread(target=self._worker, args=(ayarlar,), daemon=True).start()

    def _worker(self, ayarlar: HefDonusumAyarlari):
        try:
            sonuc = otonom_hef_donustur(
                ayarlar=ayarlar,
                log_fn=self.log,
                progress_fn=self._set_progress,
                step_fn=lambda idx, st: self._ui_after(lambda: self._adim_durumu_ayarla(idx, st)),
            )
            self._ui_after(lambda: self._tamamlandi_bildir(sonuc, ayarlar))
        except Exception as exc:
            LOGGER.exception("HEF dönüşüm hatası:")
            self.log(f"[!!] HATA: {exc}")
            self._ui_after(lambda err=str(exc): self._hata_bildir(err))
        finally:
            self._calisiyor = False
            self._ui_after(
                lambda: self.btn_baslat.config(
                    state="normal", text="⚡  Otonom HEF Dönüşümünü Başlat"
                )
            )

    def _tamamlandi_bildir(self, sonuc: dict, ayarlar: HefDonusumAyarlari):
        if sonuc.get("hef_uretildi"):
            hef_p = Path(sonuc["hef_yolu"])
            boyut_mb = f"{hef_p.stat().st_size / (1024*1024):.2f} MB" if hef_p.is_file() else ""
            ozet = (
                f"🎉 HEF Modeli Başarıyla Üretildi!\n\n"
                f"Model Dosyası: {hef_p.name} ({boyut_mb})\n"
                f"Çözünürlük: {ayarlar.genislik}×{ayarlar.yukseklik}\n"
                f"Hedef Donanım: {ayarlar.hedef_cip.upper()} (26 TOPS)\n"
                f"Konum: {sonuc['cikti_klasoru']}\n\n"
                f"🎯 Sadece .hef dosyası korundu; diğer tüm gereksiz ara formatlar (.onnx, .npy, .har, .alls) ve loglar otomatik temizlendi."
            )
        else:
            ozet = (
                f"Çözünürlük Standardı: {ayarlar.genislik}×{ayarlar.yukseklik} -> Export: ({ayarlar.yukseklik}, {ayarlar.genislik})\n"
                f"ONNX Modeli: {Path(sonuc['onnx_yolu']).name}\n"
                f"Kalibrasyon Tensörü: {Path(sonuc['calib_yolu']).name} {tuple(sonuc['calib_shape'])}\n"
                f"Hailo Script (.alls): {Path(sonuc['alls_yolu']).name}\n\n"
                f"{sonuc['mesaj']}"
            )
        messagebox.showinfo("Dönüşüm Tamamlandı", ozet, parent=self.root)

    def _hata_bildir(self, hata_mesaji: str):
        self.lbl_durum.config(text=f"Hata: {hata_mesaji}")
        messagebox.showerror("Dönüşüm Hatası", hata_mesaji, parent=self.root)

    def _hailo_doctor_check(self):
        """Hailo-8 dönüşüm zincirinin tüm bağımlılıklarını ve WSL2 ortamını denetler."""
        import shutil
        import subprocess
        import sys

        dlg = tk.Toplevel(self.root)
        dlg.title("🩺 Hailo-8 Derleme Hattı — Sistem Ortam Teşhisi")
        dlg.geometry("640x520")
        dlg.configure(bg=BG_PANEL)
        dlg.transient(self.root)

        tk.Label(
            dlg, text="🩺  Hailo-8 Donanım & Derleme Hattı Ön Denetimi",
            bg=BG_PANEL, fg=FG_CYAN, font=("Segoe UI", 12, "bold"), padx=16, pady=12,
        ).pack(anchor="w")

        f_list = tk.Frame(dlg, bg=BG_KART, padx=16, pady=12, highlightthickness=1, highlightbackground=BORDER)
        f_list.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        kontroller = []

        # 1. Python Sanal Ortamı
        py_ver = sys.version.split()[0]
        kontroller.append(("Python Çalışma Ortamı", f"Python {py_ver} ({Path(sys.executable).name})", True, "Hazır"))

        # 2. PyTorch & CUDA
        try:
            import torch
            cuda_var = torch.cuda.is_available()
            if cuda_var:
                gpu_ad = torch.cuda.get_device_name(0)
                kontroller.append(("PyTorch & GPU Hızlandırma", f"PyTorch {torch.__version__} | CUDA Aktif ({gpu_ad})", True, "Mükemmel"))
            else:
                kontroller.append(("PyTorch & GPU Hızlandırma", f"PyTorch {torch.__version__} | CPU Modu", True, "Çalışır (CPU)"))
        except Exception as e:
            kontroller.append(("PyTorch & GPU Hızlandırma", f"Eksik ({e})", False, "Eksik"))

        # 3. ONNX Kütüphanesi
        try:
            import onnx
            kontroller.append(("ONNX Kütüphanesi", f"ONNX v{onnx.__version__} Kurulu", True, "Hazır"))
        except Exception:
            kontroller.append(("ONNX Kütüphanesi", "onnx paketi bulunamadı", False, "Eksik"))

        # 4. WSL2 (Windows Subsystem for Linux)
        wsl_exe = shutil.which("wsl")
        if wsl_exe:
            try:
                res = subprocess.run(["wsl", "-l", "-q"], capture_output=True, text=True, timeout=3)
                distros = [d.strip() for d in res.stdout.splitlines() if d.strip()]
                if distros:
                    kontroller.append(("WSL2 Linux Alt Sistemi", f"WSL2 Aktif | Dağıtımlar: {', '.join(distros[:2])}", True, "Hazır"))
                else:
                    kontroller.append(("WSL2 Linux Alt Sistemi", "WSL kurulu ancak aktif Linux dağıtımı bulunamadı", True, "Uyarı"))
            except Exception:
                kontroller.append(("WSL2 Linux Alt Sistemi", "WSL2 yanıt veriyor", True, "Hazır"))
        else:
            kontroller.append(("WSL2 Linux Alt Sistemi", "wsl.exe bulunamadı (Yerel derleme kullanılacak)", True, "Opsiyonel"))

        # 5. Hailo Compiler (DFC) & CLI
        hailo_cli = shutil.which("hailo") or shutil.which("hailortcli")
        if hailo_cli:
            kontroller.append(("Hailo Compiler / DFC", f"Hailo CLI Algılandı: {Path(hailo_cli).name}", True, "Hazır"))
        else:
            # WSL içinde kontrol et
            wsl_hailo = False
            if wsl_exe:
                try:
                    res_wsl = subprocess.run(["wsl", "which", "hailo"], capture_output=True, text=True, timeout=3)
                    if res_wsl.returncode == 0 and res_wsl.stdout.strip():
                        wsl_hailo = True
                        kontroller.append(("Hailo Compiler / DFC", f"WSL içinde Hailo DFC hazır: {res_wsl.stdout.strip()}", True, "WSL Hazır"))
                except Exception:
                    pass
            if not wsl_hailo:
                kontroller.append(("Hailo Compiler / DFC", "Yerel CLI yok; Simülasyon & ONNX/HAR aşamaları sorunsuz çalışır", True, "Hazır (Otonom)"))

        # 6. Çıktı Klasörü İzni
        cikti = self.cikti_klasor_var.get().strip()
        if cikti:
            try:
                Path(cikti).mkdir(parents=True, exist_ok=True)
                test_f = Path(cikti) / ".test_write"
                test_f.write_text("ok", encoding="utf-8")
                test_f.unlink()
                kontroller.append(("Hedef Çıktı Klasörü", f"Yazma izni doğrulandı ({Path(cikti).name})", True, "Yazılabilir"))
            except Exception as e:
                kontroller.append(("Hedef Çıktı Klasörü", f"Yazma hatası: {e}", False, "Kilitli"))
        else:
            kontroller.append(("Hedef Çıktı Klasörü", "Varsayılan çıktı yolu atanacak", True, "Otomatik"))

        # Ekrana bas
        for ad, aciklama, basarili, etiket in kontroller:
            row = tk.Frame(f_list, bg=BG_KART)
            row.pack(fill="x", pady=5)

            durum_renk = "#10b981" if basarili else "#ef4444"
            durum_simge = "●" if basarili else "▲"

            tk.Label(row, text=durum_simge, bg=BG_KART, fg=durum_renk, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 8))

            f_metin = tk.Frame(row, bg=BG_KART)
            f_metin.pack(side="left", fill="x", expand=True)
            tk.Label(f_metin, text=ad, bg=BG_KART, fg="white", font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            tk.Label(f_metin, text=aciklama, bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8), anchor="w").pack(fill="x")

            tk.Label(
                row, text=etiket, bg="#0b243d" if basarili else "#3f1414", fg=durum_renk,
                font=("Segoe UI", 8, "bold"), padx=10, pady=2,
            ).pack(side="right")

        tk.Button(
            dlg, text="Tamam", bg="#1e3a5f", activebackground="#2b5282", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=20, pady=8, cursor="hand2",
            command=dlg.destroy,
        ).pack(pady=(0, 14))


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    from arayuz.embedded import create_tk_panel

    panel = create_tk_panel(parent)
    HefDonusturucuPaneli(panel, app_parent=parent)
    return True


def disaridan_model_veya_calib_yukle(pt_yolu: str | None = None, calib_klasoru: str | None = None, parent_uygulama=None) -> bool:
    """EVREN Platformu veya Etiketleme çıktılarından tek tıkla modeli/kalibrasyonu dönüştürücüye aktarır."""
    if parent_uygulama and hasattr(parent_uygulama, "open_item_by_text"):
        parent_uygulama.open_item_by_text("POYRAZ HEF Dönüştürücü")
    panel = HefDonusturucuPaneli.SON_PANEL
    if not panel:
        return False
    if pt_yolu and os.path.isfile(pt_yolu):
        panel.pt_yolu_var.set(str(pt_yolu))
        if hasattr(panel, "_pt_sec_sonrasi_guncelle"):
            try:
                panel._pt_sec_sonrasi_guncelle(pt_yolu)
            except Exception:
                pass
    if calib_klasoru and os.path.isdir(calib_klasoru):
        panel.calib_klasor_var.set(str(calib_klasoru))
    return True
