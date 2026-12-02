"""Video indirme, hata aciklama ve yerel gecmis islemleri."""

import json
import os
import socket
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from urllib.error import URLError

GECMIS_YOLU = Path(__file__).resolve().parent.parent / "indirme_gecmisi.json"
ANA_FORMAT = (
    "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
    "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best")
YEDEK_FORMAT = "best[protocol^=m3u8]/best[ext=mp4]/best"
_gecmis_kilidi = threading.Lock()


def guncelleme_komutu(python_yolu=None, sanal_ortam=None):
    python_yolu = python_yolu or sys.executable
    if sanal_ortam is None: sanal_ortam = sys.prefix != sys.base_prefix
    komut = [python_yolu, "-m", "pip", "install", "--upgrade"]
    if not sanal_ortam: komut.append("--user")
    return komut + ["yt-dlp[default]"]


def indiriciyi_guncelle():
    bayraklar = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        sonuc = subprocess.run(
            guncelleme_komutu(), capture_output=True, text=True, timeout=300,
            creationflags=bayraklar, check=False,)
    except (OSError, subprocess.TimeoutExpired): return False
    return sonuc.returncode == 0


def indirme_hatasini_acikla(hata):
    """İndirme hatasını kullanıcıya anlaşılır bir biçimde açıklar."""
    parcalar = []
    mevcut = hata
    for _ in range(3):
        if mevcut is None: break
        metin = " ".join(str(mevcut).split())
        if metin and metin not in parcalar: parcalar.append(metin)
        mevcut = mevcut.__cause__ or mevcut.__context__
    ayrinti = " | ".join(parcalar)[:350] or "Ayrıntı alınamadı"
    arama = ayrinti.lower()
    if "http error 403" in arama or "403 forbidden" in arama: return "HTTP 403: Erişim reddedildi. 'İndiriciyi Güncelle' butonunu kullanıp tekrar deneyin."
    if "http error 416" in arama: return "HTTP 416: Yarım kalan .part dosyalarını silip tekrar deneyin."
    if "http error 429" in arama: return "HTTP 429: Sunucu geçici olarak engelledi; biraz bekleyip tekrar deneyin."
    if "ffmpeg" in arama or "ffprobe" in arama: return "Video birleştirme aracı (FFmpeg) hatası. FFmpeg kurulumunu kontrol edin."
    if "requested format is not available" in arama or "format is not available" in arama: return "İstenen indirme biçimi veya kalite bu videoda bulunamadı."
    if isinstance(hata, (TimeoutError, socket.gaierror, ConnectionError, URLError)) or any(
        belirti in arama for belirti in (
            "timed out", "timeout", "getaddrinfo failed", "name resolution",
            "temporary failure in name resolution", "network is unreachable",
            "connection refused", "connection reset", "connection aborted",
            "nodename nor servname", "dns error",)
    ):
        return f"İnternet/DNS bağlantısı kurulamadı. Ayrıntı: {ayrinti[:180]}"
    return f"Bilinmeyen Hata: {ayrinti[:150]}"


def kayit_ekle(url, baslik, klasor, durum, cozumunurluk=""):
    kayit = {
        "tarih": datetime.now().isoformat(timespec="seconds"), "url": url,
        "baslik": baslik, "klasor": str(klasor), "durum": durum,
        "cozumunurluk": cozumunurluk,
    }
    with _gecmis_kilidi:
        try:
            gecmis = json.loads(GECMIS_YOLU.read_text(encoding="utf-8")) if GECMIS_YOLU.exists() else []
            if not isinstance(gecmis, list): gecmis = []
            gecmis.append(kayit)
            GECMIS_YOLU.write_text(json.dumps(gecmis, ensure_ascii=False, indent=2), encoding="utf-8")
        except (OSError, ValueError, TypeError): pass


def http_403_mu(hata):
    gorulen = set()
    while hata is not None and id(hata) not in gorulen:
        gorulen.add(id(hata))
        if "403" in str(hata).lower(): return True
        hata = hata.__cause__ or hata.__context__
    return False


def video_indir(video_url, ayarlar, ydl_sinifi, bilgilendir=None):
    try:
        with ydl_sinifi(ayarlar) as ydl: return ydl.extract_info(video_url, download=True)
    except Exception as hata:
        if not http_403_mu(hata): raise
        if bilgilendir: bilgilendir("[WARN] HTTP 403; alternatif akis deneniyor.")
        yedek = {**ayarlar, "format": YEDEK_FORMAT, "retries": 2,
                 "fragment_retries": 2, "continuedl": False}
        with ydl_sinifi(yedek) as ydl: return ydl.extract_info(video_url, download=True)


class IndiriciGunlugu:
    def __init__(self, yaz): self.yaz, self._gosterilen = yaz, set()

    def debug(self, _mesaj): pass

    def warning(self, mesaj):
        metin = " ".join(str(mesaj).split())
        if any(soz in metin.lower() for soz in ("challenge", "runtime", "ejs", "format", "403")) and metin not in self._gosterilen:
            self._gosterilen.add(metin)
            self.yaz(f"[WARN] Indirici: {metin[:240]}")

    def error(self, _mesaj): pass
