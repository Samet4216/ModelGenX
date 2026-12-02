"""YouTube video ve playlist indirme modern siber arayüzü."""

import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from arayuz.embedded import create_tk_dialog, create_tk_panel
from arayuz.tema import get_module_theme
from frame_islemleri.video_indir_bulut import BulutSenkronPaneli
from frame_islemleri.video_indir_diyaloglar import PlaylistDetayPenceresi, TekilVideoDetayPenceresi
from frame_islemleri.video_indir_motor import (
    VideoIndirmeMotoru,
    video_bilgisi_al,
    youtube_url_dogrula,
)
from ortak.arayuz import pencereyi_ortala
from ortak.indirme_servisi import indiriciyi_guncelle
from ortak.log import gunluk_yaz
from ortak.ortak_video_gecmisi import OrtakVideoGecmisi

# =============================================================================
# TEMA VE RENK PALETİ (POYRAZ OLED Siyah & Koyu Siber Kırmızı Estetiği)
# =============================================================================
TEMA = get_module_theme("red")
BG_APP = "#030712"          # Saf OLED Siyah Zemin
BG_CARD = "#081322"         # Derin Lacivert Kart Zemin
BG_CARD_ALT = "#0d1c30"     # İç Kart & Girdi Alanı Zemini
BG_CARD_ACTIVE = "#102a4a"  # Seçili Kart Zemini
BG_ENTRY = "#040b15"        # Zifiri Siyah Girdi Kutusu
BORDER = "#172b42"          # Kart Çerçevesi
BORDER_ACTIVE = "#0284c7"   # Vurgulu Çerçeve
BORDER_RED = "#be123c"      # Kırmızı Vurgulu Çerçeve

TEXT = "#ffffff"            # Saf Beyaz Metin
TEXT_MUTED = "#cbd5e1"      # Net Açık Slate Grisi
TEXT_DIM = "#94a3b8"        # İkincil Açıklama Metni

PRIMARY = "#BE123C"         # Canlı Kırmızı / Mercan
PRIMARY_HOVER = "#E11D48"
ACCENT_BLUE = "#38bdf8"     # Gök Mavisi
ACCENT_CYAN = "#00d2ff"     # Neon Camgöbeği
SUCCESS_GREEN = "#10b981"   # Neon Yeşil (Tamamlandı Rengi)
DANGER = "#f43f5e"

ORTAK_GECMIS = OrtakVideoGecmisi()
ORTAK_KAYITLAR = []


SON_AKTIF_PANEL = None
BEKLEYEN_DIS_URLLER = []


def gecmisten_video_indir(url, baslik="", parent_widget=None):
    """İndirme geçmişindeki bir bağlantıyı Video İndirici ekranına döndürerek anında indirmeye başlatır."""
    global SON_AKTIF_PANEL
    url = str(url or "").strip()
    if not url:
        return False
    try:
        if parent_widget is not None:
            top = parent_widget.winfo_toplevel()
            if hasattr(top, "open_item_by_text"):
                top.open_item_by_text("Video İndir")
    except Exception:
        pass
    if SON_AKTIF_PANEL and hasattr(SON_AKTIF_PANEL, "gecmisten_indir_baslat"):
        SON_AKTIF_PANEL.gecmisten_indir_baslat(url, baslik=baslik)
        return True
    return False


def disaridan_kuyruga_ekle(url_listesi, parent_uygulama=None):
    """Dış modüllerden (ör. Video Geçmişi) gelen videoları Video İndirici kuyruğuna aktarır."""
    global SON_AKTIF_PANEL, BEKLEYEN_DIS_URLLER
    if not url_listesi:
        return 0
    BEKLEYEN_DIS_URLLER.extend(url_listesi)
    if parent_uygulama and hasattr(parent_uygulama, "open_item_by_text"):
        parent_uygulama.open_item_by_text("Video İndir")
    if SON_AKTIF_PANEL and hasattr(SON_AKTIF_PANEL, "kuyruk_toplu_ekle"):
        aktar = list(BEKLEYEN_DIS_URLLER)
        BEKLEYEN_DIS_URLLER.clear()
        return SON_AKTIF_PANEL.kuyruk_toplu_ekle(aktar)
    return len(url_listesi)


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    VideoIndiriciPaneli(parent)
    return True


class VideoIndiriciPaneli:
    def __init__(self, parent):
        self.parent = parent
        self.pencere = create_tk_panel(parent)
        self.pencere.title("Video İndirici & Playlist Yöneticisi")
        self.pencere.geometry("1060x720")
        self.pencere.configure(bg=BG_APP)
        pencereyi_ortala(self.pencere, parent)

        self.log = lambda mesaj: gunluk_yaz(self.parent, mesaj)

        # Değişkenler
        self.url_var = tk.StringVar()
        varsayilan_klasor = str(Path.home() / "Downloads" / "ModelGenX_Videolar")
        self.klasor_var = tk.StringVar(value=varsayilan_klasor)
        self.isci_var = tk.StringVar(value="4")
        self.format_secimi = tk.StringVar(value="Orijinal")
        self.ozel_cozunurluk_var = tk.StringVar(value="")

        # Kuyruk ve 4 Paralel Slot İlerleme Durumu
        self.kuyruk = []  # [{"url": ..., "title": ..., "duration": ..., "status": "hazir"}]
        self.aktif_indiriliyor = False
        self._slot_sayisi = 4
        self._slot_durumlari = [
            {"max_oran": 0.0, "baslik": "", "durum": "bekliyor", "reset_job": None}
            for _ in range(self._slot_sayisi)
        ]
        self._slot_widgetlari = []
        self._son_bilgi = None

        self._kur_arayuz()

        global SON_AKTIF_PANEL, BEKLEYEN_DIS_URLLER
        SON_AKTIF_PANEL = self
        if BEKLEYEN_DIS_URLLER:
            aktar = list(BEKLEYEN_DIS_URLLER)
            BEKLEYEN_DIS_URLLER.clear()
            self.kuyruk_toplu_ekle(aktar)

        # Kayitli Supabase oturumu BulutSenkronPaneli tarafindan arka planda geri yuklenir.

    def _kur_arayuz(self):
        ana = tk.Frame(self.pencere, bg=BG_APP, padx=16, pady=12)
        ana.pack(fill="both", expand=True)
        ana.columnconfigure(0, weight=1)

        # =========================================================================
        # ÜST BAR: BULUT SENKRON HAPI
        # =========================================================================
        self.ust_bar = tk.Frame(ana, bg=BG_APP)
        self.ust_bar.pack(fill="x", pady=(0, 6))

        # Sağ: Kompakt Bulut Durumu Butonu (Açılır Akordiyon Tetikleyici)
        self.bulut_acik = False
        self.bulut_durum_metni = tk.StringVar()
        self.bulut_pill = tk.Button(
            self.ust_bar,
            textvariable=self.bulut_durum_metni,
            command=self._bulut_panel_toggle,
            bg="#0d243b" if ORTAK_GECMIS.bagli else "#131b26",
            activebackground="#1b3957",
            fg=ACCENT_CYAN if ORTAK_GECMIS.bagli else TEXT_DIM,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER_ACTIVE if ORTAK_GECMIS.bagli else BORDER,
            cursor="hand2",
            padx=10,
            pady=3,
        )
        self.bulut_pill.pack(side="right")
        self._bulut_pill_guncelle()

        # Ekranın üstünden kayan bağımsız bulut overlay paneli
        self._kur_kayan_bulut_paneli()

        # =========================================================================
        # KART 1: İNDİRME KAYNAĞI, KUYRUK & ÇÖZÜNÜRLÜK AYARLARI
        # =========================================================================
        kart1 = tk.LabelFrame(
            ana,
            text=" 1. Video Bağlantısı & Çözünürlük Seçimi ",
            bg=BG_CARD,
            fg=PRIMARY_HOVER,
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=10,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        kart1.pack(fill="x", pady=(0, 10))
        kart1.columnconfigure(0, weight=1)

        # URL Giriş Satırı
        url_header = tk.Frame(kart1, bg=BG_CARD)
        url_header.pack(fill="x", pady=(0, 4))

        tk.Label(
            url_header,
            text="Video veya Playlist URL'si:",
            bg=BG_CARD,
            fg=TEXT,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        self.tur_rozet = tk.Label(
            url_header,
            text="Bekleniyor",
            bg=BG_ENTRY,
            fg=TEXT_DIM,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=1,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.tur_rozet.pack(side="right")

        url_input_satir = tk.Frame(kart1, bg=BG_CARD)
        url_input_satir.pack(fill="x", pady=(0, 8))
        url_input_satir.columnconfigure(0, weight=1)

        self.url_entry = tk.Entry(
            url_input_satir,
            textvariable=self.url_var,
            bg=BG_ENTRY,
            fg=TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT_CYAN,
        )
        self.url_entry.grid(row=0, column=0, sticky="ew", ipady=5, padx=(0, 6))
        self.url_entry.bind("<Return>", lambda _e: self._kuyruga_ekle())
        self.url_var.trace_add("write", self._url_degisti)

        tk.Button(
            url_input_satir,
            text="📋 Panodan Yapıştır",
            command=self._panodan_yapistir,
            bg="#162e45",
            activebackground="#204363",
            fg=TEXT,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=10,
            pady=4,
        ).grid(row=0, column=1, padx=(0, 4))

        tk.Button(
            url_input_satir,
            text="+ Listeye Ekle",
            command=self._kuyruga_ekle,
            bg="#0284c7",
            activebackground="#0ea5e9",
            fg=TEXT,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=12,
            pady=4,
        ).grid(row=0, column=2)

        # Çözünürlük Hapları Satırı (Parantezsiz & Orijinal Dahil)
        cozunurluk_bar = tk.Frame(kart1, bg=BG_CARD)
        cozunurluk_bar.pack(fill="x", pady=(2, 8))

        tk.Label(
            cozunurluk_bar,
            text="Çözünürlük:",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 8))

        format_secenekleri = [
            ("Orijinal", "🎬 Orijinal"),
        ]

        self.format_butonlari = {}
        for kod, etiket in format_secenekleri:
            secili = (self.format_secimi.get() == kod)
            btn = tk.Button(
                cozunurluk_bar,
                text=etiket,
                command=lambda k=kod: self._format_belirle(k),
                bg=BG_CARD_ACTIVE if secili else BG_ENTRY,
                activebackground=PRIMARY,
                fg=TEXT if secili else TEXT_MUTED,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                bd=1,
                highlightthickness=1,
                highlightbackground=BORDER_RED if secili else BORDER,
                cursor="hand2",
                padx=10,
                pady=3,
            )
            btn.pack(side="left", padx=3)
            self.format_butonlari[kod] = btn

        # Özel Çözünürlük Alanı (Piksel boyutu girişi)
        self.btn_ozel_format = tk.Button(
            cozunurluk_bar,
            text="🎯 Özel:",
            command=self._ozel_format_sec,
            bg=BG_ENTRY,
            activebackground=PRIMARY,
            fg=TEXT_MUTED,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
            cursor="hand2",
            padx=8,
            pady=3,
        )
        self.btn_ozel_format.pack(side="left", padx=(8, 3))

        self.entry_ozel_format = tk.Entry(
            cozunurluk_bar,
            textvariable=self.ozel_cozunurluk_var,
            width=12,
            bg=BG_ENTRY,
            fg=TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 8, "bold"),
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.entry_ozel_format.pack(side="left", padx=(0, 4), ipady=3)
        self.entry_ozel_format.bind("<FocusIn>", lambda _e: self._ozel_format_sec())
        self.entry_ozel_format.bind("<KeyRelease>", lambda _e: self._ozel_format_degisti())

        # Kayıt Klasörü Satırı
        klasor_satir = tk.Frame(kart1, bg=BG_CARD)
        klasor_satir.pack(fill="x", pady=(2, 0))
        klasor_satir.columnconfigure(0, weight=1)

        klasor_girisi = tk.Entry(
            klasor_satir,
            textvariable=self.klasor_var,
            bg=BG_ENTRY,
            fg=TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        klasor_girisi.grid(row=0, column=0, sticky="ew", ipady=5, padx=(0, 6))

        tk.Button(
            klasor_satir,
            text="📂 Klasör Seç",
            command=self._klasor_sec,
            bg="#184e77",
            activebackground="#216c9e",
            fg=TEXT,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=12,
            pady=4,
        ).grid(row=0, column=1)

        # =========================================================================
        # KART 2: VİDEO VE KUYRUK ÖNİZLEMESİ
        # =========================================================================
        self.kart_onizleme = tk.LabelFrame(
            ana,
            text=" 2. İndirme Kuyruğu & Video Önizlemesi ",
            bg=BG_CARD,
            fg=PRIMARY_HOVER,
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=10,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.kart_onizleme.pack(fill="x", pady=(0, 10))

        # Kaydırılabilir Kuyruk Listesi
        self.kuyruk_kapsayici = tk.Frame(self.kart_onizleme, bg=BG_CARD)
        self.kuyruk_kapsayici.pack(fill="x")
        self._kuyruk_gorunumunu_yenile()

        # =========================================================================
        # SABİT ALT BAŞLAT BUTONU (Arka plan kutusuz, doğrudan ekran üzerinde)
        # =========================================================================
        self.baslat_btn = tk.Button(
            ana,
            text="⬇  İndirmeyi Başlat",
            command=self._indirmeyi_tetikle,
            bg=PRIMARY,
            activebackground=PRIMARY_HOVER,
            fg=TEXT,
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=20,
            pady=8,
        )
        self.baslat_btn.pack(side="bottom", anchor="e", pady=(8, 0))

        # =========================================================================
        # KART 3: CANLI İNDİRME MONİTÖRÜ (SABİT İLERLEME & MONOTON PROGRESS)
        # =========================================================================
        kart_monitor = tk.LabelFrame(
            ana,
            text=" 3. Canlı İndirme Monitörü ",
            bg=BG_CARD,
            fg=PRIMARY_HOVER,
            font=("Segoe UI", 10, "bold"),
            padx=16,
            pady=12,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        kart_monitor.pack(fill="both", expand=True, pady=(0, 6))

        self._slot_widgetlari = []
        for s_idx in range(self._slot_sayisi):
            slot_f = tk.Frame(
                kart_monitor,
                bg=BG_CARD_ALT,
                bd=1,
                relief="flat",
                highlightthickness=1,
                highlightbackground=BORDER,
                padx=12,
                pady=8,
            )
            slot_f.pack(fill="x", expand=True, pady=3)

            ust = tk.Frame(slot_f, bg=BG_CARD_ALT)
            ust.pack(fill="x", pady=(0, 5))

            badge = tk.Label(
                ust,
                text=f"T{s_idx + 1}",
                bg="#0a1e33",
                fg=ACCENT_CYAN,
                font=("Consolas", 9, "bold"),
                padx=6,
                pady=1,
            )
            badge.pack(side="left", padx=(0, 8))

            baslik_lbl = tk.Label(
                ust,
                text="Hazır · Bekleniyor...",
                bg=BG_CARD_ALT,
                fg=TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
                anchor="w",
            )
            baslik_lbl.pack(side="left", fill="x", expand=True)

            yuzde_lbl = tk.Label(
                ust,
                text="%0",
                bg=BG_ENTRY,
                fg=ACCENT_CYAN,
                font=("Segoe UI", 9, "bold"),
                width=6,
                bd=1,
                relief="flat",
                highlightthickness=1,
                highlightbackground=BORDER,
            )
            yuzde_lbl.pack(side="right")

            detay_lbl = tk.Label(
                ust,
                text="",
                bg=BG_CARD_ALT,
                fg=TEXT_DIM,
                font=("Segoe UI", 8),
                padx=8,
            )
            detay_lbl.pack(side="right")

            p_canvas = tk.Canvas(
                slot_f,
                height=10,
                bg="#02050b",
                highlightthickness=0,
                bd=0,
            )
            p_canvas.pack(fill="x")
            p_canvas.bind("<Configure>", lambda _e, idx=s_idx: self._slot_bar_ciz(idx))

            self._slot_widgetlari.append({
                "frame": slot_f,
                "badge": badge,
                "baslik": baslik_lbl,
                "detay": detay_lbl,
                "yuzde": yuzde_lbl,
                "canvas": p_canvas,
            })

        # Alt Özet Şeridi
        mon_alt = tk.Frame(kart_monitor, bg=BG_CARD)
        mon_alt.pack(fill="x", pady=(6, 0))

        # Sol taraf boş bırakıldı (İstenen '4 Paralel Thread Kanalı Hazır' gri yazısı kaldırıldı)
        self.detay_lbl = tk.Label(
            mon_alt,
            text="",
            bg=BG_CARD,
            fg=TEXT_DIM,
            font=("Segoe UI", 8),
        )
        self.detay_lbl.pack(side="left")

        self.sayac_lbl = tk.Label(
            mon_alt,
            text="İndirilen: 0  |  Atlanan: 0  |  Hata: 0",
            bg=BG_CARD,
            fg=TEXT_MUTED,
            font=("Segoe UI", 8, "bold"),
        )
        self.sayac_lbl.pack(side="right")

    # =========================================================================
    # FORM & ETKİLEŞİM MANTIĞI
    # =========================================================================
    def _format_belirle(self, secilen):
        self.format_secimi.set(secilen)
        for kod, btn in self.format_butonlari.items():
            aktif = (kod == secilen)
            btn.configure(
                bg=BG_CARD_ACTIVE if aktif else BG_ENTRY,
                fg=TEXT if aktif else TEXT_MUTED,
                highlightbackground=BORDER_RED if aktif else BORDER,
            )
        if hasattr(self, "btn_ozel_format"):
            self.btn_ozel_format.configure(
                bg=BG_ENTRY,
                fg=TEXT_MUTED,
                highlightbackground=BORDER,
            )
        if hasattr(self, "entry_ozel_format"):
            self.entry_ozel_format.configure(highlightbackground=BORDER)
        self._alt_ozeti_guncelle()

    def _ozel_format_sec(self):
        val = self.ozel_cozunurluk_var.get().strip() or "1440p"
        if not self.ozel_cozunurluk_var.get().strip():
            self.ozel_cozunurluk_var.set("1440p")
        self.format_secimi.set(val)
        for _kod, btn in self.format_butonlari.items():
            btn.configure(
                bg=BG_ENTRY,
                fg=TEXT_MUTED,
                highlightbackground=BORDER,
            )
        if hasattr(self, "btn_ozel_format"):
            self.btn_ozel_format.configure(
                bg=BG_CARD_ACTIVE,
                fg=TEXT,
                highlightbackground=BORDER_RED,
            )
        if hasattr(self, "entry_ozel_format"):
            self.entry_ozel_format.configure(highlightbackground=ACCENT_CYAN)
        self._alt_ozeti_guncelle()

    def _ozel_format_degisti(self):
        val = self.ozel_cozunurluk_var.get().strip()
        if val:
            self._ozel_format_sec()

    def _url_degisti(self, *_args):
        url = self.url_var.get().strip().lower()
        if not url:
            self.tur_rozet.configure(text="Bekleniyor", fg=TEXT_DIM, bg=BG_ENTRY)
        elif "list=" in url or "playlist" in url:
            self.tur_rozet.configure(text="📂 Playlist Algılandı", fg="#facc15", bg="#2a1f0a")
        elif "watch?v=" in url or "youtu.be/" in url:
            self.tur_rozet.configure(text="🎬 Tekil Video", fg=SUCCESS_GREEN, bg="#0a2a1b")
        else:
            self.tur_rozet.configure(text="Geçersiz Bağlantı", fg=DANGER, bg="#2a0a10")

    def _panodan_yapistir(self):
        try:
            pano = self.pencere.clipboard_get().strip()
            if pano:
                self.url_var.set(pano)
                # Otomatik kuyruğa ekle
                self._kuyruga_ekle()
        except Exception:
            pass

    def _klasor_sec(self):
        yol = filedialog.askdirectory(parent=self.pencere, title="Kayıt Klasörü Seçin")
        if yol:
            self.klasor_var.set(yol)
            self._alt_ozeti_guncelle()

    def kuyruk_toplu_ekle(self, url_listesi):
        """Dış modüllerden gelen URL listesini kuyruğa ekler ve arka planda bilgilerini çeker."""
        eklenen = 0
        for raw_url in url_listesi:
            url = str(raw_url).strip()
            if not url or not youtube_url_dogrula(url):
                continue
            if any(item["url"] == url for item in self.kuyruk):
                continue
            yeni_oge = {
                "url": url,
                "title": "Bilgi alınıyor...",
                "duration": "",
                "uploader": "",
                "is_playlist": "list=" in url.lower() or "playlist" in url.lower(),
                "count": 1,
                "status": "hazir",
                "entries": [],
            }
            self.kuyruk.append(yeni_oge)
            eklenen += 1

            def _bilgi_cek(oge=yeni_oge):
                try:
                    info = video_bilgisi_al(oge["url"])
                    if info:
                        oge["title"] = info["title"]
                        oge["duration"] = info["duration_str"]
                        oge["uploader"] = info["uploader"]
                        oge["is_playlist"] = info["is_playlist"]
                        oge["count"] = info["count"]
                        oge["entries"] = info.get("entries", [])
                        self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                        self.pencere.after(0, self._alt_ozeti_guncelle)
                except Exception:
                    pass

            threading.Thread(target=_bilgi_cek, daemon=True).start()

        self._kuyruk_gorunumunu_yenile()
        self._alt_ozeti_guncelle()
        if eklenen > 0:
            self.log(f"[AVCI -> İNDİRİCİ] {eklenen} adet onaylı video indirme kuyruğuna aktarıldı.")
        return eklenen

    def gecmisten_indir_baslat(self, url, baslik=""):
        """Ortak geçmişten seçilen bir videoyu kuyruğa ekleyip (zorla_indir=True) indirmeyi hemen başlatır."""
        url = str(url or "").strip()
        if not url or not youtube_url_dogrula(url):
            return
        mevcut = next((item for item in self.kuyruk if item["url"] == url), None)
        if mevcut is not None:
            mevcut["zorla_indir"] = True
            mevcut["status"] = "hazir"
            if baslik and mevcut.get("title") in ("", "Bilgi alınıyor..."):
                mevcut["title"] = baslik
        else:
            yeni_oge = {
                "url": url,
                "title": baslik or "Bilgi alınıyor...",
                "duration": "",
                "uploader": "",
                "is_playlist": False,
                "count": 1,
                "status": "hazir",
                "entries": [],
                "zorla_indir": True,
            }
            self.kuyruk.append(yeni_oge)

            def _bilgi_cek(oge=yeni_oge):
                try:
                    info = video_bilgisi_al(oge["url"])
                    if info:
                        oge["title"] = info["title"]
                        oge["duration"] = info["duration_str"]
                        oge["uploader"] = info["uploader"]
                        self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                        self.pencere.after(0, self._alt_ozeti_guncelle)
                except Exception:
                    pass

            threading.Thread(target=_bilgi_cek, daemon=True).start()

        self._kuyruk_gorunumunu_yenile()
        self._alt_ozeti_guncelle()
        self.log(f"[GEÇMİŞ -> İNDİRİCİ] '{baslik or url}' yeniden indirilmek üzere başlatılıyor...")
        if not self.aktif_indiriliyor:
            self.pencere.after(80, self._indirmeyi_tetikle)

    def yarim_kalanlari_devam_ettir(self, url_listesi):
        """Ortak geçmişteki yarım kalan (pending) videoları topluca kuyruğa ekleyip indirmeyi başlatır."""
        eklenen = 0
        for raw_url in (url_listesi or []):
            url = str(raw_url or "").strip()
            if not url or not youtube_url_dogrula(url):
                continue
            mevcut = next((item for item in self.kuyruk if item["url"] == url), None)
            if mevcut is not None:
                mevcut["zorla_indir"] = True
                mevcut["status"] = "hazir"
                eklenen += 1
                continue
            yeni_oge = {
                "url": url,
                "title": "Bilgi alınıyor...",
                "duration": "",
                "uploader": "",
                "is_playlist": False,
                "count": 1,
                "status": "hazir",
                "entries": [],
                "zorla_indir": True,
            }
            self.kuyruk.append(yeni_oge)
            eklenen += 1

            def _bilgi_cek(oge=yeni_oge):
                try:
                    info = video_bilgisi_al(oge["url"])
                    if info:
                        oge["title"] = info["title"]
                        oge["duration"] = info["duration_str"]
                        oge["uploader"] = info["uploader"]
                        self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                        self.pencere.after(0, self._alt_ozeti_guncelle)
                except Exception:
                    pass

            threading.Thread(target=_bilgi_cek, daemon=True).start()

        self._kuyruk_gorunumunu_yenile()
        self._alt_ozeti_guncelle()
        if eklenen > 0:
            self.log(f"[GEÇMİŞ -> İNDİRİCİ] {eklenen} yarım kalan indirme kuyruğa eklendi ve devam ettiriliyor...")
            if not self.aktif_indiriliyor:
                self.pencere.after(120, self._indirmeyi_tetikle)
        return eklenen

    def _kuyruga_ekle(self):
        url = self.url_var.get().strip()
        if not url:
            return
        if not youtube_url_dogrula(url):
            messagebox.showwarning("Geçersiz Bağlantı", "Lütfen geçerli bir YouTube URL'si girin.", parent=self.pencere)
            return

        # Kuyrukta zaten var mı kontrol et
        if any(item["url"] == url for item in self.kuyruk):
            messagebox.showinfo("Bilgi", "Bu video zaten indirme listesinde ekli.", parent=self.pencere)
            return

        yeni_oge = {
            "url": url,
            "title": "Bilgi alınıyor...",
            "duration": "",
            "uploader": "",
            "is_playlist": "list=" in url.lower() or "playlist" in url.lower(),
            "count": 1,
            "status": "hazir",
            "entries": [],
        }
        self.kuyruk.append(yeni_oge)
        self.url_var.set("")
        self._kuyruk_gorunumunu_yenile()
        self._alt_ozeti_guncelle()

        # Arka planda video bilgilerini (başlık, süre) çek
        def _bilgi_cek(oge=yeni_oge):
            info = video_bilgisi_al(oge["url"])
            if info:
                oge["title"] = info["title"]
                oge["duration"] = info["duration_str"]
                oge["uploader"] = info["uploader"]
                oge["is_playlist"] = info["is_playlist"]
                oge["count"] = info["count"]
                oge["entries"] = info.get("entries", [])
                self._son_bilgi = info
                self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                self.pencere.after(0, self._alt_ozeti_guncelle)

        threading.Thread(target=_bilgi_cek, daemon=True).start()

    def _kuyruktan_cikar(self, url):
        self.kuyruk = [item for item in self.kuyruk if item["url"] != url]
        self._kuyruk_gorunumunu_yenile()
        self._alt_ozeti_guncelle()

    def _kuyruk_gorunumunu_yenile(self):
        for w in self.kuyruk_kapsayici.winfo_children():
            w.destroy()

        if not self.kuyruk:
            kutu = tk.Frame(self.kuyruk_kapsayici, bg=BG_CARD_ALT, padx=16, pady=12, bd=1, relief="flat")
            kutu.pack(fill="x")
            tk.Label(
                kutu,
                text="📂  İndirme kuyruğunda video yok.",
                bg=BG_CARD_ALT,
                fg=TEXT_MUTED,
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")
            return

        for oge in self.kuyruk:
            kart = tk.Frame(
                self.kuyruk_kapsayici,
                bg=BG_CARD_ALT,
                bd=1,
                relief="flat",
                highlightthickness=1,
                highlightbackground=BORDER,
                padx=10,
                pady=6,
            )
            kart.pack(fill="x", pady=2)

            ikon = "📂" if oge["is_playlist"] else "🎬"
            tk.Label(kart, text=ikon, bg=BG_CARD_ALT, font=("Segoe UI", 10)).pack(side="left", padx=(0, 6))

            metin = oge["title"]
            if oge["duration"] and oge["duration"] != "Bilinmiyor":
                metin += f"  ({oge['duration']})"
            if oge["is_playlist"] and oge["count"] > 1:
                metin += f"  [{oge['count']} Video]"

            if oge.get("is_playlist"):
                kart.configure(cursor="hand2")
                lbl_metin = tk.Label(
                    kart,
                    text=metin,
                    bg=BG_CARD_ALT,
                    fg=TEXT,
                    font=("Segoe UI", 9, "bold"),
                    anchor="w",
                    cursor="hand2",
                )
                lbl_metin.pack(side="left", fill="x", expand=True)

                def _on_ent(_e, k=kart, l=lbl_metin):
                    k.configure(bg="#0c2238", highlightbackground=ACCENT_CYAN)
                    l.configure(bg="#0c2238", fg=ACCENT_CYAN)
                def _on_lea(_e, k=kart, l=lbl_metin):
                    k.configure(bg=BG_CARD_ALT, highlightbackground=BORDER)
                    l.configure(bg=BG_CARD_ALT, fg=TEXT)

                kart.bind("<Enter>", _on_ent)
                kart.bind("<Leave>", _on_lea)
                lbl_metin.bind("<Enter>", _on_ent)
                lbl_metin.bind("<Leave>", _on_lea)

                def _tikla(_e=None, item=oge):
                    self._playlist_detay_penceresi_ac(item)

                kart.bind("<Button-1>", _tikla)
                lbl_metin.bind("<Button-1>", _tikla)

                btn_incele = tk.Label(
                    kart,
                    text="👁️ Videoları Gör",
                    bg="#0c253d",
                    fg="#38bdf8",
                    font=("Segoe UI", 8, "bold"),
                    cursor="hand2",
                    padx=8,
                    pady=2,
                    bd=1,
                    relief="flat",
                    highlightthickness=1,
                    highlightbackground="#1d4a75",
                )
                btn_incele.pack(side="left", padx=(4, 6))
                btn_incele.bind("<Button-1>", _tikla)
            else:
                lbl_tekil = tk.Label(
                    kart,
                    text=metin,
                    bg=BG_CARD_ALT,
                    fg=TEXT,
                    font=("Segoe UI", 9, "bold"),
                    anchor="w",
                    cursor="hand2",
                )
                lbl_tekil.pack(side="left", fill="x", expand=True)

                def _tekil_tikla(_e=None, item=oge):
                    self._tekil_video_karti_ac(item)

                lbl_tekil.bind("<Button-1>", _tekil_tikla)

                btn_tekil_gor = tk.Label(
                    kart,
                    text="👁️ Videoyu Gör",
                    bg="#0c253d",
                    fg="#38bdf8",
                    font=("Segoe UI", 8, "bold"),
                    cursor="hand2",
                    padx=8,
                    pady=2,
                    bd=1,
                    relief="flat",
                    highlightthickness=1,
                    highlightbackground="#1d4a75",
                )
                btn_tekil_gor.pack(side="left", padx=(4, 6))
                btn_tekil_gor.bind("<Button-1>", _tekil_tikla)

            # Durum Rozeti
            durum_renkleri = {
                "hazir": (BG_ENTRY, TEXT_DIM, "Kuyrukta"),
                "indiriliyor": ("#0a2540", ACCENT_CYAN, "İndiriliyor..."),
                "tamamlandi": ("#0a2e1d", SUCCESS_GREEN, "✓ Tamamlandı"),
                "hata": ("#2e0a12", DANGER, "Hata"),
            }
            bg_d, fg_d, txt_d = durum_renkleri.get(oge["status"], (BG_ENTRY, TEXT_DIM, "Kuyrukta"))
            tk.Label(
                kart,
                text=txt_d,
                bg=bg_d,
                fg=fg_d,
                font=("Segoe UI", 8, "bold"),
                padx=6,
                pady=1,
            ).pack(side="left", padx=8)

            # Sil Butonu
            sil_btn = tk.Label(
                kart,
                text="✕",
                bg=BG_CARD_ALT,
                fg=TEXT_DIM,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
                padx=4,
            )
            sil_btn.pack(side="right")
            sil_btn.bind("<Enter>", lambda _e, b=sil_btn: b.configure(fg=DANGER))
            sil_btn.bind("<Leave>", lambda _e, b=sil_btn: b.configure(fg=TEXT_DIM))
            sil_btn.bind("<Button-1>", lambda _e, u=oge["url"]: self._kuyruktan_cikar(u))

    def _playlist_detay_penceresi_ac(self, oge):
        """Playlist içindeki videoları, sürelerini, boyutlarını ve linklerini gösteren detay penceresi."""
        PlaylistDetayPenceresi(
            self.pencere,
            oge,
            format_secimi=self.format_secimi.get(),
            on_kuyruktan_cikar=self._kuyruktan_cikar,
        )

    def _tekil_video_karti_ac(self, oge):
        """Tekil video için ekranda kompakt bilgi kartı açar."""
        TekilVideoDetayPenceresi(
            self.pencere,
            oge,
            format_secimi=self.format_secimi.get(),
        )

    def _alt_ozeti_guncelle(self):
        if not hasattr(self, "alt_ozet_lbl"):
            return
        adet = len(self.kuyruk)
        fmt = self.format_secimi.get()
        klasor_adi = Path(self.klasor_var.get()).name or "Downloads"

        if not ORTAK_GECMIS.bagli:
            db_durum = "⚠️ Veritabanı: Çevrimdışı (Giriş Gerekli)"
            db_fg = "#f59e0b"
        else:
            db_durum = "☁️ Veritabanı: Bağlı"
            db_fg = SUCCESS_GREEN

        if adet == 0:
            metin = f"🎬 Kuyruk Boş   ·   Format: {fmt}   ·   Hedef: {klasor_adi}   ·   {db_durum}"
        elif adet == 1:
            baslik = self.kuyruk[0]["title"][:30]
            metin = f"🎬 1 Video: {baslik}   ·   Format: {fmt}   ·   Hedef: {klasor_adi}   ·   {db_durum}"
        else:
            metin = f"🎬 {adet} Video Kuyrukta   ·   Format: {fmt}   ·   Hedef: {klasor_adi}   ·   {db_durum}"

        self.alt_ozet_lbl.configure(text=metin, fg=db_fg if not ORTAK_GECMIS.bagli else ACCENT_CYAN)

    # =========================================================================
    # MONİTÖR & 4 PARALEL THREAD PROGRESS BARLARI
    # =========================================================================
    def _slot_bar_ciz(self, idx):
        if idx < 0 or idx >= len(self._slot_widgetlari):
            return
        w_dict = self._slot_widgetlari[idx]
        slot = self._slot_durumlari[idx]
        canvas = w_dict["canvas"]
        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w <= 1:
            return
        canvas.delete("all")
        oran = slot["max_oran"]
        doluluk = int(w * (max(0.0, min(100.0, oran)) / 100.0))
        if doluluk > 0:
            durum = slot["durum"]
            if durum == "tamamlandi" or oran >= 100.0:
                renk = SUCCESS_GREEN
            elif durum == "isleniyor":
                renk = "#f59e0b"
            elif durum == "hata":
                renk = DANGER
            else:
                renk = ACCENT_BLUE
            canvas.create_rectangle(0, 0, doluluk, h, fill=renk, width=0)

    def _ilerleme_guncelle(self, slot_id, oran, baslik, detay="", durum="indiriliyor"):
        if not self.pencere.winfo_exists() or not self._slot_widgetlari:
            return
        idx = int(slot_id) % self._slot_sayisi
        slot = self._slot_durumlari[idx]
        w_dict = self._slot_widgetlari[idx]

        if slot["reset_job"] is not None:
            try:
                self.pencere.after_cancel(slot["reset_job"])
            except Exception:
                pass
            slot["reset_job"] = None

        if durum == "indiriliyor":
            if baslik != slot["baslik"] or slot["durum"] in ("tamamlandi", "hata", "bekliyor"):
                slot["baslik"] = baslik
                slot["max_oran"] = max(0.0, float(oran))
            else:
                slot["max_oran"] = max(slot["max_oran"], float(oran))
            slot["durum"] = "indiriliyor"
            yuzde_int = min(99, int(round(slot["max_oran"])))
            w_dict["baslik"].configure(text=baslik, fg=TEXT)
            w_dict["yuzde"].configure(text=f"%{yuzde_int}", fg=ACCENT_CYAN)
            w_dict["frame"].configure(highlightbackground=BORDER_ACTIVE)
        elif durum == "isleniyor":
            slot["baslik"] = baslik
            slot["max_oran"] = max(slot["max_oran"], 99.0)
            slot["durum"] = "isleniyor"
            w_dict["baslik"].configure(text=baslik, fg="#fbbf24")
            w_dict["yuzde"].configure(text="%99", fg="#fbbf24")
            w_dict["frame"].configure(highlightbackground="#d97706")
        elif durum == "tamamlandi":
            slot["baslik"] = baslik
            slot["max_oran"] = 100.0
            slot["durum"] = "tamamlandi"
            w_dict["baslik"].configure(text=f"✓ {baslik}", fg=SUCCESS_GREEN)
            w_dict["yuzde"].configure(text="%100", fg=SUCCESS_GREEN)
            w_dict["frame"].configure(highlightbackground=SUCCESS_GREEN)
            slot["reset_job"] = self.pencere.after(1400, lambda i=idx: self._slot_sifirla(i))
        elif durum == "hata":
            slot["baslik"] = baslik
            slot["durum"] = "hata"
            w_dict["baslik"].configure(text=f"✖ {baslik}", fg=DANGER)
            w_dict["yuzde"].configure(text="HATA", fg=DANGER)
            w_dict["frame"].configure(highlightbackground=DANGER)
            slot["reset_job"] = self.pencere.after(2000, lambda i=idx: self._slot_sifirla(i))

        w_dict["detay"].configure(text=detay)
        self._slot_bar_ciz(idx)

    def _slot_sifirla(self, idx):
        if not self.pencere.winfo_exists() or idx >= len(self._slot_widgetlari):
            return
        slot = self._slot_durumlari[idx]
        w_dict = self._slot_widgetlari[idx]
        slot["max_oran"] = 0.0
        slot["baslik"] = ""
        slot["durum"] = "bekliyor"
        slot["reset_job"] = None
        w_dict["baslik"].configure(text="Hazır · Bekleniyor...", fg=TEXT_MUTED)
        w_dict["yuzde"].configure(text="%0", fg=ACCENT_CYAN)
        w_dict["detay"].configure(text="")
        w_dict["frame"].configure(highlightbackground=BORDER)
        self._slot_bar_ciz(idx)

    def _tum_slotlari_sifirla(self):
        for i in range(self._slot_sayisi):
            if self._slot_durumlari[i]["reset_job"] is not None:
                try:
                    self.pencere.after_cancel(self._slot_durumlari[i]["reset_job"])
                except Exception:
                    pass
                self._slot_durumlari[i]["reset_job"] = None
            self._slot_sifirla(i)

    def _sayac_guncelle(self, indirilen=0, atlanan=0, hata=0):
        def _uygula():
            if not self.pencere.winfo_exists() or not hasattr(self, "sayac_lbl"):
                return
            self.sayac_lbl.configure(
                text=f"İndirilen: {indirilen}  |  Atlanan: {atlanan}  |  Hata: {hata}"
            )
        self.pencere.after(0, _uygula)

    # =========================================================================
    # İNDİRME ÇALIŞTIRICI
    # =========================================================================
    def _indirmeyi_tetikle(self):
        # 0. Veritabanı (Supabase) bağlantı kontrolü: Bağlı değilse kesinlikle indirme başlatma!
        if not ORTAK_GECMIS.bagli:
            self.log("[UYARI] Veritabanı bağlantısı yok! İndirme engellendi.")
            self._bulut_panel_ac()
            messagebox.showwarning(
                "Veritabanı Bağlantısı Zorunlu",
                "⚠️ Veritabanına (Supabase) bağlanmadan video indiremezsiniz!\n\n"
                "Ekip içi mükerrer video indirmelerini önlemek ve indirme geçmişini buluta senkronize etmek için veritabanı bağlantısı şarttır.\n\n"
                "Lütfen açılan sağ üstteki bulut panelinden 'Bağlan' butonuna tıklayarak veritabanına bağlanın.",
                parent=self.pencere,
            )
            return

        # URL kutusundaki yeni baglantiyi, kuyrukta eski oge olsa da once ekle.
        if self.url_var.get().strip():
            self._kuyruga_ekle()

        if not self.kuyruk:
            messagebox.showwarning("Kuyruk Boş", "Lütfen indirmek için en az bir video bağlantısı ekleyin.", parent=self.pencere)
            return

        if self.aktif_indiriliyor:
            return

        self.aktif_indiriliyor = True
        self.baslat_btn.configure(state="disabled", text="İndiriliyor...")
        self._sayac_guncelle(0, 0, 0)
        hedef_klasor = self.klasor_var.get().strip()
        format_sec = self.format_secimi.get()
        try:
            isci_sayisi = int(self.isci_var.get() or "4")
        except ValueError:
            isci_sayisi = 4

        def _arka_plan():
            toplam_indirilen = 0
            toplam_atlanan = 0
            toplam_hata = 0
            islenen_ogeler = list(self.kuyruk)

            def _canli_sayac(mevcut_indirilen, mevcut_atlanan, mevcut_hata):
                self._sayac_guncelle(
                    toplam_indirilen + mevcut_indirilen,
                    toplam_atlanan + mevcut_atlanan,
                    toplam_hata + mevcut_hata,
                )

            self.pencere.after(0, self._tum_slotlari_sifirla)
            self.pencere.after(0, lambda: self.detay_lbl.configure(text=f"{isci_sayisi} Paralel Thread Kanalı Aktif"))

            def _ilerleme_koprusu(slot_id, oran, baslik, detay="", durum="indiriliyor"):
                self.pencere.after(0, self._ilerleme_guncelle, slot_id, oran, baslik, detay, durum)

            motor = VideoIndirmeMotoru(
                ortak_gecmis=ORTAK_GECMIS,
                log_fn=self.log,
                ilerleme_fn=_ilerleme_koprusu,
                sayac_fn=_canli_sayac,
            )

            playlist_ogeleri = [o for o in islenen_ogeler if o.get("is_playlist")]
            tekil_ogeler = [o for o in islenen_ogeler if not o.get("is_playlist")]

            for oge in playlist_ogeleri:
                oge["status"] = "indiriliyor"
                self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                try:
                    sonuc = motor.indir(
                        oge["url"],
                        playlist=True,
                        klasor=hedef_klasor,
                        isci_sayisi=isci_sayisi,
                        format_secimi=format_sec,
                    )
                    toplam_indirilen += len(sonuc.indirilenler)
                    toplam_atlanan += len(sonuc.atlananlar)
                    toplam_hata += len(sonuc.hatalilar)
                    oge["status"] = "tamamlandi" if not sonuc.hatalilar else "hata"
                except Exception as e:
                    self.log(f"[HATA] İndirme başarısız: {e}")
                    toplam_hata += 1
                    oge["status"] = "hata"
                self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                self._sayac_guncelle(toplam_indirilen, toplam_atlanan, toplam_hata)

            if tekil_ogeler:
                for o in tekil_ogeler:
                    o["status"] = "indiriliyor"
                self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                tekil_harita = {o["url"]: o for o in tekil_ogeler}

                def _tekil_bitti(link, basarili):
                    if link in tekil_harita:
                        tekil_harita[link]["status"] = "tamamlandi" if basarili else "hata"
                        self.pencere.after(0, self._kuyruk_gorunumunu_yenile)

                try:
                    zorla_urller = {o["url"] for o in tekil_ogeler if o.get("zorla_indir")}
                    sonuc = motor.indir_coklu(
                        [o["url"] for o in tekil_ogeler],
                        klasor=hedef_klasor,
                        isci_sayisi=isci_sayisi,
                        format_secimi=format_sec,
                        on_oge_bitti=_tekil_bitti,
                        zorla_indir_urller=zorla_urller,
                    )
                    toplam_indirilen += len(sonuc.indirilenler)
                    toplam_atlanan += len(sonuc.atlananlar)
                    toplam_hata += len(sonuc.hatalilar)
                except Exception as e:
                    self.log(f"[HATA] Toplu indirme başarısız: {e}")
                    toplam_hata += len(tekil_ogeler)
                    for o in tekil_ogeler:
                        if o.get("status") == "indiriliyor":
                            o["status"] = "hata"

                self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
                self._sayac_guncelle(toplam_indirilen, toplam_atlanan, toplam_hata)

            # Tamamlanan/atlanan eski ogeleri kaldir; hatalari ve bu sirada
            # sonradan eklenen yeni ogeleri yeniden denemek icin kuyrukta tut.
            self.kuyruk = [
                oge for oge in self.kuyruk
                if oge not in islenen_ogeler or oge.get("status") == "hata"
            ]
            self.pencere.after(0, self._kuyruk_gorunumunu_yenile)
            self.pencere.after(0, self._alt_ozeti_guncelle)
            self.pencere.after(0, self._indirme_bitti, toplam_indirilen, toplam_atlanan, toplam_hata)

        threading.Thread(target=_arka_plan, daemon=True).start()

    def _indirme_bitti(self, indirilen, atlanan, hata):
        self.aktif_indiriliyor = False
        self.baslat_btn.configure(state="normal", text="⬇  İndirmeyi Başlat")
        self._sayac_guncelle(indirilen, atlanan, hata)
        self._bulut_gecmisini_yenile(goster=False)
        mesaj = f"İşlem tamamlandı:\n\n• İndirilen: {indirilen}\n• Atlanan: {atlanan}\n• Hata: {hata}\n\nTamam'a bastığınızda modül yeni işlem için sıfırlanacaktır."
        self.log(f"[OK] İşlem tamamlandı: {indirilen} indirildi, {atlanan} atlandı, {hata} hata.")
        messagebox.showinfo("İndirme Tamamlandı", mesaj, parent=self.pencere)
        self._modulu_sifirla()

    def _modulu_sifirla(self):
        """İndirme bittikten sonra modülü tamamen temizleyip yeni işleme hazır hale getirir."""
        self.url_var.set("")
        self.kuyruk.clear()
        self._kuyruk_gorunumunu_yenile()
        self._tum_slotlari_sifirla()
        self._sayac_guncelle(0, 0, 0)
        self._alt_ozeti_guncelle()
        self.baslat_btn.configure(state="normal", text="⬇  İndirmeyi Başlat")
        self.aktif_indiriliyor = False

    # =========================================================================
    # SAĞ ÜSTTEN AŞAĞI DOĞRU AÇILAN BULUT SENKRON KARTI (DROPDOWN OVERLAY)
    # =========================================================================
    def _kur_kayan_bulut_paneli(self):
        """Açılır bulut senkronizasyon panelini başlatır."""
        self.bulut_paneli = BulutSenkronPaneli(
            self.pencere,
            self.bulut_pill,
            self.bulut_durum_metni,
            ORTAK_GECMIS,
            self.log,
            self._indiriciyi_guncelle_tetikle,
        )

    def _bulut_panel_toggle(self):
        self.bulut_paneli.panel_toggle()

    def _bulut_panel_ac(self):
        self.bulut_paneli.panel_ac()

    def _bulut_panel_kapat(self):
        self.bulut_paneli.panel_kapat()

    def _bulut_pill_guncelle(self):
        if hasattr(self, 'bulut_paneli'):
            self.bulut_paneli.pill_guncelle()

    def _bulut_gecmisini_yenile(self, goster=False):
        if hasattr(self, 'bulut_paneli'):
            self.bulut_paneli.gecmisini_yenile(goster)

    def _bulut_gecmisini_ac(self):
        if hasattr(self, 'bulut_paneli'):
            self.bulut_paneli.gecmisini_ac()

    def _bulut_oturumunu_geri_yukle(self):
        if hasattr(self, 'bulut_paneli'):
            self.bulut_paneli.oturumunu_geri_yukle()

    def _indiriciyi_guncelle_tetikle(self):
        self.guncelle_btn.configure(text="⏳ Güncelleniyor...", state="disabled")
        self.log("[SİSTEM] yt-dlp indirme motoru güncelleniyor...")

        def _is():
            basarili = indiriciyi_guncelle()
            def _bitti():
                if basarili:
                    self.guncelle_btn.configure(text="✓ Güncellendi", state="normal", fg=SUCCESS_GREEN)
                    self.log("[OK] yt-dlp başarıyla son sürüme güncellendi.")
                else:
                    self.guncelle_btn.configure(text="✕ Güncelleme Hatası", state="normal", fg=DANGER)
                    self.log("[UYARI] yt-dlp güncellemesi tamamlanamadı.")
                self.pencere.after(3000, lambda: self.guncelle_btn.configure(text="🔄 İndiriciyi Güncelle", fg=TEXT))
            self.pencere.after(0, _bitti)

        threading.Thread(target=_is, daemon=True).start()

    def _onizleme_modalini_ac(self):
        modal = create_tk_dialog(self.pencere)
        modal.title("Video & İndirme Kuyruğu Önizlemesi")
        modal.geometry("680x480")
        modal.configure(bg=BG_CARD)

        icerik = tk.Frame(modal, bg=BG_CARD, padx=20, pady=16)
        icerik.pack(fill="both", expand=True)

        tk.Label(
            icerik,
            text="👁  İndirilecek Videolar & Detaylar",
            bg=BG_CARD,
            fg=TEXT,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(0, 6))

        fmt = self.format_secimi.get()
        klasor = self.klasor_var.get()
        tk.Label(
            icerik,
            text=f"Seçilen Çözünürlük: {fmt}   ·   Kayıt Yolu: {klasor}",
            bg=BG_CARD,
            fg=ACCENT_CYAN,
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 14))

        if not self.kuyruk:
            tk.Label(icerik, text="Henüz indirme kuyruğuna video eklenmedi.", bg=BG_CARD, fg=TEXT_DIM, font=("Segoe UI", 10)).pack(pady=40)
            return

        liste_cerceve = tk.Frame(icerik, bg=BG_ENTRY, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        liste_cerceve.pack(fill="both", expand=True, pady=(0, 12))

        for idx, item in enumerate(self.kuyruk):
            satir = tk.Frame(liste_cerceve, bg=BG_ENTRY, padx=10, pady=8)
            satir.pack(fill="x", pady=1)

            tk.Label(satir, text=f"{idx+1}.", bg=BG_ENTRY, fg=ACCENT_BLUE, font=("Segoe UI", 9, "bold"), width=3).pack(side="left")
            tk.Label(satir, text=item["title"], bg=BG_ENTRY, fg=TEXT, font=("Segoe UI", 9, "bold"), anchor="w").pack(side="left", fill="x", expand=True)
            if item.get("duration") and item.get("duration") != "Bilinmiyor":
                tk.Label(satir, text=item["duration"], bg=BG_CARD_ALT, fg=TEXT_MUTED, font=("Segoe UI", 8), padx=6, pady=1).pack(side="right", padx=6)
            if item.get("uploader"):
                tk.Label(satir, text=item["uploader"], bg=BG_ENTRY, fg=TEXT_DIM, font=("Segoe UI", 8)).pack(side="right")
