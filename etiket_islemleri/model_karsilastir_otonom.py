"""Otonom Çift Model Karşılaştırma Motoru (7 Yenilik + Ultralytics BoT-SORT / Kalman).

İçerdiği 7 otonom analiz katmanı:
1. İki Uçtan Köprü Kontrolü (Bidirectional Consensus Bridge)
2. Mutabakat Karelerinde Kutu Kalitesi, Jitter & BoT-SORT / Kalman Stabilite Testi
3. İlk Yakalama ve Son Bırakma Yarışı (Early Acquisition & Lock Retention)
4. Hedef Boyutuna Göre Karne (Uzak <32px / Orta 32-96px / Yakın >96px)
5. Tek Taramada Çoklu Eşik Dayanıklılığı (0.25 / 0.35 / 0.50 / 0.65 / 0.80)
6. Ayna Testi ile Halüsinasyon Yakalama (Horizontal Flip Tutarlılığı)
7. Zorluk & Hız Metrikleri (Motion Blur Dayanıklılığı + P95 Gecikme & Takılma)
"""

from __future__ import annotations

import math
import time
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from ortak.iou import iou_hesapla

ESIK_LISTESI: Tuple[float, ...] = (0.25, 0.35, 0.50, 0.65, 0.80)
BOYUT_SINIFLARI: Tuple[str, ...] = ("kucuk", "orta", "buyuk")
AGIRLIKLAR: Dict[str, float] = {
    "olay_hakem": 0.30,
    "stabilite": 0.20,
    "yakalama_tutunma": 0.15,
    "esik_dayaniklilik": 0.15,
    "zorluk_uzak": 0.10,
    "hiz": 0.10,
}


def senkronize_zaman(cihaz: str) -> float:
    """CUDA aktifken GPU çekirdeğini senkronize ederek gerçek gecikme ölçümü için perf_counter döner."""
    if str(cihaz).startswith("cuda"):
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.synchronize()
        except Exception:
            pass
    return time.perf_counter()


def kare_blur_skoru(frame: np.ndarray) -> float:
    """Kareyi hızla küçültüp Laplacian varyansı ile keskinlik skoru üretir (<0.2 ms)."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.size == 0:
        return 0.0
    try:
        kucuk = cv2.resize(frame, (320, 180), interpolation=cv2.INTER_AREA)
        gri = cv2.cvtColor(kucuk, cv2.COLOR_BGR2GRAY) if kucuk.ndim == 3 else kucuk
        return float(cv2.Laplacian(gri, cv2.CV_64F).var())
    except Exception:
        return 0.0


def hedef_boyut_sinifi(xyxy: List[float]) -> str:
    """Kutu eşdeğer kenar boyutuna göre hedefi `kucuk` (<32px), `orta` veya `buyuk` (>=96px) sınıflar."""
    x1, y1, x2, y2 = float(xyxy[0]), float(xyxy[1]), float(xyxy[2]), float(xyxy[3])
    alan = max(1.0, abs(x2 - x1) * abs(y2 - y1))
    esdeger_boy = math.sqrt(alan)
    if esdeger_boy < 32.0:
        return "kucuk"
    if esdeger_boy < 96.0:
        return "orta"
    return "buyuk"


def kutuyu_yatay_aynaladan_cevir(xyxy: List[float], frame_w: int) -> List[float]:
    """Yatay aynalanmış karedeki [x1, y1, x2, y2] kutusunu orijinal kare koordinatına döndürür."""
    fw = float(max(1, int(frame_w)))
    rx1 = max(0.0, min(fw, fw - float(xyxy[2])))
    rx2 = max(0.0, min(fw, fw - float(xyxy[0])))
    ry1 = float(xyxy[1])
    ry2 = float(xyxy[3])
    return [min(rx1, rx2), min(ry1, ry2), max(rx1, rx2), max(ry1, ry2)]


def _kutu_geometri(box: List[float]) -> Tuple[float, float, float, float, float, float]:
    """Kutunun `(cx, cy, w, h, diag, area)` özetini döner."""
    x1, y1, x2, y2 = float(box[0]), float(box[1]), float(box[2]), float(box[3])
    w = max(0.0, abs(x2 - x1))
    h = max(0.0, abs(y2 - y1))
    cx = (x1 + x2) * 0.5
    cy = (y1 + y2) * 0.5
    return cx, cy, w, h, math.hypot(w, h), w * h


def _kutu_ios(box1: List[float], box2: List[float]) -> float:
    x1_a, y1_a, x2_a, y2_a = min(box1[0], box1[2]), min(box1[1], box1[3]), max(box1[0], box1[2]), max(box1[1], box1[3])
    x1_b, y1_b, x2_b, y2_b = min(box2[0], box2[2]), min(box2[1], box2[3]), max(box2[0], box2[2]), max(box2[1], box2[3])
    inter = max(0.0, min(x2_a, x2_b) - max(x1_a, x1_b)) * max(0.0, min(y2_a, y2_b) - max(y1_a, y1_b))
    if inter <= 0.0:
        return 0.0
    kucuk = min(max(0.0, x2_a - x1_a) * max(0.0, y2_a - y1_a), max(0.0, x2_b - x1_b) * max(0.0, y2_b - y1_b))
    return (inter / kucuk) if kucuk > 0.0 else 0.0


def _kutular_uyumlu_mu(box1: List[float], box2: List[float], frame_w: int, frame_h: int) -> bool:
    """İki kutunun IoU, IoS veya kısa mesafe ölçütüne göre aynı nesneyi gösterip göstermediğini kontrol eder."""
    if iou_hesapla(box1, box2) >= 0.20:
        return True
    cx1, cy1, _, _, d1, a1 = _kutu_geometri(box1)
    cx2, cy2, _, _, d2, a2 = _kutu_geometri(box2)
    area_ratio = max(a1, a2) / max(1.0, min(a1, a2))
    if area_ratio > 9.0:
        return False
    if _kutu_ios(box1, box2) >= 0.45:
        return True
    diag = max(1.0, math.hypot(float(frame_w), float(frame_h)))
    dist = math.hypot(cx1 - cx2, cy1 - cy2)
    return (dist / diag) <= 0.06 and dist <= max(25.0, 1.15 * max(d1, d2))


def _kutu_norm_mesafe(box: List[float], ref_box: List[float], frame_w: int, frame_h: int) -> Tuple[float, float]:
    cx1, cy1, _, _, _, _ = _kutu_geometri(box)
    cx2, cy2, _, _, _, _ = _kutu_geometri(ref_box)
    d_px = math.hypot(cx1 - cx2, cy1 - cy2)
    diag = max(1.0, math.hypot(float(frame_w), float(frame_h)))
    return d_px, min(1.0, d_px / diag)


class _BotSortDetAdapter:
    """Ultralytics BOTSORT.update() sözleşmesini karşılayan hafif tespit adaptörü."""

    def __init__(
        self,
        xyxy: np.ndarray,
        xywh: np.ndarray,
        conf: np.ndarray,
        cls: np.ndarray,
    ):
        self.xyxy = np.asarray(xyxy, dtype=np.float32).reshape(-1, 4)
        self.xywh = np.asarray(xywh, dtype=np.float32).reshape(-1, 4)
        self.conf = np.asarray(conf, dtype=np.float32).reshape(-1)
        self.cls = np.asarray(cls, dtype=np.float32).reshape(-1)

    @classmethod
    def from_boxes(cls_type, boxes: List[Dict[str, Any]]) -> "_BotSortDetAdapter":
        if not boxes:
            return cls_type(
                np.empty((0, 4), dtype=np.float32),
                np.empty((0, 4), dtype=np.float32),
                np.empty((0,), dtype=np.float32),
                np.empty((0,), dtype=np.float32),
            )
        xyxy_list: List[List[float]] = []
        xywh_list: List[List[float]] = []
        conf_list: List[float] = []
        cls_list: List[float] = []
        for b in boxes:
            coords = b["xyxy"]
            x1 = float(min(coords[0], coords[2]))
            y1 = float(min(coords[1], coords[3]))
            x2 = max(x1 + 1e-3, float(max(coords[0], coords[2])))
            y2 = max(y1 + 1e-3, float(max(coords[1], coords[3])))
            w = x2 - x1
            h = y2 - y1
            xyxy_list.append([x1, y1, x2, y2])
            xywh_list.append([x1 + 0.5 * w, y1 + 0.5 * h, w, h])
            conf_list.append(float(b.get("conf", 0.5)))
            cls_list.append(float(b.get("cls", 0)))
        return cls_type(
            np.asarray(xyxy_list, dtype=np.float32),
            np.asarray(xywh_list, dtype=np.float32),
            np.asarray(conf_list, dtype=np.float32),
            np.asarray(cls_list, dtype=np.float32),
        )

    def __len__(self) -> int:
        return int(len(self.conf))

    def __getitem__(self, idx: Any) -> "_BotSortDetAdapter":
        return _BotSortDetAdapter(
            self.xyxy[idx],
            self.xywh[idx],
            self.conf[idx],
            self.cls[idx],
        )


class _PaylasimliGuvenliGMC:
    """Aynı kare için kamera hareket telafisini (SparseOptFlow) yalnızca 1 kez hesaplayıp modeller arasında paylaşır."""

    def __init__(self, downscale: int = 4):
        self.downscale = max(1, int(downscale))
        self.aktif_frame_no: int = -1
        self._son_frame_no: int = -1
        self._son_warp: np.ndarray = np.eye(2, 3, dtype=np.float64)
        self._gmc: Any = None
        try:
            from ultralytics.trackers.utils.gmc import GMC
            self._gmc = GMC(method="sparseOptFlow", downscale=self.downscale)
        except Exception:
            self._gmc = None

    def kare_ayarla(self, frame_no: int) -> None:
        self.aktif_frame_no = int(frame_no)

    def warp_al(self, raw_frame: Optional[np.ndarray], dets: Any = None) -> np.ndarray:
        kimlik = np.eye(2, 3, dtype=np.float64)
        if raw_frame is None or self._gmc is None or raw_frame.size == 0:
            return kimlik
        if self._son_frame_no == self.aktif_frame_no and self.aktif_frame_no >= 0:
            return self._son_warp.copy()
        try:
            if float(np.std(raw_frame)) < 2.0:
                self._gmc.reset_params()
                warp = kimlik
            else:
                warp = self._gmc.apply(raw_frame, dets)
                if warp is None or not isinstance(warp, np.ndarray) or warp.shape != (2, 3) or not np.all(np.isfinite(warp)):
                    warp = kimlik
                else:
                    fh, fw = raw_frame.shape[:2]
                    diag = max(1.0, math.hypot(float(fw), float(fh)))
                    det = float(warp[0, 0] * warp[1, 1] - warp[0, 1] * warp[1, 0])
                    trans = math.hypot(float(warp[0, 2]), float(warp[1, 2]))
                    if not (0.75 <= det <= 1.35) or trans > 0.15 * diag:
                        warp = kimlik
        except Exception:
            warp = kimlik
        self._son_frame_no = self.aktif_frame_no
        self._son_warp = np.asarray(warp, dtype=np.float64)
        return self._son_warp.copy()


class _GMCVekil:
    """BoT-SORT içindeki `self.gmc` çağrılarını paylaşımlı güvenli GMC'ye yönlendirir."""

    def __init__(self, paylasimli: _PaylasimliGuvenliGMC):
        self.method = "sparseOptFlow"
        self._paylasimli = paylasimli

    def apply(self, raw_frame: np.ndarray, dets: Any = None) -> np.ndarray:
        return self._paylasimli.warp_al(raw_frame, dets)

    def reset_params(self) -> None:
        pass


class _YedekKalmanIz:
    """Ultralytics BOTSORT erişilemediğinde kullanılan hafif 2D sabit-hız Kalman izi."""

    def __init__(self, track_id: int, box: Dict[str, Any]):
        self.track_id = int(track_id)
        cx, cy, w, h, _, _ = _kutu_geometri(box["xyxy"])
        self.x = np.array([cx, cy, max(4.0, w), max(4.0, h), 0.0, 0.0], dtype=np.float64)
        self.F = np.array([
            [1, 0, 0, 0, 1, 0],
            [0, 1, 0, 0, 0, 1],
            [0, 0, 1, 0, 0, 0],
            [0, 0, 0, 1, 0, 0],
            [0, 0, 0, 0, 1, 0],
            [0, 0, 0, 0, 0, 1],
        ], dtype=np.float64)
        self.P = np.diag([10.0, 10.0, 10.0, 10.0, 80.0, 80.0])
        self.Q = np.diag([1.0, 1.0, 1.0, 1.0, 4.0, 4.0])
        self.H = np.eye(4, 6, dtype=np.float64)
        self.R = np.diag([4.0, 4.0, 9.0, 9.0])
        self.kayip = 0
        self.son_xyxy = list(box["xyxy"])

    def predict(self) -> List[float]:
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.x[2] = max(4.0, self.x[2])
        self.x[3] = max(4.0, self.x[3])
        self.kayip += 1
        cx, cy, w, h = self.x[:4]
        return [cx - 0.5 * w, cy - 0.5 * h, cx + 0.5 * w, cy + 0.5 * h]

    def update(self, box: Dict[str, Any]) -> List[float]:
        cx, cy, w, h, _, _ = _kutu_geometri(box["xyxy"])
        z = np.array([cx, cy, max(4.0, w), max(4.0, h)], dtype=np.float64)
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(6) - K @ self.H) @ self.P
        self.kayip = 0
        self.son_xyxy = list(box["xyxy"])
        kcx, kcy, kw, kh = self.x[:4]
        return [kcx - 0.5 * kw, kcy - 0.5 * kh, kcx + 0.5 * kw, kcy + 0.5 * kh]


class ModelBotSortTakipci:
    """Tek bir YOLO modeli için Ultralytics BoT-SORT (+ paylaşımlı GMC) veya yedek Kalman takibi yürütür."""

    def __init__(
        self,
        guven_esigi: float,
        fps: float = 30.0,
        paylasimli_gmc: Optional[_PaylasimliGuvenliGMC] = None,
    ):
        self.guven_esigi = float(guven_esigi)
        self.fps = max(1.0, float(fps))
        self.track_buffer = max(30, int(round(self.fps * 1.2)))
        self.motor_adi = "botsort"
        self._tracker: Any = None
        self._yedek_izler: List[_YedekKalmanIz] = []
        self._yedek_sonraki_id = 1
        self.iz_gecmisi: Dict[int, List[Tuple[int, List[float], List[float], float]]] = {}

        try:
            from ultralytics.trackers import BOTSORT

            args = SimpleNamespace(
                tracker_type="botsort",
                track_high_thresh=max(0.20, self.guven_esigi),
                track_low_thresh=0.10,
                new_track_thresh=max(0.20, self.guven_esigi),
                track_buffer=self.track_buffer,
                match_thresh=0.80,
                fuse_score=True,
                gmc_method="none",
                proximity_thresh=0.50,
                appearance_thresh=0.80,
                with_reid=False,
                model="auto",
            )
            self._tracker = BOTSORT(args)
            if paylasimli_gmc is not None:
                self._tracker.gmc = _GMCVekil(paylasimli_gmc)
        except Exception:
            self._tracker = None
            self.motor_adi = "kalman_yedek"

    def guncelle(
        self,
        frame_no: int,
        raw_boxes: List[Dict[str, Any]],
        primary_boxes: List[Dict[str, Any]],
        frame: Optional[np.ndarray],
    ) -> List[Dict[str, Any]]:
        """Model tespitlerini takipçiden geçirip `primary_boxes` içine `track_id` ve `kalman_xyxy` yazar."""
        if self._tracker is not None:
            return self._guncelle_botsort(frame_no, raw_boxes, primary_boxes, frame)
        return self._guncelle_yedek_kalman(frame_no, raw_boxes, primary_boxes)

    def _guncelle_botsort(
        self,
        frame_no: int,
        raw_boxes: List[Dict[str, Any]],
        primary_boxes: List[Dict[str, Any]],
        frame: Optional[np.ndarray],
    ) -> List[Dict[str, Any]]:
        try:
            det_adapter = _BotSortDetAdapter.from_boxes(raw_boxes)
            img = frame if frame is not None else np.zeros((720, 1280, 3), dtype=np.uint8)
            tracks_out = self._tracker.update(det_adapter, img)
        except Exception:
            self._tracker = None
            self.motor_adi = "kalman_yedek"
            return self._guncelle_yedek_kalman(frame_no, raw_boxes, primary_boxes)

        if tracks_out is None or len(tracks_out) == 0:
            return primary_boxes

        out_arr = np.asarray(tracks_out, dtype=np.float64)
        if out_arr.ndim == 1:
            out_arr = out_arr.reshape(1, -1)

        aktif_iz_kutulari: List[Tuple[int, List[float], Optional[int], float]] = []
        for row in out_arr:
            if len(row) < 6:
                continue
            kalman_xyxy = [float(row[0]), float(row[1]), float(row[2]), float(row[3])]
            tid = int(round(float(row[4])))
            conf_t = float(row[5])
            orig_idx = int(round(float(row[7]))) if len(row) >= 8 and np.isfinite(row[7]) else None
            aktif_iz_kutulari.append((tid, kalman_xyxy, orig_idx, conf_t))

        kullanilan_p = set()
        # 1. İlk olarak orig_idx -> raw_boxes -> primary_boxes veya doğrudan IoU üzerinden eşle
        for tid, kalman_xyxy, orig_idx, conf_t in aktif_iz_kutulari:
            ref_xyxy = kalman_xyxy
            if orig_idx is not None and 0 <= orig_idx < len(raw_boxes):
                ref_xyxy = raw_boxes[orig_idx]["xyxy"]

            en_iyi_p = None
            en_iyi_skor = 0.0
            for p_idx, p_box in enumerate(primary_boxes):
                if p_idx in kullanilan_p:
                    continue
                iou = iou_hesapla(p_box["xyxy"], ref_xyxy)
                iou_k = iou_hesapla(p_box["xyxy"], kalman_xyxy)
                skor = max(iou, iou_k)
                if skor > en_iyi_skor:
                    en_iyi_skor = skor
                    en_iyi_p = p_idx

            if en_iyi_p is not None and en_iyi_skor >= 0.15:
                kullanilan_p.add(en_iyi_p)
                primary_boxes[en_iyi_p]["track_id"] = tid
                primary_boxes[en_iyi_p]["kalman_xyxy"] = list(kalman_xyxy)
                self.iz_gecmisi.setdefault(tid, []).append(
                    (int(frame_no), list(primary_boxes[en_iyi_p]["xyxy"]), list(kalman_xyxy), float(primary_boxes[en_iyi_p]["conf"]))
                )
            elif orig_idx is not None and 0 <= orig_idx < len(raw_boxes):
                # Düşük eşik ikinci aşamadan yakalanmışsa dahi track geçmişine kaydet
                self.iz_gecmisi.setdefault(tid, []).append(
                    (int(frame_no), list(raw_boxes[orig_idx]["xyxy"]), list(kalman_xyxy), float(conf_t))
                )

        # Eşleşmeyen primary kutulara en yakın aktif Kalman iziyle son şans eşleşmesi
        for p_idx, p_box in enumerate(primary_boxes):
            if p_idx in kullanilan_p:
                continue
            en_iyi_tid = None
            en_iyi_kalman = None
            en_kisa = 9999.0
            for tid, kalman_xyxy, _, _ in aktif_iz_kutulari:
                iou_k = iou_hesapla(p_box["xyxy"], kalman_xyxy)
                d_px, _ = _kutu_norm_mesafe(p_box["xyxy"], kalman_xyxy, 1280, 720)
                if iou_k >= 0.10 or d_px < 40.0:
                    skor = d_px - iou_k * 100.0
                    if skor < en_kisa:
                        en_kisa = skor
                        en_iyi_tid = tid
                        en_iyi_kalman = kalman_xyxy
            if en_iyi_tid is not None:
                p_box["track_id"] = int(en_iyi_tid)
                p_box["kalman_xyxy"] = list(en_iyi_kalman)
                self.iz_gecmisi.setdefault(int(en_iyi_tid), []).append(
                    (int(frame_no), list(p_box["xyxy"]), list(en_iyi_kalman), float(p_box["conf"]))
                )

        return primary_boxes

    def _guncelle_yedek_kalman(
        self,
        frame_no: int,
        raw_boxes: List[Dict[str, Any]],
        primary_boxes: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        tahminler = {iz.track_id: iz.predict() for iz in self._yedek_izler}
        eslesen_iz = set()
        eslesen_box = set()

        adaylar: List[Tuple[float, int, int]] = []
        for iz_i, iz in enumerate(self._yedek_izler):
            tah = tahminler[iz.track_id]
            for b_i, b in enumerate(primary_boxes):
                iou = iou_hesapla(tah, b["xyxy"])
                d_px, _ = _kutu_norm_mesafe(tah, b["xyxy"], 1280, 720)
                if iou >= 0.15 or d_px <= 80.0:
                    adaylar.append((iou - d_px * 0.001, iz_i, b_i))
        adaylar.sort(key=lambda t: t[0], reverse=True)

        for _, iz_i, b_i in adaylar:
            if iz_i in eslesen_iz or b_i in eslesen_box:
                continue
            eslesen_iz.add(iz_i)
            eslesen_box.add(b_i)
            iz = self._yedek_izler[iz_i]
            k_xyxy = iz.update(primary_boxes[b_i])
            primary_boxes[b_i]["track_id"] = iz.track_id
            primary_boxes[b_i]["kalman_xyxy"] = k_xyxy
            self.iz_gecmisi.setdefault(iz.track_id, []).append(
                (int(frame_no), list(primary_boxes[b_i]["xyxy"]), k_xyxy, float(primary_boxes[b_i]["conf"]))
            )

        for b_i, b in enumerate(primary_boxes):
            if b_i in eslesen_box:
                continue
            tid = self._yedek_sonraki_id
            self._yedek_sonraki_id += 1
            yeni_iz = _YedekKalmanIz(tid, b)
            self._yedek_izler.append(yeni_iz)
            b["track_id"] = tid
            b["kalman_xyxy"] = list(b["xyxy"])
            self.iz_gecmisi.setdefault(tid, []).append(
                (int(frame_no), list(b["xyxy"]), list(b["xyxy"]), float(b["conf"]))
            )

        self._yedek_izler = [iz for iz in self._yedek_izler if iz.kayip <= self.track_buffer]
        return primary_boxes

    def iz_uzunlugu(self, track_id: Optional[int]) -> int:
        if track_id is None:
            return 0
        return len(self.iz_gecmisi.get(int(track_id), ()))

    def iz_ozeti(self) -> Dict[str, Any]:
        uzunluklar = [len(v) for v in self.iz_gecmisi.values() if v]
        if not uzunluklar:
            return {
                "motor": self.motor_adi,
                "toplam_iz": 0,
                "en_uzun_iz": 0,
                "ort_iz_uzunlugu": 0.0,
                "kisa_iz_sayisi": 0,
                "kisa_iz_orani": 0.0,
            }
        kisa = sum(1 for u in uzunluklar if u < 5)
        return {
            "motor": self.motor_adi,
            "toplam_iz": len(uzunluklar),
            "en_uzun_iz": int(max(uzunluklar)),
            "ort_iz_uzunlugu": round(float(sum(uzunluklar)) / len(uzunluklar), 1),
            "kisa_iz_sayisi": kisa,
            "kisa_iz_orani": round((kisa / len(uzunluklar)) * 100.0, 1),
        }


def _kare_durumu_baslat() -> Dict[str, Dict[str, Any]]:
    return {
        m: {
            s: {
                "tespit_kare": 0,
                "conf_toplam": 0.0,
                "conf_adet": 0,
                "mutabakat_kare": 0,
                "hakli_kare": 0,
                "kacirma_kare": 0,
            }
            for s in BOYUT_SINIFLARI
        }
        for m in ("a", "b")
    }


class OtonomKarsilastirmaMotoru:
    """Çift model video taraması ve otonom değerlendirmesi için 7 yenilikçi kontrolü yürütür."""

    def __init__(
        self,
        guven_esigi: float = 0.35,
        fps: float = 30.0,
        kritik_soru_limiti: int = 5,
    ):
        self.guven_esigi = float(guven_esigi)
        self.alt_esik = max(0.18, self.guven_esigi - 0.14)
        self.tarama_esigi = min(0.15, self.guven_esigi)
        self.fps = max(1.0, float(fps))
        self.kritik_soru_limiti = max(0, int(kritik_soru_limiti))

        self.paylasimli_gmc = _PaylasimliGuvenliGMC(downscale=4)
        self.takipci_a = ModelBotSortTakipci(self.guven_esigi, self.fps, self.paylasimli_gmc)
        self.takipci_b = ModelBotSortTakipci(self.guven_esigi, self.fps, self.paylasimli_gmc)

        self.mutabakat_haritasi: Dict[int, List[Dict[str, Any]]] = {}
        self.kare_iz_kayitlari_a: Dict[int, List[Dict[str, Any]]] = {}
        self.kare_iz_kayitlari_b: Dict[int, List[Dict[str, Any]]] = {}

        # #4 Hedef boyutu karnesi
        self.boyut_veri = _kare_durumu_baslat()

        # #5 Çoklu eşik dayanıklılığı
        self.esik_tespit_a: Dict[float, int] = {e: 0 for e in ESIK_LISTESI}
        self.esik_tespit_b: Dict[float, int] = {e: 0 for e in ESIK_LISTESI}
        self.esik_mutabakat_korunan_a: Dict[float, int] = {e: 0 for e in ESIK_LISTESI}
        self.esik_mutabakat_korunan_b: Dict[float, int] = {e: 0 for e in ESIK_LISTESI}
        self.esik_mutabakat_hedef_toplam: int = 0

        # #6 Ayna testi özetleri
        self.ayna_stats: Dict[str, Dict[str, int]] = {
            "a": {"test": 0, "gecen": 0, "zayif": 0, "halusinasyon": 0},
            "b": {"test": 0, "gecen": 0, "zayif": 0, "halusinasyon": 0},
        }

        # #7 Blur ve Hız
        self.kare_blur: Dict[int, float] = {}
        self.kare_tespit_durum: Dict[int, Tuple[bool, bool, float, float]] = {}
        self.sure_ms_a: List[Tuple[int, float]] = []
        self.sure_ms_b: List[Tuple[int, float]] = []

        # Video zaman çizelgesi durumları
        self.zaman_durumlari: List[Tuple[int, str]] = []
        self.frame_boyutu_varsayilan: Tuple[int, int] = (1280, 720)

    def kare_isle(
        self,
        frame_no: int,
        frame: np.ndarray,
        raw_boxes_a: List[Dict[str, Any]],
        raw_boxes_b: List[Dict[str, Any]],
        boxes_a: List[Dict[str, Any]],
        boxes_b: List[Dict[str, Any]],
        ayrilik_bilgi: Dict[str, Any],
        sure_ms_a: float,
        sure_ms_b: float,
    ) -> None:
        """Aşama 1 video taraması sırasında tek karenin tüm telemetri sinyallerini işler."""
        fno = int(frame_no)
        fh, fw = frame.shape[:2] if frame is not None else (720, 1280)
        self.frame_boyutu_varsayilan = (int(fw), int(fh))

        # BoT-SORT + paylaşımlı GMC güncellemesi
        self.paylasimli_gmc.kare_ayarla(fno)
        self.takipci_a.guncelle(fno, raw_boxes_a, boxes_a, frame)
        self.takipci_b.guncelle(fno, raw_boxes_b, boxes_b, frame)

        # Hafif konum/ID kayıtları (ilk yakalama, son bırakma ve köprü için)
        self.kare_iz_kayitlari_a[fno] = [
            {
                "xyxy": list(b["xyxy"]),
                "conf": float(b.get("conf", 0.0)),
                "track_id": b.get("track_id"),
                "kalman_xyxy": list(b["kalman_xyxy"]) if "kalman_xyxy" in b else None,
            }
            for b in boxes_a
        ]
        self.kare_iz_kayitlari_b[fno] = [
            {
                "xyxy": list(b["xyxy"]),
                "conf": float(b.get("conf", 0.0)),
                "track_id": b.get("track_id"),
                "kalman_xyxy": list(b["kalman_xyxy"]) if "kalman_xyxy" in b else None,
            }
            for b in boxes_b
        ]

        # #7 Blur ve Hız
        blur = kare_blur_skoru(frame)
        self.kare_blur[fno] = blur
        max_ca = max((float(b.get("conf", 0.0)) for b in boxes_a), default=0.0)
        max_cb = max((float(b.get("conf", 0.0)) for b in boxes_b), default=0.0)
        self.kare_tespit_durum[fno] = (bool(boxes_a), bool(boxes_b), max_ca, max_cb)
        self.sure_ms_a.append((fno, float(max(0.0, sure_ms_a))))
        self.sure_ms_b.append((fno, float(max(0.0, sure_ms_b))))

        # #5 Çoklu Eşik Dayanıklılığı (tek geçişte raw_boxes üzerinden)
        raw_max_a = max((float(b.get("conf", 0.0)) for b in raw_boxes_a), default=0.0)
        raw_max_b = max((float(b.get("conf", 0.0)) for b in raw_boxes_b), default=0.0)
        for esik in ESIK_LISTESI:
            if raw_max_a >= esik:
                self.esik_tespit_a[esik] += 1
            if raw_max_b >= esik:
                self.esik_tespit_b[esik] += 1

        # #4 Hedef Boyutu Karnesi (ana tespitler)
        gorulen_a = set()
        for b in boxes_a:
            s = hedef_boyut_sinifi(b["xyxy"])
            gorulen_a.add(s)
            self.boyut_veri["a"][s]["conf_toplam"] += float(b.get("conf", 0.0))
            self.boyut_veri["a"][s]["conf_adet"] += 1
        for s in gorulen_a:
            self.boyut_veri["a"][s]["tespit_kare"] += 1

        gorulen_b = set()
        for b in boxes_b:
            s = hedef_boyut_sinifi(b["xyxy"])
            gorulen_b.add(s)
            self.boyut_veri["b"][s]["conf_toplam"] += float(b.get("conf", 0.0))
            self.boyut_veri["b"][s]["conf_adet"] += 1
        for s in gorulen_b:
            self.boyut_veri["b"][s]["tespit_kare"] += 1

        # Mutabakat & Zaman Çizelgesi
        eslesenler = ayrilik_bilgi.get("eslesenler") or []
        if not ayrilik_bilgi.get("ayrilik_var") and eslesenler:
            anchor_list: List[Dict[str, Any]] = []
            for ba, bb in eslesenler:
                xa1 = 0.5 * (float(ba["xyxy"][0]) + float(bb["xyxy"][0]))
                ya1 = 0.5 * (float(ba["xyxy"][1]) + float(bb["xyxy"][1]))
                xa2 = 0.5 * (float(ba["xyxy"][2]) + float(bb["xyxy"][2]))
                ya2 = 0.5 * (float(ba["xyxy"][3]) + float(bb["xyxy"][3]))
                avg_xyxy = [xa1, ya1, xa2, ya2]
                bsinif = hedef_boyut_sinifi(avg_xyxy)
                self.boyut_veri["a"][bsinif]["mutabakat_kare"] += 1
                self.boyut_veri["b"][bsinif]["mutabakat_kare"] += 1

                # Mutabakat hedefinde eşik koruma (#5)
                self.esik_mutabakat_hedef_toplam += 1
                ca = float(ba.get("conf", 0.0))
                cb = float(bb.get("conf", 0.0))
                for esik in ESIK_LISTESI:
                    if ca >= esik:
                        self.esik_mutabakat_korunan_a[esik] += 1
                    if cb >= esik:
                        self.esik_mutabakat_korunan_b[esik] += 1

                anchor_list.append({
                    "avg_xyxy": avg_xyxy,
                    "box_a": dict(ba),
                    "box_b": dict(bb),
                    "tid_a": ba.get("track_id"),
                    "tid_b": bb.get("track_id"),
                    "frame_w": int(fw),
                    "frame_h": int(fh),
                    "boyut": bsinif,
                })
            self.mutabakat_haritasi[fno] = anchor_list
            self.zaman_durumlari.append((fno, "mutabakat"))
        elif ayrilik_bilgi.get("ayrilik_var"):
            sebep = ayrilik_bilgi.get("sebep", "")
            if sebep == "tek_taraf_a":
                self.zaman_durumlari.append((fno, "ayrilik_a"))
            elif sebep == "tek_taraf_b":
                self.zaman_durumlari.append((fno, "ayrilik_b"))
            else:
                self.zaman_durumlari.append((fno, "catisma"))
        else:
            self.zaman_durumlari.append((fno, "bos"))

    # ------------------------------------------------------------------
    # #1 İKİ UÇTAN KÖPRÜ KONTROLÜ + #6 AYNA TESTİ + KRİTİK TRIAGE
    # ------------------------------------------------------------------
    def _capaya_bagli_mi(
        self,
        kutu: Dict[str, Any],
        t_kutu: int,
        capa: Dict[str, Any],
        t_capa: int,
        taraf: str,
    ) -> bool:
        tid_k = kutu.get("track_id")
        tid_c = capa.get("tid_a") if taraf == "A" else capa.get("tid_b")
        if tid_k is not None and tid_c is not None and int(tid_k) == int(tid_c):
            return True
        c_box = capa["box_a"]["xyxy"] if taraf == "A" else capa["box_b"]["xyxy"]
        fw = max(1, int(capa.get("frame_w", 1280)))
        fh = max(1, int(capa.get("frame_h", 720)))
        if iou_hesapla(kutu["xyxy"], c_box) >= 0.10:
            return True
        d_px, _ = _kutu_norm_mesafe(kutu["xyxy"], c_box, fw, fh)
        diag = max(1.0, math.hypot(float(fw), float(fh)))
        gap = abs(int(t_kutu) - int(t_capa))
        return d_px <= max(0.14 * diag, gap * 0.06 * diag)

    def _taraf_kopru_kuruyor_mu(
        self,
        blok: Dict[str, Any],
        taraf: str,
        f_sol: int,
        anc_sol: Dict[str, Any],
        f_sag: int,
        anc_sag: Dict[str, Any],
    ) -> bool:
        key = "boxes_a" if taraf == "A" else "boxes_b"
        kareler = blok["kareler"]
        ilk_f = kareler[0]
        son_f = kareler[-1]
        ilk_kutular = ilk_f.get(key) or []
        son_kutular = son_f.get(key) or []
        if not ilk_kutular or not son_kutular:
            return False

        sol_ok = any(self._capaya_bagli_mi(b, ilk_f["frame_no"], anc_sol, f_sol, taraf) for b in ilk_kutular)
        sag_ok = any(self._capaya_bagli_mi(b, son_f["frame_no"], anc_sag, f_sag, taraf) for b in son_kutular)
        if not (sol_ok and sag_ok):
            return False

        c_sol_xy = anc_sol["box_a"]["xyxy"] if taraf == "A" else anc_sol["box_b"]["xyxy"]
        c_sag_xy = anc_sag["box_a"]["xyxy"] if taraf == "A" else anc_sag["box_b"]["xyxy"]
        sx, sy, _, _, _, _ = _kutu_geometri(c_sol_xy)
        ex, ey, _, _, _, _ = _kutu_geometri(c_sag_xy)
        fw = max(1, int(anc_sol.get("frame_w", 1280)))
        fh = max(1, int(anc_sol.get("frame_h", 720)))
        diag = max(1.0, math.hypot(float(fw), float(fh)))
        span = max(1.0, float(f_sag - f_sol))

        sapmalar: List[float] = []
        onceki_merkez: Optional[Tuple[float, float]] = None
        for fk in kareler:
            kutular = fk.get(key) or []
            if not kutular:
                continue
            alpha = float(fk["frame_no"] - f_sol) / span
            ix = sx + alpha * (ex - sx)
            iy = sy + alpha * (ey - sy)
            en_yakin_d = min(
                math.hypot(_kutu_geometri(b["xyxy"])[0] - ix, _kutu_geometri(b["xyxy"])[1] - iy)
                for b in kutular
            )
            sapmalar.append(en_yakin_d / diag)

            # Ardışık kare tutarlılığı
            en_yakin_b = min(
                kutular,
                key=lambda b: math.hypot(_kutu_geometri(b["xyxy"])[0] - ix, _kutu_geometri(b["xyxy"])[1] - iy),
            )
            mcx, mcy, _, _, _, _ = _kutu_geometri(en_yakin_b["xyxy"])
            if onceki_merkez is not None:
                if math.hypot(mcx - onceki_merkez[0], mcy - onceki_merkez[1]) > 0.25 * diag:
                    return False
            onceki_merkez = (mcx, mcy)

        if not sapmalar:
            return False
        return (sum(sapmalar) / len(sapmalar)) <= 0.25

    def _kopru_kontrolu(self, blok: Dict[str, Any]) -> Optional[str]:
        """Bloğun iki ucundaki mutabakat çapaları arasında tek tarafın kurduğu fiziksel köprüyü tespit eder."""
        if not self.mutabakat_haritasi:
            return None
        pencere = max(12, int(round(self.fps * 0.6)))
        bas = int(blok["baslangic_kare"])
        bit = int(blok["bitis_kare"])

        f_sol = next((f for f in range(bas - 1, max(0, bas - pencere - 1), -1) if f in self.mutabakat_haritasi), None)
        f_sag = next((f for f in range(bit + 1, bit + pencere + 1) if f in self.mutabakat_haritasi), None)
        if f_sol is None or f_sag is None:
            return None

        sol_capalar = self.mutabakat_haritasi[f_sol]
        sag_capalar = self.mutabakat_haritasi[f_sag]

        a_kopru = False
        b_kopru = False
        for a_s in sol_capalar:
            for a_e in sag_capalar:
                if self._taraf_kopru_kuruyor_mu(blok, "A", f_sol, a_s, f_sag, a_e):
                    a_kopru = True
                if self._taraf_kopru_kuruyor_mu(blok, "B", f_sol, a_s, f_sag, a_e):
                    b_kopru = True

        if a_kopru and not b_kopru:
            return "A"
        if b_kopru and not a_kopru:
            return "B"
        return None

    def _blok_max_iz_uzunlugu(self, blok: Dict[str, Any], taraf: str) -> int:
        key = "boxes_a" if taraf == "A" else "boxes_b"
        takipci = self.takipci_a if taraf == "A" else self.takipci_b
        en_uzun = 0
        for fk in blok["kareler"]:
            for b in fk.get(key) or []:
                tid = b.get("track_id")
                if tid is not None:
                    en_uzun = max(en_uzun, takipci.iz_uzunlugu(tid))
        return en_uzun

    def _ayna_kutulari_tahmin_et(
        self,
        model: Any,
        ayna_img: np.ndarray,
        cihaz: str,
        fw: int,
        fh: int,
        dedup_fn: Any,
    ) -> List[Dict[str, Any]]:
        if model is None:
            return []
        try:
            pred = model.predict(ayna_img, conf=self.tarama_esigi, verbose=False, device=cihaz)[0]
        except Exception:
            return []
        raw: List[Dict[str, Any]] = []
        if getattr(pred, "boxes", None) is not None and len(pred.boxes) > 0:
            for b in pred.boxes:
                coords = [float(c) for c in b.xyxy[0].tolist()]
                cls_val = int(b.cls[0]) if getattr(b, "cls", None) is not None else 0
                raw.append({
                    "xyxy": kutuyu_yatay_aynaladan_cevir(coords, fw),
                    "conf": float(b.conf[0]),
                    "cls": cls_val,
                })
        return dedup_fn(raw, frame_w=fw, frame_h=fh)

    def _ayna_kutu_durumu(
        self,
        orijinal_kutular: List[Dict[str, Any]],
        ayna_kutular: List[Dict[str, Any]],
        fw: int,
        fh: int,
    ) -> str:
        if not orijinal_kutular:
            return "yok"
        en_iyi = "basarisiz"
        for orig in orijinal_kutular:
            for mir in ayna_kutular:
                iou = iou_hesapla(orig["xyxy"], mir["xyxy"])
                ayni = _kutular_uyumlu_mu(orig["xyxy"], mir["xyxy"], fw, fh)
                m_conf = float(mir.get("conf", 0.0))
                if m_conf >= self.guven_esigi and (iou >= 0.40 or ayni):
                    return "guclu"
                if m_conf >= self.alt_esik and (iou >= 0.20 or ayni):
                    en_iyi = "zayif"
        return en_iyi

    def _ayna_testi_uygula(
        self,
        blok: Dict[str, Any],
        sol_model: Any,
        sag_model: Any,
        cihaz: str,
        coz_fn: Any,
        dedup_fn: Any,
    ) -> Dict[str, str]:
        temsilci = blok["temsilci_kayit"]
        fw = max(1, int(temsilci.get("frame_w", 1280)))
        fh = max(1, int(temsilci.get("frame_h", 720)))
        jpeg = temsilci.get("jpeg")
        if not jpeg:
            return {"a": "yok", "b": "yok"}

        img = coz_fn(jpeg)
        ayna_img = cv2.flip(img, 1)

        mir_a = self._ayna_kutulari_tahmin_et(sol_model, ayna_img, cihaz, fw, fh, dedup_fn)
        mir_b = self._ayna_kutulari_tahmin_et(sag_model, ayna_img, cihaz, fw, fh, dedup_fn)

        durum_a = self._ayna_kutu_durumu(temsilci.get("boxes_a") or [], mir_a, fw, fh)
        durum_b = self._ayna_kutu_durumu(temsilci.get("boxes_b") or [], mir_b, fw, fh)

        for key, durum in (("a", durum_a), ("b", durum_b)):
            if durum != "yok":
                self.ayna_stats[key]["test"] += 1
                if durum == "guclu":
                    self.ayna_stats[key]["gecen"] += 1
                elif durum == "zayif":
                    self.ayna_stats[key]["zayif"] += 1
                else:
                    self.ayna_stats[key]["halusinasyon"] += 1

        return {"a": durum_a, "b": durum_b}

    def bloklari_otonom_coz(
        self,
        bloklar: List[Dict[str, Any]],
        sol_model: Any,
        sag_model: Any,
        cihaz: str,
        on_ilerleme: Optional[Callable[[int, int], None]] = None,
    ) -> Dict[str, Any]:
        """Tüm bloklar üzerinde #1 Köprü ve #6 Ayna testini çalıştırır; bariz olayları otonom çözer,

        yalnızca en kritik <= `kritik_soru_limiti` bloğu kullanıcı onayına bırakır.
        """
        from etiket_islemleri.model_karsilastir_video_motor import (
            _ayni_roi_en_yuksek_conf_filtrele,
            _blok_kararini_puanla,
            _kare_coz_jpeg,
        )

        toplam = len(bloklar)
        blok_kararlari: List[Optional[List[Dict[str, Any]]]] = [None] * toplam
        blok_kaynaklari: List[str] = [""] * toplam
        cozulmemis: List[int] = []

        for idx, blok in enumerate(bloklar):
            if on_ilerleme is not None:
                try:
                    on_ilerleme(idx + 1, max(1, toplam))
                except Exception:
                    pass

            iz_a = self._blok_max_iz_uzunlugu(blok, "A")
            iz_b = self._blok_max_iz_uzunlugu(blok, "B")
            blok["iz_bilgi"] = {"a": iz_a, "b": iz_b}

            # Adım 1: İki uçtan mutabakat köprüsü (#1)
            kopru_kazanan = self._kopru_kontrolu(blok)
            if kopru_kazanan in ("A", "B"):
                kare_p, _ = _blok_kararini_puanla(kopru_kazanan, blok)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = f"kopru_{kopru_kazanan.lower()}"
                blok["ayna_bilgi"] = {"a": "atlandi", "b": "atlandi"}
                continue

            # Adım 2: Yatay ayna testi (#6) + yörünge gürültüsü eleme
            ayna = self._ayna_testi_uygula(
                blok, sol_model, sag_model, cihaz, _kare_coz_jpeg, _ayni_roi_en_yuksek_conf_filtrele
            )
            blok["ayna_bilgi"] = ayna

            sebep = str(blok.get("sebep", ""))
            ksay = int(blok.get("kare_sayisi", len(blok.get("kareler", []))))

            if sebep == "tek_taraf_a" and ayna["a"] == "basarisiz" and iz_a < 8:
                kare_p, _ = _blok_kararini_puanla("IKISI_DE_HATALI", blok)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "ayna_halusinasyon_a"
                continue

            if sebep == "tek_taraf_b" and ayna["b"] == "basarisiz" and iz_b < 8:
                kare_p, _ = _blok_kararini_puanla("IKISI_DE_HATALI", blok)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "ayna_halusinasyon_b"
                continue

            if sebep == "farkli_kutular":
                if ayna["a"] == "guclu" and iz_a >= 8 and ayna["b"] == "basarisiz" and iz_b < 5:
                    kare_p, _ = _blok_kararini_puanla("A", blok)
                    blok_kararlari[idx] = kare_p
                    blok_kaynaklari[idx] = "ayna_fark_a"
                    continue
                if ayna["b"] == "guclu" and iz_b >= 8 and ayna["a"] == "basarisiz" and iz_a < 5:
                    kare_p, _ = _blok_kararini_puanla("B", blok)
                    blok_kararlari[idx] = kare_p
                    blok_kaynaklari[idx] = "ayna_fark_b"
                    continue

            if sebep == "tek_taraf_a" and ksay <= 2 and iz_a <= 3 and ayna["a"] != "guclu":
                kare_p, _ = _blok_kararini_puanla("IKISI_DE_HATALI", blok)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "anlik_gurultu_a"
                continue

            if sebep == "tek_taraf_b" and ksay <= 2 and iz_b <= 3 and ayna["b"] != "guclu":
                kare_p, _ = _blok_kararini_puanla("IKISI_DE_HATALI", blok)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "anlik_gurultu_b"
                continue

            cozulmemis.append(idx)

        # Adım 3: Etki puanına göre en kritik <= Top-K bloğu seç, kalanları otonom kapat
        def _etki_puani(b_idx: int) -> float:
            b = bloklar[b_idx]
            temsilci = b["temsilci_kayit"]
            tum_b = (temsilci.get("boxes_a") or []) + (temsilci.get("boxes_b") or [])
            max_c = max((float(x.get("conf", 0.0)) for x in tum_b), default=0.35)
            carpan = 1.35 if b.get("sebep") == "farkli_kutular" else 1.0
            return float(b.get("kare_sayisi", 1)) * (1.0 + max_c) * carpan

        cozulmemis.sort(key=_etki_puani, reverse=True)
        kritik_indeksler = sorted(cozulmemis[: self.kritik_soru_limiti])
        kritik_kumesi = set(kritik_indeksler)

        for idx in cozulmemis:
            if idx in kritik_kumesi:
                blok_kaynaklari[idx] = "insan_kritik_bekliyor"
                continue
            b = bloklar[idx]
            sebep = str(b.get("sebep", ""))
            ayna = b.get("ayna_bilgi", {})
            iz = b.get("iz_bilgi", {})
            if sebep == "tek_taraf_a" and ayna.get("a") == "guclu" and iz.get("a", 0) >= 10:
                kare_p, _ = _blok_kararini_puanla("A", b)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "yorunge_ayna_a"
            elif sebep == "tek_taraf_b" and ayna.get("b") == "guclu" and iz.get("b", 0) >= 10:
                kare_p, _ = _blok_kararini_puanla("B", b)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "yorunge_ayna_b"
            else:
                kare_p, _ = _blok_kararini_puanla("NOTR", b)
                blok_kararlari[idx] = kare_p
                blok_kaynaklari[idx] = "belirsiz_pas"

        return {
            "blok_kararlari": blok_kararlari,
            "blok_kaynaklari": blok_kaynaklari,
            "kritik_blok_indeksleri": kritik_indeksler,
        }

    # ------------------------------------------------------------------
    # #2 JITTER, STABİLİTE & KALMAN / BOT-SORT ANALİZİ
    # ------------------------------------------------------------------
    def _jitter_ve_stabilite_hesapla(self) -> Dict[str, Any]:
        sirali_kareler = sorted(self.mutabakat_haritasi.keys())
        sonuc: Dict[str, Any] = {
            "cift_sayisi": 0,
            "uclu_sayisi": 0,
        }
        veriler: Dict[str, Dict[str, Any]] = {
            "a": {"j_px": [], "j_oran": [], "boy_j": [], "k_sapma": [], "conf": [], "id_degisim": 0, "gecis": 0},
            "b": {"j_px": [], "j_oran": [], "boy_j": [], "k_sapma": [], "conf": [], "id_degisim": 0, "gecis": 0},
        }

        if not sirali_kareler:
            for m in ("a", "b"):
                veriler[m]["stabilite_skoru"] = 50.0
            sonuc.update(self._stabilite_sozlugu_don(veriler))
            return sonuc

        # İlk olarak her mutabakat karesindeki kutuların conf ve kalman sapmalarını topla
        for fno in sirali_kareler:
            for anc in self.mutabakat_haritasi[fno]:
                for m, bkey in (("a", "box_a"), ("b", "box_b")):
                    bx = anc[bkey]
                    veriler[m]["conf"].append(float(bx.get("conf", 0.0)))
                    k_xyxy = bx.get("kalman_xyxy")
                    if k_xyxy is not None:
                        cx1, cy1, _, _, _, _ = _kutu_geometri(bx["xyxy"])
                        cx2, cy2, _, _, _, _ = _kutu_geometri(k_xyxy)
                        veriler[m]["k_sapma"].append(math.hypot(cx1 - cx2, cy1 - cy2))

        def _anc_esle(anc_hedef: Dict[str, Any], adaylar: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
            en_iyi = None
            en_skor = -1.0
            fw = max(1, int(anc_hedef.get("frame_w", 1280)))
            fh = max(1, int(anc_hedef.get("frame_h", 720)))
            for a in adaylar:
                if (
                    (anc_hedef.get("tid_a") is not None and a.get("tid_a") == anc_hedef.get("tid_a"))
                    or (anc_hedef.get("tid_b") is not None and a.get("tid_b") == anc_hedef.get("tid_b"))
                ):
                    return a
                iou = iou_hesapla(anc_hedef["avg_xyxy"], a["avg_xyxy"])
                if iou >= 0.15 or _kutular_uyumlu_mu(anc_hedef["avg_xyxy"], a["avg_xyxy"], fw, fh):
                    if iou > en_skor:
                        en_skor = iou
                        en_iyi = a
            return en_iyi

        # İkili boyut/ID değişimleri ve üçlü merkez jitter ölçümü
        for i in range(1, len(sirali_kareler)):
            f_prev = sirali_kareler[i - 1]
            f_curr = sirali_kareler[i]
            if (f_curr - f_prev) > 2:
                continue
            for anc_curr in self.mutabakat_haritasi[f_curr]:
                anc_prev = _anc_esle(anc_curr, self.mutabakat_haritasi[f_prev])
                if anc_prev is None:
                    continue
                sonuc["cift_sayisi"] += 1
                for m, bkey, tidkey in (("a", "box_a", "tid_a"), ("b", "box_b", "tid_b")):
                    _, _, _, _, _, area_p = _kutu_geometri(anc_prev[bkey]["xyxy"])
                    _, _, _, _, _, area_c = _kutu_geometri(anc_curr[bkey]["xyxy"])
                    veriler[m]["boy_j"].append(abs(area_c - area_p) / max(area_c, area_p, 1.0) * 100.0)
                    veriler[m]["gecis"] += 1
                    tp, tc = anc_prev.get(tidkey), anc_curr.get(tidkey)
                    if tp is not None and tc is not None and int(tp) != int(tc):
                        veriler[m]["id_degisim"] += 1

        for i in range(1, len(sirali_kareler) - 1):
            f0, f1, f2 = sirali_kareler[i - 1], sirali_kareler[i], sirali_kareler[i + 1]
            if (f1 - f0) > 2 or (f2 - f1) > 2:
                continue
            alpha = float(f1 - f0) / max(1.0, float(f2 - f0))
            for anc1 in self.mutabakat_haritasi[f1]:
                anc0 = _anc_esle(anc1, self.mutabakat_haritasi[f0])
                anc2 = _anc_esle(anc1, self.mutabakat_haritasi[f2])
                if anc0 is None or anc2 is None:
                    continue
                sonuc["uclu_sayisi"] += 1
                for m, bkey in (("a", "box_a"), ("b", "box_b")):
                    x0, y0, _, _, _, _ = _kutu_geometri(anc0[bkey]["xyxy"])
                    x1, y1, _, _, d1, _ = _kutu_geometri(anc1[bkey]["xyxy"])
                    x2, y2, _, _, _, _ = _kutu_geometri(anc2[bkey]["xyxy"])
                    pred_x = x0 + alpha * (x2 - x0)
                    pred_y = y0 + alpha * (y2 - y0)
                    j_px = math.hypot(x1 - pred_x, y1 - pred_y)
                    j_oran = (j_px / max(10.0, d1)) * 100.0
                    veriler[m]["j_px"].append(j_px)
                    veriler[m]["j_oran"].append(j_oran)

        sonuc.update(self._stabilite_sozlugu_don(veriler))
        return sonuc

    def _stabilite_sozlugu_don(self, veriler: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for m in ("a", "b"):
            vm = veriler[m]
            ort_j_px = float(np.mean(vm["j_px"])) if vm["j_px"] else 0.0
            ort_j_oran = float(np.mean(vm["j_oran"])) if vm["j_oran"] else 0.0
            ort_boy_j = float(np.mean(vm["boy_j"])) if vm["boy_j"] else 0.0
            ort_kalman = float(np.mean(vm["k_sapma"])) if vm["k_sapma"] else 0.0
            conf_std = float(np.std(vm["conf"])) * 100.0 if len(vm["conf"]) > 1 else 0.0
            gecis = max(1, vm["gecis"])
            id_switch = int(vm["id_degisim"])
            id_switch_orani = (id_switch / gecis) * 100.0

            # 0-100 stabilite skoru (jitter ve id-switch arttıkça pürüzsüz düşer)
            ceza = min(90.0, ort_j_oran * 2.2 + ort_boy_j * 0.9 + id_switch_orani * 3.0 + min(15.0, ort_kalman * 0.4))
            stab_skor = round(max(10.0, min(100.0, 100.0 - ceza)), 1)

            out[f"merkez_jitter_px_{m}"] = round(ort_j_px, 2)
            out[f"merkez_jitter_oran_{m}"] = round(ort_j_oran, 2)
            out[f"boyut_jitter_oran_{m}"] = round(ort_boy_j, 2)
            out[f"kalman_sapma_px_{m}"] = round(ort_kalman, 2)
            out[f"conf_std_{m}"] = round(conf_std, 2)
            out[f"id_switch_{m}"] = id_switch
            out[f"stabilite_skoru_{m}"] = stab_skor
        return out

    # ------------------------------------------------------------------
    # #3 İLK YAKALAMA VE SON BIRAKMA YARIŞI
    # ------------------------------------------------------------------
    def _hedef_sureklilik_siniri(
        self,
        kare_izleri: Dict[int, List[Dict[str, Any]]],
        baslangic_f: int,
        baslangic_box: Dict[str, Any],
        yon: int,
        sinir_f: int,
    ) -> int:
        """Mutabakat bölümü sınırından geriye (`yon=-1`) veya ileriye (`yon=+1`) aynı hedefin ilk/son karesini bulur."""
        fw, fh = self.frame_boyutu_varsayilan
        diag = max(1.0, math.hypot(float(fw), float(fh)))
        ref_box = dict(baslangic_box)
        ref_tid = ref_box.get("track_id")
        son_eslesen_f = baslangic_f
        ardisik_kayip = 0
        f = baslangic_f + yon

        while (f >= sinir_f if yon < 0 else f <= sinir_f):
            adaylar = kare_izleri.get(f)
            bulunan = None
            if adaylar:
                if ref_tid is not None:
                    for b in adaylar:
                        if b.get("track_id") is not None and int(b["track_id"]) == int(ref_tid):
                            bulunan = b
                            break
                if bulunan is None:
                    for b in adaylar:
                        iou = iou_hesapla(b["xyxy"], ref_box["xyxy"])
                        d_px, _ = _kutu_norm_mesafe(b["xyxy"], ref_box["xyxy"], fw, fh)
                        if iou >= 0.12 or d_px <= 0.14 * diag:
                            bulunan = b
                            break
            if bulunan is not None:
                son_eslesen_f = f
                ref_box = bulunan
                if bulunan.get("track_id") is not None:
                    ref_tid = bulunan["track_id"]
                ardisik_kayip = 0
            else:
                ardisik_kayip += 1
                if ardisik_kayip > 3:
                    break
            f += yon
        return son_eslesen_f

    def _yakalama_ve_birakma_hesapla(self) -> Dict[str, Any]:
        sirali = sorted(self.mutabakat_haritasi.keys())
        if not sirali:
            return {
                "bolum_sayisi": 0,
                "toplam_erken_a": 0,
                "toplam_erken_b": 0,
                "toplam_gec_a": 0,
                "toplam_gec_b": 0,
                "erken_kazanim_a": 0,
                "erken_kazanim_b": 0,
                "gec_kazanim_a": 0,
                "gec_kazanim_b": 0,
                "ort_erken_a": 0.0,
                "ort_erken_b": 0.0,
                "ort_gec_a": 0.0,
                "ort_gec_b": 0.0,
            }

        ep_gap = max(15, int(round(self.fps * 0.8)))
        max_pencere = max(60, int(round(self.fps * 2.5)))
        bolumler: List[Tuple[int, int]] = []
        bas = sirali[0]
        onceki = sirali[0]
        for f in sirali[1:]:
            if f - onceki > ep_gap:
                bolumler.append((bas, onceki))
                bas = f
            onceki = f
        bolumler.append((bas, onceki))

        top_ea = top_eb = top_ga = top_gb = 0
        kaz_ea = kaz_eb = kaz_ga = kaz_gb = 0

        for idx, (t_start, t_end) in enumerate(bolumler):
            alt_sinir = max(1, t_start - max_pencere)
            if idx > 0:
                alt_sinir = max(alt_sinir, bolumler[idx - 1][1] + 1)
            ust_sinir = t_end + max_pencere
            if idx + 1 < len(bolumler):
                ust_sinir = min(ust_sinir, bolumler[idx + 1][0] - 1)

            anc_s = self.mutabakat_haritasi[t_start][0]
            anc_e = self.mutabakat_haritasi[t_end][0]

            ilk_a = self._hedef_sureklilik_siniri(self.kare_iz_kayitlari_a, t_start, anc_s["box_a"], -1, alt_sinir)
            ilk_b = self._hedef_sureklilik_siniri(self.kare_iz_kayitlari_b, t_start, anc_s["box_b"], -1, alt_sinir)
            if ilk_a < ilk_b:
                top_ea += (ilk_b - ilk_a)
                kaz_ea += 1
            elif ilk_b < ilk_a:
                top_eb += (ilk_a - ilk_b)
                kaz_eb += 1

            son_a = self._hedef_sureklilik_siniri(self.kare_iz_kayitlari_a, t_end, anc_e["box_a"], 1, ust_sinir)
            son_b = self._hedef_sureklilik_siniri(self.kare_iz_kayitlari_b, t_end, anc_e["box_b"], 1, ust_sinir)
            if son_a > son_b:
                top_ga += (son_a - son_b)
                kaz_ga += 1
            elif son_b > son_a:
                top_gb += (son_b - son_a)
                kaz_gb += 1

        n_b = max(1, len(bolumler))
        return {
            "bolum_sayisi": len(bolumler),
            "toplam_erken_a": top_ea,
            "toplam_erken_b": top_eb,
            "toplam_gec_a": top_ga,
            "toplam_gec_b": top_gb,
            "erken_kazanim_a": kaz_ea,
            "erken_kazanim_b": kaz_eb,
            "gec_kazanim_a": kaz_ga,
            "gec_kazanim_b": kaz_gb,
            "ort_erken_a": round(top_ea / n_b, 1),
            "ort_erken_b": round(top_eb / n_b, 1),
            "ort_gec_a": round(top_ga / n_b, 1),
            "ort_gec_b": round(top_gb / n_b, 1),
        }

    # ------------------------------------------------------------------
    # #4, #5, #7 ÖZETLERİ VE 6 BOYUTLU BİLEŞİK SKOR DERLEME
    # ------------------------------------------------------------------
    @staticmethod
    def _hiz_istatistigi(kayitlar: List[Tuple[int, float]]) -> Dict[str, Any]:
        if not kayitlar:
            return {"ort_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0, "teorik_fps": 0.0, "takilma": 0}
        degerler = [v for f, v in kayitlar if (len(kayitlar) <= 5 or f > 3)]
        arr = np.asarray(degerler or [v for _, v in kayitlar], dtype=np.float64)
        ort = float(np.mean(arr))
        p50 = float(np.percentile(arr, 50))
        p95 = float(np.percentile(arr, 95))
        mx = float(np.max(arr))
        takilma_esik = max(40.0, 2.5 * p50)
        takilma = int(np.count_nonzero(arr > takilma_esik))
        tfps = (1000.0 / ort) if ort > 0.01 else 0.0
        return {
            "ort_ms": round(ort, 2),
            "p50_ms": round(p50, 2),
            "p95_ms": round(p95, 2),
            "max_ms": round(mx, 2),
            "teorik_fps": round(tfps, 1),
            "takilma": takilma,
        }

    def _bloklardan_boyut_ve_blur_tamamla(
        self,
        bloklar: List[Dict[str, Any]],
        blok_kararlari: List[Optional[List[Dict[str, Any]]]],
    ) -> Dict[int, str]:
        """Çözülen blokların kararlarını boyut kovalarına ekler ve kare bazlı kazanan haritası döner."""
        blok_kare_karar: Dict[int, str] = {}
        for blok, puanlar in zip(bloklar, blok_kararlari):
            if not puanlar:
                continue
            for fk, p in zip(blok["kareler"], puanlar):
                fno = int(fk["frame_no"])
                hak_a = p.get("hakli_a", 0) > 0
                hak_b = p.get("hakli_b", 0) > 0
                ikisi_h = p.get("ikisi_hatali", 0) > 0
                ikisi_d = p.get("ikisi_dogru", 0) > 0
                ba = fk.get("boxes_a") or []
                bb = fk.get("boxes_b") or []

                if hak_a:
                    blok_kare_karar[fno] = "A"
                    if ba:
                        s = hedef_boyut_sinifi(ba[0]["xyxy"])
                        self.boyut_veri["a"][s]["hakli_kare"] += 1
                        if not bb:
                            self.boyut_veri["b"][s]["kacirma_kare"] += 1
                elif hak_b:
                    blok_kare_karar[fno] = "B"
                    if bb:
                        s = hedef_boyut_sinifi(bb[0]["xyxy"])
                        self.boyut_veri["b"][s]["hakli_kare"] += 1
                        if not ba:
                            self.boyut_veri["a"][s]["kacirma_kare"] += 1
                elif ikisi_d:
                    blok_kare_karar[fno] = "IKISI_DOGRU"
                    if ba:
                        self.boyut_veri["a"][hedef_boyut_sinifi(ba[0]["xyxy"])]["hakli_kare"] += 1
                    if bb:
                        self.boyut_veri["b"][hedef_boyut_sinifi(bb[0]["xyxy"])]["hakli_kare"] += 1
                elif ikisi_h:
                    blok_kare_karar[fno] = "HATALI"
        return blok_kare_karar

    def _blur_analizi_hesapla(self, blok_kare_karar: Dict[int, str]) -> Dict[str, Any]:
        if not self.kare_blur:
            return {
                "p25_esik": 0.0,
                "bulanik_kare_sayisi": 0,
                "normal_kare_sayisi": 0,
                "bulanik_tutunma_a": 100.0,
                "bulanik_tutunma_b": 100.0,
                "normal_tespit_a": 0.0,
                "normal_tespit_b": 0.0,
                "bulanik_tespit_a": 0.0,
                "bulanik_tespit_b": 0.0,
                "blur_conf_a": 0.0,
                "blur_conf_b": 0.0,
            }

        vals = list(self.kare_blur.values())
        min_v, max_v = min(vals), max(vals)
        p25 = float(np.percentile(vals, 25)) if len(vals) >= 4 else min_v
        ayrim_var = (max_v - min_v) > max(1.0, min_v * 0.05)

        bul_kareler = {f for f, v in self.kare_blur.items() if (ayrim_var and v <= p25)}
        norm_kareler = set(self.kare_blur.keys()) - bul_kareler

        sonuc: Dict[str, Any] = {
            "p25_esik": round(p25, 1),
            "bulanik_kare_sayisi": len(bul_kareler),
            "normal_kare_sayisi": len(norm_kareler),
        }

        for m, m_idx, rak_str, ben_str in (("a", 0, "B", "A"), ("b", 1, "A", "B")):
            n_det = sum(1 for f in norm_kareler if self.kare_tespit_durum.get(f, (False, False))[m_idx])
            n_oran = (n_det / len(norm_kareler) * 100.0) if norm_kareler else 0.0

            b_confs = [
                self.kare_tespit_durum[f][2 + m_idx]
                for f in bul_kareler
                if self.kare_tespit_durum.get(f, (False, False))[m_idx]
            ]
            b_det = len(b_confs)
            b_oran = (b_det / len(bul_kareler) * 100.0) if bul_kareler else n_oran

            # Bulanık karelerde hedef varken kaçırma oranı üzerinden tutunma
            bul_hedefli = 0
            bul_basarili = 0
            for f in bul_kareler:
                if f in self.mutabakat_haritasi:
                    bul_hedefli += 1
                    bul_basarili += 1
                else:
                    k = blok_kare_karar.get(f)
                    if k in (ben_str, "IKISI_DOGRU"):
                        bul_hedefli += 1
                        bul_basarili += 1
                    elif k == rak_str:
                        bul_hedefli += 1
            if bul_hedefli > 0:
                tutunma = (bul_basarili / bul_hedefli) * 100.0
            elif norm_kareler and n_oran > 0:
                tutunma = min(100.0, (b_oran / max(1.0, n_oran)) * 100.0)
            else:
                tutunma = 100.0

            sonuc[f"normal_tespit_{m}"] = round(n_oran, 1)
            sonuc[f"bulanik_tespit_{m}"] = round(b_oran, 1)
            sonuc[f"blur_conf_{m}"] = round((float(np.mean(b_confs)) * 100.0) if b_confs else 0.0, 1)
            sonuc[f"bulanik_tutunma_{m}"] = round(min(100.0, max(0.0, tutunma)), 1)

        return sonuc

    def _coklu_esik_hesapla(self, islenen_frame: int) -> Dict[str, Any]:
        toplam_hedef = self.esik_mutabakat_hedef_toplam
        denom = toplam_hedef if toplam_hedef > 0 else max(1, islenen_frame)
        egri_a: List[float] = []
        egri_b: List[float] = []
        tespit_say_a: List[int] = []
        tespit_say_b: List[int] = []

        for esik in ESIK_LISTESI:
            ts_a = self.esik_tespit_a[esik]
            ts_b = self.esik_tespit_b[esik]
            tespit_say_a.append(ts_a)
            tespit_say_b.append(ts_b)
            if toplam_hedef > 0:
                egri_a.append(round((self.esik_mutabakat_korunan_a[esik] / denom) * 100.0, 1))
                egri_b.append(round((self.esik_mutabakat_korunan_b[esik] / denom) * 100.0, 1))
            else:
                egri_a.append(round((ts_a / denom) * 100.0, 1))
                egri_b.append(round((ts_b / denom) * 100.0, 1))

        auc_a = float(np.trapezoid(egri_a) / max(1, len(egri_a) - 1)) if hasattr(np, "trapezoid") else float(np.trapz(egri_a) / max(1, len(egri_a) - 1))
        auc_b = float(np.trapezoid(egri_b) / max(1, len(egri_b) - 1)) if hasattr(np, "trapezoid") else float(np.trapz(egri_b) / max(1, len(egri_b) - 1))

        return {
            "esikler": list(ESIK_LISTESI),
            "kaynak": "mutabakat" if toplam_hedef > 0 else "tum_video",
            "egri_a": egri_a,
            "egri_b": egri_b,
            "tespit_say_a": tespit_say_a,
            "tespit_say_b": tespit_say_b,
            "auc_a": round(auc_a, 1),
            "auc_b": round(auc_b, 1),
        }

    def _boyut_ozeti_hesapla(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for m in ("a", "b"):
            out[m] = {}
            for s in BOYUT_SINIFLARI:
                d = self.boyut_veri[m][s]
                tk = d["tespit_kare"]
                toplam_dogrulanan = d["mutabakat_kare"] + d["hakli_kare"] + d["kacirma_kare"]
                dogruluk = (
                    ((d["mutabakat_kare"] + d["hakli_kare"]) / toplam_dogrulanan * 100.0)
                    if toplam_dogrulanan > 0
                    else (100.0 if tk > 0 else 0.0)
                )
                ca_say = d["conf_adet"]
                out[m][s] = {
                    "tespit_kare": tk,
                    "ort_conf": round((d["conf_toplam"] / ca_say * 100.0) if ca_say > 0 else 0.0, 1),
                    "mutabakat_kare": d["mutabakat_kare"],
                    "hakli_kare": d["hakli_kare"],
                    "kacirma_kare": d["kacirma_kare"],
                    "dogruluk": round(dogruluk, 1),
                }
        return out

    def _zaman_seridi_ozetle(self, toplam_dilim: int = 160) -> List[str]:
        if not self.zaman_durumlari:
            return []
        n = len(self.zaman_durumlari)
        dilim = min(toplam_dilim, n)
        serit: List[str] = []
        oncelik = {"catisma": 4, "ayrilik_a": 3, "ayrilik_b": 3, "mutabakat": 2, "bos": 1}
        for i in range(dilim):
            s_i = int(i * n / dilim)
            e_i = max(s_i + 1, int((i + 1) * n / dilim))
            alt = [dur for _, dur in self.zaman_durumlari[s_i:e_i]]
            baskin = max(alt, key=lambda d: (alt.count(d), oncelik.get(d, 0)))
            serit.append(baskin)
        return serit

    def _bilesik_skorlar_ve_teshisler(
        self,
        ozet_son: Dict[str, Any],
        jitter: Dict[str, Any],
        yakalama: Dict[str, Any],
        boyut: Dict[str, Any],
        esik: Dict[str, Any],
        blur: Dict[str, Any],
        hiz_a: Dict[str, Any],
        hiz_b: Dict[str, Any],
        iz_a: Dict[str, Any],
        iz_b: Dict[str, Any],
        ayna: Dict[str, Any],
        kaynak_ozet: Dict[str, Any],
        sol_model_adi: str,
        sag_model_adi: str,
        islenen_frame: int,
    ) -> Tuple[Dict[str, Dict[str, float]], float, float, List[str]]:
        skor_a_olay = float(ozet_son.get("skor_a", 0.0))
        skor_b_olay = float(ozet_son.get("skor_b", 0.0))
        odul_a, ceza_a = int(ozet_son.get("odul_a", 0)), int(ozet_son.get("ceza_sayisi_a", 0))
        odul_b, ceza_b = int(ozet_son.get("odul_b", 0)), int(ozet_son.get("ceza_sayisi_b", 0))
        dog_a = (odul_a / (odul_a + ceza_a) * 100.0) if (odul_a + ceza_a) > 0 else 75.0
        dog_b = (odul_b / (odul_b + ceza_b) * 100.0) if (odul_b + ceza_b) > 0 else 75.0

        fark_norm = (skor_a_olay - skor_b_olay) / max(10.0, abs(skor_a_olay) + abs(skor_b_olay))
        olay_a = max(0.0, min(100.0, dog_a * 0.8 + 10.0 + fark_norm * 20.0))
        olay_b = max(0.0, min(100.0, dog_b * 0.8 + 10.0 - fark_norm * 20.0))

        stab_a = float(jitter.get("stabilite_skoru_a", 50.0))
        stab_b = float(jitter.get("stabilite_skoru_b", 50.0))

        # Yakalama & Tutunma (Lead + Hold + En uzun iz)
        lead_a, lead_b = yakalama["toplam_erken_a"], yakalama["toplam_erken_b"]
        hold_a, hold_b = yakalama["toplam_gec_a"], yakalama["toplam_gec_b"]
        en_uzun_a, en_uzun_b = iz_a.get("en_uzun_iz", 0), iz_b.get("en_uzun_iz", 0)
        iz_oran_a = min(100.0, (en_uzun_a / max(1.0, float(islenen_frame) * 0.25)) * 100.0) if en_uzun_a > 0 else 50.0
        iz_oran_b = min(100.0, (en_uzun_b / max(1.0, float(islenen_frame) * 0.25)) * 100.0) if en_uzun_b > 0 else 50.0
        lh_fark = (lead_a + hold_a) - (lead_b + hold_b)
        lh_payda = max(10.0, float(lead_a + hold_a + lead_b + hold_b))
        yak_a = max(10.0, min(100.0, 50.0 + (lh_fark / lh_payda) * 35.0 + (iz_oran_a - 50.0) * 0.3))
        yak_b = max(10.0, min(100.0, 50.0 - (lh_fark / lh_payda) * 35.0 + (iz_oran_b - 50.0) * 0.3))

        # Eşik dayanıklılığı
        esik_a = max(0.0, min(100.0, float(esik["auc_a"]) * 0.85 + max(0.0, 15.0 - float(jitter["conf_std_a"]))))
        esik_b = max(0.0, min(100.0, float(esik["auc_b"]) * 0.85 + max(0.0, 15.0 - float(jitter["conf_std_b"]))))

        # Uzak (<32px) + Blur dayanıklılığı
        uzak_a_d = boyut["a"]["kucuk"]
        uzak_b_d = boyut["b"]["kucuk"]
        uzak_toplam = max(1, uzak_a_d["tespit_kare"] + uzak_b_d["tespit_kare"])
        uzak_pay_a = (uzak_a_d["tespit_kare"] / uzak_toplam) * 100.0 if (uzak_a_d["tespit_kare"] + uzak_b_d["tespit_kare"]) > 0 else 50.0
        uzak_pay_b = (uzak_b_d["tespit_kare"] / uzak_toplam) * 100.0 if (uzak_a_d["tespit_kare"] + uzak_b_d["tespit_kare"]) > 0 else 50.0
        uzak_basari_a = (uzak_a_d["dogruluk"] * 0.6 + uzak_pay_a * 0.4) if uzak_a_d["tespit_kare"] > 0 else float(blur["bulanik_tutunma_a"])
        uzak_basari_b = (uzak_b_d["dogruluk"] * 0.6 + uzak_pay_b * 0.4) if uzak_b_d["tespit_kare"] > 0 else float(blur["bulanik_tutunma_b"])
        zor_a = round(max(10.0, min(100.0, 0.50 * uzak_basari_a + 0.50 * float(blur["bulanik_tutunma_a"]))), 1)
        zor_b = round(max(10.0, min(100.0, 0.50 * uzak_basari_b + 0.50 * float(blur["bulanik_tutunma_b"]))), 1)

        # Hız skoru (gerçek zamanlı bütçe ~33.3ms baz alınarak + göreli P95 kıyas)
        def _tek_hiz_skoru(h: Dict[str, Any], diger_p95: float) -> float:
            ort = float(h.get("ort_ms", 0.0))
            p95 = float(h.get("p95_ms", 0.0))
            if ort <= 0.001:
                return 75.0
            fps_puan = max(20.0, min(100.0, 100.0 - max(0.0, (ort - 12.0) * 1.4)))
            if diger_p95 > 0.0 and p95 > 0.0:
                goreli = max(-15.0, min(15.0, ((diger_p95 - p95) / max(p95, diger_p95)) * 30.0))
            else:
                goreli = 0.0
            takilma_cez = min(20.0, float(h.get("takilma", 0)) * 2.0)
            return round(max(10.0, min(100.0, fps_puan + goreli - takilma_cez)), 1)

        hiz_sk_a = _tek_hiz_skoru(hiz_a, float(hiz_b.get("p95_ms", 0.0)))
        hiz_sk_b = _tek_hiz_skoru(hiz_b, float(hiz_a.get("p95_ms", 0.0)))

        alt_boyutlar = {
            "a": {
                "olay_hakem": round(olay_a, 1),
                "stabilite": round(stab_a, 1),
                "yakalama_tutunma": round(yak_a, 1),
                "esik_dayaniklilik": round(esik_a, 1),
                "zorluk_uzak": round(zor_a, 1),
                "hiz": round(hiz_sk_a, 1),
            },
            "b": {
                "olay_hakem": round(olay_b, 1),
                "stabilite": round(stab_b, 1),
                "yakalama_tutunma": round(yak_b, 1),
                "esik_dayaniklilik": round(esik_b, 1),
                "zorluk_uzak": round(zor_b, 1),
                "hiz": round(hiz_sk_b, 1),
            },
        }
        top_a = round(sum(alt_boyutlar["a"][k] * w for k, w in AGIRLIKLAR.items()), 1)
        top_b = round(sum(alt_boyutlar["b"][k] * w for k, w in AGIRLIKLAR.items()), 1)

        # Somut Mühendislik Teşhisleri
        teshisler: List[str] = []
        a_ad, b_ad = sol_model_adi, sag_model_adi

        # 1. Genel ve Köprü/Ayna özeti
        toplam_otonom = (
            kaynak_ozet["kopru_kare"] + kaynak_ozet["ayna_hal_kare"]
            + kaynak_ozet["anlik_gurultu_kare"] + kaynak_ozet["yorunge_ayna_kare"]
        )
        if kaynak_ozet["toplam_ayrilik_kare"] > 0:
            teshisler.append(
                f"Otonom Ön Çözüm: {kaynak_ozet['toplam_ayrilik_kare']} anlaşmazlık karesinin "
                f"{toplam_otonom} karesi insan müdahalesi gerekmeden (Köprü: {kaynak_ozet['kopru_kare']}k, "
                f"Ayna Halüsinasyon: {kaynak_ozet['ayna_hal_kare']}k) otonom çözüldü; "
                f"yalnızca {kaynak_ozet['insan_blok']} kritik blok onaya sunuldu."
            )

        # 2. Uzak hedef teşhisi
        uk_a, uk_b = uzak_a_d["tespit_kare"], uzak_b_d["tespit_kare"]
        if uk_a > 0 or uk_b > 0:
            if uk_a > uk_b * 1.15:
                teshisler.append(
                    f"Uzak / Küçük Hedef (<32px): {a_ad} {uk_a} karede tespit yaparken {b_ad} {uk_b} karede kaldı "
                    f"(Doğruluk: %{uzak_a_d['dogruluk']:.0f} vs %{uzak_b_d['dogruluk']:.0f})."
                )
            elif uk_b > uk_a * 1.15:
                teshisler.append(
                    f"Uzak / Küçük Hedef (<32px): {b_ad} {uk_b} karede tespit yaparken {a_ad} {uk_a} karede kaldı "
                    f"(Doğruluk: %{uzak_b_d['dogruluk']:.0f} vs %{uzak_a_d['dogruluk']:.0f})."
                )

        # 3. Stabilite & Jitter teşhisi
        ja, jb = jitter["merkez_jitter_px_a"], jitter["merkez_jitter_px_b"]
        if ja > 0 or jb > 0:
            daha_stabil = a_ad if stab_a >= stab_b else b_ad
            teshisler.append(
                f"Kutu Stabilitesi & BoT-SORT: {daha_stabil} daha kararlı kilitlenme sağladı "
                f"(Merkez Jitter: {ja:.2f}px vs {jb:.2f}px | ID Switch: {jitter['id_switch_a']} vs {jitter['id_switch_b']})."
            )

        # 4. İlk Yakalama / Son Bırakma
        if (lead_a + lead_b + hold_a + hold_b) > 0:
            teshisler.append(
                f"Yakalama Yarışı: {a_ad} erken +{lead_a} / geç +{hold_a} kare avantaj sağlarken, "
                f"{b_ad} erken +{lead_b} / geç +{hold_b} kare avantaj elde etti."
            )

        # 5. Çoklu Eşik & Güven Dayanıklılığı
        if esik["egri_a"] and esik["egri_b"]:
            p65_a = esik["egri_a"][3] if len(esik["egri_a"]) > 3 else 0.0
            p65_b = esik["egri_b"][3] if len(esik["egri_b"]) > 3 else 0.0
            teshisler.append(
                f"Çoklu Eşik Dayanıklılığı: 0.65 yüksek güven eşiğinde {a_ad} %{p65_a:.0f}, "
                f"{b_ad} %{p65_b:.0f} tutunma gösterdi (AUC: {esik['auc_a']:.1f} vs {esik['auc_b']:.1f})."
            )

        # 6. Blur & P95 Hız
        if hiz_a["ort_ms"] > 0 or hiz_b["ort_ms"] > 0:
            teshisler.append(
                f"Hız & Zorluk: {a_ad} ort. {hiz_a['ort_ms']:.1f}ms (P95: {hiz_a['p95_ms']:.1f}ms, Blur Tutunma: %{blur['bulanik_tutunma_a']:.0f}) | "
                f"{b_ad} ort. {hiz_b['ort_ms']:.1f}ms (P95: {hiz_b['p95_ms']:.1f}ms, Blur Tutunma: %{blur['bulanik_tutunma_b']:.0f})."
            )

        # 7. Ayna halüsinasyon özeti
        hal_a, hal_b = ayna["a"]["halusinasyon"], ayna["b"]["halusinasyon"]
        if hal_a > 0 or hal_b > 0:
            teshisler.append(
                f"Ayna Halüsinasyon Testi: Yatay çevirmede kaybolan sahte kutu sayısı -> "
                f"{a_ad}: {hal_a} blok | {b_ad}: {hal_b} blok."
            )

        return alt_boyutlar, top_a, top_b, teshisler

    def sonuclari_derle(
        self,
        bloklar: List[Dict[str, Any]],
        blok_kararlari: List[Optional[List[Dict[str, Any]]]],
        blok_kaynaklari: List[str],
        ozet_son: Dict[str, Any],
        toplam_kare: int,
        islenen_frame: int,
        mutabakat_sayisi: int,
        yakin_gecilen_sayisi: int,
        sol_model_adi: str,
        sag_model_adi: str,
    ) -> Dict[str, Any]:
        """7 katmanlı otonom analizin tüm çıktılarını raporlanabilir tek sözlükte toplar."""
        blok_kare_karar = self._bloklardan_boyut_ve_blur_tamamla(bloklar, blok_kararlari)

        # Çözüm kaynakları özeti
        kaynak_say: Dict[str, int] = {}
        kaynak_kare: Dict[str, int] = {}
        for blok, kay in zip(bloklar, blok_kaynaklari):
            k_ad = kay or "insan_kritik"
            kaynak_say[k_ad] = kaynak_say.get(k_ad, 0) + 1
            kaynak_kare[k_ad] = kaynak_kare.get(k_ad, 0) + int(blok.get("kare_sayisi", len(blok.get("kareler", []))))

        kaynak_ozet = {
            "toplam_blok": len(bloklar),
            "toplam_ayrilik_kare": sum(int(b.get("kare_sayisi", len(b.get("kareler", [])))) for b in bloklar),
            "kopru_a_blok": kaynak_say.get("kopru_a", 0),
            "kopru_b_blok": kaynak_say.get("kopru_b", 0),
            "kopru_kare": kaynak_kare.get("kopru_a", 0) + kaynak_kare.get("kopru_b", 0),
            "ayna_hal_a_blok": kaynak_say.get("ayna_halusinasyon_a", 0),
            "ayna_hal_b_blok": kaynak_say.get("ayna_halusinasyon_b", 0),
            "ayna_hal_kare": (
                kaynak_kare.get("ayna_halusinasyon_a", 0)
                + kaynak_kare.get("ayna_halusinasyon_b", 0)
                + kaynak_kare.get("ayna_fark_a", 0)
                + kaynak_kare.get("ayna_fark_b", 0)
            ),
            "anlik_gurultu_kare": kaynak_kare.get("anlik_gurultu_a", 0) + kaynak_kare.get("anlik_gurultu_b", 0),
            "yorunge_ayna_kare": kaynak_kare.get("yorunge_ayna_a", 0) + kaynak_kare.get("yorunge_ayna_b", 0),
            "insan_blok": kaynak_say.get("insan_kritik", 0),
            "insan_kare": kaynak_kare.get("insan_kritik", 0),
            "pas_blok": kaynak_say.get("belirsiz_pas", 0),
            "pas_kare": kaynak_kare.get("belirsiz_pas", 0),
        }

        jitter = self._jitter_ve_stabilite_hesapla()
        yakalama = self._yakalama_ve_birakma_hesapla()
        boyut = self._boyut_ozeti_hesapla()
        esik = self._coklu_esik_hesapla(islenen_frame)
        blur = self._blur_analizi_hesapla(blok_kare_karar)
        hiz_a = self._hiz_istatistigi(self.sure_ms_a)
        hiz_b = self._hiz_istatistigi(self.sure_ms_b)
        iz_a = self.takipci_a.iz_ozeti()
        iz_b = self.takipci_b.iz_ozeti()

        # Ayna tutarlılık yüzdesi ekle
        ayna_rapor: Dict[str, Any] = {}
        for m in ("a", "b"):
            st = dict(self.ayna_stats[m])
            t = max(1, st["test"])
            st["tutarlilik_yuzde"] = round(((st["gecen"] + 0.5 * st["zayif"]) / t) * 100.0, 1) if st["test"] > 0 else 100.0
            ayna_rapor[m] = st

        alt_boyutlar, bilesik_a, bilesik_b, teshisler = self._bilesik_skorlar_ve_teshisler(
            ozet_son=ozet_son,
            jitter=jitter,
            yakalama=yakalama,
            boyut=boyut,
            esik=esik,
            blur=blur,
            hiz_a=hiz_a,
            hiz_b=hiz_b,
            iz_a=iz_a,
            iz_b=iz_b,
            ayna=ayna_rapor,
            kaynak_ozet=kaynak_ozet,
            sol_model_adi=sol_model_adi,
            sag_model_adi=sag_model_adi,
            islenen_frame=islenen_frame,
        )

        return {
            "bilesik_skor_a": bilesik_a,
            "bilesik_skor_b": bilesik_b,
            "agirliklar": dict(AGIRLIKLAR),
            "alt_boyutlar": alt_boyutlar,
            "kaynak_ozet": kaynak_ozet,
            "jitter": jitter,
            "yakalama": yakalama,
            "boyut": boyut,
            "esik": esik,
            "blur": blur,
            "hiz": {"a": hiz_a, "b": hiz_b},
            "iz": {"a": iz_a, "b": iz_b},
            "ayna": ayna_rapor,
            "zaman_seridi": self._zaman_seridi_ozetle(),
            "teshisler": teshisler,
            "fps": self.fps,
            "cozunurluk": list(self.frame_boyutu_varsayilan),
            "toplam_kare": int(toplam_kare),
            "islenen_frame": int(islenen_frame),
            "mutabakat_sayisi": int(mutabakat_sayisi),
            "yakin_gecilen_sayisi": int(yakin_gecilen_sayisi),
        }
