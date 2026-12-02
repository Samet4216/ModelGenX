"""Terminal ve ana uygulama için ortak günlükleme giriş noktası."""

try:
    from rich.console import Console

    console = Console()
    RICH_AVAILABLE = True
except ImportError:
    console = None
    RICH_AVAILABLE = False


_TEMIZLENECEK_PREFIXLER = (
    "[OK] ", "[OK]",
    "[SUCCESS] ", "[SUCCESS]",
    "[INFO] ", "[INFO]",
    "[!!] ", "[!!]",
    "[ERROR] ", "[ERROR]",
    "[HATA] ", "[HATA]",
    "[+] ", "[+]",
    "[WARN] ", "[WARN]",
    "[UYARI] ", "[UYARI]",
    "[BİLGİ] ", "[BİLGİ]",
    "[SİSTEM] ", "[SİSTEM]",
    "[SİS] ", "[SİS]",
    "[BAŞ] ", "[BAŞ]",
    "[HTA] ", "[HTA]",
    "[UYR] ", "[UYR]",
    "[BİL] ", "[BİL]",
    "[DTY] ", "[DTY]",
    "[FRAME ÇEK] ", "[FRAME ÇEK]",
    "[BULUT] ", "[BULUT]",
    "✅ ", "❌ ", "⚠️ ", "⚠ ",
    "⏭️  ", "⏭️ ", "⏭️",
    "ℹ  ", "ℹ ", "ℹ",
    "✓  ", "✓ ", "✓",
    "✗  ", "✗ ", "✗",
    "!  ", "! ",
    "►  ", "► ",
    ">> ", ">>",
)


def log_seviyesi_belirle(mesaj):
    """Eski mesaj işaretlerinden standart log seviyesini belirler."""
    kucuk_mesaj = str(mesaj).lower()
    if "recoverable" in kucuk_mesaj or "multi-context" in kucuk_mesaj:
        return "info"
    if any(k in kucuk_mesaj for k in ("hata", "başarısız", "bulunamadi", "failed", "error", "[!!]", "❌", "geçersiz", "reddedildi")):
        return "error"
    if any(k in kucuk_mesaj for k in ("uyarı", "uyari", "warning", "[warn]", "⚠️", "⚠", "dikkat")):
        return "warning"
    if any(k in kucuk_mesaj for k in ("[ok]", "✅", "[+]", "başarılı", "başarıyla", "bitti", "tamamlandı", "kaydedildi")):
        return "success"
    if any(k in kucuk_mesaj for k in ("space", "durduruldu", "atlandı", "atlandi", "geçildi")):
        return "action"
    return "info"


def mesaji_temizle(mesaj):
    """Eski log işaretlerini ve simgeleri kullanıcıya gösterilen metinden kaldırır."""
    temiz = str(mesaj).strip()
    degisti = True
    while degisti:
        degisti = False
        for prefix in _TEMIZLENECEK_PREFIXLER:
            if temiz.startswith(prefix):
                temiz = temiz[len(prefix):].lstrip(" :]·-")
                degisti = True
    return temiz


def _terminal_mesaji(seviye, temiz_mesaj):
    if not RICH_AVAILABLE:
        return f"[{seviye.upper()}] {temiz_mesaj}"
    bicimler = {
        "success": "[bold green]✓ SUCCESS:[/bold green]",
        "error": "[bold red]✗ ERROR:[/bold red]",
        "warning": "[bold yellow]! WARNING:[/bold yellow]",
        "action": "[bold magenta]► ACTION:[/bold magenta]",
        "info": "[bold cyan]ℹ INFO:[/bold cyan]",
    }
    return f"{bicimler.get(seviye, bicimler['info'])} {temiz_mesaj}"


def arayuz_logunu_bicimlendir(mesaj, seviye=None):
    """Ham mesajı terminal panelinin metin, renk etiketi ve seviyesine çevirir."""
    import logging

    temiz_girdi = mesaji_temizle(mesaj)
    kucuk = temiz_girdi.lower()

    if "recoverable" in kucuk or "multi-context" in kucuk:
        return temiz_girdi, "info", logging.INFO

    if seviye:
        sev_str = str(seviye).lower()
        if sev_str in ("error", "err", "hta", "hata"):
            return temiz_girdi, "err", logging.ERROR
        if sev_str in ("warning", "warn", "uyr", "uyari"):
            return temiz_girdi, "warn", logging.WARNING
        if sev_str in ("success", "ok", "bas", "basari"):
            return temiz_girdi, "ok", logging.INFO

    if any(k in kucuk for k in ("hata", "başarısız", "bulunamadi", "failed", "error", "çöktü", "eksik", "geçersiz", "reddedildi")):
        etiket, log_lvl = "err", logging.ERROR
    elif any(k in kucuk for k in ("uyari", "uyarı", "warning", "atlandı", "atlandi", "dikkat")):
        etiket, log_lvl = "warn", logging.WARNING
    elif any(k in kucuk for k in ("bitti", "tamamlandı", "başarılı", "başarıyla", "kaydedildi", "indirildi", "güncellendi")):
        etiket, log_lvl = "ok", logging.INFO
    elif any(k in kucuk for k in (">>", "başlatıldı", "işleniyor", "taranıyor", "senkron")):
        etiket, log_lvl = "cmd", logging.INFO
    else:
        etiket, log_lvl = "info", logging.INFO

    return temiz_girdi, etiket, log_lvl


def gunluk_yaz(ebeveyn, mesaj, seviye=None):
    """Mesajı ana uygulamanın canlı günlüğüne veya terminale gönderir."""
    seviye = seviye or log_seviyesi_belirle(mesaj)
    temiz_mesaj = mesaji_temizle(mesaj)

    if ebeveyn:
        try:
            if hasattr(ebeveyn, "CanliLog"):
                ebeveyn.CanliLog(temiz_mesaj, seviye)
                return
            if hasattr(ebeveyn, "winfo_toplevel"):
                ust = ebeveyn.winfo_toplevel()
                if hasattr(ust, "CanliLog"):
                    if hasattr(ust, "after"):
                        ust.after(0, lambda h=ust, m=temiz_mesaj, s=seviye: h.CanliLog(m, s))
                    else:
                        ust.CanliLog(temiz_mesaj, seviye)
                    return
        except Exception:
            pass

    terminal_mesaj = _terminal_mesaji(seviye, temiz_mesaj)
    if RICH_AVAILABLE:
        try:
            console.print(terminal_mesaj)
        except UnicodeEncodeError:
            kodlama = getattr(console.file, "encoding", None) or "ascii"
            guvenli = terminal_mesaj.encode(kodlama, errors="replace").decode(kodlama)
            print(guvenli)
    else:
        print(terminal_mesaj)
