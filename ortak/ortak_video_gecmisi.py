"""Ekip capinda YouTube indirme kaydi icin Supabase istemcisi."""

import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen

from ortak.guvenli_oturum import WindowsOturumDeposu

try: import keyring
except ImportError: keyring = None

VIDEO_ID_DESENI = re.compile(r"^[A-Za-z0-9_-]{11}$")
VARSAYILAN_SUPABASE_URL = "https://mjyfepdhcnoetvmybvzg.supabase.co"
VARSAYILAN_SUPABASE_ANAHTARI = "sb_publishable_6ucwDPj88dbzTUkW0iTIGA_Z4AMD5ly"


def youtube_video_id(url):
    if VIDEO_ID_DESENI.fullmatch(url or ""): return url
    ayrilmis = urlparse(url or "")
    host = (ayrilmis.hostname or "").lower()
    parcalar = ayrilmis.path.strip("/").split("/")
    if host in {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}:
        aday = parse_qs(ayrilmis.query).get("v", [""])[0] if parcalar[0] == "watch" else (
            parcalar[1] if len(parcalar) > 1 and parcalar[0] in {"shorts", "live", "embed"} else "")
    elif host == "youtu.be": aday = parcalar[0]
    else: aday = ""
    return aday if VIDEO_ID_DESENI.fullmatch(aday) else None


class OrtakGecmisHatasi(RuntimeError): pass


class OrtakVideoGecmisi:
    def __init__(self, url=None, anahtar=None, opener=urlopen, credential_store=None):
        # Eski çalışan sürümün ekip bağlantısı varsayılanlarını koru. Ortam
        # değişkeni verilirse yine öncelikli olarak o değer kullanılır.
        self.url = (
            url or os.getenv("POYRAZ_SUPABASE_URL", VARSAYILAN_SUPABASE_URL)
        ).rstrip("/")
        self.anahtar = anahtar or os.getenv(
            "POYRAZ_SUPABASE_PUBLISHABLE_KEY", VARSAYILAN_SUPABASE_ANAHTARI)
        self._opener = opener
        if credential_store is not None: self._credential_store = credential_store
        elif os.name == "nt":
            try: self._credential_store = WindowsOturumDeposu()
            except Exception: self._credential_store = keyring
        else: self._credential_store = keyring
        self._credential_service = "POYRAZ Video Gecmisi " + hashlib.sha256(self.url.encode()).hexdigest()[:16]
        self.hatirlama_hatasi = None
        self._access_token = self._refresh_token = None
        self._expires_at = 0
        self._token_lock = threading.RLock()
        self.user_id = self.email = None

    @property
    def yapilandirildi(self): return self.url.startswith("https://") and bool(self.anahtar)

    @property
    def bagli(self): return bool(self._access_token and self.user_id)

    def _istek(self, yol, method="GET", veri=None, token=None, tercih=None):
        if not self.yapilandirildi: raise OrtakGecmisHatasi("Ortak geçmiş kurulmamış. Supabase bağlantı bilgilerini kontrol edin.")
        headers = {"apikey": self.anahtar, "Accept": "application/json"}
        if token: headers["Authorization"] = f"Bearer {token}"
        if tercih: headers["Prefer"] = tercih
        payload = None
        if veri is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(veri, ensure_ascii=False).encode()
        istek = Request(f"{self.url}{yol}", data=payload, headers=headers, method=method)
        
        son_hata = None
        for deneme in range(2):
            try:
                with self._opener(istek, timeout=15) as yanit:
                    icerik = yanit.read()
                    return yanit.status, json.loads(icerik) if icerik else None
            except HTTPError as hata:
                try: ayrinti = json.loads(hata.read().decode())
                except (ValueError, UnicodeDecodeError): ayrinti = {}
                if hata.code == 409 and ayrinti.get("code") == "23505": return 409, ayrinti
                if hata.code in (401, 403): raise OrtakGecmisHatasi("Oturum veya erisim izni gecersiz; yeniden giris yapin.") from hata
                if hata.code == 521: raise OrtakGecmisHatasi("Supabase projesi dondurulmus (Uyku modunda). supabase.com/dashboard adresinden Restore edin.") from hata
                mesaj = ayrinti.get("msg") or ayrinti.get("message") or "Ayrinti yok"
                raise OrtakGecmisHatasi(f"Ortak gecmis HTTP {hata.code}: {mesaj}") from hata
            except (URLError, TimeoutError, OSError) as hata:
                son_hata = hata
                if deneme == 0:
                    time.sleep(1.0)
                    continue
                hata_metni = str(hata)
                if "11001" in hata_metni or "getaddrinfo" in hata_metni:
                    raise OrtakGecmisHatasi("İnternet veya DNS bağlantısı kurulamadı. Ağ bağlantınızı kontrol edip tekrar deneyin.") from hata
                if "timed out" in hata_metni:
                    raise OrtakGecmisHatasi("Bağlantı zaman aşımına uğradı. Lütfen tekrar deneyin.") from hata
                raise OrtakGecmisHatasi(f"Ortak geçmişe bağlanılamadı: {hata}") from hata
        if son_hata:
            raise OrtakGecmisHatasi(f"Ortak geçmişe bağlanılamadı: {son_hata}") from son_hata

    def giris_yap(self, email, sifre):
        _, veri = self._istek(
            "/auth/v1/token?grant_type=password", "POST",
            {"email": email.strip(), "password": sifre},)
        self._oturumu_kaydet(veri)
        return True

    def oturumu_geri_yukle(self):
        if not self.yapilandirildi or self._credential_store is None: return False
        try: token = self._credential_store.get_password(self._credential_service, "team-session")
        except Exception as hata:
            self.hatirlama_hatasi = str(hata)
            return False
        if not token: return False
        _, veri = self._istek(
            "/auth/v1/token?grant_type=refresh_token", "POST", {"refresh_token": token})
        self._oturumu_kaydet(veri)
        return True

    def oturumu_kapat(self):
        with self._token_lock:
            self._access_token = self._refresh_token = None
            self._expires_at = 0
            self.user_id = self.email = None
            if self._credential_store:
                try: self._credential_store.delete_password(self._credential_service, "team-session")
                except Exception: pass

    def _oturumu_kaydet(self, veri):
        self._access_token = veri["access_token"]
        self._refresh_token = veri["refresh_token"]
        self._expires_at = time.time() + int(veri.get("expires_in", 3600)) - 60
        self.user_id = veri["user"]["id"]
        self.email = veri["user"].get("email") or "Ekip uyesi"
        if not self._credential_store:
            self.hatirlama_hatasi = "Guvenli oturum deposu kullanilamiyor."
            return
        try:
            self._credential_store.set_password(
                self._credential_service, "team-session", self._refresh_token)
            self.hatirlama_hatasi = None
        except Exception as hata: self.hatirlama_hatasi = str(hata)

    def _token(self):
        with self._token_lock:
            if not self.bagli: raise OrtakGecmisHatasi("Once ortak gecmise giris yapin.")
            if time.time() >= self._expires_at:
                _, veri = self._istek(
                    "/auth/v1/token?grant_type=refresh_token", "POST",
                    {"refresh_token": self._refresh_token},)
                self._oturumu_kaydet(veri)
            return self._access_token

    def video_kaydi(self, video_id):
        _, kayitlar = self._istek(
            f"/rest/v1/video_registry?video_id=eq.{quote(video_id)}&select=*",
            token=self._token(),)
        return kayitlar[0] if kayitlar else None

    def indirmeyi_ayir(self, video_id, url):
        durum, veri = self._istek(
            "/rest/v1/video_registry", "POST",
            {"video_id": video_id, "source_url": url, "status": "pending", "claimed_by": self.user_id},
            token=self._token(), tercih="return=representation",)
        if durum == 409:
            mevcut = self.video_kaydi(video_id)
            if mevcut and mevcut.get("status") == "pending":
                if mevcut.get("claimed_by") == self.user_id:
                    return True, mevcut
                try:
                    self.kaydi_sil(video_id)
                    durum2, veri2 = self._istek(
                        "/rest/v1/video_registry", "POST",
                        {"video_id": video_id, "source_url": url, "status": "pending", "claimed_by": self.user_id},
                        token=self._token(), tercih="return=representation",)
                    if durum2 == 201 and veri2:
                        return True, veri2[0]
                except Exception:
                    pass
            return False, mevcut
        if durum != 201 or not veri: raise OrtakGecmisHatasi("Video ortak listede ayirtilamadi.")
        return True, veri[0]

    def basarili_kaydet(self, video_id, baslik, cozumunurluk="", tarih=None):
        user_param = quote(str(self.user_id or ""))
        _, veri = self._istek(
            f"/rest/v1/video_registry?video_id=eq.{quote(str(video_id))}&status=eq.pending"
            f"&claimed_by=eq.{user_param}", "PATCH",
            {"status": "success", "title": baslik, "resolution": cozumunurluk,
             "completed_at": tarih or datetime.now(timezone.utc).isoformat()},
            token=self._token(), tercih="return=representation",)
        if not veri: raise OrtakGecmisHatasi("Tamamlanan video ortak kayitta dogrulanamadi.")
        return veri[0]

    def ayirmayi_birak(self, video_id):
        user_param = quote(str(self.user_id or ""))
        self._istek(
            f"/rest/v1/video_registry?video_id=eq.{quote(str(video_id))}&status=eq.pending"
            f"&claimed_by=eq.{user_param}", "DELETE", token=self._token(),)

    def kaydi_sil(self, video_id):
        _, veri = self._istek(
            f"/rest/v1/video_registry?video_id=eq.{quote(video_id)}", "DELETE",
            token=self._token(), tercih="return=representation",)
        if not veri: raise OrtakGecmisHatasi("Kaydi silme yetkisi yok veya kayit bulunamadi.")

    def kayitlari_toplu_sil(self, video_idler):
        """Birden fazla video_id kaydini toplu olarak siler ve silinen kimlik kumesini dondurur."""
        temiz_idler = [
            str(vid).strip()
            for vid in (video_idler or [])
            if vid and VIDEO_ID_DESENI.fullmatch(str(vid).strip())
        ]
        if not temiz_idler:
            return set()
        silinenler = set()
        for i in range(0, len(temiz_idler), 50):
            grup = temiz_idler[i:i + 50]
            in_ifadesi = ",".join(grup)
            try:
                _, veri = self._istek(
                    f"/rest/v1/video_registry?video_id=in.({in_ifadesi})",
                    "DELETE",
                    token=self._token(),
                    tercih="return=representation",
                )
                if isinstance(veri, list):
                    for satir in veri:
                        if isinstance(satir, dict) and satir.get("video_id"):
                            silinenler.add(satir["video_id"])
            except Exception:
                for vid in grup:
                    try:
                        self.kaydi_sil(vid)
                        silinenler.add(vid)
                    except Exception:
                        pass
        return silinenler

    def gecmisi_getir(self):
        if not self.bagli:
            return []
        kayitlar, sayfa = [], 0
        while True:
            _, parca = self._istek(
                "/rest/v1/video_registry?select=*"
                f"&order=claimed_at.desc&limit=500&offset={sayfa * 500}",
                token=self._token(),)
            kayitlar.extend(parca)
            if len(parca) < 500: return kayitlar
            sayfa += 1

    def bekleyen_kayitlarim(self):
        if not self.bagli:
            return []
        user_param = quote(str(self.user_id or ""))
        _, kayitlar = self._istek(
            "/rest/v1/video_registry?select=video_id&status=eq.pending"
            f"&claimed_by=eq.{user_param}", token=self._token(),)
        return kayitlar
