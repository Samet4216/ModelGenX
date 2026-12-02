"""Frame Etiketle 2.0 — 10x Hızlı ROI Crop Eleme (Batch Triage) Bileşeni.

İnceleme kuyruğundaki tespitleri 3x bağlamlı yakınlaştırılmış kırpmalar halinde ızgarada sunar;
tek tıkla hatalı kartları seçip geri kalanları toplu onaylama, Hard Negative (0-byte .txt) yapma,
karantinaya alma ve toplu geri alma (Ctrl+Z) sağlar.
"""

from __future__ import annotations

import threading
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageTk

from etiket_islemleri.frame_etiketle_motor import yolo_txt_oku
from etiket_islemleri.frame_etiketle_oturum import (
    ESKI_INCELEME_KLASORU,
    IMG_EXTS,
    KOVA_KLASORLERI,
    kare_kova_tasi,
    meta_oku,
    sebep_bilgisi_al,
)

BG_PANEL = "#030712"
BG_KUTU = "#0b1728"
BG_KART = "#071426"
BG_KART_HOVER = "#0e223d"
BG_KART_SECILI = "#2a0e16"
BORDER_KART = "#152a45"
BORDER_SECILI = "#ef4444"
PURPLE_BASE = "#7c3aed"
PURPLE_INACTIVE = "#0c1b2f"


def _kutu_xyxy_cikar(t: Dict[str, Any]) -> Tuple[float, float, float, float]:
    if "xyxy" in t:
        x1, y1, x2, y2 = t["xyxy"]
    else:
        x1, y1 = t.get("x1", 0.0), t.get("y1", 0.0)
        x2, y2 = t.get("x2", 0.0), t.get("y2", 0.0)
    return min(float(x1), float(x2)), min(float(y1), float(y2)), max(float(x1), float(x2)), max(float(y1), float(y2))


def _kutu_rengi_sec(t: Dict[str, Any], varsayilan: str = "#10b981") -> str:
    if t.get("interpolasyon"):
        return "#06b6d4"
    if t.get("kaynak") == "ogrenci_fp":
        return "#f97316"
    if t.get("hayalet_tespit"):
        return "#eab308"
    return varsayilan


def roi_crop_gorsel_olustur(
    resim_yolu: Path,
    lbl_yolu: Path,
    hedef_w: int,
    hedef_h: int,
    crop_modu: bool = True,
    kutu_renk: str = "#fbbf24",
    meta_bilgisi: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[Image.Image], int]:
    """Görseli 3x bağlamlı kutu kırpması (crop_modu=True) veya tam kare olarak oluşturur ve kutuları çizer."""
    try:
        with Image.open(str(resim_yolu)) as fp:
            im = fp.convert("RGB")
            orig_w, orig_h = im.size
            if orig_w <= 0 or orig_h <= 0:
                return None, 0

            tespitler = []
            if meta_bilgisi and isinstance(meta_bilgisi.get("kutular"), list) and meta_bilgisi["kutular"]:
                tespitler = meta_bilgisi["kutular"]
            if not tespitler:
                tespitler = yolo_txt_oku(lbl_yolu, orig_w, orig_h)

            crop_x1, crop_y1, crop_x2, crop_y2 = 0.0, 0.0, float(orig_w), float(orig_h)

            if crop_modu and tespitler:
                # Öncelikli kutuyu (interpolasyon / öğrenci FP / düşük güven) merkeze al
                odak_kutu = next(
                    (
                        t for t in tespitler
                        if t.get("interpolasyon") or t.get("kaynak") == "ogrenci_fp" or t.get("hayalet_tespit")
                    ),
                    tespitler[0],
                )
                # Tüm kutular makul bir alandaysa kapsayan bölgeyi al; çok dağınıksa odak kutuyu al
                tum_koord = [_kutu_xyxy_cikar(t) for t in tespitler]
                ux1 = min(c[0] for c in tum_koord)
                uy1 = min(c[1] for c in tum_koord)
                ux2 = max(c[2] for c in tum_koord)
                uy2 = max(c[3] for c in tum_koord)
                if (ux2 - ux1) <= orig_w * 0.55 and (uy2 - uy1) <= orig_h * 0.55:
                    bx1, by1, bx2, by2 = ux1, uy1, ux2, uy2
                else:
                    bx1, by1, bx2, by2 = _kutu_xyxy_cikar(odak_kutu)

                bw = max(12.0, bx2 - bx1)
                bh = max(12.0, by2 - by1)
                # 3x-4x bağlam penceresi (en az 180px genişlik/yükseklik ile etrafı görülür)
                yarim_w = max(90.0, bw * 1.8)
                yarim_h = max(70.0, bh * 1.8)
                hedef_oran = hedef_w / max(1.0, float(hedef_h))
                if yarim_w / yarim_h < hedef_oran:
                    yarim_w = yarim_h * hedef_oran
                else:
                    yarim_h = yarim_w / hedef_oran

                cx = (bx1 + bx2) / 2.0
                cy = (by1 + by2) / 2.0

                crop_w = min(float(orig_w), yarim_w * 2.0)
                crop_h = min(float(orig_h), yarim_h * 2.0)
                crop_x1 = max(0.0, min(float(orig_w) - crop_w, cx - crop_w / 2.0))
                crop_y1 = max(0.0, min(float(orig_h) - crop_h, cy - crop_h / 2.0))
                crop_x2 = crop_x1 + crop_w
                crop_y2 = crop_y1 + crop_h

            roi_im = im.crop((int(crop_x1), int(crop_y1), max(int(crop_x1) + 1, int(crop_x2)), max(int(crop_y1) + 1, int(crop_y2))))
            rw, rh = roi_im.size
            oran = min(hedef_w / max(1, rw), hedef_h / max(1, rh))
            yeni_w = max(1, int(rw * oran))
            yeni_h = max(1, int(rh * oran))

            resample = getattr(Image, "Resampling", Image).LANCZOS if crop_modu else getattr(Image, "Resampling", Image).BILINEAR
            kucuk = roi_im.resize((yeni_w, yeni_h), resample)

            tuval = Image.new("RGB", (hedef_w, hedef_h), (4, 11, 21))
            ox = (hedef_w - yeni_w) // 2
            oy = (hedef_h - yeni_h) // 2
            tuval.paste(kucuk, (ox, oy))

            if tespitler:
                draw = ImageDraw.Draw(tuval)
                for t in tespitler:
                    kx1, ky1, kx2, ky2 = _kutu_xyxy_cikar(t)
                    if kx2 < crop_x1 or kx1 > crop_x2 or ky2 < crop_y1 or ky1 > crop_y2:
                        continue
                    dx1 = ox + (kx1 - crop_x1) * oran
                    dy1 = oy + (ky1 - crop_y1) * oran
                    dx2 = ox + (kx2 - crop_x1) * oran
                    dy2 = oy + (ky2 - crop_y1) * oran
                    r = _kutu_rengi_sec(t, kutu_renk)
                    draw.rectangle([dx1, dy1, dx2, dy2], outline=r, width=2)
                    if t.get("interpolasyon"):
                        # Kesikli/çift vurgu göstergesi
                        draw.rectangle([dx1 - 2, dy1 - 2, dx2 + 2, dy2 + 2], outline="#e0f2fe", width=1)

            return tuval, len(tespitler)
    except Exception:
        return None, 0


class FrameEtiketleTriage:
    """Önceliklendirilmiş İnceleme Kuyruğu için 3x ROI Crop toplu eleme (Batch Triage) ekranı."""

    SAYFA_BOYUTU = 24

    def __init__(self, container: tk.Frame, panel: Any):
        self.container = container
        self.panel = panel

        self._aktif_dizin: Optional[Path] = None
        self._tum_ogeler: List[Dict[str, Any]] = []
        self._filtreli_ogeler: List[Dict[str, Any]] = []
        self._aktif_filtre = "tumu"
        self._crop_modu = True
        self._sutun_sayisi = 4
        self._sayfa = 0
        self._secili_yollar: set[str] = set()
        self._kart_widgetlari: Dict[str, Tuple[tk.Frame, tk.Label, tk.Label, str]] = {}
        self._render_token = 0
        self._tk_refs: List[ImageTk.PhotoImage] = []

        self._arayuz_olustur()

    def _arayuz_olustur(self):
        root = self.container
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        # 1. ÜST KONTROL BARI
        ust = tk.Frame(
            root, bg=BG_KUTU, padx=12, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        ust.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        flt_wrap = tk.Frame(ust, bg=BG_KUTU)
        flt_wrap.pack(side="left", fill="x")

        self._flt_butonlar: Dict[str, tk.Button] = {}
        for anahtar, etiket in [
            ("tumu", "Tümü"),
            ("yorunge_kopmasi", "🔴 Kopma"),
            ("ogrenci_yanlis_alarmi", "🟠 Yanlış Alarm"),
            ("hayalet_tespit", "✨ Hayalet"),
            ("diger_suphe", "🟡 Güven / Ayrılık"),
        ]:
            b = tk.Button(
                flt_wrap,
                text=etiket,
                bg=PURPLE_BASE if anahtar == "tumu" else PURPLE_INACTIVE,
                fg="white" if anahtar == "tumu" else "#94a3b8",
                activebackground="#1e3a5f",
                activeforeground="white",
                font=("Segoe UI", 8, "bold"),
                relief="flat", bd=0, cursor="hand2", padx=9, pady=4,
                command=lambda k=anahtar: self._filtre_degistir(k),
            )
            b.pack(side="left", padx=(0, 4))
            self._flt_butonlar[anahtar] = b

        sag_wrap = tk.Frame(ust, bg=BG_KUTU)
        sag_wrap.pack(side="right")

        self.btn_crop_toggle = tk.Button(
            sag_wrap,
            text="🔍 3x Kutu Crop",
            bg="#0c4a6e", activebackground="#0284c7", fg="#e0f2fe",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self._crop_modu_degistir,
        )
        self.btn_crop_toggle.pack(side="left", padx=(0, 8))

        tk.Label(sag_wrap, text="Izgara:", bg=BG_KUTU, fg="#64748b", font=("Segoe UI", 8)).pack(side="left", padx=(0, 4))
        self._sutun_butonlar: Dict[int, tk.Button] = {}
        for s in (3, 4, 5, 6):
            b = tk.Button(
                sag_wrap,
                text=f"{s}x",
                bg="#0284c7" if s == self._sutun_sayisi else "#0c1d2e",
                fg="white" if s == self._sutun_sayisi else "#94a3b8",
                font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=6, pady=3,
                command=lambda col=s: self._sutun_degistir(col),
            )
            b.pack(side="left", padx=1)
            self._sutun_butonlar[s] = b

        tk.Button(
            sag_wrap, text="🔄 Yenile", bg="#1e293b", activebackground="#334155",
            fg="#38bdf8", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=4,
            command=self.tara,
        ).pack(side="left", padx=(8, 0))

        # 2. ORTA ALAN: SCROLLABLE IZGARA
        grid_wrap = tk.Frame(
            root, bg="#040b15", bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        grid_wrap.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        grid_wrap.columnconfigure(0, weight=1)
        grid_wrap.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(grid_wrap, bg="#040b15", highlightthickness=0, bd=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        sc = ttk.Scrollbar(grid_wrap, orient="vertical", command=self.canvas.yview)
        sc.grid(row=0, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=sc.set)

        self.ic_frame = tk.Frame(self.canvas, bg="#040b15")
        self._win_id = self.canvas.create_window((0, 0), window=self.ic_frame, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self._win_id, width=e.width))
        self.ic_frame.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.ic_frame.bind("<MouseWheel>", self._on_mousewheel)

        # 3. ALT TOPLU AKSİYON BARI
        alt = tk.Frame(
            root, bg=BG_KUTU, padx=12, pady=8, bd=1, relief="flat",
            highlightthickness=1, highlightbackground="#1b2f4a",
        )
        alt.grid(row=2, column=0, sticky="ew")

        sol_act = tk.Frame(alt, bg=BG_KUTU)
        sol_act.pack(side="left")

        self.lbl_secim_ozet = tk.Label(
            sol_act, text="İpucu: Hatalı kutulara tıklayıp işaretleyin; çift tık ile Pro Editör'de açın.",
            bg=BG_KUTU, fg="#94a3b8", font=("Segoe UI", 8, "bold"),
        )
        self.lbl_secim_ozet.pack(anchor="w", pady=(0, 4))

        btn_row = tk.Frame(sol_act, bg=BG_KUTU)
        btn_row.pack(anchor="w")

        self.btn_toplu_onayla = tk.Button(
            btn_row, text="✅ İşaretlenmeyenleri Toplu Onayla (SPACE)",
            bg="#059669", activebackground="#10b981", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=5,
            command=self.isaretlenmeyenleri_onayla,
        )
        self.btn_toplu_onayla.pack(side="left", padx=(0, 6))

        self.btn_toplu_negatif = tk.Button(
            btn_row, text="🚫 Seçilenleri Hard Negative Yap (N)",
            bg="#b45309", activebackground="#d97706", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self.secilenleri_negatif_yap,
        )
        self.btn_toplu_negatif.pack(side="left", padx=(0, 6))

        self.btn_toplu_karantina = tk.Button(
            btn_row, text="📦 Karantinaya Al (X)",
            bg="#7f1d1d", activebackground="#991b1b", fg="#fecaca",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self.secilenleri_karantinaya_al,
        )
        self.btn_toplu_karantina.pack(side="left", padx=(0, 6))

        self.btn_geri_al = tk.Button(
            btn_row, text="↩️ Geri Al (Ctrl+Z)",
            bg="#1e293b", activebackground="#334155", fg="#38bdf8",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self.son_karari_geri_al,
        )
        self.btn_geri_al.pack(side="left", padx=(0, 6))

        tk.Button(
            btn_row, text="Seçimi Temizle",
            bg="#0f172a", activebackground="#1e293b", fg="#94a3b8",
            font=("Segoe UI", 8), relief="flat", bd=0, cursor="hand2", padx=8, pady=5,
            command=self._secimi_temizle,
        ).pack(side="left")

        # Sağ: Sayfalama
        sayfa_bar = tk.Frame(alt, bg=BG_KUTU)
        sayfa_bar.pack(side="right")

        self.btn_onceki_sayfa = tk.Button(
            sayfa_bar, text="◀ Önceki", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self._onceki_sayfa,
        )
        self.btn_onceki_sayfa.pack(side="left", padx=(0, 8))

        self.lbl_sayfa = tk.Label(sayfa_bar, text="0 Görsel", bg=BG_KUTU, fg="#e2e8f0", font=("Segoe UI", 9, "bold"))
        self.lbl_sayfa.pack(side="left", padx=4)

        self.btn_sonraki_sayfa = tk.Button(
            sayfa_bar, text="Sonraki ▶", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=5,
            command=self._sonraki_sayfa,
        )
        self.btn_sonraki_sayfa.pack(side="left", padx=(8, 0))

    def _on_mousewheel(self, event):
        if self.canvas and self.canvas.winfo_exists():
            delta = int(-1 * (event.delta / 120)) if getattr(event, "delta", 0) else (
                -1 if getattr(event, "num", 0) == 4 else 1
            )
            self.canvas.yview_scroll(delta * 3, "units")

    def _cikis_kok_bul(self) -> Optional[Path]:
        cikis_metin = self.panel.cikis_var.get().strip() if hasattr(self.panel, "cikis_var") else ""
        if cikis_metin:
            return Path(cikis_metin)
        return getattr(self.panel, "_son_cikis_dizini", None)

    def _crop_modu_degistir(self):
        self._crop_modu = not self._crop_modu
        self.btn_crop_toggle.config(
            text="🔍 3x Kutu Crop" if self._crop_modu else "🖼️ Tam Kare",
            bg="#0c4a6e" if self._crop_modu else "#1e293b",
        )
        self._sayfayi_ciz()

    def _sutun_degistir(self, sutun: int):
        self._sutun_sayisi = sutun
        for s, b in self._sutun_butonlar.items():
            b.config(bg="#0284c7" if s == sutun else "#0c1d2e", fg="white" if s == sutun else "#94a3b8")
        self._sayfayi_ciz()

    def _filtre_degistir(self, filtre: str):
        self._aktif_filtre = filtre
        self._sayfa = 0
        for k, b in self._flt_butonlar.items():
            b.config(bg=PURPLE_BASE if k == filtre else PURPLE_INACTIVE, fg="white" if k == filtre else "#94a3b8")
        self._filtre_uygula()
        self._sayfayi_ciz()

    def tara(self, ozel_dizin: Optional[Path] = None):
        """İnceleme kuyruğundaki tüm kareleri öncelik sırasıyla yükler."""
        dizin = Path(ozel_dizin) if ozel_dizin else self._cikis_kok_bul()
        self._aktif_dizin = dizin
        self._tum_ogeler = []
        self._secili_yollar.clear()

        if dizin and dizin.exists():
            kuyruk_klasorleri = []
            for ad in (KOVA_KLASORLERI["inceleme"], ESKI_INCELEME_KLASORU):
                img_dir = dizin / ad / "images"
                if img_dir.is_dir():
                    kuyruk_klasorleri.append((dizin / ad, img_dir))

            for k_root, img_dir in kuyruk_klasorleri:
                lbl_dir = k_root / "labels"
                meta_dir = k_root / "meta"
                for p in sorted(img_dir.glob("*")):
                    if not p.is_file() or p.suffix.lower() not in IMG_EXTS:
                        continue
                    lbl = lbl_dir / f"{p.stem}.txt"
                    meta_p = meta_dir / f"{p.stem}.json"
                    meta = meta_oku(meta_p)
                    sebep_kodu = meta.get("sebep_kodu", "genel")
                    oncelik, sebep_metin, sebep_renk = sebep_bilgisi_al(sebep_kodu)
                    kutular = meta.get("kutular") if isinstance(meta.get("kutular"), list) else None
                    min_conf = min((float(k.get("conf", 1.0)) for k in (kutular or [])), default=0.0)
                    self._tum_ogeler.append({
                        "resim": p,
                        "etiket": lbl,
                        "meta_yol": meta_p,
                        "meta": meta,
                        "sebep_kodu": sebep_kodu,
                        "sebep_metin": meta.get("sebep_metin") or sebep_metin,
                        "sebep_renk": sebep_renk,
                        "oncelik": int(meta.get("oncelik", oncelik)),
                        "min_conf": min_conf,
                        "kutu_sayisi": len(kutular) if kutular is not None else 0,
                    })

        # Önceliğe göre sırala (Kopma -> Yanlış Alarm -> Hayalet -> Güven)
        self._tum_ogeler.sort(key=lambda o: (o["oncelik"], o["min_conf"], o["resim"].name))

        self._sayaclari_guncelle()
        self._filtre_uygula()
        self._sayfayi_ciz()

    def _sayaclari_guncelle(self):
        tum = self._tum_ogeler
        n_kopma = sum(1 for o in tum if o["sebep_kodu"] == "yorunge_kopmasi")
        n_fp = sum(1 for o in tum if o["sebep_kodu"] == "ogrenci_yanlis_alarmi")
        n_hayalet = sum(1 for o in tum if o["sebep_kodu"] == "hayalet_tespit")
        n_diger = sum(1 for o in tum if o["sebep_kodu"] in ("ayrilik", "dusuk_guven", "genel"))

        self._flt_butonlar["tumu"].config(text=f"Tümü ({len(tum)})")
        self._flt_butonlar["yorunge_kopmasi"].config(text=f"🔴 Kopma ({n_kopma})")
        self._flt_butonlar["ogrenci_yanlis_alarmi"].config(text=f"🟠 Yanlış Alarm ({n_fp})")
        self._flt_butonlar["hayalet_tespit"].config(text=f"✨ Hayalet ({n_hayalet})")
        self._flt_butonlar["diger_suphe"].config(text=f"🟡 Güven/Ayrılık ({n_diger})")

        if hasattr(self.panel, "sayaclari_guncelle"):
            self.panel.sayaclari_guncelle(len(tum))
        elif hasattr(self.panel, "sayac_rozet") and self.panel.sayac_rozet.winfo_exists():
            self.panel.sayac_rozet.config(text=f"İnceleme: {len(tum)} kare")

        self._aksiyon_ozetini_guncelle()

    def _filtre_uygula(self):
        f = self._aktif_filtre
        if f == "tumu":
            self._filtreli_ogeler = list(self._tum_ogeler)
        elif f == "diger_suphe":
            self._filtreli_ogeler = [
                o for o in self._tum_ogeler if o["sebep_kodu"] in ("ayrilik", "dusuk_guven", "genel")
            ]
        else:
            self._filtreli_ogeler = [o for o in self._tum_ogeler if o["sebep_kodu"] == f]

    def _sayfadaki_ogeler(self) -> List[Dict[str, Any]]:
        toplam = len(self._filtreli_ogeler)
        if toplam == 0:
            return []
        bas = self._sayfa * self.SAYFA_BOYUTU
        bit = min(toplam, bas + self.SAYFA_BOYUTU)
        return self._filtreli_ogeler[bas:bit]

    def _aksiyon_ozetini_guncelle(self):
        sayfadakiler = self._sayfadaki_ogeler()
        secili_sayfadaki = sum(1 for o in sayfadakiler if str(o["resim"]) in self._secili_yollar)
        kalan = max(0, len(sayfadakiler) - secili_sayfadaki)
        self.btn_toplu_onayla.config(
            text=f"✅ İşaretlenmeyenleri Onayla ({kalan}) (SPACE)",
            state="normal" if kalan > 0 else "disabled",
        )
        self.btn_toplu_negatif.config(
            text=f"🚫 Hard Negative Yap ({secili_sayfadaki}) (N)",
            state="normal" if secili_sayfadaki > 0 else "disabled",
        )
        self.btn_toplu_karantina.config(
            text=f"📦 Karantina ({secili_sayfadaki}) (X)",
            state="normal" if secili_sayfadaki > 0 else "disabled",
        )
        undo_var = hasattr(self.panel, "karar_gecmisi") and not self.panel.karar_gecmisi.bos_mu()
        self.btn_geri_al.config(
            state="normal" if undo_var else "disabled",
            text=f"↩️ Geri Al ({self.panel.karar_gecmisi.adet()})" if undo_var else "↩️ Geri Al (Ctrl+Z)",
        )
        if secili_sayfadaki > 0:
            self.lbl_secim_ozet.config(
                text=f"Seçili: {secili_sayfadaki} kare  |  Onaylanacak: {kalan} kare",
                fg="#fbbf24",
            )
        else:
            self.lbl_secim_ozet.config(
                text="Hatalı kartlara tek tıkla işaret koy, çift tıkla Pro Editör'de düzelt.",
                fg="#94a3b8",
            )

    def _sayfayi_ciz(self):
        self._render_token += 1
        token = self._render_token
        self._tk_refs.clear()
        self._kart_widgetlari.clear()

        for w in self.ic_frame.winfo_children():
            try:
                w.destroy()
            except Exception:
                pass

        toplam = len(self._filtreli_ogeler)
        if toplam == 0:
            self.lbl_sayfa.config(text="0 Kare")
            self.btn_onceki_sayfa.config(state="disabled")
            self.btn_sonraki_sayfa.config(state="disabled")
            self._aksiyon_ozetini_guncelle()
            tk.Label(
                self.ic_frame,
                text="Harika! İnceleme kuyruğunda bekleyen kare yok.\nDoğrulanmış ve Negatif karelerinizi 'Galeri & Dışa Aktar' sekmesinden paketleyebilirsiniz.",
                bg="#040b15", fg="#34d399", font=("Segoe UI", 11, "bold"), justify="center", pady=70,
            ).pack(fill="x", expand=True)
            return

        toplam_sayfa = max(1, (toplam + self.SAYFA_BOYUTU - 1) // self.SAYFA_BOYUTU)
        if self._sayfa >= toplam_sayfa:
            self._sayfa = toplam_sayfa - 1
        if self._sayfa < 0:
            self._sayfa = 0

        bas = self._sayfa * self.SAYFA_BOYUTU
        bit = min(toplam, bas + self.SAYFA_BOYUTU)
        sayfa_ogeleri = self._filtreli_ogeler[bas:bit]

        self.lbl_sayfa.config(text=f"Sayfa {self._sayfa + 1} / {toplam_sayfa}  ({bas + 1}–{bit} / {toplam:,})")
        self.btn_onceki_sayfa.config(state="normal" if self._sayfa > 0 else "disabled")
        self.btn_sonraki_sayfa.config(state="normal" if self._sayfa < toplam_sayfa - 1 else "disabled")
        self.canvas.yview_moveto(0)

        sutun = self._sutun_sayisi
        for c in range(sutun):
            self.ic_frame.columnconfigure(c, weight=1, uniform="triage_col")

        thumb_w, thumb_h = {
            3: (320, 210),
            4: (245, 165),
            5: (190, 130),
            6: (155, 108),
        }.get(sutun, (245, 165))

        kart_hedefleri: List[Tuple[Dict[str, Any], tk.Label, tk.Label]] = []
        for idx_lokal, oge in enumerate(sayfa_ogeleri):
            r = idx_lokal // sutun
            c = idx_lokal % sutun
            yol_str = str(oge["resim"])
            secili = yol_str in self._secili_yollar
            kenar = BORDER_SECILI if secili else oge["sebep_renk"]
            kart_bg = BG_KART_SECILI if secili else BG_KART

            kart = tk.Frame(
                self.ic_frame, bg=kart_bg, bd=1, relief="flat",
                highlightthickness=2 if secili else 1, highlightbackground=kenar,
                padx=5, pady=5, cursor="hand2",
            )
            kart.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)

            ust_rozet = tk.Frame(kart, bg=kart_bg)
            ust_rozet.pack(fill="x", pady=(0, 3))

            _oncelik, kisa_sebep, s_renk = sebep_bilgisi_al(oge["sebep_kodu"])
            lbl_seb = tk.Label(
                ust_rozet,
                text=kisa_sebep.split("(")[0].strip()[:26],
                bg=kart_bg, fg=s_renk, font=("Segoe UI", 8, "bold"), anchor="w",
            )
            lbl_seb.pack(side="left", fill="x", expand=True)

            btn_edit = tk.Button(
                ust_rozet, text="✏️", bg="#1e293b", activebackground="#38bdf8",
                fg="#e2e8f0", font=("Segoe UI", 8), relief="flat", bd=0, cursor="hand2", padx=5, pady=0,
                command=lambda st=oge["resim"].stem: self._editorde_ac(st),
            )
            btn_edit.pack(side="right")

            lbl_img = tk.Label(
                kart, text="⏳", bg="#040b15", fg="#334155",
                width=thumb_w // 8, height=thumb_h // 18, cursor="hand2",
            )
            lbl_img.pack(fill="x")

            alt_satir = tk.Frame(kart, bg=kart_bg, cursor="hand2")
            alt_satir.pack(fill="x", pady=(4, 0))

            kisa_ad = oge["resim"].name
            if len(kisa_ad) > 20:
                kisa_ad = kisa_ad[:17] + "..."
            lbl_ad = tk.Label(alt_satir, text=kisa_ad, bg=kart_bg, fg="#cbd5e1", font=("Segoe UI", 8), anchor="w")
            lbl_ad.pack(side="left", fill="x", expand=True)

            conf_txt = f"%{int(oge['min_conf']*100)}" if oge["kutu_sayisi"] > 0 else "0 kutu"
            lbl_durum = tk.Label(
                alt_satir,
                text=("✕ SEÇİLİ" if secili else f"📦{oge['kutu_sayisi']} {conf_txt}"),
                bg=kart_bg, fg="#fca5a5" if secili else "#93c5fd",
                font=("Segoe UI", 8, "bold"),
            )
            lbl_durum.pack(side="right")

            self._kart_widgetlari[yol_str] = (kart, lbl_durum, lbl_seb, oge["sebep_renk"])

            def _tek_tik(_e, ys=yol_str):
                self._kart_secim_toggle(ys)

            def _cift_tik(_e, st=oge["resim"].stem):
                self._editorde_ac(st)

            for w in (kart, ust_rozet, lbl_seb, lbl_img, alt_satir, lbl_ad, lbl_durum):
                w.bind("<Button-1>", _tek_tik)
                w.bind("<Double-Button-1>", _cift_tik)
                w.bind("<MouseWheel>", self._on_mousewheel)

            kart_hedefleri.append((oge, lbl_img, lbl_durum))

        self._aksiyon_ozetini_guncelle()

        crop_aktif = self._crop_modu

        def _arkaplan_yukle():
            with ThreadPoolExecutor(max_workers=6) as pool:
                futs = []
                for oge, li, ld in kart_hedefleri:
                    if token != self._render_token:
                        return
                    fut = pool.submit(
                        roi_crop_gorsel_olustur,
                        oge["resim"],
                        oge["etiket"],
                        thumb_w,
                        thumb_h,
                        crop_aktif,
                        oge["sebep_renk"],
                        oge.get("meta"),
                    )
                    futs.append((oge, li, ld, fut))

                for oge, li, ld, fut in futs:
                    if token != self._render_token:
                        return
                    pil_im, k_sayi = fut.result()
                    if pil_im is None or token != self._render_token:
                        continue

                    def _yerlestir(im=pil_im, img_lbl=li, o=oge, ks=k_sayi, dl=ld):
                        if token != self._render_token or not img_lbl.winfo_exists():
                            return
                        tk_im = ImageTk.PhotoImage(im)
                        self._tk_refs.append(tk_im)
                        img_lbl.config(image=tk_im, text="", width=thumb_w, height=thumb_h)
                        o["kutu_sayisi"] = ks
                        ys = str(o["resim"])
                        if ys not in self._secili_yollar:
                            conf_s = f"%{int(o['min_conf']*100)}" if ks > 0 else "0 kutu"
                            dl.config(text=f"📦{ks} {conf_s}")

                    try:
                        self.container.after(0, _yerlestir)
                    except Exception:
                        return

        threading.Thread(target=_arkaplan_yukle, daemon=True).start()

    def _kart_secim_toggle(self, yol_str: str):
        if yol_str in self._secili_yollar:
            self._secili_yollar.remove(yol_str)
            secili = False
        else:
            self._secili_yollar.add(yol_str)
            secili = True

        w_tup = self._kart_widgetlari.get(yol_str)
        if w_tup:
            kart, lbl_durum, _lbl_seb, vars_renk = w_tup
            yeni_bg = BG_KART_SECILI if secili else BG_KART
            yeni_kenar = BORDER_SECILI if secili else vars_renk
            kart.config(
                bg=yeni_bg,
                highlightthickness=2 if secili else 1,
                highlightbackground=yeni_kenar,
            )
            for child in kart.winfo_children():
                try:
                    child.config(bg=yeni_bg)
                    for sub in child.winfo_children():
                        if not isinstance(sub, tk.Button):
                            sub.config(bg=yeni_bg)
                except Exception:
                    pass
            if secili:
                lbl_durum.config(text="✕ SEÇİLİ", fg="#fca5a5")
            else:
                oge = next((o for o in self._filtreli_ogeler if str(o["resim"]) == yol_str), None)
                ks = oge["kutu_sayisi"] if oge else 0
                mc = int(oge["min_conf"] * 100) if oge else 0
                lbl_durum.config(
                    text=f"📦{ks} %{mc}" if ks > 0 else "0 kutu",
                    fg="#93c5fd",
                )
        self._aksiyon_ozetini_guncelle()

    def _secimi_temizle(self):
        if not self._secili_yollar:
            return
        self._secili_yollar.clear()
        self._sayfayi_ciz()

    def _editorde_ac(self, stem: str):
        if hasattr(self.panel, "editor_kare_ac"):
            self.panel.editor_kare_ac(stem)

    def _toplu_tasi(self, ogeler: List[Dict[str, Any]], hedef_kova: str):
        cikis_kok = self._aktif_dizin or self._cikis_kok_bul()
        if not cikis_kok or not ogeler:
            return

        islemler = []
        tasinan_yollar: set[str] = set()
        for oge in ogeler:
            resim_yolu = oge["resim"]
            # Zaten aynı hedef klasördeki kutu sayısını korumak için mevcut tespitleri gönder
            kayit = kare_kova_tasi(
                resim_yolu=resim_yolu,
                kaynak_kova="inceleme",
                hedef_kova=hedef_kova,
                cikis_kok=cikis_kok,
            )
            if kayit:
                islemler.append(kayit)
                tasinan_yollar.add(str(resim_yolu))

        if islemler:
            if hasattr(self.panel, "karar_gecmisi"):
                self.panel.karar_gecmisi.ekle(islemler)
            self._tum_ogeler = [o for o in self._tum_ogeler if str(o["resim"]) not in tasinan_yollar]
            self._secili_yollar -= tasinan_yollar
            self._sayaclari_guncelle()
            self._filtre_uygula()
            self._sayfayi_ciz()
            if hasattr(self.panel, "log"):
                self.panel.log(f"[TRIAGE] {len(islemler)} kare '{hedef_kova}' kovasına taşındı.")

    def isaretlenmeyenleri_onayla(self):
        sayfadakiler = self._sayfadaki_ogeler()
        hedef = [o for o in sayfadakiler if str(o["resim"]) not in self._secili_yollar]
        self._toplu_tasi(hedef, "emin")

    def secilenleri_negatif_yap(self):
        sayfadakiler = self._sayfadaki_ogeler()
        hedef = [o for o in sayfadakiler if str(o["resim"]) in self._secili_yollar]
        self._toplu_tasi(hedef, "negatif")

    def secilenleri_karantinaya_al(self):
        sayfadakiler = self._sayfadaki_ogeler()
        hedef = [o for o in sayfadakiler if str(o["resim"]) in self._secili_yollar]
        self._toplu_tasi(hedef, "karantina")

    def son_karari_geri_al(self):
        if not hasattr(self.panel, "karar_gecmisi") or self.panel.karar_gecmisi.bos_mu():
            return
        adet, _yollar = self.panel.karar_gecmisi.geri_al()
        if adet > 0:
            if hasattr(self.panel, "log"):
                self.panel.log(f"[UNDO] Son karar geri alındı ({adet} kare geri yüklendi).")
            self.tara(self._aktif_dizin)

    def _onceki_sayfa(self):
        if self._sayfa > 0:
            self._sayfa -= 1
            self._sayfayi_ciz()

    def _sonraki_sayfa(self):
        toplam_sayfa = max(1, (len(self._filtreli_ogeler) + self.SAYFA_BOYUTU - 1) // self.SAYFA_BOYUTU)
        if self._sayfa < toplam_sayfa - 1:
            self._sayfa += 1
            self._sayfayi_ciz()
