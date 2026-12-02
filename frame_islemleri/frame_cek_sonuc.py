"""Frame çekimi sonrasında ZIP ve Drive kopyasını yönetir."""

import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ortak.config import config


def hedef_klasor_adlari(kisi_hedefleri):
    return sorted({"images" if kisi == "images" else f"{kisi}_{split}"
                   for kisi, _adet, split in kisi_hedefleri})


def benzersiz_cikti_yolu(ana_klasor, drive_hedef=None):
    ana_klasor = Path(ana_klasor)
    drive_hedef = Path(drive_hedef or config.get_drive_hedef())
    sayac = 1
    while True:
        yerel_var = False
        try:
            yerel_var = (ana_klasor / f"POYRAZ_{sayac}").exists()
        except OSError:
            pass

        drive_var = False
        try:
            drive_var = drive_hedef.is_dir() and (drive_hedef / f"POYRAZ_{sayac}").exists()
        except OSError:
            drive_var = False

        if not yerel_var and not drive_var:
            break
        sayac += 1
    return ana_klasor / f"POYRAZ_{sayac}"


def klasorleri_ziple(cikti_yolu, kisi_hedefleri, log=None):
    """Hedef klasörleri ZIP'e çevirir; başarılı ZIP sonrası kaynak klasörü siler."""
    cikti_yolu = Path(cikti_yolu)

    def ziple(ad):
        kaynak = cikti_yolu / ad
        if not kaynak.is_dir(): return None
        shutil.make_archive(str(cikti_yolu / ad), "zip", kaynak)
        shutil.rmtree(kaynak)
        return f"{ad}.zip"

    adlar = hedef_klasor_adlari(kisi_hedefleri)
    with ThreadPoolExecutor(max_workers=min(8, max(1, len(adlar)))) as executor: sonuclar = [sonuc for sonuc in executor.map(ziple, adlar) if sonuc]
    if log:
        for sonuc in sonuclar: log(f"   - {sonuc} tamamlandı.")
    return sonuclar


def drive_aktarimi(cikti_yolu, drive_hedef=None, log=None):
    """Çıktıyı bağlı Drive'a kopyalar."""
    try:
        cikti_yolu = Path(cikti_yolu)
        raw_hedef = drive_hedef or config.get_drive_hedef()
        if not raw_hedef:
            return None
        drive_hedef = Path(raw_hedef)
        if not drive_hedef.parent.exists() or not drive_hedef.parent.is_dir():
            if log: log(f"[UYARI] Google Drive yolu bulunamadı: {drive_hedef}")
            return None
        drive_hedef.mkdir(parents=True, exist_ok=True)
        drive_cikti = drive_hedef / cikti_yolu.name
        if cikti_yolu.resolve() != drive_cikti.resolve():
            if drive_cikti.exists(): shutil.rmtree(drive_cikti)
            shutil.copytree(cikti_yolu, drive_cikti)
        if log: log(f"[DRIVE] Aktarım tamamlandı: {drive_cikti}")
        return drive_cikti
    except Exception as e:
        if log: log(f"[UYARI] Drive aktarımı atlandı/başarısız: {e}")
        return None


def drive_aktarimi_ve_gorev(cikti_yolu, _kisi_hedefleri=None, drive_hedef=None, log=None):
    """Geriye dönük uyumluluk takma adı."""
    return drive_aktarimi(cikti_yolu, drive_hedef=drive_hedef, log=log)
