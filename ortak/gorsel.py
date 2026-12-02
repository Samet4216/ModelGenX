"""OpenCV için Unicode uyumlu görsel okuma ve yazma yardımcıları."""

import os

import cv2
import numpy as np


def guvenli_resim_oku(path):
    """Türkçe karakter içeren yollardan OpenCV görseli okur."""
    try:
        veri = np.fromfile(path, dtype=np.uint8)
        return cv2.imdecode(veri, cv2.IMREAD_COLOR)
    except Exception: return None


def guvenli_resim_yaz(path, img):
    """OpenCV görselini Türkçe karakter içeren bir yola kaydeder."""
    try:
        uzanti = os.path.splitext(path)[1] or ".jpg"
        basarili, tampon = cv2.imencode(uzanti, img)
        if basarili:
            tampon.tofile(path)
            return True
    except Exception: pass
    return False


def resim_kodla_kaydet(resim, dosya_yolu, genislik=None, yukseklik=None):
    """Görseli isteğe bağlı boyutlandırıp yüzde 90 kaliteli JPEG olarak kaydeder."""
    if (
        genislik is not None
        and yukseklik is not None
        and genislik > 0
        and yukseklik > 0
    ):
        try:
            resim = cv2.resize(
                resim,
                (genislik, yukseklik),
                interpolation=cv2.INTER_LINEAR,)
        except Exception: pass

    basarili, kodlanmis = cv2.imencode(
        ".jpg",
        resim,
        [int(cv2.IMWRITE_JPEG_QUALITY), 90],)
    if not basarili: return False
    try:
        kodlanmis.tofile(dosya_yolu)
        return True
    except Exception: return False
