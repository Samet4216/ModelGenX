"""POYRAZ Veri Seti Sürümleme & Değişiklik Günlüğü (Manifest) Yöneticisi."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


def manifest_yolu(dataset_yolu: str | Path) -> Path:
    return Path(dataset_yolu) / "dataset_manifest.json"


def manifest_oku(dataset_yolu: str | Path) -> Dict[str, Any]:
    """Veri setinin sürüm manifest dosyasını okur, yoksa otomatik varsayılan oluşturur."""
    m_path = manifest_yolu(dataset_yolu)
    d_path = Path(dataset_yolu)
    
    if m_path.is_file():
        try:
            with open(m_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    # Otomatik varsayılan manifest
    return {
        "dataset_adi": d_path.name,
        "surum": "v1.0",
        "olusturma_tarihi": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "son_guncelleme": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "toplam_gorsel": 0,
        "toplam_etiket": 0,
        "aciklama": "POYRAZ Dataset Generator tarafından yönetilmektedir.",
        "gecmis": [
            {
                "tarih": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "surum": "v1.0",
                "islem": "Veri Seti İlk İndeksleme",
                "detay": "Otomatik manifest oluşturuldu.",
            }
        ],
    }


def surum_guncelle(
    dataset_yolu: str | Path,
    islem_adi: str,
    detay: str = "",
    yeni_surum: Optional[str] = None,
    ekstra_metrikler: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Veri setine yapılan bir işlemi tarihlendirerek manifest'e işler ve sürümü artırır."""
    d_path = Path(dataset_yolu)
    if not d_path.exists():
        return {}

    manifest = manifest_oku(d_path)
    eski_surum = manifest.get("surum", "v1.0")

    # Otomatik küçük sürüm artırma (v1.0 -> v1.1)
    if not yeni_surum:
        try:
            if eski_surum.startswith("v") and "." in eski_surum:
                ana, alt = eski_surum[1:].split(".", 1)
                yeni_surum = f"v{ana}.{int(alt) + 1}"
            else:
                yeni_surum = f"{eski_surum}.1"
        except Exception:
            yeni_surum = f"{eski_surum}_guncel"

    simdi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    manifest["surum"] = yeni_surum
    manifest["son_guncelleme"] = simdi

    kayit = {
        "tarih": simdi,
        "surum": yeni_surum,
        "islem": islem_adi,
        "detay": detay,
    }
    if ekstra_metrikler:
        kayit["metrikler"] = ekstra_metrikler
        for k, v in ekstra_metrikler.items():
            if k in ("toplam_gorsel", "toplam_etiket", "silinen_kutu"):
                manifest[k] = v

    manifest.setdefault("gecmis", []).append(kayit)

    m_path = manifest_yolu(d_path)
    with open(m_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return manifest
