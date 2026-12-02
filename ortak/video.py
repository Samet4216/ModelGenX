"""Video dosyası yardımcı fonksiyonları."""

import os
import subprocess

import cv2


def sureyi_saniyeye_cevir(deger):
    """``SS``, ``DD:SS`` veya ``SS:DD:SS`` biçimini saniyeye çevirir."""
    parcalar = deger.strip().split(":")
    if len(parcalar) == 1: return float(parcalar[0])
    if len(parcalar) == 2:
        dakika, saniye = parcalar
        return float(dakika) * 60 + float(saniye)
    if len(parcalar) == 3:
        saat, dakika, saniye = parcalar
        return float(saat) * 3600 + float(dakika) * 60 + float(saniye)
    raise ValueError


def video_bilgisi(video_yolu):
    """Videonun süresini önce OpenCV, sonra ffprobe ile saniye olarak bulur."""
    if not os.path.isfile(video_yolu): return 0.0

    try:
        video = cv2.VideoCapture(video_yolu)
        fps = video.get(cv2.CAP_PROP_FPS) or 0
        kare_sayisi = video.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        video.release()
        if fps > 0 and kare_sayisi > 0: return kare_sayisi / fps
    except Exception: pass

    try:
        sonuc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                video_yolu,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=5,
            creationflags=0x08000000,)
        if sonuc.returncode == 0 and sonuc.stdout.strip(): return float(sonuc.stdout.strip())
    except Exception: pass
    return 0.0
