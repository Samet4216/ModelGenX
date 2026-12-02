"""Videodan veya hazır görsel dizininden frame çekme motoru."""

import os
import queue
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path

import cv2

from ortak.dosya import yolo_etiket_yolu
from ortak.gorsel import guvenli_resim_oku, resim_kodla_kaydet
from ortak.ilerleme import IlerlemePenceresi
from ortak.log import gunluk_yaz


def _video_kaynagini_hazirla(video_path):
    kaynak = Path(video_path)
    if str(kaynak).isascii(): return str(kaynak), None
    gecici_klasor = Path(tempfile.mkdtemp(prefix="poyraz_framecek_"))
    gecici_video = gecici_klasor / f"video{kaynak.suffix.lower()}"
    shutil.copy2(kaynak, gecici_video)
    return str(gecici_video), str(gecici_klasor)


def _etiket_yaz(resim_yolu, kaynak_etiket=None):
    etiket = yolo_etiket_yolu(resim_yolu)
    etiket.parent.mkdir(parents=True, exist_ok=True)
    if kaynak_etiket and Path(kaynak_etiket).is_file(): shutil.copy2(kaynak_etiket, etiket)
    else: etiket.touch()


def hazir_frameleri_isle(
    parent, frame_yollari, folder_manager, width=None, height=None,
    bos_txt_olustur=True, ilerleme_cb=None, **_kwargs,
):
    """Hazır görselleri kişi/split planına göre kaydeder ve etiketlerini taşır."""
    kaydedilen = 0
    toplam = len(frame_yollari)
    for idx, frame_yolu in enumerate(frame_yollari, start=1):
        resim = guvenli_resim_oku(str(frame_yolu))
        if resim is None:
            gunluk_yaz(parent, f"[UYARI] Frame okunamadı, atlandı: {frame_yolu}")
            continue
        hedef_dizin, *_ = folder_manager.get_current_folder()
        dosya_adi = f"hazir_frame_{kaydedilen + 1:06d}.jpg"
        hedef_yolu = Path(hedef_dizin) / dosya_adi
        if not resim_kodla_kaydet(resim, str(hedef_yolu), width, height):
            gunluk_yaz(parent, f"[UYARI] Frame kaydedilemedi, atlandı: {frame_yolu}")
            continue
        if bos_txt_olustur: _etiket_yaz(hedef_yolu, Path(frame_yolu).with_suffix(".txt"))
        folder_manager.increment()
        kaydedilen += 1
        if ilerleme_cb and (idx % 10 == 0 or idx == toplam):
            try: ilerleme_cb(idx, max(1, toplam), f"Hazır görseller · {idx} / {toplam}")
            except Exception: pass
    if ilerleme_cb:
        try: ilerleme_cb(toplam, max(1, toplam), f"Hazır görseller · Bitti | {kaydedilen} frame")
        except Exception: pass
    gunluk_yaz(parent, f"[OK] Hazır framelerden {kaydedilen} adet işlendi.")
    return kaydedilen


def temiz_video_koku(stem: str) -> str:
    """Video dosya adındaki YouTube ID ([...]), çözünürlük etiketleri ve geçersiz karakterleri temizler."""
    temiz = re.sub(r"\s*\[[^\]]+\]\s*", " ", stem)
    temiz = re.sub(r"[\*\?:\"\\/<>\|]", "", temiz)
    temiz = re.sub(r"\s+", " ", temiz).strip()
    temiz = re.sub(r"[\s\.\-_]+$", "", temiz).strip()
    return temiz if temiz else stem


def frame_cek_islem(
    parent=None, video_path=None, frame_araligi=5, folder_manager=None,
    width=None, height=None, bos_txt_olustur=True, ilerleme_cb=None, **_kwargs,
):
    """Videodan belirlenen aralıkta frameler çıkarıp hedef plana dağıtır."""
    video = Path(video_path) if video_path else None
    if not video or not video.is_file():
        gunluk_yaz(parent, f"[HATA] Video dosyası bulunamadı: {video_path}")
        return 0
    if int(frame_araligi) < 1:
        gunluk_yaz(parent, "[HATA] Frame aralığı en az 1 olmalıdır.")
        return 0
    if folder_manager is None:
        gunluk_yaz(parent, "[HATA] Çıktı klasörü planı oluşturulamadı.")
        return 0

    gecici_klasor = None
    try: video_kaynagi, gecici_klasor = _video_kaynagini_hazirla(video)
    except (OSError, shutil.Error) as hata:
        gunluk_yaz(parent, f"[HATA] Video yolu hazırlanamadı: {hata}")
        return 0

    yakalama = cv2.VideoCapture(video_kaynagi)
    if not yakalama.isOpened():
        yakalama.release()
        if gecici_klasor: shutil.rmtree(gecici_klasor, ignore_errors=True)
        gunluk_yaz(parent, f"[HATA] Video açılamadı: {video_path}")
        return 0

    toplam_frame = int(yakalama.get(cv2.CAP_PROP_FRAME_COUNT))
    ilerleme = IlerlemePenceresi(parent, baslik=f"İşleniyor: {video.name}", maksimum=toplam_frame)

    gorevler = queue.Queue(maxsize=150)
    sayaç = {"kaydedilen": 0}
    sayaç_kilidi = threading.Lock()

    def isci():
        while True:
            gorev = gorevler.get()
            try:
                if gorev is None: return
                frame, yol = gorev
                if not resim_kodla_kaydet(frame, str(yol), width, height):
                    gunluk_yaz(parent, f"[UYARI] Frame kaydedilemedi: {yol.name}")
                    continue
                if bos_txt_olustur: _etiket_yaz(yol)
                with sayaç_kilidi: sayaç["kaydedilen"] += 1
            except Exception as hata: gunluk_yaz(parent, f"Frame işleme hatası: {hata}")
            finally: gorevler.task_done()

    isci_sayisi = min(4, os.cpu_count() or 4)
    isciler = [threading.Thread(target=isci, daemon=True) for _ in range(isci_sayisi)]
    for thread in isciler: thread.start()

    frame_indeksi = siraya_alinan = 0
    boyut = f"{width}x{height}" if width and height else "Orijinal Boyut"
    gunluk_yaz(
        parent,
        f"[INFO] İşleniyor: {video.name} (Frame aralığı: {frame_araligi}, Boyut: {boyut})",)

    video_stem_temiz = temiz_video_koku(video.stem)
    try:
        hedef_ornek, *_ = folder_manager.get_current_folder()
        if list(Path(hedef_ornek).glob(f"{video_stem_temiz}_*.jpg")):
            v_idx = 2
            while list(Path(hedef_ornek).glob(f"{video_stem_temiz}_v{v_idx}_*.jpg")):
                v_idx += 1
            video_stem_temiz = f"{video_stem_temiz}_v{v_idx}"
    except Exception:
        pass

    try:
        while not ilerleme.iptal_edildi and yakalama.grab():
            if frame_indeksi % int(frame_araligi) == 0:
                okundu, frame = yakalama.retrieve()
                if okundu:
                    hedef, *_ = folder_manager.get_current_folder()
                    yol = Path(hedef) / f"{video_stem_temiz}_{siraya_alinan + 1:04d}.jpg"
                    try:
                        gorevler.put((frame, yol), timeout=2.0)
                    except queue.Full:
                        if resim_kodla_kaydet(frame, str(yol), width, height):
                            if bos_txt_olustur: _etiket_yaz(yol)
                            with sayaç_kilidi: sayaç["kaydedilen"] += 1
                    folder_manager.increment()
                    siraya_alinan += 1
            frame_indeksi += 1
            if frame_indeksi % 10 == 0 or (toplam_frame > 0 and frame_indeksi >= toplam_frame):
                mesaj = f"Kare: {min(frame_indeksi, max(1, toplam_frame))} / {toplam_frame} | Kaydedilen: {sayaç['kaydedilen']}"
                ilerleme.guncelle(
                    min(frame_indeksi, max(1, toplam_frame)),
                    f"İşlenen: {min(frame_indeksi, max(1, toplam_frame))} / {toplam_frame} | Sıraya alınan: {siraya_alinan}",)
                if ilerleme_cb:
                    try:
                        ilerleme_cb(min(frame_indeksi, max(1, toplam_frame)), max(1, toplam_frame), f"{video.name} · {mesaj}")
                    except Exception:
                        pass
            if toplam_frame > 0 and frame_indeksi >= toplam_frame:
                break
        if ilerleme.iptal_edildi: gunluk_yaz(parent, f"[UYARI] İşlem kullanıcı tarafından iptal edildi: {video.name}")
    finally:
        yakalama.release()
        for _ in isciler:
            try: gorevler.put(None, timeout=0.5)
            except Exception: pass
        # Asla sonsuz kilitlenmeyen kuyruk boşaltma (maks 4 saniye)
        t0 = time.time()
        while gorevler.unfinished_tasks > 0 and (time.time() - t0 < 4.0):
            time.sleep(0.04)
        for thread in isciler:
            try: thread.join(timeout=1.5)
            except Exception: pass
        try: ilerleme.kapat()
        except Exception: pass
        if gecici_klasor: shutil.rmtree(gecici_klasor, ignore_errors=True)

    # Video bittiğinde ilerleme çubuğunu kesin olarak %100'e getir
    if ilerleme_cb and not ilerleme.iptal_edildi:
        try:
            ilerleme_cb(toplam_frame, max(1, toplam_frame), f"{video.name} · Bitti | Kaydedilen: {sayaç['kaydedilen']}")
        except Exception:
            pass

    gunluk_yaz(
        parent,
        f"[OK] Bitti: {video.name} | {sayaç['kaydedilen']} frame başarıyla çıkarıldı.",)
    return sayaç["kaydedilen"]
