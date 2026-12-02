"""Videodan veya hazır görsellerden dataset üretme ekranı."""

import logging
import re
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from arayuz.embedded import create_tk_panel
from frame_islemleri.frame_cek_akisi import (
    FrameCekAyarlari,
    frame_cek_akisini_calistir,
    videonun_beklenen_frame_sayisi,
)
from frame_islemleri.frame_cek_motor import frame_cek_islem
from frame_islemleri.frame_cek_sonuc import benzersiz_cikti_yolu
from frame_islemleri.frame_cek_onizleme import DatasetDagitimOnizlemePenceresi
from frame_islemleri.kisi_yonetimi import kisileri_kaydet, kisileri_yukle
from frame_islemleri.split_plani import kisi_kotalari_hesapla, video_hedeflerini_planla
from frame_islemleri.video_kirp import video_kirp
from ortak.arayuz import pencereyi_ortala
from ortak.kaydirma import tuval_tekerlek_bagla
from ortak.log import gunluk_yaz
from ortak.sabitler import SPLIT_TEST, SPLIT_TRAIN, SPLIT_VAL
from ortak.surukle_birak import surukle_birak_bagla

VIDEO_TURLERI = [("Video Dosyaları", "*.mp4 *.avi *.mov *.mkv *.webm"), ("Tüm Dosyalar", "*.*")]
VIDEO_UZANTILARI = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
GORSEL_UZANTILARI = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
LOGGER = logging.getLogger(__name__)

# =============================================================================
# TEMA VE RENK PALETİ (POYRAZ OLED Siyah & Koyu Siber Kırmızı Estetiği)
# =============================================================================
C_BG = "#030712"          # Saf OLED Derin Siyah Zemin
C_SIDEBAR = "#050b14"     # Sol Panel Zemin
C_CARD = "#081322"        # Kart Zemin Rengi (Derin Lacivert)
C_CARD_ALT = "#0d1c30"    # İç Kart / Girdi Alanı Zemini
C_CARD_ACTIVE = "#102a4a" # Seçili Kart / Aktif Öğe Zemini
C_CARD_HEADER = "#06101c" # Kart Başlık Zemini
C_BORDER = "#172b42"      # Keskin Kart Çerçevesi
C_BORDER_LIGHT = "#223d5e"# Aydınlık Çerçeve
C_BORDER_ACTIVE = "#be123c"# Aktif / Vurgulu Çerçeve (Canlı Siber Kırmızı)
C_HOVER = "#170c14"       # Fare Üzerinde Gezinme

C_TEXT = "#ffffff"        # Net Saf Beyaz (Maksimum Okunabilirlik)
C_TEXT_MUTED = "#cbd5e1"  # Açık Slate Grisi
C_TEXT_DIM = "#94a3b8"    # Açıklama / İpucu Metni

C_PRIMARY = "#BE123C"     # Ana Aksiyon Butonu (Canlı Kırmızı / Mercan)
C_PRIMARY_HOVER = "#E11D48"
C_CYAN = "#ff4d6d"        # Kırmızı Vurgusu (Canlı Gül / Mercan)
C_CYAN_BG = "#2b0a14"     # Kırmızı Rozet Zemini
C_DANGER = "#EF4444"      # Kırmızı Silme
C_DANGER_BG = "#2a0d14"

C_TRAIN = "#38BDF8"       # Train Split: Canlı Gök Mavisi
C_VAL = "#A78BFA"         # Val Split: Canlı Lavanta / Mor
C_TEST = "#FBBF24"        # Test Split: Canlı Amber / Sarı


class FrameCekPaneli:
    def __init__(self, parent, secili_kisiler=None):
        self.parent = parent
        self.pencere = create_tk_panel(parent)
        self.pencere._controller = self
        self.pencere.title("Videodan Frame Çek & Dataset Hazırla")
        self.pencere.geometry("1320x760")
        self.pencere.configure(bg=C_BG)
        pencereyi_ortala(self.pencere, parent)
        self.embedded = getattr(self.pencere, "_panel_host", None) is not None

        # Veri Durumları
        self.kisiler = kisileri_yukle()
        self.kisi_vars = {}
        self.kisi_sirasi = []
        self.kisi_kartlari = {}

        self.video_yollari = []
        self.hazir_yollari = []
        self.video_splitleri = {}
        self._video_frame_onbellek = {}

        # Kontrol Değişkenleri
        self.mod = tk.StringVar(value="video")  # "video", "hazir"
        self.hazir_split = SPLIT_TRAIN
        self.frame_araligi = tk.StringVar(value="5")
        self.boyut = tk.StringVar(value="Orijinal Boyut")
        self.hedef = tk.StringVar()
        self.zip_yap = tk.BooleanVar(value=False)
        self.bos_txt = tk.BooleanVar(value=True)

        # Dinamik gösterge etiketleri
        self.kisi_ozet_lbl = None
        self.video_ozet_lbl = None
        self.onizleme_dugmesi = None
        self._onizleme_pop = None
        self.durum_ozet_metni = tk.StringVar(value="Henüz video veya kaynak seçilmedi.")

        self._kur_arayuz(secili_kisiler)

    def _stilleri_yapilandir(self):
        """Koyu siber tema Scrollbar ve Progressbar stillerini yapılandırır."""
        self._scrollbar_stili = "Vertical.TScrollbar"
        self._progressbar_stili = "Horizontal.TProgressbar"
        try:
            stil = ttk.Style()
            if "clam" in stil.theme_names():
                try:
                    stil.theme_use("clam")
                except Exception:
                    pass

            sb_stil = "FrameCek.Vertical.TScrollbar"
            stil.configure(
                sb_stil,
                gripcount=0,
                background="#1e3550",
                darkcolor="#0b1726",
                lightcolor="#0b1726",
                troughcolor="#050b14",
                bordercolor="#0f2238",
                arrowcolor="#ff4d6d",
                arrowsize=11,
                width=12,
            )
            stil.map(
                sb_stil,
                background=[("pressed", "#be123c"), ("active", "#ff4d6d")],
                arrowcolor=[("pressed", "#ffffff"), ("active", "#ffffff")],
            )
            self._scrollbar_stili = sb_stil

            pb_stil = "FrameCek.Horizontal.TProgressbar"
            stil.configure(
                pb_stil,
                troughcolor="#040b15",
                background="#e11d48",
                bordercolor="#172b42",
                lightcolor="#ff4d6d",
                darkcolor="#be123c",
                thickness=8,
            )
            self._progressbar_stili = pb_stil
        except Exception:
            pass

    # =========================================================================
    # ANA ARAYÜZ YERLEŞİMİ (2 SÜTUN: SOL KİŞİLER + CANLI DAĞILIM, SAĞ ÇALIŞMA ALANI)
    # =========================================================================
    def _kur_arayuz(self, secili_kisiler):
        self._stilleri_yapilandir()

        ana = tk.Frame(self.pencere, bg=C_BG)
        ana.pack(fill="both", expand=True, padx=10, pady=10)

        # ---------------------------------------------------------------------
        # SOL SÜTUN: Kişi Yönetimi (Üst) & Canlı Dağılım Önizlemesi (Alt)
        # ---------------------------------------------------------------------
        self.sol_panel_genislik = 340
        self.sol_panel_acik = True  # Varsayılan olarak AÇIK

        self.sol_kolon = tk.Frame(
            ana,
            bg=C_BG,
            width=self.sol_panel_genislik,
        )
        self.sol_kolon.pack(side="left", fill="y", padx=(0, 10))
        self.sol_kolon.pack_propagate(False)

        self.sol_panel = tk.Frame(
            self.sol_kolon,
            bg=C_CARD,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
        )
        self.sol_panel.pack(side="top", fill="both", expand=True)
        self._kur_sol_kisi_paneli(secili_kisiler)

        # Alt Kısım: Canlı Dağılım Önizlemesi Kartı
        self._kur_canli_dagilim_paneli()

        # ---------------------------------------------------------------------
        # SAĞ SÜTUN: Çalışma Alanı (Kaynaklar, Ayarlar, Alt Eylem Çubuğu)
        # ---------------------------------------------------------------------
        self.sag_panel = tk.Frame(ana, bg=C_BG)
        self.sag_panel.pack(side="left", fill="both", expand=True)

        # Sabit Alt Eylem & Durum Çubuğu (En altta sabit)
        self._kur_alt_eylem_cubugu()

        # Ayarlar Kartı (Eylem çubuğunun hemen üstünde sabit)
        self._kur_kart_ayarlar()

        # Kaynak Dosyalar Kartı (Kalan tüm dikey alanı tam kaplar, iç listesi kaydırılır)
        self._kur_kart_kaynaklar()

        # Geriye dönük uyumluluk referansları
        self.form = self.sag_panel
        self.canvas = getattr(self, "kaynak_canvas", None)
        self.kaydirma = getattr(self, "kaynak_kaydirma", None)

        # Windows Native Sürükle-Bırak (Drag & Drop) Desteği
        surukle_birak_bagla(self.pencere, self._dosya_suruklendi)

        # Başlangıç Durumunu Güncelle
        self._kaynak_alanini_yenile()
        self._canli_ozeti_guncelle()

    def _sol_paneli_toggle(self):
        """Kişiler panelini yukarı katlar/açar; katlandığında alttaki Canlı Dağılım tüm sütunu kaplar."""
        if not hasattr(self, "sol_govde"):
            return

        if self.sol_panel_acik:
            # Kişileri yukarı katla -> Alttaki Canlı Dağılım tüm dikey alanı kaplasın
            self.sol_panel_acik = False
            self.sol_govde.pack_forget()
            self.sol_panel.pack_forget()
            if hasattr(self, "dagilim_onizleme_kart"):
                self.dagilim_onizleme_kart.pack_forget()
                self.dagilim_onizleme_kart.pack_propagate(True)
            self.sol_panel.pack(side="top", fill="x", expand=False)
            if hasattr(self, "dagilim_onizleme_kart"):
                self.dagilim_onizleme_kart.pack(side="top", fill="both", expand=True, pady=(8, 0))
            if hasattr(self, "btn_kisi_ac_kapat"):
                self.btn_kisi_ac_kapat.config(text="▼", bg="#162232", fg="#ff4d6d")
            if hasattr(self, "sol_baslik_kutusu"):
                self.sol_baslik_kutusu.config(bg=C_CARD_HEADER)
        else:
            # Kişileri aşağı aç -> Üstte Kişiler, altta kompakt Canlı Dağılım
            self.sol_panel_acik = True
            self.sol_panel.pack_forget()
            if hasattr(self, "dagilim_onizleme_kart"):
                self.dagilim_onizleme_kart.pack_forget()
                self.dagilim_onizleme_kart.configure(height=210)
                self.dagilim_onizleme_kart.pack_propagate(False)
            self.sol_panel.pack(side="top", fill="both", expand=True)
            self.sol_govde.pack(fill="both", expand=True)
            if hasattr(self, "dagilim_onizleme_kart"):
                self.dagilim_onizleme_kart.pack(side="top", fill="x", expand=False, pady=(8, 0))
            if hasattr(self, "btn_kisi_ac_kapat"):
                self.btn_kisi_ac_kapat.config(text="▲", bg="#2a0d18", fg="#fda4af")
            if hasattr(self, "sol_baslik_kutusu"):
                self.sol_baslik_kutusu.config(bg="#0b1726")

    def _kur_canli_dagilim_paneli(self):
        """Sol sütunun alt kısmında yer alan Canlı Dağılım Önizlemesi kartını kurar."""
        self.dagilim_onizleme_kart = tk.Frame(
            self.sol_kolon,
            bg=C_CARD,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
            height=210,
        )
        self.dagilim_onizleme_kart.pack(side="top", fill="x", expand=False, pady=(8, 0))
        self.dagilim_onizleme_kart.pack_propagate(False)

        # Başlık Şeridi
        baslik = tk.Frame(self.dagilim_onizleme_kart, bg=C_CARD_HEADER, padx=10, pady=7)
        baslik.pack(fill="x")

        tk.Label(
            baslik,
            text="📊 Canlı Dağılım Önizlemesi",
            bg=C_CARD_HEADER,
            fg=C_CYAN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        self.dagilim_toplam_badge = tk.Label(
            baslik,
            text="0 kare",
            bg=C_CYAN_BG,
            fg=C_CYAN,
            font=("Segoe UI", 8, "bold"),
            padx=7,
            pady=1,
            highlightthickness=1,
            highlightbackground=C_BORDER_ACTIVE,
        )
        self.dagilim_toplam_badge.pack(side="right")

        # Split Özet Şeridi (Train / Val / Test)
        self.dagilim_split_bar = tk.Frame(self.dagilim_onizleme_kart, bg="#06101c", padx=10, pady=5)
        self.dagilim_split_bar.pack(fill="x")

        self.lbl_dag_tr = tk.Label(self.dagilim_split_bar, text="Train: 0", bg="#06101c", fg=C_TRAIN, font=("Segoe UI", 8, "bold"))
        self.lbl_dag_tr.pack(side="left", padx=(0, 10))
        self.lbl_dag_va = tk.Label(self.dagilim_split_bar, text="Val: 0", bg="#06101c", fg=C_VAL, font=("Segoe UI", 8, "bold"))
        self.lbl_dag_va.pack(side="left", padx=(0, 10))
        self.lbl_dag_te = tk.Label(self.dagilim_split_bar, text="Test: 0", bg="#06101c", fg=C_TEST, font=("Segoe UI", 8, "bold"))
        self.lbl_dag_te.pack(side="left")

        # Kaydırılabilir Kişi Dağılım Listesi
        liste_cerceve = tk.Frame(self.dagilim_onizleme_kart, bg=C_CARD)
        liste_cerceve.pack(fill="both", expand=True, padx=6, pady=(4, 6))

        self.dagilim_canvas = tk.Canvas(liste_cerceve, bg=C_CARD, highlightthickness=0, bd=0)
        self.dagilim_canvas._is_inner_scroller = True
        self.dagilim_kaydirici = ttk.Scrollbar(
            liste_cerceve, orient="vertical", command=self.dagilim_canvas.yview, style=self._scrollbar_stili
        )
        self.dagilim_icerik = tk.Frame(self.dagilim_canvas, bg=C_CARD)
        self.dagilim_canvas_win = self.dagilim_canvas.create_window(
            (0, 0), window=self.dagilim_icerik, anchor="nw"
        )
        self.dagilim_canvas.configure(yscrollcommand=self.dagilim_kaydirici.set)

        self.dagilim_canvas.pack(side="left", fill="both", expand=True)
        self.dagilim_kaydirici.pack(side="right", fill="y")

        self.dagilim_icerik.bind(
            "<Configure>",
            lambda _e: self.dagilim_canvas.configure(scrollregion=self.dagilim_canvas.bbox("all")),
        )
        self.dagilim_canvas.bind(
            "<Configure>",
            lambda e: self.dagilim_canvas.itemconfigure(self.dagilim_canvas_win, width=e.width),
        )
        tuval_tekerlek_bagla(self.dagilim_canvas, adim_piksel=45)

    def _canli_dagilim_paneli_guncelle(self, secili_kisiler, toplam_frame, tr_sayi, va_sayi, te_sayi):
        """Sol sütundaki Canlı Dağılım Önizlemesi kartını anlık olarak yeniler."""
        if not hasattr(self, "dagilim_icerik") or not self.dagilim_icerik.winfo_exists():
            return

        self.dagilim_toplam_badge.configure(text=f"~{toplam_frame:,} kare" if toplam_frame > 0 else "0 kare")
        self.lbl_dag_tr.configure(text=f"Train: ~{tr_sayi:,}")
        self.lbl_dag_va.configure(text=f"Val: ~{va_sayi:,}")
        self.lbl_dag_te.configure(text=f"Test: ~{te_sayi:,}")

        for w in self.dagilim_icerik.winfo_children():
            w.destroy()

        if toplam_frame <= 0:
            tk.Label(
                self.dagilim_icerik,
                text="Video veya frame eklendiğinde\ndağılım burada canlı görünür.",
                bg=C_CARD,
                fg=C_TEXT_DIM,
                font=("Segoe UI", 8),
                justify="center",
                pady=18,
            ).pack(fill="x")
            return

        if not secili_kisiler:
            tk.Label(
                self.dagilim_icerik,
                text="⚠ Dağılımı görmek için yukarıdan\nen az bir kişi (veya Varsayılan) seçin.",
                bg=C_CARD,
                fg="#fbbf24",
                font=("Segoe UI", 8, "bold"),
                justify="center",
                pady=18,
            ).pack(fill="x")
            return

        # Her kişiye düşen train / val / test kare sayılarını gerçek dağıtım planıyla hesapla
        if "Varsayılan" in secili_kisiler:
            paylar = [
                (
                    "Varsayılan (Tek Klasör)",
                    toplam_frame,
                    100.0,
                    {"train": tr_sayi, "val": va_sayi, "test": te_sayi},
                )
            ]
        else:
            if self.mod.get() == "hazir":
                video_planlari = [("hazir", self.hazir_split, toplam_frame)]
            else:
                video_planlari = [
                    (v, self.video_splitleri.get(v, SPLIT_TRAIN), self._video_frame_sayisi_al(v))
                    for v in self.video_yollari
                ]
            kisi_split_map = {k: {"train": 0, "val": 0, "test": 0} for k in secili_kisiler}
            for _yol, hedefler in video_hedeflerini_planla(video_planlari, secili_kisiler, self.kisiler):
                for hedef_kisi, adet, split_adi in hedefler:
                    if hedef_kisi in kisi_split_map and split_adi in kisi_split_map[hedef_kisi]:
                        kisi_split_map[hedef_kisi][split_adi] += adet

            kotalar = kisi_kotalari_hesapla(toplam_frame, secili_kisiler, self.kisiler)
            paylar = []
            for kisi in secili_kisiler:
                kota = kotalar.get(kisi, 0)
                yuzde = (kota / toplam_frame * 100.0) if toplam_frame > 0 else 0.0
                paylar.append((kisi, kota, yuzde, kisi_split_map.get(kisi, {"train": 0, "val": 0, "test": 0})))

        for kisi_ad, kota, yuzde, sp_dagilim in paylar:
            satir = tk.Frame(
                self.dagilim_icerik,
                bg="#0a1628",
                highlightthickness=1,
                highlightbackground="#152942",
                padx=8,
                pady=5,
            )
            satir.pack(fill="x", padx=2, pady=2)

            ust = tk.Frame(satir, bg="#0a1628")
            ust.pack(fill="x")

            tk.Label(
                ust,
                text=kisi_ad,
                bg="#0a1628",
                fg=C_TEXT,
                font=("Segoe UI", 8, "bold"),
                anchor="w",
            ).pack(side="left", fill="x", expand=True)

            tk.Label(
                ust,
                text=f"~{kota:,}  (%{yuzde:.0f})",
                bg="#0a1628",
                fg=C_TEST if yuzde > 0 else C_TEXT_DIM,
                font=("Consolas", 8, "bold"),
            ).pack(side="right")

            # Split türüne göre çok renkli (stacked) ilerleme çubuğu: Train=Mavi, Val=Mor, Test=Yeşil
            bar_bg = tk.Frame(satir, bg="#040b15", height=5)
            bar_bg.pack(fill="x", pady=(4, 0))
            bar_bg.pack_propagate(False)

            kisi_top = sp_dagilim["train"] + sp_dagilim["val"] + sp_dagilim["test"]
            if kisi_top > 0:
                cur_x = 0.0
                for sp_key, sp_renk in (("train", C_TRAIN), ("val", C_VAL), ("test", C_TEST)):
                    adet = sp_dagilim.get(sp_key, 0)
                    if adet <= 0:
                        continue
                    seg_w = adet / kisi_top
                    tk.Frame(bar_bg, bg=sp_renk).place(
                        relx=cur_x, rely=0, relwidth=seg_w, relheight=1.0
                    )
                    cur_x += seg_w
            else:
                oran = max(0.02, min(1.0, yuzde / 100.0))
                tk.Frame(bar_bg, bg=C_PRIMARY_HOVER).place(
                    relx=0, rely=0, relwidth=oran, relheight=1.0
                )

    # =========================================================================
    # SOL PANEL: KİŞİ YÖNETİMİ & DAĞILIM
    # =========================================================================
    def _kur_sol_kisi_paneli(self, secili_kisiler):
        # 1. Başlık, Sayaç Rozeti ve Modern Açılır/Kapanır Hap Butonu
        self.sol_baslik_kutusu = tk.Frame(self.sol_panel, bg=C_CARD_HEADER, padx=10, pady=8)
        self.sol_baslik_kutusu.pack(fill="x")
        self.sol_baslik_kutusu.bind("<Button-1>", lambda _e: self._sol_paneli_toggle())

        sol_baslik_grp = tk.Frame(self.sol_baslik_kutusu, bg=C_CARD_HEADER)
        sol_baslik_grp.pack(side="left")
        sol_baslik_grp.bind("<Button-1>", lambda _e: self._sol_paneli_toggle())

        lbl_icon = tk.Label(
            sol_baslik_grp,
            text="👥",
            bg=C_CARD_HEADER,
            fg="#fda4af",
            font=("Segoe UI", 10),
            cursor="hand2",
        )
        lbl_icon.pack(side="left", padx=(0, 5))
        lbl_icon.bind("<Button-1>", lambda _e: self._sol_paneli_toggle())

        lbl_panel_baslik = tk.Label(
            sol_baslik_grp,
            text="Kişiler & Dağılım",
            bg=C_CARD_HEADER,
            fg=C_TEXT,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        lbl_panel_baslik.pack(side="left")
        lbl_panel_baslik.bind("<Button-1>", lambda _e: self._sol_paneli_toggle())

        sag_baslik_grp = tk.Frame(self.sol_baslik_kutusu, bg=C_CARD_HEADER)
        sag_baslik_grp.pack(side="right", padx=(6, 0))

        # Sadece aşağı/yukarı ok butonu (Varsayılan olarak AÇIK başladığı için ▲)
        self.btn_kisi_ac_kapat = tk.Label(
            sag_baslik_grp,
            text="▲",
            bg="#2a0d18",
            fg="#fda4af",
            font=("Segoe UI", 9, "bold"),
            padx=7,
            pady=2,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#be123c",
            cursor="hand2",
        )
        self.btn_kisi_ac_kapat.pack(side="right", padx=(6, 0))
        self.btn_kisi_ac_kapat.bind("<Button-1>", lambda _e: self._sol_paneli_toggle())

        # Hover animasyonları
        def _btn_enter(_e):
            if not self.sol_panel_acik:
                self.btn_kisi_ac_kapat.config(bg="#1f3148", highlightbackground="#ff4d6d")
            else:
                self.btn_kisi_ac_kapat.config(bg="#3d1423", highlightbackground="#f43f5e")

        def _btn_leave(_e):
            if not self.sol_panel_acik:
                self.btn_kisi_ac_kapat.config(bg="#162232", highlightbackground="#243b55")
            else:
                self.btn_kisi_ac_kapat.config(bg="#2a0d18", highlightbackground="#be123c")

        self.btn_kisi_ac_kapat.bind("<Enter>", _btn_enter)
        self.btn_kisi_ac_kapat.bind("<Leave>", _btn_leave)

        self.kisi_sayac_badge = tk.Label(
            sag_baslik_grp,
            text="0 / 11 Seçili",
            bg="#141c28",
            fg="#94a3b8",
            font=("Segoe UI", 9, "bold"),
            padx=8,
            pady=2,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#1e293b",
            cursor="hand2",
        )
        self.kisi_sayac_badge.pack(side="right")
        self.kisi_sayac_badge.bind("<Button-1>", lambda _e: self._sol_paneli_toggle())

        # Geriye kalan açılır/kapanır tüm gövde (Varsayılan olarak AÇIK başlar)
        self.sol_govde = tk.Frame(self.sol_panel, bg=C_CARD)
        self.sol_govde.pack(fill="both", expand=True)

        # 2. Hızlı Seçim Butonları
        hizli_kutu = tk.Frame(self.sol_govde, bg=C_CARD, padx=10, pady=8)
        hizli_kutu.pack(fill="x")

        self._dugme_olustur(
            hizli_kutu,
            "✓ Tümünü Seç",
            lambda: self._tum_kisileri_sec(1),
            bg="#2a0d18",
            hover="#3d1423",
            font_size=9,
        ).pack(side="left", fill="x", expand=True, padx=(0, 4))

        self._dugme_olustur(
            hizli_kutu,
            "✕ Temizle",
            lambda: self._tum_kisileri_sec(0),
            bg="#181d28",
            hover="#242c3d",
            font_size=9,
        ).pack(side="left", fill="x", expand=True, padx=(4, 0))

        # 3. Kaydırılabilir Kişi Listesi
        kisi_liste_dis = tk.Frame(self.sol_govde, bg=C_CARD)
        kisi_liste_dis.pack(fill="both", expand=True, padx=8, pady=2)

        self.kisi_canvas = tk.Canvas(kisi_liste_dis, bg=C_CARD, highlightthickness=0)
        self.kisi_canvas._is_inner_scroller = True
        self.kisi_kaydirici = ttk.Scrollbar(
            kisi_liste_dis, orient="vertical", command=self.kisi_canvas.yview, style=self._scrollbar_stili
        )
        self.kisi_icerik = tk.Frame(self.kisi_canvas, bg=C_CARD)

        self.kisi_canvas_window = self.kisi_canvas.create_window(
            (0, 0), window=self.kisi_icerik, anchor="nw"
        )
        self.kisi_canvas.configure(yscrollcommand=self.kisi_kaydirici.set)

        self.kisi_canvas.pack(side="left", fill="both", expand=True)
        self.kisi_kaydirici.pack(side="right", fill="y")

        self.kisi_icerik.bind(
            "<Configure>",
            lambda _e: self.kisi_canvas.configure(scrollregion=self.kisi_canvas.bbox("all")),
        )
        self.kisi_canvas.bind(
            "<Configure>",
            lambda e: self.kisi_canvas.itemconfigure(self.kisi_canvas_window, width=e.width),
        )
        tuval_tekerlek_bagla(self.kisi_canvas, adim_piksel=50)

        # Önce 'Varsayılan' kartını daima en üste ekle
        self._kisi_karti_ekle("Varsayılan", baslangic_aktif=False)

        for kisi in sorted(self.kisiler):
            if kisi == "Varsayılan":
                continue
            aktif = False
            if isinstance(secili_kisiler, dict):
                aktif = bool(secili_kisiler.get(kisi, 0))
            elif isinstance(secili_kisiler, list):
                aktif = kisi in secili_kisiler
            self._kisi_karti_ekle(kisi, aktif)

        # 4. Yeni Kişi Ekleme Kutusu
        ekle_kutusu = tk.Frame(self.sol_govde, bg=C_CARD_HEADER, padx=8, pady=10)
        ekle_kutusu.pack(fill="x", side="bottom")

        self.yeni_kisi_var = tk.StringVar()
        giris = tk.Entry(
            ekle_kutusu,
            textvariable=self.yeni_kisi_var,
            bg="#0d1c30",
            fg=C_TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            bd=1,
            highlightthickness=1,
            highlightbackground=C_BORDER,
            highlightcolor=C_PRIMARY,
        )
        giris.pack(side="left", fill="x", expand=True, padx=(0, 6), ipady=5)
        giris.bind("<Return>", self._kisi_ekle)

        self._dugme_olustur(
            ekle_kutusu,
            "+ Ekle",
            self._kisi_ekle,
            bg=C_PRIMARY,
            hover=C_PRIMARY_HOVER,
            font_size=9,
            bold=True,
            padding=(10, 4),
        ).pack(side="right")

    def _kisi_karti_ekle(self, kisi, baslangic_aktif=False):
        var = tk.IntVar(value=1 if baslangic_aktif else 0)
        self.kisi_vars[kisi] = var
        if baslangic_aktif and kisi not in self.kisi_sirasi:
            self.kisi_sirasi.append(kisi)

        # Kart Zemin Renkleri:
        # Aktif: #1f0b15 (Derin siber kırmızısı), Pasif: #081322 (Kart laciverti)
        # Hover: #14101e (Pasifte), #2d101e (Aktifte)
        BG_PASIF = "#081322"
        BG_PASIF_HOVER = "#101e30"
        BG_AKTIF = "#1f0914"
        BG_AKTIF_HOVER = "#2a0d1c"

        BORDER_PASIF = "#172b42"
        BORDER_AKTIF = "#be123c"

        kart = tk.Frame(
            self.kisi_icerik,
            bg=BG_AKTIF if var.get() else BG_PASIF,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER_AKTIF if var.get() else BORDER_PASIF,
            padx=10,
            pady=8,
            cursor="hand2",
        )
        kart.pack(fill="x", pady=3)

        anim_data = {"anim_id": None, "t": 1.0 if var.get() else 0.0, "is_hover": False}

        def _tiklandi():
            yeni_durum = 0 if var.get() else 1
            var.set(yeni_durum)

        kart.bind("<Button-1>", lambda _e: _tiklandi())

        # Check kutusu (22x22 daha büyük, modern yuvarlatılmış & animasyonlu tik)
        chk_canvas = tk.Canvas(
            kart,
            width=22,
            height=22,
            bg=BG_AKTIF if var.get() else BG_PASIF,
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        chk_canvas.pack(side="left", padx=(0, 10))
        chk_canvas.bind("<Button-1>", lambda _e: _tiklandi())

        def _ciz_chk(scale=1.0):
            current_bg = kart.cget("bg")
            chk_canvas.configure(bg=current_bg)
            chk_canvas.delete("all")
            if var.get():
                chk_canvas.create_rectangle(1, 1, 20, 20, outline="#ff4d6d", fill="#be123c", width=1.8)
                # Büyüyen/pop animasyonlu tik çizgisi
                cx, cy = 11, 11
                p1x, p1y = cx + (5 - 11) * scale, cy + (11 - 11) * scale
                p2x, p2y = cx + (9 - 11) * scale, cy + (15 - 11) * scale
                p3x, p3y = cx + (16 - 11) * scale, cy + (7 - 11) * scale
                chk_canvas.create_line(p1x, p1y, p2x, p2y, p3x, p3y, fill="#ffffff", width=2.2, capstyle="round", joinstyle="round")
            else:
                border_c = "#475569" if anim_data["is_hover"] else "#253a52"
                chk_canvas.create_rectangle(1, 1, 20, 20, outline=border_c, fill="#040b15", width=1.5)

        _ciz_chk(1.0)

        # İsim (Daha büyük ve net: 10pt bold)
        isim_lbl = tk.Label(
            kart,
            text=kisi,
            bg=BG_AKTIF if var.get() else BG_PASIF,
            fg=C_TEXT if var.get() else C_TEXT_MUTED,
            font=("Segoe UI", 10, "bold" if var.get() else "normal"),
            anchor="w",
            cursor="hand2",
        )
        isim_lbl.pack(side="left", fill="x", expand=True)
        isim_lbl.bind("<Button-1>", lambda _e: _tiklandi())

        # Canlı Pay / Frame Rozeti
        pay_lbl = tk.Label(
            kart,
            text="",
            bg=BG_AKTIF if var.get() else BG_PASIF,
            fg=C_CYAN if var.get() else C_TEXT_DIM,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        pay_lbl.pack(side="left", padx=(4, 8))
        pay_lbl.bind("<Button-1>", lambda _e: _tiklandi())

        # Sil butonu (Daha şık daire/kutu stili - 'Varsayılan' için silme butonu gösterilmez)
        if kisi != "Varsayılan":
            sil_btn = tk.Label(
                kart,
                text="✕",
                bg=BG_AKTIF if var.get() else BG_PASIF,
                fg="#64748b",
                font=("Segoe UI", 10, "bold"),
                cursor="hand2",
                padx=6,
                pady=2,
            )
            sil_btn.pack(side="right")
            sil_btn.bind("<Enter>", lambda _e: sil_btn.configure(fg=C_DANGER))
            sil_btn.bind("<Leave>", lambda _e: sil_btn.configure(fg="#64748b"))
            sil_btn.bind("<Button-1>", lambda _e, k=kisi: self._tek_kisi_sil(k))
        else:
            sil_btn = None

        def _uygula_renk(target_bg):
            kart.configure(bg=target_bg)
            isim_lbl.configure(bg=target_bg)
            pay_lbl.configure(bg=target_bg)
            if sil_btn is not None:
                sil_btn.configure(bg=target_bg)
            _ciz_chk(anim_data["t"])

        def _on_enter(_e):
            anim_data["is_hover"] = True
            if var.get():
                _uygula_renk(BG_AKTIF_HOVER)
                kart.configure(highlightbackground="#e11d48")
            else:
                _uygula_renk(BG_PASIF_HOVER)
                kart.configure(highlightbackground="#223d5e")

        def _on_leave(_e):
            anim_data["is_hover"] = False
            if var.get():
                _uygula_renk(BG_AKTIF)
                kart.configure(highlightbackground=BORDER_AKTIF)
            else:
                _uygula_renk(BG_PASIF)
                kart.configure(highlightbackground=BORDER_PASIF)

        kart.bind("<Enter>", _on_enter)
        kart.bind("<Leave>", _on_leave)

        self.kisi_kartlari[kisi] = {
            "kart": kart,
            "chk": chk_canvas,
            "isim": isim_lbl,
            "pay": pay_lbl,
        }

        # Tik açılma animasyonu (Smooth Scale & Pop efekti)
        def _animasyon_adim():
            if not kart.winfo_exists():
                return
            hedef_t = 1.0 if var.get() else 0.0
            diff = hedef_t - anim_data["t"]
            if abs(diff) <= 0.15:
                anim_data["t"] = hedef_t
                _ciz_chk(anim_data["t"])
                anim_data["anim_id"] = None
                return

            anim_data["t"] += diff * 0.45
            _ciz_chk(anim_data["t"])
            anim_data["anim_id"] = self.pencere.after(16, _animasyon_adim)

        def _durum_degisti(*_args):
            aktif = bool(var.get())
            if kisi == "Varsayılan" and aktif:
                # Varsayılan seçildiyse diğer kişileri kapat
                for k, v in self.kisi_vars.items():
                    if k != "Varsayılan" and v.get():
                        v.set(0)
            elif kisi != "Varsayılan" and aktif:
                # Başka bir kişi seçildiyse Varsayılan'ı kapat
                if "Varsayılan" in self.kisi_vars and self.kisi_vars["Varsayılan"].get():
                    self.kisi_vars["Varsayılan"].set(0)

            if aktif and kisi not in self.kisi_sirasi:
                self.kisi_sirasi.append(kisi)
            elif not aktif and kisi in self.kisi_sirasi:
                self.kisi_sirasi.remove(kisi)

            target_bg = (BG_AKTIF_HOVER if anim_data["is_hover"] else BG_AKTIF) if aktif else (BG_PASIF_HOVER if anim_data["is_hover"] else BG_PASIF)
            target_border = (BORDER_AKTIF if not anim_data["is_hover"] else "#e11d48") if aktif else (BORDER_PASIF if not anim_data["is_hover"] else "#223d5e")

            kart.configure(bg=target_bg, highlightbackground=target_border)
            isim_lbl.configure(
                bg=target_bg,
                fg=C_TEXT if aktif else C_TEXT_MUTED,
                font=("Segoe UI", 10, "bold" if aktif else "normal"),
            )
            pay_lbl.configure(bg=target_bg)
            if sil_btn is not None:
                sil_btn.configure(bg=target_bg)

            # Animasyonu başlat
            if anim_data["anim_id"]:
                try:
                    self.pencere.after_cancel(anim_data["anim_id"])
                except Exception:
                    pass
            anim_data["anim_id"] = self.pencere.after(10, _animasyon_adim)

            self._kisi_sayacini_guncelle()
            self._canli_ozeti_guncelle()

        var.trace_add("write", _durum_degisti)
        self._kisi_sayacini_guncelle()

    def _kisi_sayacini_guncelle(self):
        """Kişi sayacını 'Varsayılan' hariç tutarak gerçek 11 kişi üzerinden hesaplar."""
        gercek_kisiler = [k for k in self.kisi_vars if k != "Varsayılan"]
        toplam = len(gercek_kisiler)
        secili = sum(self.kisi_vars[k].get() > 0 for k in gercek_kisiler)
        varsayilan_aktif = bool(self.kisi_vars.get("Varsayılan", tk.IntVar(value=0)).get())

        if getattr(self, "kisi_sayac_badge", None) and self.kisi_sayac_badge.winfo_exists():
            if varsayilan_aktif and secili == 0:
                self.kisi_sayac_badge.configure(
                    text="Varsayılan",
                    bg="#1e1b4b",
                    fg="#a5b4fc",
                )
            else:
                bg_col = C_CYAN_BG if secili > 0 else "#141c28"
                fg_col = C_CYAN if secili > 0 else "#94a3b8"
                self.kisi_sayac_badge.configure(
                    text=f"{secili} / {toplam} Seçili",
                    bg=bg_col,
                    fg=fg_col,
                )

    def _tum_kisileri_sec(self, deger):
        """Tümünü seç dendiğinde 'Varsayılan' hariç tüm 11 kişiyi seçer."""
        if deger:
            if "Varsayılan" in self.kisi_vars:
                self.kisi_vars["Varsayılan"].set(0)
            for k, var in self.kisi_vars.items():
                if k != "Varsayılan":
                    var.set(1)
        else:
            for var in self.kisi_vars.values():
                var.set(0)

    def _kisi_ekle(self, _event=None):
        isim = " ".join(self.yeni_kisi_var.get().split())
        if not isim or any(isim.casefold() == k.casefold() for k in self.kisiler):
            return
        self.kisiler[isim] = 1.0
        kisileri_kaydet(self.kisiler)
        self._kisi_karti_ekle(isim, baslangic_aktif=True)
        self.yeni_kisi_var.set("")
        self._canli_ozeti_guncelle()

    def _tek_kisi_sil(self, kisi):
        if not messagebox.askyesno(
            "Kişiyi Sil",
            f"'{kisi}' kişi listesinden kaldırılsın mı?",
            parent=self.pencere,
        ):
            return
        self.kisiler.pop(kisi, None)
        self.kisi_vars.pop(kisi, None)
        if kisi in self.kisi_sirasi:
            self.kisi_sirasi.remove(kisi)
        if kisi in self.kisi_kartlari:
            self.kisi_kartlari[kisi]["kart"].destroy()
            self.kisi_kartlari.pop(kisi)
        kisileri_kaydet(self.kisiler)
        self._kisi_sayacini_guncelle()
        self._canli_ozeti_guncelle()

    # =========================================================================
    # SAĞ PANEL: KART 1 - KAYNAK DOSYALAR (VİDEO / HAZIR FRAME SEÇİMİ İLE)
    # =========================================================================
    def _kur_kart_kaynaklar(self):
        self.kaynak_karti = self._kart_iskeleti(self.sag_panel, "1. Kaynak Dosyalar")
        self.kaynak_karti.pack(side="top", fill="both", expand=True, pady=(0, 6))

        # Üst Araç Çubuğu
        ust_cubuk = tk.Frame(self.kaynak_karti, bg=C_CARD, padx=12, pady=6)
        ust_cubuk.pack(side="top", fill="x")

        # Kaynak Tipi Seçimi (Segmented / Radio Butonları)
        tip_frame = tk.Frame(
            ust_cubuk,
            bg="#061220",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#253a52",
            padx=2,
            pady=2,
        )
        tip_frame.pack(side="left")

        self.mod_butonlari = {}
        mod_tanimlari = [
            ("video", "🎬 Video"),
            ("hazir", "🖼️ Frame"),
        ]

        for mod_kodu, baslik in mod_tanimlari:
            btn = tk.Label(
                tip_frame,
                text=baslik,
                bg=C_PRIMARY if self.mod.get() == mod_kodu else "#061220",
                fg="#ffffff" if self.mod.get() == mod_kodu else C_TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                padx=10,
                pady=4,
            )
            btn.pack(side="left")

            def _mod_sec(k=mod_kodu):
                self.mod.set(k)
                self._mod_butonlarini_guncelle()
                self._kaynak_alanini_yenile()
                self._canli_ozeti_guncelle()
                # Video veya Frame butonuna tıklandığında doğrudan dosya/klasör seçiciyi aç
                if k == "video":
                    self._video_sec()
                elif k == "hazir":
                    self._hazir_sec()

            btn.bind("<Button-1>", lambda _e, k=mod_kodu: _mod_sec(k))
            self.mod_butonlari[mod_kodu] = btn

        self.btn_kaynak_ekle = self._dugme_olustur(
            ust_cubuk,
            "+ Video Ekle",
            self._hizli_kaynak_ekle_tiklandi,
            bg=C_PRIMARY,
            hover=C_PRIMARY_HOVER,
            text_color="#ffffff",
            font_size=8,
            padding=(10, 4),
        )
        self.btn_kaynak_ekle.pack(side="left", padx=(8, 0))

        self.tumunu_temizle_btn = self._dugme_olustur(
            ust_cubuk,
            "Listeyi Temizle",
            self._kaynaklari_temizle,
            bg=C_DANGER_BG,
            hover="#4d1b24",
            text_color=C_DANGER,
            font_size=8,
            padding=(8, 4),
        )

        # Kaydırılabilir Video / Kaynak Listesi Konteyneri
        liste_dis = tk.Frame(self.kaynak_karti, bg=C_CARD)
        liste_dis.pack(side="top", fill="both", expand=True, padx=8, pady=(0, 6))

        self.kaynak_canvas = tk.Canvas(liste_dis, bg=C_CARD, highlightthickness=0)
        self.kaynak_canvas._is_inner_scroller = True
        self.kaynak_kaydirma = ttk.Scrollbar(
            liste_dis, orient="vertical", command=self.kaynak_canvas.yview, style=self._scrollbar_stili
        )
        self.kaynak_liste_kapsayici = tk.Frame(self.kaynak_canvas, bg=C_CARD)

        self.kaynak_canvas_window = self.kaynak_canvas.create_window(
            (0, 0), window=self.kaynak_liste_kapsayici, anchor="nw"
        )
        self.kaynak_canvas.configure(yscrollcommand=self.kaynak_kaydirma.set)

        self.kaynak_canvas.pack(side="left", fill="both", expand=True)
        self.kaynak_kaydirma.pack(side="right", fill="y")

        def _on_kaynak_configure(e):
            self.kaynak_canvas.itemconfigure(self.kaynak_canvas_window, width=e.width)

        self.kaynak_liste_kapsayici.bind(
            "<Configure>",
            lambda _e: self.kaynak_canvas.configure(scrollregion=self.kaynak_canvas.bbox("all")),
        )
        self.kaynak_canvas.bind("<Configure>", _on_kaynak_configure)

        tuval_tekerlek_bagla(self.kaynak_canvas, adim_piksel=50)

    def _hizli_kaynak_ekle_tiklandi(self):
        if self.mod.get() == "hazir":
            self._hazir_sec()
        else:
            self._video_sec()

    def _guncelle_kaynak_yukseklik(self):
        """Video veya hazır frame modu değiştiğinde ya da pencere yeniden boyutlandığında liste alanının boyunu dengeler."""
        pass

    def _mod_butonlarini_guncelle(self):
        secili = self.mod.get()
        for k, btn in getattr(self, "mod_butonlari", {}).items():
            aktif = (k == secili)
            btn.configure(
                bg=C_PRIMARY if aktif else "#061220",
                fg="#ffffff" if aktif else C_TEXT_MUTED,
            )
        if hasattr(self, "btn_kaynak_ekle"):
            if secili == "hazir":
                self.btn_kaynak_ekle.configure(text="📂 Frame Klasörü Seç")
            else:
                self.btn_kaynak_ekle.configure(text="+ Video Ekle")

    def _split_butonlari_ekle(self, parent_kart, mevcut_split, on_secim, side="left"):
        """Kaynak kartı içine TRAIN / VAL / TEST seçim butonlarını ekler (yerinde renk günceller, ekranı yenilemez)."""
        split_frame = tk.Frame(parent_kart, bg=C_CARD_ALT)
        split_frame.pack(side=side, padx=6)

        butonlar = []
        split_tanimlari = (
            (SPLIT_TRAIN, "TRAIN", C_TRAIN),
            (SPLIT_VAL, "VAL", C_VAL),
            (SPLIT_TEST, "TEST", C_TEST),
        )

        def _sec(hedef_split):
            for s_kod, s_renk, b_widget in butonlar:
                aktif = (s_kod == hedef_split)
                b_widget.configure(
                    bg=s_renk if aktif else "#181f2a",
                    fg=C_BG if aktif else C_TEXT_MUTED,
                )
            on_secim(hedef_split)

        for split_kodu, split_adi, split_renk in split_tanimlari:
            secili_mi = (mevcut_split == split_kodu)
            btn = tk.Label(
                split_frame,
                text=split_adi,
                bg=split_renk if secili_mi else "#181f2a",
                fg=C_BG if secili_mi else C_TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                padx=10,
                pady=4,
            )
            btn.pack(side="left", padx=2)
            btn.bind("<Button-1>", lambda _e, s=split_kodu: _sec(s))
            butonlar.append((split_kodu, split_renk, btn))

    @staticmethod
    def _kisalt_video_adi(ad: str, max_karakter: int = 42) -> str:
        """Video adındaki YouTube ID ([...]) ve etiketleri temizler, çok uzunsa '...' ile kısaltır."""
        uzanti = Path(ad).suffix
        govde = ad[:-len(uzanti)] if uzanti else ad

        # 1. Köşeli parantez içlerini (YouTube ID vb.) temizle
        govde_temiz = re.sub(r"\s*\[[^\]]+\]\s*", " ", govde)
        govde_temiz = re.sub(r"[\*\?:\"\\/<>\|]", "", govde_temiz)
        govde_temiz = re.sub(r"\s+", " ", govde_temiz).strip()
        govde_temiz = re.sub(r"[\s\.\-_]+$", "", govde_temiz).strip()
        if not govde_temiz:
            govde_temiz = govde

        temiz_tam = f"{govde_temiz}{uzanti}"
        if len(temiz_tam) <= max_karakter:
            return temiz_tam

        kalan = max_karakter - len(uzanti) - 3
        if kalan <= 10:
            return f"{govde_temiz[:max(5, max_karakter - 3)]}...{uzanti}"
        sol = int(kalan * 0.70)
        sag = kalan - sol
        if sag > 0:
            return f"{govde_temiz[:sol]}...{govde_temiz[-sag:]}{uzanti}"
        else:
            return f"{govde_temiz[:sol]}...{uzanti}"

    @staticmethod
    def _ad_hover_bagla(label, tam_ad):
        """Uzun video isimlerinde fare üzerine gelindiğinde tam adı gösteren mini tooltip."""
        tip_ref = [None]

        def _goster(_e):
            if tip_ref[0] or not label.winfo_exists():
                return
            try:
                x = label.winfo_rootx() + 10
                y = label.winfo_rooty() + label.winfo_height() + 4
                tw = tk.Toplevel(label)
                tw.wm_overrideredirect(True)
                tw.wm_geometry(f"+{x}+{y}")
                tw.attributes("-topmost", True)
                box = tk.Frame(
                    tw,
                    bg="#0f172a",
                    bd=1,
                    relief="solid",
                    highlightthickness=1,
                    highlightbackground="#38bdf8",
                )
                box.pack()
                tk.Label(
                    box,
                    text=tam_ad,
                    bg="#0f172a",
                    fg="#f8fafc",
                    font=("Segoe UI", 9, "bold"),
                    padx=10,
                    pady=5,
                ).pack()
                tip_ref[0] = tw
            except Exception:
                pass

        def _gizle(_e):
            if tip_ref[0]:
                try:
                    tip_ref[0].destroy()
                except Exception:
                    pass
                tip_ref[0] = None

        label.bind("<Enter>", _goster)
        label.bind("<Leave>", _gizle)

    def _kaynak_alanini_yenile(self):
        for oge in self.kaynak_liste_kapsayici.winfo_children():
            oge.destroy()

        if self.mod.get() == "hazir":
            adet = len(self.hazir_yollari)
            if hasattr(self, "kaynak_sayac_lbl"):
                self.kaynak_sayac_lbl.configure(text=f"{adet:,} görsel bulundu" if adet else "Klasör seçilmedi")
            if adet:
                self.tumunu_temizle_btn.pack(side="right")
                kutu = tk.Frame(
                    self.kaynak_liste_kapsayici,
                    bg=C_CARD_ALT,
                    bd=1,
                    relief="flat",
                    highlightthickness=1,
                    highlightbackground=C_BORDER,
                    padx=14,
                    pady=16,
                )
                kutu.pack(fill="x", pady=4)
                tk.Label(
                    kutu,
                    text=f"✓  Seçilen klasörde toplam {adet:,} adet görsel işlenmeye hazır.",
                    bg=C_CARD_ALT,
                    fg=C_TEXT,
                    font=("Segoe UI", 10, "bold"),
                ).pack(side="left", fill="x", expand=True)
                degistir_btn = tk.Label(
                    kutu,
                    text="📂 Klasörü Değiştir",
                    bg="#162e45",
                    fg="#38bdf8",
                    font=("Segoe UI", 9, "bold"),
                    cursor="hand2",
                    padx=10,
                    pady=5,
                )
                degistir_btn.pack(side="left", padx=8)
                degistir_btn.bind("<Button-1>", lambda _e: self._hazir_sec())
                self._split_butonlari_ekle(
                    kutu,
                    self.hazir_split,
                    self._hazir_split_ata_yenile,
                )
            else:
                self.tumunu_temizle_btn.pack_forget()
                self._bos_kaynak_kutusu(
                    self.kaynak_liste_kapsayici,
                    "📂  Hazır Frame Klasörü Seçmek İçin Buraya Tıklayın",
                    "Dataset için önceden çıkarılmış fotoğrafların bulunduğu klasörü seçin.",
                    self._hazir_sec,
                )
            return

        # Video Modu
        toplam_video = len(self.video_yollari)
        toplam_tahmin = sum(
            self._video_frame_sayisi_al(v) for v in self.video_yollari
        )
        if hasattr(self, "kaynak_sayac_lbl"):
            self.kaynak_sayac_lbl.configure(
                text=f"{toplam_video} video  ·  ~{toplam_tahmin:,} beklenen frame"
                if toplam_video
                else "Henüz video seçilmedi"
            )

        if not self.video_yollari:
            self.tumunu_temizle_btn.pack_forget()
            self._bos_kaynak_kutusu(
                self.kaynak_liste_kapsayici,
                "🎬  Video Eklemek İçin Buraya Tıklayın veya Sürükleyip Bırakın",
                "Dataset çıkarmak istediğiniz video dosyalarını seçerek ya da sürükleyerek listeye ekleyin.",
                self._video_sec,
            )
            return

        self.tumunu_temizle_btn.pack(side="right")

        # Video Kartları Listesi
        for yol in self.video_yollari:
            kart = tk.Frame(
                self.kaynak_liste_kapsayici,
                bg=C_CARD_ALT,
                bd=1,
                relief="flat",
                highlightthickness=1,
                highlightbackground=C_BORDER,
                padx=14,
                pady=11,
            )
            kart.pack(fill="x", pady=4)

            # 1. Sil Butonu (En sağda sabit)
            sil_btn = tk.Label(
                kart,
                text="✕",
                bg=C_CARD_ALT,
                fg=C_TEXT_DIM,
                font=("Segoe UI", 11, "bold"),
                cursor="hand2",
                padx=8,
            )
            sil_btn.pack(side="right")
            sil_btn.bind("<Enter>", lambda _e, w=sil_btn: w.configure(fg=C_DANGER))
            sil_btn.bind("<Leave>", lambda _e, w=sil_btn: w.configure(fg=C_TEXT_DIM))
            sil_btn.bind("<Button-1>", lambda _e, y=yol: self._video_sil(y))

            # 2. Kırpma Butonu (Sil'in solunda)
            kirp_btn = tk.Label(
                kart,
                text="✂ Kırp",
                bg="#2a1420",
                fg="#fca5a5",
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                padx=11,
                pady=5,
            )
            kirp_btn.pack(side="right", padx=(4, 6))
            kirp_btn.bind(
                "<Button-1>",
                lambda _e, y=yol: video_kirp(self.pencere, y, on_tamamlandi=self._video_kirpildi),
            )

            # 3. Split Seçim Butonları (Train / Val / Test) (Kırp'ın solunda)
            mevcut_split = self.video_splitleri.get(yol, SPLIT_TRAIN)
            self._split_butonlari_ekle(
                kart,
                mevcut_split,
                lambda s, y=yol: self._split_ata_yenile(y, s),
                side="right",
            )

            # 4. Tahmini kare rozeti (Split'in solunda)
            kare = self._video_frame_sayisi_al(yol)
            kare_lbl = tk.Label(
                kart,
                text=f"~{kare:,} frame",
                bg="#260b14",
                fg=C_CYAN,
                font=("Segoe UI", 9, "bold"),
                padx=8,
                pady=4,
            )
            kare_lbl.pack(side="right", padx=(6, 12))
            if not hasattr(self, "_video_kare_rozetleri"):
                self._video_kare_rozetleri = {}
            self._video_kare_rozetleri[yol] = kare_lbl

            # 5. Sol ikon
            tk.Label(
                kart,
                text="🎬",
                bg=C_CARD_ALT,
                fg=C_PRIMARY_HOVER,
                font=("Segoe UI", 13),
            ).pack(side="left", padx=(0, 10))

            # 6. Video dosya adı (Uzun isimler '...' ile kısaltılır, sağdaki butonları asla itmez)
            ad = Path(yol).name
            gorunen_ad = self._kisalt_video_adi(ad, max_karakter=42)
            lbl_ad = tk.Label(
                kart,
                text=gorunen_ad,
                bg=C_CARD_ALT,
                fg=C_TEXT,
                font=("Segoe UI", 10, "bold"),
                anchor="w",
            )
            lbl_ad.pack(side="left", fill="x", expand=True)
            if gorunen_ad != ad:
                self._ad_hover_bagla(lbl_ad, ad)

        # Liste sonuna hızlı video ekleme kutucuğu
        arti_kutu = tk.Frame(
            self.kaynak_liste_kapsayici,
            bg="#061220",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#253a52",
            padx=14,
            pady=9,
            cursor="hand2",
        )
        arti_kutu.pack(fill="x", pady=(6, 4))

        lbl_plus = tk.Label(
            arti_kutu,
            text="+ Başka Video Ekle...",
            bg="#061220",
            fg=C_PRIMARY_HOVER,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        lbl_plus.pack(side="left")

        def _on_plus_enter(_e):
            arti_kutu.config(bg="#0c1d30", highlightbackground=C_PRIMARY)
            lbl_plus.config(bg="#0c1d30", fg="#ffffff")

        def _on_plus_leave(_e):
            arti_kutu.config(bg="#061220", highlightbackground="#253a52")
            lbl_plus.config(bg="#061220", fg=C_PRIMARY_HOVER)

        arti_kutu.bind("<Enter>", _on_plus_enter)
        arti_kutu.bind("<Leave>", _on_plus_leave)
        arti_kutu.bind("<Button-1>", lambda _e: self._video_sec())
        lbl_plus.bind("<Button-1>", lambda _e: self._video_sec())

    def _bos_kaynak_kutusu(self, parent, baslik, alt_bilgi, tiklama_fn):
        kutu = tk.Frame(
            parent,
            bg="#06101c",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground="#3b1422",
            padx=20,
            pady=36,
            cursor="hand2",
        )
        kutu.pack(fill="both", expand=True, pady=4)
        kutu.bind("<Button-1>", lambda _e: tiklama_fn())

        def _on_enter(_e):
            kutu.configure(bg="#0c1d30", highlightbackground=C_PRIMARY)
            l1.configure(bg="#0c1d30", fg="#ffffff")
            if alt_bilgi:
                l2.configure(bg="#0c1d30", fg=C_TEXT)

        def _on_leave(_e):
            kutu.configure(bg="#06101c", highlightbackground="#3b1422")
            l1.configure(bg="#06101c", fg=C_TEXT)
            if alt_bilgi:
                l2.configure(bg="#06101c", fg=C_TEXT_DIM)

        kutu.bind("<Enter>", _on_enter)
        kutu.bind("<Leave>", _on_leave)

        l1 = tk.Label(
            kutu,
            text=baslik,
            bg="#06101c",
            fg=C_TEXT,
            font=("Segoe UI", 12, "bold"),
            cursor="hand2",
        )
        l1.pack(pady=(12, 0))
        l1.bind("<Button-1>", lambda _e: tiklama_fn())
        l1.bind("<Enter>", _on_enter)
        l1.bind("<Leave>", _on_leave)

        if alt_bilgi:
            l2 = tk.Label(
                kutu,
                text=alt_bilgi,
                bg="#06101c",
                fg=C_TEXT_DIM,
                font=("Segoe UI", 9),
                cursor="hand2",
            )
            l2.pack(pady=(6, 12))
            l2.bind("<Button-1>", lambda _e: tiklama_fn())
            l2.bind("<Enter>", _on_enter)
            l2.bind("<Leave>", _on_leave)

    def _video_ham_frame_sayisi_al(self, video_yolu):
        anahtar_ham = (video_yolu, "__raw__")
        if anahtar_ham not in self._video_frame_onbellek:
            return 500  # Arka plan threadi hesaplayana kadar güvenli geçici değer
        return self._video_frame_onbellek[anahtar_ham]

    def _video_frame_sayisi_al(self, video_yolu):
        try:
            aralik = max(1, int(self.frame_araligi.get() or "5"))
        except ValueError:
            aralik = 5
        anahtar = (video_yolu, aralik)
        if anahtar in self._video_frame_onbellek:
            return self._video_frame_onbellek[anahtar]
        ham_toplam = self._video_ham_frame_sayisi_al(video_yolu)
        tahmin = max(1, ham_toplam // aralik)
        # Sadece ham önbelleğe alınmışsa aralık bazlı sonucu kalıcı kaydet
        if (video_yolu, "__raw__") in self._video_frame_onbellek:
            self._video_frame_onbellek[anahtar] = tahmin
        return tahmin

    def _video_frame_sayilarini_arkaplanda_tara(self, yollar):
        """Ağır OpenCV VideoCapture işlemlerini ana GUI thread'ini dondurmadan arka planda çalıştırır."""
        def _isci():
            guncellendi = False
            for y in list(yollar):
                anahtar_ham = (y, "__raw__")
                if anahtar_ham not in self._video_frame_onbellek:
                    try:
                        kare_sayisi = videonun_beklenen_frame_sayisi(y, 1)
                    except Exception:
                        kare_sayisi = 500
                    self._video_frame_onbellek[anahtar_ham] = kare_sayisi
                    guncellendi = True

            if guncellendi:
                def _ui_guncelle():
                    if hasattr(self, "pencere") and self.pencere.winfo_exists():
                        self._aralik_degisti()
                try:
                    self.pencere.after(0, _ui_guncelle)
                except Exception:
                    pass

        threading.Thread(target=_isci, daemon=True).start()

    @staticmethod
    def _kisa_frame_formatla(sayi: int) -> str:
        if sayi >= 1000:
            deger = f"{sayi / 1000:.1f}".rstrip("0").rstrip(".")
            return f"{deger}K ({sayi:,} frame)"
        return f"{sayi:,} frame"

    def _video_sec(self):
        yollar = filedialog.askopenfilenames(
            parent=self.pencere, title="Video Dosyaları Seçin", filetypes=VIDEO_TURLERI
        )
        if yollar:
            self._videolari_listeye_ekle(yollar)

    def _videolari_listeye_ekle(self, yollar):
        yeni_eklenenler = []
        for y in yollar:
            if y not in self.video_yollari:
                self.video_yollari.append(y)
                self.video_splitleri[y] = SPLIT_TRAIN
                yeni_eklenenler.append(y)
        if yeni_eklenenler:
            self.hazir_yollari.clear()
            self.mod.set("video")
            self._mod_butonlarini_guncelle()
            self._kaynak_alanini_yenile()
            self._canli_ozeti_guncelle()
            self._video_frame_sayilarini_arkaplanda_tara(yeni_eklenenler)

    def _dosya_suruklendi(self, yollar):
        """Windows Gezgini'nden sürüklenip bırakılan video, görsel veya klasörleri işler."""
        if not yollar:
            return

        videolar = []
        gorseller = []
        for ham in yollar:
            p = Path(ham)
            if p.is_file():
                ext = p.suffix.lower()
                if ext in VIDEO_UZANTILARI:
                    videolar.append(str(p))
                elif ext in GORSEL_UZANTILARI:
                    gorseller.append(str(p))
            elif p.is_dir():
                for alt in sorted(p.rglob("*")):
                    if alt.is_file():
                        ext = alt.suffix.lower()
                        if ext in VIDEO_UZANTILARI:
                            videolar.append(str(alt))
                        elif ext in GORSEL_UZANTILARI:
                            gorseller.append(str(alt))

        if videolar:
            self._videolari_listeye_ekle(videolar)
            gunluk_yaz(self.parent, f"[BİLGİ] Sürükle-bırak ile {len(videolar)} video eklendi.")
        elif gorseller:
            self.video_yollari.clear()
            for g in gorseller:
                if g not in self.hazir_yollari:
                    self.hazir_yollari.append(g)
            self.mod.set("hazir")
            self._mod_butonlarini_guncelle()
            self._kaynak_alanini_yenile()
            self._canli_ozeti_guncelle()
            gunluk_yaz(self.parent, f"[BİLGİ] Sürükle-bırak ile {len(gorseller)} görsel eklendi.")

    def _video_kirpildi(self, video_yolu):
        """Kırpma sonrası önbellekteki eski frame sayısını temizleyip yeniden tarar."""
        for anahtar in [k for k in self._video_frame_onbellek if k[0] == video_yolu]:
            self._video_frame_onbellek.pop(anahtar, None)
        self._video_frame_sayilarini_arkaplanda_tara([video_yolu])

    def _video_sil(self, yol):
        if yol in self.video_yollari:
            self.video_yollari.remove(yol)
            self.video_splitleri.pop(yol, None)
            self._kaynak_alanini_yenile()
            self._canli_ozeti_guncelle()

    def _split_ata_yenile(self, yol, split_kodu):
        self.video_splitleri[yol] = split_kodu
        self._canli_ozeti_guncelle()

    def _hazir_split_ata_yenile(self, split_kodu):
        self.hazir_split = split_kodu
        self._canli_ozeti_guncelle()

    def _hazir_sec(self):
        klasor = filedialog.askdirectory(parent=self.pencere, title="Hazır Frame Klasörü Seçin")
        if klasor:
            # Klasör taraması büyük klasörlerde donma yapmasın diye thread ile yükleniyor
            def _tara():
                try:
                    bulunanlar = [
                        str(yol)
                        for yol in sorted(Path(klasor).rglob("*"))
                        if yol.suffix.lower() in GORSEL_UZANTILARI
                    ]
                except Exception:
                    bulunanlar = []

                def _ui_bitti():
                    if not (hasattr(self, "pencere") and self.pencere.winfo_exists()):
                        return
                    self.hazir_yollari = bulunanlar
                    if not self.hazir_yollari:
                        messagebox.showerror(
                            "Hata", "Seçilen klasörde desteklenen görsel bulunamadı.", parent=self.pencere
                        )
                    self.video_yollari.clear()
                    self._kaynak_alanini_yenile()
                    self._canli_ozeti_guncelle()

                try:
                    self.pencere.after(0, _ui_bitti)
                except Exception:
                    pass

            threading.Thread(target=_tara, daemon=True).start()

    def _kaynaklari_temizle(self):
        self.video_yollari.clear()
        self.hazir_yollari.clear()
        self.video_splitleri.clear()
        self._video_frame_onbellek.clear()
        self._kaynak_alanini_yenile()
        self._canli_ozeti_guncelle()

    def _sayfayi_sifirla(self):
        """İşlem tamamlandığında kaynak listesini, sayaçları ve butonları sıfırlayarak sayfayı temizler."""
        self.video_yollari.clear()
        self.hazir_yollari.clear()
        self.video_splitleri.clear()
        self._video_frame_onbellek.clear()
        self._kaynak_alanini_yenile()
        if hasattr(self, "alt_ilerleme_cubugu"):
            self.alt_ilerleme_cubugu["value"] = 0
        if hasattr(self, "baslat_dugmesi"):
            self.baslat_dugmesi.configure(
                state="normal",
                text="🚀 Başlat",
            )
        self.durum_ozet_metni.set("✔ İşlem tamamlandı. Sayfa yeni işlem için temizlendi.")
        self._canli_ozeti_guncelle()

    # =========================================================================
    # SAĞ PANEL: KART 2 - ÇIKTI & FORMAT AYARLARI
    # =========================================================================
    def _kur_kart_ayarlar(self):
        kart = self._kart_iskeleti(self.sag_panel, "2. Kayıt Klasörü & Format Ayarları")
        kart.pack(side="bottom", fill="x", pady=(0, 6))
        self.ayarlar_karti = kart

        icerik = tk.Frame(kart, bg=C_CARD, padx=14, pady=10)
        icerik.pack(fill="x")

        # 1. Satır: Hedef Klasör Başlığı ve ZIP Kutucuğu
        hedef_hdr = tk.Frame(icerik, bg=C_CARD)
        hedef_hdr.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))

        tk.Label(
            hedef_hdr,
            text="Kayıt Hedef Klasörü:",
            bg=C_CARD,
            fg=C_TEXT,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        # ZIP Kutucuğu (Büyük, belirgin kırmızı kutu ve geniş tıklama alanı)
        zip_kapsayici = tk.Frame(
            hedef_hdr,
            bg="#061220",
            highlightthickness=1,
            highlightbackground="#253a52",
            padx=10,
            pady=4,
            cursor="hand2",
        )
        zip_kapsayici.pack(side="left", padx=(16, 0))

        zip_canvas = tk.Canvas(
            zip_kapsayici,
            width=22,
            height=22,
            bg="#061220",
            highlightthickness=0,
            bd=0,
            cursor="hand2",
        )
        zip_canvas.pack(side="left", padx=(0, 8))

        zip_lbl = tk.Label(
            zip_kapsayici,
            text="📦 ZIP",
            bg="#061220",
            fg=C_TEXT_MUTED,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
        )
        zip_lbl.pack(side="left")

        def _guncelle_zip_ui():
            zip_canvas.delete("all")
            if self.zip_yap.get():
                zip_kapsayici.configure(bg="#1f0914", highlightbackground="#be123c")
                zip_canvas.configure(bg="#1f0914")
                zip_lbl.configure(bg="#1f0914", fg="#ffffff")
                zip_canvas.create_rectangle(1, 1, 20, 20, outline="#ff4d6d", fill="#be123c", width=1.8)
                zip_canvas.create_line(5, 11, 9, 15, 16, 7, fill="#ffffff", width=2.2, capstyle="round", joinstyle="round")
            else:
                zip_kapsayici.configure(bg="#061220", highlightbackground="#253a52")
                zip_canvas.configure(bg="#061220")
                zip_lbl.configure(bg="#061220", fg=C_TEXT_MUTED)
                zip_canvas.create_rectangle(1, 1, 20, 20, outline="#ff4d6d", fill="#040b15", width=1.6)

        def _toggle_zip(_e=None):
            self.zip_yap.set(not self.zip_yap.get())
            _guncelle_zip_ui()

        for widget in (zip_kapsayici, zip_canvas, zip_lbl):
            widget.bind("<Button-1>", _toggle_zip)

        _guncelle_zip_ui()

        klasor_kutu = tk.Frame(icerik, bg=C_CARD)
        klasor_kutu.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        icerik.grid_columnconfigure(0, weight=1)

        hedef_giris = tk.Entry(
            klasor_kutu,
            textvariable=self.hedef,
            bg="#040b15",
            fg=C_TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            bd=1,
            highlightthickness=1,
            highlightbackground=C_BORDER,
            highlightcolor=C_PRIMARY,
        )
        hedef_giris.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)

        self._dugme_olustur(
            klasor_kutu,
            "📂 Klasör Seç",
            self._hedef_sec,
            bg=C_PRIMARY,
            hover=C_PRIMARY_HOVER,
            font_size=9,
            bold=True,
            padding=(14, 5),
        ).pack(side="right")

        # 2. Satır: Frame Aralığı ve Çıktı Çözünürlüğü (Yan yana 2 Sütun)
        param_kutu = tk.Frame(icerik, bg=C_CARD)
        param_kutu.grid(row=2, column=0, columnspan=2, sticky="ew")
        param_kutu.grid_columnconfigure((0, 1), weight=1)

        # Sütun 1: Frame Aralığı
        p1 = tk.Frame(
            param_kutu,
            bg="#06101c",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
            padx=10,
            pady=8,
        )
        p1.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        tk.Label(
            p1,
            text="Frame Çekim Sıklığı (Aralık):",
            bg="#06101c",
            fg=C_TEXT,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        aralik_satir = tk.Frame(p1, bg="#06101c")
        aralik_satir.pack(fill="x", anchor="w")

        aralik_spin = tk.Spinbox(
            aralik_satir,
            from_=1,
            to=300,
            textvariable=self.frame_araligi,
            bg="#040b15",
            fg=C_TEXT,
            buttonbackground="#091b2e",
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            bd=1,
            highlightthickness=1,
            highlightbackground=C_BORDER,
            highlightcolor=C_PRIMARY,
            justify="center",
            width=10,
        )
        aralik_spin.pack(side="left", ipady=4)

        self.aralik_tahmin_lbl = tk.Label(
            aralik_satir,
            text="Video bekleniyor",
            bg="#06101c",
            fg=C_TEXT_DIM,
            font=("Segoe UI", 9, "bold"),
            padx=10,
        )
        self.aralik_tahmin_lbl.pack(side="left", padx=(8, 0))

        self.frame_araligi.trace_add("write", lambda *_a: self._aralik_degisti())

        # Sütun 2: Çözünürlük Boyutu (Orijinal + Kırmızı Özel Butonu)
        p2 = tk.Frame(
            param_kutu,
            bg="#06101c",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
            padx=10,
            pady=8,
        )
        p2.grid(row=0, column=1, sticky="nsew", padx=(6, 0))

        p2_ust = tk.Frame(p2, bg="#06101c")
        p2_ust.pack(fill="x", pady=(0, 6))

        tk.Label(
            p2_ust,
            text="Çıktı Çözünürlüğü:",
            bg="#06101c",
            fg=C_TEXT,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        self.boyut_ozet_lbl = tk.Label(
            p2_ust,
            text=self.boyut.get(),
            bg=C_CYAN_BG,
            fg=C_CYAN,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=1,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER_ACTIVE,
        )
        self.boyut_ozet_lbl.pack(side="right")

        hap_satir = tk.Frame(p2, bg="#06101c")
        hap_satir.pack(fill="x", pady=(2, 0))

        self._boyut_butonlari = {}
        self._ozel_coz_pop = None
        self._son_ozel_cozunurluk = ("640", "640")

        def _boyut_sec(kod):
            self.boyut.set(kod)
            orijinal_mi = (kod == "Orijinal Boyut")
            gosterim = "Orijinal Boyut" if orijinal_mi else kod.lower().replace("x", "×")
            self.boyut_ozet_lbl.configure(text=gosterim)

            orj_btn = self._boyut_butonlari.get("Orijinal Boyut")
            if orj_btn:
                orj_btn.configure(
                    bg=C_PRIMARY if orijinal_mi else "#040b15",
                    fg="#ffffff" if orijinal_mi else C_TEXT_DIM,
                    highlightbackground=C_PRIMARY_HOVER if orijinal_mi else C_BORDER,
                )

            ozel_btn = self._boyut_butonlari.get("Ozel")
            if ozel_btn:
                ozel_btn.configure(
                    text="Özel" if orijinal_mi else f"Özel ({gosterim})",
                    bg="#040b15" if orijinal_mi else C_PRIMARY,
                    fg=C_TEXT_DIM if orijinal_mi else "#ffffff",
                    highlightbackground=C_BORDER if orijinal_mi else C_PRIMARY_HOVER,
                )

        self._boyut_sec_fn = _boyut_sec

        orj_aktif = (self.boyut.get() == "Orijinal Boyut")
        btn_orijinal = tk.Button(
            hap_satir,
            text="Orijinal",
            command=lambda: _boyut_sec("Orijinal Boyut"),
            bg=C_PRIMARY if orj_aktif else "#040b15",
            activebackground=C_PRIMARY_HOVER,
            activeforeground="#ffffff",
            fg="#ffffff" if orj_aktif else C_TEXT_DIM,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground=C_PRIMARY_HOVER if orj_aktif else C_BORDER,
            cursor="hand2",
            padx=12,
            pady=4,
        )
        btn_orijinal.pack(side="left", padx=(0, 6))
        self._boyut_butonlari["Orijinal Boyut"] = btn_orijinal

        btn_ozel = tk.Button(
            hap_satir,
            text="Özel",
            command=self._ozel_cozunurluk_penceresi_ac,
            bg="#040b15" if orj_aktif else C_PRIMARY,
            activebackground=C_PRIMARY_HOVER,
            activeforeground="#ffffff",
            fg=C_TEXT_DIM if orj_aktif else "#ffffff",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground=C_BORDER if orj_aktif else C_PRIMARY_HOVER,
            cursor="hand2",
            padx=14,
            pady=4,
        )
        btn_ozel.pack(side="left", padx=(0, 4))
        self._boyut_butonlari["Ozel"] = btn_ozel

    def _aralik_degisti(self):
        self._canli_ozeti_guncelle()
        if self.video_yollari and hasattr(self, "kaynak_sayac_lbl"):
            toplam_video = len(self.video_yollari)
            toplam_tahmin = sum(self._video_frame_sayisi_al(v) for v in self.video_yollari)
            self.kaynak_sayac_lbl.configure(
                text=f"{toplam_video} video  ·  ~{toplam_tahmin:,} beklenen frame"
            )
            for v_yol, lbl in getattr(self, "_video_kare_rozetleri", {}).items():
                if lbl.winfo_exists():
                    lbl.configure(text=f"~{self._video_frame_sayisi_al(v_yol):,} frame")

    def _ozel_cozunurluk_penceresi_ac(self):
        pop = tk.Toplevel(self.pencere)
        pop.title("Özel Çözünürlük")
        pop.configure(bg="#06101c")
        pop.resizable(False, False)
        try:
            pop.transient(self.pencere.winfo_toplevel())
        except Exception:
            pass

        # Ekranın ortasına veya butonun hemen yakınına düzgün yerleşim
        pop_w, pop_h = 280, 120
        ozel_btn = self._boyut_butonlari.get("Ozel")
        if ozel_btn and ozel_btn.winfo_exists():
            ozel_btn.update_idletasks()
            bx = ozel_btn.winfo_rootx()
            by = ozel_btn.winfo_rooty()
            bw = max(60, ozel_btn.winfo_width())
            x = max(10, bx + (bw // 2) - (pop_w // 2))
            y = max(10, by - pop_h - 10)
            pop.geometry(f"{pop_w}x{pop_h}+{x}+{y}")
        else:
            pop.geometry(f"{pop_w}x{pop_h}")

        dis = tk.Frame(
            pop,
            bg="#06101c",
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_PRIMARY_HOVER,
            padx=14,
            pady=12,
        )
        dis.pack(fill="both", expand=True)

        ust = tk.Frame(dis, bg="#06101c")
        ust.pack(fill="x", pady=(0, 10))
        tk.Label(
            ust,
            text="Özel Çözünürlük Ayarla",
            bg="#06101c",
            fg=C_TEXT,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        mevcut = self.boyut.get()
        if "x" in mevcut.lower():
            parcalar = mevcut.lower().split("x", 1)
            varsayilan_w, varsayilan_h = parcalar[0].strip(), parcalar[1].strip()
        else:
            varsayilan_w, varsayilan_h = getattr(self, "_son_ozel_cozunurluk", ("640", "640"))

        w_var = tk.StringVar(value=varsayilan_w)
        h_var = tk.StringVar(value=varsayilan_h)

        girdi_satir = tk.Frame(dis, bg="#06101c")
        girdi_satir.pack(fill="x")

        ent_w = tk.Entry(
            girdi_satir,
            textvariable=w_var,
            bg="#040b15",
            fg=C_TEXT,
            insertbackground="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground=C_BORDER,
            highlightcolor=C_PRIMARY_HOVER,
            justify="center",
            width=7,
        )
        ent_w.pack(side="left", ipady=4)

        tk.Label(
            girdi_satir,
            text="×",
            bg="#06101c",
            fg=C_PRIMARY_HOVER,
            font=("Segoe UI", 11, "bold"),
            padx=8,
        ).pack(side="left")

        ent_h = tk.Entry(
            girdi_satir,
            textvariable=h_var,
            bg="#040b15",
            fg=C_TEXT,
            insertbackground="white",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground=C_BORDER,
            highlightcolor=C_PRIMARY_HOVER,
            justify="center",
            width=7,
        )
        ent_h.pack(side="left", ipady=4)

        def _uygula(*_a):
            try:
                w = int(w_var.get().strip())
                h = int(h_var.get().strip())
                if w < 16 or h < 16 or w > 16384 or h > 16384:
                    raise ValueError
            except ValueError:
                messagebox.showerror(
                    "Geçersiz Çözünürlük",
                    "Lütfen genişlik ve yükseklik için 16 ile 16384 arasında geçerli piksel değerleri girin.",
                    parent=pop,
                )
                return
            self._son_ozel_cozunurluk = (str(w), str(h))
            kod = f"{w}x{h}"
            if hasattr(self, "_boyut_sec_fn"):
                self._boyut_sec_fn(kod)
            try:
                pop.destroy()
            except Exception:
                pass

        btn_uygula = tk.Button(
            girdi_satir,
            text="Uygula",
            command=_uygula,
            bg=C_PRIMARY,
            activebackground=C_PRIMARY_HOVER,
            fg="#ffffff",
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=12,
            pady=4,
        )
        btn_uygula.pack(side="right", padx=(8, 0))

        ent_w.bind("<Return>", _uygula)
        ent_h.bind("<Return>", _uygula)
        pop.bind("<Escape>", lambda _e: pop.destroy())
        pop.lift()
        pop.focus_force()
        ent_w.focus_set()
        ent_w.select_range(0, "end")


    def _hedef_sec(self):
        yol = filedialog.askdirectory(parent=self.pencere, title="Kayıt Hedef Klasörünü Seçin")
        if yol:
            self.hedef.set(yol)


    # =========================================================================
    # SABİT ALT BANT: CANLI ÖZET & EYLEM BUTONLARI
    # =========================================================================
    def _kur_alt_eylem_cubugu(self):
        cubuk = tk.Frame(
            self.sag_panel,
            bg=C_CARD_HEADER,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
            padx=12,
            pady=8,
        )
        cubuk.pack(side="bottom", fill="x", pady=(8, 0))
        self.alt_eylem_cubugu = cubuk

        # Sağ Eylem Butonları (Önce sağa sabitle ki asla kırpılmasın)
        sag_butonlar = tk.Frame(cubuk, bg=C_CARD_HEADER)
        sag_butonlar.pack(side="right", padx=(10, 0))
        self.alt_sag_butonlar = sag_butonlar

        self.onizleme_dugmesi = None

        self.baslat_dugmesi = self._dugme_olustur(
            sag_butonlar,
            "🚀 Başlat",
            self._baslat,
            bg=C_PRIMARY,
            hover=C_PRIMARY_HOVER,
            text_color="#ffffff",
            font_size=10,
            bold=True,
            padding=(16, 7),
        )
        self.baslat_dugmesi.pack(side="left")

        # Sol Bilgi Rozeti
        sol_info = tk.Frame(cubuk, bg=C_CARD_HEADER)
        sol_info.pack(side="left", fill="x", expand=True)

        tk.Label(
            sol_info,
            text="GENEL DURUM VE TAHMİNİ DAĞILIM",
            bg=C_CARD_HEADER,
            fg="#ff4d6d",
            font=("Segoe UI", 7, "bold"),
        ).pack(anchor="w")

        tk.Label(
            sol_info,
            textvariable=self.durum_ozet_metni,
            bg=C_CARD_HEADER,
            fg="#ffffff",
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(anchor="w", fill="x", pady=(1, 2))

        self.alt_ilerleme_cubugu = ttk.Progressbar(
            sol_info,
            orient="horizontal",
            mode="determinate",
            maximum=100,
            style=self._progressbar_stili,
        )
        self.alt_ilerleme_cubugu.pack(fill="x", pady=(2, 0))

    # =========================================================================
    # CANLI İSTATİSTİK VE TAHMİN HESAPLAYICI
    # =========================================================================
    def _canli_ozeti_guncelle(self):
        secili_kisiler = [k for k in self.kisi_sirasi if self.kisi_vars[k].get()]
        kisi_sayisi = len(secili_kisiler)

        if self.mod.get() == "hazir":
            toplam_frame = len(self.hazir_yollari)
            kaynak_metni = f"📁 {toplam_frame:,} Hazır Frame"
        else:
            toplam_video = len(self.video_yollari)
            toplam_frame = sum(self._video_frame_sayisi_al(v) for v in self.video_yollari)
            kaynak_metni = f"🎬 {toplam_video} Video ({toplam_frame:,} Frame)"

        if hasattr(self, "aralik_tahmin_lbl") and self.aralik_tahmin_lbl.winfo_exists():
            if toplam_frame > 0:
                self.aralik_tahmin_lbl.configure(
                    text=f"→ ~{self._kisa_frame_formatla(toplam_frame)}",
                    fg=C_TEST,
                )
            else:
                self.aralik_tahmin_lbl.configure(
                    text="Video bekleniyor",
                    fg=C_TEXT_DIM,
                )

        if toplam_frame == 0:
            self.durum_ozet_metni.set("Henüz kaynak video veya görsel seçilmedi.")
            self._kisi_paylarini_sifirla()
            self._canli_dagilim_paneli_guncelle(secili_kisiler, 0, 0, 0, 0)
            return

        # Split dağılım tahminleri
        if self.mod.get() == "hazir":
            tr_sayi = toplam_frame if self.hazir_split == SPLIT_TRAIN else 0
            va_sayi = toplam_frame if self.hazir_split == SPLIT_VAL else 0
            te_sayi = toplam_frame if self.hazir_split == SPLIT_TEST else 0
        else:
            tr_sayi = sum(
                self._video_frame_sayisi_al(v)
                for v in self.video_yollari
                if self.video_splitleri.get(v, SPLIT_TRAIN) == SPLIT_TRAIN
            )
            va_sayi = sum(
                self._video_frame_sayisi_al(v)
                for v in self.video_yollari
                if self.video_splitleri.get(v, SPLIT_TRAIN) == SPLIT_VAL
            )
            te_sayi = sum(
                self._video_frame_sayisi_al(v)
                for v in self.video_yollari
                if self.video_splitleri.get(v, SPLIT_TRAIN) == SPLIT_TEST
            )

        if "Varsayılan" in secili_kisiler:
            kisi_bilgi = "Varsayılan Mod"
        elif kisi_sayisi:
            kisi_bilgi = f"{kisi_sayisi} Kişi Seçili"
        else:
            kisi_bilgi = "Kişi Seçilmedi!"
        metin = (
            f"{kaynak_metni} · 👥 {kisi_bilgi} · "
            f"Train: ~{tr_sayi:,} | Val: ~{va_sayi:,} | Test: ~{te_sayi:,}"
        )
        self.durum_ozet_metni.set(metin)

        # Kişi kartlarındaki tahmini frame rozetlerini güncelle
        if kisi_sayisi > 0:
            if "Varsayılan" in secili_kisiler:
                if "Varsayılan" in self.kisi_kartlari:
                    self.kisi_kartlari["Varsayılan"]["pay"].configure(
                        text=f"~{toplam_frame:,} kare (%100)",
                        fg="#f43f5e",
                    )
                for k in self.kisiler:
                    if k != "Varsayılan" and k in self.kisi_kartlari:
                        self.kisi_kartlari[k]["pay"].configure(text="")
            else:
                if "Varsayılan" in self.kisi_kartlari:
                    self.kisi_kartlari["Varsayılan"]["pay"].configure(text="")
                kotalar = kisi_kotalari_hesapla(toplam_frame, secili_kisiler, self.kisiler)
                for k in self.kisiler:
                    if k in self.kisi_kartlari:
                        if k in kotalar:
                            kisi_kare = kotalar[k]
                            pay_pct = (kisi_kare / toplam_frame * 100.0) if toplam_frame > 0 else 0.0
                            self.kisi_kartlari[k]["pay"].configure(
                                text=f"~{kisi_kare:,} kare (%{pay_pct:.0f})",
                                fg=C_CYAN,
                            )
                        else:
                            self.kisi_kartlari[k]["pay"].configure(text="")
        else:
            self._kisi_paylarini_sifirla()

        self._canli_dagilim_paneli_guncelle(secili_kisiler, toplam_frame, tr_sayi, va_sayi, te_sayi)

    def _kisi_paylarini_sifirla(self):
        for k in self.kisi_kartlari:
            self.kisi_kartlari[k]["pay"].configure(text="")

    # =========================================================================
    # YARDIMCI BİLEŞEN FABRİKALARI
    # =========================================================================
    def _kart_iskeleti(self, parent, baslik_metni):
        cerceve = tk.Frame(
            parent,
            bg=C_CARD,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
        )
        baslik_bari = tk.Frame(cerceve, bg=C_CARD_HEADER, padx=14, pady=8)
        baslik_bari.pack(fill="x")

        tk.Label(
            baslik_bari,
            text=baslik_metni,
            bg=C_CARD_HEADER,
            fg=C_PRIMARY_HOVER,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        return cerceve

    def _dugme_olustur(
        self,
        parent,
        text,
        command,
        bg="#184e77",
        hover="#216c9e",
        fg=C_TEXT,
        text_color=None,
        font_size=9,
        bold=False,
        padding=(10, 5),
    ):
        yazi_rengi = text_color or fg
        btn = tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            activebackground=hover,
            fg=yazi_rengi,
            activeforeground=yazi_rengi,
            font=("Segoe UI", font_size, "bold" if bold else "normal"),
            relief="flat",
            bd=0,
            cursor="hand2",
            takefocus=False,
            padx=padding[0],
            pady=padding[1],
        )
        btn.bind("<Enter>", lambda _e, b=btn, h=hover: b.configure(bg=h))
        btn.bind("<Leave>", lambda _e, b=btn, orig=bg: b.configure(bg=orig))
        return btn

    # =========================================================================
    # BAŞLATMA VE ÖNİZLEME AKIŞI
    # =========================================================================
    def _degerleri_dogrula(self, hedef_zorunlu=True):
        kaynaklar = self.hazir_yollari if self.mod.get() == "hazir" else self.video_yollari
        if not kaynaklar:
            raise ValueError("Lütfen en az bir video dosyası veya hazır frame klasörü seçin.")
        if hedef_zorunlu and not self.hedef.get().strip():
            raise ValueError("Lütfen çıktıların kaydedileceği hedef klasörü seçin.")
        if not any(var.get() for var in self.kisi_vars.values()):
            raise ValueError("Lütfen datasetin dağıtılacağı en az bir kişi seçin.")
        try:
            frame_araligi = int(self.frame_araligi.get())
            if frame_araligi < 1:
                raise ValueError
        except ValueError:
            raise ValueError("Frame sıklığı (aralığı) 1 veya daha büyük bir tam sayı olmalıdır.")

        width = height = None
        if self.boyut.get() != "Orijinal Boyut":
            try:
                width, height = (
                    int(parca) for parca in self.boyut.get().lower().split("x", 1)
                )
            except Exception:
                width = height = None

        return frame_araligi, width, height

    def _ayarlar(self, hedef_zorunlu=True):
        frame_araligi, width, height = self._degerleri_dogrula(hedef_zorunlu=hedef_zorunlu)
        secili = [k for k in self.kisi_sirasi if self.kisi_vars[k].get()]
        hedef_str = self.hedef.get().strip()

        # 'Varsayılan' modu seçiliyse ara/köprü klasör (POYRAZ_X) oluşturma, doğrudan seçilen hedef klasörü kullan
        varsayilan_mod_mu = ("Varsayılan" in secili) or (len(secili) == 0)

        if not hedef_zorunlu:
            cikti_yolu = Path(hedef_str) if hedef_str else Path("")
        elif varsayilan_mod_mu:
            cikti_yolu = Path(hedef_str)
            cikti_yolu.mkdir(parents=True, exist_ok=True)
        else:
            cikti_yolu = benzersiz_cikti_yolu(hedef_str)

        return FrameCekAyarlari(
            mod=self.mod.get(),
            cikti_yolu=cikti_yolu,
            kisiler=secili,
            kisi_agirliklari=dict(self.kisiler),
            video_yollari=list(self.video_yollari),
            hazir_frame_yollari=list(self.hazir_yollari),
            video_splitleri=dict(self.video_splitleri),
            hazir_split=self.hazir_split,
            frame_araligi=frame_araligi,
            width=width,
            height=height,
            bos_txt=self.bos_txt.get(),
            zip_yap=self.zip_yap.get(),
        )

    def _baslat(self):
        try:
            ayarlar = self._ayarlar()
        except (ValueError, tk.TclError) as hata:
            messagebox.showerror("Eksik veya Hatalı Bilgi", str(hata), parent=self.pencere)
            return

        self.baslat_dugmesi.configure(state="disabled", text="⏳  Frame Çekiliyor...")
        self.durum_ozet_metni.set("⏳  İşlem başlatıldı, hazırlanıyor...")
        gunluk_yaz(self.parent, "[FRAME ÇEK] İşlem başlatıldı...")

        def _ilerleme_arayuz(islenen, toplam, mesaj):
            if not self.pencere.winfo_exists():
                return
            oran = int((islenen / max(1, toplam)) * 100)
            self.durum_ozet_metni.set(f"⏳  {mesaj} (%{oran})")
            if hasattr(self, "alt_ilerleme_cubugu"):
                self.alt_ilerleme_cubugu["value"] = oran

        def _ilerleme_cb(islenen, toplam, mesaj):
            try:
                self.pencere.after(0, _ilerleme_arayuz, islenen, toplam, mesaj)
            except Exception:
                pass

        def _arkaplan():
            toplam_kayit = 0
            basarili_kaynak = 0
            hata_mesaji = None
            try:
                sonuc = frame_cek_akisini_calistir(self.parent, ayarlar, ilerleme_cb=_ilerleme_cb)
                if isinstance(sonuc, tuple):
                    toplam_kayit, basarili_kaynak = sonuc
                else:
                    toplam_kayit = sonuc
                    basarili_kaynak = 1 if toplam_kayit > 0 else 0
            except Exception as e:
                hata_mesaji = str(e)
                gunluk_yaz(self.parent, f"[HATA] Frame çekme akışı çöktü: {e}")
            finally:
                def _bitti():
                    if not (hasattr(self, "pencere") and self.pencere.winfo_exists()):
                        return
                    if hasattr(self, "baslat_dugmesi"):
                        self.baslat_dugmesi.configure(
                            state="normal",
                            text="🚀 Başlat",
                        )
                    if hata_mesaji:
                        if hasattr(self, "alt_ilerleme_cubugu"):
                            self.alt_ilerleme_cubugu["value"] = 0
                        self.durum_ozet_metni.set(f"❌ Hata: {hata_mesaji}")
                        messagebox.showerror(
                            "İşlem Hatası",
                            f"Frame çekme işlemi sırasında bir hata oluştu:\n\n{hata_mesaji}",
                            parent=self.pencere,
                        )
                    else:
                        # Sayfayı, video listesini ve göstergeleri hemen temizle / yenile
                        self._sayfayi_sifirla()
                        self.durum_ozet_metni.set(f"✔ Tamamlandı: {toplam_kayit} frame kaydedildi (%100). Sayfa temizlendi.")

                        # Sonraki adıma tek tıkla geçiş (Boru hattı / Pipeline)
                        cevap = messagebox.askyesno(
                            "İşlem Tamamlandı",
                            f"Frame çekme işlemi başarıyla tamamlandı!\n\n"
                            f"İşlenen Kaynak: {basarili_kaynak}\n"
                            f"Kaydedilen Frame: {toplam_kayit}\n"
                            f"Hedef Klasör: {ayarlar.cikti_yolu}\n\n"
                            f"Sayfa temizlendi ve yeni işlem için hazırlandı.\n\n"
                            f"👉 Bu kareleri hemen 'Frame Etiketle' modülüne aktarmak ister misiniz?",
                            parent=self.pencere,
                        )
                        if cevap:
                            try:
                                from etiket_islemleri.frame_etiketle import disaridan_klasor_yukle
                                top_app = self.pencere.winfo_toplevel()
                                disaridan_klasor_yukle(str(ayarlar.cikti_yolu), parent_uygulama=top_app)
                            except Exception as ex:
                                LOGGER.warning("Otomatik frame etiketleye aktarma: %s", ex)

                try:
                    self.pencere.after(0, _bitti)
                except Exception:
                    try:
                        if hasattr(self.parent, "after"):
                            self.parent.after(0, _bitti)
                    except Exception:
                        pass

        threading.Thread(target=_arkaplan, daemon=True).start()

    def _onizleme(self):
        if self._onizleme_pop is not None:
            self._onizleme_pop.kapat()
            self._onizleme_pop = None
        try:
            ayarlar = self._ayarlar(hedef_zorunlu=False)
        except (ValueError, tk.TclError) as hata:
            messagebox.showerror("Önizleme", str(hata), parent=self.pencere)
            return
        onbellek = {
            v: self._video_frame_sayisi_al(v)
            for v in self.video_yollari
            if (v, "__raw__") in self._video_frame_onbellek
        }
        self._onizleme_pop = DatasetDagitimOnizlemePenceresi(
            self.pencere,
            ayarlar,
            anchor_widget=self.onizleme_dugmesi,
            onbellek_frame_sayilari=onbellek,
        )


def arayuzden_calistir(parent=None, secili_kisiler=None):
    if parent is None:
        return False
    FrameCekPaneli(parent, secili_kisiler)
    return True


def main(
    parent=None,
    video_path=None,
    frame_araligi=5,
    folder_manager=None,
    width=None,
    height=None,
    bos_txt_olustur=True,
    **kwargs,
):
    """Eski programatik çağrı imzasını korur."""
    return frame_cek_islem(
        parent,
        video_path,
        frame_araligi,
        folder_manager,
        width,
        height,
        bos_txt_olustur,
    )
