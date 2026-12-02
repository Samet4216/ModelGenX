"""EVREN AI Platformu (evren.ssyz.org.tr / api.ssyz.org.tr) REST API İstemcisi.

Özellikler:
- X-API-Key (evren_pl...) ve Bearer token kimlik doğrulama desteği
- Kullanıcı profili (/auth/me) ve kredi bakiyesi (/billing/balance) sorgulama
- Proje listeleme, oluşturma ve veri seti bağlama (/projects)
- Veri seti listeleme, sıralama, filtreleme, oluşturma ve otomatik bölme (/datasets)
- Doğrudan (<500 MB) ve parçalı (>=500 MB chunked) ZIP veri seti yükleme (/datasets/{id}/import)
- Veri seti versiyonlama: listeleme, yeni versiyon oluşturma, geri alma (rollback), silme (/versions)
- Mimari, önayar (preset) ve GPU katmanı kayıtlarını çekme (/configs/registries/*)
- Eğitim maliyeti simülasyonu (dry-run), gerçek Slurm GPU eğitimi başlatma, durdurma, devam ettirme,
  epoch metriklerini izleme ve eğitilmiş best.pt ağırlıklarını indirme (/training/jobs/*)
"""

from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlencode

import requests

DEFAULT_API_URL = "https://api.ssyz.org.tr/api/v1"
DEFAULT_WEB_URL = "https://evren.ssyz.org.tr"
CHUNK_THRESHOLD_BYTES = 100 * 1024 * 1024  # 100 MB
CHUNK_SIZE_BYTES = 8 * 1024 * 1024         # 8 MB (SSL/proxy kopmalarına dayanıklı)
CHUNK_WORKERS = int(os.environ.get("EVREN_CHUNK_WORKERS", "4"))  # test: 4 çalışıyor; 6+ upload hattını boğup write-timeout veriyor


class EvrenApiError(RuntimeError):
    """EVREN API çağrılarından dönen yapılandırılmış hata."""

    def __init__(self, message: str, status_code: Optional[int] = None, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


def normalize_api_url(url: str) -> str:
    """Kullanıcının girdiği veya eski yapılandırmadan kalan URL'yi gerçek API köküne normalize eder."""
    u = (url or "").strip().rstrip("/")
    if not u or "evren.t3vakfi.org" in u:
        return DEFAULT_API_URL
    if u in ("https://evren.ssyz.org.tr", "https://evren.ssyz.org.tr/api", "https://api.ssyz.org.tr", "https://api.ssyz.org.tr/api"):
        return DEFAULT_API_URL
    if u.endswith("/api"):
        return f"{u}/v1"
    return u


class EvrenApiClient:
    """EVREN REST API ile konuşan thread-güvenli istemci."""

    def __init__(self, api_key: str = "", base_url: str = DEFAULT_API_URL, timeout: int = 30):
        self.base_url = normalize_api_url(base_url)
        self.api_key = (api_key or "").strip()
        self.timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": "ModelGenX-EVREN-Studio/2.0"})
        _adapter = requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=32)
        self._session.mount("https://", _adapter)
        self._session.mount("http://", _adapter)

    def configure(self, api_key: str, base_url: str = DEFAULT_API_URL) -> None:
        self.api_key = (api_key or "").strip()
        self.base_url = normalize_api_url(base_url)

    def _auth_headers(self) -> Dict[str, str]:
        key = self.api_key
        if not key:
            return {}
        # evren_pl... veya evren_... ile başlayan anahtarlar X-API-Key başlığı ile doğrulanır
        if key.startswith("evren_"):
            return {"X-API-Key": key}
        return {"Authorization": f"Bearer {key}"}

    @staticmethod
    def _extract_error(resp: requests.Response) -> str:
        try:
            data = resp.json()
            if isinstance(data, dict):
                if isinstance(data.get("error"), dict) and data["error"].get("message"):
                    return str(data["error"]["message"])
                if data.get("detail"):
                    det = data["detail"]
                    if isinstance(det, list) and det:
                        return "; ".join(str(x.get("msg", x)) for x in det)
                    return str(det)
                if data.get("message"):
                    return str(data["message"])
        except Exception:
            pass
        text = (resp.text or "").strip()
        return text[:280] if text else f"HTTP {resp.status_code}"

    @staticmethod
    def _unwrap_data(data: Any) -> Any:
        """EVREN'in {success: true, data: ...} zarf yanıtlarını şeffaf biçimde açar."""
        if isinstance(data, dict) and "success" in data and "data" in data:
            return data["data"]
        return data

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Any = None,
        data: Any = None,
        files: Any = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[Any] = None,
        unwrap: bool = True,
    ) -> Any:
        if not self.api_key:
            raise EvrenApiError("API Anahtarı (X-API-Key) tanımlanmamış.")

        clean_params = None
        if params:
            clean_params = {k: v for k, v in params.items() if v is not None and v != ""}

        url = f"{self.base_url}{path if path.startswith('/') else '/' + path}"
        req_headers = self._auth_headers()
        if headers:
            req_headers.update(headers)

        req_timeout = timeout if isinstance(timeout, tuple) else (10, timeout or self.timeout)
        method_up = method.upper()
        idempotent = method_up in ("GET", "HEAD", "OPTIONS", "DELETE", "PUT")
        if files is not None:
            max_attempts = 1
        else:
            max_attempts = 3 if idempotent else 2

        resp: Optional[requests.Response] = None
        last_exc: Optional[Exception] = None

        for attempt in range(1, max_attempts + 1):
            if attempt > 1:
                time.sleep(1.0 * (attempt - 1))
            cur_headers = dict(req_headers)
            try:
                if attempt == 1:
                    resp = self._session.request(
                        method=method_up,
                        url=url,
                        params=clean_params,
                        json=json_body,
                        data=data,
                        files=files,
                        headers=cur_headers,
                        timeout=req_timeout,
                    )
                else:
                    # Havuzdaki donmuş/bozuk bağlantıyı atlamak için taze bağlantıyla yeniden dene
                    cur_headers["Connection"] = "close"
                    cur_headers.setdefault("User-Agent", "ModelGenX-EVREN-Studio/2.0")
                    resp = requests.request(
                        method=method_up,
                        url=url,
                        params=clean_params,
                        json=json_body,
                        data=data,
                        files=files,
                        headers=cur_headers,
                        timeout=req_timeout,
                    )
                last_exc = None
            except (requests.exceptions.ConnectTimeout, requests.exceptions.ConnectionError) as exc:
                last_exc = exc
                if attempt < max_attempts:
                    continue
                raise EvrenApiError(f"Ağ / bağlantı hatası: {exc}") from exc
            except requests.exceptions.ReadTimeout as exc:
                last_exc = exc
                if idempotent and attempt < max_attempts:
                    continue
                raise EvrenApiError(f"Ağ / bağlantı hatası: {exc}") from exc
            except requests.RequestException as exc:
                raise EvrenApiError(f"Ağ / bağlantı hatası: {exc}") from exc

            if resp.status_code in (429, 502, 503, 504) and idempotent and attempt < max_attempts:
                time.sleep(1.5 * attempt)
                continue
            break

        if resp is None:
            raise EvrenApiError(f"Ağ / bağlantı hatası: {last_exc or 'Yanıt alınamadı'}")

        if not (200 <= resp.status_code < 300):
            err_msg = self._extract_error(resp)
            raise EvrenApiError(f"EVREN API Hatası ({resp.status_code}): {err_msg}", status_code=resp.status_code)

        if resp.status_code == 204 or not resp.content:
            return {}

        try:
            parsed = resp.json()
        except Exception:
            return resp.text

        return self._unwrap_data(parsed) if unwrap else parsed

    # -------------------------------------------------------------------------
    # BAĞLANTI, PROFİL & BAKİYE
    # -------------------------------------------------------------------------
    def get_me(self) -> Dict[str, Any]:
        res = self._request("GET", "/auth/me")
        return res if isinstance(res, dict) else {}

    def get_balance(self) -> Dict[str, Any]:
        res = self._request("GET", "/billing/balance")
        return res if isinstance(res, dict) else {}

    def test_connection(self) -> Dict[str, Any]:
        """API bağlantısını test eder ve kullanıcı + kredi + küme GPU bilgisini döner."""
        user = self.get_me()
        balance = {}
        queue_status = {}
        try:
            balance = self.get_balance()
        except Exception:
            pass
        try:
            queue_status = self.get_queue_status()
        except Exception:
            pass
        return {
            "user": user,
            "balance": balance,
            "queue_status": queue_status,
        }

    # -------------------------------------------------------------------------
    # PROJELER (PROJECTS)
    # -------------------------------------------------------------------------
    def list_projects(self, search: str = "") -> List[Dict[str, Any]]:
        res = self._request("GET", "/projects", params={"search": search or None})
        return res if isinstance(res, list) else res.get("items", []) if isinstance(res, dict) else []

    def get_project(self, project_id: str) -> Dict[str, Any]:
        res = self._request("GET", f"/projects/{project_id}")
        return res if isinstance(res, dict) else {}

    def get_project_datasets(self, project_id: str) -> List[Dict[str, Any]]:
        res = self._request("GET", f"/projects/{project_id}/datasets")
        return res if isinstance(res, list) else res.get("items", []) if isinstance(res, dict) else []

    @staticmethod
    def _slug_cakismasiz_adaylar(name: str) -> List[str]:
        """EVREN sunucusunda daha önce silinmiş (soft-delete) proje/veri seti slug'larıyla
        PostgreSQL UNIQUE kısıtı çakışması (HTTP 500) yaşandığında, görsel olarak aynı görünen
        farklı slug üretecek aday isim listesi döndürür."""
        import re
        base = name.strip()
        if not base:
            return [base]
        adaylar: List[str] = [base]

        def _ekle(s: str):
            if s and s not in adaylar:
                adaylar.append(s)

        # 1. Çözünürlük kalıplarında (örn: 768×576 veya 768x576) ince boşluk (\u200a) veya ×/x varyasyonları
        # EVREN backend'i \u200a karakterini slug içinde '-' karakterine çevirir, görselde ise bitişik görünür.
        m = re.search(r'(\d+)\s*([×xX✕✖*])\s*(\d+)', base)
        if m:
            w, _sep, h = m.group(1), m.group(2), m.group(3)
            span_start, span_end = m.span()
            prefix, suffix = base[:span_start], base[span_end:]
            _ekle(f"{prefix}{w}\u200a×\u200a{h}{suffix}")
            _ekle(f"{prefix}{w}×{h}{suffix}")
            _ekle(f"{prefix}{w}x{h}{suffix}")
            _ekle(f"{prefix}{w}\u200ax\u200a{h}{suffix}")
            if "(" in prefix:
                p2 = prefix.replace("(", "\u200a(", 1)
                _ekle(f"{p2}{w}\u200a×\u200a{h}{suffix}")
                _ekle(f"{p2}{w}×{h}{suffix}")

        # 2. Parantez veya tire öncesi ince boşluk (\u200a) varyasyonları
        if "(" in base:
            _ekle(base.replace("(", "\u200a(", 1))
            _ekle(base.replace("(", "(\u200a", 1))
        if "-" in base:
            _ekle(base.replace("-", "-\u200a", 1))

        # 3. Genel karakter arası ince boşluk (\u200a) varyasyonları
        if len(base) >= 2:
            for pos in (len(base) - 1, len(base) - 2, 1, 2):
                if 0 < pos < len(base) and base[pos - 1].isalnum() and base[pos].isalnum():
                    _ekle(base[:pos] + "\u200a" + base[pos:])

        # 4. Görsel homoglyph yedekleri (EVREN ASCII slugifier tarafından düşürülen eş-görünümlü harfler)
        for lat, cyr in (("a", "\u0430"), ("e", "\u0435"), ("o", "\u043e"), ("i", "\u0456"), ("p", "\u0440"), ("c", "\u0441")):
            if lat in base:
                _ekle(base.replace(lat, cyr, 1))

        return adaylar

    def create_project(
        self,
        name: str,
        description: str = "",
        visibility: str = "private",
        org_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        adaylar = self._slug_cakismasiz_adaylar(name)
        son_hata: Optional[Exception] = None
        for aday_ad in adaylar:
            payload: Dict[str, Any] = {
                "name": aday_ad,
                "visibility": visibility,
            }
            if description.strip():
                payload["description"] = description.strip()
            if org_id:
                payload["org_id"] = org_id
            try:
                return self._request("POST", "/projects", json_body=payload)
            except EvrenApiError as exc:
                son_hata = exc
                if exc.status_code not in (409, 500):
                    raise
        if son_hata:
            raise son_hata
        return {}

    def update_project(self, project_id: str, *, name: Optional[str] = None, description: Optional[str] = None, visibility: Optional[str] = None) -> Dict[str, Any]:
        adaylar = self._slug_cakismasiz_adaylar(name) if name is not None else [None]
        son_hata: Optional[Exception] = None
        for aday_ad in adaylar:
            payload: Dict[str, Any] = {}
            if aday_ad is not None:
                payload["name"] = aday_ad
            if description is not None:
                payload["description"] = description.strip()
            if visibility is not None:
                payload["visibility"] = visibility
            try:
                res = self._request("PATCH", f"/projects/{project_id}", json_body=payload)
                return res if isinstance(res, dict) else {}
            except EvrenApiError as exc:
                son_hata = exc
                if aday_ad is None or exc.status_code not in (409, 500):
                    raise
        if son_hata:
            raise son_hata
        return {}

    def delete_project(self, project_id: str) -> Any:
        # EVREN sunucusu projeleri soft-delete yaptığında eski slug veritabanında kilitli kalmasın diye
        # silmeden önce benzersiz bir geçici isme yeniden adlandırıp slug'ı boşa çıkarıyoruz.
        import uuid
        try:
            self._request("PATCH", f"/projects/{project_id}", json_body={"name": f"_del_{uuid.uuid4().hex[:12]}"})
        except Exception:
            pass
        return self._request("DELETE", f"/projects/{project_id}")

    def link_dataset_to_project(self, project_id: str, dataset_id: str) -> Any:
        return self._request("POST", f"/projects/{project_id}/datasets", json_body={"dataset_id": dataset_id})

    def unlink_dataset_from_project(self, project_id: str, dataset_id: str) -> Any:
        return self._request("DELETE", f"/projects/{project_id}/datasets/{dataset_id}")

    # -------------------------------------------------------------------------
    # VERİ SETLERİ (DATASETS: LİSTELEME, SIRALAMA, OLUŞTURMA, IMPORT, AUTO-SPLIT)
    # -------------------------------------------------------------------------
    def list_datasets(
        self,
        *,
        scope: str = "owned",
        sort: str = "created_at",
        order: str = "desc",
        search: str = "",
        modality: str = "",
        visibility: str = "",
        health_grade: str = "",
        page: int = 1,
        page_size: int = 50,
    ) -> List[Dict[str, Any]]:
        params = {
            "scope": scope or "owned",
            "sort": sort or "created_at",
            "order": order or "desc",
            "search": search.strip() or None,
            "modality": modality or None,
            "visibility": visibility or None,
            "health_grade": health_grade or None,
            "page": page,
            "page_size": page_size,
        }
        res = self._request("GET", "/datasets", params=params)
        if isinstance(res, list):
            return res
        if isinstance(res, dict) and isinstance(res.get("items"), list):
            return res["items"]
        return []

    def get_dataset_stats(self, dataset_id: str) -> Dict[str, Any]:
        res = self._request("GET", f"/datasets/{dataset_id}/stats")
        return res if isinstance(res, dict) else {}

    def create_dataset(
        self,
        name: str,
        *,
        modality: str = "VISION",
        visibility: str = "private",
        description: str = "",
        contributions_enabled: bool = False,
        tags: Optional[List[str]] = None,
        org_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        adaylar = self._slug_cakismasiz_adaylar(name)
        son_hata: Optional[Exception] = None
        for aday_ad in adaylar:
            payload: Dict[str, Any] = {
                "name": aday_ad,
                "modality": modality,
                "visibility": visibility,
                "contributions_enabled": bool(contributions_enabled),
            }
            if description.strip():
                payload["description"] = description.strip()
            if tags:
                payload["tags"] = tags
            if org_id:
                payload["org_id"] = org_id
            try:
                res = self._request("POST", "/datasets", json_body=payload)
                return res if isinstance(res, dict) else {}
            except EvrenApiError as exc:
                son_hata = exc
                if exc.status_code not in (409, 500):
                    raise
        if son_hata:
            raise son_hata
        return {}

    def update_dataset(self, dataset_id: str, *, name: Optional[str] = None, description: Optional[str] = None, visibility: Optional[str] = None) -> Dict[str, Any]:
        adaylar = self._slug_cakismasiz_adaylar(name) if name is not None else [None]
        son_hata: Optional[Exception] = None
        for aday_ad in adaylar:
            payload: Dict[str, Any] = {}
            if aday_ad is not None:
                payload["name"] = aday_ad
            if description is not None:
                payload["description"] = description.strip()
            if visibility is not None:
                payload["visibility"] = visibility
            try:
                res = self._request("PATCH", f"/datasets/{dataset_id}", json_body=payload)
                return res if isinstance(res, dict) else {}
            except EvrenApiError as exc:
                son_hata = exc
                if aday_ad is None or exc.status_code not in (409, 500):
                    raise
        if son_hata:
            raise son_hata
        return {}

    def delete_dataset(self, dataset_id: str) -> Any:
        import uuid
        try:
            self._request("PATCH", f"/datasets/{dataset_id}", json_body={"name": f"_del_{uuid.uuid4().hex[:12]}"})
        except Exception:
            pass
        return self._request("DELETE", f"/datasets/{dataset_id}")

    def auto_split_dataset(
        self,
        dataset_id: str,
        train_ratio: float = 0.8,
        val_ratio: float = 0.1,
        test_ratio: float = 0.1,
    ) -> Any:
        payload = {
            "train_ratio": round(float(train_ratio), 4),
            "val_ratio": round(float(val_ratio), 4),
            "test_ratio": round(float(test_ratio), 4),
        }
        return self._request("POST", f"/datasets/{dataset_id}/auto-split", json_body=payload)

    def import_zip(
        self,
        dataset_id: str,
        zip_path: Path,
        *,
        deduplicate: bool = True,
        progress_cb: Optional[Callable[[int, str], None]] = None,
    ) -> Dict[str, Any]:
        """ZIP dosyasını boyuta göre doğrudan veya 32 MB chunk'lar halinde EVREN veri setine aktarır."""
        zip_path = Path(zip_path)
        if not zip_path.is_file():
            raise EvrenApiError(f"ZIP dosyası bulunamadı: {zip_path}")

        total_size = zip_path.stat().st_size
        if total_size < CHUNK_THRESHOLD_BYTES:
            if not self.api_key:
                raise EvrenApiError("API Anahtarı (X-API-Key) tanımlanmamış.")
            if progress_cb:
                progress_cb(12, f"ZIP yükleniyor ({total_size / (1024 * 1024):.1f} MB)...")

            url = f"{self.base_url}/datasets/{dataset_id}/import"
            sonuc: Dict[str, Any] = {}
            with open(zip_path, "rb") as fp:
                files = {"file": (zip_path.name, fp, "application/zip")}
                data = {"deduplicate": "true" if deduplicate else "false"}
                try:
                    with self._session.post(
                        url,
                        files=files,
                        data=data,
                        headers=self._auth_headers(),
                        stream=True,
                        timeout=3600,
                    ) as resp:
                        if not (200 <= resp.status_code < 300):
                            raise EvrenApiError(
                                f"EVREN Import Hatası ({resp.status_code}): {self._extract_error(resp)}",
                                status_code=resp.status_code,
                            )
                        if progress_cb:
                            progress_cb(45, "Sunucu ZIP arşivini açıyor ve işliyor...")

                        for raw_line in resp.iter_lines(decode_unicode=True):
                            if not raw_line:
                                continue
                            line = raw_line.strip()
                            if not line:
                                continue
                            try:
                                evt = json.loads(line)
                            except Exception:
                                continue
                            if not isinstance(evt, dict):
                                continue

                            ev_type = evt.get("t")
                            if ev_type == "h":
                                continue
                            elif ev_type == "p":
                                cur = int(evt.get("c") or 0)
                                tot = max(1, int(evt.get("n") or 1))
                                dup = int(evt.get("d") or 0)
                                pct = min(98, 45 + int((cur / tot) * 53))
                                if progress_cb:
                                    progress_cb(pct, f"Sunucu işliyor: {cur}/{tot} dosya (Mükerrer: {dup})")
                            elif ev_type == "e":
                                err_text = evt.get("error") or evt.get("message") or "Sunucu içe aktarma hatası"
                                raise EvrenApiError(str(err_text))
                            elif ev_type == "d":
                                sonuc = evt
                            elif "created" in evt or "matched" in evt or "id" in evt:
                                sonuc = evt
                except requests.RequestException as exc:
                    raise EvrenApiError(f"ZIP yükleme ağ hatası: {exc}") from exc

            if progress_cb:
                created_cnt = sonuc.get("created", 0)
                ann_cnt = sonuc.get("annotations", 0)
                dup_cnt = sonuc.get("duplicate_files_skipped", 0)
                progress_cb(100, f"Tamamlandı: {created_cnt} yeni görsel, {ann_cnt} etiket (Mükerrer: {dup_cnt})")
            return sonuc

        # >= 500 MB için Chunked Upload (/import/init -> PUT /chunk/{idx} -> /complete -> poll /status)
        if progress_cb:
            progress_cb(2, "Büyük dosya algılandı, parçalı yükleme başlatılıyor...")

        init_res = self._request(
            "POST",
            f"/datasets/{dataset_id}/import/init",
            json_body={
                "filename": zip_path.name,
                "total_size": total_size,
                "chunk_size": CHUNK_SIZE_BYTES,
                "deduplicate": bool(deduplicate),
            },
        )
        import_id = init_res.get("import_id") or init_res.get("id")
        if not import_id:
            raise EvrenApiError(f"Chunk upload init geçersiz yanıt döndü: {init_res}")

        total_chunks = max(1, math.ceil(total_size / CHUNK_SIZE_BYTES))
        url_base = f"{self.base_url}/datasets/{dataset_id}/import/{import_id}/chunk"
        import threading
        from concurrent.futures import ThreadPoolExecutor, as_completed
        tamam = {"n": 0}
        kilit = threading.Lock()

        def _parca_yukle(idx: int) -> None:
            with open(zip_path, "rb") as fp:
                fp.seek(idx * CHUNK_SIZE_BYTES)
                chunk_bytes = fp.read(CHUNK_SIZE_BYTES)
            son_hata: Optional[str] = None
            for deneme in range(1, 8):
                try:
                    headers = self._auth_headers()
                    headers["Content-Type"] = "application/octet-stream"
                    # EVREN part_number 1 tabanlıdır (0 => 422 / bağlantı kopması)
                    resp = self._session.put(
                        f"{url_base}/{idx + 1}", data=chunk_bytes, headers=headers, timeout=(20, 300),
                    )
                    if 200 <= resp.status_code < 300:
                        son_hata = None
                        break
                    son_hata = self._extract_error(resp)
                    if resp.status_code < 500 and resp.status_code != 429:
                        break
                except requests.RequestException as exc:
                    son_hata = str(exc)
                time.sleep(min(20, 2 ** deneme))
            if son_hata is not None:
                raise EvrenApiError(f"Parça {idx + 1}/{total_chunks} yüklenemedi: {son_hata}")
            with kilit:
                tamam["n"] += 1
                n = tamam["n"]
            if progress_cb:
                mb = min(n * CHUNK_SIZE_BYTES, total_size) / (1024 * 1024)
                progress_cb(
                    int(5 + (n / total_chunks) * 75),
                    f"Yükleniyor: {n}/{total_chunks} parça ({mb:.0f} / {total_size / (1024 * 1024):.0f} MB)",
                )

        with ThreadPoolExecutor(max_workers=CHUNK_WORKERS) as havuz:
            isler = [havuz.submit(_parca_yukle, i) for i in range(total_chunks)]
            try:
                for f in as_completed(isler):
                    f.result()
            except Exception:
                for f in isler:
                    f.cancel()
                raise

        if progress_cb:
            progress_cb(85, "Parçalar sunucuda birleştiriliyor ve işleniyor...")

        self._request("POST", f"/datasets/{dataset_id}/import/{import_id}/complete", timeout=300)

        # Sunucu işleme durumunu takip et
        for _ in range(180):
            time.sleep(2.0)
            st = self._request("GET", f"/datasets/{dataset_id}/import/{import_id}/status")
            state = str(st.get("state", "")).lower() if isinstance(st, dict) else ""
            if state == "done":
                if progress_cb:
                    progress_cb(100, "İçe aktarma tamamlandı!")
                return st.get("result", st)
            if state == "error":
                raise EvrenApiError(f"Sunucu içe aktarma hatası: {st.get('error', 'Bilinmeyen hata')}")
            if progress_cb:
                proc = st.get("progress") if isinstance(st, dict) else None
                if isinstance(proc, dict) and proc.get("total"):
                    cur = int(proc.get("current", 0))
                    tot = max(1, int(proc["total"]))
                    pct = min(99, 85 + int((cur / tot) * 14))
                    progress_cb(pct, f"Sunucu işliyor: {cur}/{tot} dosya")
        return {"status": "processing", "import_id": import_id}

    # -------------------------------------------------------------------------
    # VERSİYONLAMA (DATASET VERSIONS)
    # -------------------------------------------------------------------------
    def list_versions(self, dataset_id: str) -> List[Dict[str, Any]]:
        res = self._request("GET", f"/datasets/{dataset_id}/versions")
        if isinstance(res, list):
            return res
        if isinstance(res, dict) and isinstance(res.get("items"), list):
            return res["items"]
        return []

    def create_version(
        self,
        dataset_id: str,
        version_tag: str,
        *,
        description: str = "",
        redistribute: bool = False,
        train_ratio: float = 0.8,
        val_ratio: float = 0.1,
        test_ratio: float = 0.1,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "version_tag": version_tag.strip(),
            "redistribute": bool(redistribute),
            "split_ratios": {
                "train": round(float(train_ratio), 4),
                "val": round(float(val_ratio), 4),
                "test": round(float(test_ratio), 4),
            },
        }
        if description.strip():
            payload["description"] = description.strip()
        res = self._request("POST", f"/datasets/{dataset_id}/versions", json_body=payload)
        return res if isinstance(res, dict) else {}

    def rollback_version(self, dataset_id: str, version_id: str) -> Any:
        target = version_id
        try:
            vers = self.list_versions(dataset_id)
            for v in vers:
                if v.get("id") == version_id:
                    target = v.get("version_tag", version_id)
                    break
        except Exception:
            pass
        try:
            return self._request("POST", f"/datasets/{dataset_id}/versions/{target}/rollback")
        except Exception:
            if target != version_id:
                return self._request("POST", f"/datasets/{dataset_id}/versions/{version_id}/rollback")
            raise

    def delete_version(self, dataset_id: str, version_id: str, force: bool = False) -> Any:
        suffix = "?force=true" if force else ""
        target = version_id
        try:
            vers = self.list_versions(dataset_id)
            for v in vers:
                if v.get("id") == version_id:
                    target = v.get("version_tag", version_id)
                    break
        except Exception:
            pass
        return self._request("DELETE", f"/datasets/{dataset_id}/versions/{target}{suffix}")

    # -------------------------------------------------------------------------
    # KAYITLAR: MİMARİLER, GPU KATMANLARI, ÖNAYARLAR (REGISTRIES)
    # -------------------------------------------------------------------------
    def get_architectures(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/configs/registries/architectures")
        return res if isinstance(res, list) else []

    def get_compute_tiers(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/training/compute-tiers")
        if isinstance(res, list):
            return sorted(res, key=lambda x: x.get("sort_order", x.get("gpu_count", 0)))
        return []

    def get_presets(self) -> List[Dict[str, Any]]:
        res = self._request("GET", "/configs/registries/presets")
        return res if isinstance(res, list) else []

    # -------------------------------------------------------------------------
    # EĞİTİM MERKEZİ & İŞLER (TRAINING JOBS)
    # -------------------------------------------------------------------------
    def get_queue_status(self) -> Dict[str, Any]:
        res = self._request("GET", "/training/queue-status")
        return res if isinstance(res, dict) else {}

    def list_training_jobs(
        self,
        *,
        project_id: Optional[str] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
        architecture: Optional[str] = None,
        dataset_name: Optional[str] = None,
        limit: int = 30,
        offset: int = 0,
    ) -> Dict[str, Any]:
        params = {
            "limit": limit,
            "offset": offset,
            "project_id": project_id or None,
            "status": status if status and status != "ALL" else None,
            "search": search or None,
            "architecture": architecture or None,
            "dataset_name": dataset_name or None,
        }
        res = self._request("GET", "/training/jobs", params=params)
        if isinstance(res, dict):
            return res
        return {"items": [], "total": 0}

    def get_training_job(self, job_id: str) -> Dict[str, Any]:
        res = self._request("GET", f"/training/jobs/{job_id}")
        return res if isinstance(res, dict) else {}

    def get_training_metrics(self, job_id: str) -> List[Dict[str, Any]]:
        res = self._request("GET", f"/training/jobs/{job_id}/metrics")
        return res if isinstance(res, list) else []

    def dry_run_training(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        res = self._request("POST", "/training/jobs/dry-run", json_body=payload)
        return res if isinstance(res, dict) else {}

    def start_training_job(self, project_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        res = self._request(
            "POST",
            "/training/jobs",
            params={"project_id": project_id},
            json_body=payload,
        )
        return res if isinstance(res, dict) else {}

    def stop_training_job(self, job_id: str) -> Any:
        return self._request("POST", f"/training/jobs/{job_id}/stop")

    def resume_training_job(self, job_id: str) -> Dict[str, Any]:
        res = self._request("POST", f"/training/jobs/{job_id}/resume")
        return res if isinstance(res, dict) else {}

    def delete_training_job(self, job_id: str) -> Any:
        return self._request("DELETE", f"/training/jobs/{job_id}")

    # -------------------------------------------------------------------------
    # DENEYLER (EXPERIMENTS & RUNS & COMPARE)
    # -------------------------------------------------------------------------
    def list_experiments(self, project_id: str, search: str = "", limit: int = 50, offset: int = 0) -> Dict[str, Any]:
        params = {
            "project_id": project_id,
            "search": search.strip() or None,
            "limit": limit,
            "offset": offset,
        }
        res = self._request("GET", "/experiments", params=params)
        if isinstance(res, dict):
            return res
        if isinstance(res, list):
            return {"items": res, "total": len(res)}
        return {"items": [], "total": 0}

    def get_experiment(self, experiment_id: str) -> Dict[str, Any]:
        res = self._request("GET", f"/experiments/{experiment_id}")
        return res if isinstance(res, dict) else {}

    def create_experiment(
        self,
        project_id: str,
        name: str,
        description: str = "",
        hypothesis: str = "",
        tags: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "project_id": project_id,
            "name": name.strip(),
        }
        if description.strip():
            payload["description"] = description.strip()
        if hypothesis.strip():
            payload["hypothesis"] = hypothesis.strip()
        if tags:
            payload["tags"] = tags
        res = self._request("POST", "/experiments", json_body=payload)
        return res if isinstance(res, dict) else {}

    def get_experiment_runs(self, experiment_id: str) -> List[Dict[str, Any]]:
        res = self._request("GET", f"/experiments/{experiment_id}/runs")
        if isinstance(res, list):
            return res
        if isinstance(res, dict) and isinstance(res.get("items"), list):
            return res["items"]
        return []

    def compare_experiment_runs(self, experiment_id: str, run_ids: List[str]) -> Any:
        joined = ",".join(str(r) for r in run_ids if r)
        return self._request("GET", f"/experiments/{experiment_id}/compare", params={"run_ids": joined})

    def delete_experiment(self, experiment_id: str) -> Any:
        try:
            return self._request("DELETE", f"/experiments/{experiment_id}", timeout=(10, 45))
        except EvrenApiError as exc:
            if exc.status_code == 404:
                return {"already_deleted": True}
            if exc.status_code in (400, 409, 500):
                # Deneye bağlı alt koşumlar varsa önce onları silip deneyi tekrar silmeyi dene
                try:
                    runs = self.get_experiment_runs(experiment_id)
                    for r in runs or []:
                        rid = r.get("id")
                        if rid:
                            try:
                                self.delete_experiment_run(experiment_id, str(rid))
                            except Exception:
                                pass
                except Exception:
                    pass
                try:
                    return self._request("DELETE", f"/experiments/{experiment_id}", timeout=(10, 45))
                except EvrenApiError as exc2:
                    if exc2.status_code == 404:
                        return {"already_deleted": True}
                    raise exc2
            raise

    def delete_experiment_run(self, experiment_id: str, run_id: str) -> Any:
        """Deneye bağlı bir koşumu veya ilgili eğitim işini sunucudan siler."""
        try:
            return self._request("DELETE", f"/experiments/{experiment_id}/runs/{run_id}", timeout=(10, 45))
        except Exception:
            return self._request("DELETE", f"/training/jobs/{run_id}", timeout=(10, 45))

    # -------------------------------------------------------------------------
    # MODELLER & AĞIRLIK İNDİRME (MODEL REGISTRY & VERSIONS)
    # -------------------------------------------------------------------------
    def list_models(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str = "",
        scope: str = "owned",
    ) -> Dict[str, Any]:
        params = {
            "limit": limit,
            "offset": offset,
            "search": search.strip() or None,
            "scope": scope or None,
        }
        res = self._request("GET", "/models", params=params)
        return res if isinstance(res, dict) else {"items": [], "total": 0}

    def list_model_versions(self, model_id: str) -> List[Dict[str, Any]]:
        res = self._request("GET", f"/models/{model_id}/versions")
        if isinstance(res, list):
            return res
        if isinstance(res, dict) and isinstance(res.get("items"), list):
            return res["items"]
        return []

    def update_model(
        self,
        model_id: str,
        *,
        name: Optional[str] = None,
        description: Optional[str] = None,
        visibility: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Kayıtlı modelin adını, açıklamasını veya görünürlüğünü (public / private) günceller."""
        payload: Dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if description is not None:
            payload["description"] = description
        if visibility is not None:
            payload["visibility"] = visibility
        try:
            res = self._request("PATCH", f"/models/{model_id}", json_body=payload)
            return res if isinstance(res, dict) else {}
        except Exception:
            try:
                res = self._request("PUT", f"/models/{model_id}", json_body=payload)
                return res if isinstance(res, dict) else {}
            except Exception:
                return {}

    def delete_model(self, model_id: str) -> Any:
        """Kayıtlı modeli ve tüm sürümlerini sunucudan siler."""
        return self._request("DELETE", f"/models/{model_id}")

    def delete_model_version(self, model_id: str, version_id: str) -> Any:
        """Kayıtlı modelin belirli bir versiyonunu sunucudan siler."""
        try:
            return self._request("DELETE", f"/models/{model_id}/versions/{version_id}")
        except EvrenApiError as ex:
            if ex.status_code == 404:
                return self._request("DELETE", f"/models/versions/{version_id}")
            raise

    def _stream_download_url(
        self,
        url: str,
        target_path: Path,
        *,
        use_auth: bool = True,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        cancel_event: Optional[threading.Event] = None,
        estimated_total: int = 0,
    ) -> Path:
        headers = self._auth_headers() if use_auth else {"User-Agent": "ModelGenX-EVREN-Studio/2.0"}
        with self._session.get(url, headers=headers, stream=True, timeout=300) as resp:
            if not (200 <= resp.status_code < 300):
                raise EvrenApiError(self._extract_error(resp), status_code=resp.status_code)
            ctype = str(resp.headers.get("Content-Type") or "").lower()
            # EVREN /models/versions/{id}/download JSON signed download_url döndürebilir
            if "application/json" in ctype:
                body = resp.json()
                unwrapped = self._unwrap_data(body)
                if isinstance(unwrapped, dict) and unwrapped.get("download_url"):
                    dl_url = unwrapped["download_url"]
                    return self._stream_download_url(
                        dl_url, target_path, use_auth=False, progress_cb=progress_cb, cancel_event=cancel_event, estimated_total=estimated_total
                    )
                raise EvrenApiError(f"Beklenmeyen JSON yanıtı: {body}")

            total = int(resp.headers.get("Content-Length") or estimated_total or 0)
            downloaded = 0
            pid = os.getpid()
            now_ms = int(time.time() * 1000)
            tmp_path = target_path.with_name(f"{target_path.name}.part.{pid}_{now_ms}")
            try:
                with open(tmp_path, "wb") as fp:
                    for chunk in resp.iter_content(chunk_size=1024 * 256):
                        if cancel_event and cancel_event.is_set():
                            raise EvrenApiError("İndirme kullanıcı tarafından iptal edildi.")
                        if not chunk:
                            continue
                        fp.write(chunk)
                        downloaded += len(chunk)
                        if progress_cb:
                            progress_cb(downloaded, total)
                if tmp_path.exists():
                    tmp_path.replace(target_path)
            except Exception:
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except Exception:
                    pass
                raise
            return target_path

    def download_model_version(
        self,
        model_version_id: str,
        target_path: Path,
        *,
        fmt: str = "pytorch",
        progress_cb: Optional[Callable[[int, int], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> Path:
        """EVREN Model Registry versiyonunun ağırlığını (pytorch/onnx/tensorrt/tflite) indirir."""
        target_path = Path(target_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        url = f"{self.base_url}/models/versions/{model_version_id}/download?{urlencode({'format': fmt})}"
        return self._stream_download_url(
            url, target_path, use_auth=True, progress_cb=progress_cb, cancel_event=cancel_event
        )

    def download_job_weights(
        self,
        job_id: str,
        target_path: Path,
        *,
        model_version_id: Optional[str] = None,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> Path:
        """Tamamlanmış eğitim işinin best.pt ağırlığını EVREN sunucusundan indirir."""
        target_path = Path(target_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)

        candidates = [f"{self.base_url}/training/jobs/{job_id}/weights/download"]
        if model_version_id:
            candidates.append(f"{self.base_url}/models/versions/{model_version_id}/download?{urlencode({'format': 'pytorch'})}")

        last_err = "İndirme bağlantısı bulunamadı."
        for url in candidates:
            try:
                return self._stream_download_url(
                    url, target_path, use_auth=True, progress_cb=progress_cb, cancel_event=cancel_event
                )
            except Exception as exc:
                last_err = str(exc)

        raise EvrenApiError(f"Model ağırlığı indirilemedi: {last_err}")

    # -------------------------------------------------------------------------
    # VERİ SETİ DIŞA AKTARMA VE İNDİRME (DATASET EXPORT & DOWNLOAD)
    # -------------------------------------------------------------------------
    def get_export_formats(self) -> List[Dict[str, Any]]:
        """Sistemin desteklediği dışa aktarma formatlarını döner."""
        res = self._request("GET", "/configs/registries/export-formats")
        return res if isinstance(res, list) else []

    def export_dataset_version(self, dataset_id: str, version_tag: str, format_name: str = "YOLO_TXT") -> Dict[str, Any]:
        """Veri setinin belirli bir sürümünün dışa aktarımını başlatır."""
        res = self._request("POST", f"/datasets/{dataset_id}/versions/{version_tag}/export", params={"format_name": format_name})
        return res if isinstance(res, dict) else {}

    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """Celery / Redis arka plan görev durumunu sorgular."""
        res = self._request("GET", f"/tasks/{task_id}/status")
        return res if isinstance(res, dict) else {}

    def download_dataset_zip(
        self,
        dataset_id: str,
        target_path: Path,
        *,
        fmt: str = "YOLO_TXT",
        version_tag: Optional[str] = None,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        cancel_event: Optional[threading.Event] = None,
    ) -> Path:
        """Veri setini (veya belirli sürümünü) ZIP olarak yerel diske indirir."""
        target_path = Path(target_path)
        target_path.parent.mkdir(parents=True, exist_ok=True)

        params: Dict[str, Any] = {"format": fmt}
        if version_tag:
            params["version"] = version_tag

        # Eğer yaklaşık toplam boyut tahmin edilebiliyorsa (chunked stream için)
        est_total = 0
        try:
            stats = self.get_dataset_stats(dataset_id)
            if isinstance(stats, dict) and stats.get("total_size_bytes"):
                est_total = int(stats["total_size_bytes"])
        except Exception:
            pass

        url = f"{self.base_url}/datasets/{dataset_id}/export/download?{urlencode(params)}"
        return self._stream_download_url(
            url, target_path, use_auth=True, progress_cb=progress_cb, cancel_event=cancel_event, estimated_total=est_total
        )

