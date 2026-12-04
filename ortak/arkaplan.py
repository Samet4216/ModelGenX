"""Arka plan iş parçacığı ve görev hata yönetimi."""
import logging
import threading
from tkinter import messagebox
from ortak.log import gunluk_yaz
LOGGER = logging.getLogger("ARKAPLAN")
def arkaplanda_baslat(
    gorev_fn,
    parent=None,
    baslangic_mesaji=None,
    bitis_mesaji=None,
    hata_mesaji="İşlem sırasında hata oluştu: {e}",
    hata_diyalogu_goster=True,
    on_complete=None,
    on_error=None,
):
    """Verilen parametresiz görevi daemon bir thread içinde çalıştırır.

    Çökme durumunda sessizce yutulmasını önler; loglar, konsola basar ve
    parent penceresi üzerinde kullanıcıya hata diyalogu (messagebox) fırlatır.
    """
    def isci():
        if baslangic_mesaji and parent: gunluk_yaz(parent, baslangic_mesaji)
        try:
            gorev_fn()
            if bitis_mesaji and parent: gunluk_yaz(parent, bitis_mesaji)
            if on_complete:
                try:
                    if parent and hasattr(parent, "after"): parent.after(0, on_complete)
                    else: on_complete()
                except Exception: pass
        except Exception as hata:
            err_obj = hata
            err_str = str(hata)
            LOGGER.exception("Arka plan görevi çöktü: %s", err_str)
            metin = hata_mesaji.format(e=err_str) if hata_mesaji else f"Hata oluştu: {err_str}"
            if parent:
                gunluk_yaz(parent, metin)
                if hata_diyalogu_goster and hasattr(parent, "after"):
                    def _hata_ac(h_text=err_str):
                        try:
                            pencere_hedef = parent if hasattr(parent, "winfo_exists") and parent.winfo_exists() else None
                            messagebox.showerror(
                                "İşlem Hatası",
                                f"Arka plan işlemi beklenmeyen bir hatayla karşılaştı:\n\n{h_text}",
                                parent=pencere_hedef,
                            )
                        except Exception: pass
                    try: parent.after(0, _hata_ac)
                    except Exception: pass
            if on_error:
                try:
                    if parent and hasattr(parent, "after"): parent.after(0, lambda h=err_obj: on_error(h))
                    else: on_error(err_obj)
                except Exception: pass
    thread = threading.Thread(target=isci, daemon=True)
    thread.start()
    return thread


def arkaplanda_calistir(widget, fn, on_ok=None, on_err=None):
    """Bir işlevi arka plan thread'inde çalıştırır; sonucu güvenle Tk ana thread'ine aktarır."""
    def _worker():
        try:
            res = fn()
            if on_ok is not None:
                def _deliver_ok():
                    try:
                        if widget is None or not hasattr(widget, "winfo_exists") or widget.winfo_exists(): on_ok(res)
                    except Exception: pass
                if widget is not None and hasattr(widget, "after"): widget.after(0, _deliver_ok)
                else: _deliver_ok()
        except Exception as exc:
            if on_err is not None:
                err_obj = exc
                def _deliver_err():
                    try:
                        if widget is None or not hasattr(widget, "winfo_exists") or widget.winfo_exists(): on_err(err_obj)
                    except Exception: pass
                if widget is not None and hasattr(widget, "after"): widget.after(0, _deliver_err)
                else: _deliver_err()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    return t
