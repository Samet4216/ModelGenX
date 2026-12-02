"""Videonun istenmeyen kısımlarını bayrak atarak kırpma ve orijinal video üzerine yazma ekranı."""

import gc
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

import cv2
from PIL import Image, ImageTk

from frame_islemleri.video_kirp_motor import (
    sureyi_bicimlendir,
    video_coklu_kirp_uzerine,
)
from ortak.video import video_bilgisi


class _VideoKirpPenceresi:
    def __init__(self, parent, video_yolu, toplam_sure, on_tamamlandi=None):
        from arayuz.embedded import create_tk_dialog

        self.parent = parent
        self.video_yolu = str(video_yolu)
        self.toplam_sure = max(0.1, float(toplam_sure))
        self.on_tamamlandi = on_tamamlandi

        # Zaman & Oynatma
        self.oynuyor = False
        self.oynatma_zamani = 0.0
        self.foto = None
        self.durdur = threading.Event()
        self.kirpma_iptal = threading.Event()
        self.istekler = queue.Queue(maxsize=1)
        self.sonuclar = queue.Queue(maxsize=1)
        self.istek_no = 0

        # Bayraklar ve Seçim Sistemi
        # bayraklar: sıralı saniye listesi, örn: [0.0, 15.2, 42.0, toplam_sure]
        self.bayraklar = [0.0, self.toplam_sure]
        self.secili_bayrak_indeksi = None
        self.secili_aralik_indeksi = None  # (i, i+1) aralığındaki sol bayrak indeksi
        self.suruklenen_bayrak_idx = None

        # Silinen (kırpılan/atılan) aralıklar: list of (baslangic, bitis)
        # Kalan (korunacak) parçalar: list of (baslangic, bitis)
        self.silinen_araliklar = []

        # UI Penceresi
        self.pencere = create_tk_dialog(parent)
        self.pencere.title("Video Kırpıcı - Bayrak Atarak İstenmeyen Bölümleri Sil")
        self.pencere.configure(bg="#030712")
        self.pencere.geometry("1240x840")
        try:
            self.pencere.state("zoomed")
        except tk.TclError:
            pass
        self.pencere.transient(parent)
        self.pencere.grab_set()

        # 1. ÜST BAR: Dosya Adı & Çıkış
        ust_bar = tk.Frame(self.pencere, bg="#081322", padx=16, pady=10)
        ust_bar.pack(fill="x")

        tk.Label(
            ust_bar,
            text=f"🎬  {Path(video_yolu).name}",
            anchor="w",
            bg="#081322",
            fg="#f8fafc",
            font=("Segoe UI", 11, "bold"),
        ).pack(side="left")

        self.sure_ozet_lbl = tk.Label(
            ust_bar,
            text=f"Toplam Süre: {sureyi_bicimlendir(self.toplam_sure)}",
            bg="#081322",
            fg="#94a3b8",
            font=("Segoe UI", 10),
        )
        self.sure_ozet_lbl.pack(side="right")

        # 2. VİDEO ÖNİZLEME ALANI
        self.goruntu = tk.Canvas(self.pencere, bg="#000000", highlightthickness=0)
        self.goruntu.pack(fill="both", expand=True, padx=16, pady=8)

        # 3. CANLI BİLGİ & SEÇİM DETAYI
        self.zaman_metni = tk.StringVar(value=f"Konum: 00:00:00.0 / {sureyi_bicimlendir(self.toplam_sure)}")
        bilgi_bar = tk.Frame(self.pencere, bg="#030712", padx=16)
        bilgi_bar.pack(fill="x", pady=(2, 4))

        tk.Label(
            bilgi_bar,
            textvariable=self.zaman_metni,
            bg="#030712",
            fg="#38bdf8",
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        self.secili_bilgi_lbl = tk.Label(
            bilgi_bar,
            text="Aralık seçmek için zaman çubuğunda iki bayrak arasına tıklayın.",
            bg="#030712",
            fg="#94a3b8",
            font=("Segoe UI", 9),
        )
        self.secili_bilgi_lbl.pack(side="right")

        # 4. İNTERAKTİF ZAMAN ÇUBUĞU (BAYRAKLAR & KIRPMA ARALIKLARI)
        self.zaman_cubugu = tk.Canvas(
            self.pencere, height=64, bg="#081322", highlightthickness=1, highlightbackground="#172b42"
        )
        self.zaman_cubugu.pack(fill="x", padx=16, pady=(0, 6))

        # 5. KONTROL VE EYLEM ARAÇ ÇUBUĞU
        kontroller = tk.Frame(self.pencere, bg="#030712", padx=16, pady=6)
        kontroller.pack(fill="x")

        # Sol Kontroller: Oynat / Bayrak Ekle / Seçili Bayrağı Sil
        sol_btn_kutu = tk.Frame(kontroller, bg="#030712")
        sol_btn_kutu.pack(side="left")

        self.oynat_butonu = tk.Button(
            sol_btn_kutu,
            text="▶ Oynat [SPACE]",
            width=14,
            command=self.oynat,
            bg="#0f2b48",
            activebackground="#1e4e7c",
            fg="#38bdf8",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            pady=5,
        )
        self.oynat_butonu.pack(side="left", padx=(0, 8))

        self.bayrak_ekle_btn = tk.Button(
            sol_btn_kutu,
            text="🚩 Bayrak At [B]",
            command=self.bayrak_at_mevcut_konum,
            bg="#184e77",
            activebackground="#216c9e",
            fg="#ffffff",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=12,
            pady=5,
        )
        self.bayrak_ekle_btn.pack(side="left", padx=(0, 8))

        self.secili_kirp_btn = tk.Button(
            sol_btn_kutu,
            text="✂ Seçili Aralığı Kırp (Sil)",
            command=self.secili_araligi_kirp,
            bg="#451a24",
            activebackground="#be123c",
            fg="#ff4d6d",
            font=("Segoe UI", 9, "bold"),
            relief="flat",
            bd=1,
            highlightthickness=1,
            highlightbackground="#be123c",
            cursor="hand2",
            state="disabled",
            padx=12,
            pady=5,
        )
        self.secili_kirp_btn.pack(side="left", padx=(0, 8))

        self.geri_al_btn = tk.Button(
            sol_btn_kutu,
            text="↺ Kırpmaları Geri Al",
            command=self.kirpmalari_sifirla,
            bg="#1e293b",
            activebackground="#334155",
            fg="#cbd5e1",
            font=("Segoe UI", 9),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=10,
            pady=5,
        )
        self.geri_al_btn.pack(side="left")

        # Sağ Eylem: Orijinal Video Üzerine Kaydet
        sag_btn_kutu = tk.Frame(kontroller, bg="#030712")
        sag_btn_kutu.pack(side="right")

        self.kaydet_butonu = tk.Button(
            sag_btn_kutu,
            text="✓ Onayla ve Orijinal Üzerine Yaz",
            command=self.uygula,
            bg="#be123c",
            activebackground="#e11d48",
            fg="#ffffff",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=16,
            pady=6,
        )
        self.kaydet_butonu.pack(side="right", padx=(8, 0))

        tk.Button(
            sag_btn_kutu,
            text="✕ Vazgeç",
            command=self.kapat,
            bg="#1e293b",
            activebackground="#334155",
            fg="#94a3b8",
            font=("Segoe UI", 9),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=12,
            pady=6,
        ).pack(side="right")

        # 6. ALT BİLGİ & İLERLEME ÇUBUĞU
        alt_bilgi = tk.Frame(self.pencere, bg="#030712", padx=16, pady=4)
        alt_bilgi.pack(fill="x")

        self.durum = tk.StringVar(value="Hazır")
        tk.Label(
            alt_bilgi, textvariable=self.durum, bg="#030712", fg="#94a3b8", font=("Segoe UI", 9), anchor="w"
        ).pack(fill="x", pady=(2, 4))

        self.ilerleme = ttk.Progressbar(alt_bilgi, orient="horizontal", mode="determinate", maximum=100)
        self.ilerleme.pack(fill="x", pady=(0, 8))

        # Video FPS ve Olay Bağlantıları
        cap = cv2.VideoCapture(self.video_yolu)
        try:
            self.fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        finally:
            cap.release()

        self.zaman_cubugu.bind("<ButtonPress-1>", self.cubuk_bas)
        self.zaman_cubugu.bind("<B1-Motion>", self.cubuk_surukle)
        self.zaman_cubugu.bind("<ButtonRelease-1>", self.cubuk_birak)
        self.zaman_cubugu.bind("<ButtonPress-3>", self.sag_tik_bayrak_sil)
        self.pencere.bind("<Configure>", lambda _olay: self.cubugu_ciz())
        self.pencere.bind("<space>", lambda _e: self.oynat())
        self.pencere.bind("<b>", lambda _e: self.bayrak_at_mevcut_konum())
        self.pencere.bind("<B>", lambda _e: self.bayrak_at_mevcut_konum())
        self.pencere.bind("<Delete>", lambda _e: self.secili_araligi_kirp())
        self.pencere.protocol("WM_DELETE_WINDOW", self.kapat)

        self.cozucu_thread = threading.Thread(target=self.frame_cozucu, daemon=True)
        self.cozucu_thread.start()
        self.pencere.after(30, self.kare_sonucunu_goster)
        self.pencere.after(100, lambda: (self.cubugu_ciz(), self.kare_iste(0)))

    # =========================================================================
    # ZAMAN & KOORDİNAT DÖNÜŞÜMLERİ
    # =========================================================================
    def x_to_time(self, x):
        sol, sag = 30, max(35, self.zaman_cubugu.winfo_width() - 30)
        t = min(1.0, max(0.0, (x - sol) / (sag - sol))) * self.toplam_sure
        return round(t, 2)

    def time_to_x(self, saniye):
        sol, sag = 30, max(35, self.zaman_cubugu.winfo_width() - 30)
        return sol + (sag - sol) * (saniye / self.toplam_sure)

    # =========================================================================
    # ZAMAN ÇUBUĞU ÇİZİMİ (BAYRAKLAR, SİLİNEN ALANLAR, İMLEÇ)
    # =========================================================================
    def cubugu_ciz(self):
        cubuk = self.zaman_cubugu
        cubuk.delete("all")
        w = cubuk.winfo_width()
        if w <= 10:
            return

        sol, sag = 30, max(35, w - 30)
        y_cizgi = 30
        h_bar = 14

        # 1. Ana Zaman Rayı (Zemin)
        cubuk.create_rectangle(sol, y_cizgi - h_bar // 2, sag, y_cizgi + h_bar // 2, fill="#131b26", outline="#223d5e", width=1)

        # 2. Silinen (Kırpılan) Aralıkların Taraması
        for s, e in self.silinen_araliklar:
            x1 = self.time_to_x(s)
            x2 = self.time_to_x(e)
            cubuk.create_rectangle(x1, y_cizgi - h_bar // 2, x2, y_cizgi + h_bar // 2, fill="#380e15", outline="#e11d48", width=1)
            # Çarpı çizgisi veya kırmızı silindi deseni
            cubuk.create_line(x1, y_cizgi, x2, y_cizgi, fill="#ff4d6d", width=2, dash=(3, 3))

        # 3. Seçili Olan Aralık Vurgusu (İki bayrak arası seçilmişse)
        if self.secili_aralik_indeksi is not None and self.secili_aralik_indeksi < len(self.bayraklar) - 1:
            s = self.bayraklar[self.secili_aralik_indeksi]
            e = self.bayraklar[self.secili_aralik_indeksi + 1]
            x1 = self.time_to_x(s)
            x2 = self.time_to_x(e)
            cubuk.create_rectangle(x1, y_cizgi - h_bar // 2 - 2, x2, y_cizgi + h_bar // 2 + 2, fill="#be123c", stipple="gray25", outline="#ff4d6d", width=2)

        # 4. Bayrak Çizimleri (Direk & Bayrak Üçgeni)
        for idx, b_saniye in enumerate(self.bayraklar):
            bx = self.time_to_x(b_saniye)
            secili = (idx == self.secili_bayrak_indeksi)

            renk = "#00d2ff" if secili else ("#38bdf8" if (idx == 0 or idx == len(self.bayraklar) - 1) else "#fbbf24")
            # Bayrak Direği
            cubuk.create_line(bx, 10, bx, 50, fill=renk, width=2 if not secili else 3)
            # Bayrak Flama Üçgeni
            cubuk.create_polygon(bx, 10, bx + 12, 16, bx, 22, fill=renk, outline="#ffffff" if secili else "")
            # Alt tutamaç dairesi
            cubuk.create_oval(bx - 4, y_cizgi - 4, bx + 4, y_cizgi + 4, fill=renk, outline="#ffffff")

        # 5. Oynatma Kafası (Kırmızı Canlı İmleç)
        kx = self.time_to_x(self.oynatma_zamani)
        cubuk.create_line(kx, 6, kx, 54, fill="#ff0055", width=2)
        cubuk.create_polygon(kx - 5, 6, kx + 5, 6, kx, 14, fill="#ff0055", outline="#ffffff")

        # Zaman Etiketleri
        cubuk.create_text(sol, 56, text="00:00:00", fill="#94a3b8", anchor="w", font=("Segoe UI", 8))
        cubuk.create_text(sag, 56, text=sureyi_bicimlendir(self.toplam_sure), fill="#94a3b8", anchor="e", font=("Segoe UI", 8))

    # =========================================================================
    # KULLANICI ETKİLEŞİMİ (TIKLAMA, SÜRÜKLEME, SEÇİM)
    # =========================================================================
    def cubuk_bas(self, olay):
        hedef_zaman = self.x_to_time(olay.x)

        # 1. Bayrak tutamaçlarına yakınlık kontrolü (±8 px)
        tiklanan_bayrak = None
        for idx, b_saniye in enumerate(self.bayraklar):
            bx = self.time_to_x(b_saniye)
            if abs(olay.x - bx) <= 9:
                tiklanan_bayrak = idx
                break

        if tiklanan_bayrak is not None:
            self.suruklenen_bayrak_idx = tiklanan_bayrak
            self.secili_bayrak_indeksi = tiklanan_bayrak
            self.secili_aralik_indeksi = None
            self.secili_kirp_btn.configure(state="disabled")
            self.secili_bilgi_lbl.configure(
                text=f"🚩 Seçili Bayrak: {sureyi_bicimlendir(self.bayraklar[tiklanan_bayrak])} (Sürükleyebilir veya sağ tıkla silebilirsiniz)",
                fg="#38bdf8",
            )
            self.kare_iste(self.bayraklar[tiklanan_bayrak])
            self.cubugu_ciz()
            return "break"

        # 2. İki bayrak arasındaki bir aralığa tıklandıysa aralığı seç
        self.suruklenen_bayrak_idx = None
        secilen_aralik = None
        for i in range(len(self.bayraklar) - 1):
            if self.bayraklar[i] <= hedef_zaman <= self.bayraklar[i + 1]:
                secilen_aralik = i
                break

        if secilen_aralik is not None:
            self.secili_aralik_indeksi = secilen_aralik
            self.secili_bayrak_indeksi = None
            s = self.bayraklar[secilen_aralik]
            e = self.bayraklar[secilen_aralik + 1]
            fark = e - s

            # Eğer bu aralık zaten silinmişse durumu belirt
            zaten_silindi = any(abs(ss - s) < 0.05 and abs(ee - e) < 0.05 for ss, ee in self.silinen_araliklar)
            if zaten_silindi:
                self.secili_kirp_btn.configure(state="disabled", text="✕ Bu Aralık Zaten Kırpıldı")
                self.secili_bilgi_lbl.configure(
                    text=f"Kırpılmış Bölge: {sureyi_bicimlendir(s)} - {sureyi_bicimlendir(e)} ({fark:.1f} sn silinecek)",
                    fg="#ff4d6d",
                )
            else:
                self.secili_kirp_btn.configure(state="normal", text="✂ Seçili Aralığı Kırp (Sil)")
                self.secili_bilgi_lbl.configure(
                    text=f"Seçili Aralık: {sureyi_bicimlendir(s)} - {sureyi_bicimlendir(e)} (Süre: {fark:.1f} sn) -> Kırpmak için butona basın",
                    fg="#ff4d6d",
                )

        # Oynatma kafasını tıklandığı yere getir
        self.oynatma_zamani = hedef_zaman
        self.kare_iste(self.oynatma_zamani)
        self.cubugu_ciz()
        self.zaman_yaz(self.oynatma_zamani)
        return "break"

    def cubuk_surukle(self, olay):
        hedef_zaman = self.x_to_time(olay.x)

        if self.suruklenen_bayrak_idx is not None:
            idx = self.suruklenen_bayrak_idx
            # İlk ve son bayraklar sınırda kalsın, aradakiler sürüklensin
            if idx > 0 and idx < len(self.bayraklar) - 1:
                eski_zaman = self.bayraklar[idx]
                sol_limit = self.bayraklar[idx - 1] + 0.1
                sag_limit = self.bayraklar[idx + 1] - 0.1
                yeni_zaman = round(max(sol_limit, min(sag_limit, hedef_zaman)), 2)
                self.bayraklar[idx] = yeni_zaman
                if self.silinen_araliklar:
                    self.silinen_araliklar = [
                        (
                            yeni_zaman if abs(s - eski_zaman) < 0.02 else s,
                            yeni_zaman if abs(e - eski_zaman) < 0.02 else e,
                        )
                        for s, e in self.silinen_araliklar
                    ]
                self.oynatma_zamani = self.bayraklar[idx]
                self.kare_iste(self.oynatma_zamani)
                self.cubugu_ciz()
                self.zaman_yaz(self.oynatma_zamani)
                return "break"

        # Bayrak sürüklenmiyorsa imleç gezdirilsin
        self.oynatma_zamani = hedef_zaman
        self.kare_iste(self.oynatma_zamani)
        self.cubugu_ciz()
        self.zaman_yaz(self.oynatma_zamani)
        return "break"

    def cubuk_birak(self, _olay):
        self.suruklenen_bayrak_idx = None
        return "break"

    def sag_tik_bayrak_sil(self, olay):
        """Sağ tıklanan bayrağı listeden kaldırır."""
        for idx, b_saniye in enumerate(self.bayraklar):
            bx = self.time_to_x(b_saniye)
            if abs(olay.x - bx) <= 9:
                if idx == 0 or idx == len(self.bayraklar) - 1:
                    messagebox.showinfo("Bilgi", "Başlangıç ve bitiş bayrakları silinemez.", parent=self.pencere)
                    return "break"
                silinen = self.bayraklar.pop(idx)
                self.secili_bayrak_indeksi = None
                self.secili_aralik_indeksi = None
                self.secili_kirp_btn.configure(state="disabled")
                self.cubugu_ciz()
                self.durum.set(f"🚩 Bayrak silindi ({sureyi_bicimlendir(silinen)})")
                return "break"
        return "break"

    # =========================================================================
    # BAYRAK EKLEME & İSTENMEYEN ARALIĞI KIRPMA
    # =========================================================================
    def bayrak_at_mevcut_konum(self):
        """Mevcut oynatma konumuna yeni bir bayrak ekler."""
        t = round(self.oynatma_zamani, 2)
        if any(abs(b - t) < 0.2 for b in self.bayraklar):
            self.durum.set(f"Bu konuma çok yakın zaten bir bayrak mevcut ({sureyi_bicimlendir(t)}).")
            return

        self.bayraklar.append(t)
        self.bayraklar.sort()
        yeni_idx = self.bayraklar.index(t)
        self.secili_bayrak_indeksi = yeni_idx
        self.secili_aralik_indeksi = None
        self.secili_kirp_btn.configure(state="disabled")
        self.cubugu_ciz()
        self.durum.set(f"🚩 {sureyi_bicimlendir(t)} konumuna yeni bayrak eklendi! Şimdi aralık seçip kırpabilirsiniz.")

    def secili_araligi_kirp(self):
        """Kullanıcının iki bayrak arasında seçtiği bölgeyi silinecekler listesine ekler."""
        if self.secili_aralik_indeksi is None:
            return

        idx = self.secili_aralik_indeksi
        if idx >= len(self.bayraklar) - 1:
            return

        s = self.bayraklar[idx]
        e = self.bayraklar[idx + 1]

        # Tekrar eklenmesini önle
        if (s, e) not in self.silinen_araliklar:
            self.silinen_araliklar.append((s, e))

        self.secili_aralik_indeksi = None
        self.secili_kirp_btn.configure(state="disabled")
        self.cubugu_ciz()

        # Kalan süreyi hesapla
        kalan_sure = self.hesapla_kalan_sure()
        self.durum.set(f"✂ {sureyi_bicimlendir(s)} - {sureyi_bicimlendir(e)} arası kırpıldı! Yeni toplam süre: ~{sureyi_bicimlendir(kalan_sure)}")
        self.secili_bilgi_lbl.configure(
            text="Aralık silindi. İşlemi tamamlamak için sağ alttan '✓ Onayla ve Orijinal Üzerine Yaz' butonuna basın.",
            fg="#10b981",
        )

    def kirpmalari_sifirla(self):
        """Yapılan tüm kırpma işlemlerini sıfırlayıp videoyu ilk haline döndürür."""
        self.silinen_araliklar.clear()
        self.bayraklar = [0.0, self.toplam_sure]
        self.secili_bayrak_indeksi = None
        self.secili_aralik_indeksi = None
        self.secili_kirp_btn.configure(state="disabled")
        self.cubugu_ciz()
        self.durum.set("Tüm bayraklar ve kırpmalar sıfırlandı.")
        self.secili_bilgi_lbl.configure(text="Aralık seçmek için zaman çubuğunda iki bayrak arasına tıklayın.", fg="#94a3b8")

    def hesapla_korunacak_araliklar(self):
        """Silinen aralıkları videonun tamamından çıkararak korunacak (birleştirilecek) parçaları çıkarır."""
        if not self.silinen_araliklar:
            return [(0.0, self.toplam_sure)]

        # Silinen aralıkları birleştir ve sırala
        sirali_silinenler = sorted(self.silinen_araliklar, key=lambda x: x[0])
        birlestirilmis_silinenler = []
        for s, e in sirali_silinenler:
            if not birlestirilmis_silinenler:
                birlestirilmis_silinenler.append([s, e])
            else:
                son = birlestirilmis_silinenler[-1]
                if s <= son[1]:
                    son[1] = max(son[1], e)
                else:
                    birlestirilmis_silinenler.append([s, e])

        korunanlar = []
        mevcut_pos = 0.0
        for s, e in birlestirilmis_silinenler:
            if s > mevcut_pos + 0.05:
                korunanlar.append((round(mevcut_pos, 2), round(s, 2)))
            mevcut_pos = max(mevcut_pos, e)

        if self.toplam_sure > mevcut_pos + 0.05:
            korunanlar.append((round(mevcut_pos, 2), round(self.toplam_sure, 2)))

        return korunanlar

    def hesapla_kalan_sure(self):
        korunanlar = self.hesapla_korunacak_araliklar()
        return sum(max(0.0, e - s) for s, e in korunanlar)

    # =========================================================================
    # OYNATMA VE KARE GÖSTERİMİ
    # =========================================================================
    def zaman_yaz(self, oynatma):
        self.zaman_metni.set(
            f"Konum: {sureyi_bicimlendir(oynatma)} / {sureyi_bicimlendir(self.toplam_sure)}"
        )

    def kare_iste(self, saniye):
        if self.durdur.is_set():
            return
        self.istek_no += 1
        while not self.istekler.empty():
            try:
                self.istekler.get_nowait()
            except queue.Empty:
                break
        try:
            self.istekler.put_nowait((self.istek_no, saniye))
        except queue.Full:
            pass

    def _kuyruklari_bosalt(self):
        for q in (self.istekler, self.sonuclar):
            while True:
                try:
                    q.get_nowait()
                except queue.Empty:
                    break

    def _cozucuyu_durdur(self, timeout=8.0):
        """Önizleme çözücü thread'ini deadlocksız durdurur ve cv2.VideoCapture kilidini serbest bırakır."""
        self.durdur.set()
        self._kuyruklari_bosalt()
        try:
            self.istekler.put_nowait((self.istek_no, -1))
        except queue.Full:
            pass
        if hasattr(self, "cozucu_thread") and self.cozucu_thread.is_alive():
            if threading.current_thread() is not self.cozucu_thread:
                self.cozucu_thread.join(timeout=timeout)
        gc.collect()

    def frame_cozucu(self):
        cap = cv2.VideoCapture(self.video_yolu)
        try:
            while not self.durdur.is_set():
                try:
                    istek_no, saniye = self.istekler.get(timeout=0.1)
                except queue.Empty:
                    continue
                if self.durdur.is_set() or saniye < 0:
                    break
                cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, saniye) * 1000)
                okundu, kare = cap.read()
                if self.durdur.is_set():
                    break
                if not okundu or kare is None:
                    cap.release()
                    if self.durdur.is_set():
                        break
                    cap = cv2.VideoCapture(self.video_yolu)
                    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, saniye) * 1000)
                    okundu, kare = cap.read()
                if self.durdur.is_set():
                    break
                if okundu and kare is not None:
                    while not self.sonuclar.empty():
                        try:
                            self.sonuclar.get_nowait()
                        except queue.Empty:
                            break
                    try:
                        self.sonuclar.put_nowait((istek_no, saniye, kare))
                    except queue.Full:
                        pass
        finally:
            try:
                cap.release()
            except Exception:
                pass
            del cap

    def kare_sonucunu_goster(self):
        if self.durdur.is_set():
            return
        try:
            _istek, saniye, kare = self.sonuclar.get_nowait()
        except queue.Empty:
            self.pencere.after(30, self.kare_sonucunu_goster)
            return

        alan_w = max(320, self.goruntu.winfo_width())
        alan_h = max(220, self.goruntu.winfo_height())
        kare_h, kare_w = kare.shape[:2]
        oran = min(alan_w / kare_w, alan_h / kare_h)
        kare = cv2.resize(kare, (int(kare_w * oran), int(kare_h * oran)))
        kare = cv2.cvtColor(kare, cv2.COLOR_BGR2RGB)
        self.foto = ImageTk.PhotoImage(Image.fromarray(kare))
        self.goruntu.delete("video_frame")
        self.goruntu.create_image(
            alan_w / 2, alan_h / 2, image=self.foto, anchor="center", tags="video_frame"
        )
        self.zaman_yaz(saniye)
        self.pencere.after(30, self.kare_sonucunu_goster)

    def oynat(self):
        self.oynuyor = not self.oynuyor
        self.oynat_butonu.config(text="⏸ Duraklat [SPACE]" if self.oynuyor else "▶ Oynat [SPACE]")
        if self.oynuyor:
            self.ilerlet()

    def ilerlet(self):
        if not self.oynuyor or self.durdur.is_set():
            return
        self.oynatma_zamani += 1 / self.fps
        if self.oynatma_zamani >= self.toplam_sure:
            self.oynatma_zamani = 0.0
        self.kare_iste(self.oynatma_zamani)
        self.cubugu_ciz()
        self.pencere.after(max(15, int(1000 / self.fps)), self.ilerlet)

    # =========================================================================
    # ONAYLA VE ORİJİNAL VİDEO ÜZERİNE YAZ
    # =========================================================================
    def uygula(self):
        korunan_araliklar = self.hesapla_korunacak_araliklar()

        if not self.silinen_araliklar:
            if not messagebox.askyesno(
                "Kırpma Onayı",
                "Hiçbir aralık kırpılmadı. Video olduğu gibi korunsun mu?",
                parent=self.pencere,
            ):
                return
            self.kapat()
            return

        silinen_sure = sum(e - s for s, e in self.silinen_araliklar)
        yeni_sure = self.hesapla_kalan_sure()

        onay = messagebox.askyesno(
            "Kırpmayı Onayla ve Üzerine Yaz",
            f"Videonuzdan toplam {len(self.silinen_araliklar)} parça silinecektir.\n\n"
            f"• Atılacak Süre: ~{silinen_sure:.1f} saniye\n"
            f"• Yeni Toplam Süre: ~{sureyi_bicimlendir(yeni_sure)}\n\n"
            f"İşlem orijinal dosya üzerine kaydedilecektir. Devam edilsin mi?",
            parent=self.pencere,
        )
        if not onay:
            return

        self.kirpma_iptal.clear()
        self.oynuyor = False
        self.oynat_butonu.config(text="▶ Oynat [SPACE]")
        self.kaydet_butonu.config(state="disabled")
        self.oynat_butonu.config(state="disabled")
        self.bayrak_ekle_btn.config(state="disabled")
        self.secili_kirp_btn.config(state="disabled")
        self.durum.set("Video okuyucu durduruluyor ve hızlı kırpma başlatılıyor...")

        def ilerleme(yuzde, kalan):
            self.pencere.after(0, self._ilerleme_guncelle, yuzde, kalan)

        def isci():
            try:
                # Önizleme thread'ini arka planda deadlocksız durdur ki VideoCapture dosya kilidi kalksın
                self._cozucuyu_durdur(timeout=10.0)
                self.pencere.after(
                    0,
                    lambda: self.durum.set("Video işleniyor ve istenmeyen parçalar hızla kesilip birleştiriliyor..."),
                )
                video_coklu_kirp_uzerine(
                    self.video_yolu,
                    korunan_araliklar,
                    ilerleme_fn=ilerleme,
                    iptal_fn=self.kirpma_iptal.is_set,
                )
                self.pencere.after(0, self.tamamlandi)
            except InterruptedError:
                pass
            except Exception as hata:
                try:
                    self.pencere.after(0, self.basarisiz, hata)
                except Exception:
                    pass

        threading.Thread(target=isci, daemon=True).start()

    def _ilerleme_guncelle(self, yuzde, kalan):
        self.ilerleme["value"] = yuzde
        self.durum.set(
            f"İşleniyor: %{yuzde:.1f} | "
            + ("Sonlandırılıyor..." if yuzde >= 99 else f"Tahmini kalan süre: {kalan:.0f} saniye")
        )

    def tamamlandi(self):
        self.kirpma_iptal.set()
        self._cozucuyu_durdur(timeout=1.5)
        self.pencere.destroy()
        if callable(self.on_tamamlandi):
            try:
                self.on_tamamlandi(self.video_yolu)
            except Exception:
                pass
        messagebox.showinfo(
            "Başarılı",
            "İstenmeyen bölümler silindi, video kırpıldı ve orijinal dosyanın üzerine başarıyla kaydedildi.",
            parent=self.parent,
        )

    def basarisiz(self, hata):
        self.kaydet_butonu.config(state="normal")
        self.oynat_butonu.config(state="normal")
        self.bayrak_ekle_btn.config(state="normal")
        self.secili_kirp_btn.config(state="normal")
        self.durum.set(f"Hata oluştu: {hata}")
        messagebox.showerror("Kırpma Hatası", str(hata), parent=self.pencere)
        # Hata durumunda önizleme çözücüsünü tekrar başlat
        self.durdur.clear()
        self._kuyruklari_bosalt()
        self.cozucu_thread = threading.Thread(target=self.frame_cozucu, daemon=True)
        self.cozucu_thread.start()
        self.pencere.after(30, self.kare_sonucunu_goster)

    def kapat(self):
        self.kirpma_iptal.set()
        self.oynuyor = False
        self._cozucuyu_durdur(timeout=1.5)
        self.pencere.destroy()


def video_kirp(parent, video_yolu, on_tamamlandi=None):
    if not Path(video_yolu).is_file():
        messagebox.showerror("Hata", "Video dosyası bulunamadı.", parent=parent)
        return False

    def _video_kontrol():
        try:
            toplam_sure = video_bilgisi(video_yolu)
        except Exception:
            toplam_sure = 0.0

        def _sonuc():
            if not (hasattr(parent, "winfo_exists") and parent.winfo_exists()):
                return
            if toplam_sure <= 0:
                messagebox.showerror(
                    "Hata", "Video süresi tespit edilemedi veya dosya okunamadı.", parent=parent
                )
                return
            _VideoKirpPenceresi(parent, video_yolu, toplam_sure, on_tamamlandi=on_tamamlandi)

        try:
            parent.after(0, _sonuc)
        except Exception:
            pass

    threading.Thread(target=_video_kontrol, daemon=True).start()
    return True
