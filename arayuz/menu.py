"""Menü JSON verisi üzerinde çalışan, arayüzden bağımsız yardımcılar."""

import json


def menu_ogelerini_dolas(menu_data):
    """Kategori ve yardımcı araçlardaki bütün menü öğelerini sırayla üretir."""
    for kategori in menu_data.get("categories", []): yield from kategori.get("items", [])


def menu_ogesi_bul(menu_data, metin):
    """Görünen metni eşleşen menü öğesini döndürür."""
    for oge in menu_ogelerini_dolas(menu_data):
        if oge.get("text") == metin: return oge
    return None


def menuyu_yukle(dosya_yolu):
    """Menü JSON dosyasını yükler; dosya yoksa boş menü döndürür."""
    if not dosya_yolu.exists(): return {"categories": []}
    with dosya_yolu.open("r", encoding="utf-8") as dosya: return json.load(dosya)
