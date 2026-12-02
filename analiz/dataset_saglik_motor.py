"""YOLO dataset saglik olcumlerini arayuzden bagimsiz hesaplayan motor."""

import concurrent.futures
import shutil
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from ortak.iou import bbox_iou_cxcywh
from ortak.sabitler import RESIM_UZANTILARI

try:
    from PIL import Image
except ImportError:
    Image = None

SPLIT_ADAYLARI = ("train", "valid", "val", "test")


@dataclass(frozen=True)
class EtiketOlcumu:
    cx: tuple
    cy: tuple
    w: tuple
    h: tuple
    abs_w: tuple
    abs_h: tuple
    siniflar: frozenset
    sinif_listesi: tuple
    gecersiz: int
    iou_hatali: bool


@dataclass(frozen=True)
class SplitSaglik:
    ad: str
    cx: np.ndarray
    cy: np.ndarray
    w: np.ndarray
    h: np.ndarray
    abs_w: np.ndarray
    abs_h: np.ndarray
    siniflar: frozenset
    sinif_dizisi: np.ndarray
    goruntu_sayisi: int
    bos_etiket: int
    eksik_etiket: int
    gecersiz_kutu: int
    h_hist: np.ndarray
    s_hist: np.ndarray
    v_hist: np.ndarray
    img_w: np.ndarray
    img_h: np.ndarray
    blur: np.ndarray
    iou_hatali_resimler: tuple
    nesne_sayilari: np.ndarray


@dataclass(frozen=True)
class DatasetSaglikSonucu:
    dataset: Path
    splitler: dict

    def birlestir(self, alan):
        diziler = [getattr(split, alan) for split in self.splitler.values()]
        return np.concatenate(diziler) if diziler else np.array([])

    @property
    def goruntu_sayisi(self):
        return sum(split.goruntu_sayisi for split in self.splitler.values())

    @property
    def bos_etiket(self):
        return sum(split.bos_etiket for split in self.splitler.values())

    @property
    def eksik_etiket(self):
        return sum(split.eksik_etiket for split in self.splitler.values())

    @property
    def gecersiz_kutu(self):
        return sum(split.gecersiz_kutu for split in self.splitler.values())


def etiket_icerigini_coz(icerik, img_w=640, img_h=640, iou_esigi=0.90):
    """YOLO metnini kutu olcumlerine ve ayni sinif IoU hatasina cevirir."""
    cxler, cyler, genislikler, yukseklikler = [], [], [], []
    mutlak_genislikler, mutlak_yukseklikler = [], []
    siniflar, sinif_kutulari = set(), {}
    sinif_listesi = []
    gecersiz = 0
    for satir in (icerik or "").splitlines():
        parcalar = satir.split()
        if len(parcalar) < 5:
            continue
        try:
            sinif = int(parcalar[0])
            cx, cy, w, h = map(float, parcalar[1:5])
        except ValueError:
            continue
        if not (0 <= cx <= 1 and 0 <= cy <= 1 and 0 < w <= 1 and 0 < h <= 1):
            gecersiz += 1
            continue
        cxler.append(cx)
        cyler.append(cy)
        genislikler.append(w)
        yukseklikler.append(h)
        mutlak_genislikler.append(w * img_w)
        mutlak_yukseklikler.append(h * img_h)
        siniflar.add(sinif)
        sinif_listesi.append(sinif)
        sinif_kutulari.setdefault(sinif, []).append((cx, cy, w, h))

    iou_hatali = any(
        bbox_iou_cxcywh(kutular[i], kutular[j]) > iou_esigi
        for kutular in sinif_kutulari.values()
        for i in range(len(kutular))
        for j in range(i + 1, len(kutular))
    )
    return EtiketOlcumu(
        tuple(cxler), tuple(cyler), tuple(genislikler), tuple(yukseklikler),
        tuple(mutlak_genislikler), tuple(mutlak_yukseklikler),
        frozenset(siniflar), tuple(sinif_listesi), gecersiz, iou_hatali,
    )


def _resim_boyutu_al(resim_yolu):
    """Gorsel boyutunu (w, h) piksel acmadan cok hizli (0.1ms) okur."""
    if Image is not None:
        try:
            with Image.open(resim_yolu) as pil_resim:
                return pil_resim.size
        except Exception:
            pass
    try:
        veri = np.fromfile(str(resim_yolu), np.uint8)
        resim = cv2.imdecode(veri, cv2.IMREAD_UNCHANGED)
        if resim is not None:
            h, w = resim.shape[:2]
            return w, h
    except Exception:
        pass
    return 640, 640


def _renk_ve_blur_olcumleri(resim_yolu):
    """Orneklem icin netlik (Laplacian) ve HSV histogramlarini hesaplar."""
    blur = 0.0
    h_hist = np.zeros(180, dtype=np.int64)
    s_hist = np.zeros(256, dtype=np.int64)
    v_hist = np.zeros(256, dtype=np.int64)
    try:
        veri = np.fromfile(str(resim_yolu), np.uint8)
        resim = cv2.imdecode(veri, cv2.IMREAD_COLOR)
        if resim is not None:
            gri = cv2.cvtColor(resim, cv2.COLOR_BGR2GRAY)
            blur = float(cv2.Laplacian(gri, cv2.CV_32F).var())
            kucuk = cv2.resize(resim, (100, 100), interpolation=cv2.INTER_AREA)
            hsv = cv2.cvtColor(kucuk, cv2.COLOR_BGR2HSV)
            h_hist = np.histogram(hsv[:, :, 0], bins=180, range=(0, 180))[0]
            s_hist = np.histogram(hsv[:, :, 1], bins=256, range=(0, 256))[0]
            v_hist = np.histogram(hsv[:, :, 2], bins=256, range=(0, 256))[0]
    except Exception:
        pass
    return blur, h_hist, s_hist, v_hist


def _etiket_dosyasi_bul(resim_yolu, etiket_dizini, split_dir):
    """Verilen resim icin en uygun YOLO etiket yolunu bulur."""
    stem = resim_yolu.stem
    for ext in (".txt", ".TXT"):
        t1 = etiket_dizini / f"{stem}{ext}"
        if t1.is_file():
            return t1
    for ext in (".txt", ".TXT"):
        t2 = resim_yolu.parent / f"{stem}{ext}"
        if t2.is_file():
            return t2
    if resim_yolu.parent.name.lower() in ("images", "img", "imgs"):
        for ext in (".txt", ".TXT"):
            t3 = resim_yolu.parent.parent / "labels" / f"{stem}{ext}"
            if t3.is_file():
                return t3
    for ext in (".txt", ".TXT"):
        t4 = split_dir / "labels" / f"{stem}{ext}"
        if t4.is_file():
            return t4
    return None


def _resmi_isle(resim, etiket_dizini, split_dir, orneklem_mi, iou_esigi=0.90):
    etiket = _etiket_dosyasi_bul(resim, etiket_dizini, split_dir)
    eksik = int(etiket is None)
    icerik = None
    if etiket is not None:
        try:
            icerik = etiket.read_text(encoding="utf-8", errors="ignore").strip()
        except OSError:
            icerik = None
    bos = int(not eksik and not icerik)

    img_w, img_h = _resim_boyutu_al(resim)
    etiket_olcumu = etiket_icerigini_coz(icerik, img_w, img_h, iou_esigi=iou_esigi)

    blur = 0.0
    h_hist = None
    s_hist = None
    v_hist = None
    if orneklem_mi:
        blur, h_hist, s_hist, v_hist = _renk_ve_blur_olcumleri(resim)

    return resim, etiket_olcumu, bos, eksik, img_w, img_h, blur, h_hist, s_hist, v_hist


def split_yukle(split_dir, ad="genel", log_fn=None, iou_esigi=0.90):
    """Bir splitteki gorsel, etiket, renk ve kalite olcumlerini toplar."""
    log_fn = log_fn or (lambda _mesaj: None)
    split_dir = Path(split_dir)

    resim_dizini = None
    for aday_ad in ("images", "Images", "IMAGES", "img", "imgs"):
        d = split_dir / aday_ad
        if d.is_dir():
            resim_dizini = d
            break
    if resim_dizini is None:
        resim_dizini = split_dir

    etiket_dizini = None
    for aday_ad in ("labels", "Labels", "LABELS", "txt"):
        d = split_dir / aday_ad
        if d.is_dir():
            etiket_dizini = d
            break
    if etiket_dizini is None:
        if split_dir.name.lower() in ("images", "img", "imgs") and (split_dir.parent / "labels").is_dir():
            etiket_dizini = split_dir.parent / "labels"
        else:
            etiket_dizini = split_dir

    resimler = sorted(
        yol for yol in resim_dizini.iterdir()
        if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI
    ) if resim_dizini.exists() else []

    if not resimler and split_dir != resim_dizini and split_dir.exists():
        resimler = sorted(
            yol for yol in split_dir.iterdir()
            if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI
        )

    if not resimler and resim_dizini.exists():
        alt_resimler = []
        for uzanti in RESIM_UZANTILARI:
            alt_resimler.extend(resim_dizini.glob(f"*{uzanti}"))
            alt_resimler.extend(resim_dizini.glob(f"*{uzanti.upper()}"))
        resimler = sorted(set(alt_resimler))

    toplam_resim = len(resimler)
    if toplam_resim == 0:
        return SplitSaglik(
            ad, np.array([]), np.array([]), np.array([]), np.array([]),
            np.array([]), np.array([]), frozenset(),
            0, 0, 0, 0,
            np.zeros(180, dtype=np.int64), np.zeros(256, dtype=np.int64), np.zeros(256, dtype=np.int64),
            np.array([]), np.array([]), np.array([]), (), np.array([]),
        )

    orneklem_limiti = min(300, toplam_resim)
    if toplam_resim <= orneklem_limiti:
        orneklem_set = set(range(toplam_resim))
    else:
        adımlar = np.linspace(0, toplam_resim - 1, orneklem_limiti, dtype=int)
        orneklem_set = set(adımlar)

    is_listesi = [(resimler[i], etiket_dizini, split_dir, i in orneklem_set, iou_esigi) for i in range(toplam_resim)]
    gecici_sonuclar = [None] * toplam_resim

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        future_to_idx = {
            executor.submit(_resmi_isle, *is_tanimi): idx
            for idx, is_tanimi in enumerate(is_listesi)
        }
        for future in concurrent.futures.as_completed(future_to_idx):
            idx = future_to_idx[future]
            try:
                gecici_sonuclar[idx] = future.result()
            except Exception:
                gecici_sonuclar[idx] = (resimler[idx], etiket_icerigini_coz(None, iou_esigi=iou_esigi), 0, 1, 640, 640, 0.0, None, None, None)

    sonuclar = gecici_sonuclar
    olcumler = [sonuc[1] for sonuc in sonuclar]

    def dizi(alan):
        return np.asarray([
            deger for olcum in olcumler for deger in getattr(olcum, alan)
        ])

    blur_degerleri = np.asarray([sonuc[6] for sonuc in sonuclar if sonuc[6] > 0 or sonuc[7] is not None])
    if len(blur_degerleri) == 0:
        blur_degerleri = np.array([100.0])

    h_hists = [sonuc[7] for sonuc in sonuclar if sonuc[7] is not None]
    s_hists = [sonuc[8] for sonuc in sonuclar if sonuc[8] is not None]
    v_hists = [sonuc[9] for sonuc in sonuclar if sonuc[9] is not None]

    h_hist = sum(h_hists, np.zeros(180, dtype=np.int64)) if h_hists else np.zeros(180, dtype=np.int64)
    s_hist = sum(s_hists, np.zeros(256, dtype=np.int64)) if s_hists else np.zeros(256, dtype=np.int64)
    v_hist = sum(v_hists, np.zeros(256, dtype=np.int64)) if v_hists else np.zeros(256, dtype=np.int64)

    return SplitSaglik(
        ad, dizi("cx"), dizi("cy"), dizi("w"), dizi("h"),
        dizi("abs_w"), dizi("abs_h"),
        frozenset().union(*(olcum.siniflar for olcum in olcumler)) if olcumler else frozenset(),
        dizi("sinif_listesi"),
        len(resimler), sum(sonuc[2] for sonuc in sonuclar),
        sum(sonuc[3] for sonuc in sonuclar),
        sum(olcum.gecersiz for olcum in olcumler),
        h_hist, s_hist, v_hist,
        np.asarray([sonuc[4] for sonuc in sonuclar]),
        np.asarray([sonuc[5] for sonuc in sonuclar]),
        blur_degerleri,
        tuple(sonuc[0] for sonuc in sonuclar if sonuc[1].iou_hatali),
        np.asarray([len(sonuc[1].cx) for sonuc in sonuclar]),
    )


def dataset_analiz_et(dataset_path, log_fn=None, iou_esigi=0.90):
    """Splitli veya duz dataset yapisini analiz eder."""
    log_fn = log_fn or (lambda _mesaj: None)
    dataset = Path(dataset_path)
    if not dataset.is_dir():
        raise ValueError("Gecerli bir dataset klasoru secilmelidir.")

    # Buyuk/kucuk harf duyarsiz split tespiti
    mevcut_splitler = []
    for eleman in dataset.iterdir():
        if eleman.is_dir() and eleman.name.lower() in SPLIT_ADAYLARI:
            mevcut_splitler.append((eleman.name.lower(), eleman))
    oncelik = {"train": 0, "valid": 1, "val": 2, "test": 3}
    mevcut_splitler.sort(key=lambda x: oncelik.get(x[0], 99))

    hedefler = [(ad, yol) for ad, yol in mevcut_splitler] if mevcut_splitler else [("genel", dataset)]

    splitler = {}
    for ad, yol in hedefler:
        split = split_yukle(yol, ad, log_fn=log_fn, iou_esigi=iou_esigi)
        if split.goruntu_sayisi > 0:
            splitler[ad] = split
            log_fn(
                f"[Analiz] [{ad.upper():5}] Sonuc -> "
                f"Görsel: {split.goruntu_sayisi:,} | "
                f"Bbox: {len(split.cx):,} | "
                f"Boş: {split.bos_etiket} | "
                f"Eksik: {split.eksik_etiket}"
            )

    if not splitler and hedefler != [("genel", dataset)]:
        log_fn("[Analiz] Split alt klasorlerinde resim bulunamadi, ana klasor taranıyor...")
        genel_split = split_yukle(dataset, "genel", log_fn=log_fn, iou_esigi=iou_esigi)
        if genel_split.goruntu_sayisi > 0:
            splitler["genel"] = genel_split

    sonuc = DatasetSaglikSonucu(dataset, splitler)
    if not sonuc.goruntu_sayisi:
        raise ValueError("Secilen klasorde veya alt klasorlerinde (train/valid/test/images) hicbir gorsel bulunamadi.")
    return sonuc


def iou_hatalarini_tasi(sonuc, hedef_dizin, log_fn=None):
    """IoU > 0.9 olan resim/etiket ciftlerini kullanici secimli hedefe tasir."""
    log_fn = log_fn or (lambda _mesaj: None)
    hedef_dizin = Path(hedef_dizin)
    tasinan = 0
    for ad, split in sonuc.splitler.items():
        kaynak_split = sonuc.dataset if ad == "genel" else sonuc.dataset / ad
        kaynak_labels = kaynak_split / "labels"
        if not kaynak_labels.exists():
            kaynak_labels = kaynak_split
        hedef_images = hedef_dizin / "HATALI" / ad / "images"
        hedef_labels = hedef_dizin / "HATALI" / ad / "labels"
        for resim in split.iou_hatali_resimler:
            etiket = kaynak_labels / f"{resim.stem}.txt"
            try:
                hedef_images.mkdir(parents=True, exist_ok=True)
                hedef_labels.mkdir(parents=True, exist_ok=True)
                if resim.exists():
                    shutil.move(str(resim), str(hedef_images / resim.name))
                if etiket.exists():
                    shutil.move(str(etiket), str(hedef_labels / etiket.name))
                tasinan += 1
            except OSError as hata:
                log_fn(f"[Analiz] {resim.name} tasinamadi: {hata}")
    return tasinan
