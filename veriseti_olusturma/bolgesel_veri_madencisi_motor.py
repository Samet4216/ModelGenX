"""10×10 bölge kurallarıyla YOLO sonuçlarından örnek seçen motor."""

import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
import cv2
from ortak.bolge import bolge_kontrol_10x10
from ortak.dosya import dosya_listesi_al, klasorleri_dogrula
from ortak.gorsel import guvenli_resim_oku
from ortak.iou import iou_hesapla
from ortak.log import gunluk_yaz

@dataclass(frozen=True)
class MadenciAyarlari:
    min_guven: float = 0.0
    max_guven: float = 0.5
    imgsz: int = 0
    kutusuz_goster: bool = False
    kayit_modu: str = "manuel"
    etiket_modu: str = "yok"
    aktif_bolgeler: frozenset = frozenset()
    yasakli_bolgeler: frozenset = frozenset()
    oncelik: str = "yesil"

@dataclass(frozen=True)
class Tespit:
    guven: float
    xyxy: tuple
    sinif: int
    xywhn: tuple

@dataclass(frozen=True)
class KareKarari:
    karar: str
    tespitler: tuple
    hic_tespit_yok: bool
    yesil: bool
    kirmizi: bool
    gri: bool

def tespitleri_coz(sonuc, min_guven, max_guven, iou_esigi=0.35):
    adaylar = []
    tum_kutular = list(sonuc.boxes)
    for kutu in tum_kutular:
        guven = float(kutu.conf.item())
        if min_guven <= guven < max_guven:
            adaylar.append(Tespit(
                guven, tuple(float(x) for x in kutu.xyxy[0].tolist()),
                int(kutu.cls.item()), tuple(float(x) for x in kutu.xywhn[0].tolist()),
            ))
    secilenler = []
    for aday in sorted(adaylar, key=lambda oge: oge.guven, reverse=True):
        if all(iou_hesapla(aday.xyxy, secili.xyxy) <= iou_esigi for secili in secilenler): secilenler.append(aday)
    return tuple(secilenler), not tum_kutular

def kare_karari(tespitler, hic_tespit_yok, genislik, yukseklik, ayarlar):
    yesil = kirmizi = gri = False
    for tespit in tespitler:
        x1, y1, x2, y2 = tespit.xyxy
        normalize = (x1 / genislik, y1 / yukseklik, x2 / genislik, y2 / yukseklik)
        bu_yesil = bool(ayarlar.aktif_bolgeler) and bolge_kontrol_10x10(
            *normalize, ayarlar.aktif_bolgeler)
        bu_kirmizi = bool(ayarlar.yasakli_bolgeler) and bolge_kontrol_10x10(
            *normalize, ayarlar.yasakli_bolgeler)
        yesil |= bu_yesil
        kirmizi |= bu_kirmizi
        gri |= not bu_yesil and not bu_kirmizi
    if ayarlar.oncelik == "kirmizi": karar = "atla" if kirmizi else ("kaydet" if yesil else "sor")
    else: karar = "kaydet" if yesil else ("atla" if kirmizi else "sor")
    if karar == "sor" and hic_tespit_yok and not ayarlar.kutusuz_goster: karar = "atla"
    return KareKarari(karar, tuple(tespitler), hic_tespit_yok, yesil, kirmizi, gri)

def etiket_metni(tespitler, etiket_modu):
    if etiket_modu != "yolo": return ""
    return "\n".join(
        f"{tespit.sinif} {tespit.xywhn[0]:.6f} {tespit.xywhn[1]:.6f} "
        f"{tespit.xywhn[2]:.6f} {tespit.xywhn[3]:.6f}"
        for tespit in tespitler)

def _kaydet(kaynak, hedef_resim, hedef_etiket=None, etiket=""):
    kaynak, hedef_resim = Path(kaynak), Path(hedef_resim)
    try:
        if kaynak.resolve() == hedef_resim.resolve(): return False
        hedef_resim.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(kaynak, hedef_resim)
        if hedef_etiket:
            hedef_etiket = Path(hedef_etiket)
            hedef_etiket.parent.mkdir(parents=True, exist_ok=True)
            hedef_etiket.write_text(etiket, encoding="utf-8")
        return True
    except OSError: return False

def _gosterim_hazirla(resim, karar, ayarlar, index, toplam, kaydedilen):
    gorunum = resim.copy()
    yukseklik, genislik = resim.shape[:2]
    katman = gorunum.copy()
    adim_x, adim_y = genislik / 10, yukseklik / 10
    for sira in range(1, 10):
        cv2.line(katman, (int(sira * adim_x), 0), (int(sira * adim_x), yukseklik),
                 (200, 200, 200), 1)
        cv2.line(katman, (0, int(sira * adim_y)), (genislik, int(sira * adim_y)),
                 (200, 200, 200), 1)
    genislet_x, genislet_y = int(genislik * 0.02), int(yukseklik * 0.02)
    for bolgeler, renk in ((ayarlar.aktif_bolgeler, (0, 200, 100)),
                           (ayarlar.yasakli_bolgeler, (0, 0, 255))):
        for satir, sutun in bolgeler:
            cv2.rectangle(
                katman,
                (max(0, int(sutun * adim_x) - genislet_x),
                 max(0, int(satir * adim_y) - genislet_y)),
                (min(genislik, int((sutun + 1) * adim_x) + genislet_x),
                 min(yukseklik, int((satir + 1) * adim_y) + genislet_y)),
                renk, -1,)
    cv2.addWeighted(katman, 0.12, gorunum, 0.88, 0, gorunum)
    for tespit in karar.tespitler:
        x1, y1, x2, y2 = map(int, tespit.xyxy)
        cv2.rectangle(gorunum, (x1, y1), (x2, y2), (0, 165, 255), 2)
        cv2.putText(gorunum, f"{tespit.guven:.2f}", (x1, max(y1 - 5, 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 165, 255), 2)
    oran = min(1280 / genislik, 900 / yukseklik)
    gorunum = cv2.resize(gorunum, (int(genislik * oran), int(yukseklik * oran)))
    cv2.putText(gorunum, "A=Kaydet | D=Gec | Q=Cikis", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
    cv2.putText(gorunum, f"Ilerleme: {index}/{toplam} | Kaydedilen: {kaydedilen}",
                (20, 78), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)
    return gorunum

def bolgesel_madenciyi_calistir(kaynak, model_yolu, cikis, ayarlar, parent=None):
    """Klasörü veya video dosyasını tarar; bölge kararına ve kayıt moduna göre örnekleri ayırır."""
    import torch
    from ultralytics import YOLO

    kaynak_path = Path(kaynak)
    is_video = kaynak_path.is_file() and kaynak_path.suffix.lower() in (
        ".mp4", ".avi", ".mov", ".mkv", ".webm", ".flv", ".ts"
    )

    cikis_ana = Path(cikis) / "cikis"
    images, labels = cikis_ana / "images", cikis_ana / "labels"
    kararsiz_images = cikis_ana / "kararsiz_images"
    kararsiz_labels = cikis_ana / "kararsiz_labels"
    images.mkdir(parents=True, exist_ok=True)
    if ayarlar.etiket_modu != "yok": labels.mkdir(parents=True, exist_ok=True)
    if ayarlar.kayit_modu == "otomatik":
        kararsiz_images.mkdir(parents=True, exist_ok=True)
        if ayarlar.etiket_modu != "yok": kararsiz_labels.mkdir(parents=True, exist_ok=True)

    model = YOLO(model_yolu)

    if is_video:
        # Video Madencilik Akışı
        cap = cv2.VideoCapture(str(kaynak_path))
        toplam_kare = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
        gunluk_yaz(parent, f"[BİLGİ] Video taranıyor: {kaynak_path.name} ({toplam_kare} kare)")
        kaydedilen = gosterilen = taranan = 0
        kullanici_cikti = False
        kare_idx = 0
        base_stem = kaynak_path.stem

        try:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                kare_idx += 1
                taranan = kare_idx

                with torch.inference_mode():
                    infer_kwargs = {
                        "verbose": False,
                        "conf": 0.01,
                        "half": torch.cuda.is_available(),
                    }
                    if ayarlar.imgsz and ayarlar.imgsz > 0:
                        infer_kwargs["imgsz"] = ayarlar.imgsz
                    sonuclar = model(frame, **infer_kwargs)

                if not sonuclar:
                    continue

                sonuc = sonuclar[0]
                tespitler, bos = tespitleri_coz(sonuc, ayarlar.min_guven, ayarlar.max_guven)
                karar = kare_karari(tespitler, bos, frame.shape[1], frame.shape[0], ayarlar)
                if karar.karar == "atla":
                    continue

                etiket = etiket_metni(tespitler, ayarlar.etiket_modu)
                ad_dosya = f"{base_stem}_kare_{kare_idx:06d}.jpg"
                resim_hedef = images / ad_dosya
                etiket_yolu = labels / f"{base_stem}_kare_{kare_idx:06d}.txt" if ayarlar.etiket_modu != "yok" else None

                if karar.karar == "kaydet" and ayarlar.kayit_modu in ("otomatik", "yari_otomatik"):
                    cv2.imwrite(str(resim_hedef), frame)
                    if etiket_yolu:
                        etiket_yolu.parent.mkdir(parents=True, exist_ok=True)
                        etiket_yolu.write_text(etiket, encoding="utf-8")
                    kaydedilen += 1
                    continue

                if karar.karar == "sor" and ayarlar.kayit_modu == "otomatik":
                    cv2.imwrite(str(kararsiz_images / ad_dosya), frame)
                    if ayarlar.etiket_modu != "yok":
                        kararsiz_etiket = kararsiz_labels / f"{base_stem}_kare_{kare_idx:06d}.txt"
                        kararsiz_etiket.parent.mkdir(parents=True, exist_ok=True)
                        kararsiz_etiket.write_text(etiket, encoding="utf-8")
                    continue

                gosterilen += 1
                cv2.imshow("Bolgesel Veri Madencisi", _gosterim_hazirla(
                    frame, karar, ayarlar, kare_idx, toplam_kare or kare_idx, kaydedilen
                ))
                while True:
                    tus = cv2.waitKey(0) & 0xFF
                    if tus in (ord("q"), ord("Q")):
                        kullanici_cikti = True
                        break
                    if tus in (ord("a"), ord("A")):
                        cv2.imwrite(str(resim_hedef), frame)
                        if etiket_yolu:
                            etiket_yolu.parent.mkdir(parents=True, exist_ok=True)
                            etiket_yolu.write_text(etiket, encoding="utf-8")
                        kaydedilen += 1
                        break
                    if tus in (ord("d"), ord("D")):
                        break
                if kullanici_cikti:
                    break
        finally:
            cap.release()
            cv2.destroyAllWindows()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()

        sonuc_bilgi = {"taranan": taranan, "gosterilen": gosterilen, "kaydedilen": kaydedilen}
        gunluk_yaz(parent, f"[OK] Video madenciliği tamamlandı: {sonuc_bilgi}")
        return sonuc_bilgi

    # Klasör Madencilik Akışı
    kaynak_images, _ = klasorleri_dogrula(kaynak, olustur=False, labels_zorunlu=False)
    if Path(kaynak_images).resolve() == cikis_ana.resolve(): raise ValueError("Kaynak ve çıkış klasörü aynı olamaz.")
    images, labels = cikis_ana / "images", cikis_ana / "labels"
    kararsiz_images = cikis_ana / "kararsiz_images"
    kararsiz_labels = cikis_ana / "kararsiz_labels"
    images.mkdir(parents=True, exist_ok=True)
    if ayarlar.etiket_modu != "yok": labels.mkdir(parents=True, exist_ok=True)
    if ayarlar.kayit_modu == "otomatik":
        kararsiz_images.mkdir(parents=True, exist_ok=True)
        if ayarlar.etiket_modu != "yok": kararsiz_labels.mkdir(parents=True, exist_ok=True)

    model = YOLO(model_yolu)
    dosyalar = dosya_listesi_al(kaynak_images)
    gunluk_yaz(parent, f"[BİLGİ] {len(dosyalar)} resim taranıyor.")
    kaydedilen = gosterilen = taranan = 0
    kullanici_cikti = False
    yazma_gorevleri = []
    try:
        with ThreadPoolExecutor(max_workers=min(8, max(1, len(dosyalar)))) as havuz:
            for baslangic in range(0, len(dosyalar), 4):
                adlar = dosyalar[baslangic:baslangic + 4]
                resimler = list(havuz.map(
                    lambda ad: guvenli_resim_oku(str(Path(kaynak_images) / ad)), adlar
                ))
                gecerli = [(ad, resim) for ad, resim in zip(adlar, resimler) if resim is not None]
                if not gecerli: continue
                with torch.inference_mode():
                    infer_kwargs = {
                        "verbose": False,
                        "conf": 0.01,
                        "half": torch.cuda.is_available(),
                    }
                    if ayarlar.imgsz and ayarlar.imgsz > 0:
                        infer_kwargs["imgsz"] = ayarlar.imgsz
                    sonuclar = model([oge[1] for oge in gecerli], **infer_kwargs)
                for ad, resim, sonuc in zip(
                    (oge[0] for oge in gecerli), (oge[1] for oge in gecerli), sonuclar
                ):
                    index = baslangic + adlar.index(ad) + 1
                    taranan = index
                    tespitler, bos = tespitleri_coz(
                        sonuc, ayarlar.min_guven, ayarlar.max_guven)
                    karar = kare_karari(
                        tespitler, bos, resim.shape[1], resim.shape[0], ayarlar)
                    if karar.karar == "atla": continue
                    etiket = etiket_metni(tespitler, ayarlar.etiket_modu)
                    etiket_yolu = labels / f"{Path(ad).stem}.txt" if ayarlar.etiket_modu != "yok" else None
                    kaynak_yolu = Path(kaynak_images) / ad
                    if (karar.karar == "kaydet"
                            and ayarlar.kayit_modu in ("otomatik", "yari_otomatik")):
                        yazma_gorevleri.append(havuz.submit(
                            _kaydet, kaynak_yolu, images / ad, etiket_yolu, etiket
                        ))
                        continue
                    if karar.karar == "sor" and ayarlar.kayit_modu == "otomatik":
                        kararsiz_etiket = (kararsiz_labels / f"{Path(ad).stem}.txt"
                                           if ayarlar.etiket_modu != "yok" else None)
                        yazma_gorevleri.append(havuz.submit(
                            _kaydet, kaynak_yolu, kararsiz_images / ad,
                            kararsiz_etiket, etiket,
                        ))
                        continue
                    gosterilen += 1
                    cv2.imshow("Bolgesel Veri Madencisi", _gosterim_hazirla(
                        resim, karar, ayarlar, index, len(dosyalar), kaydedilen
                    ))
                    while True:
                        tus = cv2.waitKey(0) & 0xFF
                        if tus in (ord("q"), ord("Q")):
                            kullanici_cikti = True
                            break
                        if tus in (ord("a"), ord("A")):
                            kaydedilen += int(_kaydet(
                                kaynak_yolu, images / ad, etiket_yolu, etiket
                            ))
                            break
                        if tus in (ord("d"), ord("D")): break
                    if kullanici_cikti: break
                if kullanici_cikti: break
            kaydedilen += sum(bool(gorev.result()) for gorev in yazma_gorevleri)
    finally:
        cv2.destroyAllWindows()
        if torch.cuda.is_available(): torch.cuda.empty_cache()
    sonuc = {"taranan": taranan, "gosterilen": gosterilen,
             "kaydedilen": kaydedilen}
    gunluk_yaz(parent, f"[OK] Tamamlandı: {sonuc}")
    return sonuc
