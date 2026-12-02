"""Eski araç pencerelerini ana çalışma alanına gömen uyumluluk katmanı."""

import queue
import threading
import time
import tkinter as tk

import customtkinter as ctk

_ARKA_PLAN_UI_KUYRUGU = queue.Queue()
_ORIJINAL_TK_AFTER = tk.Misc.after
_ORIJINAL_TK_WINFO_EXISTS = tk.Misc.winfo_exists
_POLLER_AKTIF_ROOTLAR = set()


def arka_plan_ui_kuyrugunu_isle(max_islem=64):
    """Arka plan thread'lerinden kuyruğa atılan UI çağrılarını ana thread'de güvenle çalıştırır."""
    islenen = 0
    while islenen < max_islem:
        try:
            widget, ms, func, args = _ARKA_PLAN_UI_KUYRUGU.get_nowait()
        except queue.Empty:
            break
        islenen += 1
        try:
            if widget is None or not _ORIJINAL_TK_WINFO_EXISTS(widget):
                continue
            gecikme = 0 if ms in (None, "idle") else int(ms)
            if gecikme <= 0:
                func(*args)
            else:
                _ORIJINAL_TK_AFTER(widget, gecikme, func, *args)
        except Exception:
            pass
    return not _ARKA_PLAN_UI_KUYRUGU.empty()


def _ana_thread_poller_baslat(widget):
    """Verilen widget'ın kök Tk penceresinde arka plan UI kuyruğu izleyicisini başlatır."""
    if threading.current_thread() is not threading.main_thread():
        return
    try:
        root = widget._root() if hasattr(widget, "_root") else widget.winfo_toplevel()
        if root is None:
            return
        root_id = id(root)
        if root_id in _POLLER_AKTIF_ROOTLAR:
            return
        _POLLER_AKTIF_ROOTLAR.add(root_id)

        def _tick():
            try:
                if not _ORIJINAL_TK_WINFO_EXISTS(root) or getattr(root, "_closing_app", False):
                    _POLLER_AKTIF_ROOTLAR.discard(root_id)
                    return
                daha_var = arka_plan_ui_kuyrugunu_isle(max_islem=64)
                _ORIJINAL_TK_AFTER(root, 10 if daha_var else 25, _tick)
            except Exception:
                _POLLER_AKTIF_ROOTLAR.discard(root_id)

        _ORIJINAL_TK_AFTER(root, 20, _tick)
    except Exception:
        pass


def _guvenli_tk_after(self, ms="idle", func=None, *args):
    """Arka plan thread'lerinden yapılan .after() çağrılarını Tcl C katmanına sokmadan kuyruğa alır."""
    if threading.current_thread() is threading.main_thread():
        return _ORIJINAL_TK_AFTER(self, ms, func, *args)
    if func is None:
        try:
            time.sleep(max(0.0, float(ms) / 1000.0))
        except Exception:
            pass
        return None
    _ARKA_PLAN_UI_KUYRUGU.put_nowait((self, ms, func, args))
    return "bg_queued"


def _guvenli_tk_winfo_exists(self):
    """Arka plan thread'lerinden yapılan .winfo_exists() çağrılarının Tcl C katmanını çökertmesini önler."""
    if threading.current_thread() is threading.main_thread():
        try:
            return bool(_ORIJINAL_TK_WINFO_EXISTS(self))
        except Exception:
            return False
    return (
        not getattr(self, "_closing_app", False)
        and not getattr(self, "_closing", False)
        and getattr(self, "_w", None) is not None
    )


if getattr(tk.Misc.after, "__name__", "") != "_guvenli_tk_after":
    tk.Misc.after = _guvenli_tk_after
if getattr(tk.Misc.winfo_exists, "__name__", "") != "_guvenli_tk_winfo_exists":
    tk.Misc.winfo_exists = _guvenli_tk_winfo_exists


def _panel_host_bul(widget): return getattr(widget, "_panel_host", None) or getattr(widget, "panel_host", None)


class _WindowMethods:
    """Toplevel için yazılmış ekranların kullandığı küçük pencere API'si."""

    def _setup_window_methods(self, host):
        self._panel_host = host
        self._panel_title = ""
        self._close_handler = None
        self._closing = False
        _ana_thread_poller_baslat(self)

    def title(self, value=None):
        if value is not None:
            self._panel_title = value
            if self._panel_host: self._panel_host.set_title(value)
        return self._panel_title

    def geometry(self, value=None): return ""

    def minsize(self, width=None, height=None): return None

    def maxsize(self, width=None, height=None): return None

    def resizable(self, width=None, height=None): return None

    def transient(self, master=None): return None

    def grab_set(self): return None

    def grab_release(self): return None

    def protocol(self, name, callback=None):
        if name == "WM_DELETE_WINDOW" and callback is not None: self._close_handler = callback
        return self._close_handler

    def wait_window(self, window=None): return tk.Misc.wait_window(self, window or self)

    def state(self, value=None): return "normal"

    def attributes(self, *args): return None

    def withdraw(self): self.pack_forget()

    def deiconify(self): self.pack(fill="both", expand=True)

    def after(self, ms, func=None, *args):
        """Arka plan thread'lerinden yapılan UI çağrılarını güvenle ana döngüye iletir."""
        return _guvenli_tk_after(self, ms, func, *args)

    def close_panel(self):
        if self._closing: return
        self._closing = True
        try:
            if self._close_handler and self.winfo_exists(): self._close_handler()
        finally:
            if self.winfo_exists(): self.destroy()

    def destroy(self):
        host = self._panel_host
        aktif_panel = host is not None and host.current_panel is self
        if aktif_panel: host.current_panel = None
        super().destroy()
        if host is not None:
            try: host.on_panel_destroyed(self)
            except Exception: pass
        elif aktif_panel:
            nesil = host._generation
            host.after_idle(lambda: host.show_no_panel_message(nesil))


class EmbeddedTkPanel(_WindowMethods, tk.Frame):
    def __init__(self, app, **kwargs):
        host = getattr(app, "panel_host", None)
        if host is not None and host.content_parent is None: raise RuntimeError("Görev ekranı artık etkin değil")
        super().__init__(host.content_parent if host else app, **kwargs)
        self._setup_window_methods(host)
        if host: host.mount_panel(self)
        else: self.pack(fill="both", expand=True)


class EmbeddedCTkPanel(_WindowMethods, ctk.CTkFrame):
    def __init__(self, app, **kwargs):
        host = getattr(app, "panel_host", None)
        if host is not None and host.content_parent is None: raise RuntimeError("Görev ekranı artık etkin değil")
        super().__init__(host.content_parent if host else app, **kwargs)
        self._setup_window_methods(host)
        if host: host.mount_panel(self)
        else: self.pack(fill="both", expand=True)


class EmbeddedTkDialog(_WindowMethods, tk.Frame):
    """Alt aracı aynı alanda gösterir ve kapanınca önceki araca döner."""

    def __init__(self, parent):
        host = _panel_host_bul(parent)
        if host is None or host.content_parent is None: raise RuntimeError("Alt panel için etkin bir çalışma alanı bulunamadı")
        super().__init__(host.content_parent)
        self._setup_window_methods(host)
        self._previous_panel = host.current_panel
        self._previous_title = host.title_label.cget("text")
        if self._previous_panel is not None: self._previous_panel.pack_forget()
        host.current_panel = self
        host.update_back_button()
        self.pack(fill="both", expand=True)
        host.after_idle(host._update_scroll_region)

    def destroy(self):
        host = self._panel_host
        onceki = self._previous_panel
        if host is not None and host.current_panel is self:
            host.current_panel = onceki if onceki is not None and onceki.winfo_exists() else None
            host.set_title(self._previous_title)
            host.update_back_button()
            if host.current_panel is not None: onceki.pack(fill="both", expand=True)
        tk.Frame.destroy(self)
        if host is not None: host.after_idle(host._update_scroll_region)


def create_tk_panel(parent):
    """Ana uygulamada gömülü panel, bağımsız kullanımda Toplevel üretir."""
    if getattr(parent, "panel_host", None) is not None: return EmbeddedTkPanel(parent)
    return tk.Toplevel(parent)


def create_ctk_panel(parent):
    if getattr(parent, "panel_host", None) is not None: return EmbeddedCTkPanel(parent)
    return ctk.CTkToplevel(parent)


def create_tk_dialog(parent):
    host = _panel_host_bul(parent)
    if host is not None:
        if host.content_parent is None: raise RuntimeError("Alt görev ekranı artık etkin değil")
        return EmbeddedTkDialog(parent)
    return tk.Toplevel(parent)
