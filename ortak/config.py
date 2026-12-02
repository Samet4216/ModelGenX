"""Ortam değişkenlerinden okunan merkezi uygulama yapılandırması."""

import os
import sys
from pathlib import Path

PROJE_KOKU = Path(__file__).resolve().parent.parent
ENV_DOSYASI = PROJE_KOKU / ".env"

VARSAYILAN_DRIVE_HEDEF = r"G:\Drive'ım\POYRAZ-ModelArşivi\Dataset_Hazırlık"


def _env_dosyasini_yukle():
    """python-dotenv kuruluysa proje kökündeki `.env` dosyasını yükler."""
    try: from dotenv import load_dotenv
    except ImportError: return False
    load_dotenv(dotenv_path=ENV_DOSYASI)
    return True


_env_dosyasini_yukle()


class Config:
    """Uygulamanın çalışma zamanı ayarlarına tek erişim noktası."""

    @staticmethod
    def get_python_path():
        """Geçerli `POYRAZ_PYTHON` yolunu veya çalışan Python'ı döndürür."""
        ayarli_python = os.environ.get("POYRAZ_PYTHON")
        if ayarli_python and os.path.exists(ayarli_python): return ayarli_python
        return sys.executable

    @staticmethod
    def get_drive_hedef():
        """Görev ZIP'lerinin izlendiği Drive dizinini döndürür."""
        return os.environ.get("DRIVE_HEDEF", VARSAYILAN_DRIVE_HEDEF)


config = Config()
