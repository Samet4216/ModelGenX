import os
import subprocess
import threading
import sys

def masaustu_bildirim_gonder(baslik: str, mesaj: str, durum: str = "info"):
    """
    Windows masaüstü bildirim sistemi.
    Öncelikle plyer kütüphanesini dener; başarısız olursa PowerShell Windows.UI.Notifications
    toast API'sini çağırır.
    """
    def _worker():
        basarili = False
        # 1. YÖNTEM: Plyer (Varsa ve destekliyorsa)
        try:
            from plyer import notification
            notification.notify(
                title=str(baslik)[:60],
                message=str(mesaj)[:250],
                app_name="ModelGen-X",
                timeout=8
            )
            basarili = True
        except Exception:
            pass

        # 2. YÖNTEM: Windows Native PowerShell Toast Notification
        if not basarili and sys.platform.startswith("win"):
            try:
                temiz_baslik = str(baslik).replace("'", " ").replace('"', ' ').replace("\n", " ")[:60]
                temiz_mesaj = str(mesaj).replace("'", " ").replace('"', ' ').replace("\n", " ")[:250]
                
                ps_script = (
                    "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null; "
                    "$t = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
                    "$n = $t.GetElementsByTagName('text'); "
                    f"$n.Item(0).InnerText = '{temiz_baslik}'; "
                    f"$n.Item(1).InnerText = '{temiz_mesaj}'; "
                    "$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe'; "
                    "$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app); "
                    "$toast = New-Object Windows.UI.Notifications.ToastNotification $t; "
                    "$notifier.Show($toast)"
                )
                subprocess.run(
                    ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                    capture_output=True,
                    timeout=5
                )
                basarili = True
            except Exception:
                pass

    threading.Thread(target=_worker, daemon=True).start()

if __name__ == "__main__":
    masaustu_bildirim_gonder("EVREN AI - Model Başarılı", "Eğitim tamamlandı! mAP@50: %91.5")
    print("Bildirim tetiklendi.")
