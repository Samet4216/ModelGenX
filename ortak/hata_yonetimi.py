"""Kullanıcı tarafından başlatılan işlemler için güvenli hata sınırı."""

import functools
import logging
import traceback
from tkinter import messagebox

from ortak.log import gunluk_yaz

LOGGER = logging.getLogger(__name__)


def _parent_bul(args, kwargs, parent_arg_idx):
    if len(args) > parent_arg_idx: return args[parent_arg_idx]
    return kwargs.get("parent", kwargs.get("app"))


def _hata_penceresi_goster(parent, hata_mesaji, hata):
    metin = f"{hata_mesaji}:\n\n{hata}"
    try:
        if parent and hasattr(parent, "winfo_exists") and parent.winfo_exists():
            messagebox.showerror("İşlem Hatası", metin, parent=parent)
            if hasattr(parent, "focus_force"): parent.focus_force()
        else: messagebox.showerror("İşlem Hatası", metin)
    except Exception:
        # Kapanmış bir Tk penceresine hata göstermeye çalışmak ikinci bir hata
        # üretmemeli.
        pass


def guvenli_islem(parent_arg_idx=0, hata_mesaji="Bir hata oluştu"):
    """Fonksiyon istisnalarını loglayan ve kullanıcıya gösteren dekoratör."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try: return func(*args, **kwargs)
            except Exception as hata:
                parent = _parent_bul(args, kwargs, parent_arg_idx)
                gunluk_yaz(parent, f"[!!] {hata_mesaji}: {hata}")
                LOGGER.error(
                    "[%s HATASI] Detay:\n%s",
                    func.__name__,
                    traceback.format_exc(),)
                _hata_penceresi_goster(parent, hata_mesaji, hata)
                return None

        return wrapper

    return decorator
