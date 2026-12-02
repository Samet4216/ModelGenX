"""Frame sayılarını video/kaynak splitleri ve kişi kotalarına göre planlayan saf yardımcılar."""

from ortak.sabitler import SPLIT_ISIMLERI


def kisi_kotalari_hesapla(toplam, secili_kisiler, kisi_agirliklari):
    """Toplam frame sayısını seçili kişilere ağırlıklarına göre tam olarak paylaştırır."""
    toplam = max(0, int(toplam))
    if not secili_kisiler:
        return {}

    agirliklar = [
        max(0.0, float((kisi_agirliklari or {}).get(kisi, 1.0)))
        for kisi in secili_kisiler
    ]
    toplam_agirlik = sum(agirliklar)
    if toplam_agirlik <= 0:
        agirliklar = [1.0] * len(secili_kisiler)
        toplam_agirlik = float(len(secili_kisiler))

    ham_paylar = [toplam * agirlik / toplam_agirlik for agirlik in agirliklar]
    kotalar = [int(pay) for pay in ham_paylar]
    kalan = toplam - sum(kotalar)
    if kalan > 0:
        sira = sorted(
            range(len(secili_kisiler)),
            key=lambda index: (-(ham_paylar[index] - kotalar[index]), index),
        )
        for index in sira[:kalan]:
            kotalar[index] += 1
    return dict(zip(secili_kisiler, kotalar))


def video_hedeflerini_planla(video_planlari, secili_kisiler, kisi_agirliklari):
    """Kaynakları sırayla gezerek kişilerin kotalarını doldurur; eksik kalanı sıradaki kaynaktan tamamlar."""
    planlar = [(yol, split, max(0, int(adet))) for yol, split, adet in video_planlari]
    toplam = sum(adet for _yol, _split, adet in planlar)
    if not secili_kisiler:
        return [
            (yol, [("images", adet, SPLIT_ISIMLERI.get(split, "train"))] if adet > 0 else [])
            for yol, split, adet in planlar
        ]

    kotalar = kisi_kotalari_hesapla(toplam, secili_kisiler, kisi_agirliklari)
    kisi_index = 0
    sonuc = []
    for yol, split, adet in planlar:
        hedefler = []
        kalan = adet
        split_adi = SPLIT_ISIMLERI.get(split, "train")
        while kalan > 0 and kisi_index < len(secili_kisiler):
            kisi = secili_kisiler[kisi_index]
            verilecek = min(kalan, kotalar[kisi])
            if verilecek > 0:
                hedefler.append((kisi, verilecek, split_adi))
                kalan -= verilecek
                kotalar[kisi] -= verilecek
            if kotalar[kisi] <= 0:
                kisi_index += 1
        if kalan > 0:
            hedefler.append(("images", kalan, split_adi))
        sonuc.append((yol, hedefler))
    return sonuc
