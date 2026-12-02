"""İki YOLO modelinin klasör görüntülerindeki tahminlerini karşılaştırır."""

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
from ortak.dosya import dosya_listesi_al
from ortak.gorsel import guvenli_resim_oku
from ortak.log import gunluk_yaz


class FrameKarsilastirici:
    """Karşılaştırma görüntülerini sınırlı ileri/geri önbellekle hazırlar."""
    def __init__(self, resimler, model1, model2, guven_esigi,
                 m1_adi="Model 1", m2_adi="Model 2"):
        self.resimler = list(resimler)
        self.model1, self.model2 = model1, model2
        self.guven_esigi = guven_esigi
        self.m1_adi, self.m2_adi = m1_adi, m2_adi
        self.gelecekler = {}
        self.yurutucu = ThreadPoolExecutor(max_workers=3)
        self.cikarim_kilidi = threading.Lock()
        self.on_yukle(0)

    @staticmethod
    def _kutulari_ciz(resim, sonuc, renk, baslik):
        gorunum = resim.copy()
        for kutu in sonuc.boxes:
            x1, y1, x2, y2 = map(int, kutu.xyxy[0])
            cv2.rectangle(gorunum, (x1, y1), (x2, y2), renk, 2)
            cv2.putText(gorunum, f"{float(kutu.conf.item()):.2f}",
                        (x1, max(y1 - 10, 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, renk, 2)
        cv2.putText(gorunum, baslik, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, renk, 3)
        return gorunum

    def _isci(self, indeks):
        resim = guvenli_resim_oku(self.resimler[indeks])
        if resim is None: return None, None
        with self.cikarim_kilidi:
            sonuc1 = self.model1(resim, verbose=False, conf=self.guven_esigi)[0]
            sonuc2 = self.model2(resim, verbose=False, conf=self.guven_esigi)[0]
        # Sol: Model 1 kutuları (Mor: BGR (240, 70, 160))
        # Sağ: Model 2 kutuları (Kapalı mora yakın pembe: BGR (160, 40, 210))
        sol = self._kutulari_ciz(resim, sonuc1, (240, 70, 160), self.m1_adi)
        sag = self._kutulari_ciz(resim, sonuc2, (160, 40, 210), self.m2_adi)
        bosluk = np.zeros((sol.shape[0], 15, 3), dtype=np.uint8)
        birlesik = cv2.hconcat([sol, bosluk, sag])
        yukseklik, genislik = birlesik.shape[:2]
        oran = min(1600 / genislik, 800 / yukseklik, 1)
        if oran < 1:
            birlesik = cv2.resize(
                birlesik, (int(genislik * oran), int(yukseklik * oran)),
                interpolation=cv2.INTER_AREA,)
        cv2.putText(
            birlesik,
            f"{indeks + 1}/{len(self.resimler)} | A: Geri | D: Ileri | Q: Cikis",
            (10, birlesik.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX,
            0.7, (0, 255, 255), 2,)
        return birlesik, resim

    def on_yukle(self, indeks):
        tutulacaklar = set(range(max(0, indeks - 2), min(len(self.resimler), indeks + 11)))
        for sira, gelecek in list(self.gelecekler.items()):
            if sira not in tutulacaklar:
                gelecek.cancel()
                del self.gelecekler[sira]
        for sira in tutulacaklar:
            if sira not in self.gelecekler: self.gelecekler[sira] = self.yurutucu.submit(self._isci, sira)

    def getir(self, indeks):
        if indeks not in self.gelecekler: self.gelecekler[indeks] = self.yurutucu.submit(self._isci, indeks)
        return self.gelecekler[indeks].result()

    def durdur(self):
        for gelecek in self.gelecekler.values(): gelecek.cancel()
        self.yurutucu.shutdown(wait=False, cancel_futures=True)


def frame_modellerini_karsilastir(model1_yolu, model2_yolu, resim_klasoru,
                                  guven_esigi=0.25, parent=None,
                                  m1_adi=None, m2_adi=None):
    from ultralytics import YOLO
    gunluk_yaz(parent, "[BİLGİ] Modeller yükleniyor...")
    model1, model2 = YOLO(model1_yolu), YOLO(model2_yolu)
    resimler = [str(Path(resim_klasoru) / ad) for ad in dosya_listesi_al(resim_klasoru)]
    if not resimler: raise ValueError("Seçilen klasörde desteklenen resim bulunamadı.")
    
    ad1 = m1_adi or Path(model1_yolu).stem
    ad2 = m2_adi or Path(model2_yolu).stem

    karsilastirici = FrameKarsilastirici(
        resimler, model1, model2, guven_esigi,
        ad1, ad2,)
    indeks = 0
    try:
        cv2.namedWindow("Model Karsilastir (Frame)", cv2.WINDOW_AUTOSIZE)
        while 0 <= indeks < len(resimler):
            try:
                gorunum, ham = karsilastirici.getir(indeks)
                if gorunum is None:
                    gunluk_yaz(parent, f"[UYARI] Resim okunamadı: {resimler[indeks]}")
                    indeks += 1
                    continue
                cv2.imshow("Model Karsilastir (Frame)", gorunum)
                tus = cv2.waitKey(0) & 0xFF
                if tus in (ord("q"), ord("Q")): break
                if tus in (ord("a"), ord("A")) and indeks > 0: indeks -= 1
                elif tus in (ord("d"), ord("D")) and indeks < len(resimler) - 1: indeks += 1
                karsilastirici.on_yukle(indeks)
            except Exception as hata:
                gunluk_yaz(parent, f"[UYARI] {indeks + 1}. görüntü işlenemedi: {hata}")
                indeks += 1
                if indeks < len(resimler): karsilastirici.on_yukle(indeks)
    finally:
        karsilastirici.durdur()
        cv2.destroyAllWindows()
    gunluk_yaz(parent, "[OK] Frame karşılaştırması tamamlandı.")
    return len(resimler)
