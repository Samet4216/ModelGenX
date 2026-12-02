"""Model Karşılaştırma - Fikir Ayrılığı Madenciliği, Zaman Çizelgesi, Kalman Yörünge Takibi ve Hakemlik (Ödül-Ceza) Sistemi.

Bu modül:
1. Fikir Ayrılığı Madenciliği (Disagreement Mining): İki modelin video veya frame üzerindeki
   tahminlerini karşılaştırarak anlaşamadıkları (biri görüp diğerinin görmediği veya kutuların uyuşmadığı)
   kareleri otomatik olarak yakalar.
2. Hata Şiddeti & Ağırlıklı Ceza (Severity Penalty):
   - Kutu fazlalığına göre katlamalı ceza (1 kutu: -1.0, 2 kutu: -2.0, 3+ kutu: -3.5 ~ -5.0).
   - Yüksek güven cezası: Hatalı kutunun güveni %85+ ise ceza katsayısı %30 artırılır.
   - Aşırı anormal kutu boyutu cezası.
3. Kalman Filtresi Yörünge Takibi & "Ortak Kaçırma (Shared Miss)" Tespiti:
   - 4+ karedir takip edilen bir cisim havada uçarken, bir karede HER İKİ MODEL DE 0 TESPİT VERİRSE,
     Kalman filtresi cismin tahmini konumunu kesikli turkuaz kutuyla gösterir ve her iki modeli de
     "Ortak Kaçırma" olarak hakem konsoluna sunar.
4. %5 Mutabakat Denetimi (Mutual Agreement Spot-Check):
   - Modellerin anlaştığı karelerin %3 - %5'i rastgele denetime tabi tutularak ortak halüsinasyonlar
     (örneğin ikisinin de kuşa/buluta uçak demesi) yakalanır.
5. Genişletilmiş 5'li Hakem Konsolu (Klavye: 1, 2, 3, 4, 5 / Boşluk):
   - [1] Model A Haklı (+1 Ödül A / -Ağırlıklı Ceza B)
   - [2] Model B Haklı (+1 Ödül B / -Ağırlıklı Ceza A)
   - [3] İkisi de Hatalı / Çift Ceza (-Ağırlıklı Ceza Her İkisine)
   - [4] İkisi de Doğru / Çift Ödül (+1 Her İkisine)
   - [5] Nötr / Pas (0 Puan)
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk

from ortak.log import gunluk_yaz
from ortak.dataset_surum import surum_guncelle

# Tema Renkleri
BG_ANA = "#040d18"
BG_KART = "#081626"
BG_KART_IC = "#0c1f36"
BORDER = "#1b3552"
FG_METIN = "#f8fafc"
FG_MUTED = "#94a3b8"
FG_DIM = "#64748b"

COLOR_MODEL_A = "#10b981"  # Yeşil
COLOR_MODEL_B = "#ec4899"  # Eflatun / Pembe
COLOR_MATCH = "#f59e0b"    # Sarı (Mutabakat)
COLOR_KALMAN = "#06b6d4"   # Turkuaz / Açık Mavi (Kalman Uyarısı)

BGR_MODEL_A = (129, 185, 16)   # Yeşil
BGR_MODEL_B = (200, 50, 240)   # Pembe / Eflatun
BGR_MATCH = (0, 215, 255)      # Sarı / Altın
BGR_KALMAN = (255, 230, 0)     # Açık Mavi / Turkuaz


@dataclass
class AnlasmazlikKaresi:
    """Modellerin fikir ayrılığı yaşadığı veya denetime tabi tutulan tek bir karenin veri modeli."""
    id: int
    kare_no: int
    zaman_sn: float
    ayrilik_tipi: str  # "only_a", "only_b", "iou_mismatch", "kalman_ortak_kacirma", "spot_check"
    aciklama: str
    frame_bgr: np.ndarray
    boxes_a: List[Dict[str, Any]] = field(default_factory=list)  # [{'xyxy': [...], 'conf': 0.85, 'cls': 0}]
    boxes_b: List[Dict[str, Any]] = field(default_factory=list)
    ceza_a: float = 1.0  # Hatalı çıkarsa A modeline kesilecek ağırlıklı ceza puanı
    ceza_b: float = 1.0  # Hatalı çıkarsa B modeline kesilecek ağırlıklı ceza puanı
    kalman_box: Optional[List[float]] = None  # Kalman ortak kaçırma durumunda tahmin edilen [x1, y1, x2, y2]
    karar: Optional[str] = None  # "A", "B", "IKISI_DE_HATALI", "IKISI_DE_DOGRU", "NOTR", None
    custom_boxes: Optional[List[Dict[str, Any]]] = None  # Kullanıcının elle çizdiği/düzelttiği kutular


@dataclass
class ModelKarsilastirmaSonucu:
    """Modellerin karşılaştırma analizinin kesin tipli veri sözleşmesi (Data Contract)."""
    toplam_kare: int
    islenen_frame: int
    fps: float
    mutabakat_sayisi: int
    anlasmazliklar: List[AnlasmazlikKaresi]
    sol_ad: str
    sag_ad: str
    toplam_frame: int = 0

    def __post_init__(self):
        if not self.toplam_frame and self.toplam_kare:
            self.toplam_frame = self.toplam_kare
        elif not self.toplam_kare and self.toplam_frame:
            self.toplam_kare = self.toplam_frame

    def to_dict(self) -> Dict[str, Any]:
        return {
            "toplam_kare": self.toplam_kare,
            "toplam_frame": self.toplam_frame,
            "islenen_frame": self.islenen_frame,
            "fps": self.fps,
            "mutabakat_sayisi": self.mutabakat_sayisi,
            "anlasmazliklar": self.anlasmazliklar,
            "sol_ad": self.sol_ad,
            "sag_ad": self.sag_ad,
        }

    def __getitem__(self, item):
        return getattr(self, item)

    def get(self, item, default=None):
        return getattr(self, item, default)


def compute_iou(box1: List[float], box2: List[float]) -> float:
    """İki kutu arasındaki Intersection over Union (IoU) oranını hesaplar."""
    x1 = max(box1[0], box2[0])
    y1 = max(box1[1], box2[1])
    x2 = min(box1[2], box2[2])
    y2 = min(box1[3], box2[3])
    inter_w = max(0.0, x2 - x1)
    inter_h = max(0.0, y2 - y1)
    inter_area = inter_w * inter_h
    area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
    area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
    union_area = area1 + area2 - inter_area
    if union_area <= 0:
        return 0.0
    return inter_area / union_area


def kutu_listesi_cikar(sonuc) -> List[Dict[str, Any]]:
    """YOLO result nesnesinden kutu koordinatları ve güven skorlarını çeker."""
    kutular = []
    if sonuc is None or sonuc.boxes is None or len(sonuc.boxes) == 0:
        return kutular
    for b in sonuc.boxes:
        xyxy = [float(v) for v in b.xyxy[0].tolist()]
        conf = float(b.conf[0].item()) if b.conf is not None else 0.0
        cls_id = int(b.cls[0].item()) if b.cls is not None else 0
        kutular.append({"xyxy": xyxy, "conf": conf, "cls": cls_id})
    return kutular


def hesapla_hata_siddeti(
    kutular: List[Dict[str, Any]],
    frame_sekil: Optional[Tuple[int, int]] = None,
) -> float:
    """Ayrılık durumunda modelin hatasının şiddetine göre ağırlıklı ceza katsayısı hesaplar.
    
    Özellikler:
    - Kutu Sayısı: 1 fazla kutu -> 1.0, 2 fazla kutu -> 2.0, 3+ fazla kutu -> 3.5 ~ 5.0 (aşırı halüsinasyon).
    - Güven Skoru: Yanlış kutunun güveni %85+ ise ceza %30 artar (kendinden çok emin olup yanılmak ağır cezadır).
    - Boyut Anomalisi: Ekranın %40'ından büyük absürt kutular %20 ek ceza alır.
    """
    n = len(kutular)
    if n == 0:
        return 1.0

    # 1. Kutu sayısı taban cezası
    if n == 1:
        taban = 1.0
    elif n == 2:
        taban = 2.0
    elif n == 3:
        taban = 3.5
    else:
        taban = 4.0 + (n - 3) * 0.5

    # 2. Güven çarpanı
    en_yuksek_conf = max((b.get("conf", 0.5) for b in kutular), default=0.5)
    if en_yuksek_conf >= 0.85:
        conf_carpan = 1.3
    elif en_yuksek_conf <= 0.45:
        conf_carpan = 0.85
    else:
        conf_carpan = 1.0

    # 3. Boyut anomalisi
    boyut_carpan = 1.0
    if frame_sekil and len(frame_sekil) >= 2:
        fh, fw = frame_sekil[:2]
        frame_alan = max(1, fw * fh)
        for b in kutular:
            xyxy = b.get("xyxy", [])
            if len(xyxy) == 4:
                bw = max(0.0, xyxy[2] - xyxy[0])
                bh = max(0.0, xyxy[3] - xyxy[1])
                if (bw * bh) / frame_alan > 0.40:
                    boyut_carpan = 1.2
                    break

    ceza = taban * conf_carpan * boyut_carpan
    return float(round(ceza, 1))


def karede_anlasmazlik_analizi(
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    iou_esigi: float = 0.40,
    frame_sekil: Optional[Tuple[int, int]] = None,
) -> Tuple[bool, str, str, float, float]:
    """İki modelin kutularını karşılaştırıp ayrılık olup olmadığını ve ceza katsayılarını tespit eder.

    Returns:
        (anlasmazlik_var_mi, ayrilik_tipi, aciklama, ceza_a, ceza_b)
    """
    nA = len(boxes_a)
    nB = len(boxes_b)

    if nA == 0 and nB == 0:
        return False, "mutabakat_bos", "İki model de nesne tespit etmedi.", 1.0, 1.0

    if nA > 0 and nB == 0:
        conf_a = max(b["conf"] for b in boxes_a)
        ceza_a = hesapla_hata_siddeti(boxes_a, frame_sekil)
        ceza_b = 1.5  # Nesneyi tamamen kaçırma cezası
        return (
            True,
            "only_a",
            f"Yalnızca Model A gördü ({nA} kutu, En yüksek güven: %{conf_a*100:.1f}) - Model B kaçırdı.",
            ceza_a,
            ceza_b,
        )

    if nB > 0 and nA == 0:
        conf_b = max(b["conf"] for b in boxes_b)
        ceza_b = hesapla_hata_siddeti(boxes_b, frame_sekil)
        ceza_a = 1.5  # Nesneyi tamamen kaçırma cezası
        return (
            True,
            "only_b",
            f"Yalnızca Model B gördü ({nB} kutu, En yüksek güven: %{conf_b*100:.1f}) - Model A kaçırdı.",
            ceza_a,
            ceza_b,
        )

    # İkisi de kutu bulduysa yakın / üst üste filtresi ile gerçek ayrılığı analiz et
    from etiket_islemleri.model_karsilastir_video_motor import _fikir_ayriligi_analizi

    fh, fw = (int(frame_sekil[0]), int(frame_sekil[1])) if frame_sekil is not None else (720, 1280)
    bilgi = _fikir_ayriligi_analizi(boxes_a, boxes_b, frame_w=fw, frame_h=fh)
    if not bilgi["ayrilik_var"]:
        aciklama = (
            f"Tam mutabakat ({nA} kutu karşılıklı eşleşti)."
            if not bilgi["yakin_gecildi"]
            else f"Yakın / üst üste hedef mutabakatı ({nA} vs {nB} kutu)."
        )
        return False, bilgi["sebep"], aciklama, 1.0, 1.0

    yalniz_a = bilgi["yalniz_a"]
    yalniz_b = bilgi["yalniz_b"]

    if yalniz_a and not yalniz_b:
        ceza_a = hesapla_hata_siddeti(yalniz_a, frame_sekil)
        return (
            True,
            "only_a",
            f"Model A fazladan {len(yalniz_a)} kutu tespit etti (Olası sahte alarm veya ekstra yakalama).",
            ceza_a,
            1.2,
        )

    if yalniz_b and not yalniz_a:
        ceza_b = hesapla_hata_siddeti(yalniz_b, frame_sekil)
        return (
            True,
            "only_b",
            f"Model B fazladan {len(yalniz_b)} kutu tespit etti (Olası sahte alarm veya ekstra yakalama).",
            1.2,
            ceza_b,
        )

    # Her iki tarafta da eşleşmeyen veya kayan kutular var
    ceza_a = hesapla_hata_siddeti(boxes_a, frame_sekil)
    ceza_b = hesapla_hata_siddeti(boxes_b, frame_sekil)
    return True, "iou_mismatch", f"Kutu konum/sayı uyuşmazlığı (A: {nA} kutu, B: {nB} kutu).", ceza_a, ceza_b


# =========================================================================
# KALMAN FİLTRESİ YÖRÜNGE TAKİBİ & "ORTAK KAÇIRMA (SHARED MISS)" MOTORU
# =========================================================================

def xyxy_to_cxcywh(box: List[float]) -> np.ndarray:
    x1, y1, x2, y2 = box
    return np.array([(x1 + x2) / 2.0, (y1 + y2) / 2.0, max(1.0, x2 - x1), max(1.0, y2 - y1)], dtype=float)


def cxcywh_to_xyxy(state: np.ndarray) -> List[float]:
    cx, cy, w, h = state[:4]
    return [float(cx - w / 2.0), float(cy - h / 2.0), float(cx + w / 2.0), float(cy + h / 2.0)]


class KalmanTrack:
    """Tek bir uçan nesnenin yörüngesini takip eden 2D Kalman Filtresi."""

    def __init__(self, track_id: int, init_box: List[float]):
        self.id = track_id
        cx, cy, w, h = xyxy_to_cxcywh(init_box)
        self.x = np.array([cx, cy, w, h, 0.0, 0.0], dtype=float)
        self.P = np.diag([10.0, 10.0, 10.0, 10.0, 100.0, 100.0])
        self.F = np.array([
            [1, 0, 0, 0, 1, 0],
            [0, 1, 0, 0, 0, 1],
            [0, 0, 1, 0, 0, 0],
            [0, 0, 0, 1, 0, 0],
            [0, 0, 0, 0, 1, 0],
            [0, 0, 0, 0, 0, 1],
        ], dtype=float)
        self.H = np.array([
            [1, 0, 0, 0, 0, 0],
            [0, 1, 0, 0, 0, 0],
            [0, 0, 1, 0, 0, 0],
            [0, 0, 0, 1, 0, 0],
        ], dtype=float)
        self.Q = np.diag([1.0, 1.0, 1.0, 1.0, 4.0, 4.0])
        self.R = np.diag([4.0, 4.0, 9.0, 9.0])
        self.hit_count = 1
        self.lost_count = 0
        self.last_pred_box = init_box

    def predict(self) -> List[float]:
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.last_pred_box = cxcywh_to_xyxy(self.x)
        return self.last_pred_box

    def update(self, box: List[float]):
        z = xyxy_to_cxcywh(box)
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        I = np.eye(6)
        self.P = (I - K @ self.H) @ self.P
        self.hit_count += 1
        self.lost_count = 0


class KalmanYorungeTakipcisi:
    """İki modelin ortak veya tekil tespitlerini takip eder; her iki model de
    ardışık takip edilen cismi aniden kaybederse 'Ortak Kaçırma' uyarısı verir.
    """

    def __init__(self, min_hit_esigi: int = 4, max_lost: int = 6):
        self.tracks: List[KalmanTrack] = []
        self.next_id = 1
        self.min_hit = min_hit_esigi
        self.max_lost = max_lost

    def guncelle_ve_kontrol_et(
        self,
        boxes_a: List[Dict[str, Any]],
        boxes_b: List[Dict[str, Any]],
        frame_sekil: Tuple[int, int],
    ) -> List[List[float]]:
        fh, fw = frame_sekil[:2]

        # Her iki modelin kutularını birleştir
        birlesik_kutular: List[List[float]] = []
        for b in boxes_a:
            birlesik_kutular.append(b["xyxy"])
        for b in boxes_b:
            b_xyxy = b["xyxy"]
            if not any(compute_iou(b_xyxy, bk) >= 0.35 for bk in birlesik_kutular):
                birlesik_kutular.append(b_xyxy)

        # Mevcut izlerin tahminini al
        for t in self.tracks:
            t.predict()

        eslesen_kutular = set()
        eslesen_izler = set()

        for t_idx, t in enumerate(self.tracks):
            best_iou = 0.0
            best_k_idx = -1
            for k_idx, box in enumerate(birlesik_kutular):
                if k_idx in eslesen_kutular:
                    continue
                iou = compute_iou(t.last_pred_box, box)
                if iou > best_iou:
                    best_iou = iou
                    best_k_idx = k_idx
            if best_iou >= 0.20 and best_k_idx != -1:
                t.update(birlesik_kutular[best_k_idx])
                eslesen_izler.add(t_idx)
                eslesen_kutular.add(best_k_idx)

        # Eşleşmeyen yeni tespitler için yeni yörünge aç
        for k_idx, box in enumerate(birlesik_kutular):
            if k_idx not in eslesen_kutular:
                self.tracks.append(KalmanTrack(self.next_id, box))
                self.next_id += 1

        # Ortak kaçırma kontrolü
        ortak_kacirmalar: List[List[float]] = []
        canli_izler: List[KalmanTrack] = []

        for t_idx, t in enumerate(self.tracks):
            if t_idx not in eslesen_izler:
                t.lost_count += 1
                # 4+ karedir takip edilen aktif cisim tam bu karede ikisi tarafından da kaybedildiyse
                if t.hit_count >= self.min_hit and t.lost_count == 1:
                    cx, cy = t.x[0], t.x[1]
                    if 0 <= cx <= fw and 0 <= cy <= fh:
                        ortak_kacirmalar.append(t.last_pred_box)

            if t.lost_count <= self.max_lost:
                cx, cy = t.x[0], t.x[1]
                if -150 <= cx <= fw + 150 and -150 <= cy <= fh + 150:
                    canli_izler.append(t)

        self.tracks = canli_izler
        return ortak_kacirmalar


# =========================================================================
# GÖRSELLEŞTİRME & BİRLEŞİK KARE ÇİZİMİ
# =========================================================================

def birlesik_kare_ciz(
    frame_bgr: np.ndarray,
    boxes_a: List[Dict[str, Any]],
    boxes_b: List[Dict[str, Any]],
    sol_ad: str = "Model A",
    sag_ad: str = "Model B",
    ayrilik_tipi: str = "mutabakat",
    kare_no: int = 1,
    toplam_kare: int = 1,
    kalman_box: Optional[List[float]] = None,
    custom_boxes: Optional[List[Dict[str, Any]]] = None,
) -> np.ndarray:
    """Canlı video veya inceleme için tek kare üzerine iki modelin kutularını, Kalman tahminini ve düzenlenen kutuları çizer."""
    out = frame_bgr.copy()
    h, w = out.shape[:2]

    # Elle Düzenlenen / Eklenen Özel Kutular: Altın / Turuncu
    if custom_boxes:
        for cb in custom_boxes:
            box = cb["xyxy"] if isinstance(cb, dict) else cb
            x1, y1, x2, y2 = map(int, box)
            cv2.rectangle(out, (x1, y1), (x2, y2), (0, 215, 255), 2)
            c_txt = "✏️ Elle Duzeltilen"
            (tw, th), _ = cv2.getTextSize(c_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(out, (x1, max(0, y1 - th - 6)), (x1 + tw + 4, max(th + 6, y1)), (0, 215, 255), -1)
            cv2.putText(out, c_txt, (x1 + 2, max(th + 2, y1 - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)

    # Kalman Tahmin Kutusu (Turkuaz - Kesikli Çizgi Hissi)
    if kalman_box is not None and len(kalman_box) == 4:
        kx1, ky1, kx2, ky2 = map(int, kalman_box)
        kx1 = max(0, min(w - 1, kx1))
        ky1 = max(0, min(h - 1, ky1))
        kx2 = max(0, min(w - 1, kx2))
        ky2 = max(0, min(h - 1, ky2))
        cv2.rectangle(out, (kx1, ky1), (kx2, ky2), BGR_KALMAN, 2)
        k_txt = "⚠️ KALMAN TAHMİNİ (Ortak Kaçırma)"
        (tw, th), _ = cv2.getTextSize(k_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(out, (kx1, max(0, ky1 - th - 6)), (kx1 + tw + 6, max(th + 6, ky1)), BGR_KALMAN, -1)
        cv2.putText(out, k_txt, (kx1 + 3, max(th + 2, ky1 - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)

    # Model A kutuları: Yeşil
    for b in boxes_a:
        x1, y1, x2, y2 = map(int, b["xyxy"])
        cv2.rectangle(out, (x1, y1), (x2, y2), BGR_MODEL_A, 2)
        etiket = f"A: %{b['conf']*100:.0f}"
        (tw, th), _ = cv2.getTextSize(etiket, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(out, (x1, max(0, y1 - th - 6)), (x1 + tw + 4, max(th + 6, y1)), BGR_MODEL_A, -1)
        cv2.putText(out, etiket, (x1 + 2, max(th + 2, y1 - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)

    # Model B kutuları: Pembe/Mor
    for b in boxes_b:
        x1, y1, x2, y2 = map(int, b["xyxy"])
        cv2.rectangle(out, (x1, y1), (x2, y2), BGR_MODEL_B, 2)
        etiket = f"B: %{b['conf']*100:.0f}"
        (tw, th), _ = cv2.getTextSize(etiket, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        cv2.rectangle(out, (x2 - tw - 4, max(0, y1 - th - 6)), (x2, max(th + 6, y1)), BGR_MODEL_B, -1)
        cv2.putText(out, etiket, (x2 - tw - 2, max(th + 2, y1 - 3)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

    # Üst Bilgi Başlığı (HUD)
    cv2.rectangle(out, (0, 0), (w, 42), (8, 16, 26), -1)
    cv2.line(out, (0, 42), (w, 42), (27, 53, 82), 1)

    # Sol model etiketi
    cv2.putText(out, f"● {sol_ad} ({len(boxes_a)} kutu)", (14, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, BGR_MODEL_A, 2, cv2.LINE_AA)
    # Sağ model etiketi
    cv2.putText(out, f"● {sag_ad} ({len(boxes_b)} kutu)", (w - 270, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, BGR_MODEL_B, 2, cv2.LINE_AA)

    # Orta durum rozeti
    if ayrilik_tipi == "kalman_ortak_kacirma":
        badge_txt = "⚠️ KALMAN YÖRÜNGE UYARISI: Her İki Model de Kaçırdı!"
        badge_bgr = (255, 180, 0)
    elif ayrilik_tipi == "spot_check":
        badge_txt = "🔍 RASTGELE DENETİM (%5 Mutabakat Kontrolü)"
        badge_bgr = (0, 200, 255)
    elif ayrilik_tipi.startswith("only_a"):
        badge_txt = "⚔️ AYRILIK (Yalnızca Model A)"
        badge_bgr = (40, 160, 40)
    elif ayrilik_tipi.startswith("only_b"):
        badge_txt = "⚔️ AYRILIK (Yalnızca Model B)"
        badge_bgr = (180, 40, 180)
    elif ayrilik_tipi == "iou_mismatch":
        badge_txt = "⚔️ AYRILIK (Kutu / Konum Uyuşmazlığı)"
        badge_bgr = (0, 140, 255)
    else:
        badge_txt = "✔ MUTABAKAT"
        badge_bgr = (120, 120, 120)

    (bw, bh), _ = cv2.getTextSize(badge_txt, cv2.FONT_HERSHEY_SIMPLEX, 0.52, 2)
    bx = (w - bw) // 2
    cv2.putText(out, badge_txt, (bx, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.52, badge_bgr, 2, cv2.LINE_AA)

    # Alt Köşe Kare Bilgisi
    kare_txt = f"Frame: {kare_no}/{toplam_kare}"
    cv2.putText(out, kare_txt, (14, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1, cv2.LINE_AA)

    return out


# =========================================================================
# KUTU DÜZENLEME & ÇİZME MODAL PENCERESİ (MANUEL DOĞRULAMA / ACTIVE LEARNING)
# =========================================================================

class KutuDuzenlemePenceresi:
    """Tek bir karede kutuları farenin sol tuşuyla çizme, silme ve düzenleme penceresi."""

    def __init__(self, parent_hakem: "AnlasmazlikZamanCizelgesiPaneli", item: AnlasmazlikKaresi):
        self.hakem = parent_hakem
        self.item = item
        self.pencere = tk.Toplevel(parent_hakem.pencere)
        self.pencere.title(f"✏️ Kutu Düzenle & Çiz — Kare #{item.kare_no}")
        self.pencere.geometry("1100x760")
        self.pencere.minsize(900, 600)
        self.pencere.configure(bg=BG_ANA)
        self.pencere.transient(parent_hakem.pencere)
        self.pencere.grab_set()

        self.img_bgr = item.frame_bgr.copy()
        self.img_h, self.img_w = self.img_bgr.shape[:2]

        # Başlangıç kutuları (mevcut custom, yoksa Model A kutuları)
        self.boxes: List[List[float]] = []
        if getattr(item, "custom_boxes", None) is not None:
            self.boxes = [list(b["xyxy"]) if isinstance(b, dict) else list(b) for b in item.custom_boxes]
        elif item.karar == "B" or (not item.boxes_a and item.boxes_b):
            self.boxes = [list(b["xyxy"]) for b in item.boxes_b]
        else:
            self.boxes = [list(b["xyxy"]) for b in item.boxes_a]

        self.secili_idx = -1
        self.cizim_baslangic: Optional[Tuple[float, float]] = None
        self.gecici_kutu_id = None
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.tk_img = None

        self._kur()
        self._tuslari_bagla()
        self.pencere.after(50, self._yeniden_ciz)

    def _kur(self):
        # Üst Araç Çubuğu
        ust_bar = tk.Frame(self.pencere, bg=BG_KART, padx=12, pady=8, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER)
        ust_bar.pack(fill="x", padx=10, pady=(10, 6))

        tk.Label(ust_bar, text=f"✏️ Kare #{self.item.kare_no} Kutu Düzenleme Modu", bg=BG_KART, fg="#38bdf8", font=("Segoe UI", 10, "bold")).pack(side="left")

        # Hızlı Butonlar
        tk.Button(
            ust_bar, text=f"🟢 {self.hakem.sol_ad} Kutularını Al", bg="#064e3b", activebackground="#059669", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, padx=8, pady=4, cursor="hand2", command=self._model_a_kutulari_al
        ).pack(side="left", padx=(14, 4))

        tk.Button(
            ust_bar, text=f"🟣 {self.hakem.sag_ad} Kutularını Al", bg="#701a75", activebackground="#db2777", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, padx=8, pady=4, cursor="hand2", command=self._model_b_kutulari_al
        ).pack(side="left", padx=4)

        tk.Button(
            ust_bar, text="🧹 Tümünü Temizle (Negatif)", bg="#7f1d1d", activebackground="#b91c1c", fg="white",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, padx=8, pady=4, cursor="hand2", command=self._temizle
        ).pack(side="left", padx=4)

        self.lbl_bilgi = tk.Label(
            ust_bar, text="💡 Sol tıkla sürükle: Kutu çiz  |  Sağ tık: Kutuyu sil  |  [Enter]: Onayla",
            bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "italic")
        )
        self.lbl_bilgi.pack(side="right")

        # Orta Canvas Alanı
        self.canvas = tk.Canvas(self.pencere, bg="#020610", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=10, pady=4)
        self.canvas.bind("<Configure>", lambda _e: self._yeniden_ciz())
        self.canvas.bind("<ButtonPress-1>", self._on_sol_tik_bas)
        self.canvas.bind("<B1-Motion>", self._on_sol_tik_surukle)
        self.canvas.bind("<ButtonRelease-1>", self._on_sol_tik_birak)
        self.canvas.bind("<Button-3>", self._on_sag_tik)

        # Alt Buton Çubuğu
        alt_bar = tk.Frame(self.pencere, bg=BG_ANA, padx=10, pady=8)
        alt_bar.pack(fill="x", padx=10, pady=(4, 10))

        tk.Button(
            alt_bar, text="❌ İptal (ESC)", bg="#1e293b", activebackground="#334155", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=14, pady=8, cursor="hand2", command=self.pencere.destroy
        ).pack(side="left")

        # Hedef 2'ye Kaydet & İlerle
        tk.Button(
            alt_bar, text=f"💾 Set 2'ye Gönder ({self.hakem.sag_ad}) & İlerle", bg="#831843", activebackground="#ec4899", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=16, pady=8, cursor="hand2",
            command=lambda: self._onayla_ve_gonder("B")
        ).pack(side="right", padx=(8, 0))

        # Hedef 1'e Kaydet & İlerle
        tk.Button(
            alt_bar, text=f"✅ [Enter] Set 1'e Gönder ({self.hakem.sol_ad}) & İlerle", bg="#065f46", activebackground="#10b981", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=18, pady=8, cursor="hand2",
            command=lambda: self._onayla_ve_gonder("A")
        ).pack(side="right")

    def _tuslari_bagla(self):
        self.pencere.bind("<Return>", lambda _e: self._onayla_ve_gonder("A"))
        self.pencere.bind("<KP_Enter>", lambda _e: self._onayla_ve_gonder("A"))
        self.pencere.bind("<Escape>", lambda _e: self.pencere.destroy())
        self.pencere.bind("<Delete>", lambda _e: self._seciliyi_sil())
        self.pencere.bind("<BackSpace>", lambda _e: self._seciliyi_sil())
        self.pencere.bind("z", lambda _e: self._son_kutuyu_geri_al())
        self.pencere.bind("Z", lambda _e: self._son_kutuyu_geri_al())

    def _model_a_kutulari_al(self):
        self.boxes = [list(b["xyxy"]) for b in self.item.boxes_a]
        self._yeniden_ciz()

    def _model_b_kutulari_al(self):
        self.boxes = [list(b["xyxy"]) for b in self.item.boxes_b]
        self._yeniden_ciz()

    def _temizle(self):
        self.boxes = []
        self._yeniden_ciz()

    def _son_kutuyu_geri_al(self):
        if self.boxes:
            self.boxes.pop()
            self._yeniden_ciz()

    def _seciliyi_sil(self):
        if 0 <= self.secili_idx < len(self.boxes):
            self.boxes.pop(self.secili_idx)
            self.secili_idx = -1
            self._yeniden_ciz()

    def _yeniden_ciz(self):
        cw = max(100, self.canvas.winfo_width())
        ch = max(100, self.canvas.winfo_height())
        if cw <= 1 or ch <= 1:
            return

        self.scale = min((cw - 20) / self.img_w, (ch - 20) / self.img_h, 1.0)
        tw = int(self.img_w * self.scale)
        th = int(self.img_h * self.scale)
        self.offset_x = (cw - tw) // 2
        self.offset_y = (ch - th) // 2

        rgb = cv2.cvtColor(self.img_bgr, cv2.COLOR_BGR2RGB)
        im_pil = Image.fromarray(rgb).resize((tw, th), Image.Resampling.LANCZOS)
        self.tk_img = ImageTk.PhotoImage(im_pil)

        self.canvas.delete("all")
        self.canvas.create_image(self.offset_x, self.offset_y, image=self.tk_img, anchor="nw")

        # Kutuları çiz
        for i, box in enumerate(self.boxes):
            x1, y1, x2, y2 = box
            sx1 = self.offset_x + int(x1 * self.scale)
            sy1 = self.offset_y + int(y1 * self.scale)
            sx2 = self.offset_x + int(x2 * self.scale)
            sy2 = self.offset_y + int(y2 * self.scale)
            renk = "#f59e0b" if i == self.secili_idx else "#38bdf8"
            self.canvas.create_rectangle(sx1, sy1, sx2, sy2, outline=renk, width=2)
            self.canvas.create_text(sx1 + 4, sy1 - 8, text=f"Kutu #{i+1}", fill=renk, font=("Segoe UI", 9, "bold"), anchor="w")

    def _on_sol_tik_bas(self, event):
        ox = (event.x - self.offset_x) / max(0.001, self.scale)
        oy = (event.y - self.offset_y) / max(0.001, self.scale)
        ox = max(0.0, min(float(self.img_w), ox))
        oy = max(0.0, min(float(self.img_h), oy))
        self.cizim_baslangic = (ox, oy)
        self.gecici_kutu_id = None

    def _on_sol_tik_surukle(self, event):
        if not self.cizim_baslangic:
            return
        sx1 = self.offset_x + int(self.cizim_baslangic[0] * self.scale)
        sy1 = self.offset_y + int(self.cizim_baslangic[1] * self.scale)
        sx2, sy2 = event.x, event.y
        if self.gecici_kutu_id:
            self.canvas.delete(self.gecici_kutu_id)
        self.gecici_kutu_id = self.canvas.create_rectangle(sx1, sy1, sx2, sy2, outline="#10b981", width=2, dash=(4, 2))

    def _on_sol_tik_birak(self, event):
        if not self.cizim_baslangic:
            return
        if self.gecici_kutu_id:
            self.canvas.delete(self.gecici_kutu_id)
            self.gecici_kutu_id = None

        ox1, oy1 = self.cizim_baslangic
        ox2 = (event.x - self.offset_x) / max(0.001, self.scale)
        oy2 = (event.y - self.offset_y) / max(0.001, self.scale)
        ox2 = max(0.0, min(float(self.img_w), ox2))
        oy2 = max(0.0, min(float(self.img_h), oy2))
        self.cizim_baslangic = None

        x1, x2 = min(ox1, ox2), max(ox1, ox2)
        y1, y2 = min(oy1, oy2), max(oy1, oy2)

        # En az 10x10 piksel kutuları kabul et
        if (x2 - x1) >= 10 and (y2 - y1) >= 10:
            self.boxes.append([x1, y1, x2, y2])
            self.secili_idx = len(self.boxes) - 1
            self._yeniden_ciz()

    def _on_sag_tik(self, event):
        ox = (event.x - self.offset_x) / max(0.001, self.scale)
        oy = (event.y - self.offset_y) / max(0.001, self.scale)
        for i in reversed(range(len(self.boxes))):
            x1, y1, x2, y2 = self.boxes[i]
            if x1 <= ox <= x2 and y1 <= oy <= y2:
                self.boxes.pop(i)
                self.secili_idx = -1
                self._yeniden_ciz()
                return

    def _onayla_ve_gonder(self, hedef_karar: str = "A"):
        self.item.custom_boxes = [{"xyxy": b, "conf": 1.0, "cls": 0} for b in self.boxes]
        self.pencere.destroy()
        self.hakem._oy_ver(hedef_karar)


# =========================================================================
# ANLAŞMAZLIK ZAMAN ÇİZELGESİ & 5'Lİ HAKEMLİK KONSOLU
# =========================================================================

class AnlasmazlikZamanCizelgesiPaneli:
    """Modeller arasındaki anlaşmazlıkları gösteren zaman çizelgesi ve 5'li hakemlik konsolu."""

    def __init__(
        self,
        parent,
        anlasmazliklar: List[AnlasmazlikKaresi],
        sol_model_adi: str = "Model A",
        sag_model_adi: str = "Model B",
        toplam_kare: int = 0,
        fps: float = 30.0,
    ):
        self.parent = parent
        self.anlasmazliklar = anlasmazliklar
        self.sol_ad = sol_model_adi
        self.sag_ad = sag_model_adi
        self.toplam_kare = toplam_kare
        self.fps = fps if fps > 0 else 30.0
        self.su_anki_indeks = 0

        # Skorlar (Ödül / Ceza Puanları)
        self.puan_a: float = 0.0
        self.puan_b: float = 0.0
        self.dogru_a: int = 0
        self.ceza_a_toplam: float = 0.0
        self.dogru_b: int = 0
        self.ceza_b_toplam: float = 0.0
        self.cift_hata_sayisi: int = 0
        self.cift_dogru_sayisi: int = 0
        self.notr_sayisi: int = 0

        # Otomatik İki Farklı Eğitim Seti Yolu (Varsayılan olarak kullanıcı klasöründe anında hazır)
        varsayilan_ana = Path.home() / "Downloads" / "ModelGenX_Hakem_Egitim_Seti"
        self.hedef_set_a = tk.StringVar(value=str(varsayilan_ana / "Set_1_ModelA_Onayli"))
        self.hedef_set_b = tk.StringVar(value=str(varsayilan_ana / "Set_2_ModelB_Ozel"))
        self.oto_aktar_var = tk.BooleanVar(value=True)

        # Geri Alma (Undo - Z Tuşu) Yığını
        self.undo_stack: List[Dict[str, Any]] = []

        self.pencere = tk.Toplevel(parent)
        self.pencere.title(f"⚖️ Model Karşılaştırma & Hakemlik Konsolu — {self.sol_ad} vs {self.sag_ad}")
        self.pencere.geometry("1240x860")
        self.pencere.minsize(1020, 720)
        self.pencere.configure(bg=BG_ANA)
        self.pencere.transient(parent)

        self._kur_arayuz()
        self._kareyi_goster(0)
        self._klavye_bagla()

    def _kur_arayuz(self):
        # 1. Üst Panel: Skor Kartları (Canlı Hakemlik Tablosu)
        skor_bar = tk.Frame(self.pencere, bg=BG_KART, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=16, pady=8)
        skor_bar.pack(fill="x", padx=12, pady=(10, 6))
        skor_bar.columnconfigure(0, weight=3)
        skor_bar.columnconfigure(1, weight=2)
        skor_bar.columnconfigure(2, weight=3)

        # Sol Model Kartı
        f_a = tk.Frame(skor_bar, bg=BG_KART_IC, bd=1, relief="flat", highlightthickness=1, highlightbackground=COLOR_MODEL_A, padx=12, pady=6)
        f_a.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        tk.Label(f_a, text=f"🟢 {self.sol_ad}", bg=BG_KART_IC, fg=COLOR_MODEL_A, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.lbl_puan_a = tk.Label(f_a, text="0.0 Puan", bg=BG_KART_IC, fg="#ffffff", font=("Segoe UI", 16, "bold"))
        self.lbl_puan_a.pack(anchor="w", pady=(2, 0))
        self.lbl_detay_a = tk.Label(f_a, text="Haklı: 0 (+0)  ·  Ceza: -0.0", bg=BG_KART_IC, fg=FG_MUTED, font=("Segoe UI", 8))
        self.lbl_detay_a.pack(anchor="w")

        # Orta VS & Durum
        f_mid = tk.Frame(skor_bar, bg=BG_KART, padx=8)
        f_mid.grid(row=0, column=1, sticky="nsew")
        tk.Label(f_mid, text="⚔️  HAKEMLİK SKORU", bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 9, "bold")).pack()
        self.lbl_skor_vs = tk.Label(f_mid, text="0.0 — 0.0", bg=BG_KART, fg="#fbbf24", font=("Segoe UI", 17, "bold"))
        self.lbl_skor_vs.pack(pady=1)
        self.lbl_durum_lider = tk.Label(f_mid, text="Henüz oylama yapılmadı", bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8, "italic"))
        self.lbl_durum_lider.pack()

        # Sağ Model Kartı
        f_b = tk.Frame(skor_bar, bg=BG_KART_IC, bd=1, relief="flat", highlightthickness=1, highlightbackground=COLOR_MODEL_B, padx=12, pady=6)
        f_b.grid(row=0, column=2, sticky="nsew", padx=(8, 0))
        tk.Label(f_b, text=f"🟣 {self.sag_ad}", bg=BG_KART_IC, fg=COLOR_MODEL_B, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.lbl_puan_b = tk.Label(f_b, text="0.0 Puan", bg=BG_KART_IC, fg="#ffffff", font=("Segoe UI", 16, "bold"))
        self.lbl_puan_b.pack(anchor="w", pady=(2, 0))
        self.lbl_detay_b = tk.Label(f_b, text="Haklı: 0 (+0)  ·  Ceza: -0.0", bg=BG_KART_IC, fg=FG_MUTED, font=("Segoe UI", 8))
        self.lbl_detay_b.pack(anchor="w")

        # =========================================================================
        # 1.5. HIZLI AKTİF ÖĞRENME & İKİ FARKLI EĞİTİM SETİ HEDEFİ BARI
        # =========================================================================
        set_bar = tk.Frame(self.pencere, bg=BG_KART, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=12, pady=6)
        set_bar.pack(fill="x", padx=12, pady=(0, 6))
        set_bar.columnconfigure(1, weight=1)
        set_bar.columnconfigure(4, weight=1)

        # Hedef 1 (Model A)
        tk.Label(set_bar, text="📁 Set 1 (Model A):", bg=BG_KART, fg=COLOR_MODEL_A, font=("Segoe UI", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 4))
        e_set_a = tk.Entry(set_bar, textvariable=self.hedef_set_a, bg="#030c17", fg="#ffffff", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#064e3b")
        e_set_a.grid(row=0, column=1, sticky="ew", padx=(0, 4), ipady=2)
        tk.Button(set_bar, text="Seç", bg="#064e3b", activebackground="#059669", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=6, pady=1, command=self._set_a_sec).grid(row=0, column=2, padx=(0, 10))

        # Hedef 2 (Model B)
        tk.Label(set_bar, text="📁 Set 2 (Model B):", bg=BG_KART, fg=COLOR_MODEL_B, font=("Segoe UI", 8, "bold")).grid(row=0, column=3, sticky="w", padx=(0, 4))
        e_set_b = tk.Entry(set_bar, textvariable=self.hedef_set_b, bg="#030c17", fg="#ffffff", font=("Segoe UI", 8), bd=0, highlightthickness=1, highlightbackground="#701a75")
        e_set_b.grid(row=0, column=4, sticky="ew", padx=(0, 4), ipady=2)
        tk.Button(set_bar, text="Seç", bg="#701a75", activebackground="#db2777", fg="white", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=6, pady=1, command=self._set_b_sec).grid(row=0, column=5, padx=(0, 10))

        # Otomatik İlerle & Z Tuşu Bilgilendirmesi
        f_oto = tk.Frame(set_bar, bg=BG_KART)
        f_oto.grid(row=0, column=6, sticky="e")
        chk = tk.Checkbutton(f_oto, text="⚡ Otomatik Eğitime Yaz & İlerle", variable=self.oto_aktar_var, bg=BG_KART, fg="#38bdf8", selectcolor="#082f49", activebackground=BG_KART, activeforeground="#38bdf8", font=("Segoe UI", 8, "bold"))
        chk.pack(side="left", padx=(0, 8))
        tk.Label(f_oto, text="[↩️ Z: Geri Al]", bg="#1e293b", fg="#facc15", font=("Segoe UI", 8, "bold"), padx=6, pady=2).pack(side="left")

        # 2. Orta Alan: Fikir Ayrılığı Görseli
        orta_panel = tk.Frame(self.pencere, bg=BG_KART, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=12, pady=8)
        orta_panel.pack(fill="both", expand=True, padx=12, pady=(0, 6))

        # Üst Rozet & Ayrılık Bilgisi
        self.bilgi_bar = tk.Frame(orta_panel, bg="#0b1b2d", padx=10, pady=6, bd=1, relief="flat", highlightthickness=1, highlightbackground="#1b3a5c")
        self.bilgi_bar.pack(fill="x", pady=(0, 6))

        self.lbl_kare_baslik = tk.Label(
            self.bilgi_bar, text="⚠️ Ayrılık #1", bg="#0b1b2d", fg="#38bdf8", font=("Segoe UI", 9, "bold")
        )
        self.lbl_kare_baslik.pack(side="left")

        self.lbl_kare_aciklama = tk.Label(
            self.bilgi_bar, text="Analiz yükleniyor...", bg="#0b1b2d", fg="#ffffff", font=("Segoe UI", 8)
        )
        self.lbl_kare_aciklama.pack(side="left", padx=(12, 0))

        self.lbl_mevcut_karar_badge = tk.Label(
            self.bilgi_bar, text="⏳ Karar Verilmedi", bg="#1e293b", fg="#94a3b8", font=("Segoe UI", 8, "bold"), padx=8, pady=2
        )
        self.lbl_mevcut_karar_badge.pack(side="right")

        # Görsel Alanı
        self.lbl_gorsel = tk.Label(orta_panel, bg="#020610")
        self.lbl_gorsel.pack(fill="both", expand=True)

        # 3. Alt Alan 1: Zaman Çizelgesi (Timeline Slider)
        time_box = tk.Frame(self.pencere, bg=BG_KART, bd=1, relief="flat", highlightthickness=1, highlightbackground=BORDER, padx=14, pady=6)
        time_box.pack(fill="x", padx=12, pady=(0, 6))

        t_hdr = tk.Frame(time_box, bg=BG_KART)
        t_hdr.pack(fill="x", pady=(0, 2))
        tk.Label(t_hdr, text="⏱️  İhtilaf & Denetim Zaman Çizelgesi", bg=BG_KART, fg="#f59e0b", font=("Segoe UI", 8, "bold")).pack(side="left")
        self.lbl_time_pos = tk.Label(t_hdr, text=f"Toplam {len(self.anlasmazliklar)} İnceleme Karesi", bg=BG_KART, fg=FG_MUTED, font=("Segoe UI", 8))
        self.lbl_time_pos.pack(side="right")

        self.timeline_var = tk.IntVar(value=0)
        self.timeline_scale = ttk.Scale(
            time_box,
            from_=0,
            to=max(0, len(self.anlasmazliklar) - 1),
            orient="horizontal",
            variable=self.timeline_var,
            command=self._on_timeline_kaydir,
        )
        self.timeline_scale.pack(fill="x", pady=2)

        # 4. Alt Alan 2: 5'Lİ HAKEMLİK / ÖDÜL - CEZA BUTONLARI
        btn_bar = tk.Frame(self.pencere, bg=BG_ANA, pady=2)
        btn_bar.pack(fill="x", padx=12, pady=(0, 10))

        # Sol/Sağ Gezinme Butonları
        tk.Button(
            btn_bar, text="◀ Sol Ok", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=self._onceki_kare,
        ).pack(side="left", padx=(0, 4))

        tk.Button(
            btn_bar, text="Sağ Ok ▶", bg="#1e293b", activebackground="#334155",
            fg="white", font=("Segoe UI", 9, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=self._sonraki_kare,
        ).pack(side="left", padx=(0, 8))

        # [1] Model A Haklı Butonu
        self.btn_karar_a = tk.Button(
            btn_bar,
            text=f"🟢 [1] {self.sol_ad} Haklı",
            bg="#065f46", activebackground="#10b981", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=lambda: self._oy_ver("A"),
        )
        self.btn_karar_a.pack(side="left", fill="x", expand=True, padx=2)

        # [2] Model B Haklı Butonu
        self.btn_karar_b = tk.Button(
            btn_bar,
            text=f"🟣 [2] {self.sag_ad} Haklı",
            bg="#831843", activebackground="#ec4899", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=lambda: self._oy_ver("B"),
        )
        self.btn_karar_b.pack(side="left", fill="x", expand=True, padx=2)

        # [3] İkisi de Hatalı / Çift Ceza
        self.btn_karar_cift_hata = tk.Button(
            btn_bar,
            text="❌ [3] İkisi de Hatalı / Çift Ceza",
            bg="#991b1b", activebackground="#ef4444", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=lambda: self._oy_ver("IKISI_DE_HATALI"),
        )
        self.btn_karar_cift_hata.pack(side="left", fill="x", expand=True, padx=2)

        # [4] İkisi de Doğru / Çift Ödül (Spot Check)
        self.btn_karar_cift_dogru = tk.Button(
            btn_bar,
            text="🏆 [4] İkisi de Doğru",
            bg="#92400e", activebackground="#f59e0b", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=lambda: self._oy_ver("IKISI_DE_DOGRU"),
        )
        self.btn_karar_cift_dogru.pack(side="left", fill="x", expand=True, padx=2)

        # [5] Nötr / Pas
        self.btn_karar_notr = tk.Button(
            btn_bar,
            text="⚪ [5] Nötr / Pas",
            bg="#334155", activebackground="#475569", fg="#cbd5e1",
            font=("Segoe UI", 8), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=lambda: self._oy_ver("NOTR"),
        )
        self.btn_karar_notr.pack(side="left", fill="x", expand=True, padx=2)

        # [M] Kutu Düzenle Butonu
        self.btn_kutu_duzenle = tk.Button(
            btn_bar,
            text="✏️ [M] Kutu Düzenle",
            bg="#4338ca", activebackground="#6366f1", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=self._kutu_duzenleme_penceresi_ac,
        )
        self.btn_kutu_duzenle.pack(side="left", padx=(4, 2))

        # [Z] Geri Al Butonu
        self.btn_undo = tk.Button(
            btn_bar,
            text="↩️ [Z] Geri Al",
            bg="#b45309", activebackground="#f59e0b", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=self._undo_yap,
        )
        self.btn_undo.pack(side="left", padx=2)

        # [E] Aktif Öğrenme (Manuel Eğitime Aktar)
        self.btn_egitime_aktar = tk.Button(
            btn_bar,
            text="📥 [E] Aktar",
            bg="#0284c7", activebackground="#0369a1", fg="#ffffff",
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=10, pady=8,
            command=self._egitime_aktar,
        )
        self.btn_egitime_aktar.pack(side="left", padx=(2, 6))

        # Rapor Butonu
        tk.Button(
            btn_bar, text="📊 Rapor", bg="#d97706", activebackground="#f59e0b",
            fg="#040c17", font=("Segoe UI", 8, "bold"), relief="flat", bd=0, cursor="hand2", padx=12, pady=8,
            command=self._rapor_penceresi_ac,
        ).pack(side="right", padx=(6, 0))

    def _klavye_bagla(self):
        """Klavye kısayolları ile yıldırım hızında hakemlik."""
        self.pencere.bind("<Left>", lambda _e: self._onceki_kare())
        self.pencere.bind("<Right>", lambda _e: self._sonraki_kare())
        self.pencere.bind("1", lambda _e: self._oy_ver("A"))
        self.pencere.bind("a", lambda _e: self._oy_ver("A"))
        self.pencere.bind("A", lambda _e: self._oy_ver("A"))
        self.pencere.bind("2", lambda _e: self._oy_ver("B"))
        self.pencere.bind("b", lambda _e: self._oy_ver("B"))
        self.pencere.bind("B", lambda _e: self._oy_ver("B"))
        self.pencere.bind("3", lambda _e: self._oy_ver("IKISI_DE_HATALI"))
        self.pencere.bind("h", lambda _e: self._oy_ver("IKISI_DE_HATALI"))
        self.pencere.bind("H", lambda _e: self._oy_ver("IKISI_DE_HATALI"))
        self.pencere.bind("4", lambda _e: self._oy_ver("IKISI_DE_DOGRU"))
        self.pencere.bind("d", lambda _e: self._oy_ver("IKISI_DE_DOGRU"))
        self.pencere.bind("D", lambda _e: self._oy_ver("IKISI_DE_DOGRU"))
        self.pencere.bind("5", lambda _e: self._oy_ver("NOTR"))
        self.pencere.bind("<space>", lambda _e: self._oy_ver("NOTR"))
        self.pencere.bind("e", lambda _e: self._egitime_aktar())
        self.pencere.bind("E", lambda _e: self._egitime_aktar())
        self.pencere.bind("z", lambda _e: self._undo_yap())
        self.pencere.bind("Z", lambda _e: self._undo_yap())
        self.pencere.bind("<Control-z>", lambda _e: self._undo_yap())
        self.pencere.bind("<Control-Z>", lambda _e: self._undo_yap())
        self.pencere.bind("m", lambda _e: self._kutu_duzenleme_penceresi_ac())
        self.pencere.bind("M", lambda _e: self._kutu_duzenleme_penceresi_ac())

    def _on_timeline_kaydir(self, val):
        idx = int(float(val))
        if 0 <= idx < len(self.anlasmazliklar) and idx != self.su_anki_indeks:
            self._kareyi_goster(idx)

    def _onceki_kare(self):
        if self.su_anki_indeks > 0:
            self._kareyi_goster(self.su_anki_indeks - 1)

    def _sonraki_kare(self):
        if self.su_anki_indeks < len(self.anlasmazliklar) - 1:
            self._kareyi_goster(self.su_anki_indeks + 1)

    def _kareyi_goster(self, indeks: int):
        if not self.anlasmazliklar:
            self.lbl_kare_aciklama.config(text="Hiç anlaşmazlık karesi bulunamadı. Modeller %100 mutabakat sağladı!")
            return

        indeks = max(0, min(indeks, len(self.anlasmazliklar) - 1))
        self.su_anki_indeks = indeks
        self.timeline_var.set(indeks)

        item = self.anlasmazliklar[indeks]
        ca = getattr(item, "ceza_a", 1.0)
        cb = getattr(item, "ceza_b", 1.0)

        # Başlık ve açıklama
        zaman_str = time.strftime("%M:%S", time.gmtime(item.zaman_sn))
        self.lbl_kare_baslik.config(
            text=f"⚠️ İnceleme #{indeks + 1} / {len(self.anlasmazliklar)}  (Kare: {item.kare_no} · Zaman: {zaman_str})"
        )
        self.lbl_kare_aciklama.config(
            text=f"{item.aciklama}  [Ağır Ceza Katsayıları: {self.sol_ad}: -{ca:.1f}p | {self.sag_ad}: -{cb:.1f}p]"
        )

        # Buton metinlerini dinamik ceza oranlarıyla güncelle
        self.btn_karar_a.config(text=f"🟢 [1] {self.sol_ad} Haklı (+1 / -{cb:.1f})")
        self.btn_karar_b.config(text=f"🟣 [2] {self.sag_ad} Haklı (+1 / -{ca:.1f})")
        self.btn_karar_cift_hata.config(text=f"❌ [3] Çift Ceza (-{ca:.1f} / -{cb:.1f})")
        self.btn_karar_cift_dogru.config(text="🏆 [4] İkisi de Doğru (+1 / +1)")

        # Karar rozeti güncelle
        if item.karar == "A":
            self.lbl_mevcut_karar_badge.config(text=f"✔ {self.sol_ad} HAKLI (+1 Ödül / -{cb:.1f} Ceza B)", bg="#064e3b", fg="#34d399")
        elif item.karar == "B":
            self.lbl_mevcut_karar_badge.config(text=f"✔ {self.sag_ad} HAKLI (+1 Ödül / -{ca:.1f} Ceza A)", bg="#701a75", fg="#f472b6")
        elif item.karar == "IKISI_DE_HATALI":
            self.lbl_mevcut_karar_badge.config(text=f"❌ ÇİFT CEZA (-{ca:.1f} A / -{cb:.1f} B)", bg="#7f1d1d", fg="#f87171")
        elif item.karar == "IKISI_DE_DOGRU":
            self.lbl_mevcut_karar_badge.config(text="🏆 İKİSİ DE DOĞRU (+1 A / +1 B)", bg="#78350f", fg="#fbbf24")
        elif item.karar == "NOTR":
            self.lbl_mevcut_karar_badge.config(text="⚪ NÖTR / PAS (0 Puan)", bg="#334155", fg="#cbd5e1")
        else:
            self.lbl_mevcut_karar_badge.config(text="⏳ Karar Bekleniyor (1, 2, 3, 4, 5)", bg="#1e293b", fg="#94a3b8")

        # Görseli çiz ve göster
        cizili_bgr = birlesik_kare_ciz(
            item.frame_bgr,
            item.boxes_a,
            item.boxes_b,
            sol_ad=self.sol_ad,
            sag_ad=self.sag_ad,
            ayrilik_tipi=item.ayrilik_tipi,
            kare_no=item.kare_no,
            toplam_kare=self.toplam_kare,
            kalman_box=item.kalman_box,
            custom_boxes=getattr(item, "custom_boxes", None),
        )

        rgb = cv2.cvtColor(cizili_bgr, cv2.COLOR_BGR2RGB)
        im_pil = Image.fromarray(rgb)
        im_pil.thumbnail((1150, 520), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(im_pil)
        self.lbl_gorsel.config(image=tk_img)
        self.lbl_gorsel.image = tk_img

    def _set_a_sec(self):
        d = filedialog.askdirectory(title=f"1. Eğitim Seti Klasörünü Seçin ({self.sol_ad} / Doğrulanan)", parent=self.pencere)
        if d:
            self.hedef_set_a.set(d)

    def _set_b_sec(self):
        d = filedialog.askdirectory(title=f"2. Eğitim Seti Klasörünü Seçin ({self.sag_ad} / Özel)", parent=self.pencere)
        if d:
            self.hedef_set_b.set(d)

    def _kutu_duzenleme_penceresi_ac(self):
        if not self.anlasmazliklar:
            return
        item = self.anlasmazliklar[self.su_anki_indeks]
        KutuDuzenlemePenceresi(self, item)

    def _kareyi_egitime_yaz(self, item: AnlasmazlikKaresi, karar: str) -> Tuple[Optional[Path], Optional[Path], Optional[Path]]:
        """Karara göre kareyi ve YOLO etiketini ilgili hedef eğitim setine kaydeder."""
        if karar == "NOTR":
            return None, None, None

        if karar == "A":
            hedef_yol_str = self.hedef_set_a.get().strip()
        elif karar == "B":
            hedef_yol_str = self.hedef_set_b.get().strip()
        else:
            hedef_yol_str = self.hedef_set_a.get().strip()

        if not hedef_yol_str:
            return None, None, None

        hedef_d = Path(hedef_yol_str)
        if hedef_d.name == "images":
            img_dir = hedef_d
            lbl_dir = hedef_d.parent / "labels"
        elif (hedef_d / "train" / "images").exists() or not (hedef_d / "images").exists():
            img_dir = hedef_d / "train" / "images"
            lbl_dir = hedef_d / "train" / "labels"
        else:
            img_dir = hedef_d / "images"
            lbl_dir = hedef_d / "labels"

        try:
            img_dir.mkdir(parents=True, exist_ok=True)
            lbl_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            return None, None, None

        ihrac_kutulari = []
        if getattr(item, "custom_boxes", None) is not None:
            ihrac_kutulari = [b["xyxy"] if isinstance(b, dict) else b for b in item.custom_boxes]
        elif karar == "A":
            ihrac_kutulari = [b["xyxy"] for b in item.boxes_a]
        elif karar == "B":
            ihrac_kutulari = [b["xyxy"] for b in item.boxes_b]
        elif karar == "IKISI_DE_DOGRU":
            ihrac_kutulari = [b["xyxy"] for b in item.boxes_a]
            for b in item.boxes_b:
                if not any(compute_iou(b["xyxy"], ex) >= 0.35 for ex in ihrac_kutulari):
                    ihrac_kutulari.append(b["xyxy"])
        elif karar == "IKISI_DE_HATALI":
            ihrac_kutulari = []

        import uuid
        kok_ad = f"active_kare_{item.kare_no:05d}_{uuid.uuid4().hex[:6]}"
        hedef_img = img_dir / f"{kok_ad}.jpg"
        hedef_lbl = lbl_dir / f"{kok_ad}.txt"

        cv2.imwrite(str(hedef_img), item.frame_bgr)

        fh, fw = item.frame_bgr.shape[:2]
        satirlar = []
        for box in ihrac_kutulari:
            x1, y1, x2, y2 = box
            w = max(0.001, (x2 - x1) / fw)
            h = max(0.001, (y2 - y1) / fh)
            cx = max(0.0, min(1.0, (x1 + x2) / 2.0 / fw))
            cy = max(0.0, min(1.0, (y1 + y2) / 2.0 / fh))
            satirlar.append(f"0 {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}")

        hedef_lbl.write_text("\n".join(satirlar) + ("\n" if satirlar else ""), encoding="utf-8")

        return hedef_img, hedef_lbl, hedef_d

    def _undo_yap(self):
        """Son yapılan hakemlik kararını ve eğitim setine aktarımını geri alır (Undo - Z)."""
        if not self.undo_stack:
            if hasattr(self, "lbl_mevcut_karar_badge"):
                self.lbl_mevcut_karar_badge.config(
                    text="ℹ️ Geri alınacak işlem yok", bg="#334155", fg="#cbd5e1"
                )
            return

        son = self.undo_stack.pop()
        indeks = son["indeks"]
        item = self.anlasmazliklar[indeks]

        # 1. Diskteki dosyaları geri al (sil)
        img_p = son.get("img_yolu")
        lbl_p = son.get("lbl_yolu")
        if img_p and Path(img_p).exists():
            try:
                Path(img_p).unlink(missing_ok=True)
            except Exception:
                pass
        if lbl_p and Path(lbl_p).exists():
            try:
                Path(lbl_p).unlink(missing_ok=True)
            except Exception:
                pass

        # 2. Skorları ve sayaçları geri al
        ca = getattr(item, "ceza_a", 1.0)
        cb = getattr(item, "ceza_b", 1.0)
        verilen = son["verilen_karar"]

        if verilen == "A":
            self.puan_a -= 1.0
            self.puan_b += cb
            self.dogru_a -= 1
            self.ceza_b_toplam -= cb
        elif verilen == "B":
            self.puan_b -= 1.0
            self.puan_a += ca
            self.dogru_b -= 1
            self.ceza_a_toplam -= ca
        elif verilen == "IKISI_DE_HATALI":
            self.puan_a += ca
            self.puan_b += cb
            self.cift_hata_sayisi -= 1
            self.ceza_a_toplam -= ca
            self.ceza_b_toplam -= cb
        elif verilen == "IKISI_DE_DOGRU":
            self.puan_a -= 1.0
            self.puan_b -= 1.0
            self.cift_dogru_sayisi -= 1
            self.dogru_a -= 1
            self.dogru_b -= 1
        elif verilen == "NOTR":
            self.notr_sayisi -= 1

        # Eski kararı geri yükle
        eski = son["eski_karar"]
        item.karar = eski
        if eski == "A":
            self.puan_a += 1.0
            self.puan_b -= cb
            self.dogru_a += 1
            self.ceza_b_toplam += cb
        elif eski == "B":
            self.puan_b += 1.0
            self.puan_a -= ca
            self.dogru_b += 1
            self.ceza_a_toplam += ca
        elif eski == "IKISI_DE_HATALI":
            self.puan_a -= ca
            self.puan_b -= cb
            self.cift_hata_sayisi += 1
            self.ceza_a_toplam += ca
            self.ceza_b_toplam += cb
        elif eski == "IKISI_DE_DOGRU":
            self.puan_a += 1.0
            self.puan_b += 1.0
            self.cift_dogru_sayisi += 1
            self.dogru_a += 1
            self.dogru_b += 1
        elif eski == "NOTR":
            self.notr_sayisi += 1

        self._skorlari_guncelle()

        # 3. Ekranı o kareye geri çek
        self._kareyi_goster(indeks)

        # 4. Kullanıcıya bildirim ver
        if hasattr(self, "lbl_mevcut_karar_badge"):
            self.lbl_mevcut_karar_badge.config(
                text=f"↩️ GERİ ALINDI: Kare #{item.kare_no} düzeltmeye hazır! [Z]",
                bg="#b45309",
                fg="#fef08a",
            )

    def _oy_ver(self, karar: str):
        if not self.anlasmazliklar:
            return

        item = self.anlasmazliklar[self.su_anki_indeks]
        eski_karar = item.karar
        item.karar = karar

        ca = getattr(item, "ceza_a", 1.0)
        cb = getattr(item, "ceza_b", 1.0)

        # Eski kararın etkisini geri al
        if eski_karar == "A":
            self.puan_a -= 1.0
            self.puan_b += cb
            self.dogru_a -= 1
            self.ceza_b_toplam -= cb
        elif eski_karar == "B":
            self.puan_b -= 1.0
            self.puan_a += ca
            self.dogru_b -= 1
            self.ceza_a_toplam -= ca
        elif eski_karar == "IKISI_DE_HATALI":
            self.puan_a += ca
            self.puan_b += cb
            self.cift_hata_sayisi -= 1
            self.ceza_a_toplam -= ca
            self.ceza_b_toplam -= cb
        elif eski_karar == "IKISI_DE_DOGRU":
            self.puan_a -= 1.0
            self.puan_b -= 1.0
            self.cift_dogru_sayisi -= 1
            self.dogru_a -= 1
            self.dogru_b -= 1
        elif eski_karar == "NOTR":
            self.notr_sayisi -= 1

        # Yeni kararı uygula
        if karar == "A":
            self.puan_a += 1.0
            self.puan_b -= cb
            self.dogru_a += 1
            self.ceza_b_toplam += cb
        elif karar == "B":
            self.puan_b += 1.0
            self.puan_a -= ca
            self.dogru_b += 1
            self.ceza_a_toplam += ca
        elif karar == "IKISI_DE_HATALI":
            self.puan_a -= ca
            self.puan_b -= cb
            self.cift_hata_sayisi += 1
            self.ceza_a_toplam += ca
            self.ceza_b_toplam += cb
        elif karar == "IKISI_DE_DOGRU":
            self.puan_a += 1.0
            self.puan_b += 1.0
            self.cift_dogru_sayisi += 1
            self.dogru_a += 1
            self.dogru_b += 1
        elif karar == "NOTR":
            self.notr_sayisi += 1

        self._skorlari_guncelle()

        # Otomatik Eğitime Aktarma Modu (Seri Akış)
        hedef_img, hedef_lbl, hedef_klasor = None, None, None
        if self.oto_aktar_var.get() and karar != "NOTR":
            hedef_img, hedef_lbl, hedef_klasor = self._kareyi_egitime_yaz(item, karar)

        # Geri Alma (Undo - Z) yığınına kaydet
        self.undo_stack.append({
            "indeks": self.su_anki_indeks,
            "eski_karar": eski_karar,
            "verilen_karar": karar,
            "img_yolu": hedef_img,
            "lbl_yolu": hedef_lbl,
            "hedef_klasor": hedef_klasor,
        })

        # Otomatik sonraki anlaşmazlığa kaydır
        if self.su_anki_indeks < len(self.anlasmazliklar) - 1:
            self._kareyi_goster(self.su_anki_indeks + 1)
        else:
            self._kareyi_goster(self.su_anki_indeks)
            if hasattr(self, "lbl_mevcut_karar_badge"):
                self.lbl_mevcut_karar_badge.config(
                    text="🎉 TÜM KARELER İNCELENDİ!", bg="#047857", fg="#a7f3d0"
                )

    def _skorlari_guncelle(self):
        self.lbl_puan_a.config(text=f"{self.puan_a:+.1f} Puan")
        self.lbl_puan_b.config(text=f"{self.puan_b:+.1f} Puan")

        self.lbl_detay_a.config(text=f"Haklı: {self.dogru_a} (+{self.dogru_a})  ·  Ceza: -{self.ceza_a_toplam:.1f}")
        self.lbl_detay_b.config(text=f"Haklı: {self.dogru_b} (+{self.dogru_b})  ·  Ceza: -{self.ceza_b_toplam:.1f}")

        self.lbl_skor_vs.config(text=f"{self.puan_a:+.1f} — {self.puan_b:+.1f}")

        oylanan = sum(1 for x in self.anlasmazliklar if x.karar is not None)

        if self.puan_a > self.puan_b:
            self.lbl_durum_lider.config(
                text=f"🏆 {self.sol_ad} Lider (+{self.puan_a - self.puan_b:.1f} fark) · {oylanan}/{len(self.anlasmazliklar)} oylandı",
                fg="#34d399",
            )
        elif self.puan_b > self.puan_a:
            self.lbl_durum_lider.config(
                text=f"🏆 {self.sag_ad} Lider (+{self.puan_b - self.puan_a:.1f} fark) · {oylanan}/{len(self.anlasmazliklar)} oylandı",
                fg="#f472b6",
            )
        else:
            self.lbl_durum_lider.config(
                text=f"⚖️ Başabaş (Eşit Puan) · {oylanan}/{len(self.anlasmazliklar)} oylandı",
                fg="#fbbf24",
            )

    def _rapor_penceresi_ac(self):
        oylanan = sum(1 for x in self.anlasmazliklar if x.karar is not None)
        toplam_anlasmazlik = len(self.anlasmazliklar)
        kazanan = self.sol_ad if self.puan_a > self.puan_b else (self.sag_ad if self.puan_b > self.puan_a else "Beraberlik")

        kalman_kacirma_sayisi = sum(1 for x in self.anlasmazliklar if x.ayrilik_tipi == "kalman_ortak_kacirma")
        spot_check_sayisi = sum(1 for x in self.anlasmazliklar if x.ayrilik_tipi == "spot_check")

        msg = (
            f"=== ⚖️ GELİŞMİŞ HAKEMLİK VE ÖDÜL-CEZA KARAR RAPORU ===\n\n"
            f"● İncelenen Video / Kaynak: {self.toplam_kare} Frame\n"
            f"● Toplam İnceleme Havuzu: {toplam_anlasmazlik} Kare\n"
            f"   - Fikir Ayrılığı Kareleri: {toplam_anlasmazlik - spot_check_sayisi - kalman_kacirma_sayisi}\n"
            f"   - ⚠️ Kalman Ortak Kaçırma Uyarısı: {kalman_kacirma_sayisi} Kare\n"
            f"   - 🔍 %5 Mutabakat Denetimi (Spot-Check): {spot_check_sayisi} Kare\n"
            f"● Hakemlik Yapılan Kare Sayısı: {oylanan}\n\n"
            f"🏆 GERÇEK HAYAT ŞAMPİYONU: {kazanan}\n\n"
            f"--- 🟢 {self.sol_ad} Performansı ---\n"
            f"• Net Hakemlik Skoru: {self.puan_a:+.1f} Puan\n"
            f"• Doğru Karar (Ödül): {self.dogru_a} kez (+{self.dogru_a})\n"
            f"• Hata & Sahte Alarm (Ağırlıklı Ceza): -{self.ceza_a_toplam:.1f} Puan\n\n"
            f"--- 🟣 {self.sag_ad} Performansı ---\n"
            f"• Net Hakemlik Skoru: {self.puan_b:+.1f} Puan\n"
            f"• Doğru Karar (Ödül): {self.dogru_b} kez (+{self.dogru_b})\n"
            f"• Hata & Sahte Alarm (Ağırlıklı Ceza): -{self.ceza_b_toplam:.1f} Puan\n\n"
            f"--- ⚖️ Ortak Kararlar ---\n"
            f"• ❌ İkisi de Hatalı (Çift Ceza): {self.cift_hata_sayisi} Kare\n"
            f"• 🏆 İkisi de Doğru (Çift Ödül): {self.cift_dogru_sayisi} Kare\n"
            f"• ⚪ Nötr / Pas: {self.notr_sayisi} Kare\n\n"
            f"💡 Değerlendirme Analizi:\n"
            f"Bu testte '{kazanan}' modeli kritik ihtilaf noktalarında, yörünge sürekliliğinde ve insan algısına uyumda en yüksek puanı toplayarak operasyonel üstünlük sağlamıştır."
        )

        dlg = tk.Toplevel(self.pencere)
        dlg.title("📋 Hakemlik Sonuç Raporu")
        dlg.geometry("640x580")
        dlg.configure(bg=BG_ANA)
        dlg.transient(self.pencere)

        txt = tk.Text(dlg, bg=BG_KART, fg="#f8fafc", font=("Consolas", 10), wrap="word", padx=12, pady=12, bd=0)
        txt.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        txt.insert("end", msg)
        txt.config(state="disabled")

        bar = tk.Frame(dlg, bg=BG_ANA)
        bar.pack(fill="x", padx=12, pady=(0, 12))

        tk.Button(
            bar, text="📄 Şık HTML Karne İndir & Aç", bg="#0284c7", activebackground="#0369a1", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=16, pady=8, cursor="hand2",
            command=lambda: self._html_karne_olustur(dlg),
        ).pack(side="left")

        tk.Button(
            bar, text="Kapat", bg="#1e293b", activebackground="#334155", fg="white",
            font=("Segoe UI", 9, "bold"), relief="flat", bd=0, padx=16, pady=8, cursor="hand2",
            command=dlg.destroy,
        ).pack(side="right")

    def _egitime_aktar(self):
        """Hakemin kararını seçili hedef eğitim setine YOLO formatında manuel aktarır."""
        if not self.anlasmazliklar:
            return

        item = self.anlasmazliklar[self.su_anki_indeks]
        if item.karar is None:
            messagebox.showwarning(
                "Karar Bekleniyor",
                "Bu kare henüz oylanmadı!\nLütfen önce [1], [2], [3] veya [4] ile karar verin ya da [M] ile kutuyu düzenleyin.",
                parent=self.pencere,
            )
            return

        hedef_img, hedef_lbl, hedef_d = self._kareyi_egitime_yaz(item, item.karar)
        if not hedef_img:
            messagebox.showinfo("Bilgi", "Nötr / Pas kareler eğitim setine aktarılmaz.", parent=self.pencere)
            return

        self.lbl_mevcut_karar_badge.config(
            text=f"📥 EĞİTİME EKLENDİ! ({hedef_d.name})",
            bg="#0369a1", fg="#7dd3fc",
        )
        messagebox.showinfo(
            "Aktif Öğrenme Başarılı",
            f"Kare #{item.kare_no} başarıyla eğitim setine eklendi!\n\n"
            f"📁 Görsel: {hedef_img.name}\n"
            f"📂 Veri Seti: {hedef_d.name}",
            parent=self.pencere,
        )

    def _html_karne_olustur(self, dlg=None):
        """Şık, siber koyu temalı bir HTML model karşılaştırma karnesi oluşturup tarayıcıda açar."""
        import webbrowser
        oylanan = sum(1 for x in self.anlasmazliklar if x.karar is not None)
        toplam_anlasmazlik = len(self.anlasmazliklar)
        kazanan = self.sol_ad if self.puan_a > self.puan_b else (self.sag_ad if self.puan_b > self.puan_a else "Beraberlik")
        fark = abs(self.puan_a - self.puan_b)

        kalman_kacirma_sayisi = sum(1 for x in self.anlasmazliklar if x.ayrilik_tipi == "kalman_ortak_kacirma")
        spot_check_sayisi = sum(1 for x in self.anlasmazliklar if x.ayrilik_tipi == "spot_check")

        html_icerik = f"""<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="utf-8">
<title>ModelGen-X — Model Karşılaştırma & Hakemlik Karnesi</title>
<style>
  body {{ background: #030712; color: #f8fafc; font-family: 'Segoe UI', system-ui, sans-serif; margin: 0; padding: 30px; }}
  .container {{ max-width: 900px; margin: auto; background: #081626; border: 1px solid #1b3552; border-radius: 12px; padding: 28px; box-shadow: 0 10px 30px rgba(0,0,0,0.6); }}
  .header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #1e3a5f; padding-bottom: 16px; margin-bottom: 24px; }}
  .title {{ font-size: 22px; font-weight: bold; color: #38bdf8; margin: 0; }}
  .badge {{ background: #0c233c; color: #38bdf8; padding: 6px 14px; border-radius: 20px; font-size: 13px; font-weight: bold; border: 1px solid #0284c7; }}
  .winner-banner {{ background: linear-gradient(135deg, #064e3b, #0f172a); border: 1px solid #10b981; border-radius: 10px; padding: 20px; text-align: center; margin-bottom: 24px; }}
  .winner-title {{ font-size: 24px; font-weight: bold; color: #34d399; margin: 0 0 6px 0; }}
  .winner-desc {{ font-size: 14px; color: #94a3b8; margin: 0; }}
  .cards-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 24px; }}
  .card {{ background: #0c1f36; border: 1px solid #1b3552; border-radius: 8px; padding: 18px; }}
  .card-a {{ border-top: 4px solid #10b981; }}
  .card-b {{ border-top: 4px solid #ec4899; }}
  .card-title {{ font-size: 17px; font-weight: bold; margin-bottom: 8px; }}
  .score {{ font-size: 28px; font-weight: bold; margin: 8px 0; }}
  .stats-row {{ display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid #162c46; font-size: 13px; }}
  .summary-box {{ background: #050d18; border: 1px solid #152940; border-radius: 8px; padding: 16px; font-size: 13px; line-height: 1.6; color: #cbd5e1; }}
</style>
</head>
<body>
<div class="container">
  <div class="header">
    <div>
      <h1 class="title">⚔️ Model Karşılaştırma & Hakemlik Karnesi</h1>
      <p style="margin: 4px 0 0 0; color: #94a3b8; font-size: 13px;">POYRAZ Otonom Model İnceleme ve Hakemlik Sistemi</p>
    </div>
    <div class="badge">{self.toplam_kare} Frame İncelendi</div>
  </div>

  <div class="winner-banner">
    <div class="winner-title">🏆 KAZANAN MODEL: {kazanan}</div>
    <div class="winner-desc">Net hakemlik skoru ve sınır vaka başarısıyla {fark:.1f} puan farkla üstünlük sağladı.</div>
  </div>

  <div class="cards-grid">
    <div class="card card-a">
      <div class="card-title" style="color: #10b981;">🟢 {self.sol_ad}</div>
      <div class="score" style="color: #34d399;">{self.puan_a:+.1f} Puan</div>
      <div class="stats-row"><span>Doğru Karar (Ödül):</span><b>+{self.dogru_a} kez</b></div>
      <div class="stats-row"><span>Hata / Sahte Alarm Cezası:</span><b style="color: #f87171;">-{self.ceza_a_toplam:.1f}</b></div>
    </div>
    <div class="card card-b">
      <div class="card-title" style="color: #ec4899;">🟣 {self.sag_ad}</div>
      <div class="score" style="color: #f472b6;">{self.puan_b:+.1f} Puan</div>
      <div class="stats-row"><span>Doğru Karar (Ödül):</span><b>+{self.dogru_b} kez</b></div>
      <div class="stats-row"><span>Hata / Sahte Alarm Cezası:</span><b style="color: #f87171;">-{self.ceza_b_toplam:.1f}</b></div>
    </div>
  </div>

  <div class="summary-box">
    <b>📊 Hakemlik Özeti & Kritik İstatistikler:</b><br>
    • Toplam İncelenen İhtilaf Havuzu: <b>{toplam_anlasmazlik} Kare</b> (Oylanan: <b>{oylanan}</b>)<br>
    • ⚠️ Kalman Yörünge Takibi "Ortak Kaçırma" Uyarısı: <b>{kalman_kacirma_sayisi} Kare</b><br>
    • 🔍 Rastgele Mutabakat Denetimi (Spot-Check): <b>{spot_check_sayisi} Kare</b><br>
    • ❌ Çift Hata (İki Modelin de Çuvalladığı): <b>{self.cift_hata_sayisi} Kare</b><br>
    • 🏆 Çift Doğru: <b>{self.cift_dogru_sayisi} Kare</b> | ⚪ Nötr / Pas: <b>{self.notr_sayisi} Kare</b>
  </div>
</div>
</body>
</html>
"""
        cikis_yolu = Path.home() / "Desktop" / "ModelGenX_Hakemlik_Karnesi.html"
        cikis_yolu.write_text(html_icerik, encoding="utf-8")
        webbrowser.open(f"file:///{cikis_yolu.resolve()}")
        messagebox.showinfo(
            "Karne Oluşturuldu",
            f"Model doğrulama karnesi başarıyla üretildi ve tarayıcınızda açıldı!\n\nDosya: {cikis_yolu}",
            parent=dlg if dlg else self.pencere,
        )



# =========================================================================
# VİDEO MADENCİSİ (KALMAN + CEZA + SPOT-CHECK)
# =========================================================================

class FikirAyriligiMadencisi:
    """Videoda iki modelin tahminlerini karşılaştırır, Kalman takibi yapar ve ayrılıkları toplar."""

    def __init__(
        self,
        video_yolu: str,
        sol_model_yolu: str,
        sag_model_yolu: str,
        sol_model_adi: str = "Model A",
        sag_model_adi: str = "Model B",
        guven_esigi: float = 0.35,
        frame_boyutu: Optional[Tuple[int, int]] = None,
        parent=None,
        ilerleme_cb=None,
    ):
        self.video_yolu = Path(video_yolu)
        self.sol_model_yolu = Path(sol_model_yolu)
        self.sag_model_yolu = Path(sag_model_yolu)
        self.sol_ad = sol_model_adi
        self.sag_ad = sag_model_adi
        self.guven = guven_esigi
        self.frame_boyutu = frame_boyutu
        self.parent = parent
        self.ilerleme_cb = ilerleme_cb

        self.anlasmazliklar: List[AnlasmazlikKaresi] = []
        self.toplam_frame = 0
        self.toplam_kare = 0
        self.islenen_frame = 0
        self.mutabakat_sayisi = 0
        self.durduruldu = False

    def durdur(self):
        """Devam eden madencilik işlemini güvenle durdurur."""
        self.durduruldu = True

    def calistir(self) -> Dict[str, Any]:
        from ultralytics import YOLO
        import torch

        cihaz = "cuda" if torch.cuda.is_available() else "cpu"
        gunluk_yaz(self.parent, f"[MADENCİ] Modeller yükleniyor; Cihaz: {cihaz}")

        sol_model = YOLO(str(self.sol_model_yolu)).to(cihaz)
        sag_model = YOLO(str(self.sag_model_yolu)).to(cihaz)

        cap = cv2.VideoCapture(str(self.video_yolu))
        if not cap.isOpened():
            raise ValueError(f"Video açılamadı: {self.video_yolu}")

        self.toplam_frame = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.toplam_kare = self.toplam_frame
        fps = float(cap.get(cv2.CAP_PROP_FPS)) or 30.0

        gunluk_yaz(self.parent, f"[MADENCİ] Video analizi başladı ({self.toplam_frame} Frame, {fps:.1f} FPS)...")
        baslangic = time.time()
        kare_no = 0
        from etiket_islemleri.model_karsilastir_video_motor import (
            _ascii_pencere_adi,
            _ekran_boyutu_al,
            _letterbox_yerlestir,
            _pencereyi_tam_ekran_one_getir,
        )

        ekran_w, ekran_h = _ekran_boyutu_al()
        pencere_adi = _ascii_pencere_adi(
            f"ModelGenX - Canli Model Karsilastirma ({self.sol_ad} [Yesil] vs {self.sag_ad} [Pembe])"
        )
        cv2.namedWindow(pencere_adi, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(pencere_adi, ekran_w, ekran_h)
        _pencereyi_tam_ekran_one_getir(pencere_adi)
        pencere_gorundu = False
        ilk_gosterim = False

        kalman_takipci = KalmanYorungeTakipcisi(min_hit_esigi=4, max_lost=6)
        mutabakat_havuzu: List[Tuple[int, float, np.ndarray, List[Dict[str, Any]], List[Dict[str, Any]]]] = []

        try:
            while True:
                if self.durduruldu:
                    gunluk_yaz(self.parent, "[BİLGİ] Kullanıcı analizi durdurdu, toplanan anlaşmazlıklar açılıyor.")
                    break

                ret, frame = cap.read()
                if not ret:
                    break
                kare_no += 1
                self.islenen_frame += 1

                if self.frame_boyutu and len(self.frame_boyutu) == 2 and self.frame_boyutu[0] > 0:
                    frame = cv2.resize(frame, self.frame_boyutu)

                fh, fw = frame.shape[:2]

                # Model tahminleri
                res_a = sol_model.track(frame, tracker="bytetrack.yaml", conf=self.guven, persist=True, verbose=False, device=cihaz)[0]
                res_b = sag_model.track(frame, tracker="bytetrack.yaml", conf=self.guven, persist=True, verbose=False, device=cihaz)[0]

                boxes_a = kutu_listesi_cikar(res_a)
                boxes_b = kutu_listesi_cikar(res_b)

                # 1. Kalman Yörünge Takibi & "Ortak Kaçırma (Shared Miss)" Tespiti
                ortak_kacirmalar = kalman_takipci.guncelle_ve_kontrol_et(boxes_a, boxes_b, (fh, fw))

                # 2. Ayrılık analizi & Ağırlıklı Ceza Katsayıları
                ayrilik_var, tip, aciklama, ceza_a, ceza_b = karede_anlasmazlik_analizi(boxes_a, boxes_b, frame_sekil=(fh, fw))

                zaman_sn = kare_no / fps
                aktif_kalman_kutu = None

                # Eğer iki model de kaçırdı ama Kalman aktif cisim olduğunu söylüyorsa:
                if len(ortak_kacirmalar) > 0 and len(boxes_a) == 0 and len(boxes_b) == 0:
                    ayrilik_var = True
                    tip = "kalman_ortak_kacirma"
                    aciklama = "⚠️ KALMAN YÖRÜNGE UYARISI: Her İki Model de Uçağı Kaybetti! (4+ karedir takip edilen nesne kaçırıldı)"
                    aktif_kalman_kutu = ortak_kacirmalar[0]
                    ceza_a = 2.0  # Nesne kaçırma cezası
                    ceza_b = 2.0

                if ayrilik_var:
                    ak = AnlasmazlikKaresi(
                        id=len(self.anlasmazliklar) + 1,
                        kare_no=kare_no,
                        zaman_sn=zaman_sn,
                        ayrilik_tipi=tip,
                        aciklama=aciklama,
                        frame_bgr=frame.copy(),
                        boxes_a=boxes_a,
                        boxes_b=boxes_b,
                        ceza_a=ceza_a,
                        ceza_b=ceza_b,
                        kalman_box=aktif_kalman_kutu,
                    )
                    self.anlasmazliklar.append(ak)
                else:
                    self.mutabakat_sayisi += 1
                    # Her iki modelin de anlaştığı ve nesne tespit ettiği kareleri denetim havuzuna ekle
                    if len(boxes_a) > 0 and len(boxes_b) > 0:
                        mutabakat_havuzu.append((kare_no, zaman_sn, frame.copy(), boxes_a, boxes_b))

                # İlerleme bildirim callback'i
                if self.ilerleme_cb and (kare_no % 4 == 0 or kare_no == 1):
                    try:
                        self.ilerleme_cb(kare_no, self.toplam_frame, len(self.anlasmazliklar))
                    except Exception:
                        pass

                # Canlı Video Gösterimi
                try:
                    gosterim = birlesik_kare_ciz(
                        frame, boxes_a, boxes_b,
                        sol_ad=self.sol_ad, sag_ad=self.sag_ad,
                        ayrilik_tipi=tip if ayrilik_var else "mutabakat",
                        kare_no=kare_no, toplam_kare=self.toplam_frame,
                        kalman_box=aktif_kalman_kutu,
                    )

                    gosterim, _, _, _ = _letterbox_yerlestir(gosterim, ekran_w, ekran_h)

                    cv2.imshow(pencere_adi, gosterim)
                    if not ilk_gosterim:
                        _pencereyi_tam_ekran_one_getir(pencere_adi)
                        ilk_gosterim = True
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), ord("Q"), 27):
                        gunluk_yaz(self.parent, "[BİLGİ] Kullanıcı video karşılaştırmasını durdurdu, hakemlik konsolu açılıyor.")
                        break

                    if not pencere_gorundu:
                        try:
                            if cv2.getWindowProperty(pencere_adi, cv2.WND_PROP_VISIBLE) >= 1:
                                pencere_gorundu = True
                        except Exception:
                            pass
                    else:
                        try:
                            if cv2.getWindowProperty(pencere_adi, cv2.WND_PROP_VISIBLE) < 1:
                                # Kullanıcı pencereyi çarpıdan kapattıysa
                                gunluk_yaz(self.parent, "[BİLGİ] Canlı karşılaştırma penceresi kapatıldı, hakemlik konsolu açılıyor.")
                                break
                        except Exception:
                            break
                except Exception:
                    pass

        finally:
            cap.release()
            try:
                cv2.destroyWindow(pencere_adi)
            except Exception:
                pass
            try:
                cv2.destroyAllWindows()
                cv2.waitKey(1)
            except Exception:
                pass

        # 3. %5 Mutabakat Denetimi (Spot-Check) Örneklemesi
        if mutabakat_havuzu:
            ornek_sayisi = min(8, max(2, int(len(mutabakat_havuzu) * 0.05)))
            indeksler = np.linspace(0, len(mutabakat_havuzu) - 1, ornek_sayisi, dtype=int)
            for idx in indeksler:
                s_kare, s_zaman, s_frame, s_a, s_b = mutabakat_havuzu[idx]
                ak_spot = AnlasmazlikKaresi(
                    id=len(self.anlasmazliklar) + 1,
                    kare_no=s_kare,
                    zaman_sn=s_zaman,
                    ayrilik_tipi="spot_check",
                    aciklama="🔍 RASTGELE DENETİM (%5 Mutabakat): İki model de aynı fikirde. Ortak halüsinasyon (kuş/bulut) kontrolü.",
                    frame_bgr=s_frame,
                    boxes_a=s_a,
                    boxes_b=s_b,
                    ceza_a=2.0,
                    ceza_b=2.0,
                )
                self.anlasmazliklar.append(ak_spot)

            # Kare numarasına göre sırala
            self.anlasmazliklar.sort(key=lambda x: x.kare_no)
            # Id'leri tekrar düzenle
            for i, ak in enumerate(self.anlasmazliklar):
                ak.id = i + 1

        gecen = time.time() - baslangic
        gunluk_yaz(
            self.parent,
            f"[SONUÇ] Video bitti ({gecen:.1f} sn). İşlenen: {self.islenen_frame} Frame | "
            f"Mutabakat: {self.mutabakat_sayisi} | Hakemlik Havuzu: {len(self.anlasmazliklar)} Kare"
        )

        return ModelKarsilastirmaSonucu(
            toplam_kare=self.toplam_kare,
            toplam_frame=self.toplam_frame,
            islenen_frame=self.islenen_frame,
            fps=fps,
            mutabakat_sayisi=self.mutabakat_sayisi,
            anlasmazliklar=self.anlasmazliklar,
            sol_ad=self.sol_ad,
            sag_ad=self.sag_ad,
        ).to_dict()


# =========================================================================
# GÖRSEL KLASÖRÜ MADENCİSİ (CEZA + SPOT-CHECK)
# =========================================================================

def frame_klasorunde_madencilik(
    resim_klasoru: str,
    sol_model_yolu: str,
    sag_model_yolu: str,
    sol_model_adi: str = "Model A",
    sag_model_adi: str = "Model B",
    guven_esigi: float = 0.35,
    parent=None,
) -> Dict[str, Any]:
    """Görsel klasöründeki resimlerde iki modeli karşılaştırır, ceza ve denetim havuzunu oluşturur."""
    from ultralytics import YOLO
    import torch
    from ortak.dosya import dosya_listesi_al
    from ortak.gorsel import guvenli_resim_oku

    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    gunluk_yaz(parent, f"[MADENCİ] Görseller taranıyor; Cihaz: {cihaz}")

    sol_model = YOLO(str(sol_model_yolu)).to(cihaz)
    sag_model = YOLO(str(sag_model_yolu)).to(cihaz)

    resim_adlari = dosya_listesi_al(resim_klasoru)
    if not resim_adlari:
        raise ValueError("Seçilen klasörde desteklenen görsel bulunamadı.")

    anlasmazliklar: List[AnlasmazlikKaresi] = []
    mutabakat_sayisi = 0
    mutabakat_havuzu = []

    gunluk_yaz(parent, f"[MADENCİ] {len(resim_adlari)} görsel taranıyor...")
    for idx, ad in enumerate(resim_adlari):
        tam_yol = Path(resim_klasoru) / ad
        img_bgr = guvenli_resim_oku(tam_yol)
        if img_bgr is None:
            continue

        fh, fw = img_bgr.shape[:2]
        res_a = sol_model(img_bgr, conf=guven_esigi, verbose=False, device=cihaz)[0]
        res_b = sag_model(img_bgr, conf=guven_esigi, verbose=False, device=cihaz)[0]

        boxes_a = kutu_listesi_cikar(res_a)
        boxes_b = kutu_listesi_cikar(res_b)

        ayrilik_var, tip, aciklama, ceza_a, ceza_b = karede_anlasmazlik_analizi(boxes_a, boxes_b, frame_sekil=(fh, fw))
        if ayrilik_var:
            ak = AnlasmazlikKaresi(
                id=len(anlasmazliklar) + 1,
                kare_no=idx + 1,
                zaman_sn=float(idx + 1),
                ayrilik_tipi=tip,
                aciklama=f"{ad} — {aciklama}",
                frame_bgr=img_bgr,
                boxes_a=boxes_a,
                boxes_b=boxes_b,
                ceza_a=ceza_a,
                ceza_b=ceza_b,
            )
            anlasmazliklar.append(ak)
        else:
            mutabakat_sayisi += 1
            if len(boxes_a) > 0 and len(boxes_b) > 0:
                mutabakat_havuzu.append((idx + 1, float(idx + 1), img_bgr, boxes_a, boxes_b, ad))

    # %5 Mutabakat Denetimi
    if mutabakat_havuzu:
        ornek_sayisi = min(8, max(2, int(len(mutabakat_havuzu) * 0.05)))
        indeksler = np.linspace(0, len(mutabakat_havuzu) - 1, ornek_sayisi, dtype=int)
        for i_idx in indeksler:
            s_kare, s_zaman, s_frame, s_a, s_b, s_ad = mutabakat_havuzu[i_idx]
            ak_spot = AnlasmazlikKaresi(
                id=len(anlasmazliklar) + 1,
                kare_no=s_kare,
                zaman_sn=s_zaman,
                ayrilik_tipi="spot_check",
                aciklama=f"{s_ad} — 🔍 RASTGELE DENETİM (%5 Mutabakat): İki model de aynı fikirde. Ortak halüsinasyon kontrolü.",
                frame_bgr=s_frame,
                boxes_a=s_a,
                boxes_b=s_b,
                ceza_a=2.0,
                ceza_b=2.0,
            )
            anlasmazliklar.append(ak_spot)

        anlasmazliklar.sort(key=lambda x: x.kare_no)
        for i, ak in enumerate(anlasmazliklar):
            ak.id = i + 1

    gunluk_yaz(
        parent,
        f"[SONUÇ] Görsel analizi bitti. Toplam: {len(resim_adlari)} | "
        f"Mutabakat: {mutabakat_sayisi} | Hakemlik Havuzu: {len(anlasmazliklar)} Resim"
    )

    return ModelKarsilastirmaSonucu(
        toplam_kare=len(resim_adlari),
        toplam_frame=len(resim_adlari),
        islenen_frame=len(resim_adlari),
        fps=1.0,
        mutabakat_sayisi=mutabakat_sayisi,
        anlasmazliklar=anlasmazliklar,
        sol_ad=sol_model_adi,
        sag_ad=sag_model_adi,
    ).to_dict()
