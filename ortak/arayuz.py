"""Özellik ekranlarının kullandığı ortak form ve pencere yardımcıları."""
import re
import tkinter as tk
from tkinter import filedialog
def pencereyi_ortala(pencere, ebeveyn=None):
    """Pencereyi ebeveyninin veya ekranın merkezine taşır."""
    pencere.update_idletasks()
    genislik = pencere.winfo_width()
    yukseklik = pencere.winfo_height()
    if ebeveyn:
        ebeveyn.update_idletasks()
        merkez_x = ebeveyn.winfo_rootx() + ebeveyn.winfo_width() // 2
        merkez_y = ebeveyn.winfo_rooty() + ebeveyn.winfo_height() // 2
    else:
        merkez_x = pencere.winfo_screenwidth() // 2
        merkez_y = pencere.winfo_screenheight() // 2
    pencere.geometry(
        f"+{max(merkez_x - genislik // 2, 0)}+"
        f"{max(merkez_y - yukseklik // 2, 0)}")
def boyut_metnini_coz(metin, orijinal_secenegi=False):
    """Boyut alanını ``(genişlik, yükseklik)`` değerine dönüştürür."""
    temiz = metin.strip().lower().replace(" ", "")
    if orijinal_secenegi and temiz == "orijinalboyut": return -1, -1
    eslesme = re.fullmatch(r"(\d+)x(\d+)", temiz)
    if not eslesme: raise ValueError("Boyut 'genislikxyükseklik' formatında olmalı. Örnek: 640x640")
    genislik, yukseklik = map(int, eslesme.groups())
    if genislik < 1 or yukseklik < 1: raise ValueError("Boyutlar 1'den büyük olmalı.")
    return genislik, yukseklik
def guvenli_after(widget, fn, gecikme_ms=0):
    """Widget hala ayaktaysa ``widget.after`` ile güvenli UI güncellemesi planlar."""
    if widget is None: return False
    try:
        if hasattr(widget, "winfo_exists") and not widget.winfo_exists(): return False
        widget.after(gecikme_ms, fn)
        return True
    except Exception: return False
def _hedefe_yaz(hedef, deger):
    if hedef is None: return
    if hasattr(hedef, "set"): hedef.set(deger)
    elif hasattr(hedef, "delete") and hasattr(hedef, "insert"):
        hedef.delete(0, "end")
        hedef.insert(0, deger)
def klasor_sec(hedef=None, baslik="Klasör Seç", initialdir=None, parent=None, on_select=None):
    """Klasör seçim diyalogu açar, seçilen yolu hedef StringVar/Entry'ye yazar."""
    secilen = filedialog.askdirectory(title=baslik, initialdir=initialdir, parent=parent)
    if secilen:
        _hedefe_yaz(hedef, secilen)
        if on_select: on_select(secilen)
    return secilen
def dosya_sec(hedef=None, baslik="Dosya Seç", filetypes=None, initialdir=None, parent=None, on_select=None):
    """Dosya seçim diyalogu açar, seçilen yolu hedef StringVar/Entry'ye yazar."""
    kwargs = {"title": baslik}
    if filetypes is not None: kwargs["filetypes"] = filetypes
    if initialdir is not None: kwargs["initialdir"] = initialdir
    if parent is not None: kwargs["parent"] = parent
    secilen = filedialog.askopenfilename(**kwargs)
    if secilen:
        _hedefe_yaz(hedef, secilen)
        if on_select: on_select(secilen)
    return secilen
def stil_entry(parent, textvariable=None, **kwargs):
    """Koyu tema uyumlu standart düz tk.Entry bileşeni oluşturur."""
    ayarlar = {
        "bg": "#06101d",
        "fg": "#f8fafc",
        "insertbackground": "white",
        "relief": "flat",
        "highlightthickness": 1,
        "highlightbackground": "#1e3a5f",
        "highlightcolor": "#38bdf8",
        "font": ("Segoe UI", 10),
    }
    ayarlar.update(kwargs)
    if textvariable is not None: ayarlar["textvariable"] = textvariable
    return tk.Entry(parent, **ayarlar)
def duz_buton(parent, text, command=None, bg="#0284c7", hover_bg=None, fg="white", **kwargs):
    """Hover efektli düz tk.Button bileşeni oluşturur."""
    ayarlar = {
        "text": text,
        "command": command,
        "bg": bg,
        "fg": fg,
        "activebackground": hover_bg or bg,
        "activeforeground": fg,
        "relief": "flat",
        "cursor": "hand2",
        "bd": 0,
        "highlightthickness": 0,
        "font": ("Segoe UI", 10, "bold"),
        "padx": 12,
        "pady": 6,
    }
    ayarlar.update(kwargs)
    btn = tk.Button(parent, **ayarlar)
    if hover_bg:
        btn.bind("<Enter>", lambda _e: btn.configure(bg=hover_bg))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=bg))
    return btn


def kart_olustur(parent, bg="#0b1728", border="#1b2f4a", padx=0, pady=0, **kwargs):
    """Kenarlıklı koyu tema kart çerçevesi oluşturur."""
    ayarlar = {
        "bg": bg,
        "padx": padx,
        "pady": pady,
        "bd": 0,
        "relief": "flat",
        "highlightthickness": 1,
        "highlightbackground": border,
    }
    ayarlar.update(kwargs)
    return tk.Frame(parent, **ayarlar)


def etiket(parent, text="", **kwargs):
    """Standart tk.Label oluşturur (kısa ortak yardımcı)."""
    if text != "" and "text" not in kwargs: kwargs["text"] = text
    return tk.Label(parent, **kwargs)
