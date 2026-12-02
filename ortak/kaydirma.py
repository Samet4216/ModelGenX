"""Tk ve CustomTkinter canvas'ları için ortak tekerlek kaydırması."""


def canvas_tekerlek_kaydir(canvas, event, adim_piksel=72):
    """Bir tekerlek çentiğini sabit piksel uzaklığına dönüştürür."""
    delta = getattr(event, "delta", 0)
    num = getattr(event, "num", 0)
    if num == 4:
        delta = 120
    elif num == 5:
        delta = -120
    if not delta:
        return "break"

    # Önce scrollregion'ı kontrol et, yoksa bbox("all") kullan
    toplam_yukseklik = 0
    try:
        sr = canvas.cget("scrollregion")
        if sr:
            parts = [float(p) for p in sr.split()]
            if len(parts) == 4:
                toplam_yukseklik = parts[3] - parts[1]
    except Exception:
        pass

    if toplam_yukseklik <= 0:
        sinirlar = canvas.bbox("all")
        if not sinirlar:
            return "break"
        toplam_yukseklik = sinirlar[3] - sinirlar[1]

    gorunen_yukseklik = canvas.winfo_height()
    if toplam_yukseklik <= gorunen_yukseklik:
        return "break"

    mevcut_ust = canvas.yview()[0] * toplam_yukseklik
    yeni_ust = mevcut_ust - delta / 120 * adim_piksel
    yeni_ust = max(0, min(yeni_ust, toplam_yukseklik - gorunen_yukseklik))
    canvas.yview_moveto(yeni_ust / toplam_yukseklik)
    return "break"


def _imlec_tuvalde_mi(canvas, event):
    """Fare imlecinin verilen canvas alanı içinde olup olmadığını kontrol eder."""
    try:
        if not canvas.winfo_exists() or not canvas.winfo_ismapped():
            return False
        w = getattr(event, "widget", None)
        if w is not None and w.winfo_toplevel() != canvas.winfo_toplevel():
            return False
        x, y = event.x_root, event.y_root
        cx, cy = canvas.winfo_rootx(), canvas.winfo_rooty()
        cw, ch = canvas.winfo_width(), canvas.winfo_height()
        return (cx <= x <= cx + cw) and (cy <= y <= cy + ch)
    except Exception:
        return False


def tuval_tekerlek_bagla(canvas, adim_piksel=72):
    """Başka widget'ların scroll bindinglerini silmeden güvenli tekerlek kaydırması bağlar."""
    def _on_wheel(event):
        if not _imlec_tuvalde_mi(canvas, event):
            return
        return canvas_tekerlek_kaydir(canvas, event, adim_piksel)

    canvas.bind_all("<MouseWheel>", _on_wheel, add="+")
    canvas.bind_all("<Button-4>", _on_wheel, add="+")
    canvas.bind_all("<Button-5>", _on_wheel, add="+")
