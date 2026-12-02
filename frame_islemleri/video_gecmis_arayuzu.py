"""Ortak video geçmişini ModelGen-X siber temalı, ferah kart tasarımı ve kusursuz kaydırma ile gösterir."""

import json
import os
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import cv2
import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from ortak.indirme_servisi import GECMIS_YOLU
from ortak.kaydirma import canvas_tekerlek_kaydir
from ortak.ortak_video_gecmisi import youtube_video_id

# =============================================================================
# EXCEL TARİH GRUPLAMA PALETİ (YUMUŞAK PASTEL TONLAR - AYNI GÜNE AYNI RENK)
# =============================================================================
PASTEL_GUN_RENKLERI = [
    "E8F5E9",  # Soft Mint (Hafif nane yeşili)
    "E3F2FD",  # Soft Sky (Hafif gökyüzü mavisi)
    "FFF8E1",  # Soft Vanilla Amber (Hafif sıcak amber)
    "F3E5F5",  # Soft Lavender (Hafif lavanta)
    "E0F2F1",  # Soft Teal (Hafif turkuaz)
    "FBE9E7",  # Soft Peach (Hafif şeftali)
    "EDE7F6",  # Soft Lilac (Hafif lila)
    "E1F5FE",  # Soft Ice Cyan (Hafif buzul mavisi)
    "F1F8E9",  # Soft Lime (Hafif fıstık)
    "FFF3E0",  # Soft Apricot (Hafif kayısı)
    "E8EAF6",  # Soft Periwinkle (Hafif menekşe mavisi)
    "F5F5F5",  # Soft Pearl Grey (Hafif inci grisi)
]

_VIDEO_SURE_ONBELLEGI = {}


def _video_suresi_al(kayit: dict) -> str:
    """Video süresini kayıttan, yerel dosyalardan veya önbellekten çeker."""
    vid = kayit.get("_vid") or kayit.get("video_id") or youtube_video_id(kayit.get("source_url") or kayit.get("url") or "") or ""
    if vid and vid in _VIDEO_SURE_ONBELLEGI:
        return _VIDEO_SURE_ONBELLEGI[vid]

    # 1. Kayıt içindeki doğrudan süre alanları
    for k in ("duration", "duration_str", "sure", "uzunluk"):
        v = kayit.get(k)
        if v and str(v).strip() and str(v).strip() not in ("-", "Bilinmiyor", "None"):
            res = str(v).strip()
            if vid:
                _VIDEO_SURE_ONBELLEGI[vid] = res
            return res

    # 2. Yerel indirme_gecmisi.json içinde varsa
    try:
        if GECMIS_YOLU.exists():
            gecmis_verisi = json.loads(GECMIS_YOLU.read_text(encoding="utf-8"))
            for item in gecmis_verisi:
                if vid and (vid in (item.get("url") or "") or item.get("video_id") == vid):
                    for k in ("duration", "duration_str", "sure", "uzunluk"):
                        v = item.get(k)
                        if v and str(v).strip() and str(v).strip() not in ("-", "Bilinmiyor"):
                            res = str(v).strip()
                            _VIDEO_SURE_ONBELLEGI[vid] = res
                            return res
    except Exception:
        pass

    # 3. İndirilmiş yerel video dosyalarından OpenCV ile tam süre okuma
    aranacak_dizinler = [
        Path.home() / "Downloads" / "ModelGenX_Videolar",
        Path.home() / "Downloads",
    ]
    if kayit.get("klasor") and Path(kayit["klasor"]).is_dir():
        aranacak_dizinler.insert(0, Path(kayit["klasor"]))

    for dizin in aranacak_dizinler:
        if not dizin.exists():
            continue
        try:
            bulunanlar = []
            if vid:
                bulunanlar = [
                    p for p in (
                        list(dizin.glob(f"*{vid}*.mp4"))
                        + list(dizin.glob(f"*{vid}*.mkv"))
                        + list(dizin.glob(f"*{vid}*.webm"))
                    )
                    if not any(ign in p.name.lower() for ign in (".f140.", ".f299.", ".part", ".ytdl", ".kirpiliyor", ".tmp."))
                ]
            if not bulunanlar:
                baslik_saf = "".join(
                    c for c in (kayit.get("_baslik") or kayit.get("title") or "")[:25]
                    if c.isalnum() or c in (" ", "_", "-")
                ).strip()
                if len(baslik_saf) >= 8:
                    bulunanlar = [
                        p for p in dizin.glob(f"*{baslik_saf}*.mp4")
                        if not any(ign in p.name.lower() for ign in (".f140.", ".f299.", ".part", ".ytdl", ".kirpiliyor", ".tmp."))
                    ]
            if bulunanlar:
                cap = cv2.VideoCapture(str(bulunanlar[0]))
                if cap.isOpened():
                    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
                    total_f = cap.get(cv2.CAP_PROP_FRAME_COUNT)
                    cap.release()
                    if total_f > 0:
                        toplam_sn = int(total_f / fps)
                        m, s = divmod(toplam_sn, 60)
                        h, m = divmod(m, 60)
                        sure_str = f"{h:02d}:{m:02d}:{s:02d}" if h > 0 else f"{m:02d}:{s:02d}"
                        if vid:
                            _VIDEO_SURE_ONBELLEGI[vid] = sure_str
                        return sure_str
        except Exception:
            pass

    return "-"

# =============================================================================
# RENK PALETİ (MODELGEN-X SİBER KOYU TEMA)
# =============================================================================
BG_APP = "#030712"
BG_HEADER = "#081322"
BG_CARD = "#081322"
BG_CARD_HOVER = "#0f233d"
BG_CARD_SELECTED = "#0284c7"
BG_CARD_PENDING = "#19150b"
BG_CARD_PENDING_HOVER = "#261e0d"
BG_CARD_PENDING_SELECTED = "#0284c7"

BG_ENTRY = "#040b15"
BORDER_CARD = "#172b42"
BORDER_HOVER = "#1e4066"
BORDER_SELECTED = "#0284c7"
BORDER_PENDING = "#4d370b"

TEXT = "#f8fafc"
TEXT_MUTED = "#cbd5e1"
TEXT_DIM = "#94a3b8"

ACCENT_CYAN = "#38bdf8"
SUCCESS_GREEN = "#10b981"
SUCCESS_BG = "#06281e"
SUCCESS_BORDER = "#0e4f3a"

WARNING_AMBER = "#fbbf24"
WARNING_BG = "#281d08"
WARNING_BORDER = "#593e0b"

DANGER = "#f43f5e"
DANGER_BG = "#be123c"
DANGER_HOVER = "#e11d48"


def _yerel_gecmisten_sil(video_idleri):
    """Silinen video kimliklerini yerel indirme_gecmisi.json dosyasından da temizler."""
    if not video_idleri or not GECMIS_YOLU.exists():
        return
    try:
        mevcut = json.loads(GECMIS_YOLU.read_text(encoding="utf-8"))
        if not isinstance(mevcut, list):
            return
        yeni = [
            k for k in mevcut
            if not (isinstance(k, dict) and youtube_video_id(k.get("url")) in video_idleri)
        ]
        if len(yeni) != len(mevcut):
            GECMIS_YOLU.write_text(json.dumps(yeni, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def gecmis_penceresini_ac(parent, ortak_gecmis, kayitlar, log_fn, yenile_fn, devam_ettir_fn=None):
    from arayuz.embedded import _panel_host_bul, create_tk_dialog

    host = _panel_host_bul(parent)
    if host is not None and getattr(host.current_panel, "_previous_panel", None) is not None:
        try:
            host.current_panel.close_panel()
        except Exception:
            pass

    pencere = create_tk_dialog(parent)
    pencere.title("İndirme Geçmişi (Ortak Veritabanı)")
    pencere.geometry("1280x640")
    pencere.configure(bg=BG_APP)

    ana = tk.Frame(pencere, bg=BG_APP, padx=16, pady=12)
    ana.pack(fill="both", expand=True)

    def _onceki_ekrana_don():
        if hasattr(pencere, "close_panel"):
            pencere.close_panel()
        elif hasattr(pencere, "destroy"):
            pencere.destroy()

    if not ortak_gecmis.bagli:
        bos_kart = tk.Frame(ana, bg=BG_HEADER, highlightbackground=BORDER_CARD, highlightthickness=1, padx=30, pady=40)
        bos_kart.pack(fill="both", expand=True)
        tk.Label(
            bos_kart,
            text="☁️  Önce Ortak Veritabanına Bağlanın",
            bg=BG_HEADER,
            fg=TEXT,
            font=("Segoe UI", 13, "bold"),
        ).pack(pady=(20, 6))
        tk.Label(
            bos_kart,
            text="Sağ üstteki 'Bulut' panelinden Supabase hesabınızla giriş yaparak ortak geçmişi görüntüleyebilirsiniz.",
            bg=BG_HEADER,
            fg=TEXT_DIM,
            font=("Segoe UI", 10),
        ).pack()
        return pencere

    tum_kayitlar = []

    def _kayitlari_zenginlestir(ham_liste):
        sonuc = []
        for k in (ham_liste or []):
            vid = k.get("video_id") or youtube_video_id(k.get("source_url") or k.get("url") or "") or ""
            tam_link = k.get("source_url") or k.get("url") or (f"https://www.youtube.com/watch?v={vid}" if vid else "")
            kisa_link = f"https://youtu.be/{vid}" if vid else (tam_link or "-")
            ham_baslik = (k.get("title") or k.get("baslik") or "").strip()
            beklemede = k.get("status") == "pending" or k.get("durum") == "pending"
            if not ham_baslik or ham_baslik == f"Video {vid}":
                gorunen_baslik = f"Yarım Kalan İndirme  [{vid}]" if beklemede else f"YouTube Videosu  [{vid}]"
            else:
                gorunen_baslik = ham_baslik
            zaman_ham = (k.get("completed_at") or k.get("claimed_at") or k.get("tarih") or "")[:19].replace("T", " ")
            coz = k.get("resolution") or k.get("cozumunurluk") or "-"
            sure_val = _video_suresi_al(k)
            sonuc.append({
                **k,
                "_vid": vid,
                "_link": tam_link,
                "_kisa_link": kisa_link,
                "_baslik": gorunen_baslik,
                "_zaman": zaman_ham or "-",
                "_sure": sure_val,
                "_pending": beklemede,
                "_resolution": coz,
            })
        return sonuc

    tum_kayitlar[:] = _kayitlari_zenginlestir(kayitlar)

    secili_idler = set()
    aktif_filtre = tk.StringVar(value="tumu")
    arama_var = tk.StringVar(value="")

    # =========================================================================
    # 1. ÜST ÖZET VE FİLTRE KARTI
    # =========================================================================
    ust_kart = tk.Frame(
        ana,
        bg=BG_HEADER,
        highlightbackground=BORDER_CARD,
        highlightthickness=1,
        padx=14,
        pady=10,
    )
    ust_kart.pack(fill="x", pady=(0, 10))

    sol_ozet = tk.Frame(ust_kart, bg=BG_HEADER)
    sol_ozet.pack(side="left", fill="y")

    btn_ust_geri = tk.Button(
        sol_ozet,
        text="← Video İndir",
        command=_onceki_ekrana_don,
        bg="#132840",
        activebackground="#1e3f63",
        fg=ACCENT_CYAN,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=10,
        pady=3,
        cursor="hand2",
    )
    btn_ust_geri.pack(side="left", padx=(0, 12))

    tk.Label(
        sol_ozet,
        text="☁️  Ortak İndirme Geçmişi",
        bg=BG_HEADER,
        fg=TEXT,
        font=("Segoe UI", 11, "bold"),
    ).pack(side="left", padx=(0, 14))

    rozet_butonlari = {}

    def _filtre_sec(kod):
        yeni_kod = "tumu" if aktif_filtre.get() == kod else kod
        aktif_filtre.set(yeni_kod)
        for k, btn in rozet_butonlari.items():
            secili_mi = (k == yeni_kod)
            if k == "tamam":
                btn.configure(
                    bg="#0a3d2e" if secili_mi else SUCCESS_BG,
                    fg="#4ade80" if secili_mi else SUCCESS_GREEN,
                    highlightthickness=2 if secili_mi else 1,
                    highlightbackground="#22c55e" if secili_mi else SUCCESS_BORDER,
                )
            elif k == "yarim":
                btn.configure(
                    bg="#3d2a0c" if secili_mi else WARNING_BG,
                    fg="#fde047" if secili_mi else WARNING_AMBER,
                    highlightthickness=2 if secili_mi else 1,
                    highlightbackground="#eab308" if secili_mi else WARNING_BORDER,
                )
        kartlari_yeniden_ciz()

    rozet_tamam = tk.Button(
        sol_ozet,
        text="✓ Tamamlanan: 0",
        command=lambda: _filtre_sec("tamam"),
        bg=SUCCESS_BG,
        activebackground="#0a3d2e",
        fg=SUCCESS_GREEN,
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=SUCCESS_BORDER,
        padx=12,
        pady=4,
        cursor="hand2",
    )
    rozet_tamam.pack(side="left", padx=4)
    rozet_butonlari["tamam"] = rozet_tamam

    rozet_yarim = tk.Button(
        sol_ozet,
        text="⏳ Yarım Kalan: 0",
        command=lambda: _filtre_sec("yarim"),
        bg=WARNING_BG,
        activebackground="#3d2a0c",
        fg=WARNING_AMBER,
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        highlightthickness=1,
        highlightbackground=WARNING_BORDER,
        padx=12,
        pady=4,
        cursor="hand2",
    )
    rozet_yarim.pack(side="left", padx=4)
    rozet_butonlari["yarim"] = rozet_yarim

    btn_excel = tk.Button(
        sol_ozet,
        text="📊  Excel'e Kaydet",
        command=lambda: _excel_olarak_kaydet(),
        bg="#059669",
        activebackground="#10b981",
        fg="#ffffff",
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=12,
        pady=4,
        cursor="hand2",
    )
    btn_excel.pack(side="left", padx=(12, 4))
    pencere._btn_excel = btn_excel

    sag_filtre = tk.Frame(ust_kart, bg=BG_HEADER)
    sag_filtre.pack(side="right")

    arama_kutu = tk.Frame(
        sag_filtre,
        bg=BG_ENTRY,
        highlightbackground=BORDER_CARD,
        highlightthickness=1,
        padx=8,
        pady=2,
    )
    arama_kutu.pack(side="right", padx=(10, 0))

    tk.Label(arama_kutu, text="🔍", bg=BG_ENTRY, fg=TEXT_DIM, font=("Segoe UI", 9)).pack(side="left")
    arama_entry = tk.Entry(
        arama_kutu,
        textvariable=arama_var,
        bg=BG_ENTRY,
        fg=TEXT,
        insertbackground="white",
        relief="flat",
        font=("Segoe UI", 9),
        width=20,
        bd=0,
    )
    arama_entry.pack(side="left", padx=4, ipady=2)

    # =========================================================================
    # 2. FERAH KART LİSTESİ ALANI (CANVAS + DİKEY MODERN SİBER SCROLLBAR)
    # =========================================================================
    liste_ana_cerceve = tk.Frame(
        ana,
        bg=BG_APP,
        highlightbackground=BORDER_CARD,
        highlightthickness=1,
    )
    liste_ana_cerceve.pack(fill="both", expand=True, pady=(0, 8))

    canvas = tk.Canvas(
        liste_ana_cerceve,
        bg=BG_APP,
        highlightthickness=0,
        bd=0,
    )
    canvas._is_inner_scroller = True

    # Modern Siber Scrollbar Stili (Belirgin Neon Cyan / Lacivert)
    stil = ttk.Style()
    if "clam" in stil.theme_names():
        try:
            stil.theme_use("clam")
        except Exception:
            pass

    scrollbar_stil_adi = "CyberGecmis.Vertical.TScrollbar"
    try:
        stil.configure(
            scrollbar_stil_adi,
            gripcount=0,
            background="#1e4976",       # Belirgin siber mavi tutamaç
            darkcolor="#0c2238",
            lightcolor="#0c2238",
            troughcolor="#050e1a",     # Koyu oluk zemin
            bordercolor="#0f2942",     # Sınır çizgisi
            arrowcolor="#38bdf8",      # Neon cyan oklar
            arrowsize=12,
            width=14,
        )
        stil.map(
            scrollbar_stil_adi,
            background=[
                ("pressed", "#0284c7"),  # Sürüklenirken aktif parlak mavi
                ("active", "#38bdf8"),   # Üzerine gelince canlı neon cyan
            ],
            arrowcolor=[
                ("pressed", "#ffffff"),
                ("active", "#ffffff"),
            ],
        )
    except Exception:
        scrollbar_stil_adi = "Vertical.TScrollbar"

    kaydirma = ttk.Scrollbar(
        liste_ana_cerceve,
        orient="vertical",
        command=canvas.yview,
        style=scrollbar_stil_adi,
    )
    canvas.configure(yscrollcommand=kaydirma.set)

    kaydirma.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)

    kart_konteyner = tk.Frame(canvas, bg=BG_APP)
    kart_penceresi = canvas.create_window((0, 0), window=kart_konteyner, anchor="nw")

    def _scroll_bolgesi_guncelle(_event=None):
        kart_konteyner.update_idletasks()
        sr = canvas.bbox("all")
        if sr:
            min_h = canvas.winfo_height()
            w = max(sr[2], canvas.winfo_width())
            h = max(sr[3], min_h)
            canvas.configure(scrollregion=(0, 0, w, h))

    kart_konteyner.bind("<Configure>", _scroll_bolgesi_guncelle)

    def _on_canvas_configure(event):
        canvas.itemconfig(kart_penceresi, width=event.width)
        _scroll_bolgesi_guncelle()

    canvas.bind("<Configure>", _on_canvas_configure)

    # -------------------------------------------------------------------------
    # AKILLI TEKERLEK YÖNLENDİRİCİ (POINTER CANVAS ROUTING)
    # -------------------------------------------------------------------------
    def _is_descendant(child, parent):
        curr = child
        while curr is not None:
            if curr == parent:
                return True
            curr = getattr(curr, "master", None)
        return False

    def _imlec_tuvalde_mi(event):
        try:
            if not canvas.winfo_exists() or not canvas.winfo_ismapped():
                return False
            w = getattr(event, "widget", None)
            if w is not None:
                if _is_descendant(w, canvas):
                    return True
                if w.winfo_toplevel() != canvas.winfo_toplevel():
                    return False
            x, y = event.x_root, event.y_root
            cx, cy = canvas.winfo_rootx(), canvas.winfo_rooty()
            cw, ch = canvas.winfo_width(), canvas.winfo_height()
            return (cx <= x <= cx + cw) and (cy <= y <= cy + ch)
        except Exception:
            return False

    def _on_mouse_wheel(event):
        if not canvas.winfo_exists():
            return
        return canvas_tekerlek_kaydir(canvas, event, adim_piksel=72)

    def _global_mouse_wheel(event):
        if not _imlec_tuvalde_mi(event):
            return
        return canvas_tekerlek_kaydir(canvas, event, adim_piksel=72)

    def _bind_mouse_wheel_recursive(widget):
        """Kartlar ve altındaki tüm etiket/butonlara doğrudan tekerlek dinleyicisi bağlar."""
        try:
            widget.bind("<MouseWheel>", _on_mouse_wheel, add="+")
            widget.bind("<Button-4>", _on_mouse_wheel, add="+")
            widget.bind("<Button-5>", _on_mouse_wheel, add="+")
            for ch in widget.winfo_children():
                _bind_mouse_wheel_recursive(ch)
        except Exception:
            pass

    # Hem global koordinat yönlendiricisi hem doğrudan tuval dinleyicisi
    canvas.bind_all("<MouseWheel>", _global_mouse_wheel, add="+")
    canvas.bind_all("<Button-4>", _global_mouse_wheel, add="+")
    canvas.bind_all("<Button-5>", _global_mouse_wheel, add="+")
    _bind_mouse_wheel_recursive(canvas)
    _bind_mouse_wheel_recursive(kart_konteyner)

    bos_kapsayici = tk.Frame(kart_konteyner, bg=BG_APP, pady=40)
    tk.Label(
        bos_kapsayici,
        text="Kriterlere uygun video kaydı bulunamadı.",
        bg=BG_APP,
        fg=TEXT_DIM,
        font=("Segoe UI", 11),
    ).pack()

    kart_widget_haritasi = {}

    def gorunen_kayitlar():
        f = aktif_filtre.get()
        q = arama_var.get().strip().lower()
        sonuc = []
        for k in tum_kayitlar:
            if f == "yarim" and not k["_pending"]:
                continue
            if f == "tamam" and k["_pending"]:
                continue
            if q:
                metin = f"{k['_baslik']} {k['_vid']} {k['_link']}".lower()
                if q not in metin:
                    continue
            sonuc.append(k)
        return sonuc

    def rozetleri_ve_butonlari_guncelle():
        toplam = len(tum_kayitlar)
        yarim_adet = sum(1 for k in tum_kayitlar if k["_pending"])
        tamam_adet = toplam - yarim_adet

        rozet_tamam.configure(text=f"✓ Tamamlanan ({tamam_adet})")
        rozet_yarim.configure(text=f"⏳ Yarım Kalan ({yarim_adet})")

        gorunenler = gorunen_kayitlar()
        gorunen_idler = [k["_vid"] for k in gorunenler if k["_vid"]]
        hepsi_secili = bool(gorunen_idler) and all(vid in secili_idler for vid in gorunen_idler)

        if hasattr(pencere, "_btn_tumunu_sec"):
            pencere._btn_tumunu_sec.configure(
                text="☐ Seçimi Temizle" if hepsi_secili else "☑ Tümünü Seç",
                bg="#1b3b5c" if hepsi_secili else "#132840",
            )

        secili_sayisi = len(secili_idler)
        if hasattr(pencere, "_lbl_secili_sayac"):
            pencere._lbl_secili_sayac.configure(
                text=f"Seçili: {secili_sayisi} kayıt",
                fg=ACCENT_CYAN if secili_sayisi > 0 else TEXT_DIM,
            )

        if hasattr(pencere, "_btn_sil"):
            sil_metin = (
                f"🗑 Veritabanından Sil ({secili_sayisi})"
                if secili_sayisi > 0
                else "🗑 Veritabanından Sil"
            )
            pencere._btn_sil.configure(
                text=sil_metin,
                bg=DANGER_BG if secili_sayisi > 0 else "#331420",
                fg=TEXT if secili_sayisi > 0 else TEXT_DIM,
            )

        if hasattr(pencere, "_btn_devam"):
            secili_yarimlar = [
                k for k in tum_kayitlar
                if k["_pending"] and k["_vid"] in secili_idler
            ]
            hedef_yarim_sayisi = len(secili_yarimlar) if secili_yarimlar else yarim_adet
            if hedef_yarim_sayisi > 0:
                pencere._btn_devam.configure(
                    text=f"▶ Yarım Kalanları Devam Ettir ({hedef_yarim_sayisi})",
                    bg="#059669",
                    fg=TEXT,
                    state="normal",
                )
            else:
                pencere._btn_devam.configure(
                    text="▶ Yarım Kalan İndirme Yok",
                    bg="#112233",
                    fg=TEXT_DIM,
                    state="disabled",
                )

        if hasattr(pencere, "_btn_excel"):
            if secili_sayisi > 0:
                pencere._btn_excel.configure(text=f"📊  Excel'e Kaydet ({secili_sayisi})")
            else:
                pencere._btn_excel.configure(text=f"📊  Excel'e Kaydet ({toplam})")

    def _kart_renklerini_guncelle(vid, is_hover=False):
        if vid not in kart_widget_haritasi:
            return
        w = kart_widget_haritasi[vid]
        secili = vid in secili_idler
        pending = w["kayit"]["_pending"]

        if pending:
            if secili:
                bg = BG_CARD_PENDING_SELECTED
                border = BORDER_SELECTED
            elif is_hover:
                bg = BG_CARD_PENDING_HOVER
                border = WARNING_AMBER
            else:
                bg = BG_CARD_PENDING
                border = BORDER_PENDING
        else:
            if secili:
                bg = BG_CARD_SELECTED
                border = BORDER_SELECTED
            elif is_hover:
                bg = BG_CARD_HOVER
                border = BORDER_HOVER
            else:
                bg = BG_CARD
                border = BORDER_CARD

        w["card"].configure(bg=bg, highlightbackground=border)
        w["sol_blok"].configure(bg=bg)
        w["orta_blok"].configure(bg=bg)
        w["sag_blok"].configure(bg=bg)
        w["ust_satir"].configure(bg=bg)
        w["alt_satir"].configure(bg=bg)
        w["chk"].configure(
            text="☑" if secili else "☐",
            fg="#ffffff" if secili else TEXT_DIM,
            bg=bg,
        )
        w["lbl_no"].configure(bg=bg, fg="#e0f2fe" if secili else TEXT_DIM)
        w["lbl_baslik"].configure(bg=bg, fg="#ffffff" if secili else TEXT)
        w["lbl_link"].configure(bg=bg, fg="#e0f2fe" if secili else ACCENT_CYAN)
        w["lbl_tarih"].configure(bg=bg, fg="#e0f2fe" if secili else TEXT_DIM)
        if w.get("lbl_sure") is not None:
            w["lbl_sure"].configure(bg=bg, fg="#ffffff" if secili else "#38bdf8")

    def _secim_degistir(vid):
        if not vid:
            return
        if vid in secili_idler:
            secili_idler.discard(vid)
        else:
            secili_idler.add(vid)
        _kart_renklerini_guncelle(vid, is_hover=False)
        rozetleri_ve_butonlari_guncelle()

    def tumunu_sec_veya_kaldir():
        gorunenler = gorunen_kayitlar()
        gorunen_idler = [k["_vid"] for k in gorunenler if k["_vid"]]
        if not gorunen_idler:
            return
        hepsi_secili = all(vid in secili_idler for vid in gorunen_idler)
        if hepsi_secili:
            for vid in gorunen_idler:
                secili_idler.discard(vid)
        else:
            for vid in gorunen_idler:
                secili_idler.add(vid)
        kartlari_yeniden_ciz()

    def sadece_yarim_kalanlari_sec():
        secili_idler.clear()
        for k in tum_kayitlar:
            if k["_pending"] and k["_vid"]:
                secili_idler.add(k["_vid"])
        if not secili_idler:
            messagebox.showinfo("Bilgi", "Listede yarım kalan indirme bulunmuyor.", parent=pencere)
            return
        kartlari_yeniden_ciz()

    def videoyu_youtube_ac(kayit):
        link = kayit.get("_link", "")
        if link and link != "-":
            webbrowser.open(link)
            log_fn(f"[INFO] YouTube bağlantısı tarayıcıda açıldı: {link}")

    def videoyu_indiricide_baslat(kayit):
        link = kayit.get("_link", "")
        baslik = kayit.get("title") or ""
        if not link or link == "-":
            return
        _onceki_ekrana_don()
        from frame_islemleri.video_indir import gecmisten_video_indir
        gecmisten_video_indir(link, baslik=baslik, parent_widget=parent)

    def link_secenek_menusu_goster(event, kayit):
        link = kayit.get("_link", "")
        if not link or link == "-":
            return
        menu = tk.Menu(
            pencere,
            tearoff=0,
            bg=BG_HEADER,
            fg=TEXT,
            activebackground=BORDER_HOVER,
            activeforeground="#ffffff",
            font=("Segoe UI", 9, "bold"),
            bd=1,
            relief="solid",
        )
        menu.add_command(
            label="🌐  Aç (YouTube'da Aç)",
            command=lambda: videoyu_youtube_ac(kayit),
        )
        menu.add_separator()
        menu.add_command(
            label="⬇  İndir (Video İndiriciyi Başlat)",
            command=lambda: videoyu_indiricide_baslat(kayit),
        )
        try:
            x = getattr(event, "x_root", pencere.winfo_pointerx()) if event else pencere.winfo_pointerx()
            y = getattr(event, "y_root", pencere.winfo_pointery()) if event else pencere.winfo_pointery()
            menu.tk_popup(x, y)
        finally:
            menu.grab_release()

    def secili_kayit_nesneleri():
        return [k for k in tum_kayitlar if k["_vid"] in secili_idler]

    def linki_kopyala(hedef_kayit=None):
        if hedef_kayit is not None:
            linkler = [hedef_kayit["_link"]]
        else:
            secililer = secili_kayit_nesneleri()
            if secililer:
                linkler = [k["_link"] for k in secililer if k.get("_link")]
            else:
                linkler = []
        if not linkler:
            messagebox.showinfo("Bilgi", "Kopyalamak için önce en az bir video seçin.", parent=pencere)
            return
        pencere.clipboard_clear()
        pencere.clipboard_append("\n".join(linkler))
        log_fn(f"[INFO] {len(linkler)} video bağlantısı panoya kopyalandı.")

    def kayitlari_sil(hedef_idler=None):
        silinecek_idler = list(dict.fromkeys(hedef_idler if hedef_idler is not None else list(secili_idler)))
        if not silinecek_idler:
            messagebox.showinfo(
                "Seçim Yok",
                "Lütfen veritabanından silmek istediğiniz kayıtları kutucuklardan (veya 'Tümünü Seç' ile) işaretleyin.",
                parent=pencere,
            )
            return

        if not messagebox.askyesno(
            "Veritabanından Silme Onayı",
            f"Seçilen {len(silinecek_idler)} kayıt ortak veritabanından kalıcı olarak silinsin mi?",
            parent=pencere,
        ):
            return

        if hasattr(pencere, "_btn_sil") and pencere._btn_sil.winfo_exists():
            pencere._btn_sil.configure(state="disabled", text="⏳ Siliniyor...")

        def _ekrandan_kaldir(basarili_idler, basarisiz_sayisi):
            if not pencere.winfo_exists():
                return
            if hasattr(pencere, "_btn_sil") and pencere._btn_sil.winfo_exists():
                pencere._btn_sil.configure(state="normal")
            if basarili_idler:
                tum_kayitlar[:] = [k for k in tum_kayitlar if k["_vid"] not in basarili_idler]
                if isinstance(kayitlar, list):
                    kayitlar[:] = [
                        k for k in kayitlar
                        if (k.get("video_id") or youtube_video_id(k.get("source_url") or "")) not in basarili_idler
                    ]
                for vid in basarili_idler:
                    secili_idler.discard(vid)
                kartlari_yeniden_ciz()
            if basarisiz_sayisi > 0 and not basarili_idler:
                messagebox.showwarning(
                    "Silme Yetkisi Uyarısı",
                    "Seçilen kayıtlar veritabanı yetki politikası (RLS) nedeniyle silinemedi.\n"
                    "(Tamamlanan kayıtları silmek için Supabase RLS politikasında silme izni açık olmalıdır.)",
                    parent=pencere,
                )

        def _isci():
            basarili_idler = set()
            if hasattr(ortak_gecmis, "kayitlari_toplu_sil"):
                try:
                    basarili_idler = set(ortak_gecmis.kayitlari_toplu_sil(silinecek_idler))
                except Exception:
                    pass

            kalanlar = [vid for vid in silinecek_idler if vid not in basarili_idler]
            for vid in kalanlar:
                try:
                    ortak_gecmis.kaydi_sil(vid)
                    basarili_idler.add(vid)
                except Exception as hata:
                    log_fn(f"[WARN] {vid} silinemedi: {hata}")

            if basarili_idler:
                _yerel_gecmisten_sil(basarili_idler)
                log_fn(f"[INFO] {len(basarili_idler)} kayıt ortak veritabanından silindi.")

            basarisiz_sayisi = len(silinecek_idler) - len(basarili_idler)
            try:
                pencere.after(0, _ekrandan_kaldir, basarili_idler, basarisiz_sayisi)
            except tk.TclError:
                pass

        threading.Thread(target=_isci, daemon=True).start()

    def yarim_kalanlari_devam_ettir(ozel_kayitlar=None):
        if ozel_kayitlar is not None:
            hedefler = list(ozel_kayitlar)
        else:
            secili_yarimlar = [k for k in tum_kayitlar if k["_pending"] and k["_vid"] in secili_idler]
            hedefler = secili_yarimlar if secili_yarimlar else [k for k in tum_kayitlar if k["_pending"]]

        urller = [k["_link"] for k in hedefler if k.get("_link")]
        if not urller:
            messagebox.showinfo("Bilgi", "Devam ettirilecek yarım kalan indirme bulunmuyor.", parent=pencere)
            return

        _onceki_ekrana_don()

        if callable(devam_ettir_fn):
            devam_ettir_fn(urller)
        else:
            from frame_islemleri.video_indir import SON_AKTIF_PANEL, disaridan_kuyruga_ekle
            if SON_AKTIF_PANEL and hasattr(SON_AKTIF_PANEL, "yarim_kalanlari_devam_ettir"):
                SON_AKTIF_PANEL.yarim_kalanlari_devam_ettir(urller)
            else:
                disaridan_kuyruga_ekle(urller)

    def _excel_olarak_kaydet():
        """Video geçmişini tarih bazlı renklendirilmiş ve sütun genişlikleri ayarlanmış şık bir Excel tablosuna aktarır."""
        secililer = [k for k in tum_kayitlar if k["_vid"] in secili_idler]
        if secililer and len(secililer) < len(tum_kayitlar):
            cevap = messagebox.askyesnocancel(
                "Excel Kayıt Kapsamı",
                f"Şu anda {len(secililer)} adet video seçili durumda.\n\n"
                f"• Seçili {len(secililer)} videoyu kaydetmek için: 'Evet'\n"
                f"• Listedeki tüm ({len(tum_kayitlar)}) videoları kaydetmek için: 'Hayır'\n"
                f"• İptal etmek için: 'İptal'",
                parent=pencere,
            )
            if cevap is None:
                return
            kaydedilecek_liste = secililer if cevap else list(tum_kayitlar)
        else:
            kaydedilecek_liste = list(gorunen_kayitlar() or tum_kayitlar)

        if not kaydedilecek_liste:
            messagebox.showwarning("Kayıt Yok", "Kaydedilecek video kaydı bulunamadı.", parent=pencere)
            return

        bugun_str = datetime.now().strftime("%Y-%m-%d")
        varsayilan_ad = f"Poyraz_Video_Gecmisi_{bugun_str}.xlsx"
        dosya_yolu = filedialog.asksaveasfilename(
            title="Video İndirme Geçmişini Excel Olarak Kaydet",
            initialfile=varsayilan_ad,
            defaultextension=".xlsx",
            filetypes=[("Excel Çalışma Kitabı", "*.xlsx"), ("Tüm Dosyalar", "*.*")],
            parent=pencere,
        )
        if not dosya_yolu:
            return

        try:
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Video İndirme Geçmişi"
            ws.views.sheetView[0].showGridLines = True

            # 1. Üst Banner
            ws.merge_cells("A1:H1")
            c1 = ws["A1"]
            c1.value = "POYRAZ MODELGEN-X — VİDEO İNDİRME GEÇMİŞİ"
            c1.font = Font(name="Segoe UI", size=14, bold=True, color="FFFFFF")
            c1.fill = PatternFill(start_color="0F2942", end_color="0F2942", fill_type="solid")
            c1.alignment = Alignment(horizontal="center", vertical="center")
            ws.row_dimensions[1].height = 36

            # Tarihleri ve günleri çıkar
            gunler_sirali = []
            for k in kaydedilecek_liste:
                t_str = (k.get("_zaman") or k.get("completed_at") or k.get("claimed_at") or k.get("tarih") or "")[:10]
                if not t_str or t_str == "-":
                    t_str = "Bilinmeyen Tarih"
                if t_str not in gunler_sirali:
                    gunler_sirali.append(t_str)

            # Her benzersiz güne aynı pastel renk ata
            gun_renk_haritasi = {}
            for i, g in enumerate(gunler_sirali):
                gun_renk_haritasi[g] = PASTEL_GUN_RENKLERI[i % len(PASTEL_GUN_RENKLERI)]

            # 2. Alt Bilgi Satırı
            ws.merge_cells("A2:H2")
            c2 = ws["A2"]
            rapor_ani = datetime.now().strftime("%Y-%m-%d %H:%M")
            c2.value = f"Oluşturulma Tarihi: {rapor_ani}  |  Toplam Video: {len(kaydedilecek_liste)}  |  Farklı İndirme Günü: {len(gunler_sirali)}"
            c2.font = Font(name="Segoe UI", size=10, italic=True, color="93C5FD")
            c2.fill = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
            c2.alignment = Alignment(horizontal="center", vertical="center")
            ws.row_dimensions[2].height = 22

            ws.row_dimensions[3].height = 8

            # 3. Tablo Başlıkları
            basliklar = [
                "No",
                "Video Adı",
                "Video Uzunluğu",
                "İndirme Tarihi & Saat",
                "İndirme Günü",
                "Çözünürlük",
                "Durum",
                "Video Linki (URL)",
            ]
            ws.row_dimensions[4].height = 28

            hdr_fill = PatternFill(start_color="0B192C", end_color="0B192C", fill_type="solid")
            hdr_font = Font(name="Segoe UI", size=11, bold=True, color="38BDF8")
            thin_border = Border(
                left=Side(style="thin", color="CBD5E1"),
                right=Side(style="thin", color="CBD5E1"),
                top=Side(style="thin", color="CBD5E1"),
                bottom=Side(style="thin", color="CBD5E1"),
            )

            for col_idx, h in enumerate(basliklar, 1):
                cell = ws.cell(row=4, column=col_idx, value=h)
                cell.fill = hdr_fill
                cell.font = hdr_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = thin_border

            # 4. Veri Satırları
            for satir_no, kayit in enumerate(kaydedilecek_liste, 1):
                row_idx = satir_no + 4
                ws.row_dimensions[row_idx].height = 24

                vid = kayit.get("_vid") or ""
                baslik = kayit.get("_baslik") or kayit.get("title") or f"Video {vid}"
                sure = _video_suresi_al(kayit)

                zaman_tam = kayit.get("_zaman") or kayit.get("completed_at") or kayit.get("claimed_at") or kayit.get("tarih") or "-"
                gun_str = zaman_tam[:10] if zaman_tam and zaman_tam != "-" else "Bilinmeyen Tarih"

                coz = kayit.get("_resolution") or kayit.get("resolution") or "-"
                durum = "Yarım Kaldı" if kayit.get("_pending") or kayit.get("status") == "pending" else "Tamamlandı"
                link = kayit.get("_link") or kayit.get("source_url") or (f"https://youtu.be/{vid}" if vid else "-")

                # Aynı gün olanlar aynı kutu içi rengi ile renklendirilir
                bg_hex = gun_renk_haritasi.get(gun_str, "FFFFFF")
                row_fill = PatternFill(start_color=bg_hex, end_color=bg_hex, fill_type="solid")

                veri_elemanlari = [
                    (satir_no, "center", True),
                    (baslik, "left", False),
                    (sure, "center", True),
                    (zaman_tam, "center", False),
                    (gun_str, "center", True),
                    (coz, "center", False),
                    (durum, "center", True),
                    (link, "left", False),
                ]

                for col_idx, (val, hizalama, kalin) in enumerate(veri_elemanlari, 1):
                    cell = ws.cell(row=row_idx, column=col_idx, value=val)
                    cell.fill = row_fill
                    cell.border = thin_border
                    cell.alignment = Alignment(horizontal=hizalama, vertical="center")

                    # Özel renkler ve yazı tipleri
                    if col_idx == 7:  # Durum
                        renk_kod = "047857" if durum == "Tamamlandı" else "B45309"
                        cell.font = Font(name="Segoe UI", size=10, bold=True, color=renk_kod)
                    elif col_idx == 8:  # Link
                        cell.font = Font(name="Segoe UI", size=9, color="0369A1", underline="single")
                    elif col_idx in (1, 3, 5):
                        cell.font = Font(name="Segoe UI", size=10, bold=True, color="0F172A")
                    else:
                        cell.font = Font(name="Segoe UI", size=10, color="0F172A")

            # 5. Kutu Genişlikleri (Sütun Genişlikleri Otomatik Hesaplama + Minimum Güvence)
            min_genislikler = {
                1: 8,   # No
                2: 46,  # Video Adı
                3: 18,  # Video Uzunluğu
                4: 24,  # İndirme Tarihi & Saat
                5: 16,  # İndirme Günü
                6: 15,  # Çözünürlük
                7: 16,  # Durum
                8: 40,  # Video Linki (URL)
            }
            for col_idx in range(1, 9):
                col_letter = get_column_letter(col_idx)
                max_len = 0
                for r in range(4, ws.max_row + 1):
                    val_str = str(ws.cell(row=r, column=col_idx).value or "")
                    if val_str:
                        max_len = max(max_len, len(val_str))
                ws.column_dimensions[col_letter].width = max(max_len + 4, min_genislikler.get(col_idx, 14))

            wb.save(dosya_yolu)
            log_fn(f"[BİLGİ] Video indirme geçmişi Excel'e başarıyla aktarıldı ({len(kaydedilecek_liste)} video): {dosya_yolu}")

            if messagebox.askyesno(
                "Excel'e Kaydedildi",
                f"✅ {len(kaydedilecek_liste)} adet video başarıyla Excel'e kaydedildi!\n\n"
                f"• Dosya: {dosya_yolu}\n"
                f"• Farklı İndirme Günleri: {len(gunler_sirali)} farklı pastel renk ile kutulandı.\n\n"
                f"Excel dosyasını hemen açmak ister misiniz?",
                parent=pencere,
            ):
                try:
                    os.startfile(dosya_yolu)
                except Exception:
                    pass

        except Exception as hata:
            log_fn(f"[HATA] Excel kaydı başarısız: {hata}")
            messagebox.showerror("Excel Hatası", f"Excel dosyası kaydedilirken bir hata oluştu:\n\n{hata}", parent=pencere)

    def sag_tik_menusu(event, kayit):
        vid = kayit["_vid"]
        if vid and vid not in secili_idler:
            _secim_degistir(vid)

        menu = tk.Menu(
            pencere,
            tearoff=0,
            bg=BG_HEADER,
            fg=TEXT,
            activebackground="#1d446e",
            activeforeground="#ffffff",
            font=("Segoe UI", 9),
            bd=1,
            relief="solid",
        )
        if kayit["_pending"]:
            menu.add_command(
                label="▶ Bu İndirmeyi Devam Ettir",
                command=lambda: yarim_kalanlari_devam_ettir([kayit]),
            )
            menu.add_separator()
        menu.add_command(
            label="🌐 Aç (YouTube'da Aç)",
            command=lambda: videoyu_youtube_ac(kayit),
        )
        menu.add_command(
            label="⬇ İndir (Video İndiriciyi Başlat)",
            command=lambda: videoyu_indiricide_baslat(kayit),
        )
        menu.add_separator()
        menu.add_command(
            label="🔗 Linki Kopyala",
            command=lambda: linki_kopyala(kayit),
        )
        menu.add_separator()
        menu.add_command(
            label="☑ Tümünü Seç / Seçimi Kaldır",
            command=tumunu_sec_veya_kaldir,
        )
        menu.add_separator()
        menu.add_command(
            label="📊 Listeyi Excel Olarak Kaydet",
            command=_excel_olarak_kaydet,
        )
        menu.add_separator()
        menu.add_command(
            label=f"🗑 Veritabanından Sil ({len(secili_idler)})",
            command=lambda: kayitlari_sil(list(secili_idler)),
        )
        menu.post(event.x_root, event.y_root)

    # =========================================================================
    # KART ÇİZİM MOTORU (Geniş Dikdörtgen Kart Mimarisi)
    # =========================================================================
    def kartlari_yeniden_ciz(*_args):
        for w in kart_konteyner.winfo_children():
            if w != bos_kapsayici:
                w.destroy()
        kart_widget_haritasi.clear()

        liste = gorunen_kayitlar()
        if not liste:
            bos_kapsayici.pack(fill="x", expand=True)
            rozetleri_ve_butonlari_guncelle()
            _scroll_bolgesi_guncelle()
            return

        bos_kapsayici.pack_forget()

        aylar_tr = {
            1: "Ocak", 2: "Şubat", 3: "Mart", 4: "Nisan",
            5: "Mayıs", 6: "Haziran", 7: "Temmuz", 8: "Ağustos",
            9: "Eylül", 10: "Ekim", 11: "Kasım", 12: "Aralık",
        }

        def _gun_etiketi_formatla(gun_str: str) -> str:
            try:
                dt = datetime.strptime(gun_str, "%Y-%m-%d")
                return f"{dt.day}{aylar_tr.get(dt.month, '')}"
            except Exception:
                return gun_str or "Tarihsiz"

        def _kirmizi_gun_cizgisi_ekle(etiket: str = None):
            satir = tk.Frame(kart_konteyner, bg=BG_APP)
            satir.pack(fill="x", padx=4, pady=(8 if etiket else 4, 4))
            cizgi = tk.Frame(satir, bg="#ef4444", height=2)
            cizgi.pack(side="left", fill="x", expand=True, pady=7)
            if etiket:
                tk.Label(
                    satir,
                    text=etiket,
                    bg=BG_APP,
                    fg="#ef4444",
                    font=("Segoe UI", 9, "bold"),
                    padx=8,
                ).pack(side="right")

        onceki_gun = None

        for indeks, kayit in enumerate(liste, 1):
            vid = kayit["_vid"]
            pending = kayit["_pending"]
            secili = vid in secili_idler

            # Her günün başlangıcında kırmızı ayırıcı çizgi ve sağda gün etiketi (örn: 19Kasım)
            gun_anahtari = str(kayit.get("_zaman") or "").strip()[:10]
            if gun_anahtari != onceki_gun:
                _kirmizi_gun_cizgisi_ekle(_gun_etiketi_formatla(gun_anahtari))
                onceki_gun = gun_anahtari

            kart = tk.Frame(
                kart_konteyner,
                bg=BG_CARD_SELECTED if secili else (BG_CARD_PENDING if pending else BG_CARD),
                highlightbackground=BORDER_SELECTED if secili else (BORDER_PENDING if pending else BORDER_CARD),
                highlightthickness=1,
                padx=14,
                pady=10,
                cursor="hand2",
            )
            kart.pack(fill="x", padx=4, pady=3)

            # 1. Sol Blok: Seçim Kutusu + Sıra Numarası (#)
            sol_blok = tk.Frame(kart, bg=kart.cget("bg"))
            sol_blok.pack(side="left", padx=(0, 12))

            lbl_chk = tk.Label(
                sol_blok,
                text="☑" if secili else "☐",
                font=("Segoe UI", 13, "bold"),
                fg=ACCENT_CYAN if secili else TEXT_DIM,
                bg=kart.cget("bg"),
                cursor="hand2",
                width=2,
            )
            lbl_chk.pack(side="left", padx=(0, 6))

            lbl_no = tk.Label(
                sol_blok,
                text=f"{indeks:02d}",
                font=("Consolas", 10, "bold"),
                fg=TEXT_DIM,
                bg=kart.cget("bg"),
                width=3,
            )
            lbl_no.pack(side="left")

            # 2. Orta Blok: Başlık + Alt Satır (Link & Tarih)
            orta_blok = tk.Frame(kart, bg=kart.cget("bg"))
            orta_blok.pack(side="left", fill="both", expand=True, padx=(0, 14))

            ust_satir = tk.Frame(orta_blok, bg=kart.cget("bg"))
            ust_satir.pack(fill="x", anchor="w")

            lbl_baslik = tk.Label(
                ust_satir,
                text=kayit["_baslik"],
                font=("Segoe UI", 10, "bold"),
                fg=TEXT,
                bg=kart.cget("bg"),
                anchor="w",
                cursor="hand2",
            )
            lbl_baslik.pack(side="left", fill="x", expand=True)

            alt_satir = tk.Frame(orta_blok, bg=kart.cget("bg"))
            alt_satir.pack(fill="x", anchor="w", pady=(3, 0))

            lbl_link = tk.Label(
                alt_satir,
                text=f"🔗 {kayit['_kisa_link']}",
                font=("Segoe UI", 8),
                fg=ACCENT_CYAN,
                bg=kart.cget("bg"),
                cursor="hand2",
            )
            lbl_link.pack(side="left", padx=(0, 16))

            lbl_tarih = tk.Label(
                alt_satir,
                text=f"🕒 {kayit['_zaman']}",
                font=("Segoe UI", 8),
                fg=TEXT_DIM,
                bg=kart.cget("bg"),
            )
            lbl_tarih.pack(side="left")

            lbl_sure = None
            if kayit.get("_sure") and kayit["_sure"] != "-":
                lbl_sure = tk.Label(
                    alt_satir,
                    text=f"⏱ {kayit['_sure']}",
                    font=("Segoe UI", 8, "bold"),
                    fg="#38bdf8",
                    bg=kart.cget("bg"),
                )
                lbl_sure.pack(side="left", padx=(12, 0))

            # 3. Sağ Blok: Çözünürlük Rozeti + Durum Rozeti + Buton
            sag_blok = tk.Frame(kart, bg=kart.cget("bg"))
            sag_blok.pack(side="right")

            coz_metin = kayit["_resolution"]
            if coz_metin and coz_metin != "-":
                rozet_coz = tk.Label(
                    sag_blok,
                    text=coz_metin,
                    font=("Segoe UI", 8, "bold"),
                    bg="#0c2038",
                    fg=ACCENT_CYAN,
                    padx=8,
                    pady=2,
                    highlightthickness=1,
                    highlightbackground="#163861",
                )
                rozet_coz.pack(side="left", padx=(0, 8))

            if pending:
                rozet_durum = tk.Label(
                    sag_blok,
                    text="⏳ Yarım Kaldı",
                    font=("Segoe UI", 8, "bold"),
                    bg=WARNING_BG,
                    fg=WARNING_AMBER,
                    padx=9,
                    pady=2,
                    highlightthickness=1,
                    highlightbackground=WARNING_BORDER,
                )
            else:
                rozet_durum = tk.Label(
                    sag_blok,
                    text="✓ Tamamlandı",
                    font=("Segoe UI", 8, "bold"),
                    bg=SUCCESS_BG,
                    fg=SUCCESS_GREEN,
                    padx=9,
                    pady=2,
                    highlightthickness=1,
                    highlightbackground=SUCCESS_BORDER,
                )
            rozet_durum.pack(side="left", padx=(0, 8))

            if pending:
                btn_hizli = tk.Button(
                    sag_blok,
                    text="▶ Devam Et",
                    command=lambda k=kayit: yarim_kalanlari_devam_ettir([k]),
                    bg="#059669",
                    activebackground="#10b981",
                    fg="#ffffff",
                    font=("Segoe UI", 8, "bold"),
                    relief="flat",
                    bd=0,
                    padx=10,
                    pady=3,
                    cursor="hand2",
                )
                btn_hizli.pack(side="left")
            else:
                btn_hizli = tk.Button(
                    sag_blok,
                    text="👁 İncele",
                    command=lambda k=kayit: link_secenek_menusu_goster(None, k),
                    bg="#132840",
                    activebackground="#1e3f63",
                    fg=ACCENT_CYAN,
                    font=("Segoe UI", 8, "bold"),
                    relief="flat",
                    bd=0,
                    padx=10,
                    pady=3,
                    cursor="hand2",
                )
                btn_hizli.pack(side="left")

            kart_widget_haritasi[vid] = {
                "card": kart,
                "sol_blok": sol_blok,
                "orta_blok": orta_blok,
                "sag_blok": sag_blok,
                "ust_satir": ust_satir,
                "alt_satir": alt_satir,
                "chk": lbl_chk,
                "lbl_no": lbl_no,
                "lbl_baslik": lbl_baslik,
                "lbl_link": lbl_link,
                "lbl_tarih": lbl_tarih,
                "lbl_sure": lbl_sure,
                "kayit": kayit,
            }

            def _on_enter(_e, v=vid):
                _kart_renklerini_guncelle(v, is_hover=True)

            def _on_leave(_e, v=vid):
                _kart_renklerini_guncelle(v, is_hover=False)

            def _on_click(_e, v=vid):
                _secim_degistir(v)

            def _on_link_click(e, k=kayit):
                link_secenek_menusu_goster(e, k)

            def _on_sag_tik(e, k=kayit):
                sag_tik_menusu(e, k)

            # Sadece kart ve ilgili alanlara tıklandığında seçim değişir
            for eleman in (kart, sol_blok, orta_blok, ust_satir, alt_satir, lbl_chk, lbl_no, lbl_baslik, lbl_tarih):
                eleman.bind("<Enter>", _on_enter)
                eleman.bind("<Leave>", _on_leave)
                eleman.bind("<Button-1>", _on_click)
                eleman.bind("<Button-3>", _on_sag_tik)

            lbl_link.bind("<Enter>", _on_enter)
            lbl_link.bind("<Leave>", _on_leave)
            lbl_link.bind("<Button-1>", _on_link_click)
            lbl_link.bind("<Button-3>", _on_sag_tik)

            # Kartın tüm çocuklarına tekerlek bağla
            _bind_mouse_wheel_recursive(kart)

        # Son günün bitişini de kırmızı çizgiyle kapat (her günün başı ve sonu çizgi içinde)
        _kirmizi_gun_cizgisi_ekle()

        rozetleri_ve_butonlari_guncelle()
        _scroll_bolgesi_guncelle()

    arama_var.trace_add("write", kartlari_yeniden_ciz)

    # =========================================================================
    # 3. ALT AKSİYON BARI (TÜMÜNÜ SEÇ, SİL, DEVAM ETTİR, YENİLE)
    # =========================================================================
    alt_kart = tk.Frame(
        ana,
        bg=BG_HEADER,
        highlightbackground=BORDER_CARD,
        highlightthickness=1,
        padx=14,
        pady=10,
    )
    alt_kart.pack(fill="x")

    sol_aksiyon = tk.Frame(alt_kart, bg=BG_HEADER)
    sol_aksiyon.pack(side="left")

    btn_geri = tk.Button(
        sol_aksiyon,
        text="← Geri",
        command=_onceki_ekrana_don,
        bg="#132840",
        activebackground="#1e3f63",
        fg=TEXT_MUTED,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=12,
        pady=6,
        cursor="hand2",
    )
    btn_geri.pack(side="left", padx=(0, 6))

    btn_tumunu_sec = tk.Button(
        sol_aksiyon,
        text="☑ Tümünü Seç",
        command=tumunu_sec_veya_kaldir,
        bg="#132840",
        activebackground="#1e3f63",
        fg=ACCENT_CYAN,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=12,
        pady=6,
        cursor="hand2",
    )
    btn_tumunu_sec.pack(side="left", padx=(0, 6))
    pencere._btn_tumunu_sec = btn_tumunu_sec

    btn_kopyala = tk.Button(
        sol_aksiyon,
        text="🔗 Linki Kopyala",
        command=lambda: linki_kopyala(),
        bg="#132840",
        activebackground="#1e3f63",
        fg=TEXT_MUTED,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=12,
        pady=6,
        cursor="hand2",
    )
    btn_kopyala.pack(side="left", padx=(0, 6))

    btn_sil = tk.Button(
        sol_aksiyon,
        text="🗑 Veritabanından Sil",
        command=lambda: kayitlari_sil(),
        bg=DANGER_BG,
        activebackground=DANGER_HOVER,
        fg=TEXT,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=14,
        pady=6,
        cursor="hand2",
    )
    btn_sil.pack(side="left", padx=(0, 10))
    pencere._btn_sil = btn_sil

    lbl_secili_sayac = tk.Label(
        sol_aksiyon,
        text="Seçili: 0 kayıt",
        bg=BG_HEADER,
        fg=TEXT_DIM,
        font=("Segoe UI", 9, "bold"),
    )
    lbl_secili_sayac.pack(side="left", padx=(4, 0))
    pencere._lbl_secili_sayac = lbl_secili_sayac

    sag_aksiyon = tk.Frame(alt_kart, bg=BG_HEADER)
    sag_aksiyon.pack(side="right")

    btn_devam = tk.Button(
        sag_aksiyon,
        text="▶ Yarım Kalanları Devam Ettir",
        command=lambda: yarim_kalanlari_devam_ettir(),
        bg="#059669",
        activebackground="#10b981",
        fg=TEXT,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=14,
        pady=6,
        cursor="hand2",
    )
    btn_devam.pack(side="left", padx=(0, 8))
    pencere._btn_devam = btn_devam

    btn_yenile = tk.Button(
        sag_aksiyon,
        text="🔄 Yenile",
        bg="#132840",
        activebackground="#1e3f63",
        fg=TEXT,
        activeforeground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        padx=14,
        pady=6,
        cursor="hand2",
    )
    btn_yenile.pack(side="left")

    def _yerinde_yenile():
        if not ortak_gecmis.bagli:
            return
        if btn_yenile.winfo_exists():
            btn_yenile.configure(state="disabled", text="⏳ Yenileniyor...")

        def _arka():
            from frame_islemleri.video_indir_motor import yerel_bekleyenleri_tamamla
            try:
                yerel_bekleyenleri_tamamla(ortak_gecmis, log_fn)
                guncel = ortak_gecmis.gecmisi_getir()

                def _ui():
                    if not pencere.winfo_exists():
                        return
                    if btn_yenile.winfo_exists():
                        btn_yenile.configure(state="normal", text="🔄 Yenile")
                    if isinstance(kayitlar, list):
                        kayitlar[:] = guncel
                    tum_kayitlar[:] = _kayitlari_zenginlestir(guncel)
                    mevcut_idler = {k["_vid"] for k in tum_kayitlar if k["_vid"]}
                    secili_idler.intersection_update(mevcut_idler)
                    kartlari_yeniden_ciz()

                pencere.after(0, _ui)
            except Exception as h:
                def _err(msg=str(h)):
                    if btn_yenile.winfo_exists():
                        btn_yenile.configure(state="normal", text="🔄 Yenile")
                    log_fn(f"[UYARI] Ortak geçmiş yenilenemedi: {msg}")

                pencere.after(0, _err)

        threading.Thread(target=_arka, daemon=True).start()

    btn_yenile.configure(command=_yerinde_yenile)

    kartlari_yeniden_ciz()
    _yerinde_yenile()
    return pencere
