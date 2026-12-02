"""Frame Etiketle 2.0 Süper Öğretmen Motor Yardımcıları:
- Doğal sıralama & video sekans gruplama
- .pt model metadata'sından doğal imgsz okuma & 6 GB VRAM uyumlu dinamik batch
- SAHI dilimleme çıkarımı + TTA yatay aynalama doğrulaması
- Opsiyonel SAM/FastSAM kutu sıkılaştırma
- Tespit-farkındalı bellek-içi hızlı pHash tekrar filtresi
- Çevrimdışı 2D Kalman + IoU zamansal yörünge analizcisi (hayalet eleme, kayıp kare interpolasyonu, onion-skin)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from scipy.fftpack import dct

from etiket_islemleri.frame_etiketle_oturum import dogal_anahtar, grup_anahtari_cikar
from ortak.iou import iou_hesapla


def dogal_siralama_anahtari(yol: Any) -> List[Any]:
    """Dosya veya Path nesneleri için doğal sayısal sıralama anahtarı (frame_2 < frame_10)."""
    return dogal_anahtar(str(yol))


def kareleri_sirala_ve_grupla(
    resim_dosyalari: List[Path], giris_kok: Path
) -> Dict[str, List[Path]]:
    """Görselleri video/alt klasör sekans gruplarına ayırır ve her grubu zaman sırasına sokar."""
    gruplar: Dict[str, List[Path]] = {}
    for p in resim_dosyalari:
        g = grup_anahtari_cikar(p, giris_kok)
        gruplar.setdefault(g, []).append(p)

    sirali_gruplar: Dict[str, List[Path]] = {}
    for g in sorted(gruplar.keys(), key=dogal_siralama_anahtari):
        sirali_gruplar[g] = sorted(
            gruplar[g],
            key=lambda x: dogal_siralama_anahtari(x.name),
        )
    return sirali_gruplar


def _gecerli_imgsz_coz(deger: Any) -> Optional[int]:
    if deger is None:
        return None
    try:
        if isinstance(deger, (list, tuple)) and deger:
            sayilar = [int(float(x)) for x in deger]
            val = max(sayilar)
        else:
            val = int(float(deger))
        if 64 <= val <= 4096:
            return val
    except Exception:
        pass
    return None


def model_imgsz_oku(model: Any, model_yolu: Optional[str] = None) -> Optional[int]:
    """Yüklü YOLO modelinden eğitim/override imgsz değerini güvenli şekilde çıkarır."""
    if model is not None:
        # 1. model.overrides
        overrides = getattr(model, "overrides", None)
        if isinstance(overrides, dict):
            v = _gecerli_imgsz_coz(overrides.get("imgsz"))
            if v is not None:
                return v

        # 2. model.ckpt['train_args']
        ckpt = getattr(model, "ckpt", None)
        if isinstance(ckpt, dict):
            train_args = ckpt.get("train_args")
            if isinstance(train_args, dict):
                v = _gecerli_imgsz_coz(train_args.get("imgsz"))
                if v is not None:
                    return v

        # 3. model.model.args
        inner = getattr(model, "model", None)
        if inner is not None:
            m_args = getattr(inner, "args", None)
            if isinstance(m_args, dict):
                v = _gecerli_imgsz_coz(m_args.get("imgsz"))
                if v is not None:
                    return v

    return None


def _32_katina_yuvarla(n: int, min_v: int = 128, max_v: int = 3840) -> int:
    n = max(min_v, min(max_v, int(n)))
    return max(min_v, ((n + 31) // 32) * 32)


def etkin_imgsz_hesapla(
    cozunurluk_modu: str,
    model_native_imgsz: Optional[int],
    img_w: int,
    img_h: int,
) -> int:
    """Çıkarım çözünürlüğünü (imgsz) hesaplar; varsayılan olarak görselin orijinal boyutunu korur."""
    if img_w <= 0 or img_h <= 0:
        return 640
    mod = str(cozunurluk_modu or "original").strip().lower()
    if mod in ("original", "orijinal", "auto", "otomatik"):
        return _32_katina_yuvarla(max(img_w, img_h), min_v=128, max_v=3840)
    if mod == "model_native":
        if model_native_imgsz is not None:
            return _32_katina_yuvarla(model_native_imgsz, min_v=128, max_v=2048)
        return _32_katina_yuvarla(max(img_w, img_h), min_v=128, max_v=3840)
    try:
        sayisal = int(float(mod))
        if 64 <= sayisal <= 4096:
            return _32_katina_yuvarla(sayisal, min_v=64, max_v=4096)
    except Exception:
        pass
    return _32_katina_yuvarla(max(img_w, img_h), min_v=128, max_v=3840)


def dinamik_batch_boyutu(imgsz: int, is_cuda: bool, istenen_batch: int = 16) -> int:
    """6 GB VRAM (RTX 4050) vb. GPU'larda OOM yaşamamak için imgsz'ye göre batch sınırlar."""
    ist = max(1, int(istenen_batch))
    if not is_cuda:
        return min(ist, 4) if imgsz <= 1280 else min(ist, 2)
    if imgsz <= 640:
        return min(ist, 16)
    if imgsz <= 1024:
        return min(ist, 8)
    if imgsz <= 1920:
        return min(ist, 4)
    if imgsz <= 2560:
        return min(ist, 2)
    return 1


def _sonuc_kutularini_coz(res: Any, sinif_haritasi: Dict[int, str]) -> List[Dict[str, Any]]:
    tahminler: List[Dict[str, Any]] = []
    if res is None or getattr(res, "boxes", None) is None or len(res.boxes) == 0:
        return tahminler
    try:
        b_data = res.boxes.data.cpu().numpy()
        for row in b_data:
            x1, y1, x2, y2, conf, cls_id = row[:6]
            cls_int = int(cls_id)
            tahminler.append({
                "xyxy": [float(x1), float(y1), float(x2), float(y2)],
                "conf": float(conf),
                "cls": cls_int,
                "name": sinif_haritasi.get(cls_int, str(cls_int)),
            })
    except Exception:
        pass
    return tahminler


def tekli_model_batch_cikarim(
    model: Any,
    imgs: List[np.ndarray],
    imgsz: int,
    conf: float,
    device: str,
    half: bool,
    sinif_haritasi: Dict[int, str],
) -> List[List[Dict[str, Any]]]:
    """Batch çıkarımını CUDA OOM korumalı olarak çalıştırır."""
    if not imgs:
        return []
    import torch

    n = len(imgs)
    try:
        with torch.inference_mode():
            sonuclar = model(
                imgs,
                imgsz=imgsz,
                batch=n,
                device=device,
                verbose=False,
                half=half,
                conf=conf,
            )
        return [_sonuc_kutularini_coz(res, sinif_haritasi) for res in sonuclar]
    except Exception as exc:
        # CUDA OOM veya batch uyuşmazlığı durumunda tek tek / yarı batch dene
        msg = str(exc).lower()
        if "out of memory" in msg or "cuda" in msg:
            try:
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            cikti: List[List[Dict[str, Any]]] = []
            for im in imgs:
                try:
                    with torch.inference_mode():
                        r = model(
                            [im],
                            imgsz=imgsz,
                            batch=1,
                            device=device,
                            verbose=False,
                            half=False,
                            conf=conf,
                        )
                    cikti.append(_sonuc_kutularini_coz(r[0], sinif_haritasi))
                except Exception:
                    cikti.append([])
            return cikti
        return [[] for _ in range(n)]


def _wbf_kutu_birlestir(
    kutular: List[Dict[str, Any]], iou_esigi: float = 0.45
) -> List[Dict[str, Any]]:
    """Tek bir modelin SAHI karoları veya TTA görünümleri içindeki kutuları WBF ile birleştirir."""
    if not kutular:
        return []
    sirali = sorted(kutular, key=lambda x: float(x.get("conf", 0.0)), reverse=True)
    kullanildi = [False] * len(sirali)
    birlestirilmis: List[Dict[str, Any]] = []

    for i in range(len(sirali)):
        if kullanildi[i]:
            continue
        kume = [sirali[i]]
        kullanildi[i] = True
        for j in range(i + 1, len(sirali)):
            if kullanildi[j]:
                continue
            if int(sirali[j]["cls"]) != int(sirali[i]["cls"]):
                continue
            if iou_hesapla(sirali[i]["xyxy"], sirali[j]["xyxy"]) >= iou_esigi:
                kume.append(sirali[j])
                kullanildi[j] = True

        payda = sum(max(1e-6, float(k["conf"])) for k in kume)
        x1 = sum(k["xyxy"][0] * float(k["conf"]) for k in kume) / payda
        y1 = sum(k["xyxy"][1] * float(k["conf"]) for k in kume) / payda
        x2 = sum(k["xyxy"][2] * float(k["conf"]) for k in kume) / payda
        y2 = sum(k["xyxy"][3] * float(k["conf"]) for k in kume) / payda
        en_iyi = max(kume, key=lambda k: float(k["conf"]))
        birlestirilmis.append({
            "xyxy": [float(x1), float(y1), float(x2), float(y2)],
            "conf": float(en_iyi["conf"]),
            "cls": int(en_iyi["cls"]),
            "name": str(en_iyi.get("name", en_iyi["cls"])),
        })

    return birlestirilmis


def _karo_koordinatlari_uret(
    img_w: int, img_h: int, tile_boyutu: int, overlap: float
) -> List[Tuple[int, int, int, int]]:
    tw = min(img_w, max(128, int(tile_boyutu)))
    th = min(img_h, max(128, int(tile_boyutu)))
    step_x = max(64, int(round(tw * (1.0 - max(0.0, min(0.5, overlap))))))
    step_y = max(64, int(round(th * (1.0 - max(0.0, min(0.5, overlap))))))

    xs = list(range(0, max(1, img_w - tw + 1), step_x))
    if not xs or xs[-1] + tw < img_w:
        xs.append(max(0, img_w - tw))

    ys = list(range(0, max(1, img_h - th + 1), step_y))
    if not ys or ys[-1] + th < img_h:
        ys.append(max(0, img_h - th))

    karolar: List[Tuple[int, int, int, int]] = []
    gorulen: set[Tuple[int, int, int, int]] = set()
    for y0 in ys:
        for x0 in xs:
            k = (x0, y0, min(img_w, x0 + tw), min(img_h, y0 + th))
            if k not in gorulen:
                gorulen.add(k)
                karolar.append(k)
    return karolar


def tek_goruntu_sahi_cikarim(
    model: Any,
    img: np.ndarray,
    imgsz_tam: int,
    conf: float,
    device: str,
    half: bool,
    sinif_haritasi: Dict[int, str],
    tile_boyutu: int = 640,
    overlap: float = 0.20,
    tam_kare_dahil: bool = True,
) -> List[Dict[str, Any]]:
    """Görseli üst üste binen karolara bölüp küçük/uzak hedefleri kaybetmeden SAHI çıkarımı yapar."""
    if img is None:
        return []
    h, w = img.shape[:2]

    # Küçük görselde karo bölmeye gerek yok -> doğrudan tek çıkarım
    if w <= int(tile_boyutu * 1.15) and h <= int(tile_boyutu * 1.15):
        return tekli_model_batch_cikarim(
            model, [img], imgsz_tam, conf, device, half, sinif_haritasi
        )[0]

    karolar = _karo_koordinatlari_uret(w, h, tile_boyutu, overlap)
    karo_gorselleri = [img[y0:y1, x0:x1] for (x0, y0, x1, y1) in karolar]
    karo_imgsz = _32_katina_yuvarla(tile_boyutu, min_v=128, max_v=2048)

    havuz: List[Dict[str, Any]] = []
    max_karo_batch = 8 if "cuda" in str(device) else 4

    for b_bas in range(0, len(karo_gorselleri), max_karo_batch):
        alt_imgs = karo_gorselleri[b_bas : b_bas + max_karo_batch]
        alt_koord = karolar[b_bas : b_bas + max_karo_batch]
        karo_tahminler = tekli_model_batch_cikarim(
            model, alt_imgs, karo_imgsz, conf, device, half, sinif_haritasi
        )
        for (x0, y0, _x1, _y1), t_list in zip(alt_koord, karo_tahminler):
            for t in t_list:
                bx1, by1, bx2, by2 = t["xyxy"]
                havuz.append({
                    "xyxy": [bx1 + x0, by1 + y0, bx2 + x0, by2 + y0],
                    "conf": t["conf"],
                    "cls": t["cls"],
                    "name": t["name"],
                })

    if tam_kare_dahil:
        tam_tahmin = tekli_model_batch_cikarim(
            model, [img], imgsz_tam, conf, device, half, sinif_haritasi
        )[0]
        havuz.extend(tam_tahmin)

    return _wbf_kutu_birlestir(havuz, iou_esigi=0.45)


def tta_yatay_flip_cikarim(
    model: Any,
    imgs: List[np.ndarray],
    imgsz: int,
    conf: float,
    device: str,
    half: bool,
    sinif_haritasi: Dict[int, str],
    sahi_ayar: Optional[Dict[str, Any]] = None,
) -> List[List[Dict[str, Any]]]:
    """Yatay aynalama (Horizontal Flip) Test-Time Augmentation ile sahte alarmları filtreler."""
    if not imgs:
        return []

    def _calistir(kareler: List[np.ndarray]) -> List[List[Dict[str, Any]]]:
        if sahi_ayar and sahi_ayar.get("aktif"):
            tile = int(sahi_ayar.get("tile", 640))
            ov = float(sahi_ayar.get("overlap", 0.20))
            return [
                tek_goruntu_sahi_cikarim(
                    model, im, imgsz, conf, device, half, sinif_haritasi,
                    tile_boyutu=tile, overlap=ov, tam_kare_dahil=True,
                )
                for im in kareler
            ]
        return tekli_model_batch_cikarim(
            model, kareler, imgsz, conf, device, half, sinif_haritasi
        )

    norm_sonuclar = _calistir(imgs)
    flip_imgs = [cv2.flip(im, 1) for im in imgs]
    flip_sonuclar_ham = _calistir(flip_imgs)

    birlesik_cikti: List[List[Dict[str, Any]]] = []
    for im, norm_kutular, flip_kutular in zip(imgs, norm_sonuclar, flip_sonuclar_ham):
        w = float(im.shape[1])
        ters_flip: List[Dict[str, Any]] = []
        for fk in flip_kutular:
            x1, y1, x2, y2 = fk["xyxy"]
            nx1 = max(0.0, w - x2)
            nx2 = min(w, w - x1)
            ters_flip.append({
                "xyxy": [nx1, y1, nx2, y2],
                "conf": float(fk["conf"]),
                "cls": int(fk["cls"]),
                "name": fk["name"],
            })

        flip_eslesti = [False] * len(ters_flip)
        kare_kutular: List[Dict[str, Any]] = []

        for nk in norm_kutular:
            en_iyi_iou = 0.0
            en_iyi_idx = -1
            for j, fk in enumerate(ters_flip):
                if flip_eslesti[j] or int(fk["cls"]) != int(nk["cls"]):
                    continue
                iou = iou_hesapla(nk["xyxy"], fk["xyxy"])
                if iou > en_iyi_iou:
                    en_iyi_iou = iou
                    en_iyi_idx = j

            if en_iyi_idx >= 0 and en_iyi_iou >= 0.45:
                fk = ters_flip[en_iyi_idx]
                flip_eslesti[en_iyi_idx] = True
                w_n = float(nk["conf"])
                w_f = float(fk["conf"])
                payda = max(1e-6, w_n + w_f)
                kare_kutular.append({
                    "xyxy": [
                        (nk["xyxy"][0] * w_n + fk["xyxy"][0] * w_f) / payda,
                        (nk["xyxy"][1] * w_n + fk["xyxy"][1] * w_f) / payda,
                        (nk["xyxy"][2] * w_n + fk["xyxy"][2] * w_f) / payda,
                        (nk["xyxy"][3] * w_n + fk["xyxy"][3] * w_f) / payda,
                    ],
                    "conf": float((w_n + w_f) / 2.0),
                    "cls": int(nk["cls"]),
                    "name": nk["name"],
                    "tta_teyit": True,
                })
            else:
                kare_kutular.append({
                    "xyxy": list(nk["xyxy"]),
                    "conf": float(nk["conf"]) * 0.85,
                    "cls": int(nk["cls"]),
                    "name": nk["name"],
                    "tta_teyit": False,
                })

        # Yalnızca flip görünümde çıkan güçlü adayları da uncorroborated (tta_teyit=False) olarak ekle
        for j, fk in enumerate(ters_flip):
            if not flip_eslesti[j] and float(fk["conf"]) >= conf:
                kare_kutular.append({
                    "xyxy": list(fk["xyxy"]),
                    "conf": float(fk["conf"]) * 0.85,
                    "cls": int(fk["cls"]),
                    "name": fk["name"],
                    "tta_teyit": False,
                })

        birlesik_cikti.append(kare_kutular)

    return birlesik_cikti


def sam_kutu_sikilastir(
    sam_model: Any,
    img: np.ndarray,
    tespitler: List[Dict[str, Any]],
    device: str = "cpu",
) -> List[Dict[str, Any]]:
    """Opsiyonel SAM / FastSAM modeliyle YOLO kutularını nesnenin piksel sınırlarına sıkılaştırır."""
    if sam_model is None or img is None or not tespitler:
        return tespitler

    bboxes = [t["xyxy"] for t in tespitler if "xyxy" in t]
    if not bboxes:
        return tespitler

    try:
        import torch
        with torch.inference_mode():
            res = sam_model(img, bboxes=bboxes, device=device, verbose=False)
        if not res or getattr(res[0], "masks", None) is None or res[0].masks is None:
            return tespitler

        masks_xy = getattr(res[0].masks, "xy", None)
        if not masks_xy or len(masks_xy) != len(tespitler):
            return tespitler

        h, w = img.shape[:2]
        guncel: List[Dict[str, Any]] = []
        for t, poly in zip(tespitler, masks_xy):
            kopya = dict(t)
            try:
                if poly is not None and len(poly) >= 3:
                    pts = np.asarray(poly, dtype=float)
                    nx1 = max(0.0, float(np.min(pts[:, 0])))
                    ny1 = max(0.0, float(np.min(pts[:, 1])))
                    nx2 = min(float(w), float(np.max(pts[:, 0])))
                    ny2 = min(float(h), float(np.max(pts[:, 1])))
                    eski = t["xyxy"]
                    eski_alan = max(1.0, (eski[2] - eski[0]) * (eski[3] - eski[1]))
                    yeni_alan = max(0.0, (nx2 - nx1) * (ny2 - ny1))
                    iou = iou_hesapla(eski, [nx1, ny1, nx2, ny2])
                    # Arka plana taşma koruması: IoU >= 0.35 ve alan oranı 0.3..1.5 arası
                    if iou >= 0.35 and 0.30 * eski_alan <= yeni_alan <= 1.50 * eski_alan:
                        kopya["xyxy"] = [nx1, ny1, nx2, ny2]
                        kopya["sam_sikilasti"] = True
            except Exception:
                pass
            guncel.append(kopya)
        return guncel
    except Exception:
        return tespitler


def hizli_phash_vektor(img: Optional[np.ndarray]) -> Optional[np.ndarray]:
    """Bellekte açık BGR numpy görüntüsünden <1ms içinde 128-bit yapı+renk pHash üretir."""
    if img is None or not isinstance(img, np.ndarray) or img.size == 0:
        return None
    try:
        h, w = img.shape[:2]
        kirp_y, kirp_x = int(h * 0.08), int(w * 0.08)
        roi = img[kirp_y : h - kirp_y, kirp_x : w - kirp_x] if (h > 30 and w > 30) else img

        gri = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        gri_k = cv2.resize(gri, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
        katsayi = dct(dct(gri_k, axis=0, norm="ortho"), axis=1, norm="ortho")
        dct_8 = katsayi[:8, :8].flatten()
        ort_dct = np.mean(dct_8[1:]) if len(dct_8) > 1 else np.mean(dct_8)
        yapi_bits = dct_8 > ort_dct  # 64 bit

        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        hue_k = cv2.resize(hsv[:, :, 0], (8, 8), interpolation=cv2.INTER_AREA).flatten().astype(np.float32)
        hue_bits = hue_k > np.mean(hue_k)  # 64 bit
        return np.concatenate((yapi_bits, hue_bits)).astype(np.bool_)
    except Exception:
        return None


def phash_benzerlik(h1: Optional[np.ndarray], h2: Optional[np.ndarray]) -> float:
    """İki pHash bit vektörü arasındaki benzerlik oranını [0.0, 1.0] döner."""
    if h1 is None or h2 is None or len(h1) != len(h2):
        return 0.0
    eslesme = np.count_nonzero(h1 == h2)
    return float(eslesme / max(1, len(h1)))


def tespit_farkindali_tekrar_mi(
    h_yeni: Optional[np.ndarray],
    h_eski: Optional[np.ndarray],
    kutular_yeni: List[Dict[str, Any]],
    kutular_eski: List[Dict[str, Any]],
    esik: float = 0.88,
) -> bool:
    """Arka plan ve nesne konumu belirgin biçimde değişmedikçe kareyi tekrar sayıp eler.
    Modelin ezberlemesini (overfitting) önlemek için katı eşikler uygulanır.
    """
    if h_yeni is None or h_eski is None:
        return False
    if phash_benzerlik(h_yeni, h_eski) < esik:
        return False

    # Kutu sayıları farklıysa sahneye yeni hedef girdi/çıktı -> tekrar değil
    if len(kutular_yeni) != len(kutular_eski):
        return False

    if len(kutular_yeni) == 0:
        return True

    # Kutular belirgin hareket etmemişse (IoU >= 0.65) statik/kopya say
    eski_kullanildi = [False] * len(kutular_eski)
    for ky in kutular_yeni:
        eslesti = False
        for j, ke in enumerate(kutular_eski):
            if eski_kullanildi[j]:
                continue
            if iou_hesapla(ky["xyxy"], ke["xyxy"]) >= 0.65:
                eski_kullanildi[j] = True
                eslesti = True
                break
        if not eslesti:
            return False
    return True


def _xyxy_to_cxcywh(xyxy: List[float]) -> Tuple[float, float, float, float]:
    x1, y1, x2, y2 = xyxy
    w = max(1.0, float(x2) - float(x1))
    h = max(1.0, float(y2) - float(y1))
    return float(x1) + w / 2.0, float(y1) + h / 2.0, w, h


def _cxcywh_to_xyxy(
    cx: float, cy: float, w: float, h: float, img_w: int, img_h: int
) -> List[float]:
    w = max(4.0, float(w))
    h = max(4.0, float(h))
    x1 = max(0.0, min(float(img_w), cx - w / 2.0))
    y1 = max(0.0, min(float(img_h), cy - h / 2.0))
    x2 = max(0.0, min(float(img_w), cx + w / 2.0))
    y2 = max(0.0, min(float(img_h), cy + h / 2.0))
    return [x1, y1, x2, y2]


class _KalmanNesneIzi:
    """Tek bir uçan nesne için sabit hızlı 2D Kalman izi."""

    def __init__(self, track_id: int, kare_idx: int, kutu: Dict[str, Any]):
        self.id = track_id
        cx, cy, w, h = _xyxy_to_cxcywh(kutu["xyxy"])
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

        self.cls = int(kutu.get("cls", 0))
        self.name = str(kutu.get("name", self.cls))
        self.gozlemler: Dict[int, Dict[str, Any]] = {kare_idx: kutu}
        self.son_kare_idx = kare_idx
        self.kayip_sayisi = 0

    def tahmin_et(self) -> Tuple[float, float, float, float]:
        self.x = self.F @ self.x
        self.P = self.F @ self.P @ self.F.T + self.Q
        self.x[2] = max(4.0, self.x[2])
        self.x[3] = max(4.0, self.x[3])
        return float(self.x[0]), float(self.x[1]), float(self.x[2]), float(self.x[3])

    def tahmini_xyxy(self, img_w: int, img_h: int) -> List[float]:
        return _cxcywh_to_xyxy(self.x[0], self.x[1], self.x[2], self.x[3], img_w, img_h)

    def guncelle(self, kare_idx: int, kutu: Dict[str, Any]) -> None:
        cx, cy, w, h = _xyxy_to_cxcywh(kutu["xyxy"])
        z = np.array([cx, cy, w, h], dtype=float)
        y = z - self.H @ self.x
        S = self.H @ self.P @ self.H.T + self.R
        K = self.P @ self.H.T @ np.linalg.inv(S)
        self.x = self.x + K @ y
        self.P = (np.eye(6) - K @ self.H) @ self.P
        self.gozlemler[kare_idx] = kutu
        self.son_kare_idx = kare_idx
        self.kayip_sayisi = 0


class ZamansalYorungeAnalizcisi:
    """Ardışık video kareleri üzerinde çift yönlü Kalman + IoU yörünge analizi yapar:
    1) Her tespite kalıcı yörünge kimliği (yorunge_id) atar.
    2) Sekans boyunca yalnızca 1 karede görünüp kaybolan tespitleri 'hayalet_tespit' işaretler.
    3) İki gözlem arasında 1..max_kopma_kare boyunca kaybolan hedefler için ara kare kutu
       interpolasyonu üretir ('yorunge_kopmasi=True').
    4) Pro Editör'ün Onion-Skinning özelliği için t-1 ve t+1 kutu özetlerini ekler.
    """

    def __init__(self, max_kopma_kare: int = 3, min_esik: float = 0.15):
        self.max_kopma_kare = max(1, int(max_kopma_kare))
        self.min_esik = float(min_esik)

    def sekansi_zenginlestir(self, sekans_sonuclari: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        n = len(sekans_sonuclari)
        if n == 0:
            return sekans_sonuclari

        izler: List[_KalmanNesneIzi] = []
        aktif_izler: List[_KalmanNesneIzi] = []
        sonraki_tid = 1

        # 1. Tüm kareleri zaman sırasıyla Kalman takipçisinden geçir
        for t_idx, kayit in enumerate(sekans_sonuclari):
            img_w = int(kayit.get("img_w", 1920))
            img_h = int(kayit.get("img_h", 1080))
            kutular = [k for k in kayit.get("kutular", []) if float(k.get("conf", 0.0)) >= self.min_esik]

            # Aktif izler için bir adım öngörü
            for iz in aktif_izler:
                iz.tahmin_et()

            iz_eslesti = set()
            kutu_eslesti = set()
            aday_eslesmeler: List[Tuple[float, int, int]] = []

            for k_i, k in enumerate(kutular):
                kx, ky, kw, kh = _xyxy_to_cxcywh(k["xyxy"])
                for iz_i, iz in enumerate(aktif_izler):
                    if int(k.get("cls", 0)) != iz.cls:
                        continue
                    pred_xyxy = iz.tahmini_xyxy(img_w, img_h)
                    iou = iou_hesapla(k["xyxy"], pred_xyxy)
                    px, py, pw, ph = _xyxy_to_cxcywh(pred_xyxy)
                    dist = math.hypot(kx - px, ky - py)
                    max_mesafe = max(45.0, 2.5 * max(kw, kh, pw, ph))

                    if iou >= 0.15 or dist <= max_mesafe:
                        skor = (iou * 2.0) + max(0.0, 1.0 - (dist / max_mesafe))
                        aday_eslesmeler.append((skor, k_i, iz_i))

            aday_eslesmeler.sort(key=lambda x: x[0], reverse=True)
            for _skor, k_i, iz_i in aday_eslesmeler:
                if k_i in kutu_eslesti or iz_i in iz_eslesti:
                    continue
                kutu_eslesti.add(k_i)
                iz_eslesti.add(iz_i)
                iz = aktif_izler[iz_i]
                kutular[k_i]["yorunge_id"] = iz.id
                iz.guncelle(t_idx, kutular[k_i])

            # Eşleşmeyen izlerin kayıp sayacını artır
            yeni_aktif: List[_KalmanNesneIzi] = []
            for iz_i, iz in enumerate(aktif_izler):
                if iz_i not in iz_eslesti:
                    iz.kayip_sayisi += 1
                if iz.kayip_sayisi <= (self.max_kopma_kare + 2):
                    yeni_aktif.append(iz)
            aktif_izler = yeni_aktif

            # Eşleşmeyen kutular yeni iz başlatır
            for k_i, k in enumerate(kutular):
                if k_i not in kutu_eslesti:
                    k["yorunge_id"] = sonraki_tid
                    yeni_iz = _KalmanNesneIzi(sonraki_tid, t_idx, k)
                    sonraki_tid += 1
                    izler.append(yeni_iz)
                    aktif_izler.append(yeni_iz)

        # 2. Tek kare hayalet (Flicker) etiketle & Kayıp kare interpolasyonu ekle
        hayalet_tidler = {iz.id for iz in izler if len(iz.gozlemler) == 1} if n >= 3 else set()

        for kayit in sekans_sonuclari:
            kayit["yorunge_kopmasi"] = False
            for k in kayit.get("kutular", []):
                tid = k.get("yorunge_id")
                k["hayalet_tespit"] = bool(tid in hayalet_tidler)
                k["yorunge_gozlem_sayisi"] = next(
                    (len(iz.gozlemler) for iz in izler if iz.id == tid), 1
                ) if tid is not None else 1

        for iz in izler:
            kare_indeksleri = sorted(iz.gozlemler.keys())
            if len(kare_indeksleri) < 2:
                continue
            for idx in range(len(kare_indeksleri) - 1):
                t_a = kare_indeksleri[idx]
                t_b = kare_indeksleri[idx + 1]
                bosluk = t_b - t_a - 1
                if 1 <= bosluk <= self.max_kopma_kare:
                    k_a = iz.gozlemler[t_a]
                    k_b = iz.gozlemler[t_b]
                    box_a = k_a["xyxy"]
                    box_b = k_b["xyxy"]
                    conf_ort = 0.5 * (float(k_a.get("conf", 0.5)) + float(k_b.get("conf", 0.5)))

                    for t_ara in range(t_a + 1, t_b):
                        alpha = (t_ara - t_a) / float(t_b - t_a)
                        img_w = int(sekans_sonuclari[t_ara].get("img_w", 1920))
                        img_h = int(sekans_sonuclari[t_ara].get("img_h", 1080))
                        interp_box = [
                            max(0.0, min(float(img_w), box_a[0] + alpha * (box_b[0] - box_a[0]))),
                            max(0.0, min(float(img_h), box_a[1] + alpha * (box_b[1] - box_a[1]))),
                            max(0.0, min(float(img_w), box_a[2] + alpha * (box_b[2] - box_a[2]))),
                            max(0.0, min(float(img_h), box_a[3] + alpha * (box_b[3] - box_a[3]))),
                        ]
                        mevcut_kutular = sekans_sonuclari[t_ara].setdefault("kutular", [])
                        # Eğer o karede aynı konumda zaten bir tespit varsa ekleme
                        cakisma = any(
                            iou_hesapla(mk["xyxy"], interp_box) >= 0.35
                            for mk in mevcut_kutular
                        )
                        if not cakisma:
                            mevcut_kutular.append({
                                "xyxy": interp_box,
                                "conf": float(max(self.min_esik, conf_ort)),
                                "cls": iz.cls,
                                "name": iz.name,
                                "yorunge_id": iz.id,
                                "interpolasyon": True,
                                "hayalet_tespit": False,
                                "kaynak": "yorunge_interpolasyon",
                                "yorunge_gozlem_sayisi": len(kare_indeksleri),
                            })
                            sekans_sonuclari[t_ara]["yorunge_kopmasi"] = True

        # 3. Onion-Skinning için t-1 ve t+1 kutu özetlerini ekle
        for t_idx in range(n):
            onc = (
                [
                    {"xyxy": list(k["xyxy"]), "cls": int(k.get("cls", 0))}
                    for k in sekans_sonuclari[t_idx - 1].get("kutular", [])
                ]
                if t_idx > 0
                else []
            )
            son = (
                [
                    {"xyxy": list(k["xyxy"]), "cls": int(k.get("cls", 0))}
                    for k in sekans_sonuclari[t_idx + 1].get("kutular", [])
                ]
                if t_idx + 1 < n
                else []
            )
            sekans_sonuclari[t_idx]["onceki_kutular"] = onc
            sekans_sonuclari[t_idx]["sonraki_kutular"] = son

        return sekans_sonuclari
