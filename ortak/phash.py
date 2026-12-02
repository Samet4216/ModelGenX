"""Algısal görsel hash'i ve küme birleştirme yardımcıları."""

import cv2
import numpy as np
from scipy.fftpack import dct


def _dct_hash(kanal, boyut, blok):
    """Bir görüntü kanalı için OpenCV hızlandırmalı DCT tabanlı bit dizisini üretir."""
    kanal = cv2.resize(kanal, (boyut, boyut), interpolation=cv2.INTER_AREA)
    kanal = kanal.astype(np.float32)
    katsayilar = cv2.dct(kanal)
    secilen = katsayilar[:blok, :blok].flatten()
    return secilen > np.mean(secilen[1:])


def phash_hesapla(img_path):
    """Yapı, renk tonu ve doygunluğu birleştiren pHash değerini hesaplar."""
    try:
        with open(img_path, "rb") as dosya: veri = np.frombuffer(dosya.read(), np.uint8)
        resim = cv2.imdecode(veri, cv2.IMREAD_COLOR)
        if resim is None: return None

        yukseklik, genislik, _ = resim.shape
        kirp_y = int(yukseklik * 0.10)
        kirp_x = int(genislik * 0.10)
        if yukseklik > 20 and genislik > 20: resim = resim[kirp_y:yukseklik - kirp_y, kirp_x:genislik - kirp_x]

        resim = cv2.GaussianBlur(resim, (5, 5), 0)
        gri = cv2.cvtColor(resim, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(resim, cv2.COLOR_BGR2HSV)

        yapi_hash = _dct_hash(gri, 128, 24)
        renk_hash = _dct_hash(hsv[:, :, 0], 64, 16)
        doygunluk_hash = _dct_hash(hsv[:, :, 1], 64, 16)
        return np.concatenate((yapi_hash, renk_hash, doygunluk_hash))
    except Exception: return None


class KumeBirlestirici:
    """Yol sıkıştırmalı disjoint-set/union-find veri yapısı."""

    def __init__(self, eleman_sayisi): self.parent = list(range(eleman_sayisi))

    def bul(self, eleman):
        while self.parent[eleman] != eleman:
            self.parent[eleman] = self.parent[self.parent[eleman]]
            eleman = self.parent[eleman]
        return eleman

    def birlestir(self, birinci, ikinci):
        birinci_kok = self.bul(birinci)
        ikinci_kok = self.bul(ikinci)
        if birinci_kok != ikinci_kok: self.parent[ikinci_kok] = birinci_kok

    # Onceki modullerde kullanilan Ingilizce adlari da gecis boyunca korur.
    find = bul
    union = birlestir
