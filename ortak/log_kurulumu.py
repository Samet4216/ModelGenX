"""Dosya logunu ve stdout/stderr yönlendirmesini kurar."""

import logging
import sys
from datetime import datetime


class StreamToLogger:
    def __init__(self, logger, log_level=logging.INFO):
        self.logger = logger
        self.log_level = log_level

    def write(self, buffer):
        for satir in buffer.rstrip().splitlines():
            if satir.strip(): self.logger.log(self.log_level, satir.rstrip())

    def flush(self): return None


def loglamayi_kur(proje_koku):
    """Oturum log dosyasını oluşturur ve yolunu döndürür."""
    log_klasoru = proje_koku / "logs"
    log_klasoru.mkdir(exist_ok=True)
    log_dosyasi = log_klasoru / f"poyraz_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        filename=str(log_dosyasi),
        filemode="a",
        format="%(asctime)s [%(name)s] [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        level=logging.INFO,
        encoding="utf-8",
        force=True,)
    for ad in ("PIL", "matplotlib", "matplotlib.font_manager"): logging.getLogger(ad).setLevel(logging.WARNING)
    sys.stdout = StreamToLogger(logging.getLogger("STDOUT"), logging.INFO)
    sys.stderr = StreamToLogger(logging.getLogger("STDERR"), logging.ERROR)
    return log_dosyasi
