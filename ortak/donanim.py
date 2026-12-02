"""Sistem donanım (GPU / CUDA / CPU) tespit yardımcıları.

Ağır kütüphaneler (torch vb.) yüklenmeden önce anında (0.05s) donanım
bilgisini okumak ve önbelleğe almak için kullanılır.
"""

import subprocess
import threading

_donanim_bilgisi = None
_kilit = threading.Lock()


def gpu_bilgisi_al():
    """GPU / CUDA ve cihaz adını çok hızlı bir şekilde tespit eder.

    İlk çağrıda 'nvidia-smi' aracılığıyla donanımı doğrudan sorgular (~0.05 sn).
    Torch import edilmesini gerektirmez; böylece modül açılışlarında saniyelerce
    süren donma ve gecikmeleri tamamen ortadan kaldırır.

    Döndürür:
        (has_cuda: bool, gpu_name: str, badge_text: str, badge_fg: str)
    """
    global _donanim_bilgisi
    with _kilit:
        if _donanim_bilgisi is not None:
            return _donanim_bilgisi

        has_cuda = False
        gpu_name = "CPU İşlemci"

        try:
            cikti = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=0.6,
            )
            satirlar = [s.strip() for s in cikti.strip().splitlines() if s.strip()]
            if satirlar:
                gpu_name = satirlar[0]
                has_cuda = True
        except Exception:
            # nvidia-smi bulunamadıysa veya hata verdiyse torch fallback (arka planda)
            try:
                import sys
                if "torch" in sys.modules:
                    import torch
                    if torch.cuda.is_available():
                        has_cuda = True
                        gpu_name = torch.cuda.get_device_name(0)
            except Exception:
                pass

        if has_cuda:
            badge_text = f"🟢 Donanım: {gpu_name} (CUDA Aktif)"
            badge_fg = "#10b981"
        else:
            badge_text = "⚪ Donanım: CPU Modu"
            badge_fg = "#94a3b8"

        _donanim_bilgisi = (has_cuda, gpu_name, badge_text, badge_fg)
        return _donanim_bilgisi
