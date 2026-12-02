"""Frame Etiketle 2.0 — Süper Öğretmen, Zamansal Takip, 2 Çalışma Modu ve 4 Kova Motoru."""

from __future__ import annotations

import os
import queue
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

from etiket_islemleri.frame_etiketle_oturum import (
    IMG_EXTS,
    KOVA_KLASORLERI,
    OturumYoneticisi,
    benzersiz_stem_haritasi_olustur,
    kare_kova_tasi,
    kova_yollari,
    meta_oku,
    meta_yaz,
    sebep_bilgisi_al,
    yolo_txt_yaz_ortak,
)
from etiket_islemleri.frame_etiketle_takip import (
    ZamansalYorungeAnalizcisi,
    dinamik_batch_boyutu,
    etkin_imgsz_hesapla,
    hizli_phash_vektor,
    kareleri_sirala_ve_grupla,
    model_imgsz_oku,
    sam_kutu_sikilastir,
    tek_goruntu_sahi_cikarim,
    tekli_model_batch_cikarim,
    tespit_farkindali_tekrar_mi,
    tta_yatay_flip_cikarim,
)
from ortak.gorsel import guvenli_resim_oku
from ortak.iou import iou_hesapla


@dataclass
class EtiketlemeAyarlari:
    eminlik_esigi: float = 0.70        # Bu oran üstü (otomatik/zor modda) doğrulanmış sayılır
    min_esik: float = 0.20             # Bu oran altı zayıf sinyal sayılır
    iou_eslesme_esigi: float = 0.45    # Modeller arası aynı nesne eşleşme IoU eşiği
    gorselleri_kopyala: bool = True    # Kaynak görselleri kopyala/hardlink yap
    cihaz: str = "auto"                # "auto", "cuda", "cpu"
    sifir_cezali: bool = False         # Varsayılan KAPALI: Görmeyen model diğerini cezalandırmaz
    batch_boyutu: int = 16             # GPU/CPU paralel batch (imgsz'ye göre dinamik sınırlanır)
    thread_sayisi: int = 8             # Diskten paralel okuma için thread havuzu
    fp16: bool = True                  # Tensor Cores FP16 hızlandırması
    model_agirliklari: Optional[List[float]] = None
    ayrilik_esigi: float = 0.35        # Modeller arası ayrılık bu oranı aşarsa incelemeye alır
    max_tespit_sayisi: int = 0         # Kare başına maks nesne (0: sınırsız)
    mod: str = "oto_etiket"            # "oto_etiket" | "aktif_ogrenme"
    model_rolleri: Optional[List[str]] = None  # "ogretmen" | "ogrenci"
    ogrenci_kolay_esik: float = 0.60   # Aktif Öğrenmede öğrencinin zaten bildiği kolay kare eşiği
    # Frame Etiketle 2.0 Süper Öğretmen & Oturum Ayarları
    cozunurluk_modu: str = "original"  # Her görsel kendi orijinal boyut/en-boy formunda çıkarım görür
    sahi_aktif: bool = False
    sahi_tile_boyutu: int = 640
    sahi_overlap: float = 0.20
    tta_aktif: bool = False
    takip_aktif: bool = True
    max_kopma_kare: int = 3
    phash_dedup_aktif: bool = True
    phash_esigi: float = 0.88          # Katı filtreleme: %88 ve üzeri benzerlikte kopyaları doğrudan eler
    negatif_orani: float = 0.10        # Arka plan/boş karelerin % kaçı 0-byte .txt olarak korunsun
    kolay_koruma_orani: float = 0.15   # Aktif öğrenmede unutmayı önlemek için korunan kolay pozitif oranı
    sam_model_yolu: str = ""           # Opsiyonel SAM/FastSAM .pt yolu
    devam_et: bool = True              # Varolan session.json üzerinden kaldığı yerden devam et


def mod_normalizasyonu(ham_mod: str) -> str:
    """Mod adını standart 2 çalışma moduna eşler ('oto_etiket' veya 'aktif_ogrenme')."""
    m = str(ham_mod or "oto_etiket").strip().lower()
    if m in ("train_val", "aktif_ogrenme", "active_learning"):
        return "aktif_ogrenme"
    return "oto_etiket"


def kutu_iou(k1: Tuple[float, float, float, float], k2: Tuple[float, float, float, float]) -> float:
    """İki bounding box [x1, y1, x2, y2] arasındaki IoU oranını hesaplar."""
    return float(iou_hesapla(k1, k2))


def ensemble_kutulari_birlestir(
    model_tahminleri: List[List[Dict]],
    model_sayisi: int,
    iou_esigi: float = 0.45,
    min_esik: float = 0.15,
    sifir_cezali: bool = False,
    model_agirliklari: Optional[List[float]] = None,
    max_tespit_sayisi: int = 0,
    model_adlari: Optional[List[str]] = None,
) -> List[Dict]:
    """Çoklu model tahminlerini WBF (Weighted Box Fusion), model ağırlıkları
    ve modeller arası ayrılık metrikleriyle birleştirir.
    """
    if model_sayisi <= 0:
        return []

    if not model_agirliklari or len(model_agirliklari) != model_sayisi:
        agirliklar = [1.0] * model_sayisi
    else:
        agirliklar = [max(0.05, float(w)) for w in model_agirliklari]

    adlar = (
        list(model_adlari)
        if (model_adlari and len(model_adlari) == model_sayisi)
        else [f"Model #{i + 1}" for i in range(model_sayisi)]
    )

    if model_sayisi == 1:
        ham = model_tahminleri[0] if model_tahminleri else []
        sonuclar = []
        for t in ham:
            if float(t["conf"]) < min_esik:
                continue
            item = dict(t)
            item["xyxy"] = list(t["xyxy"])
            item["conf"] = float(t["conf"])
            item["cls"] = int(t["cls"])
            item["name"] = str(t.get("name", t["cls"]))
            item["goren_sayisi"] = 1
            item["model_sayisi"] = 1
            item["skorlar"] = [float(t["conf"])]
            item["model_oylari"] = [{"model": adlar[0], "conf": round(float(t["conf"]), 3), "gordu": True}]
            item["ayrilik_skoru"] = 0.0
            sonuclar.append(item)

        if max_tespit_sayisi > 0 and len(sonuclar) > max_tespit_sayisi:
            sonuclar.sort(key=lambda x: x.get("conf", 0.0), reverse=True)
            sonuclar = sonuclar[:max_tespit_sayisi]
        return sonuclar

    # Çoklu model: Aday kutuları topla
    aday_kutular = []
    for model_idx, tespitler in enumerate(model_tahminleri):
        w_m = agirliklar[model_idx]
        for t in tespitler:
            if float(t["conf"]) >= (min_esik * 0.6):
                aday_kutular.append({
                    "xyxy": list(t["xyxy"]),
                    "conf": float(t["conf"]),
                    "cls": int(t["cls"]),
                    "name": str(t.get("name", t["cls"])),
                    "model_idx": model_idx,
                    "agirlik": w_m,
                    "tta_teyit": t.get("tta_teyit"),
                    "sam_sikilasti": t.get("sam_sikilasti", False),
                })

    if not aday_kutular:
        return []

    aday_kutular.sort(key=lambda x: x["conf"] * x["agirlik"], reverse=True)

    kumeler: List[List[Dict]] = []
    kullanildi = [False] * len(aday_kutular)
    for i in range(len(aday_kutular)):
        if kullanildi[i]:
            continue
        kume = [aday_kutular[i]]
        kullanildi[i] = True
        for j in range(i + 1, len(aday_kutular)):
            if kullanildi[j]:
                continue
            iou = kutu_iou(aday_kutular[i]["xyxy"], aday_kutular[j]["xyxy"])
            if iou >= iou_esigi or (
                aday_kutular[i]["cls"] == aday_kutular[j]["cls"] and iou >= (iou_esigi * 0.7)
            ):
                kume.append(aday_kutular[j])
                kullanildi[j] = True
        kumeler.append(kume)

    birlestirilmis: List[Dict] = []
    for kume in kumeler:
        model_tespitleri: Dict[int, Dict] = {}
        for eleman in kume:
            m_idx = eleman["model_idx"]
            if m_idx not in model_tespitleri or eleman["conf"] > model_tespitleri[m_idx]["conf"]:
                model_tespitleri[m_idx] = eleman

        skorlar = [
            float(model_tespitleri[m_idx]["conf"]) if m_idx in model_tespitleri else 0.0
            for m_idx in range(model_sayisi)
        ]
        model_oylari = [
            {
                "model": adlar[m_idx],
                "conf": round(skorlar[m_idx], 3),
                "gordu": m_idx in model_tespitleri,
            }
            for m_idx in range(model_sayisi)
        ]

        max_skor = max(skorlar) if skorlar else 0.0
        min_skor = min(skorlar) if skorlar else 0.0
        goren_oran = len(model_tespitleri) / max(1, model_sayisi)
        ayrilik_skoru = (max_skor - min_skor) * 0.6 + (1.0 - goren_oran) * 0.4

        if sifir_cezali:
            pay = sum(skorlar[m] * agirliklar[m] for m in range(model_sayisi))
            payda = sum(agirliklar)
            ortalama_guven = float(pay / max(1e-6, payda))
        else:
            pay = sum(model_tespitleri[m]["conf"] * agirliklar[m] for m in model_tespitleri)
            payda = sum(agirliklar[m] for m in model_tespitleri)
            ortalama_guven = float(pay / max(1e-6, payda))

        wbf_payda = sum(t["conf"] * agirliklar[t["model_idx"]] for t in model_tespitleri.values())
        if wbf_payda > 0:
            x1 = sum(t["conf"] * agirliklar[t["model_idx"]] * t["xyxy"][0] for t in model_tespitleri.values()) / wbf_payda
            y1 = sum(t["conf"] * agirliklar[t["model_idx"]] * t["xyxy"][1] for t in model_tespitleri.values()) / wbf_payda
            x2 = sum(t["conf"] * agirliklar[t["model_idx"]] * t["xyxy"][2] for t in model_tespitleri.values()) / wbf_payda
            y2 = sum(t["conf"] * agirliklar[t["model_idx"]] * t["xyxy"][3] for t in model_tespitleri.values()) / wbf_payda
        else:
            x1, y1, x2, y2 = kume[0]["xyxy"]

        temsilci = max(kume, key=lambda x: x["conf"] * x["agirlik"])
        tta_list = [t.get("tta_teyit") for t in model_tespitleri.values() if t.get("tta_teyit") is not None]
        tta_teyit = any(tta_list) if tta_list else None

        birlesik_kutu = {
            "xyxy": [float(x1), float(y1), float(x2), float(y2)],
            "conf": ortalama_guven,
            "cls": int(temsilci["cls"]),
            "name": str(temsilci.get("name", temsilci["cls"])),
            "goren_sayisi": len(model_tespitleri),
            "model_sayisi": model_sayisi,
            "skorlar": skorlar,
            "model_oylari": model_oylari,
            "ayrilik_skoru": float(ayrilik_skoru),
        }
        if tta_teyit is not None:
            birlesik_kutu["tta_teyit"] = tta_teyit
        birlestirilmis.append(birlesik_kutu)

    if max_tespit_sayisi > 0 and len(birlestirilmis) > max_tespit_sayisi:
        birlestirilmis.sort(key=lambda x: x.get("conf", 0.0), reverse=True)
        birlestirilmis = birlestirilmis[:max_tespit_sayisi]

    return birlestirilmis


def kare_durumu_belirle(
    tespitler: List[Dict],
    eminlik_esigi: float,
    min_esik: float,
    ayrilik_esigi: float = 0.40,
) -> Tuple[str, str]:
    """Geriye dönük uyumlu kare durumu belirleyicisi."""
    if not tespitler:
        return "negatif", "Tespit yok (Arka plan)"

    gecerli = [t for t in tespitler if t["conf"] >= min_esik or t.get("interpolasyon")]
    if not gecerli:
        return "negatif", "Tüm tespitler min eşik altında kaldı"

    if any(t.get("interpolasyon") for t in gecerli):
        return "supheli", "Yörünge kopması / kayıp kare önerisi"

    yuksek_ayriliklilar = [t for t in gecerli if t.get("ayrilik_skoru", 0.0) >= ayrilik_esigi]
    if yuksek_ayriliklilar:
        en_yuksek = max(t.get("ayrilik_skoru", 0.0) for t in yuksek_ayriliklilar)
        return "supheli", f"Modeller arası ayrılık yüksek (%{en_yuksek*100:.0f} uyuşmazlık)"

    dusuk_guvenliler = [t for t in gecerli if t["conf"] < eminlik_esigi]
    if not dusuk_guvenliler:
        return "emin", f"Tüm tespitler emin (%{min(t['conf'] for t in gecerli)*100:.0f}+ güven)"

    en_dusuk = min(t["conf"] for t in dusuk_guvenliler)
    return "supheli", f"Doğrulama bekleyen düşük güven (%{en_dusuk*100:.0f})"


def _deterministik_oran_secimi(indeks: int, oran: float) -> bool:
    """Verilen orana göre her zaman öngörülebilir aralıkta örnek seçer."""
    r = max(0.0, min(1.0, float(oran)))
    if r <= 0.0:
        return False
    if r >= 1.0:
        return True
    return int((indeks + 1) * r) > int(indeks * r)


def kare_karari_ver(
    tespitler: List[Dict[str, Any]],
    ayarlar: EtiketlemeAyarlari,
    mod: Optional[str] = None,
    ogr_tespitler: Optional[List[Dict[str, Any]]] = None,
    yorunge_kopmasi: bool = False,
    kare_indeks: int = 0,
) -> Tuple[str, str, str, List[Dict[str, Any]]]:
    """2 çalışma moduna göre karenin kova kararını verir.
    Döndürür: (kova, sebep_kodu, aciklama, nihai_kutular)
      kova: 'emin' | 'inceleme' | 'negatif' | 'atlanan' | 'kolay_atlanan'
    """
    etkin_mod = mod_normalizasyonu(mod or ayarlar.mod)
    gecerli = [
        t for t in tespitler
        if float(t.get("conf", 0.0)) >= ayarlar.min_esik or t.get("interpolasyon")
    ]
    kopma_var = bool(yorunge_kopmasi or any(t.get("interpolasyon") for t in gecerli))

    def _kalite_sebep_bul(kutular: List[Dict[str, Any]]) -> Tuple[Optional[str], str]:
        if kopma_var:
            return "yorunge_kopmasi", "Ardışık karede yörünge koptu — kayıp hedef önerisi eklendi"
        hayaletler = [
            t for t in kutular
            if t.get("hayalet_tespit")
            and float(t.get("conf", 0.0)) < min(0.92, ayarlar.eminlik_esigi + 0.15)
        ]
        if hayaletler:
            return "hayalet_tespit", "Yalnızca tek karede beliren olası hayalet tespit (Flicker FP)"
        ayriliklilar = [t for t in kutular if float(t.get("ayrilik_skoru", 0.0)) >= ayarlar.ayrilik_esigi]
        if ayriliklilar:
            en_y = max(float(t.get("ayrilik_skoru", 0.0)) for t in ayriliklilar)
            return "ayrilik", f"Modeller arası ayrılık yüksek (%{en_y*100:.0f} uyuşmazlık)"
        dusukler = [t for t in kutular if float(t.get("conf", 0.0)) < ayarlar.eminlik_esigi]
        if dusukler:
            en_d = min(float(t.get("conf", 0.0)) for t in dusukler)
            return "dusuk_guven", f"Düşük güven tespiti (%{en_d*100:.0f}) — insan onayı bekliyor"
        if any(t.get("tta_teyit") is False for t in kutular):
            return "dusuk_guven", "TTA aynalı görünümde doğrulanmadı — kontrol bekliyor"
        return None, ""

    # ------------------------------------------------------------------
    # MOD 1: AKTİF ÖĞRENME (Öğretmen vs Öğrenci Hata Madenciliği)
    # ------------------------------------------------------------------
    if etkin_mod == "aktif_ogrenme":
        gecerli_ogr = [
            t for t in (ogr_tespitler or [])
            if float(t.get("conf", 0.0)) >= ayarlar.min_esik
        ]
        if not gecerli:
            if gecerli_ogr:
                # Öğretmen görmedi, öğrenci gördü -> Öğrenci yanlış alarmı (Hard Negative adayı!)
                fp_kutular = []
                for g in gecerli_ogr:
                    k = dict(g)
                    k["kaynak"] = "ogrenci_fp"
                    fp_kutular.append(k)
                return (
                    "inceleme",
                    "ogrenci_yanlis_alarmi",
                    f"Öğrenci yanlış alarm verdi ({len(fp_kutular)} kutu) — Hard Negative (Boş TXT) adayı",
                    fp_kutular,
                )
            if _deterministik_oran_secimi(kare_indeks, ayarlar.negatif_orani):
                return "negatif", "arka_plan", "Arka plan (0-byte boş .txt ile korundu)", []
            return "atlanan", "arka_plan_atlandi", "Arka plan kotası dışı", []

        # Öğretmen nesne gördü -> Öğrencinin yakalayıp yakalayamadığını ölç
        ogr_skorlari: List[float] = []
        for tb in gecerli:
            en_iyi_ogr = 0.0
            for sb in gecerli_ogr:
                if kutu_iou(tb["xyxy"], sb["xyxy"]) >= ayarlar.iou_eslesme_esigi:
                    en_iyi_ogr = max(en_iyi_ogr, float(sb["conf"]))
            ogr_skorlari.append(en_iyi_ogr)

        en_dusuk_ogr = min(ogr_skorlari) if ogr_skorlari else 0.0
        sebep_kodu, sebep_acik = _kalite_sebep_bul(gecerli)

        if not kopma_var and sebep_kodu is None and en_dusuk_ogr >= ayarlar.ogrenci_kolay_esik:
            # Kolay kare! Unutmayı (catastrophic forgetting) önlemek için kontrollü oran koru
            if _deterministik_oran_secimi(kare_indeks, ayarlar.kolay_koruma_orani):
                return (
                    "emin",
                    "kolay_denge",
                    f"Kolay denge örneği korundu (Öğrenci %{en_dusuk_ogr*100:.0f})",
                    gecerli,
                )
            return (
                "kolay_atlanan",
                "kolay_atlandi",
                f"Kolay kare atlandı (Öğrenci %{en_dusuk_ogr*100:.0f})",
                [],
            )

        if sebep_kodu is not None:
            return "inceleme", sebep_kodu, sebep_acik, gecerli

        return (
            "emin",
            "zor_pozitif",
            f"Zor pozitif otomatik doğrulandı (Öğrenci %{en_dusuk_ogr*100:.0f})",
            gecerli,
        )

    # ------------------------------------------------------------------
    # MOD 2: HIZLI ÖN-ETİKETLEME (oto_etiket)
    # ------------------------------------------------------------------
    if not gecerli:
        if _deterministik_oran_secimi(kare_indeks, ayarlar.negatif_orani):
            return "negatif", "arka_plan", "Arka plan (0-byte boş .txt ile korundu)", []
        return "atlanan", "ucaksiz_atlandi", "Boş kare atlandı", []

    sebep_kodu, sebep_acik = _kalite_sebep_bul(gecerli)
    if sebep_kodu is not None:
        return "inceleme", sebep_kodu, sebep_acik, gecerli

    return "emin", "dogrulandi", f"Tüm tespitler doğrulandı (%{min(t['conf'] for t in gecerli)*100:.0f}+ güven)", gecerli


def yolo_txt_yaz(
    dosya_yolu: Path,
    tespitler: List[Dict],
    resim_w: int,
    resim_h: int,
    min_esik: float = 0.0,
) -> None:
    """Tespitleri standart normalize YOLO formatında [cls xc yc w h] txt olarak yazar."""
    yolo_txt_yaz_ortak(dosya_yolu, tespitler, resim_w, resim_h, min_esik=min_esik)


def supheli_meta_yaz(meta_yolu: Path, meta_veri: Any) -> None:
    """İnceleme bekleyen karelerin tespit, sebep, model oyu ve komşu kare bağlamını JSON olarak saklar."""
    if isinstance(meta_veri, dict):
        meta_yaz(meta_yolu, meta_veri)
    elif isinstance(meta_veri, list):
        meta_yaz(
            meta_yolu,
            {
                "kutular": meta_veri,
                "sebep_kodu": "genel",
                "sebep_metin": sebep_bilgisi_al("genel")[1],
                "oncelik": sebep_bilgisi_al("genel")[0],
            },
        )


def yolo_txt_oku(
    dosya_yolu: Path,
    resim_w: int,
    resim_h: int,
    sinif_isimleri: Optional[Dict[int, str]] = None,
) -> List[Dict]:
    """YOLO txt dosyasını (ve varsa zengin meta JSON kutularını) piksel koordinatlarına çevirip okur."""
    meta_yolu = dosya_yolu.parent.parent / "meta" / f"{dosya_yolu.stem}.json"
    if meta_yolu.is_file():
        meta = meta_oku(meta_yolu)
        if meta and isinstance(meta.get("kutular"), list):
            # Boş olsa bile insan veya motor tarafından bilinçli belirlenmiş olabilir; yalnızca txt de boşsa dön
            if meta["kutular"]:
                return meta["kutular"]

    if not dosya_yolu.exists() or resim_w <= 0 or resim_h <= 0:
        return []

    tespitler = []
    try:
        with open(str(dosya_yolu), "r", encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if not satir:
                    continue
                parcalar = satir.split()
                if len(parcalar) >= 5:
                    cls_id = int(float(parcalar[0]))
                    xc = float(parcalar[1]) * resim_w
                    yc = float(parcalar[2]) * resim_h
                    w = float(parcalar[3]) * resim_w
                    h = float(parcalar[4]) * resim_h

                    x1 = xc - (w / 2.0)
                    y1 = yc - (h / 2.0)
                    x2 = xc + (w / 2.0)
                    y2 = yc + (h / 2.0)

                    conf = float(parcalar[5]) if len(parcalar) > 5 else 0.50
                    conf_bilinmiyor = len(parcalar) <= 5
                    name = sinif_isimleri.get(cls_id, str(cls_id)) if sinif_isimleri else str(cls_id)

                    tespitler.append({
                        "xyxy": [x1, y1, x2, y2],
                        "cls": cls_id,
                        "name": name,
                        "conf": conf,
                        "conf_bilinmiyor": conf_bilinmiyor,
                    })
    except Exception:
        pass
    return tespitler


def kareyi_dogrulanana_aktar(
    resim_yolu: Path,
    etiket_yolu: Optional[Path],
    hedef_ana_dizin: Path,
    guncel_tespitler: Optional[List[Dict]] = None,
    resim_w: int = 0,
    resim_h: int = 0,
) -> bool:
    """İnceleme kuyruğundaki kareyi ve etiketini Dogrulanmis klasörüne taşır."""
    kayit = kare_kova_tasi(
        resim_yolu=resim_yolu,
        kaynak_kova="inceleme",
        hedef_kova="emin",
        cikis_kok=hedef_ana_dizin,
        guncel_tespitler=guncel_tespitler,
        img_w=resim_w,
        img_h=resim_h,
    )
    return kayit is not None


def modelleri_yukle(
    model_yollari: List[str], cihaz: str = "auto", use_fp16: bool = True
) -> Tuple[List[Any], Dict[int, str], List[Optional[int]]]:
    """YOLO modellerini yükler ve (modeller, sinif_haritasi, native_imgsz_listesi) döner."""
    import torch
    from ultralytics import YOLO

    if cihaz == "auto":
        hedef_cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        hedef_cihaz = cihaz

    yuklu_modeller: List[Any] = []
    sinif_adlari_haritasi: Dict[int, str] = {}
    native_imgsz_list: List[Optional[int]] = []

    for yol in model_yollari:
        if not yol or not os.path.exists(yol):
            continue
        try:
            m = YOLO(yol)
            native_sz = model_imgsz_oku(m, yol)
            try:
                m.to(hedef_cihaz)
                if hedef_cihaz == "cuda" and use_fp16 and hasattr(m, "model") and hasattr(m.model, "half"):
                    m.model.half()
            except Exception:
                pass
            yuklu_modeller.append(m)
            native_imgsz_list.append(native_sz)

            if hasattr(m, "names") and isinstance(m.names, dict):
                for k, v in m.names.items():
                    sinif_adlari_haritasi[int(k)] = str(v)
        except Exception as e:
            raise RuntimeError(f"Model yüklenemedi: {yol} ({e})")

    return yuklu_modeller, sinif_adlari_haritasi, native_imgsz_list


def sam_model_yukle(sam_yolu: str, cihaz: str = "cpu") -> Optional[Any]:
    """Opsiyonel SAM veya FastSAM modelini güvenli şekilde yükler."""
    if not sam_yolu or not os.path.isfile(sam_yolu):
        return None
    try:
        from ultralytics import FastSAM, SAM
        ad_l = Path(sam_yolu).name.lower()
        cls = FastSAM if "fastsam" in ad_l else SAM
        sm = cls(sam_yolu)
        try:
            sm.to(cihaz)
        except Exception:
            pass
        return sm
    except Exception:
        return None


def _hizli_kopyala(src: str, dst: str) -> None:
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    if os.path.abspath(src) == os.path.abspath(dst):
        return
    try:
        os.link(src, dst)
    except Exception:
        try:
            shutil.copyfile(src, dst)
        except Exception:
            shutil.copy2(src, dst)


def calistir_otomatik_etiketleme(
    giris_klasoru: str,
    cikis_klasoru: str,
    model_yollari: List[str],
    ayarlar: EtiketlemeAyarlari,
    ilerleme_cb: Optional[Callable[[int, int, str, Optional[Dict]], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
    durdur_event: Optional[threading.Event] = None,
    duraklat_event: Optional[threading.Event] = None,
) -> Dict[str, Any]:
    """Süper Öğretmen, Zamansal Takip, pHash Dedup ve Oturum/Resume destekli ana etiketleme motoru."""
    log = log_cb or (lambda msg: None)
    ilerleme = ilerleme_cb or (lambda tamam, top, msj, ist=None: None)

    giris_path = Path(giris_klasoru)
    cikis_path = Path(cikis_klasoru)

    resim_dosyalari = [
        p for p in giris_path.rglob("*")
        if p.is_file() and p.suffix.lower() in IMG_EXTS
    ]
    toplam_resim = len(resim_dosyalari)
    if toplam_resim == 0:
        raise ValueError(f"Giriş klasöründe desteklenen resim bulunamadı: {giris_klasoru}")

    etkin_mod = mod_normalizasyonu(ayarlar.mod)
    sekans_gruplari = kareleri_sirala_ve_grupla(resim_dosyalari, giris_path)
    stem_haritasi = benzersiz_stem_haritasi_olustur(resim_dosyalari, giris_path)

    oturum = OturumYoneticisi(cikis_path, giris_path, mod=etkin_mod)
    atlanan_onceki_sayisi = 0
    if ayarlar.devam_et and oturum.yukle():
        onceki_ozet = oturum.ozet_al()
        atlanan_onceki_sayisi = onceki_ozet["toplam"]
        if atlanan_onceki_sayisi > 0:
            log(f"[RESUME] Önceki oturum bulundu: {atlanan_onceki_sayisi} kare zaten işlenmiş; kaldığı yerden devam ediliyor.")
    oturum.veri["toplam_hedef"] = toplam_resim
    oturum.veri["mod"] = etkin_mod

    # 4 kova klasörlerini oluştur
    for kova_kod in ("emin", "negatif", "inceleme", "karantina"):
        (cikis_path / KOVA_KLASORLERI[kova_kod] / "images").mkdir(parents=True, exist_ok=True)
        (cikis_path / KOVA_KLASORLERI[kova_kod] / "labels").mkdir(parents=True, exist_ok=True)

    import torch
    is_cuda = torch.cuda.is_available() and ayarlar.cihaz != "cpu"
    cihaz_str = "cuda" if is_cuda else "cpu"
    use_fp16 = is_cuda and ayarlar.fp16

    cihaz_bilgi = torch.cuda.get_device_name(0) if is_cuda else "Çok Çekirdekli CPU"
    log(f"[INFO] Donanım: {cihaz_bilgi} | FP16: {use_fp16} | Mod: {etkin_mod} | Sekans sayısı: {len(sekans_gruplari)}")
    ilerleme(0, toplam_resim, "Modeller belleğe yükleniyor...", None)

    modeller, sinif_haritasi, native_imgsz_list = modelleri_yukle(
        model_yollari, cihaz=cihaz_str, use_fp16=use_fp16
    )
    model_sayisi = len(modeller)
    if model_sayisi == 0:
        raise ValueError("Lütfen en az bir geçerli YOLO model dosyası (.pt) seçin.")

    model_adlari = [Path(y).name for y in model_yollari if y and os.path.exists(y)]
    sam_model = sam_model_yukle(ayarlar.sam_model_yolu, cihaz=cihaz_str) if ayarlar.sam_model_yolu else None
    if sam_model is not None:
        log(f"[INFO] SAM kutu sıkılaştırma aktif: {Path(ayarlar.sam_model_yolu).name}")

    roller = (
        ayarlar.model_rolleri
        if (ayarlar.model_rolleri and len(ayarlar.model_rolleri) == model_sayisi)
        else ["ogretmen"] * model_sayisi
    )
    ogrt_idx = [idx for idx, r in enumerate(roller) if r == "ogretmen"]
    ogr_idx = [idx for idx, r in enumerate(roller) if r == "ogrenci"]
    ogretmen_ogrenci_aktif = (etkin_mod == "aktif_ogrenme" and len(ogrt_idx) > 0 and len(ogr_idx) > 0)

    if ogretmen_ogrenci_aktif:
        log(f"[INFO] Aktif Öğrenme aktif: {len(ogrt_idx)} Öğretmen · {len(ogr_idx)} Öğrenci (Kolay eşik: %{ayarlar.ogrenci_kolay_esik*100:.0f})")
    elif etkin_mod == "aktif_ogrenme":
        log("[WARN] Aktif Öğrenme seçili ancak hem Öğretmen hem Öğrenci rolü atanmamış; standart karar uygulanacak.")

    # İlk geçerli örnekle etkin imgsz ve dinamik batch tahmin et (6 GB VRAM koruması)
    referans_w, referans_h = 1920, 1080
    for _p in resim_dosyalari[:3]:
        _im = guvenli_resim_oku(str(_p))
        if _im is not None:
            referans_h, referans_w = _im.shape[:2]
            break

    ilk_native = next((s for s in native_imgsz_list if s is not None), None)
    log_imgsz = etkin_imgsz_hesapla(ayarlar.cozunurluk_modu, ilk_native, referans_w, referans_h)
    batch_size = dinamik_batch_boyutu(log_imgsz, is_cuda, ayarlar.batch_boyutu)
    thread_workers = max(4, min(12, (os.cpu_count() or 4) * 2))

    if str(ayarlar.cozunurluk_modu).strip().lower() in ("original", "orijinal"):
        coz_bilgi = f"Çıkarım Boyutu: Orijinal Görsel Formu (ör. {referans_w}x{referans_h} -> {log_imgsz}px)"
    else:
        coz_bilgi = f"Çözünürlük Modu: {ayarlar.cozunurluk_modu} (~{log_imgsz}px)"

    log(
        f"[INFO] {coz_bilgi} | Dinamik Batch: {batch_size} | "
        f"SAHI: {'Açık' if ayarlar.sahi_aktif else 'Kapalı'} | TTA: {'Açık' if ayarlar.tta_aktif else 'Kapalı'} | "
        f"Takip: {'Açık' if ayarlar.takip_aktif else 'Kapalı'} | Sıfır Ceza: {'Açık' if ayarlar.sifir_cezali else 'Kapalı'}"
    )

    onceki_sayaclar = oturum.ozet_al() if atlanan_onceki_sayisi > 0 else {"emin": 0, "inceleme": 0, "negatif": 0, "atlanan": 0}
    istatistik: Dict[str, Any] = {
        "toplam": toplam_resim,
        "islenen": atlanan_onceki_sayisi,
        "emin": onceki_sayaclar.get("emin", 0),
        "inceleme": onceki_sayaclar.get("inceleme", 0),
        "supheli": onceki_sayaclar.get("inceleme", 0),  # Eski arayüz uyumluluğu
        "negatif": onceki_sayaclar.get("atlanan", 0),   # Eski arayüzdeki "atlanan" alanı
        "negatif_kaydedilen": onceki_sayaclar.get("negatif", 0),
        "tekrar_elenen": onceki_sayaclar.get("tekrar", 0),
        "kolay_atlanan": 0,
        "atlanan": onceki_sayaclar.get("atlanan", 0),
        "yorunge_kurtarilan": 0,
        "toplam_kutu": 0,
        "durduruldu": False,
    }

    writer_pool = ThreadPoolExecutor(max_workers=min(12, max(4, (os.cpu_count() or 4) * 2)))
    reader_pool = ThreadPoolExecutor(max_workers=thread_workers)
    model_pool = ThreadPoolExecutor(max_workers=min(model_sayisi, 4)) if model_sayisi > 1 else None

    islenen_toplam = atlanan_onceki_sayisi
    t_baslangic = time.time()
    tum_agirliklar = (
        ayarlar.model_agirliklari
        if (ayarlar.model_agirliklari and len(ayarlar.model_agirliklari) == model_sayisi)
        else [1.0] * model_sayisi
    )

    def _model_batch_tahmin_et(
        m_idx: int,
        imgs: List[np.ndarray],
        ogretmen_modu: bool = True,
    ) -> List[List[Dict[str, Any]]]:
        if not imgs:
            return []
        model = modeller[m_idx]
        m_native = native_imgsz_list[m_idx]
        conf_alt = max(0.05, ayarlar.min_esik * 0.7)

        kullan_sahi = ayarlar.sahi_aktif and (ogretmen_modu or not ogretmen_ogrenci_aktif)
        kullan_tta = ayarlar.tta_aktif and (ogretmen_modu or not ogretmen_ogrenci_aktif)

        def _tek_boyut_grubu_cikar(grup_imgs: List[np.ndarray], w: int, h: int) -> List[List[Dict[str, Any]]]:
            m_imgsz = etkin_imgsz_hesapla(ayarlar.cozunurluk_modu, m_native, w, h)
            etkin_batch = dinamik_batch_boyutu(m_imgsz, is_cuda, len(grup_imgs))
            if kullan_tta:
                grup_cikti: List[List[Dict[str, Any]]] = []
                for bas in range(0, len(grup_imgs), etkin_batch):
                    alt_imgs = grup_imgs[bas : bas + etkin_batch]
                    grup_cikti.extend(
                        tta_yatay_flip_cikarim(
                            model,
                            alt_imgs,
                            imgsz=m_imgsz,
                            conf=conf_alt,
                            device=cihaz_str,
                            half=use_fp16,
                            sinif_haritasi=sinif_haritasi,
                            sahi_ayar={
                                "aktif": kullan_sahi,
                                "tile": ayarlar.sahi_tile_boyutu,
                                "overlap": ayarlar.sahi_overlap,
                            },
                        )
                    )
                return grup_cikti
            if kullan_sahi:
                return [
                    tek_goruntu_sahi_cikarim(
                        model,
                        im,
                        imgsz_tam=m_imgsz,
                        conf=conf_alt,
                        device=cihaz_str,
                        half=use_fp16,
                        sinif_haritasi=sinif_haritasi,
                        tile_boyutu=ayarlar.sahi_tile_boyutu,
                        overlap=ayarlar.sahi_overlap,
                        tam_kare_dahil=True,
                    )
                    for im in grup_imgs
                ]
            grup_cikti = []
            for bas in range(0, len(grup_imgs), etkin_batch):
                alt_imgs = grup_imgs[bas : bas + etkin_batch]
                grup_cikti.extend(
                    tekli_model_batch_cikarim(
                        model,
                        alt_imgs,
                        imgsz=m_imgsz,
                        conf=conf_alt,
                        device=cihaz_str,
                        half=use_fp16,
                        sinif_haritasi=sinif_haritasi,
                    )
                )
            return grup_cikti

        boyut_gruplari: Dict[Tuple[int, int], List[int]] = {}
        for idx_im, im in enumerate(imgs):
            im_h, im_w = im.shape[:2]
            boyut_gruplari.setdefault((im_h, im_w), []).append(idx_im)

        if len(boyut_gruplari) == 1:
            (im_h, im_w) = next(iter(boyut_gruplari.keys()))
            sonuc = _tek_boyut_grubu_cikar(imgs, im_w, im_h)
        else:
            sonuc: List[List[Dict[str, Any]]] = [[] for _ in imgs]
            for (im_h, im_w), indeksler in boyut_gruplari.items():
                grup_imgs = [imgs[k] for k in indeksler]
                grup_tahmin = _tek_boyut_grubu_cikar(grup_imgs, im_w, im_h)
                for k, tah in zip(indeksler, grup_tahmin):
                    sonuc[k] = tah

        if sam_model is not None and ogretmen_modu:
            sonuc = [
                sam_kutu_sikilastir(sam_model, im, kutu_l, device=cihaz_str)
                for im, kutu_l in zip(imgs, sonuc)
            ]
        return sonuc

    try:
        kare_sayac_global = 0
        for grup_adi, grup_dosyalari in sekans_gruplari.items():
            if durdur_event is not None and durdur_event.is_set():
                break

            # Daha önce işlenmiş kareleri süz
            bekleyenler = [p for p in grup_dosyalari if not oturum.islenmis_mi(stem_haritasi[p][0])]
            if not bekleyenler:
                continue

            # Sekansın hafif meta listesini doldur (görüntü pikselleri bellekte tutulmaz!)
            sekans_kayitlari: List[Dict[str, Any]] = []
            for idx_b in range(0, len(bekleyenler), batch_size):
                if durdur_event is not None and durdur_event.is_set():
                    break
                if duraklat_event is not None:
                    duraklat_event.wait()
                    if durdur_event is not None and durdur_event.is_set():
                        break

                parca = bekleyenler[idx_b : idx_b + batch_size]
                futures_r = [reader_pool.submit(guvenli_resim_oku, str(p)) for p in parca]
                gecerli_itemler: List[Tuple[Path, np.ndarray]] = []
                for p, f in zip(parca, futures_r):
                    im = f.result()
                    if im is not None:
                        gecerli_itemler.append((p, im))

                if not gecerli_itemler:
                    continue

                imgs = [x[1] for x in gecerli_itemler]
                if model_pool is not None and model_sayisi > 1:
                    futs_m = [
                        model_pool.submit(
                            _model_batch_tahmin_et,
                            m_i,
                            imgs,
                            (roller[m_i] == "ogretmen") if ogretmen_ogrenci_aktif else True,
                        )
                        for m_i in range(model_sayisi)
                    ]
                    model_batch_tahminleri = [fm.result() for fm in futs_m]
                else:
                    model_batch_tahminleri = [_model_batch_tahmin_et(0, imgs, True)]

                for i_b, (r_path, im) in enumerate(gecerli_itemler):
                    h_img, w_img = im.shape[:2]
                    ph_vec = hizli_phash_vektor(im) if ayarlar.phash_dedup_aktif else None
                    per_model = [model_batch_tahminleri[m_i][i_b] for m_i in range(model_sayisi)]

                    if ogretmen_ogrenci_aktif:
                        ogrt_tahminler = [per_model[m] for m in ogrt_idx]
                        ogrt_agirlik = [tum_agirliklar[m] for m in ogrt_idx]
                        ogrt_adlar = [model_adlari[m] for m in ogrt_idx]
                        ogr_tahminler = [per_model[m] for m in ogr_idx]
                        ogr_agirlik = [tum_agirliklar[m] for m in ogr_idx]
                        ogr_adlar = [model_adlari[m] for m in ogr_idx]

                        ana_kutular = ensemble_kutulari_birlestir(
                            ogrt_tahminler,
                            model_sayisi=len(ogrt_idx),
                            iou_esigi=ayarlar.iou_eslesme_esigi,
                            min_esik=ayarlar.min_esik,
                            sifir_cezali=ayarlar.sifir_cezali,
                            model_agirliklari=ogrt_agirlik,
                            max_tespit_sayisi=ayarlar.max_tespit_sayisi,
                            model_adlari=ogrt_adlar,
                        )
                        ogr_kutular = ensemble_kutulari_birlestir(
                            ogr_tahminler,
                            model_sayisi=len(ogr_idx),
                            iou_esigi=ayarlar.iou_eslesme_esigi,
                            min_esik=ayarlar.min_esik,
                            sifir_cezali=False,
                            model_agirliklari=ogr_agirlik,
                            max_tespit_sayisi=0,
                            model_adlari=ogr_adlar,
                        )
                    else:
                        ana_kutular = ensemble_kutulari_birlestir(
                            per_model,
                            model_sayisi=model_sayisi,
                            iou_esigi=ayarlar.iou_eslesme_esigi,
                            min_esik=ayarlar.min_esik,
                            sifir_cezali=ayarlar.sifir_cezali,
                            model_agirliklari=tum_agirliklar,
                            max_tespit_sayisi=ayarlar.max_tespit_sayisi,
                            model_adlari=model_adlari,
                        )
                        ogr_kutular = []

                    rel_key, benzersiz_stem = stem_haritasi[r_path]
                    sekans_kayitlari.append({
                        "path": r_path,
                        "rel_key": rel_key,
                        "stem": benzersiz_stem,
                        "grup": grup_adi,
                        "img_w": w_img,
                        "img_h": h_img,
                        "kutular": ana_kutular,
                        "ogr_kutular": ogr_kutular,
                        "phash": ph_vec,
                    })

                    # Çıkarım ilerleme bildirimi (her batch sonrası kullanıcı canlı görsün)
                    ara_islenen = min(toplam_resim, islenen_toplam + len(sekans_kayitlari))
                    gecen_sn = max(0.001, time.time() - t_baslangic)
                    yapilan_yeni = max(1, (ara_islenen - atlanan_onceki_sayisi))
                    fps = yapilan_yeni / gecen_sn
                    kalan_sn = max(0, toplam_resim - ara_islenen) / max(fps, 0.1)
                    dak, sn = int(kalan_sn // 60), int(kalan_sn % 60)
                    kalan_str = f"{dak}d {sn}s" if dak > 0 else f"{sn}s"
                    yuzde = int((ara_islenen / toplam_resim) * 100)
                    if i_b == len(gecerli_itemler) - 1:
                        ilerleme(
                            ara_islenen,
                            toplam_resim,
                            f"%{yuzde} - [{grup_adi}] {r_path.name} ({fps:.1f} FPS | Kalan: ~{kalan_str})",
                            istatistik.copy(),
                        )

            # Sekans bitti (veya kullanıcı durdurdu): tamamlanan sekans kayıtlarına zamansal takip uygula & diske yaz
            if not sekans_kayitlari:
                continue

            if ayarlar.takip_aktif and len(sekans_kayitlari) >= 2:
                analizci = ZamansalYorungeAnalizcisi(
                    max_kopma_kare=ayarlar.max_kopma_kare,
                    min_esik=ayarlar.min_esik,
                )
                analizci.sekansi_zenginlestir(sekans_kayitlari)
            else:
                for sk in sekans_kayitlari:
                    sk.setdefault("yorunge_kopmasi", False)
                    sk.setdefault("onceki_kutular", [])
                    sk.setdefault("sonraki_kutular", [])

            onceki_phash = None
            onceki_kutular: List[Dict[str, Any]] = []

            for sk in sekans_kayitlari:
                r_path: Path = sk["path"]
                rel_key: str = sk["rel_key"]
                stem: str = sk["stem"]
                w_img: int = sk["img_w"]
                h_img: int = sk["img_h"]
                kutular: List[Dict[str, Any]] = sk["kutular"]
                ogr_kutular: List[Dict[str, Any]] = sk.get("ogr_kutular", [])
                yorunge_kopmasi = bool(sk.get("yorunge_kopmasi", False))
                hedef_resim_adi = f"{stem}{r_path.suffix}"

                # Tespit-farkındalı pHash tekrar kontrolü (yörünge kopması olan kareleri asla tekrar sayma)
                if (
                    ayarlar.phash_dedup_aktif
                    and not yorunge_kopmasi
                    and onceki_phash is not None
                    and tespit_farkindali_tekrar_mi(
                        sk.get("phash"), onceki_phash, kutular, onceki_kutular, esik=ayarlar.phash_esigi
                    )
                ):
                    istatistik["tekrar_elenen"] += 1
                    istatistik["atlanan"] += 1
                    istatistik["negatif"] = istatistik["atlanan"]
                    oturum.kayit_ekle(rel_key, "tekrar", stem, "phash_tekrar")
                    islenen_toplam += 1
                    istatistik["islenen"] = islenen_toplam
                    continue

                onceki_phash = sk.get("phash")
                onceki_kutular = kutular

                kova, sebep_kodu, aciklama, nihai_kutular = kare_karari_ver(
                    kutular,
                    ayarlar,
                    mod=etkin_mod,
                    ogr_tespitler=ogr_kutular,
                    yorunge_kopmasi=yorunge_kopmasi,
                    kare_indeks=kare_sayac_global,
                )
                kare_sayac_global += 1

                if yorunge_kopmasi and any(k.get("interpolasyon") for k in nihai_kutular):
                    istatistik["yorunge_kurtarilan"] += 1

                if kova == "emin":
                    h_img_p, h_lbl_p, h_meta_p = kova_yollari(cikis_path, "emin", hedef_resim_adi, stem)
                    istatistik["emin"] += 1
                    if ayarlar.gorselleri_kopyala:
                        writer_pool.submit(_hizli_kopyala, str(r_path), str(h_img_p))
                    writer_pool.submit(yolo_txt_yaz_ortak, h_lbl_p, nihai_kutular, w_img, h_img, ayarlar.min_esik)
                    writer_pool.submit(
                        meta_yaz,
                        h_meta_p,
                        {
                            "kutular": nihai_kutular,
                            "sebep_kodu": sebep_kodu,
                            "sebep_metin": aciklama,
                            "grup_anahtari": grup_adi,
                            "kaynak_yol": str(r_path),
                        },
                    )
                    istatistik["toplam_kutu"] += len(nihai_kutular)

                elif kova == "inceleme":
                    h_img_p, h_lbl_p, h_meta_p = kova_yollari(cikis_path, "inceleme", hedef_resim_adi, stem)
                    oncelik, _baslik, _renk = sebep_bilgisi_al(sebep_kodu)
                    istatistik["inceleme"] += 1
                    istatistik["supheli"] = istatistik["inceleme"]
                    if ayarlar.gorselleri_kopyala:
                        writer_pool.submit(_hizli_kopyala, str(r_path), str(h_img_p))
                    writer_pool.submit(yolo_txt_yaz_ortak, h_lbl_p, nihai_kutular, w_img, h_img, 0.0)
                    writer_pool.submit(
                        meta_yaz,
                        h_meta_p,
                        {
                            "kutular": nihai_kutular,
                            "sebep_kodu": sebep_kodu,
                            "sebep_metin": aciklama,
                            "oncelik": oncelik,
                            "onceki_kutular": sk.get("onceki_kutular", []),
                            "sonraki_kutular": sk.get("sonraki_kutular", []),
                            "grup_anahtari": grup_adi,
                            "kaynak_yol": str(r_path),
                            "mod": etkin_mod,
                        },
                    )
                    istatistik["toplam_kutu"] += len(nihai_kutular)

                elif kova == "negatif":
                    h_img_p, h_lbl_p, h_meta_p = kova_yollari(cikis_path, "negatif", hedef_resim_adi, stem)
                    istatistik["negatif_kaydedilen"] += 1
                    if ayarlar.gorselleri_kopyala:
                        writer_pool.submit(_hizli_kopyala, str(r_path), str(h_img_p))
                    writer_pool.submit(yolo_txt_yaz_ortak, h_lbl_p, [], w_img, h_img, 0.0)
                    writer_pool.submit(
                        meta_yaz,
                        h_meta_p,
                        {
                            "kutular": [],
                            "sebep_kodu": sebep_kodu,
                            "sebep_metin": aciklama,
                            "hard_negative": False,
                            "grup_anahtari": grup_adi,
                            "kaynak_yol": str(r_path),
                        },
                    )

                elif kova == "kolay_atlanan":
                    istatistik["kolay_atlanan"] += 1
                    istatistik["atlanan"] += 1
                    istatistik["negatif"] = istatistik["atlanan"]

                else:  # "atlanan"
                    istatistik["atlanan"] += 1
                    istatistik["negatif"] = istatistik["atlanan"]

                oturum.kayit_ekle(rel_key, kova, stem, sebep_kodu)
                islenen_toplam += 1
                istatistik["islenen"] = islenen_toplam

            # Sekans sonunda atomik oturum kaydı al (Resume güvencesi)
            oturum.kaydet()
            ilerleme(
                min(toplam_resim, islenen_toplam),
                toplam_resim,
                f"✓ Sekans tamamlandı [{grup_adi}]: {islenen_toplam}/{toplam_resim}",
                istatistik.copy(),
            )
    finally:
        try:
            reader_pool.shutdown(wait=False)
        except Exception:
            pass
        if model_pool is not None:
            try:
                model_pool.shutdown(wait=False)
            except Exception:
                pass
        writer_pool.shutdown(wait=True)
        oturum.kaydet()

        try:
            import ctypes
            import gc
            if "modeller" in locals() and modeller is not None:
                modeller.clear()
            if "sam_model" in locals() and sam_model is not None:
                sam_model = None
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            if os.name == "nt":
                ctypes.windll.psapi.EmptyWorkingSet(ctypes.windll.kernel32.GetCurrentProcess())
        except Exception:
            pass

    durduruldu = durdur_event is not None and durdur_event.is_set()
    istatistik["durduruldu"] = durduruldu

    if durduruldu:
        # KULLANICI EMEĞİNİ ASLA SİLME! session.json ve tamamlanan dosyalar korunur.
        ilerleme(
            islenen_toplam,
            toplam_resim,
            f"⏹️ Durduruldu — {islenen_toplam}/{toplam_resim} kare oturuma kaydedildi (Devam edilebilir)",
            istatistik.copy(),
        )
        log(
            f"[DURDURULDU] İşlem güvenli şekilde durduruldu. "
            f"{islenen_toplam}/{toplam_resim} kare korundu ve session.json güncellendi."
        )
    else:
        ilerleme(toplam_resim, toplam_resim, "%100 - Etiketleme Tamamlandı!", istatistik.copy())
        toplam_sure_sn = max(0.1, time.time() - t_baslangic)
        ort_fps = max(1, islenen_toplam - atlanan_onceki_sayisi) / toplam_sure_sn
        log(
            f"[TAMAMLANDI] Süre: {toplam_sure_sn:.1f}s ({ort_fps:.1f} FPS) | "
            f"Doğrulanan: {istatistik['emin']} | İnceleme: {istatistik['inceleme']} | "
            f"Negatif (Boş TXT): {istatistik['negatif_kaydedilen']} | "
            f"Yörünge Kurtarılan: {istatistik['yorunge_kurtarilan']} | "
            f"Tekrar Elenen: {istatistik['tekrar_elenen']} | Toplam Kutu: {istatistik['toplam_kutu']}"
        )

    return istatistik
