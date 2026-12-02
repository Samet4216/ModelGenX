"""Frame çıktılarında kişi listesini ve sıradaki hedef klasörü yönetir."""

import json
from pathlib import Path


JSON_PATH = Path(__file__).resolve().parents[1] / "ayarlar_kisiler.json"
VARSAYILAN_KISILER = (
    "Samet", "Meryem", "Hilal", "Muhammet Epli", "Halil İbrahim",
    "Hayrullah", "Battal", "Sümeyye", "Sümeyra", "Elifnur",)


def kisileri_kaydet(kisi_sozlugu, ayar_yolu=JSON_PATH):
    Path(ayar_yolu).write_text(
        json.dumps({"kisiler": kisi_sozlugu}, ensure_ascii=False, indent=4),
        encoding="utf-8",)


def kisileri_yukle(ayar_yolu=JSON_PATH):
    ayar_yolu = Path(ayar_yolu)
    try:
        kisiler = json.loads(ayar_yolu.read_text(encoding="utf-8"))["kisiler"]
        if isinstance(kisiler, dict): return kisiler
    except (OSError, UnicodeError, ValueError, KeyError, TypeError): pass
    kisiler = dict.fromkeys(VARSAYILAN_KISILER, 1.0)
    kisileri_kaydet(kisiler, ayar_yolu)
    return kisiler


class FolderManager:
    """Planlanan kişi/split kotalarına göre sıradaki görsel klasörünü verir."""

    def __init__(self, output_path, kisi_hedefleri):
        self.output_path = Path(output_path)
        self.kisi_hedefleri = list(kisi_hedefleri)
        self.su_anki_kisi_idx = 0
        self.su_anki_kisi_kayit = 0

    def get_current_folder(self):
        kisi_adi, split_adi = "images", "train"
        if self.kisi_hedefleri:
            kisi_adi, hedef, split_adi = self.kisi_hedefleri[self.su_anki_kisi_idx]
            if (
                self.su_anki_kisi_kayit >= hedef
                and self.su_anki_kisi_idx < len(self.kisi_hedefleri) - 1
            ):
                self.su_anki_kisi_idx += 1
                self.su_anki_kisi_kayit = 0
                kisi_adi, _hedef, split_adi = self.kisi_hedefleri[self.su_anki_kisi_idx]

        if kisi_adi in ("images", "varsayilan", "Varsayılan"):
            hedef_klasor = self.output_path / split_adi / "images"
        else:
            hedef_klasor = self.output_path / f"{kisi_adi}_{split_adi}" / "images"
        hedef_klasor.mkdir(parents=True, exist_ok=True)
        return str(hedef_klasor), kisi_adi, split_adi

    def increment(self): self.su_anki_kisi_kayit += 1
