"""Frame Etiketle modülü için YOLO model havuzu ve model kartları bileşeni."""

import re
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog
from typing import Dict, List, Optional, Callable


def model_bilgisi_al(yol: str) -> dict:
    """YOLO .pt model dosyasından mimari, boyut, tarih, sınıf ve eğitim çözünürlüğünü (imgsz) çıkarır."""
    p = Path(yol)
    try:
        st = p.stat() if p.exists() else None
        boyut_mb = (st.st_size / (1024 * 1024)) if st else 0.0
        tarih_str = datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y %H:%M") if st else "-"
    except Exception:
        boyut_mb = 0.0
        tarih_str = "Bilinmiyor"

    bilgi = {
        "ad": p.name,
        "yol": str(p.resolve()) if p.exists() else str(yol),
        "boyut": f"{boyut_mb:.1f} MB" if boyut_mb > 0 else "Bilinmiyor",
        "tarih": tarih_str,
        "mimari": "YOLO Ailesi",
        "sinif_sayisi": None,
        "epoch": None,
        "imgsz": None,
    }

    stem_lower = p.stem.lower()
    for ad in (
        "yolo26x", "yolo26l", "yolo26m", "yolo26s", "yolo26n",
        "yolo11x", "yolo11l", "yolo11m", "yolo11s", "yolo11n",
        "yolov10x", "yolov10l", "yolov10m", "yolov10s", "yolov10n",
        "yolov9e", "yolov9c", "yolov9m", "yolov9s",
        "yolov8x", "yolov8l", "yolov8m", "yolov8s", "yolov8n",
        "yolov7x", "yolov7", "yolov7-tiny",
        "yolov6x", "yolov6l", "yolov6m", "yolov6s", "yolov6n",
        "yolov5x", "yolov5l", "yolov5m", "yolov5s", "yolov5n",
        "rtdetr", "rfdetr", "dfine",
    ):
        if ad in stem_lower:
            bilgi["mimari"] = ad.upper()
            break

    try:
        import gc
        import torch

        try:
            ckpt = torch.load(yol, map_location="cpu", weights_only=False)
        except Exception:
            ckpt = torch.load(yol, map_location="cpu")

        if isinstance(ckpt, dict):
            train_args = ckpt.get("train_args")
            if isinstance(train_args, dict):
                if train_args.get("model"):
                    raw_m = str(train_args["model"]).replace("\\", "/").rstrip("/").split("/")[-1]
                    bilgi["mimari"] = Path(raw_m).stem.upper()
                raw_imgsz = train_args.get("imgsz")
                if raw_imgsz is not None:
                    try:
                        if isinstance(raw_imgsz, (list, tuple)) and raw_imgsz:
                            bilgi["imgsz"] = int(float(max(raw_imgsz)))
                        else:
                            val_sz = int(float(raw_imgsz))
                            if 64 <= val_sz <= 4096:
                                bilgi["imgsz"] = val_sz
                    except Exception:
                        pass
            elif isinstance(ckpt.get("yaml"), dict) and ckpt["yaml"].get("yaml_file"):
                raw_y = str(ckpt["yaml"]["yaml_file"]).replace("\\", "/").rstrip("/").split("/")[-1]
                bilgi["mimari"] = Path(raw_y).stem.upper()

            model_obj = ckpt.get("model")
            if hasattr(model_obj, "names") and isinstance(model_obj.names, (dict, list)):
                bilgi["sinif_sayisi"] = len(model_obj.names)
            elif isinstance(ckpt.get("names"), (dict, list)):
                bilgi["sinif_sayisi"] = len(ckpt["names"])

            if ckpt.get("epoch") is not None:
                try:
                    e = int(ckpt["epoch"])
                    if e >= 0:
                        bilgi["epoch"] = f"{e} Ep"
                except Exception:
                    pass

        del ckpt
        gc.collect()
    except Exception:
        pass

    mimari_ham = str(bilgi.get("mimari", "YOLO")).replace("\\", "/").rstrip("/").split("/")[-1]
    mimari_stem = Path(mimari_ham).stem.upper()
    match = re.search(r"(YOLO(?:V\d+|\d+)[A-Z]?)", mimari_stem)
    if match:
        bilgi["mimari"] = match.group(1)
    else:
        match_ad = re.search(r"(YOLO(?:V\d+|\d+)[A-Z]?)", p.name.upper())
        if match_ad:
            bilgi["mimari"] = match_ad.group(1)
        elif mimari_stem and mimari_stem not in ("BEST", "LAST", "WEIGHTS", "YOLO AILESI"):
            bilgi["mimari"] = mimari_stem

    return bilgi


class ModelHavuzuBileseni:
    """YOLO modellerinin eklendiği, kartlar halinde gösterildiği, ağırlıklandırıldığı ve yönetildiği bileşen."""

    def __init__(
        self,
        kartlar_kapsayici: tk.Frame,
        canvas: tk.Canvas,
        durum_etiketi: tk.Label,
        on_change: Optional[Callable[[], None]] = None,
        parent_window: Optional[tk.Widget] = None,
    ):
        self.kapsayici = kartlar_kapsayici
        self.canvas = canvas
        self.durum_lbl = durum_etiketi
        self.on_change = on_change
        self.parent = parent_window

        self.model_yollari: List[str] = []
        self.model_bilgileri: Dict[str, dict] = {}
        # Model basina agirlik (0.1 - 1.0)
        self.model_agirliklari: Dict[str, tk.DoubleVar] = {}
        # Model basina benchmark basari notu/etiketi
        self.model_notlari: Dict[str, str] = {}
        # Model basina rol ("ogretmen" | "ogrenci") - Yalnizca Train/Val modunda gosterilir
        self.model_rolleri: Dict[str, str] = {}
        self._rol_goster: bool = False

    def on_mousewheel(self, event):
        if not self.canvas or not self.canvas.winfo_exists():
            return
        delta = int(-1 * (event.delta / 120))
        self.canvas.yview_scroll(delta, "units")

    def model_ekle(self):
        secilenler = filedialog.askopenfilenames(
            parent=self.parent,
            title="YOLO Model Dosyası (.pt) Seçin",
            filetypes=[("PyTorch Model (*.pt)", "*.pt"), ("Tüm Dosyalar (*.*)", "*.*")],
        )
        if not secilenler:
            return

        degisti = False
        for yol in secilenler:
            norm_yol = str(Path(yol).resolve())
            if norm_yol not in self.model_yollari:
                self.model_yollari.append(norm_yol)
                self.model_bilgileri[norm_yol] = model_bilgisi_al(norm_yol)
                if norm_yol not in self.model_agirliklari:
                    self.model_agirliklari[norm_yol] = tk.DoubleVar(value=1.0)
                if norm_yol not in self.model_rolleri:
                    self.model_rolleri[norm_yol] = "ogretmen"
                degisti = True

        if degisti:
            self.guncelle()
            if self.on_change:
                self.on_change()

    def model_cikar_yol(self, yol: str):
        if yol in self.model_yollari:
            self.model_yollari.remove(yol)
            self.model_bilgileri.pop(yol, None)
            self.model_agirliklari.pop(yol, None)
            self.model_notlari.pop(yol, None)
            self.model_rolleri.pop(yol, None)
            self.guncelle()
            if self.on_change:
                self.on_change()

    def model_temizle(self):
        self.model_yollari.clear()
        self.model_bilgileri.clear()
        self.model_agirliklari.clear()
        self.model_notlari.clear()
        self.model_rolleri.clear()
        self.guncelle()
        if self.on_change:
            self.on_change()

    def rol_gorunumu_ayarla(self, goster: bool):
        """Train/Val modunda Ogretmen/Ogrenci rol rozetlerini gosterir veya Test modunda gizler."""
        self._rol_goster = bool(goster)
        self.guncelle()

    def rol_degistir(self, yol: str):
        """Secili modelin rolunu Ogretmen <-> Ogrenci olarak degistirir."""
        mevcut = self.model_rolleri.get(yol, "ogretmen")
        self.model_rolleri[yol] = "ogrenci" if mevcut == "ogretmen" else "ogretmen"
        self.guncelle()
        if self.on_change:
            self.on_change()

    def rol_haritasi_al(self) -> Dict[str, str]:
        """Model yolundan rol stringine ('ogretmen' | 'ogrenci') sozluk doner."""
        return {yol: self.model_rolleri.get(yol, "ogretmen") for yol in self.model_yollari}

    def agirlik_ata(self, yol: str, deger: float, not_metni: str = ""):
        """Benchmark sonrasi modele otomatik agirlik ve not atar."""
        if yol not in self.model_agirliklari:
            self.model_agirliklari[yol] = tk.DoubleVar(value=float(deger))
        else:
            self.model_agirliklari[yol].set(float(deger))

        if not_metni:
            self.model_notlari[yol] = not_metni

    def agirlik_haritasi_al(self) -> Dict[str, float]:
        """Model yolundan float agirlik degerine sozluk doner."""
        return {yol: float(var.get()) for yol, var in self.model_agirliklari.items()}

    def durum_guncelle(self):
        adet = len(self.model_yollari)
        if not self.durum_lbl or not self.durum_lbl.winfo_exists():
            return
        if adet == 0:
            self.durum_lbl.config(text="Henüz model eklenmedi", fg="#94a3b8")
        elif self._rol_goster:
            ogrt = sum(1 for y in self.model_yollari if self.model_rolleri.get(y, "ogretmen") == "ogretmen")
            ogr = adet - ogrt
            if ogr > 0 and ogrt > 0:
                self.durum_lbl.config(text=f"🎓 {ogrt} Öğretmen · 🎯 {ogr} Öğrenci", fg="#34d399")
            else:
                self.durum_lbl.config(text=f"🎓 {ogrt} Öğretmen · 🎯 {ogr} Öğrenci (Rol seçin)", fg="#f59e0b")
        elif adet == 1:
            self.durum_lbl.config(text="Tek Model Modu", fg="#38bdf8")
        else:
            self.durum_lbl.config(text=f"Çoklu Model Konsensüsü ({adet} Model)", fg="#34d399")

    def guncelle(self):
        self.durum_guncelle()
        if not self.kapsayici or not self.kapsayici.winfo_exists():
            return

        for w in self.kapsayici.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass

        if not self.model_yollari:
            # Boş Durum Kutusu (Placeholder)
            bos_kutu = tk.Frame(
                self.kapsayici,
                bg="#061324",
                bd=1,
                relief="solid",
                highlightthickness=1,
                highlightbackground="#132c4a",
                padx=16,
                pady=24,
            )
            bos_kutu.pack(fill="x", padx=10, pady=16)

            tk.Label(bos_kutu, text="🎯", font=("Segoe UI", 20), bg="#061324", fg="#38bdf8").pack(pady=(0, 4))
            tk.Label(bos_kutu, text="Henüz Model Eklenmedi", font=("Segoe UI", 10, "bold"), bg="#061324", fg="#cbd5e1").pack()
            tk.Label(
                bos_kutu,
                text="Aşağıdaki butondan bir veya birden fazla .pt modeli ekleyin.",
                font=("Segoe UI", 8),
                bg="#061324",
                fg="#64748b",
            ).pack(pady=(4, 0))
            return

        for idx, yol in enumerate(self.model_yollari, start=1):
            bilgi = self.model_bilgileri.get(yol)
            if not bilgi:
                bilgi = model_bilgisi_al(yol)
                self.model_bilgileri[yol] = bilgi

            if yol not in self.model_agirliklari:
                self.model_agirliklari[yol] = tk.DoubleVar(value=1.0)
            agirlik_var = self.model_agirliklari[yol]
            not_metni = self.model_notlari.get(yol, "")

            kart = tk.Frame(
                self.kapsayici,
                bg="#081729",
                bd=1,
                relief="solid",
                highlightthickness=1,
                highlightbackground="#1b395d",
                padx=12,
                pady=10,
            )
            kart.pack(fill="x", padx=6, pady=4)
            kart.bind("<MouseWheel>", self.on_mousewheel)

            # Üst Satır: Rozet + İsim + Ağırlık Seçici + Çıkar Butonu
            ust_satir = tk.Frame(kart, bg="#081729")
            ust_satir.pack(fill="x", pady=(0, 6))
            ust_satir.bind("<MouseWheel>", self.on_mousewheel)

            rozet = tk.Label(
                ust_satir,
                text=f"#{idx} MODEL",
                font=("Segoe UI", 8, "bold"),
                bg="#0d2e50",
                fg="#38bdf8",
                padx=6,
                pady=2,
                bd=1,
                relief="solid",
                highlightthickness=1,
                highlightbackground="#1d4e82",
            )
            rozet.pack(side="left")
            rozet.bind("<MouseWheel>", self.on_mousewheel)

            # Train/Val modunda tıklanabilir Öğretmen / Öğrenci rol rozeti
            if self._rol_goster:
                rol = self.model_rolleri.get(yol, "ogretmen")
                ogrt_mi = (rol == "ogretmen")
                btn_rol = tk.Button(
                    ust_satir,
                    text="🎓 Öğretmen" if ogrt_mi else "🎯 Öğrenci",
                    font=("Segoe UI", 8, "bold"),
                    bg="#064e3b" if ogrt_mi else "#0c4a6e",
                    activebackground="#059669" if ogrt_mi else "#0284c7",
                    fg="#6ee7b7" if ogrt_mi else "#7dd3fc",
                    activeforeground="#ffffff",
                    relief="flat",
                    bd=0,
                    cursor="hand2",
                    padx=8,
                    pady=2,
                    command=lambda y=yol: self.rol_degistir(y),
                )
                btn_rol.pack(side="left", padx=(6, 0))
                btn_rol.bind("<MouseWheel>", self.on_mousewheel)

            lbl_ad = tk.Label(
                ust_satir,
                text=bilgi["ad"],
                font=("Segoe UI", 10, "bold"),
                bg="#081729",
                fg="#ffffff",
            )
            lbl_ad.pack(side="left", padx=8)
            lbl_ad.bind("<MouseWheel>", self.on_mousewheel)

            btn_sil = tk.Button(
                ust_satir,
                text="✕ Çıkar",
                font=("Segoe UI", 8, "bold"),
                bg="#3d1217",
                activebackground="#5f1922",
                fg="#fca5a5",
                activeforeground="#ffffff",
                relief="flat",
                bd=0,
                cursor="hand2",
                padx=8,
                pady=2,
                command=lambda y=yol: self.model_cikar_yol(y),
            )
            btn_sil.pack(side="right")

            # Ağırlık Kontrolü (Sağ tarafta, çıkarın yanında)
            agirlik_kutu = tk.Frame(ust_satir, bg="#0b2238", bd=1, relief="solid", highlightthickness=1, highlightbackground="#1b4169", padx=6, pady=1)
            agirlik_kutu.pack(side="right", padx=(0, 8))
            agirlik_kutu.bind("<MouseWheel>", self.on_mousewheel)

            tk.Label(agirlik_kutu, text="⚖️ Ağırlık:", font=("Segoe UI", 8, "bold"), bg="#0b2238", fg="#38bdf8").pack(side="left", padx=(0, 4))
            lbl_w_val = tk.Label(agirlik_kutu, text=f"{agirlik_var.get():.2f}x", font=("Consolas", 8, "bold"), bg="#0b2238", fg="#34d399", width=6)
            lbl_w_val.pack(side="left")

            def _azalt(var=agirlik_var, lbl=lbl_w_val):
                yeni = max(0.10, round(var.get() - 0.05, 2))
                var.set(yeni)
                lbl.config(text=f"{yeni:.2f}x")

            def _arttir(var=agirlik_var, lbl=lbl_w_val):
                yeni = min(1.00, round(var.get() + 0.05, 2))
                var.set(yeni)
                lbl.config(text=f"{yeni:.2f}x")

            tk.Button(agirlik_kutu, text="▼", font=("Segoe UI", 7), bg="#16385a", fg="white", bd=0, relief="flat", cursor="hand2", padx=3, pady=0, command=_azalt).pack(side="left", padx=1)
            tk.Button(agirlik_kutu, text="▲", font=("Segoe UI", 7), bg="#16385a", fg="white", bd=0, relief="flat", cursor="hand2", padx=3, pady=0, command=_arttir).pack(side="left", padx=1)

            # Orta Satır: Rozetler (Boyut, Tarih, Mimari, Benchmark Notu)
            orta_satir = tk.Frame(kart, bg="#081729")
            orta_satir.pack(fill="x", pady=(0, 4))
            orta_satir.bind("<MouseWheel>", self.on_mousewheel)

            # Boyut Rozeti
            boyut_kutu = tk.Frame(orta_satir, bg="#0c233c", bd=1, relief="solid", highlightthickness=1, highlightbackground="#1b4169", padx=6, pady=2)
            boyut_kutu.pack(side="left", padx=(0, 6))
            boyut_kutu.bind("<MouseWheel>", self.on_mousewheel)
            tk.Label(boyut_kutu, text="💾", font=("Segoe UI", 8), bg="#0c233c", fg="#38bdf8").pack(side="left", padx=(0, 4))
            tk.Label(boyut_kutu, text=bilgi["boyut"], font=("Segoe UI", 8, "bold"), bg="#0c233c", fg="#7dd3fc").pack(side="left")

            # Tarih Rozeti
            tarih_kutu = tk.Frame(orta_satir, bg="#0b1e33", bd=1, relief="solid", highlightthickness=1, highlightbackground="#163452", padx=6, pady=2)
            tarih_kutu.pack(side="left", padx=(0, 6))
            tarih_kutu.bind("<MouseWheel>", self.on_mousewheel)
            tk.Label(tarih_kutu, text="📅", font=("Segoe UI", 8), bg="#0b1e33", fg="#94a3b8").pack(side="left", padx=(0, 4))
            tk.Label(tarih_kutu, text=bilgi["tarih"], font=("Segoe UI", 8), bg="#0b1e33", fg="#cbd5e1").pack(side="left")

            # Mimari Rozeti
            if bilgi.get("mimari") and bilgi["mimari"] != "YOLO Ailesi":
                mimari_kutu = tk.Frame(orta_satir, bg="#1e1338", bd=1, relief="solid", highlightthickness=1, highlightbackground="#3d2170", padx=6, pady=2)
                mimari_kutu.pack(side="left", padx=(0, 6))
                mimari_kutu.bind("<MouseWheel>", self.on_mousewheel)
                tk.Label(mimari_kutu, text="🏷️", font=("Segoe UI", 8), bg="#1e1338", fg="#c084fc").pack(side="left", padx=(0, 4))
                tk.Label(mimari_kutu, text=bilgi["mimari"], font=("Segoe UI", 8, "bold"), bg="#1e1338", fg="#e9d5ff").pack(side="left")

            # Doğal Eğitim Çözünürlüğü (imgsz) Rozeti
            if bilgi.get("imgsz"):
                sz_kutu = tk.Frame(orta_satir, bg="#082438", bd=1, relief="solid", highlightthickness=1, highlightbackground="#0284c7", padx=6, pady=2)
                sz_kutu.pack(side="left", padx=(0, 6))
                sz_kutu.bind("<MouseWheel>", self.on_mousewheel)
                tk.Label(sz_kutu, text=f"📐 {bilgi['imgsz']}px", font=("Segoe UI", 8, "bold"), bg="#082438", fg="#38bdf8").pack(side="left")

            # Benchmark Sonuç Rozeti (Eğer varsa)
            if not_metni:
                not_kutu = tk.Frame(orta_satir, bg="#062e24", bd=1, relief="solid", highlightthickness=1, highlightbackground="#0f766e", padx=6, pady=2)
                not_kutu.pack(side="left")
                not_kutu.bind("<MouseWheel>", self.on_mousewheel)
                tk.Label(not_kutu, text="⭐", font=("Segoe UI", 8), bg="#062e24", fg="#34d399").pack(side="left", padx=(0, 4))
                tk.Label(not_kutu, text=not_metni, font=("Segoe UI", 8, "bold"), bg="#062e24", fg="#6ee7b7").pack(side="left")

            # Alt Satır: Yol
            alt_satir = tk.Frame(kart, bg="#081729")
            alt_satir.pack(fill="x")
            alt_satir.bind("<MouseWheel>", self.on_mousewheel)
            tk.Label(alt_satir, text="📁", font=("Segoe UI", 7), bg="#081729", fg="#475569").pack(side="left", padx=(0, 4))
            tk.Label(
                alt_satir,
                text=bilgi["yol"],
                font=("Consolas", 7),
                bg="#081729",
                fg="#64748b",
                anchor="w",
            ).pack(side="left", fill="x", expand=True)
