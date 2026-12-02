"""Dataset saglik analizi ve 3'lü heatmap slayt paketi arayuzu."""

import os
import threading
import tkinter as tk
from functools import partial
from pathlib import Path
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk

from analiz.dataset_saglik_motor import (
    dataset_analiz_et,
    iou_hatalarini_tasi,
)
from analiz.dataset_saglik_rapor import heatmap_raporu_olustur, saglik_ozetini_yaz
from arayuz.embedded import create_tk_panel
from arayuz.tema import get_module_theme
from ortak.arkaplan import arkaplanda_baslat
from ortak.arayuz import pencereyi_ortala
from ortak.log import gunluk_yaz

# Analiz & Temizlik Grubu -> Zümrüt Yeşil Tema & Koyu Modern Palet
TEMA = get_module_theme("green")
BG_PANEL = "#0a1f33"
BG_KUTU = "#061320"
BG_ENTRY = "#0f2d4a"
BG_BTN_SEC = TEMA["btn"]
BG_BTN_SEC_HOVER = TEMA["btn_hover"]
BG_BASLAT = TEMA["btn_action"]
BG_BASLAT_AKTIF = TEMA["btn_action_hover"]
FG_VURGU = TEMA["accent"]
FG_METIN = "#e8f1f8"
FG_ALT = "#8faabd"


class RaporSlaytGoruntuleyici:
    """Tüm analiz raporlarını tek bir pencerede sağ-sol gezinilebilir slaytlar halinde sunan görüntüleyici."""

    def __init__(self, parent, slaytlar, pdf_yolu=None, baslik="Dataset Analiz Paketi"):
        self.parent = parent
        self.slaytlar = [Path(s) for s in slaytlar if Path(s).exists()]
        self.pdf_yolu = Path(pdf_yolu) if pdf_yolu and Path(pdf_yolu).exists() else None
        self.aktif_indeks = 0
        self.tk_img = None
        self._resize_timer = None

        if not self.slaytlar:
            return

        self.win = tk.Toplevel(parent)
        self.win.title(f"📊 {baslik} - İnteraktif Rapor Görüntüleyici")
        self.win.configure(bg="#050b14")

        # Başlangıç pencere boyutu (ekranın %85'i)
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        w = min(1400, int(sw * 0.88))
        h = min(880, int(sh * 0.88))
        pencereyi_ortala(self.win, w, h)
        self.win.minsize(800, 500)

        # Üst Araç Çubuğu
        ust_bar = tk.Frame(self.win, bg="#071321", height=50, padx=16, pady=8)
        ust_bar.pack(fill="x", side="top")

        self.lbl_baslik = tk.Label(
            ust_bar, text="", bg="#071321", fg="#38bdf8",
            font=("Segoe UI", 11, "bold")
        )
        self.lbl_baslik.pack(side="left")

        # Sağ üst aksiyon butonları
        btn_kapat = tk.Button(
            ust_bar, text="✕ Kapat", command=self.win.destroy,
            bg="#ef4444", fg="white", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=12, pady=4, cursor="hand2"
        )
        btn_kapat.pack(side="right", padx=(8, 0))

        if self.pdf_yolu:
            def _pdf_ac():
                if getattr(os, "startfile", None):
                    try:
                        os.startfile(str(self.pdf_yolu))
                    except Exception:
                        pass
            btn_pdf = tk.Button(
                ust_bar, text="📄 Tek Dosya PDF Olarak Aç", command=_pdf_ac,
                bg="#10b981", fg="white", font=("Segoe UI", 9, "bold"),
                relief="flat", bd=0, padx=12, pady=4, cursor="hand2"
            )
            btn_pdf.pack(side="right", padx=(8, 0))

        def _klasor_ac():
            if self.slaytlar and getattr(os, "startfile", None):
                try:
                    os.startfile(str(self.slaytlar[0].parent))
                except Exception:
                    pass
        btn_klasor = tk.Button(
            ust_bar, text="📂 Klasörde Göster", command=_klasor_ac,
            bg="#0f2d4a", fg="#93c5fd", font=("Segoe UI", 9, "bold"),
            relief="flat", bd=0, padx=12, pady=4, cursor="hand2"
        )
        btn_klasor.pack(side="right", padx=(8, 0))

        # Alt Gezinme Çubuğu (Önceki, Sayaç, Sonraki, Kısayol Bilgisi)
        alt_bar = tk.Frame(self.win, bg="#071321", height=52, padx=16, pady=8)
        alt_bar.pack(fill="x", side="bottom")

        self.btn_onceki = tk.Button(
            alt_bar, text="◀  Önceki Slayt (Sol Ok / A)", command=self._onceki,
            bg="#0f2d4a", activebackground="#1e3a53", fg="white",
            font=("Segoe UI", 10, "bold"), relief="flat", bd=0,
            padx=16, pady=6, cursor="hand2"
        )
        self.btn_onceki.pack(side="left")

        self.lbl_sayac = tk.Label(
            alt_bar, text="", bg="#071321", fg="#ffffff",
            font=("Segoe UI", 11, "bold")
        )
        self.lbl_sayac.pack(side="left", expand=True)

        self.btn_sonraki = tk.Button(
            alt_bar, text="Sonraki Slayt (Sağ Ok / D)  ▶", command=self._sonraki,
            bg="#0f2d4a", activebackground="#1e3a53", fg="white",
            font=("Segoe UI", 10, "bold"), relief="flat", bd=0,
            padx=16, pady=6, cursor="hand2"
        )
        self.btn_sonraki.pack(side="right")

        # Görsel Alanı (Canvas)
        self.canvas = tk.Canvas(self.win, bg="#000000", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)

        # Klavye Kısayolları
        self.win.bind("<Left>", lambda e: self._onceki())
        self.win.bind("<Right>", lambda e: self._sonraki())
        self.win.bind("<a>", lambda e: self._onceki())
        self.win.bind("<d>", lambda e: self._sonraki())
        self.win.bind("<A>", lambda e: self._onceki())
        self.win.bind("<D>", lambda e: self._sonraki())
        self.win.bind("<Escape>", lambda e: self.win.destroy())
        self.canvas.bind("<Configure>", self._on_resize)

        # İlk slaytı göster
        self._guncelle_slayt()

    def _onceki(self):
        if self.aktif_indeks > 0:
            self.aktif_indeks -= 1
            self._guncelle_slayt()

    def _sonraki(self):
        if self.aktif_indeks < len(self.slaytlar) - 1:
            self.aktif_indeks += 1
            self._guncelle_slayt()

    def _on_resize(self, event):
        if self._resize_timer:
            self.win.after_cancel(self._resize_timer)
        self._resize_timer = self.win.after(80, self._render_gorsel)

    def _guncelle_slayt(self):
        toplam = len(self.slaytlar)
        mevcut = self.aktif_indeks + 1
        yol = self.slaytlar[self.aktif_indeks]

        # Başlık ve grup bilgisi
        ad = yol.stem
        if "1_Konum" in ad:
            grup_adi = "[1/5] Konum & Merkez Isı Haritası Analizi"
        elif "2_Boyut" in ad:
            grup_adi = "[2/5] Boyut & En-Boy Oranları Analizi"
        elif "3_Sinif" in ad:
            grup_adi = "[3/5] Sınıf Dağılımı & Nesne Yoğunluğu Analizi"
        elif "4_Kalite" in ad:
            grup_adi = "[4/5] Görüntü Kalitesi & Çözünürlük Spektrumu"
        elif "5_Renk" in ad:
            grup_adi = "[5/5] Renk, Işık & Ortam (HSV) Spektrumu"
        else:
            grup_adi = ad

        self.lbl_baslik.config(text=f"📊  {grup_adi}")
        self.lbl_sayac.config(text=f"Slayt {mevcut} / {toplam}")

        # Buton durumları
        self.btn_onceki.config(
            state="normal" if self.aktif_indeks > 0 else "disabled",
            bg="#13375c" if self.aktif_indeks > 0 else "#0b1726",
            fg="white" if self.aktif_indeks > 0 else "#475569"
        )
        self.btn_sonraki.config(
            state="normal" if self.aktif_indeks < toplam - 1 else "disabled",
            bg="#13375c" if self.aktif_indeks < toplam - 1 else "#0b1726",
            fg="white" if self.aktif_indeks < toplam - 1 else "#475569"
        )

        self._render_gorsel()

    def _render_gorsel(self):
        if not self.slaytlar:
            return
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 50 or ch < 50:
            return

        yol = self.slaytlar[self.aktif_indeks]
        try:
            with Image.open(yol) as pil_img:
                iw, ih = pil_img.size
                oran = min(cw / iw, ch / ih)
                yeni_w = max(1, int(iw * oran))
                yeni_h = max(1, int(ih * oran))
                resized = pil_img.resize((yeni_w, yeni_h), Image.Resampling.LANCZOS)
                self.tk_img = ImageTk.PhotoImage(resized)

                self.canvas.delete("all")
                x = (cw - yeni_w) // 2
                y = (ch - yeni_h) // 2
                self.canvas.create_image(x, y, anchor="nw", image=self.tk_img)
        except Exception:
            pass


def _run_analiz(dataset_path, output_dir, iou_out_dir, auto_open, parent, rapor_adi="Dataset_Saglik_Raporu", iou_esigi=0.90, secili_paketler=None):
    """Eski calisma imzasini koruyup moduler analiz akisini yurutur."""
    log_fn = partial(gunluk_yaz, parent)
    sonuc = dataset_analiz_et(dataset_path, log_fn, iou_esigi=iou_esigi)
    rapor_sonucu = heatmap_raporu_olustur(sonuc, output_dir, log_fn, rapor_adi=rapor_adi, secili_paketler=secili_paketler)
    saglik_ozetini_yaz(sonuc, log_fn)
    if iou_out_dir:
        tasinan = iou_hatalarini_tasi(sonuc, iou_out_dir, log_fn)
        if tasinan:
            log_fn(
                f"[Analiz] DIKKAT: IoU > {iou_esigi:.2f} olan {tasinan} gorsel "
                "HATALI klasorune tasindi."
            )
    log_fn("[Analiz] TAMAMLANDI!")

    # Rapor sonucundan nesneleri ayıkla
    pdf_yolu = None
    slaytlar = []
    if isinstance(rapor_sonucu, dict):
        pdf_yolu = rapor_sonucu.get("pdf_yolu")
        slaytlar = rapor_sonucu.get("slaytlar", [])
        birincil_dosya = rapor_sonucu.get("birincil_dosya")
    else:
        birincil_dosya = rapor_sonucu
        if rapor_sonucu:
            slaytlar = [rapor_sonucu]

    # Otomatik Gösterim: Eğer seçiliyse sağ-sol slayt görüntüleyici penceresini aç
    if auto_open and slaytlar:
        def _ac_goruntuleyici():
            try:
                RaporSlaytGoruntuleyici(parent, slaytlar, pdf_yolu=pdf_yolu, baslik=rapor_adi)
            except Exception as e:
                # Fallback olarak sistem dosya yöneticisiyle aç
                if birincil_dosya and getattr(os, "startfile", None):
                    try:
                        os.startfile(str(birincil_dosya))
                    except Exception:
                        pass
        parent.after(100, _ac_goruntuleyici)

    return birincil_dosya


class DatasetSaglikPaneli:
    def __init__(self, parent):
        self.parent = parent
        self.dialog = create_tk_panel(parent)
        self.dialog.title("Dataset Sağlık Analizi & Heatmap")
        if getattr(self.dialog, "_panel_host", None) is None:
            self.dialog.geometry("1120x760")
            pencereyi_ortala(self.dialog, parent)
        self.dialog.configure(bg=BG_PANEL)

        # Değişkenler
        self.dataset_var = tk.StringVar()
        varsayilan_output = str(Path.home() / "Downloads" / "Dataset_Analiz_Raporlari")
        self.output_var = tk.StringVar(value=varsayilan_output)
        self.rapor_adi_var = tk.StringVar(value="Dataset_Saglik_Raporu")
        self.iou_var = tk.StringVar()
        self.iou_aktif = tk.BooleanVar(value=False)
        self.iou_esik_var = tk.DoubleVar(value=0.90)
        self.otomatik_ac = tk.BooleanVar(value=True)
        self.rapor_konum_var = tk.BooleanVar(value=True)
        self.rapor_boyut_var = tk.BooleanVar(value=True)
        self.rapor_sinif_var = tk.BooleanVar(value=True)
        self.rapor_kalite_var = tk.BooleanVar(value=True)
        self.rapor_renk_var = tk.BooleanVar(value=True)

        self._kur()

    def _guncelle_baslat_butonu(self):
        if not hasattr(self, "baslat_btn"):
            return
        secili = [
            self.rapor_konum_var.get(),
            self.rapor_boyut_var.get(),
            self.rapor_sinif_var.get(),
            self.rapor_kalite_var.get(),
            self.rapor_renk_var.get(),
        ]
        adet = sum(bool(x) for x in secili)
        if adet == 5:
            self.baslat_btn.configure(
                text="📊   Dataset Sağlık Analizini & 5'li Paketi Başlat",
                state="normal",
                bg=BG_BASLAT,
            )
        elif adet > 0:
            self.baslat_btn.configure(
                text=f"📊   Dataset Sağlık Analizini & {adet}'li Paketi Başlat",
                state="normal",
                bg=BG_BASLAT,
            )
        else:
            self.baslat_btn.configure(
                text="⚠️   Rapor Seçilmedi (En Az Birini Dahil Edin)",
                state="disabled",
                bg="#273544",
            )

    def _kur(self):
        govde = tk.Frame(self.dialog, bg=BG_PANEL, padx=16, pady=12)
        govde.pack(fill="both", expand=True)
        govde.columnconfigure(0, weight=1)
        govde.rowconfigure(0, weight=0)  # Üst Klasör Kartı
        govde.rowconfigure(1, weight=1)  # 2 Sütunlu Orta Gövde (Dikeyde Tam Uzanan)

        # =========================================================================
        # 1. ADIM: VERİSETİ KAYNAĞI VE RAPOR ÇIKTI HEDEFİ (Kompakt 2 Sütunlu Bar)
        # =========================================================================
        kart1 = tk.Frame(
            govde, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=14, pady=8,
        )
        kart1.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        kart1.columnconfigure(0, weight=1, uniform="klasor_col")
        kart1.columnconfigure(1, weight=0)
        kart1.columnconfigure(2, weight=1, uniform="klasor_col")

        klasor_baslik = tk.Frame(kart1, bg=BG_KUTU)
        klasor_baslik.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 6))
        tk.Label(
            klasor_baslik, text="📁  Dizin Yapılandırması",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 10, "bold")
        ).pack(side="left")

        # Sol Kolon: Dataset Klasörü
        sol_kutu = tk.Frame(kart1, bg=BG_KUTU)
        sol_kutu.grid(row=1, column=0, sticky="ew", padx=(0, 4))
        sol_kutu.columnconfigure(1, weight=1)

        tk.Label(sol_kutu, text="Kaynak:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 6))

        self.ds_entry = tk.Entry(
            sol_kutu, textvariable=self.dataset_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            bd=0, highlightthickness=1, highlightbackground="#132c42",
        )
        self.ds_entry.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 6))

        tk.Button(
            sol_kutu, text="Seç", command=self._dataset_sec,
            bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER, fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2",
            bd=0, padx=12, pady=3,
        ).grid(row=0, column=2)

        # Orta Bağlantı Oku
        tk.Label(kart1, text="➔", bg=BG_KUTU, fg="#38bdf8", font=("Segoe UI", 11, "bold")).grid(row=1, column=1, padx=6)

        # Sağ Kolon: Heatmap Kayıt Klasörü
        sag_kutu = tk.Frame(kart1, bg=BG_KUTU)
        sag_kutu.grid(row=1, column=2, sticky="ew", padx=(4, 0))
        sag_kutu.columnconfigure(1, weight=1)

        tk.Label(sag_kutu, text="Hedef:", bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 6))

        self.out_entry = tk.Entry(
            sag_kutu, textvariable=self.output_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            bd=0, highlightthickness=1, highlightbackground="#132c42",
        )
        self.out_entry.grid(row=0, column=1, sticky="ew", ipady=4, padx=(0, 6))

        tk.Button(
            sag_kutu, text="Seç", command=self._output_sec,
            bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER, fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", cursor="hand2",
            bd=0, padx=12, pady=3,
        ).grid(row=0, column=2)

        # =========================================================================
        # 2 SÜTUNLU MODERN GÖVDE (50 / 50 DENGELİ GRID - DİKEYDE TAM UZANAN)
        # =========================================================================
        orta_govde = tk.Frame(govde, bg=BG_PANEL)
        orta_govde.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        orta_govde.columnconfigure(0, weight=1, uniform="orta")
        orta_govde.columnconfigure(1, weight=1, uniform="orta")
        orta_govde.rowconfigure(0, weight=1)

        sol_kolon = tk.Frame(orta_govde, bg=BG_PANEL)
        sol_kolon.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        sol_kolon.columnconfigure(0, weight=1)
        sol_kolon.rowconfigure(0, weight=1)

        sag_kolon = tk.Frame(orta_govde, bg=BG_PANEL)
        sag_kolon.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        sag_kolon.columnconfigure(0, weight=1)
        sag_kolon.rowconfigure(0, weight=0)
        sag_kolon.rowconfigure(1, weight=1)
        sag_kolon.rowconfigure(2, weight=0)

        # -------------------------------------------------------------------------
        # SOL KOLON: 5'Lİ ANALİZ PAKETİ VE RAPOR SEÇİMİ
        # -------------------------------------------------------------------------
        kart2 = tk.Frame(
            sol_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=16, pady=12,
        )
        kart2.grid(row=0, column=0, sticky="nsew")
        kart2.columnconfigure(0, weight=1)

        kart2_baslik = tk.Frame(kart2, bg=BG_KUTU)
        kart2_baslik.pack(fill="x", pady=(0, 8))
        tk.Label(
            kart2_baslik, text="📊  Analiz Paketleri (5 Tematik Slayt)",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        # Rapor Paket Adı Girişi
        rapor_adi_frame = tk.Frame(kart2, bg=BG_KUTU)
        rapor_adi_frame.pack(fill="x", pady=(0, 8))
        rapor_adi_frame.columnconfigure(1, weight=1)

        tk.Label(
            rapor_adi_frame, text="Rapor Adı:", bg=BG_KUTU, fg="#e2e8f0",
            font=("Segoe UI", 9, "bold")
        ).grid(row=0, column=0, sticky="w", padx=(0, 8))

        tk.Entry(
            rapor_adi_frame, textvariable=self.rapor_adi_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            bd=0, highlightthickness=1, highlightbackground="#132c42",
        ).grid(row=0, column=1, sticky="ew", ipady=4)

        # 5'li Analiz Kartları
        slaytlar_frame = tk.Frame(kart2, bg=BG_KUTU)
        slaytlar_frame.pack(fill="both", expand=True)
        slaytlar_frame.columnconfigure(0, weight=1)

        def _paket_karti(parent, icon, baslik, detay, accent_color, bg_card, var):
            k = tk.Frame(
                parent, bg=bg_card, bd=1, relief="flat",
                highlightthickness=1, highlightbackground=accent_color,
                padx=12, pady=10, cursor="hand2",
            )
            k.pack(fill="x", pady=4)
            k.columnconfigure(1, weight=1)

            # Sol ikon ve başlık (Sabit piksel kutusu ile tam dikey+yatay ortalama)
            ust = tk.Frame(k, bg=bg_card, cursor="hand2")
            ust.pack(fill="x")

            ikon_kutu = tk.Frame(ust, bg=bg_card, width=28, height=22, cursor="hand2")
            ikon_kutu.pack_propagate(False)
            ikon_kutu.pack(side="left", padx=(0, 6))

            lbl_ikon = tk.Label(
                ikon_kutu, text=icon.replace("\ufe0f", ""), bg=bg_card, fg="#ffffff",
                font=("Segoe UI Emoji", 10), anchor="center", cursor="hand2",
            )
            lbl_ikon.place(relx=0.5, rely=0.5, anchor="center")

            lbl_baslik = tk.Label(
                ust, text=baslik, bg=bg_card, fg="#ffffff",
                font=("Segoe UI", 9, "bold"), anchor="w", cursor="hand2",
            )
            lbl_baslik.pack(side="left", fill="y")

            lbl_rozet = tk.Label(
                ust, text="Dahil", bg="#071b29", fg=accent_color,
                font=("Segoe UI", 8, "bold"), padx=6, pady=1, cursor="hand2",
            )
            lbl_rozet.pack(side="right")

            def _guncelle_kart():
                akt = bool(var.get())
                if akt:
                    k.configure(bg=bg_card, highlightbackground=accent_color)
                    ust.configure(bg=bg_card)
                    ikon_kutu.configure(bg=bg_card)
                    lbl_ikon.configure(bg=bg_card, fg="#ffffff")
                    lbl_baslik.configure(bg=bg_card, fg="#ffffff")
                    lbl_rozet.configure(
                        text="Dahil",
                        bg="#071b29",
                        fg=accent_color,
                    )
                else:
                    bg_pasif = "#0b121b"
                    hl_pasif = "#1e293b"
                    k.configure(bg=bg_pasif, highlightbackground=hl_pasif)
                    ust.configure(bg=bg_pasif)
                    ikon_kutu.configure(bg=bg_pasif)
                    lbl_ikon.configure(bg=bg_pasif, fg="#64748b")
                    lbl_baslik.configure(bg=bg_pasif, fg="#64748b")
                    lbl_rozet.configure(
                        text="Dahil Değil",
                        bg="#182230",
                        fg="#64748b",
                    )

            def _toggle_kart(event=None):
                var.set(not var.get())
                _guncelle_kart()
                self._guncelle_baslat_butonu()

            for w in (k, ust, ikon_kutu, lbl_ikon, lbl_baslik, lbl_rozet):
                w.bind("<Button-1>", _toggle_kart)

            _guncelle_kart()
            return k

        _paket_karti(
            slaytlar_frame, "🗺️", "[1/5] Konum",
            "", "#10b981", "#051713", self.rapor_konum_var
        )
        _paket_karti(
            slaytlar_frame, "📐", "[2/5] Boyut",
            "", "#34d399", "#0f3328", self.rapor_boyut_var
        )
        _paket_karti(
            slaytlar_frame, "🏷️", "[3/5] Sınıf Dağılımı",
            "", "#2dd4bf", "#05191d", self.rapor_sinif_var
        )
        _paket_karti(
            slaytlar_frame, "🔍", "[4/5] Çözünürlük",
            "", "#4ade80", "#103622", self.rapor_kalite_var
        )
        _paket_karti(
            slaytlar_frame, "🎨", "[5/5] Renk, Işık",
            "", "#6ee7b7", "#061a18", self.rapor_renk_var
        )

        # -------------------------------------------------------------------------
        # SAĞ KOLON: AKILLI FİLTRE & EYLEM MERKEZİ
        # -------------------------------------------------------------------------
        # 1. IoU Ayıklama Filtresi Kartı
        self.kart_iou = tk.Frame(
            sag_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=2, highlightbackground="#122a3d",
            padx=16, pady=12,
        )
        self.kart_iou.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.kart_iou.columnconfigure(0, weight=1)

        iou_ust_satir = tk.Frame(self.kart_iou, bg=BG_KUTU, cursor="hand2")
        iou_ust_satir.pack(fill="x", anchor="w")

        self.btn_toggle_iou = tk.Label(
            iou_ust_satir,
            text="✔" if self.iou_aktif.get() else "",
            font=("Segoe UI", 12, "bold"),
            width=3, height=1, relief="flat", bd=0, cursor="hand2",
            bg="#040e18", fg="#040e18", highlightthickness=2, highlightbackground="#22425d"
        )
        self.btn_toggle_iou.pack(side="left", padx=(0, 8))

        self.iou_baslik_lbl = tk.Label(
            iou_ust_satir,
            text=f"🛡️  Aşırı Çakışan Etiket (IoU > {self.iou_esik_var.get():.2f}) Ayıklama",
            font=("Segoe UI", 10, "bold"), bg=BG_KUTU, fg="#64748b", cursor="hand2"
        )
        self.iou_baslik_lbl.pack(side="left", fill="x", expand=True, anchor="w")


        # IoU Klasör Seçim Çerçevesi
        self.iou_klasor_frame = tk.Frame(self.kart_iou, bg=BG_KUTU)
        self.iou_klasor_frame.pack(fill="x", padx=(34, 0), pady=(0, 6))
        self.iou_klasor_frame.columnconfigure(0, weight=1)

        self.iou_entry = tk.Entry(
            self.iou_klasor_frame, textvariable=self.iou_var, bg=BG_ENTRY, fg="white",
            insertbackground="white", relief="flat", font=("Segoe UI", 9),
            bd=0, highlightthickness=1, highlightbackground="#132c42",
            state="disabled", disabledbackground="#0b1724", disabledforeground="#475569"
        )
        self.iou_entry.grid(row=0, column=0, sticky="ew", ipady=5, padx=(0, 8))

        self.iou_button = tk.Button(
            self.iou_klasor_frame, text="📂 Hedef Klasör", command=self._iou_sec,
            bg=BG_BTN_SEC, activebackground=BG_BTN_SEC_HOVER, fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", cursor="hand2",
            bd=0, padx=12, pady=4, state="disabled", disabledforeground="#475569"
        )
        self.iou_button.grid(row=0, column=1)

        # -----------------------------------------------------------------
        # IoU Eşik Ayar Alanı (Slider) - Kutu Aktifken Ayarlanabilir
        # -----------------------------------------------------------------
        self.iou_ayar_frame = tk.Frame(self.kart_iou, bg=BG_KUTU)
        self.iou_ayar_frame.pack(fill="x", padx=(34, 0), pady=(4, 2))

        # Eşik Başlığı ve Değer Göstergesi
        iou_ayar_ust = tk.Frame(self.iou_ayar_frame, bg=BG_KUTU)
        iou_ayar_ust.pack(fill="x", pady=(0, 6))

        self.lbl_iou_ayar_baslik = tk.Label(
            iou_ayar_ust, text="🎯 Çakışma Hassasiyeti (IoU Eşiği):",
            font=("Segoe UI", 9, "bold"), bg=BG_KUTU, fg="#64748b"
        )
        self.lbl_iou_ayar_baslik.pack(side="left")

        self.lbl_iou_deger = tk.Label(
            iou_ayar_ust,
            text=f"IoU > {self.iou_esik_var.get():.2f} (%{int(round(self.iou_esik_var.get()*100))})",
            font=("Segoe UI", 9, "bold"), bg="#0a1926", fg="#64748b",
            padx=8, pady=2, relief="flat", bd=0, highlightthickness=1, highlightbackground="#1e3a53"
        )
        self.lbl_iou_deger.pack(side="right")

        # Slider (0.50 - 0.99, adım 0.01)
        self.iou_slider = tk.Scale(
            self.iou_ayar_frame,
            from_=0.50, to=0.99, resolution=0.01,
            orient="horizontal", variable=self.iou_esik_var,
            showvalue=0, command=self._iou_slider_degisti,
            bg="#000000", fg="#34d399", activebackground="#1a1a1a",
            troughcolor="#0a1a29", highlightthickness=0, bd=0,
            sliderrelief="flat", state="disabled", cursor="hand2"
        )
        self.iou_slider.pack(fill="x", pady=(2, 6))


        # IoU Kartı Tıklama ve Hover Fonksiyonları
        def _toggle_iou(event=None):
            self.iou_aktif.set(not self.iou_aktif.get())
            self._iou_durumunu_guncelle()

        def _on_hover_iou(event=None):
            if not self.iou_aktif.get():
                self.kart_iou.configure(highlightbackground="#234c6e")

        def _on_leave_iou(event=None):
            if not self.iou_aktif.get():
                self.kart_iou.configure(highlightbackground="#122a3d")

        for w in (iou_ust_satir, self.btn_toggle_iou, self.iou_baslik_lbl):
            w.bind("<Button-1>", _toggle_iou)
            w.bind("<Enter>", _on_hover_iou)
            w.bind("<Leave>", _on_leave_iou)

        # 2. Hızlı Veri Seti Önizleme Kartı (IoU kartının hemen altında)
        self.kart_onizleme = tk.Frame(
            sag_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=16, pady=12,
        )
        self.kart_onizleme.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        self.kart_onizleme.columnconfigure(0, weight=1)

        onizleme_ust = tk.Frame(self.kart_onizleme, bg=BG_KUTU)
        onizleme_ust.pack(fill="x", pady=(0, 8))

        tk.Label(
            onizleme_ust, text="⚡  Hızlı Önizleme",
            bg=BG_KUTU, fg=FG_VURGU, font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        self.lbl_onizleme_durum = tk.Label(
            onizleme_ust, text="Klasör seçilmedi",
            bg="#091a2a", fg="#64748b", font=("Segoe UI", 8, "bold"),
            padx=8, pady=2,
        )
        self.lbl_onizleme_durum.pack(side="right")

        # 3 Kompakt Özet Kutusu (Görsel / Toplam Kutu / Yapı)
        metrik_satir = tk.Frame(self.kart_onizleme, bg=BG_KUTU)
        metrik_satir.pack(fill="x", pady=(0, 6))
        for ci in range(3):
            metrik_satir.columnconfigure(ci, weight=1, uniform="oniz_col")

        def _onizleme_kutusu(parent, col, baslik, renk, total_cols=3, font_size=12):
            kutu = tk.Frame(
                parent, bg="#061814", padx=10, pady=7,
                highlightthickness=1, highlightbackground="#12352a",
            )
            kutu.grid(
                row=0, column=col, sticky="nsew",
                padx=(0 if col == 0 else 3, 0 if col == total_cols - 1 else 3),
            )
            tk.Label(kutu, text=baslik, bg="#061814", fg="#86a89c", font=("Segoe UI", 8, "bold")).pack(anchor="w")
            val_lbl = tk.Label(kutu, text="-", bg="#061814", fg=renk, font=("Segoe UI", font_size, "bold"))
            val_lbl.pack(anchor="w", pady=(2, 0))
            return val_lbl

        self.lbl_oniz_gorsel = _onizleme_kutusu(metrik_satir, 0, "GÖRSEL", "#6ee7b7", 3, 13)
        self.lbl_oniz_etiket = _onizleme_kutusu(metrik_satir, 1, "TOPLAM KUTU", "#34d399", 3, 13)
        self.lbl_oniz_yapi = _onizleme_kutusu(metrik_satir, 2, "YAPI", "#10b981", 3, 12)

        # 4'lü Kutu Dağılımı Satırı (Kutusuz / 1 Kutulu / 2 Kutulu / 2+ Kutulu)
        dagilim_satir = tk.Frame(self.kart_onizleme, bg=BG_KUTU)
        dagilim_satir.pack(fill="x", pady=(0, 8))
        for ci in range(4):
            dagilim_satir.columnconfigure(ci, weight=1, uniform="dag_col")

        self.lbl_oniz_kutusuz = _onizleme_kutusu(dagilim_satir, 0, "KUTUSUZ (0)", "#86efac", 4, 11)
        self.lbl_oniz_bir = _onizleme_kutusu(dagilim_satir, 1, "1 KUTULU", "#4ade80", 4, 11)
        self.lbl_oniz_iki = _onizleme_kutusu(dagilim_satir, 2, "2 KUTULU", "#34d399", 4, 11)
        self.lbl_oniz_iki_arti = _onizleme_kutusu(dagilim_satir, 3, "2+ KUTULU", "#2dd4bf", 4, 11)

        self.lbl_onizleme_klasor = tk.Label(
            self.kart_onizleme,
            text="Kaynak klasör seçildiğinde görsel, kutu dağılımı ve sınıf sayıları burada anında görünür.",
            bg="#051512", fg="#86a89c", font=("Segoe UI", 8),
            anchor="w", justify="left", padx=10, pady=6,
            highlightthickness=1, highlightbackground="#103026",
        )
        self.lbl_onizleme_klasor.pack(fill="x")

        # 3. Çalıştırma & Raporlama Aksiyon Kartı
        islem_kart = tk.Frame(
            sag_kolon, bg=BG_KUTU, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#16382b",
            padx=16, pady=12,
        )
        islem_kart.grid(row=2, column=0, sticky="ew")

        # Otomatik Açma Kartı (Tıklanabilir Toggle)
        oto_kart = tk.Frame(
            islem_kart, bg="#071724", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#132c3f",
            padx=10, pady=8, cursor="hand2"
        )
        oto_kart.pack(fill="x", pady=(0, 10))

        self.btn_toggle_oto = tk.Label(
            oto_kart, text="✔" if self.otomatik_ac.get() else "",
            font=("Segoe UI", 11, "bold"), width=3, height=1,
            bg="#10b981" if self.otomatik_ac.get() else "#040e18",
            fg="white" if self.otomatik_ac.get() else "#040e18",
            relief="flat", bd=0, cursor="hand2"
        )
        self.btn_toggle_oto.pack(side="left", padx=(0, 8))

        self.oto_lbl = tk.Label(
            oto_kart,
            text="Sonuçları Göster",
            font=("Segoe UI", 9, "bold"), bg="#071724", fg="#e2e8f0", cursor="hand2"
        )
        self.oto_lbl.pack(side="left", fill="x", expand=True, anchor="w")

        def _toggle_oto(event=None):
            self.otomatik_ac.set(not self.otomatik_ac.get())
            akt = self.otomatik_ac.get()
            self.btn_toggle_oto.configure(
                text="✔" if akt else "",
                bg="#10b981" if akt else "#040e18",
                fg="white" if akt else "#040e18",
                highlightthickness=0 if akt else 2,
                highlightbackground="#22425d"
            )
            oto_kart.configure(
                bg="#082538" if akt else "#071724",
                highlightbackground="#10b981" if akt else "#132c3f"
            )
            self.oto_lbl.configure(bg="#082538" if akt else "#071724")

        for w in (oto_kart, self.btn_toggle_oto, self.oto_lbl):
            w.bind("<Button-1>", _toggle_oto)


        # Büyük Başlat Butonu
        self.baslat_btn = tk.Button(
            islem_kart,
            text="📊   Dataset Sağlık Analizini & 3'lü Paketi Başlat",
            command=self._onayla,
            bg=BG_BASLAT,
            activebackground=BG_BASLAT_AKTIF,
            fg="white",
            font=("Segoe UI", 11, "bold"),
            relief="flat",
            cursor="hand2",
            bd=0,
            padx=20,
            pady=10,
            height=2,
        )
        self.baslat_btn.pack(fill="x")

        self._iou_durumunu_guncelle()

    def _dataset_sec(self):
        yol = filedialog.askdirectory(parent=self.dialog, title="Dataset Klasörünü Seçin")
        if yol:
            self.dataset_var.set(yol)
            self._hizli_yolo_kontrol(yol)

    def _hizli_yolo_kontrol(self, yol):
        """Klasördeki YOLO yapısını, görsel/etiket eşleşmelerini ve kutu dağılımını gerçek verilerle analiz eder."""
        p = Path(yol)
        yolo_klasorleri = [k for k in ("train", "valid", "val", "test", "images", "labels") if (p / k).exists()]

        self._onizleme_token = getattr(self, "_onizleme_token", 0) + 1
        mevcut_token = self._onizleme_token

        if hasattr(self, "lbl_onizleme_durum") and self.dialog.winfo_exists():
            self.lbl_onizleme_durum.config(text="Analiz ediliyor...", fg="#38bdf8", bg="#0c233a")
            self.lbl_oniz_gorsel.config(text="...")
            self.lbl_oniz_etiket.config(text="...")
            self.lbl_oniz_yapi.config(text="...")
            self.lbl_oniz_kutusuz.config(text="...")
            self.lbl_oniz_bir.config(text="...")
            self.lbl_oniz_iki.config(text="...")
            self.lbl_oniz_iki_arti.config(text="...")
            self.lbl_onizleme_klasor.config(text=f"📁 {p.name} taranıyor...", fg="#cbd5e1")

        # Gerçek arka plan görsel & etiket kutu analizi
        def _say():
            img_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
            haric_txt = {"classes.txt", "rapor.txt", "readme.txt", "notes.txt"}
            gorseller = []
            txt_by_stem = {}
            toplam_txt_dosya = 0

            try:
                for root, _dirs, files in os.walk(yol):
                    root_p = Path(root)
                    for f in files:
                        ext = Path(f).suffix.lower()
                        if ext in img_exts:
                            gorseller.append(root_p / f)
                        elif ext == ".txt" and f.lower() not in haric_txt:
                            toplam_txt_dosya += 1
                            txt_p = root_p / f
                            stem = txt_p.stem
                            if stem not in txt_by_stem:
                                txt_by_stem[stem] = txt_p
            except Exception:
                pass

            def _etiket_yolu_bul(img_p: Path):
                # 1. Aynı klasörde .txt
                ayni = img_p.with_suffix(".txt")
                if ayni.exists():
                    return ayni
                # 2. YOLO images -> labels karşılığı
                parts = list(img_p.parts)
                for idx in range(len(parts) - 1, -1, -1):
                    if parts[idx].lower() == "images":
                        parts[idx] = "labels"
                        aday = Path(*parts).with_suffix(".txt")
                        if aday.exists():
                            return aday
                        break
                # 3. Kök altında labels/<stem>.txt
                kok_lbl = p / "labels" / f"{img_p.stem}.txt"
                if kok_lbl.exists():
                    return kok_lbl
                # 4. Stem bazlı eşleşme
                return txt_by_stem.get(img_p.stem)

            gorsel_adet = len(gorseller)
            eslesen_txt = 0
            toplam_kutu = 0
            kutusuz = 0
            bir_kutulu = 0
            iki_kutulu = 0
            iki_arti_kutulu = 0
            siniflar = set()

            for img_p in gorseller:
                if getattr(self, "_onizleme_token", 0) != mevcut_token:
                    return
                txt_p = _etiket_yolu_bul(img_p)
                kutu_sayisi = 0
                if txt_p is not None and txt_p.is_file():
                    eslesen_txt += 1
                    try:
                        icerik = txt_p.read_text(encoding="utf-8", errors="ignore")
                        for satir in icerik.splitlines():
                            parcalar = satir.strip().split()
                            if len(parcalar) >= 5:
                                try:
                                    cls_id = int(float(parcalar[0]))
                                    float(parcalar[1])
                                    float(parcalar[2])
                                    float(parcalar[3])
                                    float(parcalar[4])
                                    kutu_sayisi += 1
                                    siniflar.add(cls_id)
                                except ValueError:
                                    continue
                    except Exception:
                        pass

                toplam_kutu += kutu_sayisi
                if kutu_sayisi == 0:
                    kutusuz += 1
                elif kutu_sayisi == 1:
                    bir_kutulu += 1
                elif kutu_sayisi == 2:
                    iki_kutulu += 1
                else:
                    iki_arti_kutulu += 1

            yapi_metin = "/".join(yolo_klasorleri[:3]) if yolo_klasorleri else "Düz Klasör"
            if gorsel_adet == 0:
                durum_txt, durum_fg, durum_bg = "⚠ Görsel Yok", "#f43f5e", "#2b0d15"
            elif toplam_kutu == 0:
                durum_txt, durum_fg, durum_bg = "⚠ Kutu Yok", "#f59e0b", "#2a1d08"
            else:
                durum_txt, durum_fg, durum_bg = "✓ Doğrulandı", "#34d399", "#072a1e"

            ort_kutu = (toplam_kutu / gorsel_adet) if gorsel_adet > 0 else 0.0
            ozet_alt = (
                f"📁 {p.name}   •   {eslesen_txt:,}/{toplam_txt_dosya:,} .txt   •   "
                f"{len(siniflar)} sınıf   •   Ort. {ort_kutu:.2f} kutu/görsel"
            )

            def _goster():
                if not self.dialog.winfo_exists():
                    return
                if getattr(self, "_onizleme_token", 0) != mevcut_token:
                    return
                if hasattr(self, "lbl_onizleme_durum"):
                    self.lbl_onizleme_durum.config(text=durum_txt, fg=durum_fg, bg=durum_bg)
                    self.lbl_oniz_gorsel.config(text=f"{gorsel_adet:,}")
                    self.lbl_oniz_etiket.config(text=f"{toplam_kutu:,}")
                    self.lbl_oniz_yapi.config(text=yapi_metin)
                    self.lbl_oniz_kutusuz.config(text=f"{kutusuz:,}")
                    self.lbl_oniz_bir.config(text=f"{bir_kutulu:,}")
                    self.lbl_oniz_iki.config(text=f"{iki_kutulu:,}")
                    self.lbl_oniz_iki_arti.config(text=f"{iki_arti_kutulu:,}")
                    self.lbl_onizleme_klasor.config(
                        text=ozet_alt,
                        fg="#34d399" if (gorsel_adet > 0 and toplam_kutu > 0) else "#fbbf24",
                    )
            self.dialog.after(0, _goster)

        threading.Thread(target=_say, daemon=True).start()

    def _output_sec(self):
        yol = filedialog.askdirectory(parent=self.dialog, title="Heatmap Kayıt Klasörünü Seçin")
        if yol:
            self.output_var.set(yol)

    def _iou_sec(self):
        yol = filedialog.askdirectory(parent=self.dialog, title="Hatalı Görsellerin Taşınacağı Klasörü Seçin")
        if yol:
            self.iou_var.set(yol)

    def _iou_slider_degisti(self, val):
        try:
            deger = float(val)
        except (ValueError, TypeError):
            deger = float(self.iou_esik_var.get())
        
        akt = bool(self.iou_aktif.get())
        fg_val = "#34d399" if akt else "#64748b"
        bg_badge = "#064e3b" if akt else "#0a1926"
        hl_badge = "#10b981" if akt else "#1e3a53"
        self.lbl_iou_deger.config(
            text=f"IoU > {deger:.2f} (%{int(round(deger * 100))})",
            fg=fg_val, bg=bg_badge, highlightbackground=hl_badge
        )
        self.iou_baslik_lbl.config(
            text=f"🛡️  Aşırı Çakışan Etiket (IoU > {deger:.2f}) Ayıklama"
        )
        self._preset_renklerini_guncelle(deger)

    def _iou_preset_sec(self, val):
        if not self.iou_aktif.get():
            return
        self.iou_esik_var.set(val)
        self._iou_slider_degisti(val)

    def _preset_renklerini_guncelle(self, gecerli_deger=None):
        if gecerli_deger is None:
            try:
                gecerli_deger = float(self.iou_esik_var.get())
            except Exception:
                gecerli_deger = 0.90
        
        akt = bool(self.iou_aktif.get())
        for val, btn in getattr(self, "preset_btn_listesi", []):
            eslesti = abs(val - gecerli_deger) < 0.005
            if not akt:
                btn.config(
                    state="disabled",
                    bg="#081420", fg="#475569",
                    activebackground="#081420", activeforeground="#475569"
                )
            else:
                btn.config(state="normal")
                if eslesti:
                    btn.config(
                        bg="#10b981", fg="#ffffff",
                        activebackground="#059669", activeforeground="#ffffff"
                    )
                else:
                    btn.config(
                        bg="#0f2d4a", fg="#93c5fd",
                        activebackground="#1e3a53", activeforeground="#ffffff"
                    )

    def _iou_durumunu_guncelle(self):
        akt = bool(self.iou_aktif.get())
        try:
            val = float(self.iou_esik_var.get())
        except Exception:
            val = 0.90

        if akt:
            bg_renk = "#082538"
            hl_renk = "#10b981"
            fg_baslik = "#34d399"
            self.btn_toggle_iou.configure(
                text="✔", bg="#10b981", fg="#ffffff", highlightthickness=0
            )
            self.iou_entry.config(state="normal", disabledbackground=BG_ENTRY, disabledforeground="white")
            self.iou_button.config(state="normal")
            self.iou_slider.config(state="normal", troughcolor="#064e3b", bg="#000000", activebackground="#1a1a1a")
            self.lbl_iou_ayar_baslik.config(fg="#38bdf8")
        else:
            bg_renk = BG_KUTU
            hl_renk = "#122a3d"
            fg_baslik = "#64748b"
            self.btn_toggle_iou.configure(
                text="", bg="#040e18", fg="#040e18", highlightthickness=2, highlightbackground="#22425d"
            )
            self.iou_entry.config(state="disabled")
            self.iou_button.config(state="disabled")
            self.iou_slider.config(state="disabled", troughcolor="#0a1a29", bg="#040e18", activebackground="#040e18")
            self.lbl_iou_ayar_baslik.config(fg="#64748b")

        self.kart_iou.configure(bg=bg_renk, highlightbackground=hl_renk)
        self.btn_toggle_iou.master.configure(bg=bg_renk)
        self.iou_baslik_lbl.configure(bg=bg_renk, fg=fg_baslik)
        self.iou_klasor_frame.configure(bg=bg_renk)
        self.iou_ayar_frame.configure(bg=bg_renk)
        self.lbl_iou_ayar_baslik.master.configure(bg=bg_renk)
        self.lbl_iou_ayar_baslik.configure(bg=bg_renk)
        self.iou_slider.configure(bg="#000000" if akt else "#040e18")

        self._iou_slider_degisti(val)

    def _onayla(self):
        dataset = self.dataset_var.get().strip()
        output = self.output_var.get().strip()
        rapor_adi = self.rapor_adi_var.get().strip() or "Dataset_Saglik_Raporu"
        iou_hedefi = self.iou_var.get().strip() if self.iou_aktif.get() else ""

        secili_paketler = {
            "konum": bool(self.rapor_konum_var.get()),
            "boyut": bool(self.rapor_boyut_var.get()),
            "sinif": bool(self.rapor_sinif_var.get()),
            "kalite": bool(self.rapor_kalite_var.get()),
            "renk": bool(self.rapor_renk_var.get()),
        }
        if not any(secili_paketler.values()):
            messagebox.showwarning(
                "Uyarı",
                "Lütfen en az bir analiz raporunu dahil edin.",
                parent=self.dialog,
            )
            return

        if not dataset or not os.path.isdir(dataset):
            messagebox.showerror("Hata", "Lütfen geçerli bir dataset klasörü seçin.", parent=self.dialog)
            return
        if not output:
            messagebox.showerror("Hata", "Lütfen rapor kayıt klasörünü belirleyin.", parent=self.dialog)
            return
        if self.iou_aktif.get() and not iou_hedefi:
            messagebox.showerror("Hata", "Lütfen hatalı dosyalar için hedef klasör seçin.", parent=self.dialog)
            return

        gunluk_yaz(self.parent, "[Analiz] Dataset sağlık analizi başlatıldı...")
        self.baslat_btn.config(state="disabled", text="⏳   Analiz Yapılıyor...")

        iou_esik = float(self.iou_esik_var.get()) if self.iou_aktif.get() else 0.90
        oto_ac = bool(self.otomatik_ac.get())

        def isci():
            try:
                _run_analiz(
                    dataset, output, iou_hedefi, oto_ac, self.parent,
                    rapor_adi=rapor_adi, iou_esigi=iou_esik, secili_paketler=secili_paketler
                )
                adet = sum(secili_paketler.values())
                mesaj = (
                    "Dataset sağlık analizi ve 3'lü slayt paketi başarıyla oluşturuldu."
                    if adet == 3
                    else f"Dataset sağlık analizi ve seçilen {adet} adet PNG raporu başarıyla oluşturuldu."
                )
                self.dialog.after(
                    0,
                    lambda: messagebox.showinfo(
                        "Tamamlandı",
                        mesaj,
                        parent=self.dialog,
                    ),
                )
            except Exception as e:
                gunluk_yaz(self.parent, f"[Analiz] KRİTİK HATA: {e}")
                self.dialog.after(
                    0,
                    lambda err=e: messagebox.showerror(
                        "Hata", f"Analiz başarısız:\n{err}", parent=self.dialog
                    ),
                )
            finally:
                def _bitti():
                    if hasattr(self, "baslat_btn") and self.dialog.winfo_exists():
                        self._guncelle_baslat_butonu()
                self.dialog.after(0, _bitti)

        arkaplanda_baslat(isci, parent=self.parent, hata_mesaji="[Analiz] KRİTİK HATA: {e}")


def arayuzden_calistir(parent=None):
    if parent is None:
        return False
    DatasetSaglikPaneli(parent)
    return True

