"""Frame çekme ekranından bağımsız iş akışı koordinasyonu."""

from dataclasses import dataclass, field
from pathlib import Path

import cv2

from frame_islemleri.frame_cek_motor import frame_cek_islem, hazir_frameleri_isle
from frame_islemleri.frame_cek_sonuc import drive_aktarimi, klasorleri_ziple
from frame_islemleri.kisi_yonetimi import FolderManager
from frame_islemleri.split_plani import video_hedeflerini_planla
from ortak.log import gunluk_yaz
from ortak.sabitler import SPLIT_TRAIN


@dataclass
class FrameCekAyarlari:
    mod: str
    cikti_yolu: Path
    kisiler: list
    kisi_agirliklari: dict
    video_yollari: list = field(default_factory=list)
    hazir_frame_yollari: list = field(default_factory=list)
    video_splitleri: dict = field(default_factory=dict)
    hazir_split: int = SPLIT_TRAIN
    frame_araligi: int = 5
    width: int | None = None
    height: int | None = None
    bos_txt: bool = True
    zip_yap: bool = False


def videonun_beklenen_frame_sayisi(video_yolu, frame_araligi):
    yakalama = cv2.VideoCapture(str(video_yolu))
    toplam = int(yakalama.get(cv2.CAP_PROP_FRAME_COUNT)) if yakalama.isOpened() else 0
    yakalama.release()
    return max(1, toplam // frame_araligi)


def _motoru_calistir(parent, ayarlar, video_yolu, hedefler, ilerleme_cb=None):
    return frame_cek_islem(
        parent, video_yolu, ayarlar.frame_araligi,
        FolderManager(ayarlar.cikti_yolu, hedefler), ayarlar.width, ayarlar.height,
        ayarlar.bos_txt, ilerleme_cb=ilerleme_cb,)


def frame_cek_akisini_calistir(parent, ayarlar, ilerleme_cb=None):
    """Seçilen modlardan birini (video veya hazır frame) çalıştırıp ortak son işlemleri uygular."""
    toplam_kayit, basarili_kaynak, tum_hedefler = 0, 0, []
    if ayarlar.mod == "hazir":
        toplam = len(ayarlar.hazir_frame_yollari)
        planlar = [("Hazır Görseller", ayarlar.hazir_split, toplam)]
        _, hedefler = video_hedeflerini_planla(
            planlar, ayarlar.kisiler, ayarlar.kisi_agirliklari
        )[0]
        tum_hedefler.extend(hedefler)
        toplam_kayit = hazir_frameleri_isle(
            parent, ayarlar.hazir_frame_yollari,
            FolderManager(ayarlar.cikti_yolu, hedefler), ayarlar.width, ayarlar.height,
            ayarlar.bos_txt, ilerleme_cb=ilerleme_cb,)
        basarili_kaynak = int(toplam_kayit > 0)
    else:
        planlar = [
            (video, ayarlar.video_splitleri.get(video, SPLIT_TRAIN),
             videonun_beklenen_frame_sayisi(video, ayarlar.frame_araligi))
            for video in ayarlar.video_yollari
        ]
        for video, hedefler in video_hedeflerini_planla(
            planlar, ayarlar.kisiler, ayarlar.kisi_agirliklari
        ):
            tum_hedefler.extend(hedefler)
            kayit = _motoru_calistir(parent, ayarlar, video, hedefler, ilerleme_cb=ilerleme_cb)
            toplam_kayit += kayit
            basarili_kaynak += int(kayit > 0)

    gunluk_yaz(parent, f"[OK] {basarili_kaynak} kaynak işlendi; {toplam_kayit} frame kaydedildi.")
    if basarili_kaynak:
        if ayarlar.zip_yap:
            gunluk_yaz(parent, "[ZIP] Çıktı klasörleri sıkıştırılıyor...")
            klasorleri_ziple(ayarlar.cikti_yolu, tum_hedefler, lambda m: gunluk_yaz(parent, m))
        try:
            drive_aktarimi(
                ayarlar.cikti_yolu, log=lambda m: gunluk_yaz(parent, m))
        except Exception as hata: gunluk_yaz(parent, f"[UYARI] Drive aktarımı atlandı/başarısız: {hata}")
    return toplam_kayit, basarili_kaynak
