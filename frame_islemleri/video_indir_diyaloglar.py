"""Video İndirici modülü için playlist video detayları ve tekil video önizleme kartı diyalogları."""

import threading
import tkinter as tk
import webbrowser
from tkinter import ttk

from frame_islemleri.video_indir_motor import playlist_videolarini_al
from ortak.arayuz import pencereyi_ortala
from ortak.kaydirma import tuval_tekerlek_bagla

BG_APP = "#07131f"
BG_CARD = "#0a1926"
BG_ENTRY = "#040b15"
BORDER = "#142c44"
BORDER_FOCUS = "#38bdf8"
TEXT_MUTED = "#94a3b8"
ACCENT_CYAN = "#38bdf8"
SUCCESS_GREEN = "#10b981"
DANGER_RED = "#ef4444"


def _metni_kisalt(metin: str, maks_uzunluk: int = 52) -> str:
    """Uzun video başlıklarının sağdaki sütunları taşırmaması için sonuna '...' ekler."""
    metin = (metin or "").strip()
    if len(metin) <= maks_uzunluk:
        return metin
    return metin[: maks_uzunluk - 3].rstrip() + "..."


def _panoya_kopyala(widget, metin, buton=None):
    """Verilen metni panoya kopyalar ve varsa buton üzerinde kısa geri bildirim gösterir."""
    try:
        widget.clipboard_clear()
        widget.clipboard_append(metin)
        if buton is not None and buton.winfo_exists():
            eski = buton.cget("text")
            buton.configure(text="✔ Kopyalandı", fg=SUCCESS_GREEN)
            widget.after(1500, lambda: buton.winfo_exists() and buton.configure(text=eski, fg=ACCENT_CYAN))
    except Exception:
        pass


class TekilVideoDetayPenceresi:
    """Tekil video seçildiğinde ekranda açılan kompakt video bilgi kartı."""

    def __init__(self, parent_widget, oge, format_secimi="Orijinal"):
        self.parent = parent_widget
        self.oge = oge
        self.format_secimi = format_secimi

        self.win = tk.Toplevel(self.parent)
        self.win.title("Video Önizleme Kartı")
        self.win.geometry("620x340")
        self.win.minsize(580, 320)
        self.win.configure(bg=BG_APP)
        pencereyi_ortala(self.win, self.parent)
        self.win.transient(self.parent)

        self._kur_arayuz()

    def _kur_arayuz(self):
        oge = self.oge
        win = self.win

        kart = tk.Frame(
            win,
            bg=BG_CARD,
            padx=20,
            pady=18,
            bd=1,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        kart.pack(fill="both", expand=True, padx=16, pady=16)

        # Başlık
        ust = tk.Frame(kart, bg=BG_CARD)
        ust.pack(fill="x", pady=(0, 14))
        tk.Label(ust, text="🎬", font=("Segoe UI", 18), bg=BG_CARD, fg=ACCENT_CYAN).pack(side="left", padx=(0, 10), anchor="n")
        tk.Label(
            ust,
            text=oge.get("title") or "Video Bilgisi",
            font=("Segoe UI", 12, "bold"),
            fg="white",
            bg=BG_CARD,
            wraplength=510,
            justify="left",
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

        # Bilgi Satırları
        bilgi_kutu = tk.Frame(kart, bg=BG_ENTRY, padx=14, pady=12, highlightthickness=1, highlightbackground=BORDER)
        bilgi_kutu.pack(fill="x", pady=(0, 14))

        kanal = oge.get("uploader") or "Bilinmiyor"
        sure = oge.get("duration") or "Bilinmiyor"
        url = oge.get("url") or ""

        for etiket, deger, renk in [
            ("👤 Kanal:", kanal, "#cbd5e1"),
            ("⏱️ Süre:", sure, "#7dd3fc"),
            ("⚙️ Format:", self.format_secimi, SUCCESS_GREEN),
        ]:
            satir = tk.Frame(bilgi_kutu, bg=BG_ENTRY)
            satir.pack(fill="x", pady=3)
            tk.Label(satir, text=etiket, font=("Segoe UI", 10, "bold"), fg=TEXT_MUTED, bg=BG_ENTRY, width=11, anchor="w").pack(side="left")
            tk.Label(satir, text=deger, font=("Segoe UI", 10, "bold"), fg=renk, bg=BG_ENTRY, anchor="w").pack(side="left", fill="x", expand=True)

        # Link Satırı
        link_satir = tk.Frame(bilgi_kutu, bg=BG_ENTRY)
        link_satir.pack(fill="x", pady=(6, 0))
        tk.Label(link_satir, text="🔗 Link:", font=("Segoe UI", 10, "bold"), fg=TEXT_MUTED, bg=BG_ENTRY, width=11, anchor="w").pack(side="left")

        link_lbl = tk.Label(
            link_satir,
            text=_metni_kisalt(url, 48),
            font=("Consolas", 9, "underline"),
            fg=ACCENT_CYAN,
            bg=BG_ENTRY,
            cursor="hand2",
            anchor="w",
        )
        link_lbl.pack(side="left", fill="x", expand=True)
        link_lbl.bind("<Button-1>", lambda _e, u=url: u and webbrowser.open(u))

        btn_kopyala = tk.Button(
            link_satir,
            text="📋 Kopyala",
            font=("Segoe UI", 8, "bold"),
            bg="#0c253d",
            fg=ACCENT_CYAN,
            activebackground="#143963",
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=10,
            pady=3,
        )
        btn_kopyala.configure(command=lambda u=url, b=btn_kopyala: _panoya_kopyala(win, u, b))
        btn_kopyala.pack(side="right", padx=(8, 0))

        # Alt Kapat Butonu
        tk.Button(
            kart,
            text="Kapat",
            font=("Segoe UI", 9, "bold"),
            bg="#162e4a",
            fg="white",
            activebackground="#20456e",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=20,
            pady=6,
            command=win.destroy,
        ).pack(side="bottom", anchor="e")


class PlaylistDetayPenceresi:
    """Playlist içindeki videoları, sürelerini, tahmini boyutlarını ve linklerini alt alta gösteren pencere."""

    def __init__(self, parent_widget, oge, format_secimi="Orijinal", on_kuyruktan_cikar=None):
        self.parent = parent_widget
        self.oge = oge
        self.format_secimi = format_secimi
        self.on_kuyruktan_cikar = on_kuyruktan_cikar

        self.win = tk.Toplevel(self.parent)
        baslik = oge.get("title") or "Playlist"
        if baslik == "Bilgi alınıyor...":
            baslik = "Playlist"
        self.win.title(f"Playlist Video Detayları - {baslik}")
        self.win.geometry("920x600")
        self.win.minsize(760, 440)
        self.win.configure(bg=BG_APP)
        pencereyi_ortala(self.win, self.parent)
        self.win.transient(self.parent)

        self._kur_arayuz()
        self._verileri_yukle()

    def _kur_arayuz(self):
        oge = self.oge
        win = self.win

        # Üst İstatistik Çubuğu (Gereksiz başlık ve boyut etiketi kaldırıldı)
        ust_kart = tk.Frame(win, bg=BG_CARD, padx=16, pady=10, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        ust_kart.pack(fill="x", padx=14, pady=(12, 8))

        stat_bar = tk.Frame(ust_kart, bg=BG_CARD)
        stat_bar.pack(fill="x")

        self.lbl_toplam_video = tk.Label(stat_bar, text=f"🎬 Toplam: {oge.get('count', 0)} Video", font=("Segoe UI", 9, "bold"), fg=ACCENT_CYAN, bg="#071b2e", padx=10, pady=3)
        self.lbl_toplam_video.pack(side="left", padx=(0, 8))

        self.lbl_toplam_sure = tk.Label(stat_bar, text="⏱️ Süre Hesaplanıyor...", font=("Segoe UI", 9, "bold"), fg="#a5f3fc", bg="#071b2e", padx=10, pady=3)
        self.lbl_toplam_sure.pack(side="left")

        # Tablo Başlıkları (Grid ile tam hizalı)
        basliklar_frame = tk.Frame(win, bg="#0a1d30", padx=14, pady=6, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        basliklar_frame.pack(fill="x", padx=14, pady=(0, 2))
        basliklar_frame.columnconfigure(1, weight=1)

        tk.Label(basliklar_frame, text="#", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg="#0a1d30", width=4, anchor="w").grid(row=0, column=0, sticky="w")
        tk.Label(basliklar_frame, text="Video Başlığı & Linki", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg="#0a1d30", anchor="w").grid(row=0, column=1, sticky="ew")
        tk.Label(basliklar_frame, text="Süre", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg="#0a1d30", width=10, anchor="center").grid(row=0, column=2, padx=4)
        tk.Label(basliklar_frame, text="Tahmini Boyut", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg="#0a1d30", width=14, anchor="center").grid(row=0, column=3, padx=4)
        tk.Label(basliklar_frame, text="İşlem", font=("Segoe UI", 9, "bold"), fg=TEXT_MUTED, bg="#0a1d30", width=15, anchor="center").grid(row=0, column=4, padx=(4, 14))

        # Scrollable Alan
        liste_kapsayici = tk.Frame(win, bg=BG_APP)
        liste_kapsayici.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        self.canvas = tk.Canvas(liste_kapsayici, bg=BG_APP, highlightthickness=0, bd=0)
        self.canvas.pack(side="left", fill="both", expand=True)

        self.scrollbar = ttk.Scrollbar(liste_kapsayici, orient="vertical", command=self.canvas.yview)
        self.scrollbar.pack(side="right", fill="y")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.icerik_frame = tk.Frame(self.canvas, bg=BG_APP)
        self.canvas_win = self.canvas.create_window((0, 0), window=self.icerik_frame, anchor="nw")

        def _on_canvas_configure(event):
            self.canvas.itemconfig(self.canvas_win, width=event.width)

        def _on_frame_configure(_event=None):
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))

        self.canvas.bind("<Configure>", _on_canvas_configure)
        self.icerik_frame.bind("<Configure>", _on_frame_configure)

        tuval_tekerlek_bagla(self.canvas, adim_piksel=64)

        # Yükleniyor Göstergesi
        self.lbl_yukleniyor = tk.Label(
            self.icerik_frame,
            text="⏳ Playlistteki videolar taranıyor ve süre/boyut/link bilgileri çekiliyor...\nLütfen bekleyin...",
            font=("Segoe UI", 10, "bold"),
            fg=ACCENT_CYAN,
            bg=BG_APP,
            pady=40,
            justify="center",
        )
        self.lbl_yukleniyor.pack(fill="x")

        # Alt Kapat Butonu
        alt_bar = tk.Frame(win, bg=BG_CARD, padx=14, pady=8, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        alt_bar.pack(fill="x")

        tk.Button(
            alt_bar,
            text="Kapat",
            font=("Segoe UI", 9, "bold"),
            bg="#162e4a",
            fg="white",
            activebackground="#20456e",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=16,
            pady=4,
            command=win.destroy,
        ).pack(side="right")

    def _verileri_yukle(self):
        url = self.oge.get("url", "")

        def _arka_plan():
            try:
                videolar = playlist_videolarini_al(url)
            except Exception:
                videolar = []

            def _arayuzde_goster():
                if not self.win.winfo_exists():
                    return
                self.lbl_yukleniyor.destroy()
                if not videolar:
                    tk.Label(
                        self.icerik_frame,
                        text="❌ Playlist videoları alınamadı veya liste boş.",
                        font=("Segoe UI", 10, "bold"),
                        fg=DANGER_RED,
                        bg=BG_APP,
                        pady=30,
                    ).pack(fill="x")
                    return

                toplam_saniye = sum((v.get("duration") or 0) for v in videolar)
                saat = int(toplam_saniye // 3600)
                dakika = int((toplam_saniye % 3600) // 60)
                saniye = int(toplam_saniye % 60)
                sure_str = f"{saat} sa {dakika} dk {saniye} sn" if saat > 0 else f"{dakika} dk {saniye} sn"
                self.lbl_toplam_sure.config(text=f"⏱️ Toplam: {sure_str}")
                self.lbl_toplam_video.config(text=f"🎬 Toplam: {len(videolar)} Video")

                for idx, v in enumerate(videolar, start=1):
                    satir_bg = "#071726" if idx % 2 == 0 else "#0a1f33"
                    satir = tk.Frame(
                        self.icerik_frame,
                        bg=satir_bg,
                        padx=14,
                        pady=8,
                        bd=1,
                        relief="flat",
                        highlightthickness=1,
                        highlightbackground="#0f2b45",
                    )
                    satir.pack(fill="x", pady=2)
                    satir.columnconfigure(1, weight=1)

                    tk.Label(satir, text=f"{idx:02d}", font=("Consolas", 9, "bold"), fg="#64748b", bg=satir_bg, width=4, anchor="nw").grid(row=0, column=0, sticky="nw", pady=2)

                    # Başlık (Uzunsa sonuna ... ekle) ve Link alt alta
                    bilgi_kolon = tk.Frame(satir, bg=satir_bg)
                    bilgi_kolon.grid(row=0, column=1, sticky="ew", padx=(0, 8))

                    v_baslik = _metni_kisalt(v.get("title", "İsimsiz Video"), 54)
                    v_url = v.get("url", "")
                    tk.Label(bilgi_kolon, text=v_baslik, font=("Segoe UI", 9, "bold"), fg="white", bg=satir_bg, anchor="w").pack(fill="x")

                    link_lbl = tk.Label(
                        bilgi_kolon,
                        text=_metni_kisalt(v_url, 54),
                        font=("Consolas", 8, "underline"),
                        fg=ACCENT_CYAN,
                        bg=satir_bg,
                        anchor="w",
                        cursor="hand2",
                    )
                    link_lbl.pack(fill="x", pady=(2, 0))
                    link_lbl.bind("<Button-1>", lambda _e, u=v_url: u and webbrowser.open(u))

                    tk.Label(satir, text=v.get("duration_str", "--:--"), font=("Consolas", 9), fg="#7dd3fc", bg=satir_bg, width=10, anchor="center").grid(row=0, column=2, padx=4)
                    tk.Label(satir, text=v.get("filesize_str", "--"), font=("Segoe UI", 8, "bold"), fg="#86efac", bg=satir_bg, width=14, anchor="center").grid(row=0, column=3, padx=4)

                    aksiyon_kutu = tk.Frame(satir, bg=satir_bg)
                    aksiyon_kutu.grid(row=0, column=4, padx=4, sticky="e")

                    btn_kopyala = tk.Button(
                        aksiyon_kutu,
                        text="📋",
                        font=("Segoe UI", 8, "bold"),
                        bg="#0c253d",
                        fg=ACCENT_CYAN,
                        activebackground="#143963",
                        activeforeground="white",
                        relief="flat",
                        bd=0,
                        cursor="hand2",
                        padx=6,
                        pady=2,
                    )
                    btn_kopyala.configure(command=lambda u=v_url, b=btn_kopyala: _panoya_kopyala(self.win, u, b))
                    btn_kopyala.pack(side="left", padx=(0, 4))

                    def _tekil_cikar(video_oge=v, s_frame=satir):
                        s_frame.destroy()
                        if self.on_kuyruktan_cikar:
                            self.on_kuyruktan_cikar(video_oge.get("url"))

                    tk.Button(
                        aksiyon_kutu,
                        text="✕ Kaldır",
                        font=("Segoe UI", 8, "bold"),
                        bg="#331418",
                        fg="#fca5a5",
                        activebackground="#501820",
                        activeforeground="white",
                        relief="flat",
                        bd=0,
                        cursor="hand2",
                        padx=8,
                        pady=2,
                        command=_tekil_cikar,
                    ).pack(side="left")

                self.icerik_frame.update_idletasks()
                self.canvas.configure(scrollregion=self.canvas.bbox("all"))

            self.win.after(0, _arayuzde_goster)

        threading.Thread(target=_arka_plan, daemon=True).start()
