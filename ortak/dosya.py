"""Ortak dosya ve dataset klasörü işlemleri."""

import os
import re

from ortak.sabitler import RESIM_UZANTILARI


def klasorleri_dogrula(kok_klasor, olustur=False, labels_zorunlu=False):
    """Dataset içindeki ``images`` ve ``labels`` klasörlerini çözümler."""
    images_alt_klasor = os.path.join(kok_klasor, "images")
    labels_klasor = os.path.join(kok_klasor, "labels")
    if olustur:
        images_klasor = images_alt_klasor
        os.makedirs(images_klasor, exist_ok=True)
        if labels_zorunlu: os.makedirs(labels_klasor, exist_ok=True)
        return images_klasor, labels_klasor if labels_zorunlu else None

    images_klasor = images_alt_klasor if os.path.isdir(images_alt_klasor) else kok_klasor

    if not os.path.isdir(images_klasor): raise ValueError(f"'{kok_klasor}' içinde görüntü klasörü bulunamadı.")
    if labels_zorunlu and not os.path.isdir(labels_klasor): raise ValueError(f"'{kok_klasor}' içinde labels klasörü bulunmalıdır.")
    return images_klasor, labels_klasor if os.path.isdir(labels_klasor) else None


def natural_sort_key(deger):
    """Metindeki sayıları sayısal değerleriyle sıralayan anahtar üretir."""
    return [
        int(parca) if parca.isdigit() else parca.lower()
        for parca in re.split(r"(\d+)", deger)
    ]


def dosya_listesi_al(klasor, uzantilar=RESIM_UZANTILARI):
    """Desteklenen dosya adlarını doğal sıralamayla döndürür. scandir kullanarak hızlı çalışır."""
    if not os.path.isdir(klasor):
        return []
    uzantilar_set = {u.lower() for u in uzantilar}
    dosyalar = []
    try:
        with os.scandir(klasor) as entries:
            for entry in entries:
                if entry.is_file():
                    ext = os.path.splitext(entry.name)[1].lower()
                    if ext in uzantilar_set:
                        dosyalar.append(entry.name)
    except Exception:
        # Geriye dönük uyumluluk
        dosyalar = [
            ad for ad in os.listdir(klasor)
            if os.path.splitext(ad)[1].lower() in uzantilar_set
        ]
    return sorted(dosyalar, key=natural_sort_key)


def paralel_dosya_tara(klasorler, uzantilar=RESIM_UZANTILARI, max_workers=4):
    """Birden çok klasörü aynı anda paralel thread havuzunda tarar."""
    from concurrent.futures import ThreadPoolExecutor

    sonuclar = {}
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        gelecekler = {executor.submit(dosya_listesi_al, k, uzantilar): k for k in klasorler}
        for gelecek in gelecekler:
            k = gelecekler[gelecek]
            try:
                sonuclar[k] = gelecek.result()
            except Exception:
                sonuclar[k] = []
    return sonuclar



def resim_bul(dizin, stem, uzantilar=RESIM_UZANTILARI):
    """Verilen uzantısız ada karşılık gelen ilk görsel yolunu döndürür."""
    for uzanti in uzantilar:
        yol = os.path.join(dizin, stem + uzanti)
        if os.path.exists(yol): return yol
    return None


def yolo_etiket_yolu(resim_yolu, paralel_etiket_ara=True):
    """Gorselin `labels` altindaki veya yanindaki YOLO etiket yolunu cozer."""
    from pathlib import Path

    resim = Path(resim_yolu)
    parcalar = list(resim.parts)
    if "images" in parcalar:
        parcalar[parcalar.index("images")] = "labels"
        return Path(*parcalar).with_suffix(".txt")
    paralel = resim.parent.parent / "labels" / f"{resim.stem}.txt"
    if paralel_etiket_ara and paralel.exists(): return paralel
    return resim.with_suffix(".txt")
