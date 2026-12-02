"""Windows için sıfır bağımlılıklı (ctypes) Tkinter Sürükle-Bırak (Drag & Drop) yardımcısı."""

import ctypes
import os
import sys
from ctypes import wintypes

WM_DROPFILES = 0x0233
GWL_WNDPROC = -4

# Aktif kancaları GC'den korumak için saklar: {hwnd: (old_proc, new_proc_cfunc)}
_AKTIF_KANCALAR = {}


def _win_dnd_destekli_mi() -> bool:
    return sys.platform == "win32" and os.name == "nt"


def surukle_birak_bagla(widget, dosya_birakildi_cb):
    """Verilen Tkinter widget/penceresinin toplevel penceresine Windows Drag & Drop bağlar.

    dosya_birakildi_cb(yollar: list[str]) fonksiyonu ana Tk thread'inde çağrılır.
    """
    if not _win_dnd_destekli_mi():
        return False

    try:
        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32

        is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
        LONG_PTR = ctypes.c_longlong if is_64 else ctypes.c_long
        WNDPROC = ctypes.WINFUNCTYPE(
            LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
        )

        set_wnd_long = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW
        set_wnd_long.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
        set_wnd_long.restype = LONG_PTR

        call_wnd_proc = user32.CallWindowProcW
        call_wnd_proc.argtypes = [LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        call_wnd_proc.restype = LONG_PTR

        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        shell32.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragFinish.argtypes = [wintypes.HANDLE]

        def _kur():
            if not widget.winfo_exists():
                return
            try:
                top = widget.winfo_toplevel()
                hwnd = user32.GetParent(top.winfo_id()) or top.winfo_id()
                if not hwnd:
                    return

                # Aynı HWND üzerinde daha önce kanca varsa eskiyi geri yükle
                if hwnd in _AKTIF_KANCALAR:
                    eski_proc, _ = _AKTIF_KANCALAR.pop(hwnd)
                    try:
                        set_wnd_long(hwnd, GWL_WNDPROC, eski_proc)
                    except Exception:
                        pass

                shell32.DragAcceptFiles(hwnd, True)

                eski_proc_ref = [0]

                def _wnd_proc(h, msg, wparam, lparam):
                    if msg == WM_DROPFILES:
                        try:
                            hdrop = wintypes.HANDLE(wparam)
                            adet = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
                            yollar = []
                            for i in range(adet):
                                uzunluk = shell32.DragQueryFileW(hdrop, i, None, 0)
                                buf = ctypes.create_unicode_buffer(uzunluk + 1)
                                shell32.DragQueryFileW(hdrop, i, buf, uzunluk + 1)
                                if buf.value:
                                    yollar.append(buf.value)
                            shell32.DragFinish(hdrop)
                            if yollar and widget.winfo_exists():
                                widget.after(0, lambda y=yollar: dosya_birakildi_cb(y))
                        except Exception:
                            pass
                        return 0
                    return call_wnd_proc(eski_proc_ref[0], h, msg, wparam, lparam)

                yeni_proc = WNDPROC(_wnd_proc)
                yeni_ptr = ctypes.cast(yeni_proc, ctypes.c_void_p).value
                eski_proc = set_wnd_long(hwnd, GWL_WNDPROC, yeni_ptr)
                eski_proc_ref[0] = eski_proc
                _AKTIF_KANCALAR[hwnd] = (eski_proc, yeni_proc)

                def _temizle(_event=None):
                    if hwnd in _AKTIF_KANCALAR:
                        orig, _ = _AKTIF_KANCALAR.pop(hwnd)
                        try:
                            set_wnd_long(hwnd, GWL_WNDPROC, orig)
                            shell32.DragAcceptFiles(hwnd, False)
                        except Exception:
                            pass

                widget.bind("<Destroy>", _temizle, add="+")
            except Exception:
                pass

        widget.after(150, _kur)
        return True
    except Exception:
        return False
