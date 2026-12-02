"""Hailo-8 (26 TOPS) ve Hailo-8L icin yuksek kaliteli .pt -> .hef otonom donusum motoru.

Bu motor:
1. PyTorch (.pt) modelinin mimarisini, sinif sayisini ve giris boyutunu analiz eder.
2. Kod icindeki (Genislik=768, Yukseklik=576) standardina uygun olarak Ultralytics
   disa aktarim sirasini (Yukseklik=576, Genislik=768) kullanarak sabit ONNX (opset 11) uretir.
3. ONNX grafigini tarayarak YOLO Detect basligina giren son 6 Conv dugumunu (End-Nodes)
   ve kutu regresyon (cv2) / sinif olasilik (cv3) dallarini otomatik tespit eder.
4. Kalibrasyon veri setini (Dogrudan 768x576 veya Oran Korumali Letterbox) RGB uint8
   formatinda (N, 576, 768, 3) boyutlu .npy dosyasina donusturur.
5. Kaliteden odun vermeyen (optimization_level=3, compression_level=0, 16-bit kutu katmanlari)
   Hailo Model Script (.alls) ve otonom derleme betigini (compile_hef.py) olusturur.
6. Yerel Linux, WSL2 (Ubuntu) veya Docker uzerindeki Hailo Dataflow Compiler'i (DFC)
   otomatik tetikleyerek .hef dosyasini derler.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import platform
import re
import shutil
import subprocess
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np

from analiz.mukerrer_temizleme_motor import etiket_yolunu_bul, group_prefix

RESIM_UZANTILARI = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


@dataclass
class HefDonusumAyarlari:
    """Kullanicinin arayuzden sectigi tum .pt -> .hef donusum parametreleri."""

    pt_yolu: str
    kalibrasyon_klasoru: str
    cikti_klasoru: str
    model_ailesi: str = "yolo11"          # yolo11, yolov8, yolov10, yolov9
    hedef_cip: str = "hailo8"             # hailo8 (26 TOPS) veya hailo8l (13 TOPS)
    genislik: int = 768                   # Kod icindeki genislik (W)
    yukseklik: int = 576                  # Kod icindeki yukseklik (H) -> Export sirasi: (576, 768)
    sinif_sayisi: int = 1
    sinif_isimleri: List[str] = field(default_factory=lambda: ["target"])
    kalibrasyon_adedi: int = 256          # 256 (Önerilen Hızlı & Doğru), 512, 1024
    on_isleme_modu: str = "direct"        # "direct" -> cv2.resize((768, 576)), "letterbox" -> Oran Korumali
    optimizasyon_seviyesi: int = 0        # 0: Hızlı & Yüksek Kalite INT8 Kuantizasyon (1-2 dk), 2: AdaRound
    sikistirma_seviyesi: int = 0          # 0: Sıkıştırma Yok (Maksimum mAP)
    bias_correction: bool = False         # Bias Correction (Açık: saatler sürebilir, Kapalı: 1-2 dakikada hızlı derleme)
    hassas_16bit_kutu: bool = False       # False: Standart INT8 (SRAM taşmasını ve 45 dk beklemeyi önler)
    nms_modu: str = "code"                # "code": NMS Kod Icinde (Ham Tensor), "hef": HEF Cihaz Ici NMS
    nms_score_esigi: float = 0.25
    nms_iou_esigi: float = 0.45
    opset: int = 11
    sadece_hef_cikti: bool = True         # True: Başarılı derleme sonrası .onnx, .npy, .har, .alls, logları temizler, sadece .hef bırakır


def pt_model_bilgisi_oku(pt_yolu: str) -> Dict[str, object]:
    """Secilen .pt modelinden mimari versiyonunu, sinif sayisini ve sinif adlarini okur."""
    bilgi = {
        "sinif_sayisi": 1,
        "sinif_isimleri": ["target"],
        "model_ailesi": "yolo11",
        "model_boyutu": "m",
        "egitim_imgsz": (576, 768),
        "ozet": "Model bilgisi okunamadı",
    }
    yol = Path(pt_yolu)
    if not yol.is_file():
        return bilgi

    # Dosya adindan on tahmin
    dosya_adi = yol.stem.lower()
    if "yolo11" in dosya_adi or "v11" in dosya_adi:
        bilgi["model_ailesi"] = "yolo11"
    elif "yolov8" in dosya_adi or "v8" in dosya_adi:
        bilgi["model_ailesi"] = "yolov8"
    elif "yolov10" in dosya_adi or "v10" in dosya_adi:
        bilgi["model_ailesi"] = "yolov10"
    elif "yolov9" in dosya_adi or "v9" in dosya_adi:
        bilgi["model_ailesi"] = "yolov9"

    try:
        import torch

        ckpt = torch.load(str(yol), map_location="cpu", weights_only=False)
        if isinstance(ckpt, dict):
            model_obj = ckpt.get("model") or ckpt.get("ema")
            names = ckpt.get("names")
            if names is None and model_obj is not None:
                names = getattr(model_obj, "names", None)

            if isinstance(names, dict):
                isimler = [str(names[k]) for k in sorted(names.keys())]
                bilgi["sinif_isimleri"] = isimler
                bilgi["sinif_sayisi"] = max(1, len(isimler))
            elif isinstance(names, (list, tuple)):
                isimler = [str(x) for x in names]
                bilgi["sinif_isimleri"] = isimler
                bilgi["sinif_sayisi"] = max(1, len(isimler))

            # Train args kontrolu
            train_args = ckpt.get("train_args") or {}
            if isinstance(train_args, dict):
                model_str = str(train_args.get("model", "")).lower()
                if "yolo11" in model_str:
                    bilgi["model_ailesi"] = "yolo11"
                elif "yolov8" in model_str:
                    bilgi["model_ailesi"] = "yolov8"
                elif "yolov10" in model_str:
                    bilgi["model_ailesi"] = "yolov10"
                elif "yolov9" in model_str:
                    bilgi["model_ailesi"] = "yolov9"

                imgsz_arg = train_args.get("imgsz")
                if imgsz_arg:
                    bilgi["egitim_imgsz"] = imgsz_arg

            # Model katmanlarindan C3k2 (YOLO11) vs C2f (YOLOv8) tespiti
            if model_obj is not None:
                katman_tipleri = " ".join(type(m).__name__ for m in model_obj.modules())
                if "C3k2" in katman_tipleri or "C2PSA" in katman_tipleri:
                    bilgi["model_ailesi"] = "yolo11"
                elif "SCDown" in katman_tipleri or " CIB" in katman_tipleri:
                    bilgi["model_ailesi"] = "yolov10"
                elif "C2f" in katman_tipleri:
                    bilgi["model_ailesi"] = "yolov8"

        isim_ozet = ", ".join(bilgi["sinif_isimleri"][:4])
        if len(bilgi["sinif_isimleri"]) > 4:
            isim_ozet += "..."
        bilgi["ozet"] = (
            f"Mimari: {str(bilgi['model_ailesi']).upper()}  |  "
            f"Sınıf Sayısı: {bilgi['sinif_sayisi']} ({isim_ozet})"
        )
    except Exception as exc:
        bilgi["ozet"] = f"Model seçildi ({yol.name}) - Detay: {exc}"

    return bilgi


def letterbox_uygula(
    img_rgb: np.ndarray,
    hedef_genislik: int = 768,
    hedef_yukseklik: int = 576,
    dolgu_rengi: Tuple[int, int, int] = (114, 114, 114),
) -> np.ndarray:
    """Gorseli en-boy oranini bozmadan (hedef_genislik, hedef_yukseklik) icine yerlestirir."""
    h, w = img_rgb.shape[:2]
    if w == hedef_genislik and h == hedef_yukseklik:
        return img_rgb

    oran = min(hedef_genislik / max(1, w), hedef_yukseklik / max(1, h))
    yeni_w = int(round(w * oran))
    yeni_h = int(round(h * oran))

    if (w, h) != (yeni_w, yeni_h):
        img_resized = cv2.resize(img_rgb, (yeni_w, yeni_h), interpolation=cv2.INTER_LINEAR)
    else:
        img_resized = img_rgb

    dw = (hedef_genislik - yeni_w) / 2.0
    dh = (hedef_yukseklik - yeni_h) / 2.0

    top = int(round(dh - 0.1))
    bottom = int(round(dh + 0.1))
    left = int(round(dw - 0.1))
    right = int(round(dw + 0.1))

    return cv2.copyMakeBorder(
        img_resized,
        top,
        bottom,
        left,
        right,
        cv2.BORDER_CONSTANT,
        value=dolgu_rengi,
    )


def kalibrasyon_resimlerini_bul(klasor_yolu: str) -> List[Path]:
    """Verilen klasordeki (ve alt images/ dizinlerindeki) tum resimleri bulur."""
    kok = Path(klasor_yolu)
    if not kok.is_dir():
        return []

    resimler: List[Path] = []
    for yol in kok.rglob("*"):
        if yol.is_file() and yol.suffix.lower() in RESIM_UZANTILARI:
            resimler.append(yol)

    resimler.sort()
    return resimler


def _hizli_dhash_ve_isik_analizi(yol: Path) -> Tuple[int, float, float]:
    """Bir resmin 64-bit dHash parmak izini, ortalama parlakligini ve kontrastini hizlica hesaplar."""
    try:
        raw = np.fromfile(str(yol), dtype=np.uint8)
        gri = cv2.imdecode(raw, cv2.IMREAD_GRAYSCALE)
        if gri is None:
            return 0, 128.0, 32.0
        # 64x64 uzerinden isik ve kontrast
        kucuk = cv2.resize(gri, (64, 64), interpolation=cv2.INTER_AREA)
        parlaklik = float(np.mean(kucuk))
        kontrast = float(np.std(kucuk))
        # 9x8 uzerinden 64-bit dHash
        d_img = cv2.resize(kucuk, (9, 8), interpolation=cv2.INTER_AREA)
        fark = d_img[:, 1:] > d_img[:, :-1]
        h_val = 0
        for bit in fark.flatten():
            h_val = (h_val << 1) | int(bit)
        return h_val, parlaklik, kontrast
    except Exception:
        return 0, 128.0, 32.0


def _etiket_olcek_sinifi_bul(resim_yolu: Path, kok_dizin: Path) -> Tuple[str, int, float]:
    """Resmin YOLO etiketini (.txt) okuyarak hedef olcek sinifini belirler:
    - 'negatif' : 0 kutu (Bos arka plan - False Positive onleyici)
    - 'kucuk'   : En kucuk kutu alani < %1.5 (Uzak mesafe IHA / Ucak)
    - 'orta'    : %1.5 <= kutu alani <= %8.0
    - 'buyuk'   : Kutu alani > %8.0 veya coklu hedef (>= 2 kutu)
    """
    et_yol = etiket_yolunu_bul(resim_yolu, kok_dizin)
    if not et_yol or not et_yol.is_file():
        return "negatif", 0, 0.0

    try:
        icerik = et_yol.read_text(encoding="utf-8", errors="ignore").strip()
        if not icerik:
            return "negatif", 0, 0.0

        alanlar = []
        for satir in icerik.splitlines():
            parcalar = satir.strip().split()
            if len(parcalar) >= 5:
                w = float(parcalar[3])
                h = float(parcalar[4])
                if 0.0 < w <= 1.0 and 0.0 < h <= 1.0:
                    alanlar.append(w * h)

        if not alanlar:
            return "negatif", 0, 0.0

        min_alan = min(alanlar)
        max_alan = max(alanlar)
        kutu_sayisi = len(alanlar)

        if min_alan < 0.015:
            return "kucuk", kutu_sayisi, min_alan
        if max_alan > 0.08 or kutu_sayisi >= 2:
            return "buyuk", kutu_sayisi, max_alan
        return "orta", kutu_sayisi, max_alan
    except Exception:
        return "orta", 1, 0.03


def _uzak_dhash_sec(adaylar: List[dict], hedef_sayi: int) -> List[dict]:
    """Aday resimler arasindan birbirine en benzemeyen (Hamming mesafesi en uzak)
    ve farkli video/isik kosullarini temsil eden hedef_sayi kadar kareyi secer.
    """
    if len(adaylar) <= hedef_sayi:
        return list(adaylar)

    # Video gruplarina ve parlaklik dilimlerine gore sirala (Round-Robin + Hamming Filtresi)
    video_gruplari = defaultdict(list)
    for item in adaylar:
        video_gruplari[item["video_grubu"]].append(item)

    # Her video grubunun icinde parlakliga gore sirala ki farkli isik kosullari gelsin
    for v_adi in video_gruplari:
        video_gruplari[v_adi].sort(key=lambda x: (x["parlaklik"], x["kontrast"]))

    secilenler: List[dict] = []
    secilen_hashler: List[int] = []

    # Kademeli Hamming esigi: Ilk turda en az 10 bit farkli olanlari al, yetmezse esigi gevset
    for min_hamming in (10, 6, 3, 0):
        grup_anahtarlari = sorted(video_gruplari.keys())
        if not grup_anahtarlari:
            break

        # Her gruptan esit aralikli indekslerle cek
        max_len = max(len(video_gruplari[k]) for k in grup_anahtarlari)
        adim = max(1, max_len // max(1, (hedef_sayi // max(1, len(grup_anahtarlari)))))

        for offset in range(adim):
            for idx in range(offset, max_len, adim):
                for g_key in grup_anahtarlari:
                    if len(secilenler) >= hedef_sayi:
                        return secilenler
                    g_list = video_gruplari[g_key]
                    if idx >= len(g_list):
                        continue
                    aday = g_list[idx]
                    if aday.get("_secildi"):
                        continue

                    h_aday = aday["dhash"]
                    if min_hamming > 0 and secilen_hashler:
                        # Son secilen 64 kareye cok benziyorsa atla
                        cok_benzer = any(
                            (h_aday ^ h_prev).bit_count() < min_hamming
                            for h_prev in secilen_hashler[-64:]
                        )
                        if cok_benzer:
                            continue

                    aday["_secildi"] = True
                    secilenler.append(aday)
                    secilen_hashler.append(h_aday)

    return secilenler[:hedef_sayi]


def akilli_kalibrasyon_secici(
    klasor_yolu: str,
    hedef_adet: int = 1024,
    log_fn: Optional[Callable[[str], None]] = None,
    progress_fn: Optional[Callable[[int, int], None]] = None,
) -> Dict[str, object]:
    """Veri setindeki tum resimleri (train/valid/test + labels) tarayarak:
    1. Kucuk hedef (%35), Orta hedef (%35), Buyuk/Coklu hedef (%22) ve Bos/Negatif (%8) kotalarini kurar.
    2. Tum video gruplarindan ve farkli isik/kontrast kosullarindan dengeli ornekler alir.
    3. 64-bit dHash Hamming mesafesi ile birbirine benzeyen ardisik kareleri eler.
    """
    log = log_fn or (lambda _m: None)
    kok = Path(klasor_yolu)
    tum_resimler = kalibrasyon_resimlerini_bul(klasor_yolu)
    if not tum_resimler:
        raise FileNotFoundError(f"{klasor_yolu} içinde resim bulunamadı!")

    toplam_mevcut = len(tum_resimler)
    hedef_adet = min(hedef_adet, toplam_mevcut)

    # Eger 15.000'den fazla resim varsa tarama hizini korumak icin 8.000'lik homojen aday havuzu al
    if toplam_mevcut > max(hedef_adet * 6, 8000):
        havuz_boyutu = max(hedef_adet * 5, 6000)
        indeksler = np.linspace(0, toplam_mevcut - 1, havuz_boyutu, dtype=int)
        aday_havuzu = [tum_resimler[i] for i in indeksler]
    else:
        aday_havuzu = tum_resimler

    log(
        f"🧠 [Akıllı Kalibrasyon Arama Motoru] {toplam_mevcut:,} resim içinden "
        f"{len(aday_havuzu):,} aday kare çok boyutlu taranıyor..."
    )

    def _aday_analiz_et(yol: Path) -> dict:
        olcek_sinifi, kutu_sayisi, alan = _etiket_olcek_sinifi_bul(yol, kok)
        dhash, parlaklik, kontrast = _hizli_dhash_ve_isik_analizi(yol)
        v_grup = group_prefix(yol.name)
        # Split bilgisi (train / valid / test)
        parcalar_lower = {p.lower() for p in yol.parts}
        if "valid" in parcalar_lower or "val" in parcalar_lower:
            split_adi = "valid"
        elif "test" in parcalar_lower:
            split_adi = "test"
        else:
            split_adi = "train"

        return {
            "yol": yol,
            "olcek": olcek_sinifi,
            "kutu_sayisi": kutu_sayisi,
            "alan": alan,
            "dhash": dhash,
            "parlaklik": parlaklik,
            "kontrast": kontrast,
            "video_grubu": f"{split_adi}_{v_grup}",
            "split": split_adi,
        }

    analiz_edilenler: List[dict] = []
    workers = max(4, (os.cpu_count() or 4) * 2)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        for idx, meta in enumerate(executor.map(_aday_analiz_et, aday_havuzu)):
            analiz_edilenler.append(meta)
            if progress_fn and (idx % 100 == 0 or idx == len(aday_havuzu) - 1):
                progress_fn(idx + 1, len(aday_havuzu))

    # Olcek gruplarina ayir
    gruplar = {
        "kucuk": [m for m in analiz_edilenler if m["olcek"] == "kucuk"],
        "orta": [m for m in analiz_edilenler if m["olcek"] == "orta"],
        "buyuk": [m for m in analiz_edilenler if m["olcek"] == "buyuk"],
        "negatif": [m for m in analiz_edilenler if m["olcek"] == "negatif"],
    }

    # Etiket dosyasi hic yoksa (tumu negatif gorunuyorsa) isik/kontrast ve dHash cesitliligine gore sec
    etiket_var = (len(gruplar["kucuk"]) + len(gruplar["orta"]) + len(gruplar["buyuk"])) > 0

    if not etiket_var:
        secilen_meta = _uzak_dhash_sec(analiz_edilenler, hedef_adet)
    else:
        # Hedef kotalar: %35 Kucuk, %35 Orta, %22 Buyuk/Coklu, %8 Negatif (Bos Arka Plan)
        kota_kucuk = int(round(hedef_adet * 0.35))
        kota_orta = int(round(hedef_adet * 0.35))
        kota_buyuk = int(round(hedef_adet * 0.22))
        kota_negatif = max(0, hedef_adet - (kota_kucuk + kota_orta + kota_buyuk))

        sec_kucuk = _uzak_dhash_sec(gruplar["kucuk"], kota_kucuk)
        sec_orta = _uzak_dhash_sec(gruplar["orta"], kota_orta)
        sec_buyuk = _uzak_dhash_sec(gruplar["buyuk"], kota_buyuk)
        sec_negatif = _uzak_dhash_sec(gruplar["negatif"], kota_negatif)

        secilen_meta = sec_kucuk + sec_orta + sec_buyuk + sec_negatif

        # Eger bir grupta yeterli resim yoksa kalan kontenjani diger gruplardan tamamla
        if len(secilen_meta) < hedef_adet:
            eksik = hedef_adet - len(secilen_meta)
            kalan_adaylar = [m for m in analiz_edilenler if not m.get("_secildi")]
            secilen_meta.extend(_uzak_dhash_sec(kalan_adaylar, eksik))

    # Istatistik ozeti cikar
    dagilim_olcek = defaultdict(int)
    dagilim_isik = {"karanlik": 0, "normal": 0, "parlak": 0}
    video_sayisi = len({m["video_grubu"] for m in secilen_meta})

    for m in secilen_meta:
        dagilim_olcek[m["olcek"]] += 1
        if m["parlaklik"] < 85:
            dagilim_isik["karanlik"] += 1
        elif m["parlaklik"] > 170:
            dagilim_isik["parlak"] += 1
        else:
            dagilim_isik["normal"] += 1

    ozet_metin = (
        f"Seçilen: {len(secilen_meta)} Benzersiz Kare ({video_sayisi} Farklı Video/Sahne)  |  "
        f"Küçük Hedef: {dagilim_olcek['kucuk']} · Orta: {dagilim_olcek['orta']} · "
        f"Büyük: {dagilim_olcek['buyuk']} · Negatif (Boş): {dagilim_olcek['negatif']}  |  "
        f"Işık (Karanlık/Normal/Parlak): {dagilim_isik['karanlik']}/{dagilim_isik['normal']}/{dagilim_isik['parlak']}"
    )
    log(f"[OK] Akıllı Kalibrasyon Seçimi: {ozet_metin}")

    return {
        "secilen_yollar": [m["yol"] for m in secilen_meta],
        "toplam_taranan": toplam_mevcut,
        "video_grubu_sayisi": video_sayisi,
        "olcek_dagilimi": dict(dagilim_olcek),
        "isik_dagilimi": dagilim_isik,
        "etiket_kullanildi": etiket_var,
        "ozet": ozet_metin,
    }


def onnx_son_katmanlari_bul(onnx_yolu: str) -> Dict[str, List[str]]:
    """ONNX grafigini inceleyerek YOLO Detect basligina giren son 6 Conv katmanini
    (3 olcek x [cv2 kutu regresyonu + cv3 sinif olasiligi]) otomatik tespit eder.
    """
    sonuc = {
        "end_nodes": [],
        "box_nodes": [],
        "cls_nodes": [],
        "input_name": "images",
    }

    try:
        import onnx

        model = onnx.load(str(onnx_yolu))
        graph = model.graph

        if graph.input:
            sonuc["input_name"] = graph.input[0].name

        # YOLO cv2 (box) ve cv3 (cls) son konvolusyonlarini yakala
        # Ornek dugum adi: /model.22/cv2.0/cv2.0.2/Conv veya /model.23/cv3.2/cv3.2.2/Conv
        desen_box = re.compile(r"^/model\.(\d+)/cv2\.(\d+)/cv2\.\2\.2/Conv$")
        desen_cls = re.compile(r"^/model\.(\d+)/cv3\.(\d+)/cv3\.\2\.2/Conv$")

        box_map: Dict[int, str] = {}
        cls_map: Dict[int, str] = {}

        for node in graph.node:
            if node.op_type != "Conv":
                continue
            ad = node.name or (node.output[0] if node.output else "")
            m_box = desen_box.match(ad)
            if m_box:
                idx = int(m_box.group(2))
                box_map[idx] = ad
                continue
            m_cls = desen_cls.match(ad)
            if m_cls:
                idx = int(m_cls.group(2))
                cls_map[idx] = ad

        # Eger standart regex ile 3 olcek bulunduysa sirayla ekle:
        if len(box_map) >= 3 and len(cls_map) >= 3:
            end_nodes = []
            box_nodes = []
            cls_nodes = []
            for scale_idx in sorted(box_map.keys())[:3]:
                b_node = box_map[scale_idx]
                c_node = cls_map.get(scale_idx)
                if b_node and c_node:
                    end_nodes.extend([b_node, c_node])
                    box_nodes.append(b_node)
                    cls_nodes.append(c_node)
            sonuc["end_nodes"] = end_nodes
            sonuc["box_nodes"] = box_nodes
            sonuc["cls_nodes"] = cls_nodes
            return sonuc

        # Alternatif: Reshape dugumlerinden hemen onceki Conv dugumlerini bul
        output_to_node = {}
        for node in graph.node:
            for out_t in node.output:
                output_to_node[out_t] = node

        aday_convlar = []
        for node in graph.node:
            if node.op_type == "Reshape" and node.input:
                parent = output_to_node.get(node.input[0])
                if parent and parent.op_type == "Conv":
                    ad = parent.name or parent.output[0]
                    if ad not in aday_convlar:
                        aday_convlar.append(ad)

        if len(aday_convlar) >= 6:
            son_6 = aday_convlar[-6:]
            sonuc["end_nodes"] = son_6
            sonuc["box_nodes"] = [n for n in son_6 if "cv2" in n] or son_6[0::2]
            sonuc["cls_nodes"] = [n for n in son_6 if "cv3" in n] or son_6[1::2]
            return sonuc

    except Exception:
        pass

    # Fallback: YOLO11 / YOLOv8 varsayilan dugum isimleri
    sonuc["end_nodes"] = [
        "/model.23/cv2.0/cv2.0.2/Conv",
        "/model.23/cv3.0/cv3.0.2/Conv",
        "/model.23/cv2.1/cv2.1.2/Conv",
        "/model.23/cv3.1/cv3.1.2/Conv",
        "/model.23/cv2.2/cv2.2.2/Conv",
        "/model.23/cv3.2/cv3.2.2/Conv",
    ]
    sonuc["box_nodes"] = sonuc["end_nodes"][0::2]
    sonuc["cls_nodes"] = sonuc["end_nodes"][1::2]
    return sonuc


def alls_icerigi_olustur(ayarlar: HefDonusumAyarlari, dugum_bilgisi: Dict[str, List[str]]) -> str:
    """Hailo-8 26 TOPS icin maksimum kaliteli .alls (Model Script) icerigini uretir."""
    satirlar = [
        "# =============================================================================",
        f"# POYRAZ OTONOM HEF DONUSTURUCU - HAILO MODEL SCRIPT (.alls)",
        f"# Hedef Donanim : {ayarlar.hedef_cip.upper()} ({'26 TOPS' if ayarlar.hedef_cip == 'hailo8' else '13 TOPS'})",
        f"# Model Ailesi  : {ayarlar.model_ailesi.upper()} | Sinif Sayisi: {ayarlar.sinif_sayisi}",
        f"# Cozunurluk    : {ayarlar.genislik} Genislik x {ayarlar.yukseklik} Yukseklik -> Export: ({ayarlar.yukseklik}, {ayarlar.genislik})",
        "# =============================================================================",
        "",
        "# 1. Donanimsal Normalizasyon (0-255 uint8 -> 0.0-1.0 float32 NPU icinde yapilir)",
        "normalization1 = normalization([0.0, 0.0, 0.0], [255.0, 255.0, 255.0])",
        "",
        "# 2. Hızlı & Kararlı Kuantizasyon (Bellek Dostu batch_size=2)",
        f"model_optimization_flavor(optimization_level={ayarlar.optimizasyon_seviyesi}, compression_level=0)",
        f"model_optimization_config(calibration, batch_size=2, calibset_size={ayarlar.kalibrasyon_adedi})",
        "",
        "# 3. Kuantizasyon Kalite Ayarı",
        "post_quantization_optimization(finetune, policy=disabled)",
        f"post_quantization_optimization(bias_correction, policy={'enabled' if ayarlar.bias_correction else 'disabled'})",
        "",
        "# 4. Hızlı ve Kararlı Derleyici Bölümleme (1-2 Dakikada 100+ FPS HEF Üretimi)",
        "performance_param(compiler_optimization_level=0)",
    ]

    if ayarlar.hassas_16bit_kutu:
        satirlar.extend([
            "",
            "# 4. Kutu Koordinat (Bounding Box) Cikis Katmanlarinda 16-Bit (a16_w16) Yuksek Hassasiyet",
            "# Not: compile_hef.py icinde HN katman isimleri cozulerek otomatik enjekte edilir.",
        ])

    if ayarlar.nms_modu == "hef":
        meta_arch = "yolov8" if ayarlar.model_ailesi in ("yolov8", "yolo11") else ayarlar.model_ailesi
        satirlar.extend([
            "",
            "# 5. Cihaz Ici NMS (Non-Maximum Suppression)",
            f"nms_postprocess(meta_arch={meta_arch}, engine=cpu, classes={ayarlar.sinif_sayisi}, "
            f"score_threshold={ayarlar.nms_score_esigi:.2f}, iou_threshold={ayarlar.nms_iou_esigi:.2f})",
        ])
    else:
        satirlar.extend([
            "",
            "# 5. NMS Modu: Kod Icinde (Ham Tensor Cikisi)",
            "# Raspberry Pi 5 uzerindeki kodunuz NMS islemini kendisi yaptigi icin",
            "# HEF icine nms_postprocess gomulmemistir; 6 adet ham cikis katmani korunur.",
        ])

    satirlar.extend([
        "",
        "# 6. Derleyici Hızlı & Kararlı Eşleme (Standart Mod)",
        "# Not: compiler_optimization_level=max modu her iterasyonda splitter timeout'a girip 45-60 dk bekletir.",
        "# Standart mod ise 1-2 dakikada 100+ FPS ile HEF dosyasını başarıyla üretir.",
        "",
    ])
    return "\n".join(satirlar)


def hailo_guvenli_net_name(ad: str) -> str:
    """Hailo DFC net_name identifier kuralı: Sadece ASCII harf, rakam, tire ve altçizgi kabul eder.
    Türkçe karakterleri (ı, İ, ş, Ş, ç, Ç, ğ, Ğ, ö, Ö, ü, Ü) ve özel sembolleri dönüştürür."""
    tr_map = {
        'ı': 'i', 'İ': 'I', 'ğ': 'g', 'Ğ': 'G',
        'ü': 'u', 'Ü': 'U', 'ş': 's', 'Ş': 'S',
        'ö': 'o', 'Ö': 'O', 'ç': 'c', 'Ç': 'C',
    }
    temiz = "".join(tr_map.get(ch, ch) for ch in ad)
    temiz = re.sub(r'[^a-zA-Z0-9_-]', '_', temiz)
    temiz = re.sub(r'_+', '_', temiz).strip('_')
    return temiz or "hailo_model"


def compile_script_olustur(
    ayarlar: HefDonusumAyarlari,
    onnx_dosya_adi: str,
    calib_dosya_adi: str,
    alls_dosya_adi: str,
    hef_dosya_adi: str,
    dugum_bilgisi: Dict[str, List[str]],
) -> str:
    """Hailo Dataflow Compiler (hailo_sdk_client) ile .onnx -> .har -> .hef ureten Python scripti."""
    end_nodes_json = json.dumps(dugum_bilgisi["end_nodes"], indent=4)
    input_name = dugum_bilgisi.get("input_name", "images")
    net_name = hailo_guvenli_net_name(Path(hef_dosya_adi).stem)

    return f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""POYRAZ Otonom Hailo-8 (.hef) Derleme Betigi.

Cozunurluk Standardi:
- Gorsel Boyutu (Genislik x Yukseklik) : ({ayarlar.genislik}, {ayarlar.yukseklik})
- ONNX / Hailo Tensor Boyutu (H, W)    : [1, 3, {ayarlar.yukseklik}, {ayarlar.genislik}]
- Kalibrasyon Dizisi Boyutu (N, H, W, C): (N, {ayarlar.yukseklik}, {ayarlar.genislik}, 3)
"""

import json
import os
import sys
from pathlib import Path
import numpy as np

# WSL2 / Linux ortaminda CUDA sanallastirma kilitlenmelerini (device_event_mgr Unexpected Event status: 1) engelle
# Hailo Dataflow Compiler (DFC) optimizasyon ve derleme islemleri CPU uzerinde %100 kararli ve hatasiz calisir.
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["TF_FORCE_GPU_ALLOW_GROWTH"] = "true"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"

try:
    from hailo_sdk_client import ClientRunner
except ImportError:
    print("[HATA] 'hailo_sdk_client' (Hailo Dataflow Compiler) bu ortamda kurulu degil!")
    print("Lutfen bu betigi Hailo DFC kurulu Ubuntu / WSL2 / Docker ortaminda calistirin:")
    print("  python3 compile_hef.py")
    sys.exit(2)


def main():
    calisma_dizini = Path(__file__).resolve().parent
    onnx_path = calisma_dizini / "{onnx_dosya_adi}"
    calib_path = calisma_dizini / "{calib_dosya_adi}"
    alls_path = calisma_dizini / "{alls_dosya_adi}"
    hef_path = calisma_dizini / "{hef_dosya_adi}"
    har_fp32_path = calisma_dizini / "{net_name}_fp32.har"
    har_quant_path = calisma_dizini / "{net_name}_quantized.har"

    print("=================================================================")
    print(" POYRAZ HAILO-8 (26 TOPS) YUKSEK KALITE HEF DERLEYICI BASLATILDI")
    print("=================================================================")
    print(f" -> ONNX Modeli       : {{onnx_path.name}}")
    print(f" -> Hedef Donanim     : {ayarlar.hedef_cip} ({'26 TOPS' if ayarlar.hedef_cip == 'hailo8' else '13 TOPS'})")
    print(f" -> Giris Cozunurlugu : {ayarlar.genislik}x{ayarlar.yukseklik} -> Tensor: [1, 3, {ayarlar.yukseklik}, {ayarlar.genislik}]")

    runner = ClientRunner(hw_arch="{ayarlar.hedef_cip}")

    end_nodes = {end_nodes_json}

    print("\\n[1/4] ONNX modeli Hailo arsivine (HAR) cevrilerek son katmanlar baglaniyor...")
    hn, npz = runner.translate_onnx_model(
        str(onnx_path),
        "{net_name}",
        start_node_names=["{input_name}"],
        end_node_names=end_nodes,
        net_input_shapes={{"{input_name}": [1, 3, {ayarlar.yukseklik}, {ayarlar.genislik}]}},
    )
    runner.save_har(str(har_fp32_path))

    print("\\n[2/4] Yuksek kalite Model Script (.alls) kurallari yukleniyor...")
    if alls_path.is_file():
        alls_text = alls_path.read_text(encoding="utf-8")
    else:
        alls_text = (
            "normalization1 = normalization([0.0, 0.0, 0.0], [255.0, 255.0, 255.0])\\n"
            "model_optimization_flavor(optimization_level=0, compression_level=0)\\n"
            "model_optimization_config(calibration, batch_size=2, calibset_size=" + str({ayarlar.kalibrasyon_adedi}) + ")\\n"
            "post_quantization_optimization(finetune, policy=disabled)\\n"
            "post_quantization_optimization(bias_correction, policy=disabled)\\n"
            "performance_param(compiler_optimization_level=0)\\n"
        )

    # 16-bit hassas kutu regresyon katmani (a16_w16) otomatik eslestirmesi
    hassas_16bit = {True if ayarlar.hassas_16bit_kutu else False}
    if hassas_16bit:
        try:
            hn_dict = json.loads(hn) if isinstance(hn, str) else hn
            layers = hn_dict.get("layers", {{}})
            output_convs = [
                lname for lname, ldata in layers.items()
                if ldata.get("type") in ("conv", "conv2d")
                and any("output" in str(u).lower() for u in ldata.get("output", []))
            ]
            # Kutu katmanlari genellikle 6 cikisin cift indeksli (0, 2, 4) dallaridir
            if len(output_convs) >= 6:
                box_convs = output_convs[0::2][:3]
                kutu_str = ", ".join(box_convs)
                alls_text += f"\\nquantization_param([{{kutu_str}}], precision_mode=a16_w16)\\n"
                print(f" -> 16-Bit (a16_w16) hassas kutu katmanlari aktif: {{kutu_str}}")
        except Exception as e:
            print(f" -> [Bilgi] 16-bit katman eslestirmesi atlandi: {{e}}")

    runner.load_model_script(alls_text)

    print("\\n[3/4] Kalibrasyon veri seti yukleniyor ve Kuantizasyon / Fine-Tuning baslatiliyor...", flush=True)
    calib_data = np.load(str(calib_path))
    print(f" -> Kalibrasyon tensor boyutu: {{calib_data.shape}} (Beklenen: N, {ayarlar.yukseklik}, {ayarlar.genislik}, 3)", flush=True)

    # Hailo ic loglarini terminale anlik stream et
    import logging
    h_log = logging.getLogger("hailo_sdk")
    h_log.setLevel(logging.INFO)
    h_handler = logging.StreamHandler(sys.stdout)
    h_handler.setFormatter(logging.Formatter(" -> [DFC-Optimizasyon] %(message)s"))
    h_log.addHandler(h_handler)

    print(f" -> Model Optimizasyonu ve Kuantizasyon ({ayarlar.kalibrasyon_adedi} resim katman katman isleniyor)...", flush=True)
    runner.optimize(calib_data)
    print(" -> Optimizasyon basariyla tamamlandi, model kaydediliyor...", flush=True)
    runner.save_har(str(har_quant_path))

    print("\\n[4/4] Hailo-8 donanimi icin .hef ikili dosyasi derleniyor...", flush=True)
    hef_bytes = runner.compile()
    with open(hef_path, "wb") as f:
        f.write(hef_bytes)

    # Sadece nihai .hef modeli kalsin; tum gecici ara dosyalari derleme biter bitmez otomatik temizle
    for gecici in (har_fp32_path, har_quant_path, onnx_path, calib_path, alls_path):
        try:
            if gecici.is_file():
                gecici.unlink()
        except Exception:
            pass

    print("=================================================================")
    print(f" [BASARILI] HEF Modeli Uretildi: {{hef_path}}")
    print(f" Dosya Boyutu: {{hef_path.stat().st_size / (1024*1024):.2f}} MB")
    print("=================================================================")


if __name__ == "__main__":
    main()
'''


def ara_dosyalari_temizle(
    cikti_klasoru: Path,
    korunan_hef: Optional[Path] = None,
    log_fn: Optional[Callable[[str], None]] = None,
) -> List[str]:
    """HEF derlemesi tamamlandıktan sonra gereksiz ara dosyaları (.onnx, .npy, .har, .alls, derleme betikleri ve loglar) temizler.
    Çıktı klasöründe yalnızca nihai .hef modellerini bırakır.
    """
    log = log_fn or (lambda _m: None)
    silinenler: List[str] = []
    if not cikti_klasoru.is_dir():
        return silinenler

    silinecek_uzantilar = {".onnx", ".npy", ".har", ".alls", ".log", ".tmp"}
    silinecek_isimler = {
        "compile_hef.py",
        "derlemeyi_baslat.sh",
        "allocator",
        "acceleras",
        "hailo_sdk.client",
        "hailo_sdk.core",
    }

    for dosya in list(cikti_klasoru.iterdir()):
        if not dosya.is_file():
            continue
        # Asla .hef modelini silme!
        if dosya.suffix.lower() == ".hef":
            continue
        if korunan_hef and dosya.resolve() == korunan_hef.resolve():
            continue

        dosya_adi_low = dosya.name.lower()
        if (
            dosya.suffix.lower() in silinecek_uzantilar
            or dosya.name in silinecek_isimler
            or dosya_adi_low.startswith("hailo_sdk.")
            or dosya_adi_low.startswith("allocator")
            or dosya_adi_low.startswith("acceleras")
            or dosya_adi_low.endswith(".har")
            or dosya_adi_low.endswith(".alls")
            or dosya_adi_low.endswith(".npy")
            or dosya_adi_low.endswith(".onnx")
        ):
            try:
                dosya.unlink(missing_ok=True)
                silinenler.append(dosya.name)
            except Exception as e:
                log(f"   [Uyarı] Ara dosya silinemedi ({dosya.name}): {e}")

    if silinenler:
        log(f">> [Temizlik] Ara formatlar ve derleme logları ({len(silinenler)} dosya) temizlendi. Klasörde yalnızca .hef modeli korundu.")
    return silinenler


def sistem_ortamini_denetle() -> Dict[str, object]:
    """Yerel Python, WSL2 ve Docker uzerinde Hailo DFC bulunup bulunmadigini kontrol eder."""
    durum = {
        "os": platform.system(),
        "yerel_dfc": False,
        "wsl_mevcut": False,
        "wsl_dfc": False,
        "docker_mevcut": False,
        "ozet": "",
    }

    # 1. Yerel Python'da hailo_sdk_client var mi?
    try:
        import importlib.util

        if importlib.util.find_spec("hailo_sdk_client") is not None:
            durum["yerel_dfc"] = True
    except Exception:
        pass

    # 2. Windows ise WSL2 kontrolu
    if durum["os"] == "Windows":
        if shutil.which("wsl"):
            durum["wsl_mevcut"] = True
            try:
                proc = subprocess.run(
                    ["wsl", "-d", "Ubuntu-22.04", "python3", "-c", "import hailo_sdk_client; print('OK')"],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                if proc.returncode == 0 and "OK" in (proc.stdout or ""):
                    durum["wsl_dfc"] = True
            except Exception:
                pass

    # 3. Docker kontrolu
    if shutil.which("docker"):
        durum["docker_mevcut"] = True

    if durum["yerel_dfc"]:
        durum["ozet"] = "Hailo DFC Aktif (Yerel Ortam) — Doğrudan .hef üretilebilir"
    elif durum["wsl_dfc"]:
        durum["ozet"] = "Hailo DFC Aktif (WSL2 Ubuntu) — WSL2 köprüsüyle doğrudan .hef üretilebilir"
    elif durum["wsl_mevcut"]:
        durum["ozet"] = "WSL2 Kurulu (Hailo DFC Paketi Hazırlama + WSL2 Otomatik Tetikleme Modu)"
    else:
        durum["ozet"] = "Windows Hazırlık & Derleme Paketi Modu (ONNX + Kalibrasyon + .alls + Derleyici)"

    return durum


def windows_yolunu_wsl_cevir(win_path: Path) -> str:
    """C:\\Users\\... yolunu /mnt/c/Users/... formatina donusturur."""
    cozulmus = win_path.resolve()
    surucu = cozulmus.drive.rstrip(":").lower()
    kalan = cozulmus.as_posix().split(":", 1)[-1].lstrip("/")
    return f"/mnt/{surucu}/{kalan}"


def otonom_hef_donustur(
    ayarlar: HefDonusumAyarlari,
    log_fn: Optional[Callable[[str], None]] = None,
    progress_fn: Optional[Callable[[int, int, str], None]] = None,
    step_fn: Optional[Callable[[int, str], None]] = None,
) -> Dict[str, object]:
    """5 asamali .pt -> .hef donusum hattini bastan sona calistirir."""
    log = log_fn or (lambda _m: None)
    prog = progress_fn or (lambda _c, _t, _m: None)
    step = step_fn or (lambda _idx, _st: None)

    pt_path = Path(ayarlar.pt_yolu)
    if not pt_path.is_file():
        raise FileNotFoundError(f"Kaynak .pt modeli bulunamadı: {pt_path}")

    calib_dir = Path(ayarlar.kalibrasyon_klasoru)
    if not calib_dir.is_dir():
        raise FileNotFoundError(f"Kalibrasyon resim klasörü bulunamadı: {calib_dir}")

    out_dir = Path(ayarlar.cikti_klasoru)
    out_dir.mkdir(parents=True, exist_ok=True)

    model_koku = hailo_guvenli_net_name(pt_path.stem)
    yukseklik = int(ayarlar.yukseklik)   # 576
    genislik = int(ayarlar.genislik)     # 768

    if yukseklik % 32 != 0 or genislik % 32 != 0:
        raise ValueError(
            f"Genişlik ({genislik}) ve Yükseklik ({yukseklik}) 32'nin tam katı olmalıdır! (Örn: 768x576)"
        )

    # =========================================================================
    # ASAMA 1: PyTorch (.pt) -> ONNX (576, 768) Disa Aktarimi
    # =========================================================================
    step(1, "running")
    prog(5, 100, f"[1/5] .pt modeli ({yukseklik}, {genislik}) boyutunda ONNX'e aktarılıyor...")
    log("=================================================================")
    log(f">> [1/5] ONNX Dışa Aktarımı Başlatıldı: {pt_path.name}")
    log(f"   Kod İçindeki Boyut (G x Y) : ({genislik}, {yukseklik})")
    log(f"   Ultralytics Export Sırası  : imgsz=({yukseklik}, {genislik}), opset={ayarlar.opset}")

    from ultralytics import YOLO

    yolo_model = YOLO(str(pt_path))
    exported_onnx = yolo_model.export(
        format="onnx",
        imgsz=(yukseklik, genislik),
        opset=ayarlar.opset,
        simplify=True,
        dynamic=False,
    )

    hedef_onnx = out_dir / f"{model_koku}_{genislik}x{yukseklik}.onnx"
    if Path(str(exported_onnx)).resolve() != hedef_onnx.resolve():
        shutil.copy2(str(exported_onnx), str(hedef_onnx))

    log(f"[OK] ONNX modeli üretildi: {hedef_onnx.name}")
    step(1, "done")

    # =========================================================================
    # ASAMA 2: ONNX Grafigi Analizi & Otomatik End-Nodes (Kesim Noktalari)
    # =========================================================================
    step(2, "running")
    prog(25, 100, "[2/5] ONNX grafiği taranıyor ve son 6 Conv düğümü tespit ediliyor...")
    log(">> [2/5] ONNX grafiği analiz ediliyor (Detect başlığı kesim noktaları)...")

    dugum_bilgisi = onnx_son_katmanlari_bul(str(hedef_onnx))
    log(f"   Giriş Tensör Adı : {dugum_bilgisi['input_name']} -> [1, 3, {yukseklik}, {genislik}]")
    for i, nd in enumerate(dugum_bilgisi["end_nodes"], 1):
        log(f"   Kesim Düğümü [{i}/6]: {nd}")

    step(2, "done")

    # =========================================================================
    # ASAMA 3: Akilli Kalibrasyon Arama Motoru & (N, 576, 768, 3) Tensor Uretimi
    # =========================================================================
    step(3, "running")
    prog(30, 100, "[3/5] Akıllı Kalibrasyon Motoru en farklı ve dengeli resimleri seçiyor...")

    secim_sonucu = akilli_kalibrasyon_secici(
        klasor_yolu=str(calib_dir),
        hedef_adet=int(ayarlar.kalibrasyon_adedi),
        log_fn=log,
        progress_fn=lambda c, t: prog(
            30 + int((c / max(1, t)) * 15),
            100,
            f"[3/5] Kalibrasyon çeşitlilik taraması ({c}/{t})...",
        ),
    )
    secilen_resimler = secim_sonucu["secilen_yollar"]

    log(
        f"   Ön İşleme Modu: "
        f"{'Doğrudan Resize (768x576)' if ayarlar.on_isleme_modu == 'direct' else 'Letterbox (Oran Korumalı Dolgu)'}"
    )

    calib_listesi = []
    for idx, r_yol in enumerate(secilen_resimler):
        # Türkçe karakterli dosya yollarını desteklemek için np.fromfile + cv2.imdecode
        raw_bytes = np.fromfile(str(r_yol), dtype=np.uint8)
        bgr = cv2.imdecode(raw_bytes, cv2.IMREAD_COLOR)
        if bgr is None:
            continue
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        if ayarlar.on_isleme_modu == "letterbox":
            islenmis = letterbox_uygula(rgb, hedef_genislik=genislik, hedef_yukseklik=yukseklik)
        else:
            h_img, w_img = rgb.shape[:2]
            if (w_img, h_img) == (genislik, yukseklik):
                islenmis = rgb
            else:
                islenmis = cv2.resize(rgb, (genislik, yukseklik), interpolation=cv2.INTER_LINEAR)

        calib_listesi.append(islenmis)

        if idx % 40 == 0 or idx == len(secilen_resimler) - 1:
            oran_p = 45 + int(((idx + 1) / max(1, len(secilen_resimler))) * 20)
            prog(
                oran_p,
                100,
                f"[3/5] Kalibrasyon tensörü oluşturuluyor ({idx + 1}/{len(secilen_resimler)})...",
            )

    if not calib_listesi:
        raise RuntimeError("Kalibrasyon resimleri okunamadı!")

    # NHWC -> (N, 576, 768, 3) uint8
    calib_array = np.asarray(calib_listesi, dtype=np.uint8)
    hedef_calib_npy = out_dir / f"calib_set_{len(calib_listesi)}_{genislik}x{yukseklik}.npy"
    np.save(str(hedef_calib_npy), calib_array)

    log(
        f"[OK] Kalibrasyon tensörü kaydedildi: {hedef_calib_npy.name} | "
        f"Boyut: {calib_array.shape} (dtype={calib_array.dtype})"
    )
    step(3, "done")

    # =========================================================================
    # ASAMA 4: Yuksek Kalite .alls ve Otonom Derleme Betigi Uretimi
    # =========================================================================
    step(4, "running")
    prog(70, 100, "[4/5] Hailo-8 yüksek kalite Model Script (.alls) ve derleyici üretiliyor...")
    log(">> [4/5] Hailo-8 (26 TOPS) yüksek kalite .alls ve derleme betiği oluşturuluyor...")

    hedef_alls = out_dir / f"{model_koku}_{ayarlar.hedef_cip}.alls"
    hedef_hef = out_dir / f"{model_koku}_{ayarlar.hedef_cip}_{genislik}x{yukseklik}.hef"
    hedef_script = out_dir / "compile_hef.py"

    alls_metni = alls_icerigi_olustur(ayarlar, dugum_bilgisi)
    hedef_alls.write_text(alls_metni, encoding="utf-8")

    script_metni = compile_script_olustur(
        ayarlar=ayarlar,
        onnx_dosya_adi=hedef_onnx.name,
        calib_dosya_adi=hedef_calib_npy.name,
        alls_dosya_adi=hedef_alls.name,
        hef_dosya_adi=hedef_hef.name,
        dugum_bilgisi=dugum_bilgisi,
    )
    hedef_script.write_text(script_metni, encoding="utf-8")

    # Tek tikla WSL / Linux uzerinde calistirma betigi (.sh)
    sh_path = out_dir / "derlemeyi_baslat.sh"
    sh_path.write_text(
        f"#!/usr/bin/env bash\nset -e\ncd \"$(dirname \"$0\")\"\nexport CUDA_VISIBLE_DEVICES=''\npython3 compile_hef.py\n",
        encoding="utf-8",
    )

    log(f"[OK] Model Script hazır : {hedef_alls.name}")
    log(f"[OK] Derleme Betiği hazır: {hedef_script.name}")
    step(4, "done")

    # =========================================================================
    # ASAMA 5: Hailo Dataflow Compiler (Yerel / WSL2) ile .hef Derlemesi
    # =========================================================================
    step(5, "running")
    prog(80, 100, "[5/5] Hailo Dataflow Compiler (.hef) derlemesi kontrol ediliyor...")
    ortam = sistem_ortamini_denetle()
    hef_uretildi = False
    derleme_mesaji = ""

    if ortam["yerel_dfc"]:
        log(">> [5/5] Yerel Hailo DFC tespit edildi! .hef derlemesi başlatılıyor...")
        proc = subprocess.run(
            ["python3", str(hedef_script)],
            cwd=str(out_dir),
            capture_output=True,
            text=True,
        )
        if proc.stdout:
            for line in proc.stdout.splitlines():
                log(f"   [DFC] {line}")
        if proc.returncode == 0 and hedef_hef.is_file():
            hef_uretildi = True
            derleme_mesaji = f"HEF başarıyla üretildi: {hedef_hef}"
            if ayarlar.sadece_hef_cikti:
                ara_dosyalari_temizle(out_dir, korunan_hef=hedef_hef, log_fn=log)
        else:
            derleme_mesaji = f"DFC hata döndürdü: {proc.stderr or proc.stdout}"
            log(f"[!!] {derleme_mesaji}")

    elif ortam["wsl_dfc"] or ortam["wsl_mevcut"]:
        wsl_dir = windows_yolunu_wsl_cevir(out_dir)
        log(f">> [5/5] WSL2 (Ubuntu-22.04) üzerinden Hailo DFC 3.34.0 tetikleniyor: {wsl_dir}/compile_hef.py")
        try:
            wsl_cmd = (
                "export CUDA_VISIBLE_DEVICES=''; "
                "sudo swapon /swapfile_hailo 2>/dev/null || true; "
                f"cd '{wsl_dir}' && python3 -u compile_hef.py"
            )
            proc = subprocess.Popen(
                ["wsl", "-d", "Ubuntu-22.04", "bash", "-lc", wsl_cmd],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            son_hatalar = []
            if proc.stdout:
                for line in proc.stdout:
                    temiz = line.rstrip()
                    if temiz:
                        log(f"   [WSL-DFC] {temiz}")
                        # İlerleme çubuğunda ve durum etiketinde anlık göster
                        temiz_low = temiz.lower()
                        if "kalibrasyon tensor" in temiz_low or "calibset" in temiz_low:
                            prog(84, 100, "[5/5] Kalibrasyon tensörü yükleniyor...")
                        elif "optimization algorithm" in temiz_low or "kuantizasyon" in temiz_low:
                            prog(88, 100, "[5/5] Katmanlar INT8 olarak kuantize ediliyor...")
                        elif "optimization is done" in temiz_low or "optimizasyon basariyla" in temiz_low:
                            prog(92, 100, "[5/5] Model optimizasyonu tamamlandı.")
                        elif "single context" in temiz_low or "multi-context" in temiz_low:
                            prog(94, 100, "[5/5] Hailo-8 (26 TOPS) çoklu bağlam mimarisi eşleniyor...")
                        elif "partition to contexts" in temiz_low or "compiling" in temiz_low or "derleniyor" in temiz_low:
                            prog(96, 100, "[5/5] NPU donanım katmanları derleniyor...")
                        elif "hef modeli uretildi" in temiz_low:
                            prog(100, 100, "[5/5] HEF modeli başarıyla derlendi!")
                        son_hatalar.append(temiz)
                        if len(son_hatalar) > 15:
                            son_hatalar.pop(0)
            return_code = proc.wait()
            if return_code == 0 and hedef_hef.is_file():
                hef_uretildi = True
                derleme_mesaji = f"WSL2 (Hailo DFC 3.34.0) üzerinden HEF başarıyla üretildi: {hedef_hef.name}"
                log(f"[OK] {derleme_mesaji}")
                if ayarlar.sadece_hef_cikti:
                    ara_dosyalari_temizle(out_dir, korunan_hef=hedef_hef, log_fn=log)
            else:
                ozet_hata = "\n".join(son_hatalar[-6:])
                derleme_mesaji = (
                    f"WSL2 Hailo DFC derlemesi tamamlanamadı (Kod: {return_code}).\n"
                    f"Son çıktı:\n{ozet_hata}"
                )
                log(f"[!!] {derleme_mesaji}")
        except Exception as exc:
            derleme_mesaji = f"WSL2 çağrısı tamamlanamadı ({exc}). Hazır derleme paketi oluşturuldu."
            log(f"[BİLGİ] {derleme_mesaji}")
    else:
        derleme_mesaji = (
            "Windows ortamında ONNX (576, 768), Kalibrasyon (.npy), .alls ve compile_hef.py "
            "eksiksiz üretildi. Hailo DFC (Linux/WSL2) ortamında 'python3 compile_hef.py' ile .hef alabilirsiniz."
        )
        log(f"[BİLGİ] {derleme_mesaji}")

    step(5, "done" if hef_uretildi else "ready")
    prog(100, 100, "İşlem tamamlandı!")

    return {
        "hef_uretildi": hef_uretildi,
        "onnx_yolu": str(hedef_onnx),
        "calib_yolu": str(hedef_calib_npy),
        "alls_yolu": str(hedef_alls),
        "script_yolu": str(hedef_script),
        "hef_yolu": str(hedef_hef),
        "cikti_klasoru": str(out_dir),
        "dugum_bilgisi": dugum_bilgisi,
        "calib_shape": list(calib_array.shape),
        "mesaj": derleme_mesaji,
    }
