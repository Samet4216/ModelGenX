"""Özellik ekranlarının kullandığı ortak form ve pencere yardımcıları."""

import re
import tkinter as tk
from tkinter import messagebox, ttk

from arayuz.bilesenler import (
    create_animated_action_button,
    create_styled_label,)
from ortak.sabitler import HAZIR_BOYUTLAR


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

def boyut_sec_dialog(ebeveyn=None, baslik="Resim Boyutu", orijinal_secenegi=False):
    """Kullanıcıdan hazır veya özel bir görsel boyutu seçmesini ister."""
    from arayuz.embedded import create_tk_dialog

    pencere = create_tk_dialog(ebeveyn)
    pencere.title(baslik)
    pencere.resizable(False, False)
    pencere.configure(bg="#1e272e")
    if ebeveyn: pencere.transient(ebeveyn)
    pencere.grab_set()

    sonuc = {"deger": None}
    create_styled_label(
        pencere,
        text="Hazır bir boyut seçin veya kendi değerinizi yazın (örn. 800x600):",
    ).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=12)

    secenekler = list(HAZIR_BOYUTLAR)
    if orijinal_secenegi: secenekler.insert(0, "Orijinal Boyut")
    secim = tk.StringVar(value=secenekler[0])
    combo = ttk.Combobox(
        pencere,
        textvariable=secim,
        values=secenekler,
        state="normal",
        width=20,)
    combo.grid(row=1, column=0, columnspan=2, padx=12, pady=(0, 12), sticky="ew")
    combo.focus_set()

    def onayla():
        try: sonuc["deger"] = boyut_metnini_coz(secim.get(), orijinal_secenegi)
        except ValueError as hata:
            messagebox.showerror("Hata", str(hata), parent=pencere)
            return
        pencere.destroy()

    create_animated_action_button(pencere, "Tamam", onayla, type="primary").grid(
        row=2, column=0, padx=(12, 6), pady=(0, 12), sticky="ew")
    create_animated_action_button(pencere, "İptal", pencere.destroy, type="danger").grid(
        row=2, column=1, padx=(6, 12), pady=(0, 12), sticky="ew")
    pencere.columnconfigure(0, weight=1)
    pencere.columnconfigure(1, weight=1)
    pencereyi_ortala(pencere, ebeveyn)
    pencere.wait_window()
    return sonuc["deger"]


def yol_secim_satiri(
    parent,
    etiket_metni,
    string_var,
    secim_fn,
    row,
    btn_text="Seç",
    bg="#0a1f33",
    fg="#ffffff",
    entry_bg="#0f2d4a",
    btn_bg="#0284c7",
    pad=None,
):
    """Tk formuna etiket, giriş ve seçim düğmesi ekler."""
    pad = pad or {"padx": 12, "pady": 6}
    tk.Label(
        parent,
        text=etiket_metni,
        bg=bg,
        fg=fg,
        font=("Segoe UI", 10),
    ).grid(row=row, column=0, sticky="w", **pad)
    entry = tk.Entry(
        parent,
        textvariable=string_var,
        width=1,
        bg=entry_bg,
        fg="white",
        insertbackground="white",
        relief="flat",
        font=("Segoe UI", 10),)
    entry.grid(row=row + 1, column=0, sticky="ew", **pad)
    button = tk.Button(
        parent,
        text=btn_text,
        command=secim_fn,
        bg=btn_bg,
        fg="white",
        relief="flat",
        font=("Segoe UI", 9, "bold"),
        cursor="hand2",
        activebackground="#0ea5e9",
        activeforeground="white",
        highlightthickness=0,
        bd=0,
        takefocus=False,
    )
    button.bind("<FocusIn>", lambda e: parent.focus_set())
    button.grid(row=row + 1, column=1, **pad)
    return entry, button


def ttk_yol_secim(
    parent,
    etiket,
    var,
    browse_fn,
    row,
    btn_text="Gozat",
    entry_width=50,
    btn_width=8,
    pady=7,
    state="normal",
):
    """ttk formuna etiket, giriş ve seçim düğmesi ekler."""
    label = ttk.Label(parent, text=etiket)
    label.grid(row=row, column=0, sticky="w", pady=pady)
    entry = ttk.Entry(parent, textvariable=var, width=entry_width, state=state)
    entry.grid(row=row, column=1, padx=(8, 4), pady=pady, sticky="ew")
    button = ttk.Button(
        parent,
        text=btn_text,
        command=browse_fn,
        width=btn_width,
        state=state,)
    button.grid(row=row, column=2, pady=pady)
    return label, entry, button


def ctk_yol_secim(
    parent,
    etiket,
    var,
    browse_fn,
    row,
    btn_text="Seç",
    ctk_module=None,
    pady=5,
):
    """CustomTkinter formuna etiket, giriş ve seçim düğmesi ekler."""
    if ctk_module is None: import customtkinter as ctk_module
    label = ctk_module.CTkLabel(
        parent,
        text=etiket,
        font=("Segoe UI", 12, "bold"),
        text_color="#FFFFFF",)
    label.grid(row=row, column=0, sticky="w", pady=pady, padx=10)
    entry = ctk_module.CTkEntry(
        parent,
        textvariable=var,
        width=180,
        border_color="#4DB8FF",
        fg_color="#112240",
        text_color="#FFFFFF",)
    entry.grid(row=row, column=1, padx=8, pady=pady, sticky="ew")
    button = ctk_module.CTkButton(
        parent,
        text=btn_text,
        width=68,
        fg_color="#007BFF",
        hover_color="#4DB8FF",
        text_color="#FFFFFF",
        font=("Segoe UI", 13, "bold"),
        command=browse_fn,)
    button.grid(row=row, column=2, pady=pady, padx=8)
    return label, entry, button
