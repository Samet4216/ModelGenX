"""Sınır kutusu dönüşüm ve IoU hesapları."""


def iou_hesapla(kutu1, kutu2):
    """İki ``[x1, y1, x2, y2]`` kutusunun IoU oranını hesaplar."""
    x1 = max(kutu1[0], kutu2[0])
    y1 = max(kutu1[1], kutu2[1])
    x2 = min(kutu1[2], kutu2[2])
    y2 = min(kutu1[3], kutu2[3])

    kesisim_alani = max(0, x2 - x1) * max(0, y2 - y1)
    if kesisim_alani == 0: return 0.0

    kutu1_alani = (kutu1[2] - kutu1[0]) * (kutu1[3] - kutu1[1])
    kutu2_alani = (kutu2[2] - kutu2[0]) * (kutu2[3] - kutu2[1])
    return kesisim_alani / float(kutu1_alani + kutu2_alani - kesisim_alani)


def cxcywh_to_xyxy(cx, cy, w, h):
    """Merkez biçimindeki kutuyu köşe koordinatlarına dönüştürür."""
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def bbox_iou_cxcywh(kutu1, kutu2):
    """İki ``[cx, cy, w, h]`` kutusunun IoU oranını hesaplar."""
    birinci = cxcywh_to_xyxy(*kutu1)
    ikinci = cxcywh_to_xyxy(*kutu2)
    return iou_hesapla(birinci, ikinci)
