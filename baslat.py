"""POYRAZ Dataset Generator başlangıç noktası."""

import subprocess
import sys
import warnings
from pathlib import Path

import customtkinter as ctk

from arayuz.menu import menuyu_yukle
from arayuz.uygulama import KontrolPaneli
from ortak.config import config
from ortak.log_kurulumu import loglamayi_kur

ROOT_DIR = Path(__file__).resolve().parent
MENU_DATA = menuyu_yukle(ROOT_DIR / "menu_config.json")
LOG_FILE = None


def _dpi_farkindaligini_ac():
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception: pass
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "poyraz.modelgenx.datasetgenerator.3.1"
        )
    except Exception: pass


def _restart_with_configured_python():
    hedef = Path(config.get_python_path())
    if not hedef.exists() or hedef.resolve() == Path(sys.executable).resolve(): return
    subprocess.Popen(
        [str(hedef), str(Path(__file__).resolve()), *sys.argv[1:]],
        cwd=str(ROOT_DIR),)
    raise SystemExit(0)


def main():
    global LOG_FILE

    warnings.filterwarnings(
        "ignore",
        message=r"Deprecated Feature: Support for Python version 3\.10.*",)
    _dpi_farkindaligini_ac()
    _restart_with_configured_python()
    LOG_FILE = loglamayi_kur(ROOT_DIR)

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    uygulama = KontrolPaneli(MENU_DATA, log_file=LOG_FILE)
    uygulama.mainloop()


if __name__ == "__main__": main()
