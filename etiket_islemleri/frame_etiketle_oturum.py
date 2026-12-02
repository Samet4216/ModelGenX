"""Frame Etiketle 2.0 için 4 kova klasör yapısı, atomik oturum/resume yöneticisi,
geri alınabilir (Undo) karar geçmişi ve video-gruplu veri seti dışa aktarıcısı.
"""

from __future__ import annotations

import json
import os
import random
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

KOVA_KLASORLERI: Dict[str, str] = {
    "emin": "Dogrulanmis",
    "negatif": "ArkaPlan_Negatif",
    "inceleme": "Inceleme_Kuyrugu",
    "karantina": "Karantina",
}

# Geriye dönük uyumluluk: Eski sürümde "Inceleme_Bekleyen" kullanılıyordu
ESKI_INCELEME_KLASORU = "Inceleme_Bekleyen"

# Sebep kodu -> (Öncelik sırası [küçük=acil], İnsan okunur etiket, Vurgu rengi)
SEBEP_TANIMLARI: Dict[str, Tuple[int, str, str]] = {
    "yorunge_kopmasi": (1, "🔴 Yörünge Kopması (Kaçırılan Hedef)", "#ef4444"),
    "ogrenci_yanlis_alarmi": (2, "🟠 Öğrenci Yanlış Alarmı (Hard Neg Adayı)", "#f97316"),
    "hayalet_tespit": (3, "✨ Tek Kare Hayalet (Flicker FP)", "#eab308"),
    "ayrilik": (4, "🟡 Model Ayrılığı / Uyuşmazlık", "#a855f7"),
    "dusuk_guven": (5, "🟡 Düşük Güven", "#f59e0b"),
    "genel": (6, "⚠️ İnceleme Bekliyor", "#f59e0b"),
}


def sebep_bilgisi_al(sebep_kodu: str) -> Tuple[int, str, str]:
    """Sebep kodu için (öncelik, başlık, renk) döner."""
    return SEBEP_TANIMLARI.get(sebep_kodu or "genel", SEBEP_TANIMLARI["genel"])


def dogal_anahtar(metin: str) -> List[Any]:
    """Sayısal parçaları integer olarak karşılaştıran doğal sıralama anahtarı."""
    parcalar = re.split(r"(\d+)", str(metin))
    return [int(p) if p.isdigit() else p.lower() for p in parcalar]


def _guvenli_dosya_metni(metin: str) -> str:
    temiz = re.sub(r"[^0-9A-Za-zçğıöşüÇĞİÖŞÜ_-]+", "_", str(metin)).strip("_")
    return temiz or "kok"


def grup_anahtari_cikar(dosya_yolu: Path, kok: Optional[Path] = None) -> str:
    """Bir görselin hangi video/uçuş sekansına ait olduğunu çıkarsar (data leakage engeli)."""
    try:
        if kok is not None:
            rel = dosya_yolu.resolve().relative_to(Path(kok).resolve())
            if len(rel.parts) > 1:
                return "/".join(rel.parts[:-1])
    except Exception:
        pass

    stem = dosya_yolu.stem
    # Sondaki frame numarası ve yaygın frame eklerini kaldır (ör. video1_frame_0042 -> video1)
    temiz = re.sub(
        r"(?:[_\-\.]*(?:frame|frm|kare|img|image|f)?[_\-\.]*\d+)$",
        "",
        stem,
        flags=re.IGNORECASE,
    )
    temiz = temiz.strip("_- .")
    if temiz:
        return temiz
    return "varsayilan_grup"


def benzersiz_stem_haritasi_olustur(
    dosyalar: List[Path], kok: Path
) -> Dict[Path, Tuple[str, str]]:
    """Tüm dosyalar için (rel_key, cakismasiz_stem) eşlemesi üretir.
    Tekil stem'ler korunur; alt klasörlerde tekrarlanan dosya adlarına üst klasör öneki eklenir.
    """
    kok_res = Path(kok).resolve()
    stem_sayac: Dict[str, int] = {}
    rel_bilgileri: Dict[Path, Tuple[str, str]] = {}

    for p in dosyalar:
        try:
            rel = p.resolve().relative_to(kok_res).as_posix()
        except Exception:
            rel = p.name
        stem_sayac[p.stem] = stem_sayac.get(p.stem, 0) + 1
        rel_bilgileri[p] = (rel, p.stem)

    sonuc: Dict[Path, Tuple[str, str]] = {}
    kullanilan_stemler: set[str] = set()

    for p in dosyalar:
        rel, ham_stem = rel_bilgileri[p]
        if stem_sayac.get(ham_stem, 0) <= 1 and ham_stem not in kullanilan_stemler:
            son_stem = ham_stem
        else:
            ust = Path(rel).parent.as_posix()
            onek = _guvenli_dosya_metni(ust) if ust and ust != "." else "kok"
            aday = f"{onek}__{ham_stem}"
            sayac = 2
            son_stem = aday
            while son_stem in kullanilan_stemler:
                son_stem = f"{aday}_{sayac}"
                sayac += 1
        kullanilan_stemler.add(son_stem)
        sonuc[p] = (rel, son_stem)

    return sonuc


def yolo_txt_yaz_ortak(
    dosya_yolu: Path,
    tespitler: List[Dict[str, Any]],
    resim_w: int,
    resim_h: int,
    min_esik: float = 0.0,
) -> None:
    """Tespitleri standart normalize YOLO formatında [cls xc yc w h] olarak yazar.
    Boş liste durumunda 0-byte boş .txt dosyası oluşturur (negatif/arka plan örneği).
    """
    dosya_yolu.parent.mkdir(parents=True, exist_ok=True)
    satirlar: List[str] = []

    if resim_w > 0 and resim_h > 0:
        for t in tespitler:
            if float(t.get("conf", 1.0)) < min_esik:
                continue
            if "xyxy" in t:
                x1, y1, x2, y2 = t["xyxy"]
            else:
                x1, y1 = t.get("x1", 0.0), t.get("y1", 0.0)
                x2, y2 = t.get("x2", 0.0), t.get("y2", 0.0)

            x1 = max(0.0, min(float(x1), float(resim_w)))
            y1 = max(0.0, min(float(y1), float(resim_h)))
            x2 = max(0.0, min(float(x2), float(resim_w)))
            y2 = max(0.0, min(float(y2), float(resim_h)))
            if x2 < x1:
                x1, x2 = x2, x1
            if y2 < y1:
                y1, y2 = y2, y1

            w = x2 - x1
            h = y2 - y1
            if w <= 0.5 or h <= 0.5:
                continue

            xc = (x1 + w / 2.0) / resim_w
            yc = (y1 + h / 2.0) / resim_h
            nw = w / resim_w
            nh = h / resim_h
            cls_id = int(t.get("cls", t.get("class_id", 0)))
            satirlar.append(f"{cls_id} {xc:.6f} {yc:.6f} {nw:.6f} {nh:.6f}")

    icerik = "\n".join(satirlar) + ("\n" if satirlar else "")
    dosya_yolu.write_text(icerik, encoding="utf-8")


def meta_oku(meta_yolu: Path) -> Dict[str, Any]:
    """Zengin meta JSON'ını okur; eski list formatını da otomatik normalize eder."""
    if not meta_yolu or not meta_yolu.is_file():
        return {}
    try:
        veri = json.loads(meta_yolu.read_text(encoding="utf-8"))
    except Exception:
        return {}

    if isinstance(veri, dict):
        return veri
    if isinstance(veri, list):
        return {
            "kutular": veri,
            "sebep_kodu": "genel",
            "sebep_metin": SEBEP_TANIMLARI["genel"][1],
            "oncelik": SEBEP_TANIMLARI["genel"][0],
        }
    return {}


def meta_yaz(meta_yolu: Path, meta_dict: Dict[str, Any]) -> None:
    """Meta JSON verisini atomik şekilde diske yazar."""
    try:
        meta_yolu.parent.mkdir(parents=True, exist_ok=True)
        gecici = meta_yolu.with_suffix(".json.tmp")
        gecici.write_text(
            json.dumps(meta_dict, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(str(gecici), str(meta_yolu))
    except Exception:
        try:
            meta_yolu.write_text(
                json.dumps(meta_dict, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass


def kova_klasoru_bul(cikis_kok: Path, kova: str) -> Path:
    """Belirtilen kova için gerçek klasör yolunu döner (eski Inceleme_Bekleyen uyumlu)."""
    ad = KOVA_KLASORLERI.get(kova, "Inceleme_Kuyrugu")
    hedef = cikis_kok / ad
    if kova == "inceleme" and not hedef.exists():
        eski = cikis_kok / ESKI_INCELEME_KLASORU
        if eski.exists():
            return eski
    return hedef


def kova_yollari(
    cikis_kok: Path, kova: str, resim_adi: str, stem: Optional[str] = None
) -> Tuple[Path, Path, Path]:
    """Bir kova altındaki (images/resim, labels/txt, meta/json) yollarını döner."""
    st = stem if stem is not None else Path(resim_adi).stem
    kova_dir = cikis_kok / KOVA_KLASORLERI[kova]
    return (
        kova_dir / "images" / resim_adi,
        kova_dir / "labels" / f"{st}.txt",
        kova_dir / "meta" / f"{st}.json",
    )


def _dosya_tasi(kaynak: Path, hedef: Path) -> None:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if kaynak.resolve() == hedef.resolve():
        return
    try:
        shutil.move(str(kaynak), str(hedef))
    except Exception:
        shutil.copy2(str(kaynak), str(hedef))
        try:
            kaynak.unlink()
        except Exception:
            pass


def kare_kova_tasi(
    resim_yolu: Path,
    kaynak_kova: str,
    hedef_kova: str,
    cikis_kok: Path,
    guncel_tespitler: Optional[List[Dict[str, Any]]] = None,
    img_w: int = 0,
    img_h: int = 0,
    meta_guncelle: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Bir kareyi etiket ve meta bilgileriyle birlikte bir kovadan diğerine güvenli şekilde taşır.
    Undo (geri alma) için tam durum kaydı döndürür.
    """
    try:
        cikis_kok = Path(cikis_kok)
        resim_yolu = Path(resim_yolu)
        stem = resim_yolu.stem

        # Kaynak etiket ve meta yollarını resim yolunun parent yapısından çıkar
        if resim_yolu.parent.name.lower() == "images":
            src_kova_dir = resim_yolu.parent.parent
            src_lbl = src_kova_dir / "labels" / f"{stem}.txt"
            src_meta = src_kova_dir / "meta" / f"{stem}.json"
        else:
            src_lbl = resim_yolu.with_suffix(".txt")
            src_meta = resim_yolu.parent / "meta" / f"{stem}.json"

        # Eski içerikleri undo kaydı için belleğe al
        eski_lbl_icerik: Optional[str] = None
        if src_lbl.is_file():
            try:
                eski_lbl_icerik = src_lbl.read_text(encoding="utf-8")
            except Exception:
                eski_lbl_icerik = None

        eski_meta_dict = meta_oku(src_meta)

        dst_img, dst_lbl, dst_meta = kova_yollari(cikis_kok, hedef_kova, resim_yolu.name, stem)

        # Resmi taşı
        if resim_yolu.exists():
            _dosya_tasi(resim_yolu, dst_img)

        # Hedef etiketi yaz / taşı
        dst_lbl.parent.mkdir(parents=True, exist_ok=True)
        if hedef_kova == "negatif":
            # Bilinçli 0-byte boş .txt (Hard Negative / Arka Plan)
            dst_lbl.write_text("", encoding="utf-8")
            if src_lbl.is_file() and src_lbl.resolve() != dst_lbl.resolve():
                try:
                    src_lbl.unlink()
                except Exception:
                    pass
        elif guncel_tespitler is not None and img_w > 0 and img_h > 0:
            yolo_txt_yaz_ortak(dst_lbl, guncel_tespitler, img_w, img_h)
            if src_lbl.is_file() and src_lbl.resolve() != dst_lbl.resolve():
                try:
                    src_lbl.unlink()
                except Exception:
                    pass
        elif src_lbl.is_file():
            _dosya_tasi(src_lbl, dst_lbl)
        else:
            # Eksikse boş etiket dosyası oluştur
            dst_lbl.write_text("", encoding="utf-8")

        # Meta bilgisini güncelle/taşı (grup anahtarı ve kaynak izi dışa aktarmada korunur)
        yeni_meta = dict(eski_meta_dict) if eski_meta_dict else {}
        if meta_guncelle:
            yeni_meta.update(meta_guncelle)
        if guncel_tespitler is not None:
            yeni_meta["kutular"] = guncel_tespitler
        if hedef_kova == "negatif":
            yeni_meta["kutular"] = []
            yeni_meta["hard_negative"] = True
        elif hedef_kova == "emin":
            yeni_meta["hard_negative"] = False
            yeni_meta["insan_onayli"] = True

        if yeni_meta:
            meta_yaz(dst_meta, yeni_meta)
        if src_meta.is_file() and src_meta.resolve() != dst_meta.resolve():
            try:
                src_meta.unlink()
            except Exception:
                pass

        return {
            "src_kova": kaynak_kova,
            "dst_kova": hedef_kova,
            "src_img": str(resim_yolu),
            "src_lbl": str(src_lbl),
            "src_meta": str(src_meta),
            "dst_img": str(dst_img),
            "dst_lbl": str(dst_lbl),
            "dst_meta": str(dst_meta),
            "eski_lbl_var": eski_lbl_icerik is not None,
            "eski_lbl_icerik": eski_lbl_icerik or "",
            "eski_meta_var": bool(eski_meta_dict) or src_meta.is_file(),
            "eski_meta_dict": eski_meta_dict,
        }
    except Exception:
        return None


class KararGecmisi:
    """Tekil veya toplu kova taşıma kararları için geri alma (Ctrl+Z Undo) yığını."""

    def __init__(self, maks_adim: int = 200):
        self.maks_adim = max(10, int(maks_adim))
        self._yigin: List[List[Dict[str, Any]]] = []

    def ekle(self, islem_veya_liste: Any) -> None:
        if not islem_veya_liste:
            return
        if isinstance(islem_veya_liste, dict):
            adim = [islem_veya_liste]
        elif isinstance(islem_veya_liste, list):
            adim = [x for x in islem_veya_liste if isinstance(x, dict)]
        else:
            return
        if not adim:
            return
        self._yigin.append(adim)
        if len(self._yigin) > self.maks_adim:
            self._yigin.pop(0)

    def bos_mu(self) -> bool:
        return len(self._yigin) == 0

    def adet(self) -> int:
        return len(self._yigin)

    def temizle(self) -> None:
        self._yigin.clear()

    def geri_al(self) -> Tuple[int, List[Path]]:
        """Son kararı (tekil veya toplu) geri alır; (geri alınan kare sayısı, geri dönen resim yolları) döner."""
        if not self._yigin:
            return 0, []
        adim = self._yigin.pop()
        geri_adet = 0
        donen_yollar: List[Path] = []

        for kayit in reversed(adim):
            try:
                dst_img = Path(kayit["dst_img"])
                dst_lbl = Path(kayit["dst_lbl"])
                dst_meta = Path(kayit["dst_meta"])
                src_img = Path(kayit["src_img"])
                src_lbl = Path(kayit["src_lbl"])
                src_meta = Path(kayit["src_meta"])

                if dst_img.exists():
                    _dosya_tasi(dst_img, src_img)
                    donen_yollar.append(src_img)
                    geri_adet += 1

                # Hedef etiketi temizle, eski etiketi geri yükle
                if dst_lbl.is_file() and dst_lbl.resolve() != src_lbl.resolve():
                    try:
                        dst_lbl.unlink()
                    except Exception:
                        pass
                if kayit.get("eski_lbl_var"):
                    src_lbl.parent.mkdir(parents=True, exist_ok=True)
                    src_lbl.write_text(kayit.get("eski_lbl_icerik", ""), encoding="utf-8")

                # Hedef metayı temizle, eski metayı geri yükle
                if dst_meta.is_file() and dst_meta.resolve() != src_meta.resolve():
                    try:
                        dst_meta.unlink()
                    except Exception:
                        pass
                if kayit.get("eski_meta_var") and kayit.get("eski_meta_dict"):
                    meta_yaz(src_meta, kayit["eski_meta_dict"])
            except Exception:
                continue

        return geri_adet, donen_yollar


class OturumYoneticisi:
    """<cikis_kok>/session.json üzerinde işlenen kareleri kaydedip kaldığı yerden devamı yönetir."""

    def __init__(self, cikis_kok: Path, giris_kok: Optional[Path] = None, mod: str = "oto_etiket"):
        self.cikis_kok = Path(cikis_kok)
        self.giris_kok = str(Path(giris_kok).resolve()) if giris_kok else ""
        self.session_yolu = self.cikis_kok / "session.json"
        self.veri: Dict[str, Any] = {
            "surum": 2,
            "giris_kok": self.giris_kok,
            "mod": mod,
            "olusturma": time.strftime("%Y-%m-%d %H:%M:%S"),
            "guncelleme": time.strftime("%Y-%m-%d %H:%M:%S"),
            "toplam_hedef": 0,
            "islenenler": {},  # rel_key -> {"kova": ..., "stem": ..., "sebep": ...}
        }

    def yukle(self) -> bool:
        if not self.session_yolu.is_file():
            return False
        try:
            yuklu = json.loads(self.session_yolu.read_text(encoding="utf-8"))
            if isinstance(yuklu, dict) and isinstance(yuklu.get("islenenler"), dict):
                self.veri.update(yuklu)
                return True
        except Exception:
            pass
        return False

    def kaydet(self) -> None:
        self.cikis_kok.mkdir(parents=True, exist_ok=True)
        self.veri["guncelleme"] = time.strftime("%Y-%m-%d %H:%M:%S")
        gecici = self.session_yolu.with_suffix(".json.tmp")
        try:
            gecici.write_text(
                json.dumps(self.veri, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(str(gecici), str(self.session_yolu))
        except Exception:
            try:
                self.session_yolu.write_text(
                    json.dumps(self.veri, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
            except Exception:
                pass

    def islenmis_mi(self, rel_key: str) -> bool:
        return rel_key in self.veri.get("islenenler", {})

    def kayit_ekle(self, rel_key: str, kova: str, stem: str, sebep: str = "") -> None:
        self.veri.setdefault("islenenler", {})[rel_key] = {
            "kova": kova,
            "stem": stem,
            "sebep": sebep,
        }

    def ozet_al(self) -> Dict[str, int]:
        ozet = {"toplam": 0, "emin": 0, "inceleme": 0, "negatif": 0, "atlanan": 0, "tekrar": 0}
        islenenler = self.veri.get("islenenler", {})
        ozet["toplam"] = len(islenenler)
        for bil in islenenler.values():
            k = bil.get("kova", "")
            if k in ozet:
                ozet[k] += 1
        return ozet

    def sifirla(self, klasorleri_sil: bool = False) -> None:
        self.veri["islenenler"] = {}
        self.veri["toplam_hedef"] = 0
        if self.session_yolu.is_file():
            try:
                self.session_yolu.unlink()
            except Exception:
                pass
        if klasorleri_sil:
            for alt in list(KOVA_KLASORLERI.values()) + [ESKI_INCELEME_KLASORU]:
                d = self.cikis_kok / alt
                if d.is_dir():
                    shutil.rmtree(str(d), ignore_errors=True)


def mevcut_oturum_bilgisi(cikis_kok: Path, giris_kok: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Belirtilen çıkış klasöründe devam edilebilir bir session.json varsa özetini döner."""
    session_yolu = Path(cikis_kok) / "session.json"
    if not session_yolu.is_file():
        return None
    try:
        veri = json.loads(session_yolu.read_text(encoding="utf-8"))
        islenenler = veri.get("islenenler", {})
        if not isinstance(islenenler, dict) or not islenenler:
            return None
        kayitli_giris = veri.get("giris_kok", "")
        ayni_kaynak = True
        if giris_kok and kayitli_giris:
            try:
                ayni_kaynak = Path(giris_kok).resolve() == Path(kayitli_giris).resolve()
            except Exception:
                ayni_kaynak = (str(giris_kok) == str(kayitli_giris))
        return {
            "islenen": len(islenenler),
            "toplam_hedef": int(veri.get("toplam_hedef") or len(islenenler)),
            "mod": veri.get("mod", "oto_etiket"),
            "guncelleme": veri.get("guncelleme", ""),
            "giris_kok": kayitli_giris,
            "ayni_kaynak": ayni_kaynak,
        }
    except Exception:
        return None


def _split_ogelerini_hazirla(
    cikis_kok: Path,
    negatif_dahil: bool = True,
    negatif_maks_oran: Optional[float] = None,
) -> Tuple[List[Dict[str, Any]], int, int]:
    """Dışa aktarma için Doğrulanmış pozitif ve ArkaPlan_Negatif karelerini toplar."""
    pozitifler: List[Dict[str, Any]] = []
    negatifler: List[Dict[str, Any]] = []

    emin_img = cikis_kok / KOVA_KLASORLERI["emin"] / "images"
    emin_lbl = cikis_kok / KOVA_KLASORLERI["emin"] / "labels"
    emin_meta = cikis_kok / KOVA_KLASORLERI["emin"] / "meta"

    if emin_img.is_dir():
        for p in sorted(emin_img.glob("*"), key=lambda x: dogal_anahtar(x.name)):
            if not p.is_file() or p.suffix.lower() not in IMG_EXTS:
                continue
            lbl = emin_lbl / f"{p.stem}.txt"
            meta = meta_oku(emin_meta / f"{p.stem}.json")
            grup = meta.get("grup_anahtari") or grup_anahtari_cikar(p)
            # Boş TXT ise negatif havuzuna al
            lbl_bos = (not lbl.is_file()) or (not lbl.read_text(encoding="utf-8").strip())
            oge = {
                "resim": p,
                "etiket": lbl if lbl.is_file() else None,
                "grup": grup,
                "negatif": lbl_bos,
                "hard_negative": bool(meta.get("hard_negative", False)),
            }
            if lbl_bos:
                negatifler.append(oge)
            else:
                pozitifler.append(oge)

    if negatif_dahil:
        neg_img = cikis_kok / KOVA_KLASORLERI["negatif"] / "images"
        neg_lbl = cikis_kok / KOVA_KLASORLERI["negatif"] / "labels"
        neg_meta = cikis_kok / KOVA_KLASORLERI["negatif"] / "meta"
        if neg_img.is_dir():
            for p in sorted(neg_img.glob("*"), key=lambda x: dogal_anahtar(x.name)):
                if not p.is_file() or p.suffix.lower() not in IMG_EXTS:
                    continue
                lbl = neg_lbl / f"{p.stem}.txt"
                meta = meta_oku(neg_meta / f"{p.stem}.json")
                grup = meta.get("grup_anahtari") or grup_anahtari_cikar(p)
                negatifler.append({
                    "resim": p,
                    "etiket": lbl if lbl.is_file() else None,
                    "grup": grup,
                    "negatif": True,
                    "hard_negative": bool(meta.get("hard_negative", False)),
                })

    if not negatif_dahil:
        secilen_negatifler: List[Dict[str, Any]] = []
    elif negatif_maks_oran is not None and negatif_maks_oran >= 0 and len(pozitifler) > 0:
        hedef_neg = int(round(len(pozitifler) * float(negatif_maks_oran)))
        # Hard Negative olanları öne koy, kalanını düzenli örnekle
        hard_n = [n for n in negatifler if n["hard_negative"]]
        normal_n = [n for n in negatifler if not n["hard_negative"]]
        sirali = hard_n + normal_n
        secilen_negatifler = sirali[:hedef_neg]
    else:
        secilen_negatifler = negatifler

    tum = pozitifler + secilen_negatifler
    return tum, len(pozitifler), len(secilen_negatifler)


def _gruplu_bol(
    ogeler: List[Dict[str, Any]],
    aktif_oranlar: Dict[str, float],
    gruplu_bolme: bool = True,
    seed: int = 42,
) -> Dict[str, List[Dict[str, Any]]]:
    """Öğeleri veri sızıntısı (data leakage) yaratmadan split'lere dağıtır."""
    sonuc: Dict[str, List[Dict[str, Any]]] = {k: [] for k in aktif_oranlar}
    if not ogeler or not aktif_oranlar:
        return sonuc

    split_adlari = list(aktif_oranlar.keys())
    if len(split_adlari) == 1:
        sonuc[split_adlari[0]] = list(ogeler)
        return sonuc

    toplam_oran = sum(aktif_oranlar.values())
    norm_oranlar = {k: v / toplam_oran for k, v in aktif_oranlar.items()}

    if not gruplu_bolme:
        karisik = list(ogeler)
        rng = random.Random(seed)
        rng.shuffle(karisik)
        n = len(karisik)
        bas = 0
        for idx, sp in enumerate(split_adlari):
            if idx == len(split_adlari) - 1:
                sonuc[sp] = karisik[bas:]
            else:
                adet = int(round(n * norm_oranlar[sp]))
                sonuc[sp] = karisik[bas : bas + adet]
                bas += adet
        return sonuc

    # Grup haritası çıkar
    gruplar: Dict[str, List[Dict[str, Any]]] = {}
    for oge in ogeler:
        gruplar.setdefault(oge["grup"], []).append(oge)

    if len(gruplar) <= 1:
        # Tek video/grup varsa: rastgele karıştırma yerine zaman sıralı ardışık bloklara böl!
        sirali = sorted(ogeler, key=lambda x: dogal_anahtar(x["resim"].name))
        n = len(sirali)
        bas = 0
        for idx, sp in enumerate(split_adlari):
            if idx == len(split_adlari) - 1:
                sonuc[sp] = sirali[bas:]
            else:
                adet = int(round(n * norm_oranlar[sp]))
                sonuc[sp] = sirali[bas : bas + adet]
                bas += adet
        return sonuc

    # Çoklu video/grup: Her grubu tek bir split'e ata (sıfır grup kesişimi!)
    rng = random.Random(seed)
    grup_listesi = list(gruplar.items())
    rng.shuffle(grup_listesi)
    # En büyük grupları önce yerleştirerek split hedeflerini en dengeli şekilde tuttur
    grup_listesi.sort(key=lambda kv: len(kv[1]), reverse=True)

    toplam = len(ogeler)
    hedefler = {sp: toplam * norm_oranlar[sp] for sp in split_adlari}
    mevcut = {sp: 0 for sp in split_adlari}

    for _g_ad, g_ogeler in grup_listesi:
        # En çok açığı olan split'i seç (ve öncelikle boş kalmış split varsa ona öncelik ver)
        boslar = [sp for sp in split_adlari if mevcut[sp] == 0 and hedefler[sp] > 0]
        aday_havuzu = boslar if boslar else split_adlari
        en_uygun_sp = max(
            aday_havuzu,
            key=lambda sp: (hedefler[sp] - mevcut[sp]) / max(1.0, hedefler[sp]),
        )
        sonuc[en_uygun_sp].extend(g_ogeler)
        mevcut[en_uygun_sp] += len(g_ogeler)

    return sonuc


def disa_aktar_veriseti(
    cikis_kok: Path,
    hedef_dizin: Path,
    train_oran: float = 0.70,
    val_oran: float = 0.20,
    test_oran: float = 0.10,
    negatif_dahil: bool = True,
    negatif_maks_oran: Optional[float] = None,
    gruplu_bolme: bool = True,
    zip_olustur: bool = True,
    sinif_haritasi: Optional[Dict[int, str]] = None,
    ilerleme_cb: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """Doğrulanmış pozitif ve ArkaPlan_Negatif karelerini EVREN/Ultralytics uyumlu
    Train/Val/Test klasör yapısına, data.yaml + classes.txt ve isteğe bağlı ZIP arşivine paketler.
    """
    cikis_kok = Path(cikis_kok)
    hedef_dizin = Path(hedef_dizin)
    ilerle = ilerleme_cb or (lambda tamam, top, msg: None)

    tum_ogeler, n_pozitif, n_negatif = _split_ogelerini_hazirla(
        cikis_kok,
        negatif_dahil=negatif_dahil,
        negatif_maks_oran=negatif_maks_oran,
    )
    if not tum_ogeler:
        raise ValueError("Dışa aktarılacak doğrulanmış veya negatif kare bulunamadı.")

    aktif_oranlar: Dict[str, float] = {}
    for sp, orn in [("train", train_oran), ("val", val_oran), ("test", test_oran)]:
        if orn > 0:
            aktif_oranlar[sp] = float(orn)
    if not aktif_oranlar:
        aktif_oranlar = {"train": 1.0}

    bolumler = _gruplu_bol(tum_ogeler, aktif_oranlar, gruplu_bolme=gruplu_bolme)

    if hedef_dizin.exists():
        # Eski split kalıntılarını temizle
        for sp in ("train", "val", "test"):
            eski_sp = hedef_dizin / sp
            if eski_sp.is_dir():
                shutil.rmtree(str(eski_sp), ignore_errors=True)
    hedef_dizin.mkdir(parents=True, exist_ok=True)

    toplam = len(tum_ogeler)
    islenen = 0
    bulunan_cls_idleri: set[int] = set()
    dagilim: Dict[str, int] = {}

    for sp, ogeler in bolumler.items():
        if not ogeler:
            continue
        sp_img = hedef_dizin / sp / "images"
        sp_lbl = hedef_dizin / sp / "labels"
        sp_img.mkdir(parents=True, exist_ok=True)
        sp_lbl.mkdir(parents=True, exist_ok=True)
        dagilim[sp] = len(ogeler)

        for oge in ogeler:
            src_img: Path = oge["resim"]
            src_lbl: Optional[Path] = oge.get("etiket")
            dst_img = sp_img / src_img.name
            dst_lbl = sp_lbl / f"{src_img.stem}.txt"

            shutil.copy2(str(src_img), str(dst_img))
            if src_lbl and src_lbl.is_file() and not oge.get("negatif"):
                txt_icerik = src_lbl.read_text(encoding="utf-8")
                dst_lbl.write_text(txt_icerik, encoding="utf-8")
                for line in txt_icerik.splitlines():
                    parcalar = line.strip().split()
                    if len(parcalar) >= 5:
                        try:
                            bulunan_cls_idleri.add(int(float(parcalar[0])))
                        except Exception:
                            pass
            else:
                dst_lbl.write_text("", encoding="utf-8")

            islenen += 1
            if islenen % 25 == 0 or islenen == toplam:
                ilerle(islenen, toplam + (20 if zip_olustur else 0), f"Kopyalanıyor: {islenen}/{toplam}")

    # Sınıf isimleri & data.yaml + classes.txt oluştur
    if sinif_haritasi:
        tum_idleri = sorted(set(sinif_haritasi.keys()) | bulunan_cls_idleri)
    else:
        tum_idleri = sorted(bulunan_cls_idleri) if bulunan_cls_idleri else [0]

    maks_id = max(tum_idleri) if tum_idleri else 0
    names_list: List[str] = []
    for cid in range(maks_id + 1):
        if sinif_haritasi and cid in sinif_haritasi:
            names_list.append(str(sinif_haritasi[cid]))
        else:
            names_list.append(f"sinif_{cid}" if cid > 0 or len(tum_idleri) > 1 else "ucak")

    (hedef_dizin / "classes.txt").write_text("\n".join(names_list) + "\n", encoding="utf-8")

    yaml_satirlari = [
        f"path: .",
        f"train: {'train/images' if dagilim.get('train') else ('val/images' if dagilim.get('val') else 'test/images')}",
        f"val: {'val/images' if dagilim.get('val') else ('train/images' if dagilim.get('train') else 'test/images')}",
    ]
    if dagilim.get("test"):
        yaml_satirlari.append("test: test/images")
    yaml_satirlari.append(f"nc: {len(names_list)}")
    yaml_satirlari.append("names:")
    for cid, ad in enumerate(names_list):
        yaml_satirlari.append(f"  {cid}: {ad}")

    (hedef_dizin / "data.yaml").write_text("\n".join(yaml_satirlari) + "\n", encoding="utf-8")

    zip_yolu: Optional[Path] = None
    if zip_olustur:
        zip_yolu = hedef_dizin.parent / f"{hedef_dizin.name}.zip"
        tum_paket_dosyalari = [p for p in hedef_dizin.rglob("*") if p.is_file()]
        n_zip = max(1, len(tum_paket_dosyalari))
        with zipfile.ZipFile(str(zip_yolu), "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for z_idx, p in enumerate(tum_paket_dosyalari, start=1):
                arcname = p.relative_to(hedef_dizin).as_posix()
                zf.write(str(p), arcname=arcname)
                if z_idx % 40 == 0 or z_idx == n_zip:
                    ilerle(
                        toplam + int((z_idx / n_zip) * 20),
                        toplam + 20,
                        f"ZIP arşivi sıkıştırılıyor ({z_idx}/{n_zip})...",
                    )

    ilerle(toplam + (20 if zip_olustur else 0), toplam + (20 if zip_olustur else 0), "Paketleme tamamlandı!")

    return {
        "hedef_dizin": str(hedef_dizin),
        "zip_yolu": str(zip_yolu) if zip_yolu else "",
        "dagilim": dagilim,
        "pozitif": n_pozitif,
        "negatif": n_negatif,
        "grup_sayisi": len({o["grup"] for o in tum_ogeler}),
        "siniflar": names_list,
    }
