"""FFmpeg ile videoyu seçilen zaman aralıklarında/kesimlerinde güvenli biçimde kırpar ve birleştirir."""

import concurrent.futures
import gc
import json
import os
import shutil
import stat
import subprocess
import tempfile
import threading
import time
from pathlib import Path


def sureyi_bicimlendir(saniye):
    dakika, saniye = divmod(max(0.0, float(saniye)), 60)
    saat, dakika = divmod(int(dakika), 60)
    return f"{saat:02d}:{dakika:02d}:{saniye:04.1f}"


def video_ses_var_mi(video_yolu):
    """Videonun ses akışı içerip içermediğini kontrol eder."""
    bayrak = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cmd = [
        "ffprobe", "-v", "error", "-show_streams", "-select_streams", "a",
        "-of", "json", str(video_yolu),
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=bayrak)
        data = json.loads(res.stdout)
        return len(data.get("streams", [])) > 0
    except Exception:
        return False


def kirpma_komutu(video_yolu, cikis_yolu, baslangic, bitis, hizli_kopya=True):
    """Tek aralık için kırpma komutu; varsayılan olarak yeniden kodlamadan (-c copy) çok hızlı keser."""
    if baslangic < 0 or bitis <= baslangic:
        raise ValueError("Kesme süreleri geçersiz.")
    uzanti = Path(cikis_yolu).suffix.lower()
    faststart = ["-movflags", "+faststart"] if uzanti in (".mp4", ".m4v", ".mov") else []
    sure = float(bitis) - float(baslangic)

    if hizli_kopya:
        return [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{float(baslangic):.3f}", "-i", str(video_yolu), "-t", f"{sure:.3f}",
            "-map", "0:v:0", "-map", "0:a?",
            "-c", "copy", "-avoid_negative_ts", "make_zero",
            *faststart,
            "-progress", "pipe:1", "-nostats",
            str(cikis_yolu),
        ]

    return [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", str(baslangic), "-i", str(video_yolu), "-t", str(sure),
        "-map", "0:v:0", "-map", "0:a?",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21", "-pix_fmt", "yuv420p", "-threads", "0",
        "-c:a", "aac", "-b:a", "128k",
        *faststart, "-progress", "pipe:1", "-nostats",
        str(cikis_yolu),
    ]


def coklu_aralik_komutu(video_yolu, cikis_yolu, araliklar):
    """
    Birden fazla tutulacak aralığı (korunan parçaları) yeniden kodlayarak bağlayan yedek komut.
    Örn: [(0.0, 10.5), (20.0, 45.2)] -> 10.5 ile 20.0 arasını atar ve geri kalanları birleştirir.
    """
    if not araliklar:
        raise ValueError("En az bir kesim aralığı gereklidir.")

    if len(araliklar) == 1:
        s, e = araliklar[0]
        return kirpma_komutu(video_yolu, cikis_yolu, s, e, hizli_kopya=False)

    ses_mevcut = video_ses_var_mi(video_yolu)

    filtre_parcalari = []
    video_labels = []
    audio_labels = []

    for i, (s, e) in enumerate(araliklar):
        v_tag = f"v{i}"
        filtre_parcalari.append(f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[{v_tag}]")
        video_labels.append(f"[{v_tag}]")

        if ses_mevcut:
            a_tag = f"a{i}"
            filtre_parcalari.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[{a_tag}]")
            audio_labels.append(f"[{a_tag}]")

    n = len(araliklar)
    if ses_mevcut:
        interleaved = "".join([f"{video_labels[i]}{audio_labels[i]}" for i in range(n)])
        filtre_parcalari.append(f"{interleaved}concat=n={n}:v=1:a=1[outv][outa]")
        maps = ["-map", "[outv]", "-map", "[outa]"]
    else:
        v_only = "".join(video_labels)
        filtre_parcalari.append(f"{v_only}concat=n={n}:v=1:a=0[outv]")
        maps = ["-map", "[outv]"]

    filter_complex = ";".join(filtre_parcalari)

    return [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_yolu),
        "-filter_complex", filter_complex,
        *maps,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "21", "-pix_fmt", "yuv420p", "-threads", "0",
        *(["-c:a", "aac", "-b:a", "128k"] if ses_mevcut else []),
        "-movflags", "+faststart",
        "-progress", "pipe:1", "-nostats",
        str(cikis_yolu),
    ]


def _ffmpeg_calistir(komut, toplam_sure, ilerleme_fn, iptal_fn, popen, baz_yuzde=0.0, pay_yuzde=100.0):
    """FFmpeg sürecini ilerleme takibi ve pipe deadlock korumasıyla çalıştırır."""
    baslama = time.monotonic()
    bayrak = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    islem = popen(
        komut,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        creationflags=bayrak,
    )

    stderr_parcalari = []

    def _stderr_oku():
        try:
            if islem.stderr is not None:
                stderr_parcalari.append(islem.stderr.read())
        except Exception:
            pass

    err_thread = threading.Thread(target=_stderr_oku, daemon=True)
    err_thread.start()

    try:
        if islem.stdout is not None:
            for satir in islem.stdout:
                if iptal_fn():
                    islem.terminate()
                    raise InterruptedError("Video kırpma işlemi iptal edildi.")
                if not satir.startswith("out_time_ms="):
                    continue
                try:
                    video_suresi = int(satir.split("=", 1)[1]) / 1_000_000
                except ValueError:
                    continue

                ham_yuzde = min(100.0, max(0.0, video_suresi / max(toplam_sure, 0.001) * 100.0))
                hiz = video_suresi / max(time.monotonic() - baslama, 0.001)
                kalan = max(0.0, (toplam_sure - video_suresi) / max(hiz, 0.001))
                ilerleme_fn(baz_yuzde + (ham_yuzde * pay_yuzde / 100.0), kalan)

        err_thread.join(timeout=2.0)
        rc = islem.wait()
        if rc != 0:
            hata = "".join(stderr_parcalari).strip()
            raise RuntimeError(hata or "FFmpeg kırpma işlemini tamamlayamadı.")
    except Exception:
        if islem.poll() is None:
            try:
                islem.terminate()
                islem.wait(timeout=2.0)
            except Exception:
                pass
        raise
    finally:
        for akim in (islem.stdout, islem.stderr):
            try:
                if akim is not None:
                    akim.close()
            except Exception:
                pass


def _video_akis_bilgisi(video_yolu):
    """Videonun ilk video ve ilk ses akış metadata sözlüklerini döndürür."""
    bayrak = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cmd = [
        "ffprobe", "-v", "error", "-show_streams",
        "-of", "json", str(video_yolu),
    ]
    try:
        res = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=bayrak
        )
        if res.returncode != 0 or not res.stdout.strip():
            return None, None
        akislar = json.loads(res.stdout).get("streams", [])
        v_bilgi = next((a for a in akislar if a.get("codec_type") == "video"), None)
        a_bilgi = next((a for a in akislar if a.get("codec_type") == "audio"), None)
        return v_bilgi, a_bilgi
    except Exception:
        return None, None


def _video_suresi_ffprobe(video_yolu):
    """FFprobe ile video akış süresini (yoksa kapsayıcı süresini) saniye olarak döndürür."""
    bayrak = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=duration:format=duration",
        "-of", "json", str(video_yolu),
    ]
    try:
        res = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=bayrak
        )
        if res.returncode != 0 or not res.stdout.strip():
            return 0.0
        veri = json.loads(res.stdout)
        akislar = veri.get("streams", [])
        ham_sure = akislar[0].get("duration") if akislar else None
        if not ham_sure or ham_sure == "N/A":
            ham_sure = veri.get("format", {}).get("duration")
        return float(ham_sure) if ham_sure and ham_sure != "N/A" else 0.0
    except Exception:
        return 0.0


def _fps_hesapla(r_frame_rate):
    """Kesirli FPS metnini (ör. '30000/1001') float değere çevirir."""
    try:
        metin = str(r_frame_rate or "").strip()
        if "/" in metin:
            pay, payda = metin.split("/", 1)
            p_val, d_val = float(pay), float(payda)
            if p_val > 0 and d_val > 0:
                return p_val / d_val
        val = float(metin)
        if val > 0:
            return val
    except Exception:
        pass
    return 30.0


def _sonraki_keyframe_bul(video_yolu, baslangic, bitis):
    """Başlangıç zamanındaki veya hemen sonrasındaki ilk keyframe PTS değerini bulur."""
    bas = float(baslangic)
    if bas <= 0.02:
        return 0.0

    pencere = min(25.0, max(15.0, float(bitis) - bas + 2.0))
    okuma_araligi = f"{max(0.0, bas - 0.5):.3f}%+{pencere:.3f}"
    bayrak = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-read_intervals", okuma_araligi,
        "-skip_frame", "nokey",
        "-show_entries", "packet=pts_time,dts_time,flags",
        "-of", "csv=p=0", str(video_yolu),
    ]
    try:
        res = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=bayrak
        )
        if res.returncode != 0:
            return None
    except Exception:
        return None

    keyframeler = []
    for satir in res.stdout.splitlines():
        parcalar = [p.strip() for p in satir.split(",")]
        if not parcalar:
            continue
        if len(parcalar) >= 3 and "K" not in parcalar[2]:
            continue
        zaman_metin = parcalar[0]
        if (not zaman_metin or zaman_metin == "N/A") and len(parcalar) >= 2:
            zaman_metin = parcalar[1]
        try:
            keyframeler.append(float(zaman_metin))
        except ValueError:
            continue

    if not keyframeler:
        return None

    keyframeler.sort()
    for kf in keyframeler:
        if abs(kf - bas) <= 0.04:
            return kf
    for kf in keyframeler:
        if kf > bas + 0.04:
            return kf
    return None


def _ses_parcalarini_hazirla(kaynak, ses_yolu, araliklar, ses_bilgisi, tmp_path, iptal_fn, popen):
    """Seçili aralıkların sesini video keyframe'lerine takılmadan keser ve birleştirir."""
    if ses_bilgisi is None:
        return None

    # Video akışı atlanır ve -ss girdi (-i) sonrasına konur; böylece ses 5 sn'lik video keyframe'ine sıçramaz.
    if ses_bilgisi.get("codec_name") == "aac":
        if len(araliklar) == 1:
            s, e = araliklar[0]
            komut = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-discard:v", "all", "-i", str(kaynak),
                "-ss", f"{float(s):.6f}", "-t", f"{max(0.05, float(e) - float(s)):.6f}",
                "-vn", "-map", "0:a:0", "-c:a", "copy", "-avoid_negative_ts", "make_zero",
                str(ses_yolu),
            ]
            _ffmpeg_calistir(komut, max(0.1, float(e) - float(s)), lambda _y, _k: None, iptal_fn, popen)
        else:
            ses_parcalari = []
            for i, (s, e) in enumerate(araliklar):
                if iptal_fn():
                    raise InterruptedError("Video kırpma işlemi iptal edildi.")
                parca_yolu = tmp_path / f"a{i}.aac"
                parca_sure = max(0.05, float(e) - float(s))
                komut = [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-discard:v", "all", "-i", str(kaynak),
                    "-ss", f"{float(s):.6f}", "-t", f"{parca_sure:.6f}",
                    "-vn", "-map", "0:a:0", "-c:a", "copy", "-f", "adts",
                    str(parca_yolu),
                ]
                _ffmpeg_calistir(komut, parca_sure, lambda _y, _k: None, iptal_fn, popen)
                ses_parcalari.append(parca_yolu)

            ses_liste = tmp_path / "alist.txt"
            ses_liste.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in ses_parcalari) + "\n",
                encoding="utf-8",
            )
            birles_komut = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "concat", "-safe", "0", "-i", str(ses_liste),
                "-c:a", "copy", "-bsf:a", "aac_adtstoasc",
                str(ses_yolu),
            ]
            toplam_sure = sum(max(0.0, float(e) - float(s)) for s, e in araliklar)
            _ffmpeg_calistir(birles_komut, max(0.1, toplam_sure), lambda _y, _k: None, iptal_fn, popen)
    else:
        filtre = [
            f"[0:a]atrim=start={float(s):.6f}:end={float(e):.6f},asetpts=PTS-STARTPTS[a{i}]"
            for i, (s, e) in enumerate(araliklar)
        ]
        if len(araliklar) > 1:
            etiketler = "".join(f"[a{i}]" for i in range(len(araliklar)))
            filtre.append(f"{etiketler}concat=n={len(araliklar)}:v=0:a=1[outa]")
            ses_esleme = "[outa]"
        else:
            ses_esleme = "[a0]"
        komut = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-discard:v", "all", "-i", str(kaynak), "-vn",
            "-filter_complex", ";".join(filtre), "-map", ses_esleme,
            "-c:a", "aac", "-b:a", "128k",
            str(ses_yolu),
        ]
        toplam_sure = sum(max(0.0, float(e) - float(s)) for s, e in araliklar)
        _ffmpeg_calistir(komut, max(0.1, toplam_sure), lambda _y, _k: None, iptal_fn, popen)

    if not ses_yolu.is_file() or ses_yolu.stat().st_size <= 0:
        raise RuntimeError("Ses akışı hazırlanırken boş çıktı oluştu.")
    return ses_yolu


def _akilli_hizli_kirp(kaynak, cikis, araliklar, ilerleme_fn, iptal_fn, popen):
    """
    Akıllı kesim (Smart Cut): H.264 videoda her aralığın yalnızca ilk keyframe öncesi kısa
    başlangıcını yeniden kodlar, gövdesini ise -c copy ile kayıpsız ve çok hızlı birleştirir.
    """
    v_bilgi, a_bilgi = _video_akis_bilgisi(kaynak)
    if (
        v_bilgi is None
        or v_bilgi.get("codec_name") != "h264"
        or v_bilgi.get("pix_fmt") not in ("yuv420p", "yuvj420p")
        or kaynak.suffix.lower() not in (".mp4", ".m4v", ".mov", ".mkv", ".ts")
    ):
        raise RuntimeError("Akıllı kesim bu video biçimi için desteklenmiyor.")

    prof_ham = str(v_bilgi.get("profile", "high")).lower()
    if "baseline" in prof_ham:
        profil = "baseline"
    elif "main" in prof_ham:
        profil = "main"
    else:
        profil = "high"

    r_fps = v_bilgi.get("r_frame_rate") or "30/1"
    fps = _fps_hesapla(r_fps)
    kare_dt = 1.0 / max(1.0, fps)
    refs = max(1, min(4, int(v_bilgi.get("refs") or 1)))
    toplam_hedef_sure = sum(max(0.0, float(e) - float(s)) for s, e in araliklar)

    with tempfile.TemporaryDirectory(prefix="mgx_kirp_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        gorevler = []
        idx = 0
        for s_ham, e_ham in araliklar:
            if iptal_fn():
                raise InterruptedError("Video kırpma işlemi iptal edildi.")
            s, e = float(s_ham), float(e_ham)
            kf = _sonraki_keyframe_bul(kaynak, s, e)
            if kf is not None and abs(kf - s) <= 0.04:
                gorevler.append(("copy", kf, e, tmp_path / f"p{idx}.ts"))
                idx += 1
            elif kf is not None and kf < e - 0.15:
                bas_bitis = (kf - 0.25 * kare_dt) if (kf - s) > (kare_dt * 1.5) else kf
                gorevler.append(("enc", s, bas_bitis, tmp_path / f"p{idx}.ts"))
                idx += 1
                gorevler.append(("copy", kf, e, tmp_path / f"p{idx}.ts"))
                idx += 1
            else:
                gorevler.append(("enc", s, e, tmp_path / f"p{idx}.ts"))
                idx += 1

        ilerleme_fn(10.0, 0.0)
        enc_sayisi = sum(1 for g in gorevler if g[0] == "enc")
        enc_thread = max(1, min(4, (os.cpu_count() or 4) // max(1, enc_sayisi)))
        # bframes=0: kısa başlangıç parçasında son karenin PTS/DTS terslenmesi ve concat çakışmasını önler.
        x264_params = f"sps-id=1:bframes=0:ref={refs}:keyint=60"

        tamamlanan_is = 0
        toplam_is = len(gorevler) + (1 if a_bilgi is not None else 0)
        baslangic_ani = time.monotonic()
        kilit = threading.Lock()

        def _ilerleme_bildir():
            nonlocal tamamlanan_is
            with kilit:
                tamamlanan_is += 1
                oran = min(1.0, tamamlanan_is / max(1, toplam_is))
                gecen = max(time.monotonic() - baslangic_ani, 0.001)
                kalan = max(0.0, gecen * ((1.0 - oran) / max(oran, 0.001))) if oran > 0.0 else 0.0
                ilerleme_fn(10.0 + (70.0 * oran), kalan)

        def _parca_isle(tur, bas, bit, cikti_yolu):
            if iptal_fn():
                raise InterruptedError("Video kırpma işlemi iptal edildi.")
            if tur == "copy":
                # +5 ms payı, float PTS yuvarlamasında -ss'in bir önceki 5 sn keyframe'e düşmesini engeller.
                ss_deger = (bas + 0.005) if bas > 0.02 else 0.0
                sure = max(0.05, bit - ss_deger)
                komut = [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{ss_deger:.6f}", "-i", str(kaynak), "-t", f"{sure:.6f}",
                    "-map", "0:v:0", "-an", "-c:v", "copy",
                    "-bsf:v", "h264_mp4toannexb", "-f", "mpegts",
                    str(cikti_yolu),
                ]
            else:
                sure = max(0.05, bit - bas)
                komut = [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{bas:.6f}", "-i", str(kaynak), "-t", f"{sure:.6f}",
                    "-map", "0:v:0", "-an",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
                    "-profile:v", profil, "-pix_fmt", "yuv420p",
                    "-r", str(r_fps), "-threads", str(enc_thread),
                    "-x264-params", x264_params,
                    "-bsf:v", "h264_mp4toannexb", "-f", "mpegts",
                    str(cikti_yolu),
                ]
            _ffmpeg_calistir(komut, max(0.1, sure), lambda _y, _k: None, iptal_fn, popen)
            _ilerleme_bildir()

        ses_yolu = tmp_path / "audio.m4a"
        ses_var = a_bilgi is not None

        def _ses_gorevi():
            _ses_parcalarini_hazirla(kaynak, ses_yolu, araliklar, a_bilgi, tmp_path, iptal_fn, popen)
            _ilerleme_bildir()

        max_isci = min(6, max(1, toplam_is))
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_isci) as havuz:
            gelecekler = [havuz.submit(_parca_isle, *g) for g in gorevler]
            if ses_var:
                gelecekler.append(havuz.submit(_ses_gorevi))
            for g in concurrent.futures.as_completed(gelecekler):
                if iptal_fn():
                    for bekleyen in gelecekler:
                        bekleyen.cancel()
                    raise InterruptedError("Video kırpma işlemi iptal edildi.")
                g.result()

        liste_yolu = tmp_path / "list.txt"
        liste_yolu.write_text(
            "\n".join(f"file '{g[3].as_posix()}'" for g in gorevler) + "\n",
            encoding="utf-8",
        )
        faststart = ["-movflags", "+faststart"] if cikis.suffix.lower() in (".mp4", ".m4v", ".mov") else []
        concat_komut = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(liste_yolu),
        ]
        if ses_var and ses_yolu.is_file():
            concat_komut += ["-i", str(ses_yolu), "-map", "0:v:0", "-map", "1:a:0"]
        else:
            concat_komut += ["-map", "0:v:0"]
        concat_komut += ["-c", "copy", *faststart, "-progress", "pipe:1", "-nostats", str(cikis)]
        _ffmpeg_calistir(concat_komut, max(0.1, toplam_hedef_sure), ilerleme_fn, iptal_fn, popen, 80.0, 15.0)

    if not cikis.is_file() or cikis.stat().st_size <= 0:
        raise RuntimeError("Akıllı kesim çıktısı boş oluştu.")

    gercek_sure = _video_suresi_ffprobe(cikis)
    tolerans = max(0.6, min(1.8, 0.03 * toplam_hedef_sure))
    if gercek_sure <= 0.0 or abs(gercek_sure - toplam_hedef_sure) > tolerans:
        raise RuntimeError(
            f"Akıllı kesim süresi hedefle uyuşmadı ({gercek_sure:.2f}s != {toplam_hedef_sure:.2f}s)."
        )


def _paralel_yeniden_kodla(kaynak, cikis, araliklar, ilerleme_fn, iptal_fn, popen):
    """H.264 dışındaki kodekler veya yedek yol için aralıkları çoklu iş parçacığıyla kodlar."""
    _, a_bilgi = _video_akis_bilgisi(kaynak)
    toplam_hedef_sure = sum(max(0.0, float(e) - float(s)) for s, e in araliklar)
    isciler = min(4, max(1, (os.cpu_count() or 4) // 2))
    parca_uzunlugu = max(8.0, toplam_hedef_sure / isciler)

    dilimler = []
    for s_ham, e_ham in araliklar:
        mevcut, bitis = float(s_ham), float(e_ham)
        while mevcut < bitis - 0.05:
            sonraki = min(bitis, mevcut + parca_uzunlugu)
            if bitis - sonraki < 3.0:
                sonraki = bitis
            dilimler.append((mevcut, sonraki))
            mevcut = sonraki

    thread_basi = max(1, min(4, (os.cpu_count() or 4) // max(1, min(isciler, len(dilimler)))))
    timescale = ["-video_track_timescale", "90000"] if cikis.suffix.lower() in (".mp4", ".m4v", ".mov") else []

    with tempfile.TemporaryDirectory(prefix="mgx_enc_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        parca_yollari = [tmp_path / f"v{i}.mp4" for i in range(len(dilimler))]
        tamamlanan_sure = 0.0
        baslangic_ani = time.monotonic()
        kilit = threading.Lock()

        def _dilim_kodla(indeks, s, e):
            if iptal_fn():
                raise InterruptedError("Video kırpma işlemi iptal edildi.")
            sure = max(0.05, e - s)
            komut = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{s:.4f}", "-i", str(kaynak), "-t", f"{sure:.4f}",
                "-map", "0:v:0", "-an",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                "-threads", str(thread_basi),
                *timescale,
                str(parca_yollari[indeks]),
            ]
            _ffmpeg_calistir(komut, sure, lambda _y, _k: None, iptal_fn, popen)
            with kilit:
                nonlocal tamamlanan_sure
                tamamlanan_sure += sure
                oran = min(1.0, tamamlanan_sure / max(toplam_hedef_sure, 0.001))
                gecen = max(time.monotonic() - baslangic_ani, 0.001)
                kalan = max(0.0, gecen * ((1.0 - oran) / max(oran, 0.001))) if oran > 0.0 else 0.0
                ilerleme_fn(80.0 * oran, kalan)

        ses_yolu = tmp_path / "audio.m4a"
        ses_var = a_bilgi is not None

        with concurrent.futures.ThreadPoolExecutor(max_workers=isciler + (1 if ses_var else 0)) as havuz:
            gelecekler = [havuz.submit(_dilim_kodla, i, s, e) for i, (s, e) in enumerate(dilimler)]
            if ses_var:
                gelecekler.append(
                    havuz.submit(
                        _ses_parcalarini_hazirla,
                        kaynak, ses_yolu, araliklar, a_bilgi, tmp_path, iptal_fn, popen,
                    )
                )
            for g in concurrent.futures.as_completed(gelecekler):
                if iptal_fn():
                    for bekleyen in gelecekler:
                        bekleyen.cancel()
                    raise InterruptedError("Video kırpma işlemi iptal edildi.")
                g.result()

        liste_yolu = tmp_path / "list.txt"
        liste_yolu.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in parca_yollari) + "\n",
            encoding="utf-8",
        )
        faststart = ["-movflags", "+faststart"] if cikis.suffix.lower() in (".mp4", ".m4v", ".mov") else []
        concat_komut = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(liste_yolu),
        ]
        if ses_var and ses_yolu.is_file():
            concat_komut += ["-i", str(ses_yolu), "-map", "0:v:0", "-map", "1:a:0"]
        else:
            concat_komut += ["-map", "0:v:0"]
        concat_komut += ["-c", "copy", *faststart, "-progress", "pipe:1", "-nostats", str(cikis)]
        _ffmpeg_calistir(concat_komut, max(0.1, toplam_hedef_sure), ilerleme_fn, iptal_fn, popen, 80.0, 15.0)

    if not cikis.is_file() or cikis.stat().st_size <= 0:
        raise RuntimeError("Paralel yeniden kodlama çıktısı boş oluştu.")


def _dosyayi_guvenli_degistir(cikis: Path, kaynak: Path) -> Path:
    """Windows dosya kilidi, salt-okunur bayrağı ve paylaşımlı okuma engellerini aşarak dosyayı değiştirir."""
    gc.collect()
    try:
        os.chmod(kaynak, stat.S_IWRITE)
    except OSError:
        pass

    son_hata = None
    for deneme in range(12):
        # 1. Doğrudan atomik değişim (os.replace)
        try:
            os.replace(cikis, kaynak)
            return kaynak
        except PermissionError as err:
            son_hata = err

        # 2. Yeniden adlandırıp değiştir (eski tutamaçlar geçici isme aksın)
        yedek = kaynak.with_name(f"{kaynak.stem}_tmp_{int(time.time() * 1000)}{kaynak.suffix}")
        try:
            os.rename(kaynak, yedek)
            try:
                os.replace(cikis, kaynak)
            except Exception:
                if yedek.exists() and not kaynak.exists():
                    try:
                        os.rename(yedek, kaynak)
                    except OSError:
                        pass
                raise
            try:
                yedek.unlink(missing_ok=True)
            except OSError:
                pass
            return kaynak
        except PermissionError as err:
            son_hata = err
        except OSError:
            pass

        # 3. Yerinde akış kopyalaması (Explorer önizleme / AV paylaşımlı okuma kilidi varken çalışır)
        if deneme >= 2:
            try:
                with open(cikis, "rb") as src_f, open(kaynak, "wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f, length=4 * 1024 * 1024)
                    dst_f.flush()
                try:
                    cikis.unlink(missing_ok=True)
                except OSError:
                    pass
                return kaynak
            except PermissionError as err:
                son_hata = err

        time.sleep(0.2)

    # Tüm yöntemler başarısızsa (ör. başka oynatıcı dosyayı özel kilitle açmışsa) hazır kırpılmış videoyu KORU!
    korunan = kaynak.with_name(f"{kaynak.stem}_kirpilmis{kaynak.suffix}")
    if korunan.exists():
        korunan = kaynak.with_name(f"{kaynak.stem}_kirpilmis_{int(time.time())}{kaynak.suffix}")
    try:
        os.replace(cikis, korunan)
    except OSError:
        korunan = cikis

    detay = f" ({son_hata})" if son_hata else ""
    raise PermissionError(
        f"Orijinal dosya başka bir program tarafından kilitli olduğu için üzerine yazılamadı: {kaynak}{detay}\n"
        f"Kırpılmış yeni video kaybolmaması için buraya kaydedildi: {korunan}"
    )


def video_coklu_kirp_uzerine(
    video_yolu, araliklar, ilerleme_fn=None, iptal_fn=None, islem_fn=None,
):
    """
    Belirtilen aralıkları tutarak (aradaki silinmiş kısımları atarak) videoyu işler
    ve doğrudan orijinal dosyanın üzerine yazar.
    araliklar: list of (baslangic_saniye, bitis_saniye)
    """
    kaynak = Path(video_yolu)
    if not kaynak.is_file():
        raise FileNotFoundError(str(kaynak))

    toplam_hedef_sure = sum(max(0.0, e - s) for s, e in araliklar)
    if toplam_hedef_sure <= 0.05:
        raise ValueError("Kırpma sonrası video süresi çok kısa veya geçersiz.")

    cikis = Path(f"{kaynak}.kirpiliyor{kaynak.suffix}")
    ilerleme_fn = ilerleme_fn or (lambda _yuzde, _kalan: None)
    iptal_fn = iptal_fn or (lambda: False)
    popen = islem_fn or subprocess.Popen
    degistirme_basladi = False

    try:
        if islem_fn is None:
            try:
                _akilli_hizli_kirp(kaynak, cikis, araliklar, ilerleme_fn, iptal_fn, popen)
            except InterruptedError:
                raise
            except Exception:
                try:
                    cikis.unlink(missing_ok=True)
                except OSError:
                    pass
                try:
                    _paralel_yeniden_kodla(kaynak, cikis, araliklar, ilerleme_fn, iptal_fn, popen)
                except InterruptedError:
                    raise
                except Exception:
                    try:
                        cikis.unlink(missing_ok=True)
                    except OSError:
                        pass
                    komut = coklu_aralik_komutu(kaynak, cikis, araliklar)
                    _ffmpeg_calistir(komut, toplam_hedef_sure, ilerleme_fn, iptal_fn, popen, 0.0, 100.0)
        else:
            komut = coklu_aralik_komutu(kaynak, cikis, araliklar)
            _ffmpeg_calistir(komut, toplam_hedef_sure, ilerleme_fn, iptal_fn, popen, 0.0, 100.0)

        if not cikis.is_file() or cikis.stat().st_size <= 0:
            raise RuntimeError("FFmpeg kırpma işlemini tamamlayamadı.")

        degistirme_basladi = True
        _dosyayi_guvenli_degistir(cikis, kaynak)
        ilerleme_fn(100.0, 0.0)
        return kaynak
    except Exception:
        if not degistirme_basladi:
            try:
                cikis.unlink(missing_ok=True)
            except OSError:
                pass
        raise


def video_kirp_uzerine(
    video_yolu, baslangic, bitis, ilerleme_fn=None, iptal_fn=None, islem_fn=None,
):
    """Tek aralık geriye uyumluluk fonksiyonu."""
    return video_coklu_kirp_uzerine(
        video_yolu, [(float(baslangic), float(bitis))], ilerleme_fn, iptal_fn, islem_fn
    )
