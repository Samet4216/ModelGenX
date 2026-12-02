"""Video İndirici modülü için açılır-kapanır (slide-down animasyonlu) Supabase bulut senkronizasyon paneli."""

import threading
import tkinter as tk
from tkinter import messagebox

from frame_islemleri.video_gecmis_arayuzu import gecmis_penceresini_ac
from ortak.ortak_video_gecmisi import OrtakVideoGecmisi
from frame_islemleri.video_indir_motor import yerel_bekleyenleri_tamamla

BG_ENTRY = "#0b121e"
TEXT = "#e2e8f0"
TEXT_DIM = "#64748b"
BORDER = "#142c44"
BORDER_ACTIVE = "#38bdf8"
ACCENT_CYAN = "#38bdf8"
SUCCESS_GREEN = "#10b981"
DANGER = "#f43f5e"


class BulutSenkronPaneli:
    """Video İndirici üst barından aşağı doğru kayarak açılan bulut giriş ve geçmiş paneli."""

    def __init__(self, parent, pill_btn, durum_metni_var, ortak_gecmis, log_fn=None, on_guncelle_cb=None):
        self.pencere = parent
        self.bulut_pill = pill_btn
        self.bulut_durum_metni = durum_metni_var
        self.ortak_gecmis = ortak_gecmis
        self.log = log_fn or (lambda m: None)
        self.on_guncelle = on_guncelle_cb

        self.bulut_acik = False
        self.bulut_panel_genislik = 385
        self.bulut_panel_yukseklik = 300
        self._gecmis_yukleniyor = False
        self.bulut_mevcut_h = 0
        self.bulut_hedef_h = 0
        self.bulut_animasyon_id = None
        self.ortak_kayitlar = []
        self._oturum_kilit = threading.Lock()
        self._varsayilan_ep = getattr(self.ortak_gecmis, "email", "") or "poyrazroboflow@gmail.com"
        self._varsayilan_sf = "Poyraz_2733"

        self._kur_kayan_bulut_paneli()
        self.pill_guncelle()
        threading.Thread(target=self.oturumunu_geri_yukle, daemon=True).start()

    def _kur_kayan_bulut_paneli(self):
        """Sağ üstteki butonun altından aşağı doğru yumuşakça açılan kompakt kart."""
        self.bulut_overlay = tk.Frame(
            self.pencere,
            bg="#081424",
            bd=1,
            relief="solid",
            highlightthickness=1,
            highlightbackground="#0284c7",
            padx=16,
            pady=12,
        )

        # 1. Başlık ve Kapat Butonu
        ust = tk.Frame(self.bulut_overlay, bg="#081424")
        ust.pack(fill="x", pady=(0, 2))

        tk.Label(
            ust,
            text="☁️  Ortak Video Geçmişi",
            bg="#081424",
            fg="#f8fafc",
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")

        tk.Button(
            ust,
            text="▲ Kapat",
            command=self.panel_kapat,
            bg="#0f2b48",
            activebackground="#1e4e7c",
            fg="#38bdf8",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=8,
            pady=2,
        ).pack(side="right")

        tk.Label(
            self.bulut_overlay,
            text="Ekip ile Supabase bulut günlüğü senkronu.",
            bg="#081424",
            fg="#94a3b8",
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        # 2. Girdi Alanları (Dikey Sade Akış)
        tk.Label(
            self.bulut_overlay,
            text="E-posta:",
            bg="#081424",
            fg="#cbd5e1",
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 1))

        self.bulut_email_entry = tk.Entry(
            self.bulut_overlay,
            bg=BG_ENTRY,
            fg=TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.bulut_email_entry.insert(0, getattr(self.ortak_gecmis, "email", "") or "poyrazroboflow@gmail.com")
        self.bulut_email_entry.pack(fill="x", pady=(0, 6), ipady=3)

        tk.Label(
            self.bulut_overlay,
            text="Şifre:",
            bg="#081424",
            fg="#cbd5e1",
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 1))

        self.bulut_sifre_entry = tk.Entry(
            self.bulut_overlay,
            show="*",
            bg=BG_ENTRY,
            fg=TEXT,
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 9),
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        self.bulut_sifre_entry.insert(0, "Poyraz_2733")
        self.bulut_sifre_entry.pack(fill="x", pady=(0, 6), ipady=3)

        # 3. Durum Satırı
        self.bulut_durum_lbl = tk.Label(
            self.bulut_overlay,
            text="● Durum: Bağlı" if self.ortak_gecmis.bagli else "○ Durum: Giriş Bekleniyor",
            bg="#081424",
            fg=SUCCESS_GREEN if self.ortak_gecmis.bagli else ACCENT_CYAN,
            font=("Segoe UI", 8, "bold"),
            anchor="w",
            justify="left",
            wraplength=350,
        )
        self.bulut_durum_lbl.pack(fill="x", pady=(0, 6))

        # 4. Aksiyon Butonları (Kompakt 2x2 Izgara)
        btn_grid = tk.Frame(self.bulut_overlay, bg="#081424")
        btn_grid.pack(fill="x", pady=(2, 0))
        btn_grid.columnconfigure(0, weight=1)
        btn_grid.columnconfigure(1, weight=1)

        self.bulut_baglan_btn = tk.Button(
            btn_grid,
            text="Bağlan",
            command=self.giris_yap,
            bg="#0284c7",
            activebackground="#0ea5e9",
            fg=TEXT,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            pady=4,
            cursor="hand2",
        )
        self.bulut_baglan_btn.grid(row=0, column=0, sticky="ew", padx=(0, 3), pady=(0, 4))

        self.bulut_cikis_btn = tk.Button(
            btn_grid,
            text="Çıkış",
            command=self.cikis_yap,
            bg="#334155",
            activebackground="#475569",
            fg=TEXT,
            font=("Segoe UI", 8),
            relief="flat",
            bd=0,
            pady=4,
            cursor="hand2",
        )
        self.bulut_cikis_btn.grid(row=0, column=1, sticky="ew", padx=(3, 0), pady=(0, 4))

        self.gecmis_ac_btn = tk.Button(
            btn_grid,
            text="📋 Geçmişi Aç",
            command=self.gecmisini_ac,
            bg="#162e45",
            activebackground="#204363",
            fg=TEXT,
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            pady=4,
            cursor="hand2",
        )
        self.gecmis_ac_btn.grid(row=1, column=0, sticky="ew", padx=(0, 3))

        if self.on_guncelle:
            self.guncelle_btn = tk.Button(
                btn_grid,
                text="🔄 İndiriciyi Güncelle",
                command=self.on_guncelle,
                bg="#162e45",
                activebackground="#204363",
                fg=TEXT,
                font=("Segoe UI", 8, "bold"),
                relief="flat",
                bd=0,
                pady=4,
                cursor="hand2",
            )
            self.guncelle_btn.grid(row=1, column=1, sticky="ew", padx=(3, 0))

    def panel_toggle(self):
        """Bulut butonuna basıldığında kartı aşağı doğru açar veya yukarı kapatır."""
        if self.bulut_acik:
            self.panel_kapat()
        else:
            self.panel_ac()

    def panel_ac(self):
        self.bulut_acik = True
        self.pill_guncelle()
        self.bulut_overlay.update_idletasks()
        icerik_h = self.bulut_overlay.winfo_reqheight()
        self.bulut_hedef_h = max(self.bulut_panel_yukseklik, icerik_h + 6)
        self.bulut_overlay.lift()
        self._kaydirma_animasyonunu_baslat()

    def panel_kapat(self):
        self.bulut_acik = False
        self.pill_guncelle()
        self.bulut_hedef_h = 0
        self._kaydirma_animasyonunu_baslat()

    def _kaydirma_animasyonunu_baslat(self):
        if self.bulut_animasyon_id:
            try:
                self.pencere.after_cancel(self.bulut_animasyon_id)
            except Exception:
                pass
            self.bulut_animasyon_id = None
        self._animasyon_adimi()

    def _animasyon_adimi(self):
        if self.bulut_acik:
            fark = self.bulut_hedef_h - self.bulut_mevcut_h
            if fark <= 4:
                self.bulut_mevcut_h = self.bulut_hedef_h
                self.bulut_overlay.place(relx=1.0, x=-20, y=44, width=self.bulut_panel_genislik, height=self.bulut_mevcut_h, anchor="ne")
                self.bulut_overlay.lift()
                self.bulut_animasyon_id = None
                return
            adim = max(int(fark * 0.38), 6)
            self.bulut_mevcut_h = min(self.bulut_hedef_h, self.bulut_mevcut_h + adim)
            self.bulut_overlay.place(relx=1.0, x=-20, y=44, width=self.bulut_panel_genislik, height=self.bulut_mevcut_h, anchor="ne")
            self.bulut_overlay.lift()
            self.bulut_animasyon_id = self.pencere.after(14, self._animasyon_adimi)
        else:
            fark = self.bulut_mevcut_h - 0
            if fark <= 6:
                self.bulut_mevcut_h = 0
                self.bulut_overlay.place_forget()
                self.bulut_animasyon_id = None
                return
            adim = max(int(fark * 0.38), 8)
            self.bulut_mevcut_h = max(0, self.bulut_mevcut_h - adim)
            self.bulut_overlay.place(relx=1.0, x=-20, y=44, width=self.bulut_panel_genislik, height=self.bulut_mevcut_h, anchor="ne")
            self.bulut_animasyon_id = self.pencere.after(14, self._animasyon_adimi)

    def pill_guncelle(self):
        ok = "▴" if self.bulut_acik else "▾"
        if self.ortak_gecmis.bagli:
            self.bulut_durum_metni.set(f"☁️ Bulut: Bağlı {ok}")
            self.bulut_pill.configure(
                bg="#0d243b",
                fg=ACCENT_CYAN,
                highlightbackground=BORDER_ACTIVE,
            )
        else:
            self.bulut_durum_metni.set(f"☁️ Bulut: Çevrimdışı {ok}")
            self.bulut_pill.configure(
                bg="#131b26",
                fg=TEXT_DIM,
                highlightbackground=BORDER,
            )

    def gecmisini_yenile(self, goster=False):
        if not self.ortak_gecmis.bagli:
            self._gecmis_yukleniyor = False
            if hasattr(self, "gecmis_ac_btn") and self.gecmis_ac_btn.winfo_exists():
                self.gecmis_ac_btn.configure(state="normal", text="📋 Geçmişi Aç")
            if goster:
                gecmis_penceresini_ac(self.pencere, self.ortak_gecmis, [], self.log, lambda: self.gecmisini_yenile(goster=True))
            return

        def _islem():
            yerel_bekleyenleri_tamamla(self.ortak_gecmis, self.log)
            try:
                yeni_kayitlar = self.ortak_gecmis.gecmisi_getir()
                def _ui_ok():
                    self._gecmis_yukleniyor = False
                    if hasattr(self, "gecmis_ac_btn") and self.gecmis_ac_btn.winfo_exists():
                        self.gecmis_ac_btn.configure(state="normal", text="📋 Geçmişi Aç")
                    self.ortak_kayitlar[:] = yeni_kayitlar
                    if hasattr(self, "bulut_durum_lbl") and self.bulut_durum_lbl.winfo_exists():
                        self.bulut_durum_lbl.configure(
                            text=f"● Durum: Bağlı ({len(self.ortak_kayitlar)} video)",
                            fg=SUCCESS_GREEN,
                        )
                    self.pill_guncelle()
                    if goster:
                        self.panel_kapat()
                        gecmis_penceresini_ac(
                            self.pencere,
                            self.ortak_gecmis,
                            self.ortak_kayitlar,
                            self.log,
                            lambda: self.gecmisini_yenile(goster=True),
                        )
                if hasattr(self, "pencere") and self.pencere.winfo_exists():
                    self.pencere.after(0, _ui_ok)
            except Exception as hata:
                def _ui_err(hata_msg=str(hata)):
                    self._gecmis_yukleniyor = False
                    if hasattr(self, "gecmis_ac_btn") and self.gecmis_ac_btn.winfo_exists():
                        self.gecmis_ac_btn.configure(state="normal", text="📋 Geçmişi Aç")
                    self.log(f"[UYARI] Ortak geçmiş alınamadı: {hata_msg}")
                    if hasattr(self, "bulut_durum_lbl") and self.bulut_durum_lbl.winfo_exists():
                        self.bulut_durum_lbl.configure(text="✕ Geçmiş alınamadı", fg=DANGER)
                if hasattr(self, "pencere") and self.pencere.winfo_exists():
                    self.pencere.after(0, _ui_err)

        threading.Thread(target=_islem, daemon=True).start()

    def gecmisini_ac(self):
        if self._gecmis_yukleniyor:
            return
        if self.ortak_gecmis.bagli and self.ortak_kayitlar:
            self.panel_kapat()
            gecmis_penceresini_ac(
                self.pencere,
                self.ortak_gecmis,
                self.ortak_kayitlar,
                self.log,
                lambda: self.gecmisini_yenile(goster=True),
            )
            return
        self._gecmis_yukleniyor = True
        if hasattr(self, "gecmis_ac_btn") and self.gecmis_ac_btn.winfo_exists():
            self.gecmis_ac_btn.configure(state="disabled", text="⏳ Açılıyor...")
        self.gecmisini_yenile(goster=True)

    def oturumunu_geri_yukle(self):
        if not self.ortak_gecmis.yapilandirildi:
            return
        if not self._oturum_kilit.acquire(blocking=False):
            return
        try:
            if self.ortak_gecmis.bagli or self.ortak_gecmis.oturumu_geri_yukle():
                self.log("[BULUT] Kayıtlı Supabase oturumu geri yüklendi.")
                self.gecmisini_yenile()
            else:
                ep = self._varsayilan_ep
                sf = self._varsayilan_sf
                if ep and sf:
                    try:
                        self.ortak_gecmis.giris_yap(ep, sf)
                        self.log(f"[BULUT] {ep} ile otomatik veritabanı bağlantısı sağlandı.")
                        self.gecmisini_yenile()
                    except Exception:
                        pass
        except Exception as hata:
            self.log(f"[BİLGİ] Kayıtlı bulut oturumu açılamadı: {hata}")
        finally:
            self._oturum_kilit.release()
            if hasattr(self, "pencere") and self.pencere.winfo_exists():
                self.pencere.after(0, self.pill_guncelle)

    def giris_yap(self):
        ep = self.bulut_email_entry.get().strip()
        sf = self.bulut_sifre_entry.get().strip()
        if not ep or not sf:
            self.bulut_durum_lbl.configure(text="✕ E-posta ve şifre girin", fg=DANGER)
            return

        self.bulut_durum_lbl.configure(text="● Bağlanılıyor...", fg=ACCENT_CYAN)
        self.bulut_baglan_btn.configure(state="disabled")

        def _islem():
            try:
                self.ortak_gecmis.giris_yap(ep, sf)
                self.bulut_overlay.after(
                    0,
                    lambda: [
                        self.bulut_durum_lbl.configure(text="● Durum: Bağlı (Giriş Başarılı)", fg=SUCCESS_GREEN),
                        self.bulut_baglan_btn.configure(state="normal"),
                        self.pill_guncelle(),
                        self.log(f"[BULUT] {ep} ile bulut senkronizasyonu sağlandı."),
                    ],
                )
                self.gecmisini_yenile()
            except Exception as hata:
                ham_hata = str(hata)
                if "11001" in ham_hata or "getaddrinfo" in ham_hata or "URLError" in ham_hata or "İnternet veya DNS" in ham_hata:
                    kisa_hata = "İnternet veya DNS bağlantısı kurulamadı. Ağınızı kontrol edin."
                elif "Invalid login credentials" in ham_hata or "invalid_credentials" in ham_hata:
                    kisa_hata = "Hatalı e-posta veya şifre."
                elif "521" in ham_hata:
                    kisa_hata = "Supabase projesi uyku modunda."
                elif "timed out" in ham_hata or "zaman aşımı" in ham_hata or "TimeoutError" in ham_hata:
                    kisa_hata = "Bağlantı zaman aşımına uğradı. Lütfen tekrar deneyin."
                else:
                    kisa_hata = ham_hata[:70]

                def _ui_err(err_text=kisa_hata):
                    self._gecmis_yukleniyor = False
                    if hasattr(self, "gecmis_ac_btn") and self.gecmis_ac_btn.winfo_exists():
                        self.gecmis_ac_btn.configure(state="normal", text="📋 Geçmişi Aç")
                    self.bulut_durum_lbl.configure(text=f"✕ {err_text}", fg=DANGER)
                    self.bulut_baglan_btn.configure(state="normal")
                    self.pill_guncelle()
                    self.log(f"[UYARI] Bulut bağlantısı: {err_text}")

                self.bulut_overlay.after(0, _ui_err)

        threading.Thread(target=_islem, daemon=True).start()

    def cikis_yap(self):
        self.ortak_gecmis.oturumu_kapat()
        self.bulut_durum_lbl.configure(text="○ Durum: Giriş Bekleniyor (Çıkış Yapıldı)", fg=TEXT_DIM)
        self.pill_guncelle()
        self.log("[BULUT] Supabase oturumu kapatıldı.")
