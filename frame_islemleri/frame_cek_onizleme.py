"""Frame Çekme işlemi öncesi kişi bazlı ve video/split dağılımı önizleme penceresi."""

import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from frame_islemleri.frame_cek_akisi import videonun_beklenen_frame_sayisi
from frame_islemleri.split_plani import video_hedeflerini_planla
from ortak.kaydirma import tuval_tekerlek_bagla
from ortak.sabitler import SPLIT_TRAIN

C_BG = "#030712"
C_PANEL = "#06101c"
C_CARD = "#081322"
C_CARD_ALT = "#0b192c"
C_CARD_HEADER = "#0a1728"
C_DETAY_BG = "#06111f"
C_BORDER = "#172b42"
C_BORDER_DETAY = "#12243a"
C_BORDER_ACTIVE = "#be123c"
C_TEXT = "#ffffff"
C_TEXT_MUTED = "#cbd5e1"
C_TEXT_DIM = "#94a3b8"
C_RED = "#be123c"
C_RED_HOVER = "#e11d48"
C_CORAL = "#ff4d6d"
C_CORAL_BG = "#2b0a14"

C_TRAIN = "#38BDF8"
C_VAL = "#A78BFA"
C_TEST = "#34D399"

SPLIT_ROZETLER = {
    "train": ("TRAIN", C_TRAIN, "#082538"),
    "val": ("VAL", C_VAL, "#1d1338"),
    "test": ("TEST", C_TEST, "#072b20"),
}


def _kisi_dagilimini_hesapla(ayarlar, video_adetleri):
    """Gerçek video/split planlamasına göre her kişinin hangi kaynaktan kaç frame alacağını hesaplar."""
    genel_splitler = {"train": 0, "val": 0, "test": 0}
    kisi_sirasi = list(ayarlar.kisiler) if ayarlar.kisiler else ["images"]
    kisi_map = {
        k: {"train": 0, "val": 0, "test": 0, "toplam": 0, "kaynak_detaylari": []}
        for k in kisi_sirasi
    }

    if ayarlar.mod == "hazir":
        hazir_split = getattr(ayarlar, "hazir_split", SPLIT_TRAIN)
        planlar = [("Hazır Görseller", hazir_split, len(ayarlar.hazir_frame_yollari))]
    else:
        planlar = [
            (
                video,
                ayarlar.video_splitleri.get(video, SPLIT_TRAIN),
                video_adetleri.get(video, 0),
            )
            for video in ayarlar.video_yollari
        ]

    dagitim_plani = video_hedeflerini_planla(
        planlar, ayarlar.kisiler, ayarlar.kisi_agirliklari
    )

    for kaynak_yol, hedefler in dagitim_plani:
        kaynak_adi = "Hazır Görseller" if ayarlar.mod == "hazir" else Path(kaynak_yol).name
        kaynak_ikon = "🖼️" if ayarlar.mod == "hazir" else "🎬"
        for kisi, adet, split_adi in hedefler:
            if split_adi not in genel_splitler or adet <= 0:
                continue
            if kisi not in kisi_map:
                kisi_map[kisi] = {
                    "train": 0,
                    "val": 0,
                    "test": 0,
                    "toplam": 0,
                    "kaynak_detaylari": [],
                }
                kisi_sirasi.append(kisi)
            genel_splitler[split_adi] += adet
            kisi_map[kisi][split_adi] += adet
            kisi_map[kisi]["toplam"] += adet
            kisi_map[kisi]["kaynak_detaylari"].append(
                {
                    "kaynak": kaynak_adi,
                    "ikon": kaynak_ikon,
                    "split": split_adi,
                    "adet": adet,
                }
            )

    genel_toplam = sum(genel_splitler.values())
    kisi_satirlari = []
    for kisi in kisi_sirasi:
        veri = kisi_map[kisi]
        yuzde = (veri["toplam"] / genel_toplam * 100.0) if genel_toplam > 0 else 0.0
        kisi_satirlari.append(
            {
                "kisi": kisi,
                "toplam": veri["toplam"],
                "train": veri["train"],
                "val": veri["val"],
                "test": veri["test"],
                "yuzde": yuzde,
                "kaynak_detaylari": veri["kaynak_detaylari"],
            }
        )

    return genel_splitler, kisi_satirlari, genel_toplam


def _oran_barini_ciz(canvas, tr, va, te, toplam):
    """Kişi kartı içindeki Train/Val/Test renkli oran şeridini çizer."""
    if not canvas.winfo_exists():
        return
    w = canvas.winfo_width()
    h = canvas.winfo_height()
    if w <= 1 or toplam <= 0:
        return

    canvas.delete("all")
    x1 = int(w * (tr / toplam))
    x2 = int(w * ((tr + va) / toplam))
    if x1 > 0:
        canvas.create_rectangle(0, 0, x1, h, fill=C_TRAIN, width=0)
    if x2 > x1:
        canvas.create_rectangle(x1, 0, x2, h, fill=C_VAL, width=0)
    if w > x2 and te > 0:
        canvas.create_rectangle(x2, 0, w, h, fill=C_TEST, width=0)


class DatasetDagitimOnizlemePenceresi:
    """Buton üstünde açılan kişi bazlı ve video/split kırılımlı önizleme penceresi."""

    def __init__(self, parent_widget, ayarlar, anchor_widget=None, onbellek_frame_sayilari=None):
        self.parent = parent_widget
        self.ayarlar = ayarlar
        self.anchor_widget = anchor_widget
        self.onbellek = dict(onbellek_frame_sayilari or {})
        self.win = None
        self._ac()

    def _pencereyi_konumlandir(self, win):
        pop_w, pop_h = 520, 490
        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()

        if self.anchor_widget is not None and self.anchor_widget.winfo_exists():
            self.anchor_widget.update_idletasks()
            bx = self.anchor_widget.winfo_rootx()
            by = self.anchor_widget.winfo_rooty()
            bw = max(80, self.anchor_widget.winfo_width())
            x = max(12, min(bx + (bw // 2) - (pop_w // 2), sw - pop_w - 16))
            y = max(12, min(by - pop_h - 10, sh - pop_h - 48))
        else:
            x = max(12, (sw - pop_w) // 2)
            y = max(12, (sh - pop_h) // 2)

        win.geometry(f"{pop_w}x{pop_h}+{x}+{y}")

    def _ac(self):
        try:
            root_parent = self.parent.winfo_toplevel()
        except Exception:
            root_parent = self.parent

        win = tk.Toplevel(root_parent)
        self.win = win
        win.title("Dağılım Önizlemesi")
        win.configure(bg=C_PANEL)
        win.resizable(False, False)
        try:
            win.transient(root_parent)
        except Exception:
            pass
        win.bind("<Escape>", lambda _e: self.kapat())
        self._pencereyi_konumlandir(win)

        dis = tk.Frame(
            win,
            bg=C_PANEL,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER_ACTIVE,
        )
        dis.pack(fill="both", expand=True)

        # Üst Başlık Barı
        ust = tk.Frame(dis, bg=C_CARD_HEADER, padx=14, pady=10)
        ust.pack(fill="x")

        tk.Label(
            ust,
            text="📊  Kişi & Video Dağılım Önizlemesi",
            bg=C_CARD_HEADER,
            fg=C_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        tk.Button(
            ust,
            text="✕",
            command=self.kapat,
            bg=C_CARD_HEADER,
            activebackground="#2a0d18",
            fg=C_TEXT_DIM,
            activeforeground=C_TEXT,
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=6,
            pady=1,
        ).pack(side="right")

        self.govde = tk.Frame(dis, bg=C_PANEL, padx=12, pady=10)
        self.govde.pack(fill="both", expand=True)

        # Alt Bar
        alt_bar = tk.Frame(dis, bg=C_CARD_HEADER, padx=14, pady=8)
        alt_bar.pack(fill="x", side="bottom")

        kaynak_ozet = (
            f"{len(self.ayarlar.hazir_frame_yollari):,} Hazır Görsel"
            if self.ayarlar.mod == "hazir"
            else f"{len(self.ayarlar.video_yollari)} Video · Aralık: {self.ayarlar.frame_araligi}"
        )
        tk.Label(
            alt_bar,
            text=kaynak_ozet,
            bg=C_CARD_HEADER,
            fg=C_TEXT_DIM,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        tk.Button(
            alt_bar,
            text="Kapat",
            command=self.kapat,
            bg=C_RED,
            activebackground=C_RED_HOVER,
            fg=C_TEXT,
            activeforeground=C_TEXT,
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=14,
            pady=4,
        ).pack(side="right")

        win.lift()
        win.focus_force()

        eksik_videolar = [
            v for v in self.ayarlar.video_yollari if v not in self.onbellek
        ] if self.ayarlar.mod != "hazir" else []

        if not eksik_videolar:
            self._hesapla_ve_ciz(self.onbellek)
            return

        yukleniyor = tk.Label(
            self.govde,
            text="⏳  Video frame sayıları hesaplanıyor...",
            bg=C_PANEL,
            fg=C_TRAIN,
            font=("Segoe UI", 10, "bold"),
            justify="center",
        )
        yukleniyor.pack(expand=True)

        def _tara():
            adetler = dict(self.onbellek)
            for v in eksik_videolar:
                try:
                    adetler[v] = videonun_beklenen_frame_sayisi(v, self.ayarlar.frame_araligi)
                except Exception:
                    adetler[v] = 500

            def _ui():
                if not win.winfo_exists():
                    return
                yukleniyor.destroy()
                self._hesapla_ve_ciz(adetler)

            try:
                win.after(0, _ui)
            except Exception:
                pass

        threading.Thread(target=_tara, daemon=True).start()

    def _hesapla_ve_ciz(self, video_adetleri):
        genel_splitler, kisi_satirlari, genel_toplam = _kisi_dagilimini_hesapla(
            self.ayarlar, video_adetleri
        )

        # 1. Genel Özet Şeridi (4 Mini Kutu)
        kpi_row = tk.Frame(self.govde, bg=C_PANEL)
        kpi_row.pack(fill="x", pady=(0, 10))
        for col in range(4):
            kpi_row.columnconfigure(col, weight=1, uniform="kpi")

        def _kpi_kutu(col, baslik, deger, alt, renk):
            kutu = tk.Frame(
                kpi_row,
                bg=C_CARD,
                bd=1,
                relief="flat",
                highlightthickness=1,
                highlightbackground=C_BORDER,
                padx=8,
                pady=6,
            )
            kutu.grid(row=0, column=col, sticky="ew", padx=3)
            tk.Label(kutu, text=baslik, bg=C_CARD, fg=C_TEXT_DIM, font=("Segoe UI", 7, "bold")).pack(anchor="w")
            tk.Label(kutu, text=deger, bg=C_CARD, fg=renk, font=("Segoe UI", 12, "bold")).pack(anchor="w")
            tk.Label(kutu, text=alt, bg=C_CARD, fg=C_TEXT_MUTED, font=("Segoe UI", 7)).pack(anchor="w")

        _kpi_kutu(0, "TOPLAM", f"{genel_toplam:,}", "frame", C_TEXT)

        for col_idx, (anahtar, baslik, renk) in enumerate(
            [("train", "TRAIN", C_TRAIN), ("val", "VAL", C_VAL), ("test", "TEST", C_TEST)],
            start=1,
        ):
            sayi = genel_splitler.get(anahtar, 0)
            pct = (sayi / genel_toplam * 100.0) if genel_toplam > 0 else 0.0
            _kpi_kutu(col_idx, baslik, f"{sayi:,}", f"%{pct:.0f}", renk)

        # 2. Kişi Bazında Düşen Frame Dağılımı Başlığı
        liste_baslik = tk.Frame(self.govde, bg=C_PANEL)
        liste_baslik.pack(fill="x", pady=(0, 6))
        tk.Label(
            liste_baslik,
            text=f"👥  Kişi Bazında Düşen Frame & Video Kırılımı ({len(kisi_satirlari)} Kişi)",
            bg=C_PANEL,
            fg=C_CORAL,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        # 3. Kaydırılabilir Kişi Kartları Listesi
        liste_dis = tk.Frame(
            self.govde,
            bg=C_CARD,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
            padx=6,
            pady=6,
        )
        liste_dis.pack(fill="both", expand=True)

        canvas = tk.Canvas(liste_dis, bg=C_CARD, highlightthickness=0, bd=0)
        scrollbar = ttk.Scrollbar(liste_dis, orient="vertical", command=canvas.yview)
        icerik = tk.Frame(canvas, bg=C_CARD)

        canvas_win = canvas.create_window((0, 0), window=icerik, anchor="nw")
        icerik.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(canvas_win, width=e.width))
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        tuval_tekerlek_bagla(canvas, adim_piksel=56)

        for satir in kisi_satirlari:
            self._kisi_satir_karti_ciz(icerik, satir)

    def _kisi_satir_karti_ciz(self, parent, satir):
        kart = tk.Frame(
            parent,
            bg=C_CARD_ALT,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER,
            padx=10,
            pady=8,
        )
        kart.pack(fill="x", pady=4, padx=2)

        # Üst satır: Kişi Adı + Toplam Frame & Yüzde Rozeti
        ust = tk.Frame(kart, bg=C_CARD_ALT)
        ust.pack(fill="x")

        tk.Label(
            ust,
            text=f"👤  {satir['kisi']}",
            bg=C_CARD_ALT,
            fg=C_TEXT,
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(side="left")

        tk.Label(
            ust,
            text=f"~{satir['toplam']:,} Frame (%{satir['yuzde']:.0f})",
            bg=C_CORAL_BG,
            fg=C_CORAL,
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=2,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=C_BORDER_ACTIVE,
        ).pack(side="right")

        # Orta satır: Kişinin Train / Val / Test dağılım sayıları
        detay_bar = tk.Frame(kart, bg=C_CARD_ALT)
        detay_bar.pack(fill="x", pady=(5, 4))

        for label_metin, deger, renk in (
            ("Train:", satir["train"], C_TRAIN),
            ("Val:", satir["val"], C_VAL),
            ("Test:", satir["test"], C_TEST),
        ):
            tk.Label(
                detay_bar,
                text=f"{label_metin} {deger:,}",
                bg=C_CARD_ALT,
                fg=renk,
                font=("Segoe UI", 8, "bold"),
            ).pack(side="left", padx=(0, 14))

        # Renkli oran çubuğu
        bar_canvas = tk.Canvas(kart, height=5, bg="#040b15", highlightthickness=0, bd=0)
        bar_canvas.pack(fill="x", pady=(0, 6 if satir["kaynak_detaylari"] else 0))
        bar_canvas.bind(
            "<Configure>",
            lambda _e, c=bar_canvas, s=satir: _oran_barini_ciz(
                c, s["train"], s["val"], s["test"], s["toplam"]
            ),
        )

        # Alt bölüm: Hangi videodan / kaynaktan kaç frame geldiğinin kırılımı
        if satir["kaynak_detaylari"]:
            kutu_detay = tk.Frame(
                kart,
                bg=C_DETAY_BG,
                bd=1,
                relief="flat",
                highlightthickness=1,
                highlightbackground=C_BORDER_DETAY,
                padx=8,
                pady=5,
            )
            kutu_detay.pack(fill="x")

            for parca in satir["kaynak_detaylari"]:
                satir_fr = tk.Frame(kutu_detay, bg=C_DETAY_BG)
                satir_fr.pack(fill="x", pady=2)

                rozet_ad, rozet_fg, rozet_bg = SPLIT_ROZETLER.get(
                    parca["split"], ("TRAIN", C_TRAIN, "#082538")
                )

                # Sağdaki frame adedini önce yerleştir (uzun isimlerden etkilenmesin)
                tk.Label(
                    satir_fr,
                    text=f"→ {parca['adet']:,} frame",
                    bg=C_DETAY_BG,
                    fg=rozet_fg,
                    font=("Segoe UI", 8, "bold"),
                ).pack(side="right", padx=(6, 0))

                # Split rozeti
                tk.Label(
                    satir_fr,
                    text=rozet_ad,
                    bg=rozet_bg,
                    fg=rozet_fg,
                    font=("Segoe UI", 7, "bold"),
                    width=5,
                    pady=1,
                    bd=1,
                    relief="flat",
                    highlightthickness=1,
                    highlightbackground=rozet_fg,
                ).pack(side="left", padx=(0, 8))

                kaynak_ad = parca["kaynak"]
                if len(kaynak_ad) > 38:
                    kaynak_ad = kaynak_ad[:35] + "..."
                tk.Label(
                    satir_fr,
                    text=f"{parca['ikon']} {kaynak_ad}",
                    bg=C_DETAY_BG,
                    fg=C_TEXT_MUTED,
                    font=("Segoe UI", 8),
                    anchor="w",
                ).pack(side="left", fill="x", expand=True)

    def kapat(self):
        if self.win is not None:
            try:
                if self.win.winfo_exists():
                    self.win.destroy()
            except Exception:
                pass
            self.win = None
