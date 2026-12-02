"""Canlı Video Üzerinde Tekil Model İzleme ve Çift Model Hakemli Karşılaştırma Motoru.

Bu modül:
1. Tek model aktifse: Modeli videoda tek ekranda canlı analiz ve telemetriyle oynatır.
2. İki model aktifse: İki modeli tek videoda senkronize karşılaştırır.
3. Fikir ayrılığı (anlaşmazlık) anlarında videoyu OTOMATİK DURAKLATIR.
4. Kullanıcı doğru kutuya veya boşluğa tıklayarak hakemlik yapar:
   - Model A kutusuna tıklanırsa: Model A +1.0 ödül, Model B ağırlıklı ceza.
   - Model B kutusuna tıklanırsa: Model B +1.0 ödül, Model A ağırlıklı ceza.
   - Boşluğa tıklanırsa: İkisi de hatalı kabul edilir; güven oranlarına göre her iki model de ceza yer.
5. Analiz bitiminde sonuçları kıyaslar ve video klasörüne yüksek çözünürlüklü detaylı PNG raporu kaydeder.
"""

from __future__ import annotations

import ctypes
import math
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from etiket_islemleri.model_karsilastir_rapor import karsilastirma_raporu_olustur
from ortak.log import gunluk_yaz


def _modeli_yukle(yol: str | Path, cihaz: str):
    from ultralytics import YOLO
    model = YOLO(str(yol))
    try:
        model.to(cihaz)
    except Exception:
        pass
    return model


def _kutu_iou(box1: List[float], box2: List[float]) -> float:
    """[x1, y1, x2, y2] formatındaki iki kutu arasındaki IoU oranını hesaplar."""
    xA = max(box1[0], box2[0])
    yA = max(box1[1], box2[1])
    xB = min(box1[2], box2[2])
    yB = min(box1[3], box2[3])

    inter = max(0.0, xB - xA) * max(0.0, yB - yA)
    if inter <= 0.0:
        return 0.0

    area1 = max(0.0, box1[2] - box1[0]) * max(0.0, box1[3] - box1[1])
    area2 = max(0.0, box2[2] - box2[0]) * max(0.0, box2[3] - box2[1])
    union = area1 + area2 - inter
    return (inter / union) if union > 0 else 0.0


def _kutu_geometri(box: List[float]) -> Tuple[float, float, float, float, float, float]:
    """Kutunun `(cx, cy, genislik, yukseklik, kosegen, alan)` geometrik özetini döner."""
    x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
    w = max(0.0, abs(x2 - x1))
    h = max(0.0, abs(y2 - y1))
    cx = (x1 + x2) * 0.5
    cy = (y1 + y2) * 0.5
    diag = math.hypot(w, h)
    area = w * h
    return cx, cy, w, h, diag, area


def _kutu_ios(box1: List[float], box2: List[float]) -> float:
    """Kesişimin küçük kutu alanına oranını (Intersection over Smaller) hesaplar."""
    x1_a, y1_a, x2_a, y2_a = min(box1[0], box1[2]), min(box1[1], box1[3]), max(box1[0], box1[2]), max(box1[1], box1[3])
    x1_b, y1_b, x2_b, y2_b = min(box2[0], box2[2]), min(box2[1], box2[3]), max(box2[0], box2[2]), max(box2[1], box2[3])
    xA = max(x1_a, x1_b)
    yA = max(y1_a, y1_b)
    xB = min(x2_a, x2_b)
    yB = min(y2_a, y2_b)
    inter = max(0.0, xB - xA) * max(0.0, yB - yA)
    if inter <= 0.0:
        return 0.0
    area1 = max(0.0, x2_a - x1_a) * max(0.0, y2_a - y1_a)
    area2 = max(0.0, x2_b - x1_b) * max(0.0, y2_b - y1_b)
    kucuk = min(area1, area2)
    return (inter / kucuk) if kucuk > 0.0 else 0.0


def _kutu_kenar_boslugu(box1: List[float], box2: List[float]) -> float:
    """İki kutunun kenarları arasındaki en kısa Öklid boşluğunu piksel cinsinden döner."""
    x1_a, y1_a, x2_a, y2_a = min(box1[0], box1[2]), min(box1[1], box1[3]), max(box1[0], box1[2]), max(box1[1], box1[3])
    x1_b, y1_b, x2_b, y2_b = min(box2[0], box2[2]), min(box2[1], box2[3]), max(box2[0], box2[2]), max(box2[1], box2[3])
    dx = max(0.0, max(x1_a, x1_b) - min(x2_a, x2_b))
    dy = max(0.0, max(y1_a, y1_b) - min(y2_a, y2_b))
    return math.hypot(dx, dy)


def _kutu_norm_mesafe(
    box: List[float],
    ref_box: List[float],
    frame_w: int,
    frame_h: int,
) -> Tuple[float, float, float]:
    """Merkezler arası `(piksel_mesafe, kare_kosegen_norm, hedef_olcekli_norm)` döner."""
    cx1, cy1, _, _, _, _ = _kutu_geometri(box)
    cx2, cy2, _, _, ref_diag, _ = _kutu_geometri(ref_box)
    d_px = math.hypot(cx1 - cx2, cy1 - cy2)
    frame_diag = max(1.0, math.hypot(float(frame_w), float(frame_h)))
    d_norm = min(1.0, d_px / frame_diag)
    d_rel = min(1.0, d_px / max(30.0, 3.0 * ref_diag))
    return d_px, d_norm, d_rel


def _kutular_ayni_hedef_mi(
    box1: List[float],
    box2: List[float],
    frame_w: int = 1280,
    frame_h: int = 720,
) -> bool:
    """Örtüşen, iç içe veya aynı uçağa çok yakın çizilmiş kutuları aynı hedef kabul eder."""
    iou = _kutu_iou(box1, box2)
    if iou >= 0.20:
        return True

    cx1, cy1, _, _, diag1, area1 = _kutu_geometri(box1)
    cx2, cy2, _, _, diag2, area2 = _kutu_geometri(box2)
    ios = _kutu_ios(box1, box2)
    area_ratio = max(area1, area2) / max(1.0, min(area1, area2))
    if area_ratio > 9.0:
        return False
    if ios >= 0.45:
        return True

    d_px = math.hypot(cx1 - cx2, cy1 - cy2)
    frame_diag = max(1.0, math.hypot(float(frame_w), float(frame_h)))
    d_norm = d_px / frame_diag
    max_diag = max(diag1, diag2, 1.0)
    gap = _kutu_kenar_boslugu(box1, box2)
    if d_norm <= 0.055 and d_px <= 0.90 * max_diag and gap <= 0.35 * max_diag:
        return True
    return False


def _kutulari_esle(
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    iou_esigi: float = 0.20,
    frame_w: int = 1280,
    frame_h: int = 720,
) -> Tuple[List[Tuple[Dict[str, Any], Dict[str, Any]]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """İki modelin kutularını simetrik 1-e-1 eşler; (ortak_ciftler, yalniz_a, yalniz_b) döner."""
    adaylar: List[Tuple[float, float, float, int, int]] = []
    for i, a in enumerate(boxes_a):
        for j, b in enumerate(boxes_b):
            iou = _kutu_iou(a["xyxy"], b["xyxy"])
            ios = _kutu_ios(a["xyxy"], b["xyxy"])
            _, d_norm, _ = _kutu_norm_mesafe(a["xyxy"], b["xyxy"], frame_w, frame_h)
            if iou >= iou_esigi or _kutular_ayni_hedef_mi(a["xyxy"], b["xyxy"], frame_w, frame_h):
                adaylar.append((iou, ios, -d_norm, i, j))

    adaylar.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    kullanilan_a = set()
    kullanilan_b = set()
    eslesenler: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []

    for _, _, _, i, j in adaylar:
        if i in kullanilan_a or j in kullanilan_b:
            continue
        kullanilan_a.add(i)
        kullanilan_b.add(j)
        eslesenler.append((boxes_a[i], boxes_b[j]))

    yalniz_a = [boxes_a[i] for i in range(len(boxes_a)) if i not in kullanilan_a]
    yalniz_b = [boxes_b[j] for j in range(len(boxes_b)) if j not in kullanilan_b]
    return eslesenler, yalniz_a, yalniz_b


def _tek_ekstra_sikica_ust_uste_mi(
    ekstra_box: Dict[str, Any],
    karsi_boxes: List[Dict[str, Any]],
) -> bool:
    """Aynı hedef üzerinde sıkıca üst üste binmiş tek ekstra kutuyu tespit eder."""
    xy_e = ekstra_box["xyxy"]
    _, _, _, _, _, area_e = _kutu_geometri(xy_e)
    for kb in karsi_boxes:
        xy_k = kb["xyxy"]
        if _kutu_iou(xy_e, xy_k) >= 0.30:
            return True
        ios = _kutu_ios(xy_e, xy_k)
        _, _, _, _, _, area_k = _kutu_geometri(xy_k)
        area_ratio = max(area_e, area_k) / max(1.0, min(area_e, area_k))
        if ios >= 0.60 and area_ratio <= 4.0:
            return True
    return False


def _fikir_ayriligi_analizi(
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    frame_w: int = 1280,
    frame_h: int = 720,
    alt_boxes_a: Optional[List[Dict[str, Any]]] = None,
    alt_boxes_b: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Aynı uçağı seçen kutuları (güven puanı %25 veya %80 olsun fark etmeksizin) ortak mutabakat sayar;

    yalnızca gerçekten kaçırılan veya farklı yerlere çizilen kutularda hakemi çağırır.
    """
    nA = len(boxes_a)
    nB = len(boxes_b)

    if nA == 0 and nB == 0:
        return {
            "ayrilik_var": False,
            "sebep": "mutabakat_bos",
            "yakin_gecildi": False,
            "eslesenler": [],
            "yalniz_a": [],
            "yalniz_b": [],
        }

    # 1. Aynı Uçak Kontrolü (Güven Skoru Farkına Bakılmaksızın):
    # Bir model %25 ile, diğeri %75 ile görmüş olsa bile eğer ikisi de aynı uçağı
    # aynı sınırlar/konum ile seçiyorsa bu durum ORTAKTIR; hakem çağrılmaz, geçilir.
    if nA > 0 and nB == 0 and alt_boxes_b:
        eslesen_alt, _, _ = _kutulari_esle(boxes_a, alt_boxes_b, iou_esigi=0.20, frame_w=frame_w, frame_h=frame_h)
        if len(eslesen_alt) == nA:
            return {
                "ayrilik_var": False,
                "sebep": "ayni_ucak_ortak_tahmin",
                "yakin_gecildi": True,
                "eslesenler": eslesen_alt,
                "yalniz_a": [],
                "yalniz_b": [],
            }

    if nB > 0 and nA == 0 and alt_boxes_a:
        eslesen_alt, _, _ = _kutulari_esle(alt_boxes_a, boxes_b, iou_esigi=0.20, frame_w=frame_w, frame_h=frame_h)
        if len(eslesen_alt) == nB:
            return {
                "ayrilik_var": False,
                "sebep": "ayni_ucak_ortak_tahmin",
                "yakin_gecildi": True,
                "eslesenler": eslesen_alt,
                "yalniz_a": [],
                "yalniz_b": [],
            }

    # 2. Gerçekten Kaçırma / Tek Taraflı Durum:
    # Diğer model o bölgede alt eşikte dahi (%18+) hiçbir şey görmediyse bu gerçek bir ayrılıktır.
    if nA > 0 and nB == 0:
        return {
            "ayrilik_var": True,
            "sebep": "tek_taraf_a",
            "yakin_gecildi": False,
            "eslesenler": [],
            "yalniz_a": list(boxes_a),
            "yalniz_b": [],
        }

    if nB > 0 and nA == 0:
        return {
            "ayrilik_var": True,
            "sebep": "tek_taraf_b",
            "yakin_gecildi": False,
            "eslesenler": [],
            "yalniz_a": [],
            "yalniz_b": list(boxes_b),
        }

    # 3. İki model de ana eşikte kutu bulduysa: Aynı uçak üzerindeler mi?
    eslesenler, yalniz_a, yalniz_b = _kutulari_esle(
        boxes_a, boxes_b, iou_esigi=0.20, frame_w=frame_w, frame_h=frame_h
    )
    if not yalniz_a and not yalniz_b:
        tam_mi = all(_kutu_iou(a["xyxy"], b["xyxy"]) >= 0.50 for a, b in eslesenler)
        return {
            "ayrilik_var": False,
            "sebep": "tam_mutabakat" if tam_mi else "yakin_mutabakat",
            "yakin_gecildi": (not tam_mi),
            "eslesenler": eslesenler,
            "yalniz_a": [],
            "yalniz_b": [],
        }

    # Aynı uçağa ekstra bir kutu yapışmışsa (sıkıca üst üste)
    if (
        len(yalniz_a) == 1
        and len(yalniz_b) == 0
        and _tek_ekstra_sikica_ust_uste_mi(yalniz_a[0], boxes_b)
    ) or (
        len(yalniz_b) == 1
        and len(yalniz_a) == 0
        and _tek_ekstra_sikica_ust_uste_mi(yalniz_b[0], boxes_a)
    ):
        return {
            "ayrilik_var": False,
            "sebep": "yakin_ust_uste",
            "yakin_gecildi": True,
            "eslesenler": eslesenler,
            "yalniz_a": yalniz_a,
            "yalniz_b": yalniz_b,
        }

    # Kutular tamamen farklı yerlerde (biri uçak diğeri bayrak/direk veya ekstra sahte kutular var)
    return {
        "ayrilik_var": True,
        "sebep": "farkli_kutular",
        "yakin_gecildi": False,
        "eslesenler": eslesenler,
        "yalniz_a": yalniz_a,
        "yalniz_b": yalniz_b,
    }


def _kutu_icerisinde_mi(x: int, y: int, xyxy: List[float], padding: int = 0) -> bool:
    """Verilen (x, y) piksel koordinatının (opsiyonel pay ile) [x1, y1, x2, y2] kutusu içinde olup olmadığını döner."""
    x1, y1, x2, y2 = xyxy
    return (
        (min(x1, x2) - padding <= x <= max(x1, x2) + padding)
        and (min(y1, y2) - padding <= y <= max(y1, y2) + padding)
    )


def _ascii_pencere_adi(metin: str) -> str:
    """OpenCV HighGUI Win32 pencere başlığında çift pencere (mojibake) oluşmaması için saf ASCII döner."""
    cevir = str.maketrans({
        "ç": "c", "Ç": "C",
        "ğ": "g", "Ğ": "G",
        "ı": "i", "İ": "I",
        "ö": "o", "Ö": "O",
        "ş": "s", "Ş": "S",
        "ü": "u", "Ü": "U",
        "—": "-", "–": "-",
    })
    donusen = str(metin).translate(cevir)
    saf = "".join(ch if 32 <= ord(ch) < 128 else " " for ch in donusen)
    temiz = " ".join(saf.split())
    return temiz or "ModelGenX Video"


def _ekran_boyutu_al() -> Tuple[int, int]:
    """Aktif ana monitörün (genislik, yukseklik) piksel boyutunu çift sayı olarak döner."""
    w, h = 1280, 720
    if os.name == "nt":
        try:
            user32 = ctypes.windll.user32
            sw = int(user32.GetSystemMetrics(0) or 0)
            sh = int(user32.GetSystemMetrics(1) or 0)
            if sw >= 640 and sh >= 480:
                w, h = sw, sh
        except Exception:
            pass
    w = w if w % 2 == 0 else w - 1
    h = h if h % 2 == 0 else h - 1
    return max(640, w), max(480, h)


def _letterbox_yerlestir(
    frame: np.ndarray,
    hedef_w: int,
    hedef_h: int,
) -> Tuple[np.ndarray, float, int, int]:
    """Kareyi en-boy oranını koruyarak hedef tuvale ortalar; `(tuval, olcek, offset_x, offset_y)` döner."""
    fh, fw = frame.shape[:2]
    tw = max(2, int(hedef_w))
    th = max(2, int(hedef_h))
    if fw <= 0 or fh <= 0:
        return np.zeros((th, tw, 3), dtype=np.uint8), 1.0, 0, 0

    olcek = min(tw / float(fw), th / float(fh))
    yeni_w = max(1, min(tw, int(round(fw * olcek))))
    yeni_h = max(1, min(th, int(round(fh * olcek))))
    off_x = (tw - yeni_w) // 2
    off_y = (th - yeni_h) // 2

    interp = cv2.INTER_AREA if olcek < 1.0 else cv2.INTER_LINEAR
    yeniden = cv2.resize(frame, (yeni_w, yeni_h), interpolation=interp)

    if yeni_w == tw and yeni_h == th:
        return yeniden, float(olcek), 0, 0

    tuval = np.zeros((th, tw, 3), dtype=np.uint8)
    tuval[off_y : off_y + yeni_h, off_x : off_x + yeni_w] = yeniden
    return tuval, float(olcek), off_x, off_y


def _pencereyi_tam_ekran_one_getir(pencere_baslik: str) -> None:
    """OpenCV penceresini engellemesiz tam ekran açar ve yalnızca bir kez öne getirir (Topmost kalmaz)."""
    try:
        cv2.setWindowProperty(pencere_baslik, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    except Exception:
        pass
    if os.name == "nt":
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.FindWindowW(None, str(pencere_baslik))
            if hwnd:
                user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0003)  # HWND_TOPMOST
                user32.ShowWindow(hwnd, 5)  # SW_SHOW
                user32.BringWindowToTop(hwnd)
                user32.SetForegroundWindow(hwnd)
                user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0003)  # HWND_NOTOPMOST
        except Exception:
            pass
    else:
        try:
            cv2.setWindowProperty(pencere_baslik, cv2.WND_PROP_TOPMOST, 0)
        except Exception:
            pass


def _kutu_merkez_uzaklik(mx: int, my: int, xyxy: List[float]) -> float:
    cx = (xyxy[0] + xyxy[2]) * 0.5
    cy = (xyxy[1] + xyxy[3]) * 0.5
    return float((mx - cx) ** 2 + (my - cy) ** 2)


def _hakem_tiklama_karari(
    mx: int,
    my: int,
    disp_boxes_a: List[Dict[str, Any]],
    disp_boxes_b: List[Dict[str, Any]],
    sol_model_adi: str = "Model A",
    sag_model_adi: str = "Model B",
    kucuk_kutu_padding: int = 4,
) -> Tuple[str, str, Optional[List[int]], Optional[int]]:
    """İç içe kutularda en küçük alanlıyı önceliklendirerek tıklama kararını ve kutu indeksini döner."""
    tum_kutular: List[Tuple[str, str, int, Dict[str, Any]]] = []
    for idx, b in enumerate(disp_boxes_a):
        tum_kutular.append(("A", sol_model_adi, int(b.get("orig_idx", idx)), b))
    for idx, b in enumerate(disp_boxes_b):
        tum_kutular.append(("B", sag_model_adi, int(b.get("orig_idx", idx)), b))

    def _etiket_olustur(kod: str, ad: str, conf: float) -> str:
        toplam = len(disp_boxes_a) if kod == "A" else len(disp_boxes_b)
        ekstra = toplam - 1
        ek = f" (+{ekstra} ekstra)" if ekstra > 0 else ""
        return f"[{kod}] {ad} %{int(round(conf * 100))}{ek}"

    # Aşama 1: Tam kutu içi (padding=0) — birden fazla eşleşmede EN KÜÇÜK ALAN kazanır
    adaylar: List[Tuple[float, float, str, str, float, List[int], int]] = []
    for kod, ad, orig_idx, b in tum_kutular:
        xy = b["xyxy"]
        if _kutu_icerisinde_mi(mx, my, xy, padding=0):
            alan = max(1.0, abs(float(xy[2]) - float(xy[0])) * abs(float(xy[3]) - float(xy[1])))
            uzak = _kutu_merkez_uzaklik(mx, my, xy)
            adaylar.append((alan, uzak, kod, ad, float(b.get("conf", 0.0)), [int(v) for v in xy], orig_idx))

    if adaylar:
        _, _, secilen, ad, conf, kutu_xy, secilen_idx = min(adaylar, key=lambda item: (item[0], item[1]))
        return (secilen, _etiket_olustur(secilen, ad, conf), kutu_xy, secilen_idx)

    # Aşama 2: Küçük hedefler (<32 px kenar) için hafif tıklama payı (padding=kucuk_kutu_padding)
    if kucuk_kutu_padding > 0:
        minik_adaylar: List[Tuple[float, float, str, str, float, List[int], int]] = []
        for kod, ad, orig_idx, b in tum_kutular:
            xy = b["xyxy"]
            kenar_min = min(abs(float(xy[2]) - float(xy[0])), abs(float(xy[3]) - float(xy[1])))
            if kenar_min < 32.0 and _kutu_icerisinde_mi(mx, my, xy, padding=kucuk_kutu_padding):
                alan = max(1.0, abs(float(xy[2]) - float(xy[0])) * abs(float(xy[3]) - float(xy[1])))
                uzak = _kutu_merkez_uzaklik(mx, my, xy)
                minik_adaylar.append((alan, uzak, kod, ad, float(b.get("conf", 0.0)), [int(v) for v in xy], orig_idx))

        if minik_adaylar:
            _, _, secilen, ad, conf, kutu_xy, secilen_idx = min(minik_adaylar, key=lambda item: (item[0], item[1]))
            return (secilen, _etiket_olustur(secilen, ad, conf), kutu_xy, secilen_idx)

    # Aşama 3: Kutuların dışındaki herhangi bir nokta -> Boşluk (yanlış alarmlara ceza)
    if disp_boxes_a and disp_boxes_b:
        bos_etiket = "Bosluk (Ikisi de Yanlis)"
    elif disp_boxes_a:
        bos_etiket = f"Bosluk ({sol_model_adi} Yanlis Alarm)"
    elif disp_boxes_b:
        bos_etiket = f"Bosluk ({sag_model_adi} Yanlis Alarm)"
    else:
        bos_etiket = "Bosluk"
    return ("IKISI_DE_HATALI", bos_etiket, None, None)


MAX_KARE_CEZA = 8.0


def _conf_siddet(conf: float) -> float:
    """Güven skorunu doğrusal olmayan şiddet çarpanına dönüştürür."""
    c = max(0.0, min(1.0, float(conf)))
    if c < 0.45:
        return 0.50 + 0.80 * c
    if c < 0.70:
        return 0.86 + 1.80 * (c - 0.45)
    if c < 0.85:
        return 1.31 + 3.60 * (c - 0.70)
    return 1.85 + 5.00 * (c - 0.85)


def _dogru_kutu_odulu(conf: float) -> float:
    """Seçilen doğru kutu için güvenle ölçeklenen ödül puanı (`1.00..1.30`) döner."""
    c = max(0.0, min(1.0, float(conf)))
    return round(1.0 + 0.30 * c, 2)


def _tek_yanlis_kutu_cezasi(
    kutu: Dict[str, Any],
    gercek_kutu: List[float],
    frame_w: int,
    frame_h: int,
) -> Dict[str, float]:
    """Tek bir yanlış kutuyu güven, (1 - IoU) ve gerçek kutuya uzaklık bileşenleriyle cezalandırır."""
    c_baz = _conf_siddet(kutu.get("conf", 0.5))
    iou = _kutu_iou(kutu["xyxy"], gercek_kutu)
    _, d_norm, d_rel = _kutu_norm_mesafe(kutu["xyxy"], gercek_kutu, frame_w, frame_h)
    uzaklik_faktor = 0.55 * d_norm + 0.45 * d_rel
    conf_ceza = c_baz * 0.45
    iou_ceza = c_baz * 0.40 * (1.0 - iou)
    uzaklik_ceza = c_baz * 0.55 * uzaklik_faktor
    toplam = conf_ceza + iou_ceza + uzaklik_ceza
    return {
        "toplam": toplam,
        "conf_ceza": conf_ceza,
        "iou_ceza": iou_ceza,
        "uzaklik_ceza": uzaklik_ceza,
        "iou": iou,
        "d_norm": d_norm,
    }


def _bos_kare_yanlis_alarm_cezasi(boxes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Boş sahne (hakem boşluğa tıkladı) için kutusuz tarafa 0, kutu çizen tarafa yanlış alarm cezası verir."""
    if not boxes:
        return {
            "ceza": 0.0,
            "ceza_adet": 0,
            "yanlis_kutu": 0,
            "etiket": "temiz",
        }

    ham_ceza = sum(_conf_siddet(b.get("conf", 0.5)) * 1.15 for b in boxes)
    toplam = round(min(MAX_KARE_CEZA, ham_ceza), 2)
    max_c = int(round(max(float(b.get("conf", 0.0)) for b in boxes) * 100))
    etiket = f"{len(boxes)} kutu %{max_c}" if len(boxes) > 1 else f"%{max_c}"
    return {
        "ceza": toplam,
        "ceza_adet": 1,
        "yanlis_kutu": len(boxes),
        "etiket": etiket,
    }


def _rakip_model_cezala(
    boxes_rakip: List[Dict[str, Any]],
    gercek_kutu: List[float],
    frame_w: int,
    frame_h: int,
) -> Dict[str, Any]:
    """Rakip modelin tüm kutularını seçilen gerçek kutuya göre IoU, uzaklık, kaçırma ve ekstra kutuyla puanlar."""
    if not boxes_rakip:
        return {
            "ceza": 1.5,
            "ceza_adet": 1,
            "kacirma": 1,
            "kacirma_ceza": 1.5,
            "fazla_kutu": 0,
            "fazla_kutu_ceza": 0.0,
            "iou_mesafe_ceza": 0.0,
            "best_iou": 0.0,
            "etiket": "kacirma",
        }

    en_iyi_skor: Optional[Tuple[float, float, float]] = None
    best_idx = 0
    best_metrik = (0.0, 0.0, 1.0, 1.0)  # (iou, ios, d_norm, d_rel)
    for i, b in enumerate(boxes_rakip):
        iou = _kutu_iou(b["xyxy"], gercek_kutu)
        ios = _kutu_ios(b["xyxy"], gercek_kutu)
        _, d_norm, d_rel = _kutu_norm_mesafe(b["xyxy"], gercek_kutu, frame_w, frame_h)
        skor = (iou, ios, -d_norm)
        if en_iyi_skor is None or skor > en_iyi_skor:
            en_iyi_skor = skor
            best_idx = i
            best_metrik = (iou, ios, d_norm, d_rel)

    best_box = boxes_rakip[best_idx]
    best_iou, best_ios, d_norm, d_rel = best_metrik
    _, _, _, _, _, area_b = _kutu_geometri(best_box["xyxy"])
    _, _, _, _, _, area_g = _kutu_geometri(gercek_kutu)
    area_ratio = max(area_b, area_g) / max(1.0, min(area_b, area_g))
    uzaklik_faktor = 0.55 * d_norm + 0.45 * d_rel
    diger_boxes = [b for i, b in enumerate(boxes_rakip) if i != best_idx]

    if best_iou >= 0.50:
        kacirma = 0
        kacirma_ceza = 0.0
        lok_ceza = 0.80 * (1.0 - best_iou)
        diger_detaylar = [_tek_yanlis_kutu_cezasi(b, gercek_kutu, frame_w, frame_h) for b in diger_boxes]
        fazla_kutu = len(diger_boxes)
        fazla_kutu_ceza = sum(d["toplam"] for d in diger_detaylar)
        iou_mesafe_ceza = lok_ceza + sum(d["iou_ceza"] + d["uzaklik_ceza"] for d in diger_detaylar)
        ham_toplam = lok_ceza + fazla_kutu_ceza
        etiket = f"IoU%{int(round(best_iou * 100))}" + (f"+{fazla_kutu}y" if fazla_kutu else "")
    elif best_iou >= 0.05 or (best_ios >= 0.35 and area_ratio <= 9.0):
        kacirma = 0
        kacirma_ceza = 0.0
        c_baz = _conf_siddet(best_box.get("conf", 0.5))
        lok_conf = c_baz * 0.25
        lok_iou = c_baz * 0.55 * (1.0 - best_iou)
        lok_uz = c_baz * 0.45 * uzaklik_faktor
        lok_ceza = lok_conf + lok_iou + lok_uz
        diger_detaylar = [_tek_yanlis_kutu_cezasi(b, gercek_kutu, frame_w, frame_h) for b in diger_boxes]
        fazla_kutu = len(diger_boxes)
        fazla_kutu_ceza = sum(d["toplam"] for d in diger_detaylar)
        iou_mesafe_ceza = lok_iou + lok_uz + sum(d["iou_ceza"] + d["uzaklik_ceza"] for d in diger_detaylar)
        ham_toplam = lok_ceza + fazla_kutu_ceza
        etiket = f"sapma IoU%{int(round(best_iou * 100))}" + (f"+{fazla_kutu}y" if fazla_kutu else "")
    else:
        kacirma = 1
        kacirma_ceza = 1.2
        tum_detaylar = [_tek_yanlis_kutu_cezasi(b, gercek_kutu, frame_w, frame_h) for b in boxes_rakip]
        fazla_kutu = len(boxes_rakip)
        fazla_kutu_ceza = sum(d["toplam"] for d in tum_detaylar)
        iou_mesafe_ceza = sum(d["iou_ceza"] + d["uzaklik_ceza"] for d in tum_detaylar)
        ham_toplam = kacirma_ceza + fazla_kutu_ceza
        etiket = f"kacirma+{fazla_kutu}y"

    if ham_toplam > MAX_KARE_CEZA:
        olcek = MAX_KARE_CEZA / ham_toplam
        ceza = MAX_KARE_CEZA
        kacirma_ceza *= olcek
        fazla_kutu_ceza *= olcek
        iou_mesafe_ceza *= olcek
    else:
        ceza = ham_toplam

    ceza_r = round(ceza, 2)
    return {
        "ceza": ceza_r,
        "ceza_adet": 1 if ceza_r > 0.0 else 0,
        "kacirma": kacirma,
        "kacirma_ceza": round(kacirma_ceza, 2),
        "fazla_kutu": fazla_kutu,
        "fazla_kutu_ceza": round(fazla_kutu_ceza, 2),
        "iou_mesafe_ceza": round(iou_mesafe_ceza, 2),
        "best_iou": round(best_iou, 4),
        "etiket": etiket,
    }


def _bos_taraf_sonucu() -> Dict[str, Any]:
    return {
        "odul_adet": 0,
        "odul_puan": 0.0,
        "ceza_adet": 0,
        "ceza_puan": 0.0,
        "kacirma": 0,
        "kacirma_ceza": 0.0,
        "fazla_kutu": 0,
        "fazla_kutu_ceza": 0.0,
        "iou_mesafe_ceza": 0.0,
        "best_iou": None,
    }


def _karar_puanla(
    karar: str,
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    frame_w: int = 1280,
    frame_h: int = 720,
    secilen_idx: Optional[int] = None,
) -> Dict[str, Any]:
    """Hakem kararına göre kazanan/rakip/boşluk taraflarına ayrıntılı ödül ve ceza dağılımı üretir."""
    sonuc: Dict[str, Any] = {
        "a": _bos_taraf_sonucu(),
        "b": _bos_taraf_sonucu(),
        "hakli_a": 0,
        "hakli_b": 0,
        "ikisi_hatali": 0,
        "ikisi_dogru": 0,
        "notr": 0,
        "ozet": "",
    }

    if karar in ("A", "B"):
        kaz_key = "a" if karar == "A" else "b"
        rak_key = "b" if karar == "A" else "a"
        kaz_boxes = boxes_a if karar == "A" else boxes_b
        rak_boxes = boxes_b if karar == "A" else boxes_a
        sonuc["hakli_a" if karar == "A" else "hakli_b"] = 1

        if not kaz_boxes:
            sonuc[kaz_key]["odul_adet"] = 1
            sonuc[kaz_key]["odul_puan"] = 0.50
            rak_alarm = _bos_kare_yanlis_alarm_cezasi(rak_boxes)
            sonuc[rak_key].update({
                "ceza_adet": rak_alarm["ceza_adet"],
                "ceza_puan": rak_alarm["ceza"],
                "fazla_kutu": rak_alarm["yanlis_kutu"],
                "fazla_kutu_ceza": rak_alarm["ceza"],
            })
            sonuc["ozet"] = f"{karar} +0.5 (temiz) | {rak_key.upper()}({rak_alarm['etiket']}) -{rak_alarm['ceza']:.1f}"
            return sonuc

        if secilen_idx is not None and 0 <= secilen_idx < len(kaz_boxes):
            idx = secilen_idx
        else:
            idx = max(range(len(kaz_boxes)), key=lambda i: float(kaz_boxes[i].get("conf", 0.0)))

        gercek_box = kaz_boxes[idx]
        gercek_xyxy = gercek_box["xyxy"]
        odul_puan = _dogru_kutu_odulu(gercek_box.get("conf", 0.5))

        ekstra_boxes = [b for i, b in enumerate(kaz_boxes) if i != idx]
        ek_ceza = 0.0
        ek_iou_mes = 0.0
        if ekstra_boxes:
            ek_detaylar = [_tek_yanlis_kutu_cezasi(b, gercek_xyxy, frame_w, frame_h) for b in ekstra_boxes]
            ek_ham = sum(d["toplam"] for d in ek_detaylar)
            ek_iou_mes = sum(d["iou_ceza"] + d["uzaklik_ceza"] for d in ek_detaylar)
            if ek_ham > MAX_KARE_CEZA:
                olcek = MAX_KARE_CEZA / ek_ham
                ek_ceza = MAX_KARE_CEZA
                ek_iou_mes *= olcek
            else:
                ek_ceza = ek_ham
            ek_ceza = round(ek_ceza, 2)
            ek_iou_mes = round(ek_iou_mes, 2)

        sonuc[kaz_key].update({
            "odul_adet": 1,
            "odul_puan": odul_puan,
            "ceza_adet": 1 if ek_ceza > 0.0 else 0,
            "ceza_puan": ek_ceza,
            "fazla_kutu": len(ekstra_boxes),
            "fazla_kutu_ceza": ek_ceza,
            "iou_mesafe_ceza": ek_iou_mes,
            "best_iou": 1.0,
        })

        rak_eval = _rakip_model_cezala(rak_boxes, gercek_xyxy, frame_w, frame_h)
        sonuc[rak_key].update({
            "ceza_adet": rak_eval["ceza_adet"],
            "ceza_puan": rak_eval["ceza"],
            "kacirma": rak_eval["kacirma"],
            "kacirma_ceza": rak_eval["kacirma_ceza"],
            "fazla_kutu": rak_eval["fazla_kutu"],
            "fazla_kutu_ceza": rak_eval["fazla_kutu_ceza"],
            "iou_mesafe_ceza": rak_eval["iou_mesafe_ceza"],
            "best_iou": rak_eval["best_iou"],
        })

        kaz_parca = f"{karar} +{odul_puan:.1f}" + (f" -{ek_ceza:.1f}({len(ekstra_boxes)}y)" if ekstra_boxes else "")
        rak_parca = f"{rak_key.upper()}({rak_eval['etiket']}) -{rak_eval['ceza']:.1f}"
        sonuc["ozet"] = f"{kaz_parca} | {rak_parca}"
        return sonuc

    if karar == "IKISI_DE_HATALI":
        res_a = _bos_kare_yanlis_alarm_cezasi(boxes_a)
        res_b = _bos_kare_yanlis_alarm_cezasi(boxes_b)
        sonuc["a"].update({
            "ceza_adet": res_a["ceza_adet"],
            "ceza_puan": res_a["ceza"],
            "fazla_kutu": res_a["yanlis_kutu"],
            "fazla_kutu_ceza": res_a["ceza"],
        })
        sonuc["b"].update({
            "ceza_adet": res_b["ceza_adet"],
            "ceza_puan": res_b["ceza"],
            "fazla_kutu": res_b["yanlis_kutu"],
            "fazla_kutu_ceza": res_b["ceza"],
        })
        sonuc["ikisi_hatali"] = 1
        a_txt = "A temiz" if res_a["ceza"] == 0.0 else f"A({res_a['etiket']}) -{res_a['ceza']:.1f}"
        b_txt = "B temiz" if res_b["ceza"] == 0.0 else f"B({res_b['etiket']}) -{res_b['ceza']:.1f}"
        sonuc["ozet"] = f"Bosluk: {a_txt} | {b_txt}"
        return sonuc

    if karar == "IKISI_DE_DOGRU":
        sonuc["a"]["odul_adet"] = 1
        sonuc["a"]["odul_puan"] = 1.0
        sonuc["b"]["odul_adet"] = 1
        sonuc["b"]["odul_puan"] = 1.0
        sonuc["ikisi_dogru"] = 1
        sonuc["ozet"] = "2 Dogru: +1.0 / +1.0"
        return sonuc

    sonuc["notr"] = 1
    sonuc["ozet"] = "Pas gecildi"
    return sonuc


def _conf_ceza_hesapla(
    hatali_kutular: List[Dict[str, Any]],
    kacirma_mi: bool = False,
) -> Tuple[float, str]:
    """Geriye dönük uyumluluk için tek boyutlu güven bazlı ceza sarmalayıcısı."""
    if kacirma_mi or not hatali_kutular:
        return (1.5, "kacirma")
    res = _bos_kare_yanlis_alarm_cezasi(hatali_kutular)
    return (res["ceza"], res["etiket"])


def _kare_kodla_jpeg(frame: np.ndarray, kalite: int = 93) -> bytes:
    """BGR görüntüyü bellek dostu JPEG baytlarına sıkıştırır."""
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), int(kalite)])
    if not ok or buf is None:
        raise ValueError("Kare JPEG formatına kodlanamadı.")
    return buf.tobytes()


def _kare_coz_jpeg(jpeg_bytes: bytes) -> np.ndarray:
    """Sıkıştırılmış JPEG baytlarını BGR NumPy dizisine geri çözer."""
    arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("JPEG baytları çözülemedi.")
    return img


def _ayrilik_kaydi_olustur(
    frame_no: int,
    frame: np.ndarray,
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    sebep: str,
) -> Dict[str, Any]:
    """Aşama 1'de bulunan sıkıntılı kareyi Aşama 2 incelemesi için JPEG ve kutularla paketler."""
    fh, fw = frame.shape[:2]
    return {
        "frame_no": int(frame_no),
        "frame_w": int(fw),
        "frame_h": int(fh),
        "jpeg": _kare_kodla_jpeg(frame),
        "boxes_a": boxes_a,
        "boxes_b": boxes_b,
        "sebep": str(sebep),
    }


def _ayni_olay_mi(
    onceki_kayit: Dict[str, Any],
    yeni_kayit: Dict[str, Any],
    max_gap: int = 3,
) -> bool:
    """İki sıkıntılı karenin aynı ardışık fikir ayrılığı olayına (bloğuna) ait olup olmadığını belirler."""
    gap = yeni_kayit["frame_no"] - onceki_kayit["frame_no"]
    if gap <= 0 or gap > max_gap:
        return False

    # Hata türü (sebep) eşleşmeli
    if onceki_kayit.get("sebep") != yeni_kayit.get("sebep"):
        return False

    fw = max(onceki_kayit.get("frame_w", 1280), 1)
    fh = max(onceki_kayit.get("frame_h", 720), 1)
    diag = max(1.0, math.hypot(fw, fh))

    # Mekânsal devamlılık: Eğer Model A tespitleri varsa
    boxes_a1 = onceki_kayit.get("boxes_a", [])
    boxes_a2 = yeni_kayit.get("boxes_a", [])
    if boxes_a1 and boxes_a2:
        yakin_a = False
        for b1 in boxes_a1:
            for b2 in boxes_a2:
                if _kutu_iou(b1["xyxy"], b2["xyxy"]) >= 0.10 or _kutular_ayni_hedef_mi(b1["xyxy"], b2["xyxy"], fw, fh):
                    yakin_a = True
                    break
                cx1, cy1, _, _, _, _ = _kutu_geometri(b1["xyxy"])
                cx2, cy2, _, _, _, _ = _kutu_geometri(b2["xyxy"])
                if math.hypot(cx1 - cx2, cy1 - cy2) <= max(0.12 * diag, gap * 0.08 * diag):
                    yakin_a = True
                    break
            if yakin_a:
                break
        if not yakin_a:
            return False

    # Mekânsal devamlılık: Eğer Model B tespitleri varsa
    boxes_b1 = onceki_kayit.get("boxes_b", [])
    boxes_b2 = yeni_kayit.get("boxes_b", [])
    if boxes_b1 and boxes_b2:
        yakin_b = False
        for b1 in boxes_b1:
            for b2 in boxes_b2:
                if _kutu_iou(b1["xyxy"], b2["xyxy"]) >= 0.10 or _kutular_ayni_hedef_mi(b1["xyxy"], b2["xyxy"], fw, fh):
                    yakin_b = True
                    break
                cx1, cy1, _, _, _, _ = _kutu_geometri(b1["xyxy"])
                cx2, cy2, _, _, _, _ = _kutu_geometri(b2["xyxy"])
                if math.hypot(cx1 - cx2, cy1 - cy2) <= max(0.12 * diag, gap * 0.08 * diag):
                    yakin_b = True
                    break
            if yakin_b:
                break
        if not yakin_b:
            return False

    return True


def _blok_temsilci_kare_sec(kareler: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Bir bloktaki kareler arasından hakeme gösterilecek en net, en yüksek güvenli temsilci kareyi seçer."""
    if not kareler:
        raise ValueError("Blokta en az bir kare olmalıdır.")
    if len(kareler) == 1:
        return kareler[0]

    mid_idx = (len(kareler) - 1) / 2.0

    def _kare_oncelik(item: Tuple[int, Dict[str, Any]]) -> float:
        idx, k = item
        all_boxes = k.get("boxes_a", []) + k.get("boxes_b", [])
        max_c = max((float(b.get("conf", 0.0)) for b in all_boxes), default=0.5)
        merkez_bonus = 0.10 * (1.0 - (abs(idx - mid_idx) / max(1.0, mid_idx)))
        return max_c + merkez_bonus

    _, en_iyi_kare = max(enumerate(kareler), key=_kare_oncelik)
    return en_iyi_kare


def _ayrilik_karelerini_blokla(
    sorunlu_kareler: List[Dict[str, Any]],
    max_gap: int = 3,
) -> List[Dict[str, Any]]:
    """Ardışık ve aynı karaktere sahip sıkıntılı kareleri bloklar (olaylar) halinde gruplar."""
    if not sorunlu_kareler:
        return []

    bloklar: List[Dict[str, Any]] = []
    aktif_kareler: List[Dict[str, Any]] = [sorunlu_kareler[0]]

    for i in range(1, len(sorunlu_kareler)):
        onceki = aktif_kareler[-1]
        simdiki = sorunlu_kareler[i]
        if _ayni_olay_mi(onceki, simdiki, max_gap=max_gap):
            aktif_kareler.append(simdiki)
        else:
            temsilci = _blok_temsilci_kare_sec(aktif_kareler)
            bloklar.append({
                "blok_id": len(bloklar) + 1,
                "sebep": aktif_kareler[0]["sebep"],
                "baslangic_kare": aktif_kareler[0]["frame_no"],
                "bitis_kare": aktif_kareler[-1]["frame_no"],
                "kare_sayisi": len(aktif_kareler),
                "kareler": list(aktif_kareler),
                "temsilci_kayit": temsilci,
            })
            aktif_kareler = [simdiki]

    if aktif_kareler:
        temsilci = _blok_temsilci_kare_sec(aktif_kareler)
        bloklar.append({
            "blok_id": len(bloklar) + 1,
            "sebep": aktif_kareler[0]["sebep"],
            "baslangic_kare": aktif_kareler[0]["frame_no"],
            "bitis_kare": aktif_kareler[-1]["frame_no"],
            "kare_sayisi": len(aktif_kareler),
            "kareler": list(aktif_kareler),
            "temsilci_kayit": temsilci,
        })

    return bloklar


def _blok_kararini_puanla(
    karar: str,
    blok: Dict[str, Any],
    secilen_idx: Optional[int] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Tek bir hakem kararını bloktaki TÜM karelere uygulayarak her karenin puanını hesaplar.

    Döner: (kare_puanlari_listesi, temsilci_ozet_puani)
    """
    temsilci = blok["temsilci_kayit"]
    ref_gercek_xyxy: Optional[List[float]] = None
    if karar in ("A", "B"):
        kaz_boxes = temsilci["boxes_a"] if karar == "A" else temsilci["boxes_b"]
        if kaz_boxes:
            if secilen_idx is not None and 0 <= secilen_idx < len(kaz_boxes):
                ref_gercek_xyxy = kaz_boxes[secilen_idx]["xyxy"]
            else:
                en_iyi_k = max(kaz_boxes, key=lambda b: float(b.get("conf", 0.0)))
                ref_gercek_xyxy = en_iyi_k["xyxy"]

    kare_puanlari: List[Dict[str, Any]] = []
    temsilci_puan: Optional[Dict[str, Any]] = None

    for f_kayit in blok["kareler"]:
        f_boxes_a = f_kayit["boxes_a"]
        f_boxes_b = f_kayit["boxes_b"]
        fw = f_kayit["frame_w"]
        fh = f_kayit["frame_h"]

        f_secilen_idx: Optional[int] = None
        if ref_gercek_xyxy is not None and karar in ("A", "B"):
            f_kaz_boxes = f_boxes_a if karar == "A" else f_boxes_b
            if f_kaz_boxes:
                en_iyi_idx = 0
                en_iyi_skor = -999.0
                for b_i, b in enumerate(f_kaz_boxes):
                    iou = _kutu_iou(b["xyxy"], ref_gercek_xyxy)
                    _, d_norm, _ = _kutu_norm_mesafe(b["xyxy"], ref_gercek_xyxy, fw, fh)
                    skor = iou - d_norm
                    if skor > en_iyi_skor:
                        en_iyi_skor = skor
                        en_iyi_idx = b_i
                f_secilen_idx = en_iyi_idx
                ref_gercek_xyxy = f_kaz_boxes[en_iyi_idx]["xyxy"]

        p = _karar_puanla(
            karar=karar,
            boxes_a=f_boxes_a,
            boxes_b=f_boxes_b,
            frame_w=fw,
            frame_h=fh,
            secilen_idx=f_secilen_idx,
        )
        kare_puanlari.append(p)
        if f_kayit["frame_no"] == temsilci["frame_no"]:
            temsilci_puan = p

    if temsilci_puan is None and kare_puanlari:
        temsilci_puan = kare_puanlari[len(kare_puanlari) // 2]

    return kare_puanlari, (temsilci_puan or _karar_puanla("NOTR", [], []))


def _gecmisten_ozet_hesapla(karar_gecmisi: List[Optional[Dict[str, Any]]]) -> Dict[str, Any]:
    """Verilen hakem kararları listesinden net skorları, cezaları ve IoU ortalamalarını sıfır kaymayla toplar."""
    ozet: Dict[str, Any] = {
        "skor_a": 0.0,
        "skor_b": 0.0,
        "odul_a": 0,
        "odul_b": 0,
        "toplam_odul_a": 0.0,
        "toplam_odul_b": 0.0,
        "ceza_sayisi_a": 0,
        "ceza_sayisi_b": 0,
        "toplam_ceza_a": 0.0,
        "toplam_ceza_b": 0.0,
        "kacirma_a": 0,
        "kacirma_b": 0,
        "kacirma_cezasi_a": 0.0,
        "kacirma_cezasi_b": 0.0,
        "fazla_kutu_sayisi_a": 0,
        "fazla_kutu_sayisi_b": 0,
        "fazla_kutu_cezasi_a": 0.0,
        "fazla_kutu_cezasi_b": 0.0,
        "iou_mesafe_cezasi_a": 0.0,
        "iou_mesafe_cezasi_b": 0.0,
        "iou_list_a": [],
        "iou_list_b": [],
        "hakli_a": 0,
        "hakli_b": 0,
        "ikisi_hatali": 0,
        "ikisi_dogru": 0,
        "notr_sayisi": 0,
        "incelenen_ayrilik": 0,
    }

    for p in karar_gecmisi:
        if p is None:
            continue
        ozet["incelenen_ayrilik"] += 1
        for k in ("a", "b"):
            pk = p[k]
            ozet[f"skor_{k}"] += pk["odul_puan"] - pk["ceza_puan"]
            ozet[f"odul_{k}"] += pk["odul_adet"]
            ozet[f"toplam_odul_{k}"] += pk["odul_puan"]
            ozet[f"ceza_sayisi_{k}"] += pk["ceza_adet"]
            ozet[f"toplam_ceza_{k}"] += pk["ceza_puan"]
            ozet[f"kacirma_{k}"] += pk["kacirma"]
            ozet[f"kacirma_cezasi_{k}"] += pk["kacirma_ceza"]
            ozet[f"fazla_kutu_sayisi_{k}"] += pk["fazla_kutu"]
            ozet[f"fazla_kutu_cezasi_{k}"] += pk["fazla_kutu_ceza"]
            ozet[f"iou_mesafe_cezasi_{k}"] += pk["iou_mesafe_ceza"]
            if pk["best_iou"] is not None:
                ozet[f"iou_list_{k}"].append(pk["best_iou"])

        ozet["hakli_a"] += p["hakli_a"]
        ozet["hakli_b"] += p["hakli_b"]
        ozet["ikisi_hatali"] += p["ikisi_hatali"]
        ozet["ikisi_dogru"] += p["ikisi_dogru"]
        ozet["notr_sayisi"] += p["notr"]

    return ozet


def _cift_model_kare_ciz(
    frame: np.ndarray,
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    display_w: int,
    display_h: int,
    sol_model_adi: str,
    sag_model_adi: str,
    skor_goster: bool = True,
) -> Tuple[np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Kareyi letterbox tuvaline ortalar ve her iki modelin tüm kutularını ayrı ayrı çizer."""
    display_frame, olcek, off_x, off_y = _letterbox_yerlestir(frame, display_w, display_h)

    disp_boxes_a: List[Dict[str, Any]] = []
    for idx_a, box in enumerate(boxes_a):
        x1 = int(round(box["xyxy"][0] * olcek + off_x))
        y1 = int(round(box["xyxy"][1] * olcek + off_y))
        x2 = int(round(box["xyxy"][2] * olcek + off_x))
        y2 = int(round(box["xyxy"][3] * olcek + off_y))
        disp_boxes_a.append({"xyxy": [x1, y1, x2, y2], "conf": box["conf"], "orig_idx": idx_a})
        cv2.rectangle(display_frame, (x1, y1), (x2, y2), (16, 185, 129), 3)
        lbl = f"[A] {sol_model_adi} %{int(round(box['conf'] * 100))}" if skor_goster else f"[A] {sol_model_adi}"
        lbl_y = max(58, y1 - 8)
        cv2.putText(display_frame, lbl, (x1, lbl_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (16, 185, 129), 2)

    disp_boxes_b: List[Dict[str, Any]] = []
    for idx_b, box in enumerate(boxes_b):
        x1 = int(round(box["xyxy"][0] * olcek + off_x))
        y1 = int(round(box["xyxy"][1] * olcek + off_y))
        x2 = int(round(box["xyxy"][2] * olcek + off_x))
        y2 = int(round(box["xyxy"][3] * olcek + off_y))
        disp_boxes_b.append({"xyxy": [x1, y1, x2, y2], "conf": box["conf"], "orig_idx": idx_b})
        cv2.rectangle(display_frame, (x1, y1), (x2, y2), (153, 72, 236), 3)
        lbl = f"[B] {sag_model_adi} %{int(round(box['conf'] * 100))}" if skor_goster else f"[B] {sag_model_adi}"
        lbl_y = y2 + 18 if (y2 + 22) <= (display_h - 44) else max(58, y2 - 6)
        cv2.putText(display_frame, lbl, (x1, lbl_y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (153, 72, 236), 2)

    return display_frame, disp_boxes_a, disp_boxes_b


def _hakem_hud_ciz(
    display_frame: np.ndarray,
    display_w: int,
    display_h: int,
    sol_model_adi: str,
    sag_model_adi: str,
    n_a: int,
    n_b: int,
    ozet: Dict[str, Any],
    mutabakat_sayisi: int,
    sorunlu_sira: int,
    toplam_sorunlu: int,
    video_frame_no: int,
    toplam_kare: int,
    son_karar_ozeti: str = "",
    geribildirim_rengi: Tuple[int, int, int] = (245, 158, 11),
    hud_goster: bool = True,
    blok_sira: int = 1,
    toplam_blok: int = 1,
    blok_kare_sayisi: int = 1,
    blok_aralik: str = "",
    otonom_kritik_mod: bool = False,
    ek_bilgi_satiri: str = "",
) -> None:
    """Üstte kaçıncı blok/kare ve video karesinde olunduğunu, altta canlı skor özetini çizer."""
    if otonom_kritik_mod:
        txt_orta = f"KRITIK ONAY: {blok_sira}/{toplam_blok} ({blok_kare_sayisi} kare | {blok_aralik})  |  Video: {video_frame_no}/{toplam_kare}"
    elif toplam_blok > 1 or blok_kare_sayisi > 1:
        txt_orta = f"Blok: {blok_sira}/{toplam_blok} ({blok_kare_sayisi} kare | {blok_aralik})  |  Video: {video_frame_no}/{toplam_kare}"
    else:
        txt_orta = f"Sorunlu: {sorunlu_sira}/{toplam_sorunlu}  |  Video: {video_frame_no}/{toplam_kare}"

    if not hud_goster:
        (tw_m, th_m), _ = cv2.getTextSize(txt_orta, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 2)
        rozet_bg = display_frame.copy()
        cv2.rectangle(rozet_bg, (12, 10), (tw_m + 32, th_m + 28), (4, 13, 24), -1)
        cv2.addWeighted(rozet_bg, 0.78, display_frame, 0.22, 0, display_frame)
        cv2.putText(display_frame, txt_orta, (22, th_m + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (56, 220, 255), 2)
        return

    hud = display_frame.copy()
    cv2.rectangle(hud, (0, 0), (display_w, 42), (4, 13, 24), -1)
    if ek_bilgi_satiri:
        cv2.rectangle(hud, (0, 44), (display_w, 70), (6, 20, 36), -1)
    cv2.rectangle(hud, (0, display_h - 40), (display_w, display_h), (4, 13, 24), -1)
    cv2.addWeighted(hud, 0.80, display_frame, 0.20, 0, display_frame)

    sol_ad_kisa = str(sol_model_adi)[:18]
    sag_ad_kisa = str(sag_model_adi)[:18]

    # Üst Bar — Sol: Model A & Model B kutu adetleri
    txt_a = f"A: {sol_ad_kisa} ({n_a})"
    txt_b = f"B: {sag_ad_kisa} ({n_b})"
    (tw_a, _), _ = cv2.getTextSize(txt_a, cv2.FONT_HERSHEY_SIMPLEX, 0.56, 2)
    (tw_b, _), _ = cv2.getTextSize(txt_b, cv2.FONT_HERSHEY_SIMPLEX, 0.56, 2)
    bx = 15 + tw_a + 18
    left_end = bx + tw_b
    cv2.putText(display_frame, txt_a, (15, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (16, 185, 129), 2)
    cv2.putText(display_frame, txt_b, (bx, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.56, (153, 72, 236), 2)

    # Üst Bar — Sağ: Kısa tuş ipuçları
    txt_sag = "[Z]: Geri | [Bosluk]: Pas | [Q]: Otonom Bitir" if otonom_kritik_mod else "[Z]: Geri | [Bosluk]: Pas | [Q]: Bitir"
    (tw_r, _), _ = cv2.getTextSize(txt_sag, cv2.FONT_HERSHEY_SIMPLEX, 0.50, 1)
    rx = max(left_end + 20, display_w - tw_r - 15)
    cv2.putText(display_frame, txt_sag, (rx, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (56, 189, 248), 1)

    # Üst Bar — Orta: Kaçıncı sıkıntılı blok/kare ve video karesi (çakışmasız ortalanmış)
    (tw_m, _), _ = cv2.getTextSize(txt_orta, cv2.FONT_HERSHEY_SIMPLEX, 0.58, 2)
    mx = max(left_end + 16, min(rx - tw_m - 16, (display_w - tw_m) // 2))
    cv2.putText(display_frame, txt_orta, (mx, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (56, 220, 255), 2)

    # Üst İkinci Bilgi Şeridi (Ayna testi & BoT-SORT iz özeti)
    if ek_bilgi_satiri:
        (tw_ek, _), _ = cv2.getTextSize(ek_bilgi_satiri, cv2.FONT_HERSHEY_SIMPLEX, 0.50, 1)
        ek_x = max(15, (display_w - tw_ek) // 2)
        cv2.putText(display_frame, ek_bilgi_satiri, (ek_x, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (148, 220, 255), 1)

    # Alt Bar — Model skorları + son karar özeti
    txt_sa = f"{sol_ad_kisa}: {ozet['skor_a']:+.1f} (+{ozet['odul_a']}/-{ozet['ceza_sayisi_a']})"
    txt_sb = f"{sag_ad_kisa}: {ozet['skor_b']:+.1f} (+{ozet['odul_b']}/-{ozet['ceza_sayisi_b']})"
    (tw_sa, _), _ = cv2.getTextSize(txt_sa, cv2.FONT_HERSHEY_SIMPLEX, 0.54, 2)
    (tw_sb, _), _ = cv2.getTextSize(txt_sb, cv2.FONT_HERSHEY_SIMPLEX, 0.54, 2)
    sb_x = max(300, 15 + tw_sa + 22)
    cv2.putText(display_frame, txt_sa, (15, display_h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (16, 185, 129), 2)
    cv2.putText(display_frame, txt_sb, (sb_x, display_h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.54, (153, 72, 236), 2)

    sag_hud = f"Mutabakat: {mutabakat_sayisi}"
    if son_karar_ozeti:
        sag_hud = f"{son_karar_ozeti}  |  {sag_hud}"
    (tw_sh, _), _ = cv2.getTextSize(sag_hud, cv2.FONT_HERSHEY_SIMPLEX, 0.50, 1)
    sh_x = max(sb_x + tw_sb + 20, display_w - tw_sh - 15)
    sh_renk = geribildirim_rengi if son_karar_ozeti else (245, 158, 11)
    cv2.putText(display_frame, sag_hud, (sh_x, display_h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.50, sh_renk, 1)


def _ayni_roi_en_yuksek_conf_filtrele(
    kutular: List[Dict[str, Any]],
    frame_w: int = 1280,
    frame_h: int = 720,
    iou_esigi: float = 0.25,
) -> List[Dict[str, Any]]:
    """Aynı hedef / ROI bölgesine düşen çoklu kutulardan yalnızca en yüksek güvene sahip olanı tutar."""
    if len(kutular) <= 1:
        return list(kutular)

    # Güven skoruna göre büyükten küçüğe sırala
    sirali = sorted(kutular, key=lambda b: float(b.get("conf", 0.0)), reverse=True)
    secilenler: List[Dict[str, Any]] = []

    for aday in sirali:
        ayni_roi = False
        for secilen in secilenler:
            iou = _kutu_iou(aday["xyxy"], secilen["xyxy"])
            ios = _kutu_ios(aday["xyxy"], secilen["xyxy"])
            ayni_hedef = _kutular_ayni_hedef_mi(aday["xyxy"], secilen["xyxy"], frame_w, frame_h)
            if iou >= iou_esigi or ios >= 0.40 or ayni_hedef:
                ayni_roi = True
                break
        if not ayni_roi:
            secilenler.append(aday)

    return secilenler


def _tahminleri_topla_ham_ve_sure(
    model: Any,
    frame: np.ndarray,
    guven_esigi: float,
    cihaz: str,
) -> Tuple[List[Dict[str, Any]], float]:
    """Tek bir kare için model çıktısını ham kutu listesi ve milisaniye cinsinden süreyle döner."""
    from etiket_islemleri.model_karsilastir_otonom import senkronize_zaman

    t_bas = senkronize_zaman(cihaz)
    pred = model.predict(frame, conf=guven_esigi, verbose=False, device=cihaz)[0]
    sure_ms = max(0.0, (senkronize_zaman(cihaz) - t_bas) * 1000.0)
    kutular: List[Dict[str, Any]] = []
    if pred.boxes is not None and len(pred.boxes) > 0:
        for b in pred.boxes:
            coords = [float(c) for c in b.xyxy[0].tolist()]
            conf_val = float(b.conf[0])
            cls_val = int(b.cls[0]) if getattr(b, "cls", None) is not None else 0
            kutular.append({"xyxy": coords, "conf": conf_val, "cls": cls_val})
    return kutular, sure_ms


def _tahminleri_topla(
    model: Any,
    frame: np.ndarray,
    guven_esigi: float,
    cihaz: str,
) -> List[Dict[str, Any]]:
    """Tek bir kare için model çıktısını toplar; aynı ROI üzerindeki kutulardan yalnızca en yüksek conf'lu olanı döner."""
    pred = model.predict(frame, conf=guven_esigi, verbose=False, device=cihaz)[0]
    kutular: List[Dict[str, Any]] = []
    if pred.boxes is not None and len(pred.boxes) > 0:
        for b in pred.boxes:
            coords = [float(c) for c in b.xyxy[0].tolist()]
            conf_val = float(b.conf[0])
            kutular.append({"xyxy": coords, "conf": conf_val, "cls": int(b.cls[0])})

    fh, fw = frame.shape[:2]
    return _ayni_roi_en_yuksek_conf_filtrele(kutular, frame_w=fw, frame_h=fh)


def _hakem_etkilesim_bekle(
    pencere_baslik: str,
    display_frame: np.ndarray,
    display_w: int,
    display_h: int,
    disp_boxes_a: List[Dict[str, Any]],
    disp_boxes_b: List[Dict[str, Any]],
    sol_model_adi: str,
    sag_model_adi: str,
    mouse_durumu: Dict[str, Any],
    pencere_kapandi_cb: Any,
    ilk_gosterim_cb: Optional[Any] = None,
) -> Tuple[str, Optional[int]]:
    """Tek sıkıntılı karede canlı hover vurgusu, tıklama ve klavye (`1-4`, `Z/Backspace`, `Bosluk`, `Q`) bekler."""
    while True:
        karar_frame = display_frame.copy()
        hx = mouse_durumu["hover_x"]
        hy = mouse_durumu["hover_y"]
        if 0 <= hx < display_w and 0 <= hy < display_h:
            onizleme_kod, onizleme_etiket, vurgu_kutu, _ = _hakem_tiklama_karari(
                hx,
                hy,
                disp_boxes_a,
                disp_boxes_b,
                sol_model_adi=sol_model_adi,
                sag_model_adi=sag_model_adi,
            )
            renk_harita = {
                "A": (50, 255, 130),
                "B": (235, 100, 255),
                "IKISI_DE_HATALI": (70, 70, 245),
            }
            v_renk = renk_harita.get(onizleme_kod, (255, 255, 255))
            if vurgu_kutu is not None:
                cv2.rectangle(
                    karar_frame,
                    (vurgu_kutu[0] - 2, vurgu_kutu[1] - 2),
                    (vurgu_kutu[2] + 2, vurgu_kutu[3] + 2),
                    v_renk,
                    4,
                )
            tip_yazi = f"TIKLA: {onizleme_etiket}"
            (ttw, tth), _ = cv2.getTextSize(tip_yazi, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
            tx = max(8, min(display_w - ttw - 18, hx + 16))
            ty = max(tth + 14, min(display_h - 10, hy - 10))
            cv2.rectangle(karar_frame, (tx - 6, ty - tth - 8), (tx + ttw + 8, ty + 6), (8, 16, 28), -1)
            cv2.rectangle(karar_frame, (tx - 6, ty - tth - 8), (tx + ttw + 8, ty + 6), v_renk, 1)
            cv2.putText(karar_frame, tip_yazi, (tx, ty - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.55, v_renk, 2)

        cv2.imshow(pencere_baslik, karar_frame)
        if ilk_gosterim_cb is not None:
            ilk_gosterim_cb()
            ilk_gosterim_cb = None

        key = cv2.waitKey(25) & 0xFF

        if mouse_durumu["tiklandi"]:
            mx = mouse_durumu["x"]
            my = mouse_durumu["y"]
            mouse_durumu["tiklandi"] = False
            karar, _, _, secilen_idx = _hakem_tiklama_karari(
                mx,
                my,
                disp_boxes_a,
                disp_boxes_b,
                sol_model_adi=sol_model_adi,
                sag_model_adi=sag_model_adi,
            )
            return karar, secilen_idx

        if key == ord("1"):
            return ("A", None)
        if key == ord("2"):
            return ("B", None)
        if key == ord("3"):
            return ("IKISI_DE_HATALI", None)
        if key == ord("4"):
            return ("IKISI_DE_DOGRU", None)
        if key in (ord(" "), 13):
            return ("NOTR", None)
        if key in (ord("z"), ord("Z"), 8):
            return ("GERI", None)
        if key in (ord("q"), ord("Q"), 27) or pencere_kapandi_cb():
            return ("CIKIS", None)


def canli_video_karsilastir_veya_izle(
    video_yolu: str,
    sol_model_yolu: Optional[str] = None,
    sag_model_yolu: Optional[str] = None,
    sol_model_adi: str = "Model A",
    sag_model_adi: str = "Model B",
    guven_esigi: float = 0.35,
    frame_boyutu: Optional[Tuple[int, int]] = (1280, 720),
    parent: Any = None,
    duraklat_ayrilikta: bool = True,
    rapor_kaydet: bool = True,
    on_tamamlandi_cb: Optional[Any] = None,
    takip_cizgisi: bool = True,
    skor_goster: bool = True,
    hud_goster: bool = True,
    video_kaydet: bool = False,
    kayit_klasoru: Optional[str] = None,
    on_ilerleme_cb: Optional[Any] = None,
    analiz_modu: str = "manuel",
    kritik_soru_limiti: int = 5,
) -> Dict[str, Any]:
    """Videoyu tek/iki modelle analiz eder; otonom veya manuel modda iki aşamalı değerlendirme yürütür."""
    if not video_yolu or not Path(video_yolu).is_file():
        raise FileNotFoundError(f"Video dosyası bulunamadı: {video_yolu}")

    sol_aktif = bool(sol_model_yolu and Path(sol_model_yolu).is_file())
    sag_aktif = bool(sag_model_yolu and Path(sag_model_yolu).is_file())

    if not sol_aktif and not sag_aktif:
        raise ValueError("En az bir geçerli YOLO model yolu (.pt) belirtilmelidir.")

    tek_model_modu = not (sol_aktif and sag_aktif)
    otonom_mod = (not tek_model_modu) and (str(analiz_modu).lower().strip() == "otonom")

    import torch
    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    if tek_model_modu:
        mod_aciklama = "Tek Model İzleme"
    elif otonom_mod:
        mod_aciklama = "Çift Model Otonom Karşılaştırma (BoT-SORT + Köprü + Ayna + Kritik Onay)"
    else:
        mod_aciklama = "Çift Model Manuel Hakemli Karşılaştırma"
    gunluk_yaz(parent, f"[BİLGİ] Canlı analiz başlatılıyor; Cihaz: {cihaz.upper()}, Mod: {mod_aciklama}")

    # Modelleri Yükle
    sol_model = _modeli_yukle(sol_model_yolu, cihaz) if sol_aktif else None
    sag_model = _modeli_yukle(sag_model_yolu, cihaz) if sag_aktif else None

    aktif_model_adi = sol_model_adi if sol_aktif else sag_model_adi

    # Video Yakalama
    cap = cv2.VideoCapture(str(video_yolu))
    if not cap.isOpened():
        cap.release()
        raise ValueError(f"Video açılamadı: {video_yolu}")

    toplam_kare = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0

    ekran_w, ekran_h = _ekran_boyutu_al()
    display_w, display_h = ekran_w, ekran_h

    # Video Yazıcı (Kayıt Aktifse)
    yazici = None
    cikti_video_yolu = None
    if video_kaydet:
        try:
            from datetime import datetime
            if kayit_klasoru and Path(kayit_klasoru).is_dir():
                hedef_dizin = Path(kayit_klasoru)
            else:
                hedef_dizin = Path(os.path.expanduser("~")) / "Downloads" / "ModelGenX_Ciktilar"
            hedef_dizin.mkdir(parents=True, exist_ok=True)

            tarih_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            vid_stem = Path(video_yolu).stem
            dosya_adi = f"{vid_stem}_karsilastirma_{tarih_str}.mp4"
            cikti_video_yolu = str(hedef_dizin / dosya_adi)

            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            yazici = cv2.VideoWriter(cikti_video_yolu, fourcc, fps, (display_w, display_h))
            gunluk_yaz(parent, f"[BİLGİ] Video kaydı başlatıldı: {cikti_video_yolu}")
        except Exception as e_rec:
            gunluk_yaz(parent, f"[UYARI] Video kaydı başlatılamadı: {e_rec}")
            yazici = None

    iki_asamali_hakem = (not tek_model_modu) and bool(duraklat_ayrilikta)

    # Pencere Kurulumu (OpenCV Win32 hayalet pencere olmaması için saf ASCII tek başlık;
    # iki aşamalı hakemlikte pencere Aşama 1 analiz bitene kadar açılmaz!)
    pencere_baslik = _ascii_pencere_adi(
        f"ModelGen-X: {aktif_model_adi} - Canli Video Izleme"
        if tek_model_modu
        else f"ModelGen-X: {sol_model_adi} vs {sag_model_adi} - Canli Hakemli Karsilastirma"
    )
    pencere_acildi = False
    ilk_gosterim_yapildi = False

    # Mouse Tıklama & Hover Durumu
    mouse_durumu = {
        "tiklandi": False,
        "x": -1,
        "y": -1,
        "hover_x": -1,
        "hover_y": -1,
    }

    def _on_mouse(event, x, y, flags, param):
        if event == cv2.EVENT_MOUSEMOVE:
            mouse_durumu["hover_x"] = x
            mouse_durumu["hover_y"] = y
        elif event == cv2.EVENT_LBUTTONDOWN:
            mouse_durumu["tiklandi"] = True
            mouse_durumu["x"] = x
            mouse_durumu["y"] = y
            mouse_durumu["hover_x"] = x
            mouse_durumu["hover_y"] = y

    def _pencereyi_ac() -> None:
        nonlocal pencere_acildi
        if pencere_acildi:
            return
        cv2.namedWindow(pencere_baslik, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(pencere_baslik, display_w, display_h)
        _pencereyi_tam_ekran_one_getir(pencere_baslik)
        cv2.setMouseCallback(pencere_baslik, _on_mouse)
        pencere_acildi = True

    def _ilk_gosterim_tamamla() -> None:
        nonlocal ilk_gosterim_yapildi
        if not ilk_gosterim_yapildi:
            _pencereyi_tam_ekran_one_getir(pencere_baslik)
            ilk_gosterim_yapildi = True

    # İstatistikler ve Skorlar
    skor_a = 0.0
    skor_b = 0.0
    odul_a = 0
    odul_b = 0
    toplam_odul_a = 0.0
    toplam_odul_b = 0.0
    ceza_sayisi_a = 0
    ceza_sayisi_b = 0
    toplam_ceza_a = 0.0
    toplam_ceza_b = 0.0
    kacirma_a = 0
    kacirma_b = 0
    kacirma_cezasi_a = 0.0
    kacirma_cezasi_b = 0.0
    fazla_kutu_sayisi_a = 0
    fazla_kutu_sayisi_b = 0
    fazla_kutu_cezasi_a = 0.0
    fazla_kutu_cezasi_b = 0.0
    iou_mesafe_cezasi_a = 0.0
    iou_mesafe_cezasi_b = 0.0
    toplam_kutu_a = 0
    toplam_kutu_b = 0
    seri_a = 0
    seri_b = 0
    max_seri_a = 0
    max_seri_b = 0
    conf_list_a: List[float] = []
    conf_list_b: List[float] = []
    iou_list_a: List[float] = []
    iou_list_b: List[float] = []

    mutabakat_sayisi = 0
    yakin_gecilen_sayisi = 0
    ayrilik_sayisi = 0
    toplam_ayrilik_bulunan = 0
    toplam_blok = 0
    incelenen_blok = 0
    hakli_a = 0
    hakli_b = 0
    ikisi_hatali = 0
    ikisi_dogru = 0
    notr_sayisi = 0
    otonom_analiz: Optional[Dict[str, Any]] = None

    frame_no = 0
    islenen_frame = 0
    t0 = time.time()
    son_fps_zamani = time.time()
    canli_fps = fps

    iz_gecmisi: Dict[int, List[Tuple[int, int]]] = {}
    geribildirim_rengi = (245, 158, 11)
    son_karar_ozeti = ""

    def _pencere_kapandi_mi() -> bool:
        if not pencere_acildi:
            return False
        try:
            return cv2.getWindowProperty(pencere_baslik, cv2.WND_PROP_VISIBLE) < 1
        except Exception:
            return False

    try:
        if iki_asamali_hakem:
            # -------------------------------------------------------------
            # AŞAMA 1: TÜM VİDEO ANALİZİ (Penceresiz, tam hızda tarama)
            # -------------------------------------------------------------
            gunluk_yaz(parent, f"[BİLGİ] Aşama 1/2: Tüm video analiz ediliyor ({toplam_kare} kare)...")
            otonom_motor = None
            if otonom_mod:
                from etiket_islemleri.model_karsilastir_otonom import OtonomKarsilastirmaMotoru
                otonom_motor = OtonomKarsilastirmaMotoru(
                    guven_esigi=guven_esigi,
                    fps=fps,
                    kritik_soru_limiti=kritik_soru_limiti,
                )

            sorunlu_kareler: List[Dict[str, Any]] = []
            tahmini_blok_sayisi = 0
            tarama_esigi = min(0.15, float(guven_esigi))
            alt_esik = max(0.18, float(guven_esigi) - 0.14)

            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                frame_no += 1
                islenen_frame += 1
                fh, fw = frame.shape[:2]

                if otonom_motor is not None:
                    raw_boxes_a, sure_ms_a = _tahminleri_topla_ham_ve_sure(sol_model, frame, tarama_esigi, cihaz)
                    raw_boxes_b, sure_ms_b = _tahminleri_topla_ham_ve_sure(sag_model, frame, tarama_esigi, cihaz)

                    boxes_a = _ayni_roi_en_yuksek_conf_filtrele(
                        [dict(b) for b in raw_boxes_a if float(b.get("conf", 0.0)) >= guven_esigi],
                        frame_w=fw,
                        frame_h=fh,
                    )
                    boxes_b = _ayni_roi_en_yuksek_conf_filtrele(
                        [dict(b) for b in raw_boxes_b if float(b.get("conf", 0.0)) >= guven_esigi],
                        frame_w=fw,
                        frame_h=fh,
                    )
                    alt_boxes_a = None
                    alt_boxes_b = None
                    if not boxes_a and boxes_b:
                        alt_boxes_a = _ayni_roi_en_yuksek_conf_filtrele(
                            [dict(b) for b in raw_boxes_a if float(b.get("conf", 0.0)) >= alt_esik],
                            frame_w=fw,
                            frame_h=fh,
                        )
                    elif not boxes_b and boxes_a:
                        alt_boxes_b = _ayni_roi_en_yuksek_conf_filtrele(
                            [dict(b) for b in raw_boxes_b if float(b.get("conf", 0.0)) >= alt_esik],
                            frame_w=fw,
                            frame_h=fh,
                        )
                else:
                    boxes_a = _tahminleri_topla(sol_model, frame, guven_esigi, cihaz)
                    boxes_b = _tahminleri_topla(sag_model, frame, guven_esigi, cihaz)
                    alt_boxes_a = None
                    alt_boxes_b = None
                    if not boxes_a and boxes_b:
                        alt_boxes_a = _tahminleri_topla(sol_model, frame, alt_esik, cihaz)
                    elif not boxes_b and boxes_a:
                        alt_boxes_b = _tahminleri_topla(sag_model, frame, alt_esik, cihaz)

                conf_list_a.extend(b["conf"] for b in boxes_a)
                conf_list_b.extend(b["conf"] for b in boxes_b)
                toplam_kutu_a += len(boxes_a)
                toplam_kutu_b += len(boxes_b)

                if boxes_a:
                    seri_a += 1
                    max_seri_a = max(max_seri_a, seri_a)
                else:
                    seri_a = 0

                if boxes_b:
                    seri_b += 1
                    max_seri_b = max(max_seri_b, seri_b)
                else:
                    seri_b = 0

                ayrilik_bilgi = _fikir_ayriligi_analizi(
                    boxes_a,
                    boxes_b,
                    frame_w=fw,
                    frame_h=fh,
                    alt_boxes_a=alt_boxes_a,
                    alt_boxes_b=alt_boxes_b,
                )
                if otonom_motor is not None:
                    otonom_motor.kare_isle(
                        frame_no=frame_no,
                        frame=frame,
                        raw_boxes_a=raw_boxes_a,
                        raw_boxes_b=raw_boxes_b,
                        boxes_a=boxes_a,
                        boxes_b=boxes_b,
                        ayrilik_bilgi=ayrilik_bilgi,
                        sure_ms_a=sure_ms_a,
                        sure_ms_b=sure_ms_b,
                    )

                if ayrilik_bilgi["ayrilik_var"]:
                    yeni_kayit = _ayrilik_kaydi_olustur(frame_no, frame, boxes_a, boxes_b, ayrilik_bilgi["sebep"])
                    if not sorunlu_kareler:
                        tahmini_blok_sayisi = 1
                    elif not _ayni_olay_mi(sorunlu_kareler[-1], yeni_kayit, max_gap=3):
                        tahmini_blok_sayisi += 1
                    sorunlu_kareler.append(yeni_kayit)
                else:
                    mutabakat_sayisi += 1
                    if ayrilik_bilgi["yakin_gecildi"]:
                        yakin_gecilen_sayisi += 1

                if yazici is not None:
                    try:
                        rec_frame, _, _ = _cift_model_kare_ciz(
                            frame,
                            boxes_a,
                            boxes_b,
                            display_w,
                            display_h,
                            sol_model_adi,
                            sag_model_adi,
                            skor_goster=skor_goster,
                        )
                        yazici.write(rec_frame)
                    except Exception:
                        pass

                if on_ilerleme_cb and (islenen_frame == 1 or islenen_frame % 10 == 0):
                    try:
                        on_ilerleme_cb("analiz", islenen_frame, max(toplam_kare, islenen_frame), len(sorunlu_kareler), tahmini_blok_sayisi)
                    except TypeError:
                        try:
                            on_ilerleme_cb("analiz", islenen_frame, max(toplam_kare, islenen_frame), len(sorunlu_kareler))
                        except Exception:
                            pass
                    except Exception:
                        pass

            toplam_kare = max(toplam_kare, islenen_frame)
            cap.release()
            if yazici is not None:
                try:
                    yazici.release()
                    gunluk_yaz(parent, f"[OK] Video kaydı başarıyla tamamlandı: {cikti_video_yolu}")
                except Exception:
                    pass
                yazici = None

            bloklar = _ayrilik_karelerini_blokla(sorunlu_kareler, max_gap=3)
            # Uzun videolarda RAM tasarrufu: yalnızca temsilci karenin JPEG baytlarını koru
            for blok in bloklar:
                temsilci_no = blok["temsilci_kayit"]["frame_no"]
                for fk in blok["kareler"]:
                    if fk["frame_no"] != temsilci_no:
                        fk["jpeg"] = b""

            toplam_blok = len(bloklar)
            toplam_ayrilik_bulunan = len(sorunlu_kareler)

            if on_ilerleme_cb:
                try:
                    on_ilerleme_cb("analiz", islenen_frame, max(1, toplam_kare), toplam_ayrilik_bulunan, toplam_blok)
                except TypeError:
                    try:
                        on_ilerleme_cb("analiz", islenen_frame, max(1, toplam_kare), toplam_ayrilik_bulunan)
                    except Exception:
                        pass
                except Exception:
                    pass

            gunluk_yaz(
                parent,
                f"[OK] Aşama 1/2 tamamlandı: {islenen_frame} kare tarandı. "
                f"{toplam_ayrilik_bulunan} sıkıntılı kare {toplam_blok} blok (olay) halinde birleştirildi "
                f"({mutabakat_sayisi} mutabakat, {yakin_gecilen_sayisi} yakın geçilen).",
            )

            # -------------------------------------------------------------
            # AŞAMA 1.5 (OTONOM MOD): KÖPRÜ + AYNA + BOT-SORT ÖN ÇÖZÜM
            # -------------------------------------------------------------
            blok_karar_gecmisi: List[Optional[List[Dict[str, Any]]]] = [None] * toplam_blok
            blok_kaynaklari: List[str] = ["manuel"] * toplam_blok
            incelenecek_indeksler: List[int] = list(range(toplam_blok))

            if otonom_motor is not None and toplam_blok > 0:
                def _otonom_ilerleme(b_sira: int, b_toplam: int) -> None:
                    if on_ilerleme_cb:
                        try:
                            on_ilerleme_cb("otonom", b_sira, b_toplam, toplam_ayrilik_bulunan, toplam_blok)
                        except TypeError:
                            try:
                                on_ilerleme_cb("otonom", b_sira, b_toplam, toplam_ayrilik_bulunan)
                            except Exception:
                                pass
                        except Exception:
                            pass

                cozum = otonom_motor.bloklari_otonom_coz(
                    bloklar=bloklar,
                    sol_model=sol_model,
                    sag_model=sag_model,
                    cihaz=cihaz,
                    on_ilerleme=_otonom_ilerleme,
                )
                blok_karar_gecmisi = cozum["blok_kararlari"]
                blok_kaynaklari = cozum["blok_kaynaklari"]
                incelenecek_indeksler = cozum["kritik_blok_indeksleri"]
                otonom_cozulen = sum(1 for k in blok_kaynaklari if k not in ("", "insan_kritik_bekliyor"))
                gunluk_yaz(
                    parent,
                    f"[OTONOM] {toplam_blok} bloğun {otonom_cozulen} tanesi otonom çözüldü (Köprü + Ayna + BoT-SORT). "
                    f"Kullanıcı onayına sunulan en kritik blok sayısı: {len(incelenecek_indeksler)}.",
                )

            # -------------------------------------------------------------
            # AŞAMA 2: SIKINTILI BLOKLARI (VEYA KRİTİK ONAYLARI) PUANLAMA
            # -------------------------------------------------------------
            if not incelenecek_indeksler:
                gunluk_yaz(
                    parent,
                    "[BİLGİ] İncelenmesi gereken ek hakem bloğu kalmadı (Tam Mutabakat / Otonom Çözüm). Rapor hazırlanıyor...",
                )
            else:
                _pencereyi_ac()
                renk_sonuc = {
                    "A": (16, 185, 129),
                    "B": (153, 72, 236),
                    "IKISI_DE_HATALI": (70, 70, 245),
                    "IKISI_DE_DOGRU": (11, 158, 245),
                    "NOTR": (148, 163, 184),
                }
                ayna_etiket = {
                    "guclu": "Gecti",
                    "zayif": "Zayif",
                    "basarisiz": "Kayboldu",
                    "yok": "Yok",
                    "atlandi": "Yok",
                }
                toplam_incelenecek = len(incelenecek_indeksler)
                k_pos = 0
                while 0 <= k_pos < toplam_incelenecek:
                    blok_idx = incelenecek_indeksler[k_pos]
                    blok = bloklar[blok_idx]
                    temsilci = blok["temsilci_kayit"]
                    blok_kare_sayisi = blok["kare_sayisi"]
                    blok_aralik = f"Kare {blok['baslangic_kare']}-{blok['bitis_kare']}"

                    if on_ilerleme_cb:
                        try:
                            on_ilerleme_cb("hakem", k_pos + 1, toplam_incelenecek, toplam_ayrilik_bulunan, blok_kare_sayisi)
                        except TypeError:
                            try:
                                on_ilerleme_cb("hakem", k_pos + 1, toplam_incelenecek, toplam_ayrilik_bulunan)
                            except Exception:
                                pass
                        except Exception:
                            pass

                    ek_bilgi_satiri = ""
                    if otonom_mod:
                        ay = blok.get("ayna_bilgi", {})
                        iz = blok.get("iz_bilgi", {})
                        ay_a = ayna_etiket.get(ay.get("a", "yok"), "-")
                        ay_b = ayna_etiket.get(ay.get("b", "yok"), "-")
                        ek_bilgi_satiri = f"Ayna Testi: A={ay_a} | B={ay_b}  ||  BoT-SORT Iz: A={iz.get('a', 0)}k | B={iz.get('b', 0)}k"

                    ham_kare = _kare_coz_jpeg(temsilci["jpeg"])
                    tum_kararlar = [p for b_res in blok_karar_gecmisi if b_res for p in b_res]
                    ozet_anlik = _gecmisten_ozet_hesapla(tum_kararlar)
                    display_frame, disp_boxes_a, disp_boxes_b = _cift_model_kare_ciz(
                        ham_kare,
                        temsilci["boxes_a"],
                        temsilci["boxes_b"],
                        display_w,
                        display_h,
                        sol_model_adi,
                        sag_model_adi,
                        skor_goster=skor_goster,
                    )
                    _hakem_hud_ciz(
                        display_frame=display_frame,
                        display_w=display_w,
                        display_h=display_h,
                        sol_model_adi=sol_model_adi,
                        sag_model_adi=sag_model_adi,
                        n_a=len(temsilci["boxes_a"]),
                        n_b=len(temsilci["boxes_b"]),
                        ozet=ozet_anlik,
                        mutabakat_sayisi=mutabakat_sayisi,
                        sorunlu_sira=k_pos + 1,
                        toplam_sorunlu=toplam_incelenecek,
                        video_frame_no=temsilci["frame_no"],
                        toplam_kare=toplam_kare,
                        son_karar_ozeti=son_karar_ozeti,
                        geribildirim_rengi=geribildirim_rengi,
                        hud_goster=hud_goster,
                        blok_sira=k_pos + 1,
                        toplam_blok=toplam_incelenecek,
                        blok_kare_sayisi=blok_kare_sayisi,
                        blok_aralik=blok_aralik,
                        otonom_kritik_mod=otonom_mod,
                        ek_bilgi_satiri=ek_bilgi_satiri,
                    )

                    mouse_durumu["tiklandi"] = False
                    karar, secilen_idx = _hakem_etkilesim_bekle(
                        pencere_baslik=pencere_baslik,
                        display_frame=display_frame,
                        display_w=display_w,
                        display_h=display_h,
                        disp_boxes_a=disp_boxes_a,
                        disp_boxes_b=disp_boxes_b,
                        sol_model_adi=sol_model_adi,
                        sag_model_adi=sag_model_adi,
                        mouse_durumu=mouse_durumu,
                        pencere_kapandi_cb=_pencere_kapandi_mi,
                        ilk_gosterim_cb=_ilk_gosterim_tamamla,
                    )

                    if karar == "CIKIS":
                        if otonom_mod:
                            for rem_pos in range(k_pos, toplam_incelenecek):
                                rem_idx = incelenecek_indeksler[rem_pos]
                                if blok_kaynaklari[rem_idx] == "insan_kritik_bekliyor":
                                    blok_kaynaklari[rem_idx] = "belirsiz_pas"
                        gunluk_yaz(parent, "[BİLGİ] Kullanıcı hakemlik oturumunu sonlandırdı.")
                        break
                    if karar == "GERI":
                        if k_pos > 0:
                            k_pos -= 1
                            prev_b_idx = incelenecek_indeksler[k_pos]
                            blok_karar_gecmisi[prev_b_idx] = None
                            if otonom_mod:
                                blok_kaynaklari[prev_b_idx] = "insan_kritik_bekliyor"
                            son_karar_ozeti = "Onceki bloga donuldu"
                            geribildirim_rengi = (56, 189, 248)
                        else:
                            son_karar_ozeti = "Ilk bloktasiniz"
                            geribildirim_rengi = (245, 158, 11)
                        continue

                    kare_puanlari, temsilci_p = _blok_kararini_puanla(
                        karar=karar,
                        blok=blok,
                        secilen_idx=secilen_idx,
                    )
                    blok_karar_gecmisi[blok_idx] = kare_puanlari
                    blok_kaynaklari[blok_idx] = "insan_kritik" if otonom_mod else "manuel"
                    if blok_kare_sayisi > 1:
                        son_karar_ozeti = f"[{blok_kare_sayisi} kareye uygulandi] {temsilci_p['ozet']}"
                    else:
                        son_karar_ozeti = temsilci_p["ozet"]
                    geribildirim_rengi = renk_sonuc.get(karar, (255, 255, 255))
                    k_pos += 1

            tum_kararlar = [p for b_res in blok_karar_gecmisi if b_res for p in b_res]
            ozet_son = _gecmisten_ozet_hesapla(tum_kararlar)
            skor_a = ozet_son["skor_a"]
            skor_b = ozet_son["skor_b"]
            odul_a = ozet_son["odul_a"]
            odul_b = ozet_son["odul_b"]
            toplam_odul_a = ozet_son["toplam_odul_a"]
            toplam_odul_b = ozet_son["toplam_odul_b"]
            ceza_sayisi_a = ozet_son["ceza_sayisi_a"]
            ceza_sayisi_b = ozet_son["ceza_sayisi_b"]
            toplam_ceza_a = ozet_son["toplam_ceza_a"]
            toplam_ceza_b = ozet_son["toplam_ceza_b"]
            kacirma_a = ozet_son["kacirma_a"]
            kacirma_b = ozet_son["kacirma_b"]
            kacirma_cezasi_a = ozet_son["kacirma_cezasi_a"]
            kacirma_cezasi_b = ozet_son["kacirma_cezasi_b"]
            fazla_kutu_sayisi_a = ozet_son["fazla_kutu_sayisi_a"]
            fazla_kutu_sayisi_b = ozet_son["fazla_kutu_sayisi_b"]
            fazla_kutu_cezasi_a = ozet_son["fazla_kutu_cezasi_a"]
            fazla_kutu_cezasi_b = ozet_son["fazla_kutu_cezasi_b"]
            iou_mesafe_cezasi_a = ozet_son["iou_mesafe_cezasi_a"]
            iou_mesafe_cezasi_b = ozet_son["iou_mesafe_cezasi_b"]
            iou_list_a = ozet_son["iou_list_a"]
            iou_list_b = ozet_son["iou_list_b"]
            hakli_a = ozet_son["hakli_a"]
            hakli_b = ozet_son["hakli_b"]
            ikisi_hatali = ozet_son["ikisi_hatali"]
            ikisi_dogru = ozet_son["ikisi_dogru"]
            notr_sayisi = ozet_son["notr_sayisi"]
            ayrilik_sayisi = ozet_son["incelenen_ayrilik"]
            incelenen_blok = sum(1 for b in blok_karar_gecmisi if b is not None)

            if otonom_motor is not None:
                otonom_analiz = otonom_motor.sonuclari_derle(
                    bloklar=bloklar,
                    blok_kararlari=blok_karar_gecmisi,
                    blok_kaynaklari=blok_kaynaklari,
                    ozet_son=ozet_son,
                    toplam_kare=toplam_kare,
                    islenen_frame=islenen_frame,
                    mutabakat_sayisi=mutabakat_sayisi,
                    yakin_gecilen_sayisi=yakin_gecilen_sayisi,
                    sol_model_adi=sol_model_adi,
                    sag_model_adi=sag_model_adi,
                )

        else:
            # -------------------------------------------------------------
            # CANLI OYNATMA MODU (Tek model izleme veya duraklatmasız çift model)
            # -------------------------------------------------------------
            _pencereyi_ac()
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                frame_no += 1
                islenen_frame += 1

                if islenen_frame % 15 == 0:
                    dt = time.time() - son_fps_zamani
                    if dt > 0:
                        canli_fps = 15 / dt
                    son_fps_zamani = time.time()

                if tek_model_modu:
                    model = sol_model if sol_aktif else sag_model
                    ad = sol_model_adi if sol_aktif else sag_model_adi
                    sonuc = model.track(
                        frame, tracker="bytetrack.yaml", conf=guven_esigi,
                        persist=True, verbose=False, device=cihaz,
                    )[0]

                    kutu_adedi = len(sonuc.boxes) if sonuc.boxes is not None else 0
                    display_frame, olcek, off_x, off_y = _letterbox_yerlestir(frame, display_w, display_h)

                    if sonuc.boxes is not None and len(sonuc.boxes) > 0:
                        for kutu in sonuc.boxes:
                            x1 = int(round(float(kutu.xyxy[0][0]) * olcek + off_x))
                            y1 = int(round(float(kutu.xyxy[0][1]) * olcek + off_y))
                            x2 = int(round(float(kutu.xyxy[0][2]) * olcek + off_x))
                            y2 = int(round(float(kutu.xyxy[0][3]) * olcek + off_y))
                            guven = float(kutu.conf[0])
                            cls_id = int(kutu.cls[0]) if kutu.cls is not None else 0
                            cls_adi = model.names.get(cls_id, str(cls_id)) if hasattr(model, "names") else str(cls_id)

                            renk = (56, 189, 248) if sol_aktif else (244, 63, 94)
                            cv2.rectangle(display_frame, (x1, y1), (x2, y2), renk, 2)

                            if takip_cizgisi and kutu.id is not None:
                                tid = int(kutu.id[0])
                                cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                                if tid not in iz_gecmisi:
                                    iz_gecmisi[tid] = []
                                iz_gecmisi[tid].append((cx, cy))
                                if len(iz_gecmisi[tid]) > 25:
                                    iz_gecmisi[tid].pop(0)
                                pts = np.array(iz_gecmisi[tid], dtype=np.int32)
                                cv2.polylines(display_frame, [pts], isClosed=False, color=renk, thickness=2)

                            etiket = f"{cls_adi} %{int(guven * 100)}" if skor_goster else cls_adi
                            (tw, th), _ = cv2.getTextSize(etiket, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                            cv2.rectangle(display_frame, (x1, max(0, y1 - th - 6)), (x1 + tw + 6, max(th + 6, y1)), renk, -1)
                            cv2.putText(
                                display_frame, etiket, (x1 + 3, max(th, y1 - 3)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA,
                            )

                    if hud_goster:
                        hud_bg = display_frame.copy()
                        cv2.rectangle(hud_bg, (0, 0), (display_w, 48), (8, 20, 36), -1)
                        cv2.addWeighted(hud_bg, 0.75, display_frame, 0.25, 0, display_frame)

                        cv2.putText(display_frame, f"MODEL: {ad}", (18, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (56, 189, 248), 2)
                        cv2.putText(display_frame, f"Kare: {frame_no}/{toplam_kare}", (340, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
                        cv2.putText(display_frame, f"Kutu: {kutu_adedi}", (560, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                        cv2.putText(display_frame, f"FPS: {canli_fps:.1f}", (720, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (52, 211, 153), 1)
                        cv2.putText(display_frame, "[Bosluk]: Duraklat | [Q]: Cikis", (display_w - 360, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (203, 213, 225), 1)
                else:
                    boxes_a = _tahminleri_topla(sol_model, frame, guven_esigi, cihaz)
                    boxes_b = _tahminleri_topla(sag_model, frame, guven_esigi, cihaz)

                    alt_esik = max(0.18, guven_esigi - 0.14)
                    alt_boxes_a = _tahminleri_topla(sol_model, frame, alt_esik, cihaz) if (not boxes_a and boxes_b) else None
                    alt_boxes_b = _tahminleri_topla(sag_model, frame, alt_esik, cihaz) if (not boxes_b and boxes_a) else None

                    conf_list_a.extend(b["conf"] for b in boxes_a)
                    conf_list_b.extend(b["conf"] for b in boxes_b)
                    toplam_kutu_a += len(boxes_a)
                    toplam_kutu_b += len(boxes_b)
                    if boxes_a:
                        seri_a += 1
                        max_seri_a = max(max_seri_a, seri_a)
                    else:
                        seri_a = 0
                    if boxes_b:
                        seri_b += 1
                        max_seri_b = max(max_seri_b, seri_b)
                    else:
                        seri_b = 0

                    fh, fw = frame.shape[:2]
                    ayrilik_bilgi = _fikir_ayriligi_analizi(
                        boxes_a,
                        boxes_b,
                        frame_w=fw,
                        frame_h=fh,
                        alt_boxes_a=alt_boxes_a,
                        alt_boxes_b=alt_boxes_b,
                    )
                    if ayrilik_bilgi["ayrilik_var"]:
                        ayrilik_sayisi += 1
                        toplam_ayrilik_bulunan += 1
                    else:
                        mutabakat_sayisi += 1
                        if ayrilik_bilgi["yakin_gecildi"]:
                            yakin_gecilen_sayisi += 1

                    display_frame, _, _ = _cift_model_kare_ciz(
                        frame, boxes_a, boxes_b, display_w, display_h,
                        sol_model_adi, sag_model_adi, skor_goster=skor_goster,
                    )
                    if hud_goster:
                        ozet_canli = _gecmisten_ozet_hesapla([])
                        _hakem_hud_ciz(
                            display_frame, display_w, display_h,
                            sol_model_adi, sag_model_adi,
                            len(boxes_a), len(boxes_b),
                            ozet_canli, mutabakat_sayisi,
                            ayrilik_sayisi, max(1, toplam_ayrilik_bulunan),
                            frame_no, toplam_kare,
                            hud_goster=True,
                        )

                if yazici is not None:
                    try:
                        yazici.write(display_frame)
                    except Exception:
                        pass

                cv2.imshow(pencere_baslik, display_frame)
                _ilk_gosterim_tamamla()

                key = cv2.waitKey(max(1, int(1000 / fps))) & 0xFF
                if key in (ord("q"), ord("Q"), 27) or _pencere_kapandi_mi():
                    gunluk_yaz(parent, "[BİLGİ] Kullanıcı video oynatmayı durdurdu.")
                    break
                elif key == ord(" "):
                    while True:
                        k2 = cv2.waitKey(50) & 0xFF
                        if k2 in (ord(" "), ord("q"), ord("Q"), 27) or _pencere_kapandi_mi():
                            if k2 in (ord("q"), ord("Q"), 27) or _pencere_kapandi_mi():
                                ret = False
                            break
                    if not ret:
                        break

    finally:
        if cap.isOpened():
            cap.release()
        if yazici is not None:
            try:
                yazici.release()
                gunluk_yaz(parent, f"[OK] Video kaydı başarıyla tamamlandı: {cikti_video_yolu}")
            except Exception:
                pass
        if pencere_acildi:
            try:
                cv2.destroyWindow(pencere_baslik)
            except Exception:
                pass
            cv2.destroyAllWindows()
            cv2.waitKey(1)

    gecen_sure = max(0.1, time.time() - t0)
    gunluk_yaz(parent, f"[OK] Video analizi {gecen_sure:.1f} saniyede tamamlandı ({islenen_frame} kare işlendi).")

    # Sonuç İstatistiklerini Derle
    toplam_karar_a = odul_a + ceza_sayisi_a
    toplam_karar_b = odul_b + ceza_sayisi_b
    dogruluk_a = (odul_a / toplam_karar_a * 100) if toplam_karar_a > 0 else 100.0
    dogruluk_b = (odul_b / toplam_karar_b * 100) if toplam_karar_b > 0 else 100.0
    ort_conf_a = float(np.mean(conf_list_a)) if conf_list_a else 0.0
    ort_conf_b = float(np.mean(conf_list_b)) if conf_list_b else 0.0
    ort_iou_a = float(np.mean(iou_list_a)) if iou_list_a else 0.0
    ort_iou_b = float(np.mean(iou_list_b)) if iou_list_b else 0.0

    stats = {
        "analiz_modu": "otonom" if otonom_mod else "manuel",
        "toplam_sure_sn": round(gecen_sure, 2),
        "toplam_kare": toplam_kare,
        "islenen_frame": islenen_frame,
        "guven_esigi": guven_esigi,
        "skor_a": skor_a,
        "skor_b": skor_b,
        "dogruluk_a": dogruluk_a,
        "dogruluk_b": dogruluk_b,
        "odul_a": odul_a,
        "odul_b": odul_b,
        "toplam_odul_a": toplam_odul_a,
        "toplam_odul_b": toplam_odul_b,
        "ceza_sayisi_a": ceza_sayisi_a,
        "ceza_sayisi_b": ceza_sayisi_b,
        "toplam_ceza_a": toplam_ceza_a,
        "toplam_ceza_b": toplam_ceza_b,
        "kacirma_a": kacirma_a,
        "kacirma_b": kacirma_b,
        "kacirma_cezasi_a": kacirma_cezasi_a,
        "kacirma_cezasi_b": kacirma_cezasi_b,
        "fazla_kutu_sayisi_a": fazla_kutu_sayisi_a,
        "fazla_kutu_sayisi_b": fazla_kutu_sayisi_b,
        "fazla_kutu_cezasi_a": fazla_kutu_cezasi_a,
        "fazla_kutu_cezasi_b": fazla_kutu_cezasi_b,
        "iou_mesafe_cezasi_a": iou_mesafe_cezasi_a,
        "iou_mesafe_cezasi_b": iou_mesafe_cezasi_b,
        "ort_conf_a": ort_conf_a,
        "ort_conf_b": ort_conf_b,
        "ort_iou_a": ort_iou_a,
        "ort_iou_b": ort_iou_b,
        "toplam_kutu_a": toplam_kutu_a,
        "toplam_kutu_b": toplam_kutu_b,
        "seri_a": max_seri_a,
        "seri_b": max_seri_b,
        "mutabakat_sayisi": mutabakat_sayisi,
        "yakin_gecilen_sayisi": yakin_gecilen_sayisi,
        "ayrilik_sayisi": ayrilik_sayisi,
        "toplam_ayrilik_bulunan": toplam_ayrilik_bulunan,
        "toplam_blok": toplam_blok,
        "incelenen_blok": incelenen_blok,
        "hakli_a": hakli_a,
        "hakli_b": hakli_b,
        "ikisi_hatali": ikisi_hatali,
        "ikisi_dogru": ikisi_dogru,
        "notr_sayisi": notr_sayisi,
    }
    if otonom_analiz is not None:
        stats["otonom_analiz"] = otonom_analiz

    # Rapor PNG Oluşturma
    png_yolu = None
    if rapor_kaydet and not tek_model_modu and islenen_frame > 5:
        if on_ilerleme_cb:
            try:
                on_ilerleme_cb("rapor", 1, 1, toplam_ayrilik_bulunan, toplam_blok)
            except TypeError:
                try:
                    on_ilerleme_cb("rapor", 1, 1, toplam_ayrilik_bulunan)
                except Exception:
                    pass
            except Exception:
                pass
        try:
            png_yolu = karsilastirma_raporu_olustur(
                video_yolu=video_yolu,
                sol_model_adi=sol_model_adi,
                sag_model_adi=sag_model_adi,
                stats=stats,
            )
            gunluk_yaz(parent, f"[RAPOR] Hakem karşılaştırma raporu kaydedildi: {png_yolu}")
        except Exception as e:
            gunluk_yaz(parent, f"[UYARI] Rapor PNG oluşturulamadı: {e}")

    stats["png_yolu"] = str(png_yolu) if png_yolu else None

    # Callback varsa tetikle
    if on_tamamlandi_cb:
        try:
            on_tamamlandi_cb(stats)
        except Exception:
            pass

    return stats


def modelleri_videoda_karsilastir(
    video_yolu, sol_model_yolu, sag_model_yolu, sol_model_adi="Model A", sag_model_adi="Model B",
    guven_esigi=0.35, frame_boyutu=(640, 640), parent=None,
    analiz_modu="manuel", kritik_soru_limiti=5,
):
    """Geriye dönük uyumluluk sarmalayıcısı."""
    return canli_video_karsilastir_veya_izle(
        video_yolu=video_yolu,
        sol_model_yolu=sol_model_yolu,
        sag_model_yolu=sag_model_yolu,
        sol_model_adi=sol_model_adi,
        sag_model_adi=sag_model_adi,
        guven_esigi=guven_esigi,
        frame_boyutu=frame_boyutu,
        parent=parent,
        duraklat_ayrilikta=True,
        rapor_kaydet=True,
        analiz_modu=analiz_modu,
        kritik_soru_limiti=kritik_soru_limiti,
    )
