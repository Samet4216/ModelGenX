"""Gorsel benzerligi kullanan analiz araclari icin ortak kumeleme motoru."""
from dataclasses import dataclass
from pathlib import Path
@dataclass(frozen=True)
class BenzerlikEslesmesi:
    birinci: Path
    ikinci: Path
    hamming: int
    benzerlik: float
@dataclass(frozen=True)
class BenzerlikSonucu:
    kumeler: tuple
    hatali_yollar: tuple
    eslesmeler: tuple
    hash_uzunlugu: int
