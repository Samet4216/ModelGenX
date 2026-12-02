"""ModelGenX - YOLO Modelleri Icin Otomatik Benchmark ve Agirliklandirma Modulu.

Verilen bir dogrulama (test/val) veri seti uzerinde modelleri cikarim yaptirarak
Ground Truth (gercek etiketler) ile karsilastirir:
- True Positive (TP): Dogru yakalanan nesneler
- False Positive (FP): Olmayan yerde uydurulan nesneler (Halisinasyon)
- False Negative (FN): Kacirilan nesneler
- Ortalama IoU: Kutu hassasiyeti
- Agirlik Skoru: F1-Skoru ve Halisinasyon Ceza faktoru ile hesaplanan 0.1 - 1.0 arasi agirlik
"""

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from etiket_islemleri.frame_etiketle_takip import (
    etkin_imgsz_hesapla,
    tekli_model_batch_cikarim,
)
from ortak.gorsel import guvenli_resim_oku


def kutu_iou(k1: Tuple[float, float, float, float], k2: Tuple[float, float, float, float]) -> float:
    """[x1, y1, x2, y2] formatinda iki kutu arasi IoU."""
    xA = max(k1[0], k2[0])
    yA = max(k1[1], k2[1])
    xB = min(k1[2], k2[2])
    yB = min(k1[3], k2[3])

    kesisim = max(0.0, xB - xA) * max(0.0, yB - yA)
    if kesisim <= 0.0:
        return 0.0

    a1 = max(0.0, k1[2] - k1[0]) * max(0.0, k1[3] - k1[1])
    a2 = max(0.0, k2[2] - k2[0]) * max(0.0, k2[3] - k2[1])
    birlesim = a1 + a2 - kesisim
    return (kesisim / birlesim) if birlesim > 0 else 0.0


def yolo_gt_oku(txt_yolu: Path, img_w: int, img_h: int) -> List[Dict]:
    """YOLO ground truth txt dosyasini xyxy piksel koordinatlarina donusturur."""
    gt_kutular = []
    if not txt_yolu.is_file() or img_w <= 0 or img_h <= 0:
        return gt_kutular

    try:
        with open(str(txt_yolu), "r", encoding="utf-8") as f:
            for satir in f:
                satir = satir.strip()
                if not satir:
                    continue
                parcalar = satir.split()
                if len(parcalar) >= 5:
                    cls_id = int(float(parcalar[0]))
                    xc = float(parcalar[1]) * img_w
                    yc = float(parcalar[2]) * img_h
                    w = float(parcalar[3]) * img_w
                    h = float(parcalar[4]) * img_h
                    x1 = xc - (w / 2.0)
                    y1 = yc - (h / 2.0)
                    x2 = xc + (w / 2.0)
                    y2 = yc + (h / 2.0)
                    gt_kutular.append({
                        "cls": cls_id,
                        "xyxy": [x1, y1, x2, y2],
                    })
    except Exception:
        pass
    return gt_kutular


@dataclass
class ModelBenchmarkSonucu:
    model_yolu: str
    model_adi: str
    tp: int = 0
    fp: int = 0  # Halisinasyon
    fn: int = 0  # Kacirilan
    toplam_gt: int = 0
    precision: float = 0.0
    recall: float = 0.0
    f1: float = 0.0
    ortalama_iou: float = 0.0
    onerilen_agirlik: float = 1.0
    durum_ozeti: str = ""


def test_setini_kesfet(test_dizini: Path) -> List[Tuple[Path, Optional[Path]]]:
    """Verilen dizinde gorselleri ve eslesen YOLO .txt etiketlerini bulur.
    Desteklenen yapilar:
    1. images/ ve labels/ alt klasorleri
    2. Gorsel ve txt ayni klasorde
    """
    img_exts = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
    bulunanlar: List[Tuple[Path, Optional[Path]]] = []

    tum_resimler = [
        p for p in test_dizini.rglob("*")
        if p.is_file() and p.suffix.lower() in img_exts
    ]

    for img_p in tum_resimler:
        lbl_p = None
        # Olasilik 1: labels altinda
        parcalar = list(img_p.parts)
        if "images" in parcalar:
            idx = len(parcalar) - 1 - parcalar[::-1].index("images")
            parcalar[idx] = "labels"
            olasi = Path(*parcalar).with_suffix(".txt")
            if olasi.is_file():
                lbl_p = olasi

        # Olasilik 2: ayni dizinde .txt
        if lbl_p is None:
            olasi = img_p.with_suffix(".txt")
            if olasi.is_file():
                lbl_p = olasi

        bulunanlar.append((img_p, lbl_p))

    return bulunanlar


def modelleri_degerlendir_ve_puanla(
    model_yollari: List[str],
    test_dizini: str,
    iou_esigi: float = 0.45,
    conf_esigi: float = 0.25,
    cihaz: str = "auto",
    ilerleme_cb: Optional[Callable[[int, int, str], None]] = None,
    log_cb: Optional[Callable[[str], None]] = None,
) -> Dict[str, ModelBenchmarkSonucu]:
    """Test veri setinde modelleri sinayarak her model icin halisinasyon ve basari puanini cikarir."""
    log = log_cb or (lambda msg: None)
    ilerleme = ilerleme_cb or (lambda tamam, top, msg: None)

    test_path = Path(test_dizini)
    ciftler = test_setini_kesfet(test_path)
    if not ciftler:
        raise ValueError(f"Seçilen test klasöründe görsel bulunamadı: {test_dizini}")

    toplam_gorsel = len(ciftler)
    log(f"[BENCHMARK] Test seti tarandı: {toplam_gorsel} görsel tespit edildi.")

    # GPU / CPU tespiti
    is_cuda = torch.cuda.is_available() and cihaz != "cpu"
    device_str = "cuda" if is_cuda else "cpu"

    sonuclar: Dict[str, ModelBenchmarkSonucu] = {}

    for m_i, m_yol in enumerate(model_yollari):
        m_name = Path(m_yol).name
        log(f"[BENCHMARK] Model {m_i+1}/{len(model_yollari)} test ediliyor: {m_name}")
        ilerleme(m_i, len(model_yollari), f"Model {m_i+1}/{len(model_yollari)} yükleniyor: {m_name}")

        try:
            model = YOLO(m_yol)
            if is_cuda:
                model.to("cuda")
        except Exception as e:
            log(f"[HATA] Model yüklenemedi: {m_name} -> {e}")
            sonuclar[m_yol] = ModelBenchmarkSonucu(
                model_yolu=m_yol,
                model_adi=m_name,
                onerilen_agirlik=0.5,
                durum_ozeti="Yükleme Hatası (Varsayılan 0.5)",
            )
            continue

        log(f"[BENCHMARK] {m_name} görsellerin orijinal boyut/en-boy formunda test ediliyor...")

        tp = 0
        fp = 0
        fn = 0
        toplam_gt = 0
        iou_toplami = 0.0
        eslesen_kutu_sayisi = 0

        # Her resmi modelden gecirip GT ile karsilastir
        for img_idx, (img_p, lbl_p) in enumerate(ciftler):
            # Canlı İlerleme Bildirimi (Her 5 görselde bir veya ilk/son görselde)
            if img_idx % 5 == 0 or img_idx == len(ciftler) - 1:
                yuzde = int(((img_idx + 1) / len(ciftler)) * 100)
                ilerleme(
                    m_i, len(model_yollari),
                    f"Model {m_i+1}/{len(model_yollari)} ({m_name}) - Görsel {img_idx+1}/{len(ciftler)} (%{yuzde})"
                )

            img = guvenli_resim_oku(str(img_p))
            if img is None:
                continue
            h, w = img.shape[:2]

            # GT Kutulari
            gt_kutular = yolo_gt_oku(lbl_p, w, h) if lbl_p else []
            toplam_gt += len(gt_kutular)

            # Model Tahmini (Görselin orijinal boyut ve en-boy formu ile)
            hedef_imgsz = etkin_imgsz_hesapla("original", None, w, h)
            try:
                tahminler = tekli_model_batch_cikarim(
                    model,
                    [img],
                    imgsz=hedef_imgsz,
                    conf=conf_esigi,
                    device=device_str,
                    half=is_cuda,
                    sinif_haritasi={},
                )[0]
            except Exception:
                tahminler = []

            # GT vs Tahmin Eslestirmesi (Greedy IoU Matching)
            gt_eslesme = [False] * len(gt_kutular)
            tahmin_eslesme = [False] * len(tahminler)

            # En yuksek IoU'lara gore esle
            for t_idx, tah in enumerate(tahminler):
                en_iyi_iou = 0.0
                en_iyi_gt_idx = -1
                for g_idx, gt in enumerate(gt_kutular):
                    if gt_eslesme[g_idx]:
                        continue
                    cur_iou = kutu_iou(tah["xyxy"], gt["xyxy"])
                    if cur_iou > en_iyi_iou:
                        en_iyi_iou = cur_iou
                        en_iyi_gt_idx = g_idx

                if en_iyi_iou >= iou_esigi and en_iyi_gt_idx >= 0:
                    gt_eslesme[en_iyi_gt_idx] = True
                    tahmin_eslesme[t_idx] = True
                    tp += 1
                    iou_toplami += en_iyi_iou
                    eslesen_kutu_sayisi += 1
                else:
                    # Model uydurdu (Halisinasyon / False Positive)
                    fp += 1

            # Kacirilanlar (Model bulamadi / False Negative)
            for g_idx in range(len(gt_kutular)):
                if not gt_eslesme[g_idx]:
                    fn += 1

        # Temizlik
        del model
        if is_cuda:
            torch.cuda.empty_cache()

        # Metrikler
        precision = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = (tp / (tp + fn)) if (tp + fn) > 0 else (1.0 if toplam_gt == 0 and fp == 0 else 0.0)
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        ort_iou = (iou_toplami / eslesen_kutu_sayisi) if eslesen_kutu_sayisi > 0 else 0.0

        # Muhendislik Puanlama Formulasyonu:
        # Precision (Halisinasyon olmamasi) kritik derecede onemli oldugu icin agirligi yuksek tutulur.
        # Formul: Temel Skoru F1 ve Precision belirler, ortalama IoU ince ayar verir.
        kalite_skoru = (0.50 * f1) + (0.35 * precision) + (0.15 * ort_iou)
        # 0.10 ile 1.00 arasinda olcekle ve yuvarla
        onerilen_agirlik = max(0.10, min(1.00, round(kalite_skoru, 2)))

        ozet = f"F1: %{f1*100:.1f} | Halüsinasyon (FP): {fp} | İsabet (TP): {tp}"
        log(f"[BENCHMARK] {m_name} -> {ozet} | Önerilen Ağırlık: {onerilen_agirlik}")

        sonuclar[m_yol] = ModelBenchmarkSonucu(
            model_yolu=m_yol,
            model_adi=m_name,
            tp=tp,
            fp=fp,
            fn=fn,
            toplam_gt=toplam_gt,
            precision=precision,
            recall=recall,
            f1=f1,
            ortalama_iou=ort_iou,
            onerilen_agirlik=onerilen_agirlik,
            durum_ozeti=ozet,
        )

    ilerleme(len(model_yollari), len(model_yollari), "Benchmark tamamlandı!")
    return sonuclar
