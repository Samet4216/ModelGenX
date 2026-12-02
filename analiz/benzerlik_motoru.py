"""Gorsel benzerligi kullanan analiz araclari icin ortak kumeleme motoru."""

import concurrent.futures
import os
from dataclasses import dataclass #sonuçları düzenli veri nesnesi şeklinde saklamaya yarar
from pathlib import Path
import numpy as np
from ortak.phash import KumeBirlestirici, phash_hesapla

@dataclass(frozen=True)
class BenzerlikEslesmesi:
    birinci: Path
    ikinci: Path
    hamming: int #iki hash arasındaki bit farkı
    benzerlik: float #benzerlik yüzdesel olarak

@dataclass(frozen=True)
class BenzerlikSonucu:
    kumeler: tuple
    hatali_yollar: tuple #geçersiz görüntü
    eslesmeler: tuple #benzer görüntü çiftleri
    hash_uzunlugu: int #kullanılan hash in uzunluğu (bit sayısı)

def benzerlik_kumelerini_bul(
    yollar,
    benzerlik_esigi,
    hash_fn=phash_hesapla,
    log_fn=None, #log mesajı
    hash_ilerleme_fn=None, #hash hesaplama ilerleme
):
    """Yollari pHash benzerligine gore baglantili kumelere ayirir."""
    if not 0.0 <= benzerlik_esigi <= 1.0: raise ValueError("Benzerlik esigi 0 ile 1 arasinda olmalidir.")

    log_fn = log_fn or (lambda _mesaj: None)
    hash_ilerleme_fn = hash_ilerleme_fn or (lambda _tamamlanan, _toplam: None)
    yollar = tuple(Path(yol) for yol in yollar)
    if not yollar: return BenzerlikSonucu((), (), (), 0)

    hashler = [None] * len(yollar)
    def hesapla(indeks_yol):
        indeks, yol = indeks_yol
        try: return indeks, hash_fn(str(yol))
        except Exception: return indeks, None

    workers = max(1, (os.cpu_count() or 4) * 2)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        tamamlanan = 0
        for indeks, hash_degeri in executor.map(hesapla, enumerate(yollar)):
            hashler[indeks] = hash_degeri
            tamamlanan += 1
            hash_ilerleme_fn(tamamlanan, len(yollar))

    gecerli = []
    hatali = []
    beklenen_uzunluk = None
    for indeks, hash_degeri in enumerate(hashler):
        if hash_degeri is None:
            hatali.append(yollar[indeks])
            continue
        dizi = np.asarray(hash_degeri, dtype=bool).reshape(-1)
        if beklenen_uzunluk is None: beklenen_uzunluk = len(dizi)
        if not len(dizi) or len(dizi) != beklenen_uzunluk:
            hatali.append(yollar[indeks])
            continue
        gecerli.append((yollar[indeks], dizi))

    if not gecerli: return BenzerlikSonucu((), tuple(hatali), (), 0)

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
    for indeks, (yol, _hash) in enumerate(gecerli): kokler.setdefault(birlestirici.bul(indeks), []).append(yol)
    kumeler = tuple(tuple(kume) for kume in kokler.values())
    log_fn(
        f"{len(gecerli)} gecerli hash, {len(kumeler)} benzerlik kumesi "
        f"ve {len(eslesmeler)} eslesme bulundu.")
    return BenzerlikSonucu(
        kumeler,
        tuple(hatali),
        tuple(eslesmeler),
        hash_uzunlugu,)
