"""Roboflow profillerini saklama, doğrulama ve seçme işlemleri."""

import json
import logging
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from ortak.arayuz import pencereyi_ortala

ROBOFLOW_CONFIG_PATH = Path.home() / "poyraz_roboflow_config.json"
BOS_CONFIG = {"profiles": [], "active_index": -1}


def load_roboflow_config(config_path=ROBOFLOW_CONFIG_PATH):
    try:
        veri = json.loads(Path(config_path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError, TypeError):
        return dict(BOS_CONFIG)
    if not isinstance(veri, dict):
        return dict(BOS_CONFIG)
    if "api_key" in veri and "profiles" not in veri:
        return {
            "profiles": [
                {
                    "name": veri.get("project", "Varsayılan"),
                    "api_key": veri.get("api_key", ""),
                    "workspace": veri.get("workspace", ""),
                    "project": veri.get("project", ""),
                }
            ],
            "active_index": 0,
        }
    if not isinstance(veri.get("profiles"), list):
        return dict(BOS_CONFIG)
    return veri


def get_active_config(config_path=ROBOFLOW_CONFIG_PATH):
    config = load_roboflow_config(config_path)
    profiller = config.get("profiles", [])
    indeks = config.get("active_index", -1)
    if profiller and isinstance(indeks, int) and 0 <= indeks < len(profiller):
        return profiller[indeks]
    return profiller[0] if profiller else {}


def save_roboflow_config(api_key, workspace, project, config_path=ROBOFLOW_CONFIG_PATH):
    config = load_roboflow_config(config_path)
    profiller = config.get("profiles", [])
    aranan = (api_key, workspace, project)
    indeks = next(
        (
            i
            for i, profil in enumerate(profiller)
            if (
                profil.get("api_key"),
                profil.get("workspace"),
                profil.get("project"),
            )
            == aranan
        ),
        -1,
    )
    if indeks < 0:
        profiller.insert(
            0,
            {
                "name": project or "Yeni Hesap",
                "api_key": api_key,
                "workspace": workspace,
                "project": project,
            },
        )
        indeks = 0
    config.update(profiles=profiller, active_index=indeks)
    try:
        Path(config_path).write_text(
            json.dumps(config, ensure_ascii=False, indent=4), encoding="utf-8"
        )
        return True
    except OSError as hata:
        logging.getLogger(__name__).error("Roboflow ayarları kaydedilemedi: %s", hata)
        return False


def test_roboflow_connection(api_key, workspace, project_name):
    eksik = next(
        (
            ad
            for deger, ad in (
                (api_key, "API Key"),
                (workspace, "Workspace adı"),
                (project_name, "Proje adı"),
            )
            if not deger
        ),
        None,
    )
    if eksik:
        return False, f"{eksik} boş olamaz."
    try:
        from roboflow import Roboflow
    except ImportError:
        return False, "Roboflow kütüphanesi eksik ('pip install roboflow')."
    try:
        proje = Roboflow(api_key=api_key).workspace(workspace).project(project_name)
        return (
            (True, f"Bağlantı başarılı: {workspace}/{project_name}")
            if proje
            else (False, "Roboflow proje nesnesi alınamadı.")
        )
    except Exception as hata:
        return False, f"Roboflow bağlantısı kurulamadı: {hata}"


def get_roboflow_client_with_error(config_path=ROBOFLOW_CONFIG_PATH):
    try:
        from roboflow import Roboflow
    except ImportError:
        return None, "Roboflow kütüphanesi eksik ('pip install roboflow')."
    profil = get_active_config(config_path)
    api_key, workspace, proje_adi = (
        profil.get("api_key"),
        profil.get("workspace"),
        profil.get("project"),
    )
    if not all((api_key, workspace, proje_adi)):
        return None, "Roboflow API bilgileri eksik. Ayarlar ekranından hesap bilgilerini girin."
    try:
        return Roboflow(api_key=api_key).workspace(workspace).project(proje_adi), ""
    except Exception as hata:
        return None, str(hata)


def get_roboflow_client():
    istemci, _hata = get_roboflow_client_with_error()
    return istemci


def roboflow_ayarlari_penceresi(parent, on_success=None):
    from arayuz.embedded import create_tk_dialog

    config = load_roboflow_config()
    profiller = config.get("profiles", [])
    pencere = create_tk_dialog(parent)
    pencere.title("Roboflow Ayarları")
    pencere.geometry("520x400")
    pencere.configure(bg="#101d2c")
    pencere.transient(parent)
    pencere.grab_set()
    pencereyi_ortala(pencere, parent)

    tk.Label(
        pencere,
        text="Roboflow API Bilgileri",
        bg="#101d2c",
        fg="#70C4FF",
        font=("Segoe UI", 12, "bold"),
    ).pack(pady=12)
    form = tk.Frame(
        pencere,
        bg="#0c1724",
        bd=1,
        relief="flat",
        highlightthickness=1,
        highlightbackground="#1e2c3a",
        padx=16,
        pady=12,
    )
    form.pack(pady=5, padx=20, fill="x")
    alanlar = {}
    profil_var = tk.StringVar()
    tk.Label(
        form,
        text="Kayıtlı Hesaplar:",
        bg="#0c1724",
        fg="#e8f1f8",
        font=("Segoe UI", 10),
    ).grid(row=0, column=0, pady=6, sticky="w")
    profil_secimi = ttk.Combobox(form, textvariable=profil_var, state="readonly", width=32)
    profil_secimi["values"] = [
        f"{p.get('workspace')}/{p.get('project')}" for p in profiller
    ] or ["Kayıtlı hesap yok"]
    profil_secimi.grid(row=0, column=1, pady=6)
    for satir, (anahtar, metin) in enumerate(
        (
            ("api_key", "API Key:"),
            ("workspace", "Workspace Adı:"),
            ("project", "Proje Adı:"),
        ),
        1,
    ):
        tk.Label(
            form,
            text=metin,
            bg="#0c1724",
            fg="#e8f1f8",
            font=("Segoe UI", 10),
            width=14,
            anchor="w",
        ).grid(row=satir, column=0, pady=6, sticky="w")
        alanlar[anahtar] = tk.Entry(
            form,
            width=32,
            bg="#21364a",
            fg="white",
            insertbackground="white",
            relief="flat",
            font=("Segoe UI", 10),
            bd=0,
            highlightthickness=0,
        )
        alanlar[anahtar].grid(row=satir, column=1, pady=6, ipady=4)

    def profili_yukle(_olay=None):
        indeks = profil_secimi.current()
        if not 0 <= indeks < len(profiller):
            return
        for anahtar, giris in alanlar.items():
            giris.delete(0, tk.END)
            giris.insert(0, profiller[indeks].get(anahtar, ""))

    profil_secimi.bind("<<ComboboxSelected>>", profili_yukle)
    aktif = config.get("active_index", -1)
    if profiller and isinstance(aktif, int) and 0 <= aktif < len(profiller):
        profil_secimi.current(aktif)
        profili_yukle()

    durum = tk.Label(pencere, text="", bg="#101d2c", fg="#8faabd", font=("Segoe UI", 10))
    durum.pack(pady=4)
    butonlar = tk.Frame(pencere, bg="#101d2c")
    butonlar.pack(pady=(10, 5))

    def degerler():
        return tuple(alanlar[ad].get().strip() for ad in ("api_key", "workspace", "project"))

    def baglantiyi_test_et():
        bilgiler = degerler()
        durum.config(text="Bağlantı test ediliyor...", fg="#fbc531")
        test_butonu.config(state="disabled")

        def isci():
            basarili, mesaj = test_roboflow_connection(*bilgiler)

            def tamamla():
                test_butonu.config(state="normal")
                durum.config(
                    text="Bağlantı başarılı." if basarili else "Bağlantı başarısız.",
                    fg="#207868" if basarili else "#ff4757",
                )
                (messagebox.showinfo if basarili else messagebox.showerror)(
                    "Başarılı" if basarili else "Bağlantı Hatası", mesaj, parent=pencere
                )

            try:
                pencere.after(0, tamamla)
            except Exception:
                pass

        threading.Thread(target=isci, daemon=True).start()

    def kaydet():
        bilgiler = degerler()
        if not all(bilgiler):
            messagebox.showerror("Hata", "Lütfen tüm alanları doldurun.", parent=pencere)
            return
        if not save_roboflow_config(*bilgiler):
            messagebox.showerror("Hata", "Ayarlar kaydedilemedi.", parent=pencere)
            return
        messagebox.showinfo("Başarılı", "Roboflow ayarları kaydedildi.", parent=pencere)
        pencere.destroy()
        if on_success:
            on_success()

    test_butonu = tk.Button(
        butonlar,
        text="Bağlantıyı Test Et",
        command=baglantiyi_test_et,
        bg="#265573",
        activebackground="#2f668a",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        cursor="hand2",
        takefocus=False,
        padx=12,
        pady=6,
    )
    test_butonu.pack(side="left", padx=6)
    tk.Button(
        butonlar,
        text="Kaydet ve Seç",
        command=kaydet,
        bg="#207868",
        activebackground="#2a9480",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        cursor="hand2",
        takefocus=False,
        padx=12,
        pady=6,
    ).pack(side="left", padx=6)
    tk.Button(
        butonlar,
        text="İptal",
        command=pencere.destroy,
        bg="#3a4d5e",
        activebackground="#4d657b",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        relief="flat",
        bd=0,
        cursor="hand2",
        takefocus=False,
        padx=12,
        pady=6,
    ).pack(side="left", padx=6)
    return pencere
