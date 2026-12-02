"""Video framelerindeki yakin kopyalari ayiklama ve kopyalama motoru.

Akilli Eleme & Kalite Korumalari:
1. Roboflow Uzantisi & Isim Temizleyici:
   - Roboflow exportundan gelen karmaşık karma eklerini (örn: '_jpg.rf.7b823e59...') temizler.
   - Resim ve etiket isimlerini orijinal video ve frame yapısına döndürerek aynı videoları gruplar.
2. Netlik / Bulaniklik Filtresi (Laplacian Varyansi):
   - Kume icinde rastgele ilk kareyi secmek yerine EN NET kareyi temsilci secer.
3. Nesne / Etiket Koruma (RoI & Bounding Box):
   - Etiketi olan (ucak/nesne iceren) kareler asla bos/etiketsiz karelerle birlestirilip silinmez.
   - Nesne sayisi veya siniflari farkliysa kareler korunur.
4. SSIM (Yapisal Benzerlik) Dogrulamasi:
   - pHash esik degerini gecse bile, kritik sinirda SSIM kontrolu yapilarak yanlis eleme engellenir.
5. Bozuk Etiket Denetimi (Corrupted Label Validator):
   - Koordinatlari bozuk, eksik veya hatali formatli etiketler ve iliskili kareler elenir.
6. Cozunurluk / Boyut Filtresi:
   - Kullanicinin secmedigi / temizlenmesini istedigi dusuk cozunurlukteki resimler elenir.
"""

import concurrent.futures
import os
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from analiz.benzerlik_motoru import BenzerlikEslesmesi, BenzerlikSonucu, benzerlik_kumelerini_bul
from ortak.gorsel import guvenli_resim_oku
from ortak.phash import KumeBirlestirici, phash_hesapla
from ortak.sabitler import RESIM_UZANTILARI

FRAME_NUM_RE = re.compile(r"(\d+)(?=\.\w+$)")


def roboflow_ismi_temizle(dosya_adi):
    """Roboflow'un dosya isimlerinin sonuna ekledigi hash ve uzanti kaliplarini temizler.
    Ornekler:
      - 'ahmet_frame_001_jpg.rf.7b823e59002a4b882a938c1.jpg' -> 'ahmet_frame_001.jpg'
      - 'video1_frame_015.rf.abcdef123456.txt'               -> 'video1_frame_015.txt'
      - 'ucak1_frame_045_png_rf_12345.png'                   -> 'ucak1_frame_045.png'
    """
    stem = str(dosya_adi)
    m_ext = re.search(r"(\.[a-zA-Z0-9]+)$", stem)
    ext = m_ext.group(1) if m_ext else ""
    if ext:
        stem = stem[:-len(ext)]

    # 1. '.rf.' veya '_rf_' ve sonrasindaki hash'i temizle
    stem = re.sub(r"[\._]rf[\._][a-zA-Z0-9_-]+$", "", stem, flags=re.IGNORECASE)
    # 2. Araya giren '_jpg', '_png', '_jpeg', '_bmp', '_webp' ekini temizle
    stem = re.sub(r"_(jpg|jpeg|png|bmp|webp)$", "", stem, flags=re.IGNORECASE)
    return stem + ext


def natural_frame_key(filename):
    temiz_ad = roboflow_ismi_temizle(Path(filename).name)
    eslesme = FRAME_NUM_RE.search(temiz_ad)
    return int(eslesme.group(1)) if eslesme else 0


SPLIT_ADAYLARI = ("train", "valid", "val", "test")


def group_prefix(filename):
    """Dosya adindan video grubunu (onek) cikarir.
    Farkli isimlendirme formatlarini (video_frame_001, video-001, img001, kare_12, 000123 vb.)
    dogru sekilde ayni video grubunda toplar.
    """
    temiz_ad = roboflow_ismi_temizle(Path(filename).name)
    stem = Path(temiz_ad).stem
    # 1. Sondaki '_frame_123', '-frame-123', '_kare_123', '_f123', ' frame 123' kaliplarini temizle
    stem = re.sub(r"(?:[_\-\s]+(?:frame|kare|img|f))?[_\-\s]*\d+$", "", stem, flags=re.IGNORECASE)
    stem = stem.strip("_- ")
    return stem if stem else "genel"


def etiket_yolunu_bul(resim_yolu, kok=None):
    """Verilen resim dosyasi icin eslesen YOLO etiket dosyasini (.txt) bulur."""
    resim = Path(resim_yolu)
    txt_adi = f"{resim.stem}.txt"

    # 1. images -> labels kardes klasor degisimi (en yaygin YOLO standardi)
    # Ornek: .../train/images/frame1.jpg -> .../train/labels/frame1.txt
    # Ornek: .../images/train/frame1.jpg -> .../labels/train/frame1.txt
    parts = list(resim.parts)
    if "images" in parts:
        idx = len(parts) - 1 - parts[::-1].index("images")
        parts[idx] = "labels"
        parts[-1] = txt_adi
        olasi_labels = Path(*parts)
        if olasi_labels.is_file():
            return olasi_labels

    # 2. Ayni klasorde (duz yapi: klasor/resim.jpg -> klasor/resim.txt)
    ayni_klasor = resim.parent / txt_adi
    if ayni_klasor.is_file():
        return ayni_klasor

    # 3. parent/labels/... kontrolu
    if resim.parent.name == "images":
        olasi_parent = resim.parent.parent / "labels" / txt_adi
        if olasi_parent.is_file():
            return olasi_parent

    # 4. kok dizin altindaki labels klasoru kontrolu
    if kok:
        olasi_kok = Path(kok) / "labels" / txt_adi
        if olasi_kok.is_file():
            return olasi_kok

    # Etiket henuz yoksa standart beklenen yolu dondur
    if "images" in parts:
        idx = len(parts) - 1 - parts[::-1].index("images")
        parts[idx] = "labels"
        parts[-1] = txt_adi
        return Path(*parts)
    if resim.parent.name == "images":
        return resim.parent.parent / "labels" / txt_adi
    return ayni_klasor


def veriseti_resimlerini_bul(input_dir):
    """Verilen klasordeki tum gorselleri splitli veya duz YOLO yapilarini destekleyerek bulur.
    Geriye (dosyalar, splitli_mi) dondurur.
    """
    kok = Path(input_dir)
    if not kok.is_dir():
        return [], False

    # 1. Split klasorleri var mi? (train, valid, val, test)
    mevcut_splitler = [ad for ad in SPLIT_ADAYLARI if (kok / ad).is_dir()]
    if mevcut_splitler:
        resimler = []
        for ad in mevcut_splitler:
            split_dir = kok / ad
            img_dir = split_dir / "images" if (split_dir / "images").is_dir() else split_dir
            for yol in img_dir.iterdir():
                if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI:
                    resimler.append(yol)
        if resimler:
            resimler.sort(key=lambda yol: (str(yol.parent), natural_frame_key(yol.name)))
            return resimler, True

    # 2. images/ klasoru var mi?
    images_dir = kok / "images"
    if images_dir.is_dir():
        # images/ icinde splitler olabilir (images/train, images/val vb.)
        alt_splitler = [ad for ad in SPLIT_ADAYLARI if (images_dir / ad).is_dir()]
        if alt_splitler:
            resimler = []
            for ad in alt_splitler:
                for yol in (images_dir / ad).iterdir():
                    if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI:
                        resimler.append(yol)
            if resimler:
                resimler.sort(key=lambda yol: (str(yol.parent), natural_frame_key(yol.name)))
                return resimler, True

        # Duz images/
        resimler = sorted(
            (yol for yol in images_dir.iterdir() if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI),
            key=lambda yol: natural_frame_key(yol.name),
        )
        if resimler:
            return resimler, True

    # 3. Kok dizin icindeki resimler (duz yapi)
    resimler = sorted(
        (yol for yol in kok.iterdir() if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI),
        key=lambda yol: natural_frame_key(yol.name),
    )
    if resimler:
        return resimler, False

    # 4. Derin tarama fallback (Herhangi bir alt klasorde resimler; onceki 'benzersiz' ciktilarini haric tut)
    resimler = sorted(
        (
            yol for yol in kok.rglob("*")
            if yol.is_file()
            and yol.suffix.lower() in RESIM_UZANTILARI
            and "benzersiz" not in {p.lower() for p in yol.relative_to(kok).parts[:-1]}
        ),
        key=lambda yol: (str(yol.parent), natural_frame_key(yol.name)),
    )
    return resimler, bool(resimler)


def _girdi_yapisi(input_dir):
    kok = Path(input_dir)
    dosyalar, splitli_mi = veriseti_resimlerini_bul(kok)
    labels_varmi = any(
        etiket_yolunu_bul(yol, kok).is_file() for yol in dosyalar[:100]
    ) if dosyalar else False
    images_dir = kok / "images" if (kok / "images").is_dir() else kok
    labels_dir = kok / "labels" if (kok / "labels").is_dir() else kok
    return images_dir, labels_dir, labels_varmi, splitli_mi


def benzerlik_kumelerini_bul_onbellekli(
    yollar,
    benzerlik_esigi,
    hash_onbellegi=None,
    hash_fn=phash_hesapla,
    log_fn=None,
    hash_ilerleme_fn=None,
):
    """yollar icin hash_onbellegi kullanarak veya hesaplayarak kumeleri bulur."""
    if not 0.0 <= benzerlik_esigi <= 1.0:
        raise ValueError("Benzerlik esigi 0 ile 1 arasinda olmalidir.")

    log_fn = log_fn or (lambda _mesaj: None)
    hash_ilerleme_fn = hash_ilerleme_fn or (lambda _tamamlanan, _toplam: None)
    yollar = tuple(Path(yol) for yol in yollar)
    if not yollar:
        return BenzerlikSonucu((), (), (), 0)

    hashler = [None] * len(yollar)
    hesaplanacaklar = []
    for idx, yol in enumerate(yollar):
        if hash_onbellegi is not None and str(yol) in hash_onbellegi:
            hashler[idx] = hash_onbellegi[str(yol)]
        else:
            hesaplanacaklar.append((idx, yol))

    if hesaplanacaklar:
        workers = max(1, (os.cpu_count() or 4) * 2)
        def hesapla(indeks_yol):
            indeks, yol = indeks_yol
            try:
                h = hash_fn(str(yol))
                return indeks, yol, h
            except Exception:
                return indeks, yol, None

        tamamlanan = len(yollar) - len(hesaplanacaklar)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
            for indeks, yol, hash_degeri in executor.map(hesapla, hesaplanacaklar):
                hashler[indeks] = hash_degeri
                if hash_onbellegi is not None and hash_degeri is not None:
                    hash_onbellegi[str(yol)] = hash_degeri
                tamamlanan += 1
                hash_ilerleme_fn(tamamlanan, len(yollar))
    else:
        hash_ilerleme_fn(len(yollar), len(yollar))

    gecerli = []
    hatali = []
    beklenen_uzunluk = None
    for indeks, hash_degeri in enumerate(hashler):
        if hash_degeri is None:
            hatali.append(yollar[indeks])
            continue
        dizi = np.asarray(hash_degeri, dtype=bool).reshape(-1)
        if beklenen_uzunluk is None:
            beklenen_uzunluk = len(dizi)
        if not len(dizi) or len(dizi) != beklenen_uzunluk:
            hatali.append(yollar[indeks])
            continue
        gecerli.append((yollar[indeks], dizi))

    if not gecerli:
        return BenzerlikSonucu((), tuple(hatali), (), 0)

    hash_uzunlugu = beklenen_uzunluk
    hamming_esigi = int((1.0 - benzerlik_esigi) * hash_uzunlugu)
    matris = np.asarray([hash_degeri for _, hash_degeri in gecerli], dtype=bool)
    birlestirici = KumeBirlestirici(len(gecerli))
    eslesmeler = []

    N = len(gecerli)
    CHUNK_SIZE = 4000
    m_f = matris.astype(np.float32)
    row_sums = m_f.sum(axis=1)

    for start_i in range(0, N, CHUNK_SIZE):
        end_i = min(start_i + CHUNK_SIZE, N)
        chunk_m = m_f[start_i:end_i]
        chunk_sums = row_sums[start_i:end_i]

        intersection = chunk_m @ m_f.T
        hamming_chunk = chunk_sums[:, None] + row_sums[None, :] - 2.0 * intersection

        for i_rel in range(end_i - start_i):
            birinci = start_i + i_rel
            if birinci + 1 >= N:
                continue
            dists = hamming_chunk[i_rel, birinci + 1:]
            yakinlar = np.where(dists <= hamming_esigi)[0]
            for goreli_ikinci in yakinlar:
                ikinci = birinci + 1 + int(goreli_ikinci)
                hamming = int(round(dists[goreli_ikinci]))
                birlestirici.birlestir(birinci, ikinci)
                eslesmeler.append(
                    BenzerlikEslesmesi(
                        gecerli[birinci][0],
                        gecerli[ikinci][0],
                        hamming,
                        (1.0 - hamming / hash_uzunlugu) * 100.0,
                    )
                )

    kokler = {}
    for indeks, (yol, _hash) in enumerate(gecerli):
        kokler.setdefault(birlestirici.bul(indeks), []).append(yol)
    kumeler = tuple(tuple(kume) for kume in kokler.values())
    log_fn(
        f"{len(gecerli)} gecerli hash, {len(kumeler)} benzerlik kumesi "
        f"ve {len(eslesmeler)} eslesme bulundu."
    )
    return BenzerlikSonucu(
        kumeler,
        tuple(hatali),
        tuple(eslesmeler),
        hash_uzunlugu,
    )


def hesapla_netlik_skoru(resim_yolu):
    """Laplacian varyansi ile gorselin netligini (keskinligini) hesaplar."""
    try:
        img = guvenli_resim_oku(str(resim_yolu))
        if img is None:
            return 0.0
        gri = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        return float(cv2.Laplacian(gri, cv2.CV_32F).var())
    except Exception:
        return 0.0


def hesapla_gelismis_netlik_ve_pozlama(
    resim_yolu,
    etiket_yolu=None,
    roi_odakli=True,
    analiz_bilgisi=None,
):
    """Laplacian varyansı ile netlik skoru, hedef RoI netliği ve pozlama/kontrast durumunu hesaplar.
    
    Döndürür:
      (netlik_skoru: float, pozlama_ok: bool, pozlama_neden: str or None)
    """
    try:
        img = guvenli_resim_oku(str(resim_yolu))
        if img is None:
            return 0.0, False, "Resim dosyası açılamadı veya bozuk"

        gri = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        H, W = gri.shape[:2]

        # 1. Pozlama ve Kontrast Kontrolü
        mean_val = float(np.mean(gri))
        std_val = float(np.std(gri))
        if mean_val < 12.0:
            return 0.0, False, f"Zifiri Karanlık (Ort. Parlaklık: {mean_val:.1f} < 12)"
        if mean_val > 244.0 and std_val < 15.0:
            return 0.0, False, f"Aşırı Parlama / Güneş Patlaması (Ort. Parlaklık: {mean_val:.1f} > 244)"
        if std_val < 5.0:
            return 0.0, False, f"Aşırı Düşük Kontrast (Std sapma: {std_val:.1f} < 5)"

        # 2. Genel Netlik Skoru (Tüm Kare)
        genel_laplacian = float(cv2.Laplacian(gri, cv2.CV_32F).var())

        # 3. RoI Hedef Odaklı Netlik Kontrolü
        if roi_odakli:
            kutular = []
            if analiz_bilgisi and "kutular" in analiz_bilgisi:
                kutular = analiz_bilgisi["kutular"]
            elif etiket_yolu and Path(etiket_yolu).is_file():
                a = _etiket_ayrintili_analiz(Path(etiket_yolu))
                kutular = a.get("kutular", [])

            roi_skorlari = []
            for _cls, x, y, w, h in kutular:
                x1 = max(0, int((x - w / 2.0) * W))
                y1 = max(0, int((y - h / 2.0) * H))
                x2 = min(W, int((x + w / 2.0) * W))
                y2 = min(H, int((y + h / 2.0) * H))
                rw = x2 - x1
                rh = y2 - y1
                # Anlamlı boyuttaki hedeflerin kutu içi netliği
                if rw >= 12 and rh >= 12:
                    roi = gri[y1:y2, x1:x2]
                    roi_var = float(cv2.Laplacian(roi, cv2.CV_32F).var())
                    roi_skorlari.append(roi_var)

            if roi_skorlari:
                # Hedef uçağın netliğini baskın yap: %70 RoI netliği + %30 genel netlik
                hedef_skor = max(roi_skorlari)
                netlik_skoru = hedef_skor * 0.7 + genel_laplacian * 0.3
                return float(netlik_skoru), True, None

        return float(genel_laplacian), True, None
    except Exception as e:
        return 0.0, False, f"Netlik/pozlama hatası: {e}"


def fast_ssim(img1_yolu, img2_yolu, target_size=(96, 96)):
    """Iki gorsel arasinda Yapisal Benzerlik Indeksi (SSIM) hesaplar (96x96 turbo boyutu)."""
    try:
        img1 = guvenli_resim_oku(str(img1_yolu))
        img2 = guvenli_resim_oku(str(img2_yolu))
        if img1 is None or img2 is None:
            return 0.0

        gri1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
        gri2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)

        if target_size:
            gri1 = cv2.resize(gri1, target_size, interpolation=cv2.INTER_AREA)
            gri2 = cv2.resize(gri2, target_size, interpolation=cv2.INTER_AREA)
        elif gri1.shape != gri2.shape:
            gri2 = cv2.resize(gri2, (gri1.shape[1], gri1.shape[0]), interpolation=cv2.INTER_AREA)

        img1_f = gri1.astype(np.float32)
        img2_f = gri2.astype(np.float32)

        c1 = (0.01 * 255) ** 2
        c2 = (0.03 * 255) ** 2

        mu1 = cv2.GaussianBlur(img1_f, (7, 7), 1.5)
        mu2 = cv2.GaussianBlur(img2_f, (7, 7), 1.5)
        mu1_sq = mu1 * mu1
        mu2_sq = mu2 * mu2
        mu1_mu2 = mu1 * mu2

        sigma1_sq = cv2.GaussianBlur(img1_f * img1_f, (7, 7), 1.5) - mu1_sq
        sigma2_sq = cv2.GaussianBlur(img2_f * img2_f, (7, 7), 1.5) - mu2_sq
        sigma12 = cv2.GaussianBlur(img1_f * img2_f, (7, 7), 1.5) - mu1_mu2

        ssim_map = ((2 * mu1_mu2 + c1) * (2 * sigma12 + c2)) / (
            (mu1_sq + mu2_sq + c1) * (sigma1_sq + sigma2_sq + c2)
        )
        return float(ssim_map.mean())
    except Exception:
        return 0.0


def _etiket_ayrintili_analiz(etiket_yolu):
    """YOLO etiket dosyasini analiz eder."""
    if not etiket_yolu or not etiket_yolu.exists():
        return {
            "durum": "bos",
            "kutu_sayisi": 0,
            "siniflar": [],
            "max_alan": 0.0,
            "max_w": 0.0,
            "max_h": 0.0,
            "kutular": [],
            "aykiri_kutu_sayisi": 0,
            "aykiri_nedeni": None,
            "hata_nedeni": None,
        }
    try:
        icerik = etiket_yolu.read_text(encoding="utf-8").strip()
        if not icerik:
            return {
                "durum": "bos",
                "kutu_sayisi": 0,
                "siniflar": [],
                "max_alan": 0.0,
                "max_w": 0.0,
                "max_h": 0.0,
                "kutular": [],
                "aykiri_kutu_sayisi": 0,
                "aykiri_nedeni": None,
                "hata_nedeni": None,
            }

        satirlar = [s.strip() for s in icerik.splitlines() if s.strip()]
        siniflar = []
        kutular = []
        aykiri_nedenler = []
        max_alan = 0.0
        max_w = 0.0
        max_h = 0.0

        for i, sat in enumerate(satirlar):
            parcalar = sat.split()
            if len(parcalar) != 5:
                return {
                    "durum": "bozuk",
                    "hata_nedeni": f"Satir {i+1} 5 sutun icermiyor ({len(parcalar)} sutun)",
                    "kutu_sayisi": len(satirlar),
                    "siniflar": [],
                    "max_alan": 0.0,
                    "max_w": 0.0,
                    "max_h": 0.0,
                    "kutular": [],
                    "aykiri_kutu_sayisi": 0,
                    "aykiri_nedeni": None,
                }
            cls_str, x_str, y_str, w_str, h_str = parcalar
            try:
                x = float(x_str)
                y = float(y_str)
                w = float(w_str)
                h = float(h_str)
            except ValueError:
                return {
                    "durum": "bozuk",
                    "hata_nedeni": f"Satir {i+1} gecersiz sayisal koordinat",
                    "kutu_sayisi": len(satirlar),
                    "siniflar": [],
                    "max_alan": 0.0,
                    "max_w": 0.0,
                    "max_h": 0.0,
                    "kutular": [],
                    "aykiri_kutu_sayisi": 0,
                    "aykiri_nedeni": None,
                }

            if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0 and 0.0 < w <= 1.0 and 0.0 < h <= 1.0):
                return {
                    "durum": "bozuk",
                    "hata_nedeni": f"Satir {i+1} koordinat aralik disinda (w={w}, h={h})",
                    "kutu_sayisi": len(satirlar),
                    "siniflar": [],
                    "max_alan": 0.0,
                    "max_w": 0.0,
                    "max_h": 0.0,
                    "kutular": [],
                    "aykiri_kutu_sayisi": 0,
                    "aykiri_nedeni": None,
                }

            alan = w * h
            aspect = max(w / max(h, 1e-6), h / max(w, 1e-6))
            # Aykırı Kutu Tespiti (Mikro fare tıklaması veya aşırı ince çizgi)
            if alan < 0.00003 or (w < 0.003 and h < 0.003):
                aykiri_nedenler.append(f"Kutu {i+1} mikro tıklama hatası (alan={alan:.6f})")
            elif aspect > 15.0:
                aykiri_nedenler.append(f"Kutu {i+1} anormal en-boy oranı (aspect={aspect:.1f})")

            if alan > max_alan:
                max_alan = alan
                max_w = w
                max_h = h

            siniflar.append(cls_str)
            kutular.append((cls_str, x, y, w, h))

        return {
            "durum": "gecerli",
            "kutu_sayisi": len(satirlar),
            "siniflar": sorted(siniflar),
            "max_alan": max_alan,
            "max_w": max_w,
            "max_h": max_h,
            "kutular": kutular,
            "aykiri_kutu_sayisi": len(aykiri_nedenler),
            "aykiri_nedeni": "; ".join(aykiri_nedenler) if aykiri_nedenler else None,
            "hata_nedeni": None,
        }
    except Exception as e:
        return {
            "durum": "bozuk",
            "hata_nedeni": f"Etiket okunamadi: {e}",
            "kutu_sayisi": 0,
            "siniflar": [],
            "max_alan": 0.0,
            "max_w": 0.0,
            "max_h": 0.0,
            "kutular": [],
            "aykiri_kutu_sayisi": 0,
            "aykiri_nedeni": None,
        }


def hizli_resim_boyutu(resim_yolu):
    """Piksel boyutunu (w, h) Pillow baslik okumasiyla dosyanin tamamini acmadan cok hizli dondurur."""
    try:
        with Image.open(str(resim_yolu)) as im:
            return im.size
    except Exception:
        return (0, 0)


def dataset_istatistikleri(input_dir, progress_fn=None, roboflow_isim_duzelt=True):
    """Verisetini hizlica tarar:
    - Toplam resim sayisi
    - Video gruplari ve her videonun frame sayisi
    - Cozunurluk dagilimi: { '1920x1080': 500, '640x640': 200, ... }
    - Kutu sayisi dagilimi: { 0: 1300, 1: 5200, 2: 800, ... }
    - Bozuk etiket sayisi
    """
    kok = Path(input_dir)
    dosyalar, splitli_mi = veriseti_resimlerini_bul(kok)
    if not dosyalar:
        raise FileNotFoundError(f"{kok} icinde resim bulunamadi.")

    cozunurluk_sayilari = Counter()
    kutu_sayilari = Counter()
    video_frame_sayilari = Counter()
    bozuk_etiket_sayisi = 0
    toplam_kutu = 0

    def dosya_tara(yol):
        w, h = hizli_resim_boyutu(yol)
        res_str = f"{w}x{h}" if (w > 0 and h > 0) else "Bilinmeyen"
        kutu_adet = 0
        bozuk = False
        et_yol = etiket_yolunu_bul(yol, kok)
        if et_yol and et_yol.is_file():
            analiz = _etiket_ayrintili_analiz(et_yol)
            if analiz["durum"] == "bozuk":
                bozuk = True
            else:
                kutu_adet = analiz["kutu_sayisi"]

        pfx = group_prefix(yol.name) if roboflow_isim_duzelt else Path(yol.name).stem
        if splitli_mi:
            try:
                rel = yol.relative_to(kok)
                if len(rel.parts) > 1:
                    pfx = f"{rel.parts[0]}_{pfx}"
            except Exception:
                pass

        return res_str, kutu_adet, bozuk, pfx

    with concurrent.futures.ThreadPoolExecutor() as executor:
        for i, (res_str, kutu_adet, bozuk, pfx) in enumerate(executor.map(dosya_tara, dosyalar)):
            cozunurluk_sayilari[res_str] += 1
            video_frame_sayilari[pfx] += 1
            if bozuk:
                bozuk_etiket_sayisi += 1
            else:
                kutu_sayilari[kutu_adet] += 1
                toplam_kutu += kutu_adet
            if progress_fn and (i % 50 == 0 or i == len(dosyalar) - 1):
                progress_fn(i + 1, len(dosyalar))

    labels_varmi = any(
        etiket_yolunu_bul(yol, kok).is_file() for yol in dosyalar[:100]
    )

    return {
        "toplam_resim": len(dosyalar),
        "video_frame_sayilari": dict(video_frame_sayilari.most_common()),
        "cozunurluk_dagilimi": dict(cozunurluk_sayilari.most_common()),
        "kutu_dagilimi": dict(sorted(kutu_sayilari.items())),
        "toplam_kutu": toplam_kutu,
        "bozuk_etiket_sayisi": bozuk_etiket_sayisi,
        "labels_varmi": labels_varmi,
        "splitli_mi": splitli_mi,
    }


def analiz_et(
    input_dir,
    benzerlik_esigi,
    log_fn=None,
    progress_fn=None,
    netlik_filtresi=True,
    ssim_dogrulama=True,
    bozuk_etiket_filtresi=True,
    elenen_cozunurlukler=None,
    roboflow_isim_duzelt=True,
    hash_onbellegi=None,
    mutlak_netlik_filtresi=True,
    min_netlik_esigi=18.0,
    roi_netlik=True,
    pozlama_filtresi=True,
    aykiri_kutu_filtresi=True,
):
    """Verisetini tarar, benzerlikleri ve filtreleri calistirir ancak dosya kopyalamaz."""
    log_fn = log_fn or (lambda _mesaj: None)
    progress_fn = progress_fn or (lambda _tamamlanan, _toplam: None)
    elenen_cozunurlukler = set(elenen_cozunurlukler or [])
    if hash_onbellegi is None:
        hash_onbellegi = {}

    kok = Path(input_dir)
    dosyalar, splitli_mi = veriseti_resimlerini_bul(kok)
    if not dosyalar:
        raise FileNotFoundError(f"{kok} icinde resim dosyasi bulunamadi.")

    labels_varmi = any(
        etiket_yolunu_bul(yol, kok).is_file() for yol in dosyalar[:100]
    )

    tutulanlar = []
    elenenler = []
    rapor = []
    ornek_elenen_ciftler = []
    islenen = 0
    workers = max(4, (os.cpu_count() or 4) * 2)

    # 1. Çözünürlük, Bozuk Etiket, Aykırı Kutu, Pozlama, Netlik ve pHash Önbellek Ön Denetimi
    def on_denetim(yol):
        if elenen_cozunurlukler:
            w, h = hizli_resim_boyutu(yol)
            res_str = f"{w}x{h}"
            if res_str in elenen_cozunurlukler or f"{w}p" in elenen_cozunurlukler or f"{h}p" in elenen_cozunurlukler:
                return (yol, False, f"Düşük Çözünürlük ({res_str} kullanıcı filtresiyle elendi)", "Düşük Çözünürlük", 0.0)

        etiket_yolu = etiket_yolunu_bul(yol, kok) if labels_varmi else None
        analiz = _etiket_ayrintili_analiz(etiket_yolu) if (etiket_yolu and etiket_yolu.is_file()) else None

        if analiz:
            if bozuk_etiket_filtresi and analiz["durum"] == "bozuk":
                return (yol, False, f"Bozuk etiket dosyası ({analiz['hata_nedeni']})", "Bozuk Etiket", 0.0)
            if aykiri_kutu_filtresi and analiz["durum"] == "gecerli" and analiz.get("aykiri_kutu_sayisi", 0) > 0:
                if analiz["aykiri_kutu_sayisi"] == analiz["kutu_sayisi"]:
                    return (yol, False, f"Tüm etiketler aykırı/hatalı ({analiz['aykiri_nedeni']})", "Aykırı Kutu", 0.0)

        # Gelişmiş Netlik (Genel / RoI) ve Pozlama Kontrolü
        if mutlak_netlik_filtresi or pozlama_filtresi or netlik_filtresi:
            netlik_skoru, pozlama_ok, pozlama_neden = hesapla_gelismis_netlik_ve_pozlama(
                yol,
                etiket_yolu=etiket_yolu,
                roi_odakli=roi_netlik,
                analiz_bilgisi=analiz,
            )
            if pozlama_filtresi and not pozlama_ok:
                return (yol, False, f"Pozlama hatası ({pozlama_neden})", "Pozlama Hatası", netlik_skoru)
            if mutlak_netlik_filtresi and netlik_skoru < min_netlik_esigi:
                return (yol, False, f"Aşırı Bulanık Görsel (Netlik: {netlik_skoru:.1f} < {min_netlik_esigi:.1f})", "Aşırı Bulanık", netlik_skoru)
            
            # Ön taramada pHash'i de hesaplayıp önbelleğe al (Disk I/O ve döngü tekrarını sıfırlar)
            if str(yol) not in hash_onbellegi:
                try:
                    h = phash_hesapla(str(yol))
                    if h is not None:
                        hash_onbellegi[str(yol)] = h
                except Exception:
                    pass

            return (yol, True, None, None, netlik_skoru)

        if str(yol) not in hash_onbellegi:
            try:
                h = phash_hesapla(str(yol))
                if h is not None:
                    hash_onbellegi[str(yol)] = h
            except Exception:
                pass

        return (yol, True, None, None, 0.0)

    gecerli_dosyalar = []
    onceden_hesaplanan_netlik = {}
    toplam_dosya_sayisi = len(dosyalar)
    sayac = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        for yol, gecerli, neden, tur, n_skor in executor.map(on_denetim, dosyalar):
            sayac += 1
            if sayac % 50 == 0 or sayac == toplam_dosya_sayisi:
                # Toplam sürecin ilk %35'i kalite, pozlama ve netlik ön taramasıdır
                progress_fn(int(sayac * 0.35), toplam_dosya_sayisi)
            if not gecerli:
                elenenler.append(yol)
                rapor.append(f"  {yol.name:50s} [ELENDI] {neden}")
                if len(ornek_elenen_ciftler) < 15:
                    ornek_elenen_ciftler.append({
                        "temsilci": None,
                        "elenen": yol,
                        "neden": neden,
                        "tur": tur,
                    })
            else:
                gecerli_dosyalar.append(yol)
                onceden_hesaplanan_netlik[yol] = n_skor

    # Video gruplarini belirle (Roboflow temizlenmis prefix'e ve split'e gore)
    gruplar = defaultdict(list)
    for yol in gecerli_dosyalar:
        pfx = group_prefix(yol.name) if roboflow_isim_duzelt else Path(yol.name).stem
        if splitli_mi:
            try:
                rel = yol.relative_to(kok)
                if len(rel.parts) > 1:
                    pfx = f"{rel.parts[0]}_{pfx}"
            except Exception:
                pass
        gruplar[pfx].append(yol)

    for prefix, grup in gruplar.items():
        grup.sort(key=lambda yol: natural_frame_key(yol.name))
        rapor.append(f"\n=== Video Grubu: {prefix} ({len(grup)} kare) ===")
        grup_baslangici = islenen

        def hash_ilerlemesi(tamamlanan, toplam):
            """Tek bir büyük video grubunun hash ilerlemesini genel ilerlemeye aktarır."""
            if toplam:
                ilerleme = int(toplam_dosya_sayisi * 0.35) + int((grup_baslangici + tamamlanan) * 0.65)
                progress_fn(min(ilerleme, toplam_dosya_sayisi), toplam_dosya_sayisi)

        sonuc = benzerlik_kumelerini_bul_onbellekli(
            grup,
            benzerlik_esigi,
            hash_onbellegi=hash_onbellegi,
            log_fn=log_fn,
            hash_ilerleme_fn=hash_ilerlemesi,
        )

        # O(1) en iyi eslesme haritasi: yol -> (komsu, benzerlik, hamming)
        en_iyi_harita = {}
        for eslesme in sonuc.eslesmeler:
            m1 = en_iyi_harita.get(eslesme.birinci)
            if m1 is None or eslesme.benzerlik > m1[1]:
                en_iyi_harita[eslesme.birinci] = (eslesme.ikinci, eslesme.benzerlik, eslesme.hamming)
            m2 = en_iyi_harita.get(eslesme.ikinci)
            if m2 is None or eslesme.benzerlik > m2[1]:
                en_iyi_harita[eslesme.ikinci] = (eslesme.birinci, eslesme.benzerlik, eslesme.hamming)

        # 1. Coklu kumelerdeki dosyalar icin Netlik skorlarini haritadan al veya hesapla
        coklu_kumeler = [kume for kume in sonuc.kumeler if len(kume) > 1]
        kume_dosyalari = list({y for kume in coklu_kumeler for y in kume})
        netlik_haritasi = {}
        if netlik_filtresi and kume_dosyalari:
            for y in kume_dosyalari:
                if y in onceden_hesaplanan_netlik:
                    netlik_haritasi[y] = onceden_hesaplanan_netlik[y]
            eksikler = [y for y in kume_dosyalari if y not in netlik_haritasi]
            if eksikler:
                with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                    skorlar = list(executor.map(hesapla_netlik_skoru, eksikler))
                    netlik_haritasi.update(dict(zip(eksikler, skorlar)))

        # 2. Her kumenin temsilcisini belirle ve SSIM aday ciftlerini topla
        # Not: Hareketli videolarda ardisik/yakin karelerde (frame farki <= 10) 2-3 piksellik
        # kamera kaymasi SSIM'i yapay olarak dusurdugu icin, ardisik kareler SSIM ile geri
        # kurtarilmaz; SSIM yalnizca birbirinden uzak karelerdeki olasi pHash cakismalarini denetler.
        ssim_esigi = min(0.45, max(0.30, benzerlik_esigi - 0.35))
        aday_ciftler = []
        for kume in coklu_kumeler:
            if netlik_filtresi:
                temsilci = max(kume, key=lambda y: netlik_haritasi.get(y, 0.0))
            else:
                temsilci = kume[0]
            for yol in kume:
                if yol != temsilci:
                    komsu_bilgi = en_iyi_harita.get(yol)
                    if komsu_bilgi and komsu_bilgi[2] <= 1:
                        continue
                    hedef = komsu_bilgi[0] if komsu_bilgi else temsilci
                    frame_farki = abs(natural_frame_key(yol.name) - natural_frame_key(hedef.name))
                    if frame_farki <= 10:
                        continue
                    aday_ciftler.append((yol, hedef))

        # 3. SSIM dogrulamasini tum aday ciftler icin thread havuzunda paralel calistir
        ssim_haritasi = {}
        if ssim_dogrulama and aday_ciftler:
            def _ssim_hesapla(cift):
                return cift, fast_ssim(cift[0], cift[1])

            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
                for cift, skor in executor.map(_ssim_hesapla, aday_ciftler):
                    ssim_haritasi[cift] = skor

        # 4. Sonuclari rapora ekle ve tutulan/elenen listelerini olustur
        for hatali in sonuc.hatali_yollar:
            tutulanlar.append(hatali)
            rapor.append(f"  {hatali.name:50s} [TUTULDU] hash hesaplanamadi")

        for kume in sonuc.kumeler:
            if len(kume) == 1:
                temsilci = kume[0]
                tutulanlar.append(temsilci)
                rapor.append(f"  {temsilci.name:50s} [TUTULDU] tek kare")
                continue

            if netlik_filtresi:
                temsilci = max(kume, key=lambda y: netlik_haritasi.get(y, 0.0))
            else:
                temsilci = kume[0]

            tutulanlar.append(temsilci)
            skor_str = f" (netlik={netlik_haritasi.get(temsilci, 0.0):.1f})" if netlik_filtresi else ""
            rapor.append(
                f"  {temsilci.name:50s} [TUTULDU] temsilci{skor_str} (kume boyutu={len(kume)})"
            )

            for yol in kume:
                if yol == temsilci:
                    continue

                komsu_bilgi = en_iyi_harita.get(yol)
                if komsu_bilgi:
                    komsu, benzerlik, hamming = komsu_bilgi
                    komsu_adi = komsu.name
                    hedef_karsilastirma = komsu
                else:
                    komsu, benzerlik, hamming = None, 0.0, sonuc.hash_uzunlugu
                    komsu_adi = temsilci.name
                    hedef_karsilastirma = temsilci

                if ssim_dogrulama:
                    frame_farki = abs(natural_frame_key(yol.name) - natural_frame_key(hedef_karsilastirma.name))
                    # Ardisik/yakin kareler veya Hamming mesafesi <= 1 olan kareler SSIM ile geri kurtarilmaz
                    if frame_farki <= 10 or (komsu_bilgi and komsu_bilgi[2] <= 1):
                        ssim_skor = 1.0
                    else:
                        ssim_skor = ssim_haritasi.get((yol, hedef_karsilastirma), 1.0)
                    if ssim_skor < ssim_esigi:
                        tutulanlar.append(yol)
                        rapor.append(
                            f"    -> {yol.name:46s} [KORUNDU] SSIM doğrulanamadı (%{ssim_skor * 100:.1f} < %{ssim_esigi * 100:.1f})"
                        )
                        continue

                elenenler.append(yol)
                skor_yol = f", netlik={netlik_haritasi.get(yol, 0.0):.1f}" if netlik_filtresi else ""
                neden = (
                    f"~{komsu_adi} ile %{benzerlik:.1f} benzer "
                    f"(Temsilci netlik={netlik_haritasi.get(temsilci, 0.0):.1f}, bu kare={netlik_haritasi.get(yol, 0.0):.1f})"
                )
                rapor.append(
                    f"    -> {yol.name:46s} [ELENDI] ~{komsu_adi} ile "
                    f"%{benzerlik:.1f} benzer (hamming={hamming}{skor_yol})"
                )
                if len(ornek_elenen_ciftler) < 15:
                    ornek_elenen_ciftler.append({
                        "temsilci": temsilci,
                        "elenen": yol,
                        "neden": neden,
                        "tur": "Yakın Kopya / Bulanık",
                    })

        islenen += len(grup)
        ilerleme = int(toplam_dosya_sayisi * 0.35) + int(islenen * 0.65)
        progress_fn(min(ilerleme, toplam_dosya_sayisi), toplam_dosya_sayisi)

    tutulanlar.sort(key=lambda yol: natural_frame_key(yol.name))
    
    # Video bazli istatistikleri derle
    video_istatistikleri = {}
    for prefix, grup in gruplar.items():
        grup_set = set(grup)
        grup_elenen = [yol for yol in elenenler if yol in grup_set]
        video_istatistikleri[prefix] = {
            "toplam": len(grup),
            "elenen": len(grup_elenen),
            "tutulan": len(grup) - len(grup_elenen),
        }

    return {
        "toplam_resim": len(dosyalar),
        "tutulanlar": tutulanlar,
        "elenenler": elenenler,
        "video_istatistikleri": video_istatistikleri,
        "hash_onbellegi": hash_onbellegi,
        "rapor": rapor,
        "ornek_ciftler": ornek_elenen_ciftler,
        "input_dir": kok,
        "labels_varmi": labels_varmi,
        "splitli_mi": splitli_mi,
        "images_dir": kok / "images" if (kok / "images").is_dir() else kok,
        "labels_dir": kok / "labels" if (kok / "labels").is_dir() else kok,
        "alt_klasorlu": splitli_mi or (kok / "images").is_dir(),
    }


def run_dedupe(
    input_dir,
    output_dir,
    benzerlik_esigi,
    log_fn=None,
    progress_fn=None,
    netlik_filtresi=True,
    ssim_dogrulama=True,
    bozuk_etiket_filtresi=True,
    elenen_cozunurlukler=None,
    roboflow_isim_duzelt=True,
    onceden_hesaplanan_analiz=None,
    mutlak_netlik_filtresi=True,
    min_netlik_esigi=18.0,
    roi_netlik=True,
    pozlama_filtresi=True,
    aykiri_kutu_filtresi=True,
):
    """Gorsel benzerlik ve akilli koruma filtreleriyle kopyalari eler ve cikisa yazar."""
    log_fn = log_fn or (lambda _mesaj: None)
    progress_fn = progress_fn or (lambda _tamamlanan, _toplam: None)

    if onceden_hesaplanan_analiz:
        analiz_sonucu = onceden_hesaplanan_analiz
    else:
        analiz_sonucu = analiz_et(
            input_dir,
            benzerlik_esigi,
            log_fn=log_fn,
            progress_fn=progress_fn,
            netlik_filtresi=netlik_filtresi,
            ssim_dogrulama=ssim_dogrulama,
            bozuk_etiket_filtresi=bozuk_etiket_filtresi,
            elenen_cozunurlukler=elenen_cozunurlukler,
            roboflow_isim_duzelt=roboflow_isim_duzelt,
            mutlak_netlik_filtresi=mutlak_netlik_filtresi,
            min_netlik_esigi=min_netlik_esigi,
            roi_netlik=roi_netlik,
            pozlama_filtresi=pozlama_filtresi,
            aykiri_kutu_filtresi=aykiri_kutu_filtresi,
        )

    tutulanlar = analiz_sonucu["tutulanlar"]
    elenenler = analiz_sonucu["elenenler"]
    rapor = analiz_sonucu["rapor"]
    toplam_resim = analiz_sonucu["toplam_resim"]
    kok = Path(analiz_sonucu.get("input_dir", input_dir))

    hedef_kok = Path(output_dir) / "benzersiz"
    # Onceki temizlikten kalan eski/silinmis dosyalarin yeni datasette birikmesini onle
    if hedef_kok.exists():
        try:
            if hedef_kok.resolve() != kok.resolve():
                shutil.rmtree(hedef_kok)
                log_fn(f"[INFO] Önceki temizlik çıktısı sıfırlandı: {hedef_kok}")
        except Exception as exc:
            log_fn(f"[WARN] Önceki çıktı klasörü temizlenemedi ({hedef_kok}): {exc}")
    hedef_kok.mkdir(parents=True, exist_ok=True)

    def kopyala(resim):
        try:
            rel_yol = resim.relative_to(kok)
        except ValueError:
            rel_yol = Path(resim.name)

        if roboflow_isim_duzelt:
            temiz_ad = roboflow_ismi_temizle(resim.name)
            rel_yol = rel_yol.parent / temiz_ad

        hedef_resim = hedef_kok / rel_yol
        hedef_resim.parent.mkdir(parents=True, exist_ok=True)
        if resim.resolve() != hedef_resim.resolve():
            shutil.copy2(resim, hedef_resim)

        etiket_sayisi = 0
        etiket = etiket_yolunu_bul(resim, kok)
        if etiket and etiket.is_file():
            try:
                rel_etiket = etiket.relative_to(kok)
            except ValueError:
                rel_etiket = Path(etiket.name)

            if roboflow_isim_duzelt:
                temiz_etiket_ad = roboflow_ismi_temizle(etiket.name)
                rel_etiket = rel_etiket.parent / temiz_etiket_ad

            hedef_etiket = hedef_kok / rel_etiket
            hedef_etiket.parent.mkdir(parents=True, exist_ok=True)
            if etiket.resolve() != hedef_etiket.resolve():
                shutil.copy2(etiket, hedef_etiket)
            etiket_sayisi = 1

        return 1, etiket_sayisi

    copy_workers = max(4, (os.cpu_count() or 4) * 2)
    kopyalama = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=copy_workers) as executor:
        for i, res in enumerate(executor.map(kopyala, tutulanlar)):
            kopyalama.append(res)
            if progress_fn and (i % 50 == 0 or i == len(tutulanlar) - 1):
                progress_fn(i + 1, len(tutulanlar))

    # Varsa data.yaml dosyasini da kopyala
    data_yaml = kok / "data.yaml"
    if data_yaml.is_file():
        try:
            shutil.copy2(data_yaml, hedef_kok / "data.yaml")
        except Exception:
            pass

    kopyalanan_resim = sum(sonuc[0] for sonuc in kopyalama)
    kopyalanan_etiket = sum(sonuc[1] for sonuc in kopyalama)
    ozet = (
        f"\n{'=' * 50}\nOZET\n{'=' * 50}\n"
        f"Toplam resim         : {toplam_resim}\n"
        f"Tutulan (benzersiz)  : {len(tutulanlar)}\n"
        f"Elenen               : {len(elenenler)}\n"
        f"Kopyalanan resim     : {kopyalanan_resim}\n"
        f"Kopyalanan etiket    : {kopyalanan_etiket}\n"
        f"Benzerlik esigi      : %{benzerlik_esigi * 100:.0f}\n"
        f"Roboflow İsim Temizleme: {'Aktif (Temiz İsimlerle Kaydedildi)' if roboflow_isim_duzelt else 'Kapalı'}\n"
        f"Netlik Filtresi      : {'Aktif' if netlik_filtresi else 'Kapali'}\n"
        f"SSIM Dogrulama       : {'Aktif' if ssim_dogrulama else 'Kapali'}\n"
        f"Bozuk Etiket Filtresi: {'Aktif' if bozuk_etiket_filtresi else 'Kapali'}\n"
        f"Elenen Cozunurlukler : {list(elenen_cozunurlukler) if elenen_cozunurlukler else 'Yok'}\n"
    )
    rapor.append(ozet)
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    rapor_yolu = Path(output_dir) / "rapor.txt"
    rapor_yolu.write_text("\n".join(rapor), encoding="utf-8")
    log_fn(ozet)
    log_fn(f"Rapor: {rapor_yolu}")
    return len(tutulanlar), len(elenenler), kopyalanan_resim
