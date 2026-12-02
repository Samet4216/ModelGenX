"""Normalize görüntü bölgeleri için geometrik yardımcılar."""


def bolge_kontrol_10x10(x1_norm, y1_norm, x2_norm, y2_norm, aktif_set):
    """Kutunun aktif 10x10 hücrelerinden biriyle kesişip kesişmediğini bulur."""
    bolge_genislemesi = 0.02
    for satir, sutun in aktif_set:
        bolge_x1 = sutun * 0.10 - bolge_genislemesi
        bolge_x2 = (sutun + 1) * 0.10 + bolge_genislemesi
        bolge_y1 = satir * 0.10 - bolge_genislemesi
        bolge_y2 = (satir + 1) * 0.10 + bolge_genislemesi

        kesisim_yok = (
            x2_norm < bolge_x1
            or x1_norm > bolge_x2
            or y2_norm < bolge_y1
            or y1_norm > bolge_y2)
        if not kesisim_yok: return True
    return False
