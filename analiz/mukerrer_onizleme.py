"""Mukerrer temizleme islemi oncesi kuru calistirma onizleme ekrani."""

import os
import tkinter as tk
from pathlib import Path
from PIL import Image, ImageTk

from analiz.mukerrer_temizleme_motor import hizli_resim_boyutu, roboflow_ismi_temizle


class OnizlemePenceresi(tk.Toplevel):
    """Elenmesi planlanan ornek kare ciftlerini kullaniciya gosteren onay ekrani."""

    def __init__(self, parent, ciftler, on_onay, on_iptal):
        super().__init__(parent)
        self.title("Temizlik Önizleme & Elenen Örnekler (Dry-Run)")
        self.geometry("980x680")
        self.minsize(850, 580)
        self.configure(bg="#101d2c")
        self.transient(parent)
        self.grab_set()

        self.ciftler = ciftler
        self.on_onay = on_onay
        self.on_iptal = on_iptal
        self.mevcut_indeks = 0
        self._fotolar = []

        try:
            ico = Path(__file__).resolve().parent.parent / "resimler" / "logo.ico"
            if ico.exists():
                self.iconbitmap(str(ico))
        except Exception:
            pass

        self._arayuz_kur()
        self._kart_guncelle()

    def _arayuz_kur(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        ust_frame = tk.Frame(self, bg="#101d2c")
        ust_frame.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))

        tk.Label(
            ust_frame,
            text="Temizlik Önizleme: Sistem Tarafından Elenmesi Öngörülen Örnek Kareler",
            font=("Segoe UI", 12, "bold"),
            bg="#101d2c",
            fg="#70C4FF",
        ).pack(side="left")

        self.sayac_label = tk.Label(
            ust_frame,
            text="",
            font=("Segoe UI", 10, "bold"),
            bg="#101d2c",
            fg="#8fd6da",
        )
        self.sayac_label.pack(side="right")

        orta_frame = tk.Frame(self, bg="#0c1724", bd=1, relief="solid")
        orta_frame.grid(row=1, column=0, sticky="nsew", padx=16, pady=6)
        orta_frame.grid_columnconfigure(0, weight=1)
        orta_frame.grid_columnconfigure(1, weight=1)
        orta_frame.grid_rowconfigure(0, weight=1)

        # Sol Kutu: Tutulan
        self.sol_kutu = tk.Frame(orta_frame, bg="#0c1724")
        self.sol_kutu.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.sol_baslik = tk.Label(
            self.sol_kutu,
            text="TUTULAN (Net / Temsilci Kare)",
            font=("Segoe UI", 10, "bold"),
            bg="#0c1724",
            fg="#38E07A",
        )
        self.sol_baslik.pack(anchor="n", pady=(0, 2))
        self.sol_detay_label = tk.Label(
            self.sol_kutu,
            text="",
            font=("Segoe UI", 8),
            bg="#0c1724",
            fg="#8CA6BE",
        )
        self.sol_detay_label.pack(anchor="n", pady=(0, 4))
        self.sol_resim_label = tk.Label(self.sol_kutu, bg="#081018")
        self.sol_resim_label.pack(fill="both", expand=True)

        # Sag Kutu: Elenen
        self.sag_kutu = tk.Frame(orta_frame, bg="#0c1724")
        self.sag_kutu.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)
        self.sag_baslik = tk.Label(
            self.sag_kutu,
            text="ELENEN (Bulanık / Kopya / Bozuk)",
            font=("Segoe UI", 10, "bold"),
            bg="#0c1724",
            fg="#FF6B6B",
        )
        self.sag_baslik.pack(anchor="n", pady=(0, 2))
        self.sag_detay_label = tk.Label(
            self.sag_kutu,
            text="",
            font=("Segoe UI", 8),
            bg="#0c1724",
            fg="#8CA6BE",
        )
        self.sag_detay_label.pack(anchor="n", pady=(0, 4))
        self.sag_resim_label = tk.Label(self.sag_kutu, bg="#081018")
        self.sag_resim_label.pack(fill="both", expand=True)

        self.neden_label = tk.Label(
            self,
            text="",
            font=("Segoe UI", 10),
            bg="#101d2c",
            fg="#e8f1f8",
            wraplength=920,
            justify="center",
        )
        self.neden_label.grid(row=2, column=0, sticky="ew", padx=16, pady=8)

        alt_frame = tk.Frame(self, bg="#101d2c")
        alt_frame.grid(row=3, column=0, sticky="ew", padx=16, pady=(4, 14))

        self.onceki_btn = tk.Button(
            alt_frame,
            text="◀ Önceki Örnek",
            bg="#1d3557",
            fg="white",
            relief="flat",
            command=self._onceki,
            font=("Segoe UI", 9, "bold"),
        )
        self.onceki_btn.pack(side="left", padx=4)

        self.sonraki_btn = tk.Button(
            alt_frame,
            text="Sonraki Örnek ▶",
            bg="#1d3557",
            fg="white",
            relief="flat",
            command=self._sonraki,
            font=("Segoe UI", 9, "bold"),
        )
        self.sonraki_btn.pack(side="left", padx=4)

        iptal_btn = tk.Button(
            alt_frame,
            text="İptal Et (Temizliği Başlatma)",
            bg="#782025",
            fg="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=6,
            command=self._iptal_et,
        )
        iptal_btn.pack(side="right", padx=6)

        onay_btn = tk.Button(
            alt_frame,
            text="Onayla ve Temizliği Başlat ✓",
            bg="#207868",
            fg="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=6,
            command=self._onayla,
        )
        onay_btn.pack(side="right", padx=6)

    def _resim_yukle(self, resim_yolu, max_w=420, max_h=300):
        if not resim_yolu or not os.path.exists(str(resim_yolu)):
            return None, "", ""
        try:
            w_real, h_real = hizli_resim_boyutu(resim_yolu)
            res_str = f"{w_real}x{h_real} px"

            stem = os.path.splitext(str(resim_yolu))[0]
            txt_yol = stem + ".txt"
            kutu_sayisi = 0
            if os.path.exists(txt_yol):
                try:
                    lines = [s for s in open(txt_yol, "r", encoding="utf-8").read().splitlines() if s.strip()]
                    kutu_sayisi = len(lines)
                except Exception:
                    pass
            kutu_str = f"Etiket: {kutu_sayisi} Kutu" if kutu_sayisi > 0 else "Etiket: 0 Kutu (Negatif/Boş)"

            pil_img = Image.open(str(resim_yolu))
            pil_img.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
            return ImageTk.PhotoImage(pil_img), res_str, kutu_str
        except Exception:
            return None, "", ""

    def _kart_guncelle(self):
        if not self.ciftler:
            self.sayac_label.config(text="Hiç elenen kare bulunamadı.")
            self.neden_label.config(text="Verisetinde seçilen kriterlere göre elenecek hiçbir kare tespit edilmedi.")
            return

        toplam = len(self.ciftler)
        cift = self.ciftler[self.mevcut_indeks]
        self.sayac_label.config(text=f"Örnek {self.mevcut_indeks + 1} / {toplam}")

        temsilci = cift.get("temsilci")
        elenen = cift.get("elenen")
        neden = cift.get("neden", "")
        tur = cift.get("tur", "Eleme")

        self._fotolar.clear()
        if temsilci and os.path.exists(str(temsilci)):
            foto_sol, sol_res, sol_kutu_str = self._resim_yukle(temsilci)
            self._fotolar.append(foto_sol)
            self.sol_resim_label.config(image=foto_sol, text="")
            temiz_isim = roboflow_ismi_temizle(os.path.basename(str(temsilci)))
            self.sol_baslik.config(text=f"TUTULAN: {temiz_isim} ({sol_res})")
            self.sol_detay_label.config(text=sol_kutu_str)
        else:
            self.sol_resim_label.config(image="", text="[Temsilci Yok - Tekil Hatalı/Düşük Çözünürlük]", fg="#8CA6BE")
            self.sol_baslik.config(text="TUTULAN: -")
            self.sol_detay_label.config(text="")

        if elenen and os.path.exists(str(elenen)):
            foto_sag, sag_res, sag_kutu_str = self._resim_yukle(elenen)
            self._fotolar.append(foto_sag)
            self.sag_resim_label.config(image=foto_sag, text="")
            temiz_isim = roboflow_ismi_temizle(os.path.basename(str(elenen)))
            self.sag_baslik.config(text=f"ELENEN: {temiz_isim} ({sag_res})")
            self.sag_detay_label.config(text=sag_kutu_str)
        else:
            self.sag_resim_label.config(image="", text="[Görsel Bulunamadı]", fg="#8CA6BE")
            self.sag_baslik.config(text="ELENEN")
            self.sag_detay_label.config(text="")

        self.neden_label.config(text=f"Kategori: {tur}\nNeden: {neden}")
        self.onceki_btn.config(state="normal" if self.mevcut_indeks > 0 else "disabled")
        self.sonraki_btn.config(state="normal" if self.mevcut_indeks < toplam - 1 else "disabled")

    def _onceki(self):
        if self.mevcut_indeks > 0:
            self.mevcut_indeks -= 1
            self._kart_guncelle()

    def _sonraki(self):
        if self.mevcut_indeks < len(self.ciftler) - 1:
            self.mevcut_indeks += 1
            self._kart_guncelle()

    def _iptal_et(self):
        self.destroy()
        if self.on_iptal:
            self.on_iptal()

    def _onayla(self):
        self.destroy()
        if self.on_onay:
            self.on_onay()


