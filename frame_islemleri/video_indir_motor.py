"""YouTube video/playlist indirme, önizleme ve indirme koordinasyon motoru."""

import concurrent.futures
import queue
import time
import json
import shutil
import threading
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import urlparse

from ortak.indirme_servisi import (
    GECMIS_YOLU,
    IndiriciGunlugu,
    indirme_hatasini_acikla,
    kayit_ekle,
    video_indir,
)
from ortak.ortak_video_gecmisi import OrtakGecmisHatasi, youtube_video_id

COZUNURLUK_FORMATLARI = {
    "Orijinal": (
        "bestvideo[ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
        "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
    ),
    "1080p": (
        "bestvideo[height<=1080][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
        "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best[height<=1080]"
    ),
    "720p": (
        "bestvideo[height<=720][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
        "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best[height<=720]"
    ),
    "480p": (
        "bestvideo[height<=480][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
        "bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[height<=480][ext=mp4]/best[height<=480]"
    ),
    "Yalnızca Ses": "bestaudio[ext=m4a]/bestaudio/best",
}


def format_coz(format_secimi):
    """Standart veya ozel piksel cozunurluklerini (orn: 1440, 2160, 1920x1080) yt-dlp formatina cevirir."""
    if format_secimi in COZUNURLUK_FORMATLARI:
        return COZUNURLUK_FORMATLARI[format_secimi]
    import re
    # Genislik x Yukseklik format kontrolu (orn: 1920x1080)
    m_wh = re.search(r"(\d+)\s*[xX*]\s*(\d+)", str(format_secimi))
    if m_wh:
        w, h = m_wh.group(1), m_wh.group(2)
        return (
            f"bestvideo[width<={w}][height<={h}][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
            f"bestvideo[width<={w}][height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
            f"best[width<={w}][height<={h}][ext=mp4]/best[width<={w}][height<={h}]"
        )
    # Tekil yukseklik format kontrolu (orn: 1440, 1440p, 2160, 360)
    m_h = re.search(r"(\d+)", str(format_secimi))
    if m_h:
        h = m_h.group(1)
        return (
            f"bestvideo[height<={h}][ext=mp4][vcodec^=avc1]+bestaudio[ext=m4a]/"
            f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
            f"best[height<={h}][ext=mp4]/best[height<={h}]"
        )
    return COZUNURLUK_FORMATLARI["Orijinal"]


@dataclass(frozen=True)
class IndirmeSonucu:
    indirilenler: tuple
    atlananlar: tuple
    hatalilar: tuple
    senkron_hatalari: tuple


def youtube_url_dogrula(url):
    ayrilmis = urlparse((url or "").strip())
    return (
        ayrilmis.scheme in {"http", "https"}
        and (ayrilmis.hostname or "").lower()
        in {
            "www.youtube.com",
            "youtube.com",
            "m.youtube.com",
            "music.youtube.com",
            "youtu.be",
        }
    )


def cikis_yolunu_coz(klasor, varsayilan="Video"):
    if klasor and Path(klasor).expanduser().is_absolute():
        return Path(klasor).expanduser()
    return Path("Indirilenler") / (klasor or varsayilan)


def yerel_bekleyenleri_tamamla(ortak_gecmis, log_fn=None):
    """Yerelde basarili olup ortak listede pending kalan kayitlari tamamlar."""
    log_fn = log_fn or (lambda _mesaj: None)
    if not getattr(ortak_gecmis, "bagli", False):
        return 0
    try:
        yerel = (
            json.loads(GECMIS_YOLU.read_text(encoding="utf-8"))
            if GECMIS_YOLU.exists()
            else []
        )
    except (OSError, ValueError):
        yerel = []
    basarililar = {
        youtube_video_id(kayit.get("url")): kayit
        for kayit in yerel
        if isinstance(kayit, dict) and kayit.get("durum") == "basarili"
    }
    tamamlanan = 0
    try:
        bekleyenler = ortak_gecmis.bekleyen_kayitlarim()
    except Exception:
        return 0

    for bekleyen in bekleyenler:
        video_id = bekleyen["video_id"]
        kayit = basarililar.get(video_id)
        if not kayit:
            continue
        try:
            ortak_gecmis.basarili_kaydet(
                video_id,
                kayit.get("baslik") or "Video",
                kayit.get("cozumunurluk") or "",
            )
            tamamlanan += 1
            log_fn(f"[OK] Bekleyen ortak kayit tamamlandi: {video_id}")
        except Exception:
            pass
    return tamamlanan


def video_bilgisi_al(url, timeout=14):
    """Verilen YouTube URL'sinin başlık, süre, kanal ve kapak bilgilerini indirimsiz çeker."""
    import yt_dlp

    opts = {
        "extract_flat": "in_playlist",
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": timeout,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        if not info:
            return None

        is_playlist = "entries" in info or "list=" in url.lower()
        raw_entries = list(info.get("entries") or []) if is_playlist else []

        saniye = info.get("duration") or 0
        dakika = int(saniye // 60)
        kalan_sn = int(saniye % 60)
        sure_metni = f"{dakika}:{kalan_sn:02d}" if (saniye > 0 and not is_playlist) else ""

        parsed_entries = []
        if is_playlist:
            for idx, e in enumerate(raw_entries):
                if not e:
                    continue
                e_title = e.get("title") or f"Video #{idx+1}"
                e_sec = e.get("duration") or 0
                if e_sec:
                    e_min = int(e_sec // 60)
                    e_s = int(e_sec % 60)
                    e_dur = f"{e_min}:{e_s:02d}"
                else:
                    e_dur = "Bilinmiyor"
                e_id = e.get("id") or youtube_video_id(e.get("url") or "")
                e_url = f"https://www.youtube.com/watch?v={e_id}" if e_id else (e.get("url") or "")
                e_fs = e.get("filesize") or e.get("filesize_approx")
                if e_fs:
                    e_size = f"{e_fs / (1024 * 1024):.1f} MB"
                elif e_sec:
                    est_mb = (e_sec * 1.8 * 1024 * 1024 / 8) / (1024 * 1024)
                    e_size = f"~{est_mb:.1f} MB"
                else:
                    e_size = "Bilinmiyor"
                parsed_entries.append({
                    "index": idx + 1,
                    "id": e_id,
                    "title": e_title,
                    "duration": e_sec,
                    "duration_str": e_dur,
                    "filesize": e_fs,
                    "filesize_str": e_size,
                    "url": e_url,
                })

        return {
            "title": info.get("title") or "YouTube Videosu",
            "uploader": info.get("uploader") or info.get("channel") or "Bilinmeyen Kanal",
            "duration": saniye,
            "duration_str": sure_metni,
            "thumbnail": info.get("thumbnail") or "",
            "is_playlist": is_playlist,
            "count": len(parsed_entries) if is_playlist else 1,
            "id": info.get("id") or youtube_video_id(url),
            "entries": parsed_entries,
        }
    except Exception:
        return None


def playlist_videolarini_al(url, timeout=25):
    """Playlist içindeki tüm videoların başlık, süre, dosya boyutu ve linklerini çeker."""
    import yt_dlp
    opts = {
        "extract_flat": True,
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
        "socket_timeout": timeout,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
        raw_entries = list(info.get("entries") or [])
        res = []
        for idx, e in enumerate(raw_entries):
            if not e:
                continue
            e_title = e.get("title") or f"Video #{idx+1}"
            e_sec = e.get("duration") or 0
            if e_sec:
                e_min = int(e_sec // 60)
                e_s = int(e_sec % 60)
                e_dur = f"{e_min}:{e_s:02d}"
            else:
                e_dur = "Bilinmiyor"
            e_id = e.get("id") or youtube_video_id(e.get("url") or "")
            e_url = f"https://www.youtube.com/watch?v={e_id}" if e_id else (e.get("url") or "")
            e_fs = e.get("filesize") or e.get("filesize_approx")
            if e_fs:
                e_size = f"{e_fs / (1024 * 1024):.1f} MB"
            elif e_sec:
                est_mb = (e_sec * 1.8 * 1024 * 1024 / 8) / (1024 * 1024)
                e_size = f"~{est_mb:.1f} MB"
            else:
                e_size = "Bilinmiyor"
            res.append({
                "index": idx + 1,
                "id": e_id,
                "title": e_title,
                "duration": e_sec,
                "duration_str": e_dur,
                "filesize": e_fs,
                "filesize_str": e_size,
                "url": e_url,
            })
        return res
    except Exception:
        return []


class VideoIndirmeMotoru:
    def __init__(self, ortak_gecmis=None, log_fn=None, ydl_sinifi=None, ilerleme_fn=None, sayac_fn=None):
        self.ortak_gecmis = ortak_gecmis
        self.log = log_fn or (lambda _mesaj: None)
        self.ilerleme_fn = ilerleme_fn
        self.sayac_fn = sayac_fn
        if ydl_sinifi is None:
            import yt_dlp

            ydl_sinifi = yt_dlp.YoutubeDL
        self.ydl_sinifi = ydl_sinifi

    def _sayac_bildir(self, indirilenler, atlananlar, hatalilar):
        if self.sayac_fn:
            try:
                self.sayac_fn(len(indirilenler), len(atlananlar), len(hatalilar))
            except Exception:
                pass

    def _ortam_uyarilari(self):
        if not (shutil.which("deno") or shutil.which("node")):
            self.log(
                "[WARN] JavaScript calistiricisi bulunamadi; YouTube akislari eksik olabilir."
            )
        if find_spec("yt_dlp_ejs") is None:
            self.log("[WARN] yt-dlp EJS bileseni bulunamadi; indiriciyi guncelleyin.")

    def _tek_video(self, url, klasor, sonuc_listeleri, kilit, playlist_ctx=None, format_secimi="Orijinal", slot_id=0, zorla_indir=False):
        indirilenler, atlananlar, hatalilar, senkron_hatalari = sonuc_listeleri
        video_id = youtube_video_id(url)
        if not video_id:
            with kilit:
                hatalilar.append(url)
                self._sayac_bildir(indirilenler, atlananlar, hatalilar)
            self.log(f"[WARN] Video kimligi cozumlenemedi: {url}")
            return

        # Ortak bulut geçmişi kontrolü (Veritabanı bağlantısı zorunludur)
        if self.ortak_gecmis is not None:
            if not getattr(self.ortak_gecmis, "bagli", False):
                self.log(f"[HATA] Veritabanı bağlantısı yok; indirme iptal edildi: {video_id}")
                with kilit:
                    hatalilar.append(url)
                    self._sayac_bildir(indirilenler, atlananlar, hatalilar)
                return
            try:
                ayrildi, onceki = self.ortak_gecmis.indirmeyi_ayir(video_id, url)
                if not ayrildi and not zorla_indir:
                    with kilit:
                        atlananlar.append(url)
                        self._sayac_bildir(indirilenler, atlananlar, hatalilar)
                    durum = (
                        "daha once indirildi"
                        if onceki and onceki.get("status") == "success"
                        else "baska indirmede"
                    )
                    self.log(f"[INFO] Video atlandi ({durum}): {video_id}")
                    return
                elif not ayrildi and zorla_indir:
                    self.log(f"[INFO] Geçmişten yeniden indirme başlatıldı: {video_id}")
            except OrtakGecmisHatasi as hata:
                self.log(f"[HATA] Ortak geçmişe erişilemedi, indirme durduruldu: {hata}")
                with kilit:
                    hatalilar.append(url)
                    self._sayac_bildir(indirilenler, atlananlar, hatalilar)
                return

        cikis = cikis_yolunu_coz(klasor)
        cikis.mkdir(parents=True, exist_ok=True)
        bilgi = {}
        basladi = {"deger": False}
        max_oran = {"val": 0.0}
        son_bildirim = {"t": 0.0}

        def ilerleme(veri):
            bilgi.update(veri.get("info_dict") or {})
            baslik = bilgi.get("title") or Path(veri.get("filename", "Video")).stem
            if veri.get("status") == "downloading":
                if not basladi["deger"]:
                    basladi["deger"] = True
                    self.log(f"[INFO] [Thread {slot_id+1}] {baslik} indiriliyor...")
                if self.ilerleme_fn:
                    simdi = time.monotonic()
                    if simdi - son_bildirim["t"] < 0.12:
                        return
                    son_bildirim["t"] = simdi
                    total = (
                        veri.get("total_bytes")
                        or veri.get("total_bytes_estimate")
                        or 0
                    )
                    downloaded = veri.get("downloaded_bytes") or 0
                    speed = veri.get("speed") or 0
                    eta = veri.get("eta") or 0
                    if total > 0:
                        ham_oran = min(99.5, downloaded / total * 100.0)
                    elif veri.get("fragment_count"):
                        frag_i = veri.get("fragment_index") or 0
                        frag_n = max(1, veri.get("fragment_count") or 1)
                        ham_oran = min(99.5, frag_i / frag_n * 100.0)
                    else:
                        ham_oran = 0.0

                    # Monoton artış: ASLA geriye sıçramaz!
                    if ham_oran > max_oran["val"]:
                        max_oran["val"] = ham_oran
                    oran = max_oran["val"]

                    hiz_str = ""
                    if speed:
                        if speed > 1024 * 1024:
                            hiz_str = f"{speed / (1024 * 1024):.1f} MB/s"
                        elif speed > 1024:
                            hiz_str = f"{speed / 1024:.0f} KB/s"

                    boyut_str = ""
                    if total > 0:
                        boyut_str = f"{downloaded / (1024 * 1024):.1f}/{total / (1024 * 1024):.1f} MB"

                    detaylar = []
                    if boyut_str:
                        detaylar.append(boyut_str)
                    if hiz_str:
                        detaylar.append(hiz_str)
                    if eta:
                        detaylar.append(f"Kalan: {int(eta)}sn")
                    detay = " · ".join(detaylar)

                    if playlist_ctx:
                        indeks, toplam_video = playlist_ctx
                        detay = f"[{indeks}/{toplam_video}] {detay}"
                    try:
                        self.ilerleme_fn(slot_id, oran, baslik, detay, "indiriliyor")
                    except TypeError:
                        self.ilerleme_fn(oran, baslik, detay)
                    except Exception:
                        pass
            elif veri.get("status") == "finished":
                if self.ilerleme_fn:
                    try:
                        self.ilerleme_fn(slot_id, 100.0, baslik, "İşleniyor / Kaydediliyor...", "isleniyor")
                    except TypeError:
                        self.ilerleme_fn(100.0, baslik, "İşleniyor / Kaydediliyor...")
                    except Exception:
                        pass

        format_kalip = format_coz(format_secimi)
        ayarlar = {
            "continuedl": True,
            "retries": 10,
            "fragment_retries": 10,
            "extractor_retries": 3,
            "file_access_retries": 5,
            "socket_timeout": 30,
            "concurrent_fragment_downloads": 4,
            "buffersize": 1024 * 64,
            "http_chunk_size": 10485760,
            "format": format_kalip,
            "merge_output_format": "mp4",
            "outtmpl": str(cikis / "%(title)s [%(id)s].%(ext)s"),
            "quiet": True,
            "no_color": True,
            "no_warnings": False,
            "logger": IndiriciGunlugu(self.log),
            "js_runtimes": {"deno": {}, "node": {}},
            "remote_components": {"ejs:github"},
            "progress_hooks": [ilerleme],
        }
        try:
            indirilen_bilgi = video_indir(url, ayarlar, self.ydl_sinifi, self.log)
            if not indirilen_bilgi:
                raise RuntimeError("Indirici video bilgisi dondurmedi")
            bilgi.update(indirilen_bilgi)
            dosya = next(
                (
                    yol
                    for yol in cikis.iterdir()
                    if yol.is_file()
                    and yol.stem.endswith(f" [{video_id}]")
                    and yol.suffix.lower()
                    in {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".m4a", ".mp3"}
                ),
                None,
            )
            if dosya is None:
                raise RuntimeError("Indirme tamamlandi ancak video dosyasi bulunamadi")
        except Exception as hata:
            with kilit:
                hatalilar.append(url)
                self._sayac_bildir(indirilenler, atlananlar, hatalilar)
            baslik = bilgi.get("title") or "Video"
            self.log(f"[HATA] [Thread {slot_id+1}] {baslik}: {indirme_hatasini_acikla(hata)}")
            kayit_ekle(url, baslik, cikis, "basarisiz")
            if self.ilerleme_fn:
                try:
                    self.ilerleme_fn(slot_id, 0.0, baslik, f"Hata: {indirme_hatasini_acikla(hata)}", "hata")
                except TypeError:
                    pass
                except Exception:
                    pass
            if self.ortak_gecmis and getattr(self.ortak_gecmis, "bagli", False):
                try:
                    self.ortak_gecmis.ayirmayi_birak(video_id)
                except OrtakGecmisHatasi:
                    pass
            return

        baslik = bilgi.get("title") or "Video"
        cozumunurluk = f"{bilgi.get('width', '?')}x{bilgi.get('height', '?')}"
        if self.ortak_gecmis and getattr(self.ortak_gecmis, "bagli", False):
            try:
                self.ortak_gecmis.basarili_kaydet(video_id, baslik, cozumunurluk)
                self.log(f"[OK] {baslik} indirildi ve ortak gecmise kaydedildi.")
            except OrtakGecmisHatasi as hata:
                with kilit:
                    senkron_hatalari.append(url)
                self.log(f"[WARN] Video indirildi fakat ortak kayit tamamlanamadi: {hata}")
        else:
            self.log(f"[OK] {baslik} yerel olarak indirildi.")

        with kilit:
            indirilenler.append((baslik, str(cikis)))
            self._sayac_bildir(indirilenler, atlananlar, hatalilar)
        kayit_ekle(url, baslik, cikis, "basarili", cozumunurluk)
        if self.ilerleme_fn:
            try:
                self.ilerleme_fn(slot_id, 100.0, baslik, f"İndirildi · {cozumunurluk}", "tamamlandi")
            except TypeError:
                self.ilerleme_fn(100.0, baslik, f"İndirildi · {cozumunurluk}")
            except Exception:
                pass

    def indir(self, url, playlist=False, klasor="", isci_sayisi=4, format_secimi="Orijinal", zorla_indir=False):
        if not youtube_url_dogrula(url):
            raise ValueError(
                "Gecerli bir YouTube video veya playlist baglantisi girin."
            )
        if self.ortak_gecmis is not None and not getattr(self.ortak_gecmis, "bagli", False):
            raise OrtakGecmisHatasi("Veritabanı (Supabase) bağlantısı olmadan video indirilemez.")
        self._ortam_uyarilari()
        indirilenler, atlananlar, hatalilar, senkron_hatalari = [], [], [], []
        listeler = (indirilenler, atlananlar, hatalilar, senkron_hatalari)
        kilit = threading.Lock()

        isci_sayisi = min(max(int(isci_sayisi), 1), 8)
        slot_kuyrugu = queue.Queue()
        for s in range(isci_sayisi):
            slot_kuyrugu.put(s)

        if not playlist:
            slot_id = slot_kuyrugu.get()
            try:
                self._tek_video(url, klasor or "Video", listeler, kilit, format_secimi=format_secimi, slot_id=slot_id, zorla_indir=zorla_indir)
            finally:
                slot_kuyrugu.put(slot_id)
        else:
            ayarlar = {
                "extract_flat": True,
                "quiet": True,
                "no_warnings": False,
                "retries": 10,
                "extractor_retries": 3,
                "socket_timeout": 30,
                "js_runtimes": {"deno": {}, "node": {}},
                "remote_components": {"ejs:github"},
                "logger": IndiriciGunlugu(self.log),
            }
            with self.ydl_sinifi(ayarlar) as ydl:
                bilgi = ydl.extract_info(url, download=False)
            linkler = [
                f"https://www.youtube.com/watch?v={kimlik}"
                for oge in (bilgi.get("entries") or [])
                if oge
                for kimlik in [youtube_video_id(oge.get("id") or oge.get("url"))]
                if kimlik
            ]
            self.log(f"[INFO] Playlistte {len(linkler)} video bulundu; 4 thread ile eşzamanlı indiriliyor...")
            toplam_video = len(linkler)

            def _indirme_gorevi(idx, link):
                slot_id = slot_kuyrugu.get()
                try:
                    self._tek_video(
                        link,
                        klasor or "Videolar",
                        listeler,
                        kilit,
                        (idx + 1, toplam_video),
                        format_secimi,
                        slot_id=slot_id,
                    )
                finally:
                    slot_kuyrugu.put(slot_id)

            with concurrent.futures.ThreadPoolExecutor(
                max_workers=isci_sayisi
            ) as executor:
                gorevler = [
                    executor.submit(_indirme_gorevi, idx, link)
                    for idx, link in enumerate(linkler)
                ]
                for gorev in concurrent.futures.as_completed(gorevler):
                    gorev.result()
        return IndirmeSonucu(
            tuple(indirilenler),
            tuple(atlananlar),
            tuple(hatalilar),
            tuple(senkron_hatalari),
        )

    def indir_coklu(self, urller, klasor="", isci_sayisi=4, format_secimi="Orijinal", on_oge_bitti=None, zorla_indir_urller=None):
        """Birden fazla tekil video URL'sini eszamanli thread slotlari (0..isci_sayisi-1) ile indirir."""
        if self.ortak_gecmis is not None and not getattr(self.ortak_gecmis, "bagli", False):
            raise OrtakGecmisHatasi("Veritabanı (Supabase) bağlantısı olmadan video indirilemez.")
        self._ortam_uyarilari()
        indirilenler, atlananlar, hatalilar, senkron_hatalari = [], [], [], []
        listeler = (indirilenler, atlananlar, hatalilar, senkron_hatalari)
        kilit = threading.Lock()
        zorla_set = set(zorla_indir_urller or ())

        isci_sayisi = min(max(int(isci_sayisi), 1), 8)
        slot_kuyrugu = queue.Queue()
        for s in range(isci_sayisi):
            slot_kuyrugu.put(s)

        toplam = len(urller)

        def _gorev(idx, link):
            if not youtube_url_dogrula(link):
                with kilit:
                    hatalilar.append(link)
                    self._sayac_bildir(indirilenler, atlananlar, hatalilar)
                if on_oge_bitti:
                    on_oge_bitti(link, False)
                return
            slot_id = slot_kuyrugu.get()
            onceki_hata = len(hatalilar)
            try:
                self._tek_video(
                    link,
                    klasor or "Video",
                    listeler,
                    kilit,
                    (idx + 1, toplam) if toplam > 1 else None,
                    format_secimi,
                    slot_id=slot_id,
                    zorla_indir=(link in zorla_set),
                )
            finally:
                slot_kuyrugu.put(slot_id)
                if on_oge_bitti:
                    on_oge_bitti(link, len(hatalilar) == onceki_hata)

        with concurrent.futures.ThreadPoolExecutor(max_workers=isci_sayisi) as executor:
            gorevler = [executor.submit(_gorev, idx, link) for idx, link in enumerate(urller)]
            for gorev in concurrent.futures.as_completed(gorevler):
                gorev.result()

        return IndirmeSonucu(
            tuple(indirilenler),
            tuple(atlananlar),
            tuple(hatalilar),
            tuple(senkron_hatalari),
        )
