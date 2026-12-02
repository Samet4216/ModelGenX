"""Model Karşılaştırma ve Hakemlik Analiz Raporu Üreteci (PNG).

İki rapor modu sunar:
1. Manuel Mod Raporu: Klasik 1400x1040 hakemli karşılaştırma raporu.
2. Otonom Mod Raporu: 1800x2420 kapsamlı telemetri raporu (6 boyutlu bileşik skor,
   BoT-SORT & Kalman stabilite karnesi, 2x2 Matplotlib grafik paneli, video zaman
   çizelgesi şeridi ve otomatik mühendislik teşhisleri).
"""

from __future__ import annotations

import math
import os
import tempfile
import textwrap
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _font_al(boyut: int, kalin: bool = False):
    """Sistemde bulunan Segoe UI, Arial veya varsayılan PIL fontunu yükler."""
    font_adlari = [
        "seguisb.ttf" if kalin else "segoeui.ttf",
        "arialbd.ttf" if kalin else "arial.ttf",
        "tahoma.ttf",
    ]
    for ad in font_adlari:
        try:
            return ImageFont.truetype(ad, boyut)
        except Exception:
            pass
    return ImageFont.load_default()


def _text_genislik(draw: ImageDraw.ImageDraw, metin: str, font: Any) -> int:
    try:
        bbox = draw.textbbox((0, 0), metin, font=font)
        return int(bbox[2] - bbox[0])
    except Exception:
        return int(len(metin) * 7)


def _sagdan_metin_ciz(draw: ImageDraw.ImageDraw, sag_x: int, y: int, metin: str, fill: str, font: Any) -> None:
    """Metni sağ sınırdan sola doğru hizalayarak etiketlerle çakışmasını önler."""
    w = _text_genislik(draw, metin, font)
    draw.text((sag_x - w, y), metin, fill=fill, font=font)


def _matplotlib_fig_pil_cevir(fig: Any) -> Image.Image:
    """Thread-safe FigureCanvasAgg üzerinden bellek içi RGBA -> PIL.Image dönüşümü yapar."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    buf = np.asarray(canvas.buffer_rgba())
    return Image.fromarray(buf.copy(), mode="RGBA")


def _otonom_2x2_grafikler_olustur(
    sol_model_adi: str,
    sag_model_adi: str,
    otonom: Dict[str, Any],
    w_pane: int = 855,
    h_pane: int = 380,
) -> Optional[List[Image.Image]]:
    """Thread-safe Matplotlib Agg kullanarak 4 adet koyu tema analiz grafiği üretir."""
    mpl_dir = Path(tempfile.gettempdir()) / "modelgenx_mpl_cache"
    try:
        mpl_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("MPLCONFIGDIR", str(mpl_dir))
    except Exception:
        pass

    from matplotlib import rcParams
    from matplotlib.figure import Figure

    rcParams["font.sans-serif"] = ["DejaVu Sans", "Segoe UI", "Arial"]
    rcParams["axes.unicode_minus"] = False

    bg_fig = "#06101d"
    bg_ax = "#081424"
    c_border = "#1e3a5f"
    c_a = "#10b981"
    c_b = "#ec4899"
    c_text = "#e2e8f0"
    c_muted = "#94a3b8"

    a_ad = str(sol_model_adi)[:18]
    b_ad = str(sag_model_adi)[:18]
    dpi = 120
    fw_in = w_pane / dpi
    fh_in = h_pane / dpi
    paneller: List[Image.Image] = []

    # ------------------------------------------------------------------
    # Grafik 1: 6 Boyutlu Performans Radarı (Spider / Polar)
    # ------------------------------------------------------------------
    fig1 = Figure(figsize=(fw_in, fh_in), dpi=dpi, facecolor=bg_fig)
    ax1 = fig1.add_subplot(111, projection="polar", facecolor=bg_ax)
    kategoriler = [
        "Olay & Hakem",
        "Stabilite &\nBoT-SORT",
        "Yakalama &\nTutunma",
        "Eşik Dayanıkl.",
        "Uzak &\nBlur",
        "Çıkarım\nHızı",
    ]
    anahtarlar = ["olay_hakem", "stabilite", "yakalama_tutunma", "esik_dayaniklilik", "zorluk_uzak", "hiz"]
    alt = otonom.get("alt_boyutlar", {})
    vals_a = [float(alt.get("a", {}).get(k, 50.0)) for k in anahtarlar]
    vals_b = [float(alt.get("b", {}).get(k, 50.0)) for k in anahtarlar]

    N = len(kategoriler)
    angles = [n / float(N) * 2.0 * math.pi for n in range(N)]
    angles_closed = angles + [angles[0]]
    vals_a_closed = vals_a + [vals_a[0]]
    vals_b_closed = vals_b + [vals_b[0]]

    ax1.set_theta_offset(math.pi / 2.0)
    ax1.set_theta_direction(-1)
    ax1.set_ylim(0, 100)
    ax1.set_yticks([25, 50, 75, 100])
    ax1.set_yticklabels(["25", "50", "75", "100"], color=c_muted, fontsize=7)
    ax1.set_xticks(angles)
    ax1.set_xticklabels(kategoriler, color=c_text, fontsize=8.5, fontweight="bold")
    ax1.tick_params(axis="x", pad=7)
    ax1.grid(color="#1d3550", linestyle="--", linewidth=0.7)
    ax1.spines["polar"].set_color(c_border)

    ax1.plot(angles_closed, vals_a_closed, color=c_a, linewidth=2.2, label=f"{a_ad} ({otonom.get('bilesik_skor_a', 0):.1f})")
    ax1.fill(angles_closed, vals_a_closed, color=c_a, alpha=0.22)
    ax1.plot(angles_closed, vals_b_closed, color=c_b, linewidth=2.2, label=f"{b_ad} ({otonom.get('bilesik_skor_b', 0):.1f})")
    ax1.fill(angles_closed, vals_b_closed, color=c_b, alpha=0.20)
    fig1.suptitle("6 Boyutlu Bileşik Performans Radarı (/100)", color="#38bdf8", fontsize=11, fontweight="bold", y=0.95)
    fig1.subplots_adjust(left=0.06, right=0.66, top=0.73, bottom=0.14)
    ax1.legend(loc="center left", bbox_to_anchor=(1.22, 0.72), facecolor=bg_fig, edgecolor=c_border, labelcolor=c_text, fontsize=8.5)
    paneller.append(_matplotlib_fig_pil_cevir(fig1))

    # ------------------------------------------------------------------
    # Grafik 2: Çoklu Eşik Dayanıklılık Eğrisi (0.25 -> 0.80)
    # ------------------------------------------------------------------
    fig2 = Figure(figsize=(fw_in, fh_in), dpi=dpi, facecolor=bg_fig)
    ax2 = fig2.add_subplot(111, facecolor=bg_ax)
    esik = otonom.get("esik", {})
    esikler = [f"{e:.2f}" for e in esik.get("esikler", [0.25, 0.35, 0.50, 0.65, 0.80])]
    egri_a = esik.get("egri_a", [0] * len(esikler))
    egri_b = esik.get("egri_b", [0] * len(esikler))
    auc_a = esik.get("auc_a", 0.0)
    auc_b = esik.get("auc_b", 0.0)

    x_idx = np.arange(len(esikler))
    ax2.plot(x_idx, egri_a, marker="o", markersize=6, linewidth=2.4, color=c_a, label=f"{a_ad} (AUC: {auc_a:.1f})")
    ax2.fill_between(x_idx, egri_a, color=c_a, alpha=0.14)
    ax2.plot(x_idx, egri_b, marker="s", markersize=6, linewidth=2.4, color=c_b, label=f"{b_ad} (AUC: {auc_b:.1f})")
    ax2.fill_between(x_idx, egri_b, color=c_b, alpha=0.12)

    for xi, ya, yb in zip(x_idx, egri_a, egri_b):
        ax2.annotate(f"%{ya:.0f}", (xi, ya), textcoords="offset points", xytext=(0, 7), ha="center", color=c_a, fontsize=8, fontweight="bold")
        ax2.annotate(f"%{yb:.0f}", (xi, yb), textcoords="offset points", xytext=(0, -13), ha="center", color=c_b, fontsize=8, fontweight="bold")

    ax2.set_xticks(x_idx)
    ax2.set_xticklabels(esikler, color=c_text, fontsize=9)
    ax2.set_ylim(-5, 112)
    ax2.set_ylabel("Hedef Tutunma Oranı (%)", color=c_muted, fontsize=9)
    ax2.set_xlabel("Güven Eşiği (Conf)", color=c_muted, fontsize=9)
    ax2.tick_params(colors=c_muted, labelsize=8)
    ax2.grid(color="#1d3550", linestyle="--", linewidth=0.7, alpha=0.7)
    for sp in ax2.spines.values():
        sp.set_color(c_border)
    kaynak_etiket = "Mutabakat Hedefi" if esik.get("kaynak") == "mutabakat" else "Video Kareleri"
    ax2.set_title(f"Çoklu Eşik Dayanıklılık Eğrisi ({kaynak_etiket})", color="#38bdf8", fontsize=11, fontweight="bold", pad=10)
    ax2.legend(loc="lower left", facecolor=bg_fig, edgecolor=c_border, labelcolor=c_text, fontsize=8.5)
    fig2.tight_layout(pad=1.2)
    paneller.append(_matplotlib_fig_pil_cevir(fig2))

    # ------------------------------------------------------------------
    # Grafik 3: Hedef Boyutuna Göre Karne (Uzak / Orta / Yakın)
    # ------------------------------------------------------------------
    fig3 = Figure(figsize=(fw_in, fh_in), dpi=dpi, facecolor=bg_fig)
    ax3 = fig3.add_subplot(111, facecolor=bg_ax)
    boyut = otonom.get("boyut", {})
    siniflar = ["kucuk", "orta", "buyuk"]
    etiketler_b = ["Uzak (<32px)", "Orta (32-96px)", "Yakın (>96px)"]
    det_a = [int(boyut.get("a", {}).get(s, {}).get("tespit_kare", 0)) for s in siniflar]
    det_b = [int(boyut.get("b", {}).get(s, {}).get("tespit_kare", 0)) for s in siniflar]
    acc_a = [float(boyut.get("a", {}).get(s, {}).get("dogruluk", 0.0)) for s in siniflar]
    acc_b = [float(boyut.get("b", {}).get(s, {}).get("dogruluk", 0.0)) for s in siniflar]

    xb = np.arange(len(siniflar))
    w_bar = 0.34
    bars_a = ax3.bar(xb - w_bar / 2, det_a, width=w_bar, color=c_a, edgecolor="#064e3b", label=a_ad)
    bars_b = ax3.bar(xb + w_bar / 2, det_b, width=w_bar, color=c_b, edgecolor="#831843", label=b_ad)

    y_max3 = max([1] + det_a + det_b)
    ax3.set_ylim(0, y_max3 * 1.26)
    for bar, d_val, acc_val, col in (
        list(zip(bars_a, det_a, acc_a, [c_a] * 3))
        + list(zip(bars_b, det_b, acc_b, [c_b] * 3))
    ):
        ax3.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + y_max3 * 0.02,
            f"{d_val}k\n(%{acc_val:.0f})",
            ha="center",
            va="bottom",
            color=col,
            fontsize=7.8,
            fontweight="bold",
        )

    ax3.set_xticks(xb)
    ax3.set_xticklabels(etiketler_b, color=c_text, fontsize=9, fontweight="bold")
    ax3.set_ylabel("Tespit Edilen Kare Sayısı", color=c_muted, fontsize=9)
    ax3.tick_params(colors=c_muted, labelsize=8)
    ax3.grid(axis="y", color="#1d3550", linestyle="--", linewidth=0.7, alpha=0.7)
    for sp in ax3.spines.values():
        sp.set_color(c_border)
    ax3.set_title("Hedef Boyutuna Göre Tespit & Doğruluk Karnesi", color="#38bdf8", fontsize=11, fontweight="bold", pad=10)
    ax3.legend(loc="upper right", facecolor=bg_fig, edgecolor=c_border, labelcolor=c_text, fontsize=8.5)
    fig3.tight_layout(pad=1.2)
    paneller.append(_matplotlib_fig_pil_cevir(fig3))

    # ------------------------------------------------------------------
    # Grafik 4: Motion Blur Dayanıklılığı & Çıkarım Gecikmesi (Ort vs P95)
    # ------------------------------------------------------------------
    fig4 = Figure(figsize=(fw_in, fh_in), dpi=dpi, facecolor=bg_fig)
    ax4_l = fig4.add_subplot(121, facecolor=bg_ax)
    ax4_r = fig4.add_subplot(122, facecolor=bg_ax)

    blur = otonom.get("blur", {})
    b_kat = ["Normal\nTespit %", "Blur\nTespit %", "Blur\nTutunma %"]
    b_vals_a = [float(blur.get("normal_tespit_a", 0)), float(blur.get("bulanik_tespit_a", 0)), float(blur.get("bulanik_tutunma_a", 100))]
    b_vals_b = [float(blur.get("normal_tespit_b", 0)), float(blur.get("bulanik_tespit_b", 0)), float(blur.get("bulanik_tutunma_b", 100))]
    xl = np.arange(3)
    ax4_l.bar(xl - 0.18, b_vals_a, width=0.34, color=c_a, label=a_ad)
    ax4_l.bar(xl + 0.18, b_vals_b, width=0.34, color=c_b, label=b_ad)
    ax4_l.set_ylim(0, 120)
    for i, (va, vb) in enumerate(zip(b_vals_a, b_vals_b)):
        ax4_l.text(i - 0.18, va + 2, f"{va:.0f}%", ha="center", color=c_a, fontsize=7.5, fontweight="bold")
        ax4_l.text(i + 0.18, vb + 2, f"{vb:.0f}%", ha="center", color=c_b, fontsize=7.5, fontweight="bold")
    ax4_l.set_xticks(xl)
    ax4_l.set_xticklabels(b_kat, color=c_text, fontsize=8)
    ax4_l.tick_params(colors=c_muted, labelsize=7.5)
    ax4_l.grid(axis="y", color="#1d3550", linestyle="--", linewidth=0.6, alpha=0.7)
    for sp in ax4_l.spines.values():
        sp.set_color(c_border)
    ax4_l.set_title("Motion Blur Dayanıklılığı", color="#38bdf8", fontsize=10, fontweight="bold", pad=8)
    ax4_l.legend(loc="upper right", facecolor=bg_fig, edgecolor=c_border, labelcolor=c_text, fontsize=7.5)

    hiz_a = otonom.get("hiz", {}).get("a", {})
    hiz_b = otonom.get("hiz", {}).get("b", {})
    h_vals_a = [float(hiz_a.get("ort_ms", 0.0)), float(hiz_a.get("p95_ms", 0.0))]
    h_vals_b = [float(hiz_b.get("ort_ms", 0.0)), float(hiz_b.get("p95_ms", 0.0))]
    xr = np.arange(2)
    ymax_h = max([1.0] + h_vals_a + h_vals_b)
    ax4_r.bar(xr - 0.18, h_vals_a, width=0.34, color=c_a, label=f"{a_ad} ({hiz_a.get('teorik_fps', 0):.0f} FPS)")
    ax4_r.bar(xr + 0.18, h_vals_b, width=0.34, color=c_b, label=f"{b_ad} ({hiz_b.get('teorik_fps', 0):.0f} FPS)")
    ax4_r.set_ylim(0, ymax_h * 1.28)
    for i, (va, vb) in enumerate(zip(h_vals_a, h_vals_b)):
        ax4_r.text(i - 0.18, va + ymax_h * 0.02, f"{va:.1f}", ha="center", color=c_a, fontsize=8, fontweight="bold")
        ax4_r.text(i + 0.18, vb + ymax_h * 0.02, f"{vb:.1f}", ha="center", color=c_b, fontsize=8, fontweight="bold")
    ax4_r.set_xticks(xr)
    ax4_r.set_xticklabels(["Ortalama (ms)", "P95 Kuyruk (ms)"], color=c_text, fontsize=8.5)
    ax4_r.tick_params(colors=c_muted, labelsize=7.5)
    ax4_r.grid(axis="y", color="#1d3550", linestyle="--", linewidth=0.6, alpha=0.7)
    for sp in ax4_r.spines.values():
        sp.set_color(c_border)
    ax4_r.set_title("Çıkarım Hızı (ms — Düşük İyi)", color="#38bdf8", fontsize=10, fontweight="bold", pad=8)
    ax4_r.legend(loc="upper left", facecolor=bg_fig, edgecolor=c_border, labelcolor=c_text, fontsize=7.5)

    fig4.tight_layout(pad=1.2)
    paneller.append(_matplotlib_fig_pil_cevir(fig4))

    return paneller


def _yedek_grafik_ciz(draw: ImageDraw.ImageDraw, x0: int, y0: int, w: int, h: int, otonom: Dict[str, Any], f_title: Any, f_lbl: Any) -> None:
    """Matplotlib başarısız olursa raporun daima oluşması için saf Pillow özet grafik kartları çizer."""
    draw.rounded_rectangle((x0, y0, x0 + w, y0 + h), radius=12, fill="#081424", outline="#142c44", width=1)
    draw.text((x0 + 25, y0 + 18), "📊 6 BOYUTLU OTONOM SKOR DAĞILIMI (A vs B)", fill="#38bdf8", font=f_title)
    alt = otonom.get("alt_boyutlar", {})
    satirlar = [
        ("Olay & Hakem (%30)", "olay_hakem"),
        ("Stabilite & BoT-SORT (%20)", "stabilite"),
        ("Yakalama & Tutunma (%15)", "yakalama_tutunma"),
        ("Çoklu Eşik Dayanıklılığı (%15)", "esik_dayaniklilik"),
        ("Uzak Hedef & Blur (%10)", "zorluk_uzak"),
        ("Çıkarım Hızı (%10)", "hiz"),
    ]
    bar_x = x0 + 340
    bar_max = w - 480
    for i, (ad, k) in enumerate(satirlar):
        ry = y0 + 80 + i * 105
        va = float(alt.get("a", {}).get(k, 50.0))
        vb = float(alt.get("b", {}).get(k, 50.0))
        draw.text((x0 + 28, ry + 8), ad, fill="#e2e8f0", font=f_lbl)
        draw.rounded_rectangle((bar_x, ry, bar_x + bar_max, ry + 20), radius=4, fill="#030712")
        draw.rounded_rectangle((bar_x, ry, bar_x + int(bar_max * va / 100.0), ry + 20), radius=4, fill="#10b981")
        draw.text((bar_x + bar_max + 15, ry), f"A: {va:.1f}", fill="#10b981", font=f_lbl)
        draw.rounded_rectangle((bar_x, ry + 28, bar_x + bar_max, ry + 48), radius=4, fill="#030712")
        draw.rounded_rectangle((bar_x, ry + 28, bar_x + int(bar_max * vb / 100.0), ry + 48), radius=4, fill="#ec4899")
        draw.text((bar_x + bar_max + 15, ry + 28), f"B: {vb:.1f}", fill="#ec4899", font=f_lbl)


def _otonom_efsane_rapor_olustur(
    video_p: Path,
    sol_model_adi: str,
    sag_model_adi: str,
    stats: Dict[str, Any],
    kayit_yolu: Path,
) -> Path:
    """Otonom analiz verileriyle 1800x2420 yüksek çözünürlüklü tam telemetri raporu çizer."""
    otonom = stats["otonom_analiz"]
    W, H = 1800, 2420
    im = Image.new("RGB", (W, H), "#030712")
    draw = ImageDraw.Draw(im)

    C_BG_CARD = "#081424"
    C_BORDER = "#142c44"
    C_CYAN = "#38bdf8"
    C_EMERALD = "#10b981"
    C_PINK = "#ec4899"
    C_AMBER = "#f59e0b"
    C_TEXT = "#ffffff"
    C_MUTED = "#94a3b8"
    C_CARD_A = "#0d201a"
    C_CARD_B = "#240d1e"

    f_title = _font_al(28, kalin=True)
    f_sub = _font_al(14, kalin=False)
    f_banner = _font_al(22, kalin=True)
    f_card_title = _font_al(20, kalin=True)
    f_metric_big = _font_al(30, kalin=True)
    f_metric_lbl = _font_al(13, kalin=False)
    f_metric_val = _font_al(14, kalin=True)
    f_small = _font_al(12, kalin=False)

    # 1. ÜST BAŞLIK ALANI
    draw.rounded_rectangle((30, 25, W - 30, 125), radius=12, fill=C_BG_CARD, outline=C_BORDER, width=1)
    draw.text((55, 38), "MODELGEN-X  |  OTONOM ÇİFT MODEL PERFORMANS & TELEMETRİ RAPORU", fill=C_CYAN, font=f_title)
    coz = otonom.get("cozunurluk", [1280, 720])
    fps = float(otonom.get("fps", 30.0))
    sure_sn = float(stats.get("toplam_sure_sn", 0.0))
    sub_text = (
        f"Video: {video_p.name}   |   Çözünürlük: {coz[0]}x{coz[1]} @ {fps:.1f} FPS   |   "
        f"İncelenen: {stats.get('islenen_frame', 0)}/{stats.get('toplam_kare', 0)} Kare   |   "
        f"Mod: OTONOM (BoT-SORT + Köprü + Ayna)   |   Eşik: %{int(stats.get('guven_esigi', 0.35) * 100)}   |   Süre: {sure_sn:.1f}s"
    )
    draw.text((55, 84), sub_text, fill=C_MUTED, font=f_sub)

    # 2. ŞAMPİYONLUK & BİLEŞİK SKOR ŞERİDİ
    bil_a = float(otonom.get("bilesik_skor_a", 0.0))
    bil_b = float(otonom.get("bilesik_skor_b", 0.0))
    skor_a = float(stats.get("skor_a", 0.0))
    skor_b = float(stats.get("skor_b", 0.0))

    if bil_a > bil_b or (abs(bil_a - bil_b) < 0.05 and skor_a > skor_b):
        kaz_txt = (
            f"»  OTONOM KAZANAN: {sol_model_adi.upper()}   |   "
            f"Bileşik Skor: {bil_a:.1f} vs {bil_b:.1f} / 100   |   Net Olay Skoru: {skor_a:+.1f} vs {skor_b:+.1f}"
        )
        kaz_col = C_EMERALD
        kaz_bg = "#06281e"
    elif bil_b > bil_a or skor_b > skor_a:
        kaz_txt = (
            f"»  OTONOM KAZANAN: {sag_model_adi.upper()}   |   "
            f"Bileşik Skor: {bil_b:.1f} vs {bil_a:.1f} / 100   |   Net Olay Skoru: {skor_b:+.1f} vs {skor_a:+.1f}"
        )
        kaz_col = C_PINK
        kaz_bg = "#2b0a20"
    else:
        kaz_txt = f"●  BERABERLİK: {sol_model_adi} ve {sag_model_adi} (Bileşik: {bil_a:.1f}/100 | Olay: {skor_a:+.1f})"
        kaz_col = C_AMBER
        kaz_bg = "#291a04"

    draw.rounded_rectangle((30, 140, W - 30, 240), radius=12, fill=kaz_bg, outline=kaz_col, width=2)
    draw.text((55, 152), kaz_txt, fill=kaz_col, font=f_banner)

    alt = otonom.get("alt_boyutlar", {})
    pill_tanim = [
        ("Olay %30", "olay_hakem"),
        ("Stabilite %20", "stabilite"),
        ("Yakalama %15", "yakalama_tutunma"),
        ("Eşik %15", "esik_dayaniklilik"),
        ("Uzak/Blur %10", "zorluk_uzak"),
        ("Hız %10", "hiz"),
    ]
    pill_w = 272
    for idx_p, (p_lbl, p_k) in enumerate(pill_tanim):
        px = 55 + idx_p * (pill_w + 14)
        va = float(alt.get("a", {}).get(p_k, 0.0))
        vb = float(alt.get("b", {}).get(p_k, 0.0))
        draw.rounded_rectangle((px, 194, px + pill_w, 228), radius=6, fill="#040b15", outline="#1e3a5f", width=1)
        draw.text((px + 10, 202), f"{p_lbl}:  ", fill=C_MUTED, font=f_small)
        _sagdan_metin_ciz(draw, px + pill_w - 10, 202, f"A:{va:.0f} | B:{vb:.0f}", C_CYAN if va == vb else (C_EMERALD if va > vb else C_PINK), f_small)

    # 3. İKİ SÜTUNLU DETAYLI MODEL KARNELERİ (13 SATIR)
    kart_w = (W - 80) // 2
    y_kart = 255
    h_kart = 630

    jitter = otonom.get("jitter", {})
    yak = otonom.get("yakalama", {})
    boy = otonom.get("boyut", {})
    blur = otonom.get("blur", {})
    hiz = otonom.get("hiz", {})
    iz = otonom.get("iz", {})
    ayna = otonom.get("ayna", {})

    def _model_kart_ciz(x_k: int, m_key: str, m_ad: str, kart_bg: str, outline_col: str, col_ana: str, satir_cizgi: str) -> None:
        draw.rounded_rectangle((x_k, y_kart, x_k + kart_w, y_kart + h_kart), radius=12, fill=kart_bg, outline=outline_col, width=2)
        etiket_taraf = "Model A" if m_key == "a" else "Model B"
        draw.text((x_k + 25, y_kart + 18), f"●  {m_ad} ({etiket_taraf})", fill=col_ana, font=f_card_title)

        bil_s = float(otonom.get(f"bilesik_skor_{m_key}", 0.0))
        olay_s = float(stats.get(f"skor_{m_key}", 0.0))
        dog_s = float(stats.get(f"dogruluk_{m_key}", 0.0))
        draw.text((x_k + 25, y_kart + 52), "Bileşik Otonom Skor:", fill=C_MUTED, font=f_metric_lbl)
        draw.text((x_k + 25, y_kart + 72), f"{bil_s:.1f} / 100", fill=col_ana, font=f_metric_big)
        _sagdan_metin_ciz(draw, x_k + kart_w - 25, y_kart + 54, f"Olay Skoru: {olay_s:+.1f} Puan", C_TEXT, f_metric_val)
        _sagdan_metin_ciz(draw, x_k + kart_w - 25, y_kart + 80, f"Hakem Doğruluğu: %{dog_s:.1f}", C_CYAN, f_metric_val)

        iz_m = iz.get(m_key, {})
        ay_m = ayna.get(m_key, {})
        hm = hiz.get(m_key, {})
        uk_m = boy.get(m_key, {}).get("kucuk", {})
        erken_t = yak.get(f"toplam_erken_{m_key}", 0)
        erken_k = yak.get(f"erken_kazanim_{m_key}", 0)
        gec_t = yak.get(f"toplam_gec_{m_key}", 0)
        gec_k = yak.get(f"gec_kazanim_{m_key}", 0)

        metrik_satirlari: List[Tuple[str, str, str]] = [
            ("Olay Ödül / Ceza Adedi:", f"+{stats.get(f'odul_{m_key}', 0)} ödül (+{stats.get(f'toplam_odul_{m_key}', 0.0):.1f}p) | -{stats.get(f'ceza_sayisi_{m_key}', 0)} ceza (-{stats.get(f'toplam_ceza_{m_key}', 0.0):.1f}p)", C_TEXT),
            ("Fazla Kutu & IoU Sapma:", f"{stats.get(f'fazla_kutu_sayisi_{m_key}', 0)} fazla (-{stats.get(f'fazla_kutu_cezasi_{m_key}', 0.0):.1f}p) | Sapma: -{stats.get(f'iou_mesafe_cezasi_{m_key}', 0.0):.1f}p (IoU %{stats.get(f'ort_iou_{m_key}', 0.0)*100:.0f})", "#fb923c"),
            ("Kaçırılan & Ort. Güven:", f"{stats.get(f'kacirma_{m_key}', 0)} kaçırma (-{stats.get(f'kacirma_cezasi_{m_key}', 0.0):.1f}p) | Ort. Conf: %{stats.get(f'ort_conf_{m_key}', 0.0)*100:.1f}", C_CYAN),
            ("BoT-SORT & Kalman İzleri:", f"{iz_m.get('toplam_iz', 0)} iz | En Uzun: {iz_m.get('en_uzun_iz', 0)}k | Seri: {stats.get(f'seri_{m_key}', 0)}k", C_TEXT),
            ("ID Switch & Kalman Sapması:", f"{jitter.get(f'id_switch_{m_key}', 0)} ID değişimi | Ort. ΔK: {jitter.get(f'kalman_sapma_px_{m_key}', 0.0):.2f} px", "#facc15"),
            ("Merkez Titreşimi (Jitter):", f"{jitter.get(f'merkez_jitter_px_{m_key}', 0.0):.2f} px (±%{jitter.get(f'merkez_jitter_oran_{m_key}', 0.0):.1f} kutu)", col_ana),
            ("Boyut Kararlılığı & Stabilite:", f"±%{jitter.get(f'boyut_jitter_oran_{m_key}', 0.0):.1f} alan | Stabilite: {jitter.get(f'stabilite_skoru_{m_key}', 0.0):.1f}/100", col_ana),
            ("İlk Yakalama (Erken Tespit):", f"+{erken_t} kare avantaj ({erken_k} bölümde önde)", "#34d399"),
            ("Son Bırakma (Kilit Tutma):", f"+{gec_t} kare avantaj ({gec_k} bölümde önde)", "#34d399"),
            ("Ayna Halüsinasyon Testi:", f"{ay_m.get('gecen', 0)} geçti / {ay_m.get('halusinasyon', 0)} kayıp (Tutarlılık: %{ay_m.get('tutarlilik_yuzde', 100.0):.0f})", C_AMBER),
            ("Uzak Küçük Hedef (<32px):", f"{uk_m.get('tespit_kare', 0)} kare tespit | Doğruluk: %{uk_m.get('dogruluk', 0.0):.0f} | Conf %{uk_m.get('ort_conf', 0.0):.0f}", C_TEXT),
            ("Motion Blur Dayanıklılığı:", f"Tutunma: %{blur.get(f'bulanik_tutunma_{m_key}', 100.0):.1f} | Blur Tespit: %{blur.get(f'bulanik_tespit_{m_key}', 0.0):.1f}", C_CYAN),
            ("Çıkarım Hızı & P95 Gecikme:", f"Ort: {hm.get('ort_ms', 0.0):.1f}ms | P95: {hm.get('p95_ms', 0.0):.1f}ms | ~{hm.get('teorik_fps', 0.0):.0f} FPS | {hm.get('takilma', 0)} takılma", C_TEXT),
        ]

        curr_y = y_kart + 132
        for lbl, val, vcol in metrik_satirlari:
            draw.line((x_k + 22, curr_y, x_k + kart_w - 22, curr_y), fill=satir_cizgi, width=1)
            draw.text((x_k + 25, curr_y + 9), lbl, fill=C_MUTED, font=f_metric_lbl)
            _sagdan_metin_ciz(draw, x_k + kart_w - 25, curr_y + 8, val, vcol, f_metric_val)
            curr_y += 37

    _model_kart_ciz(30, "a", sol_model_adi, C_CARD_A, "#059669", C_EMERALD, "#0f3427")
    _model_kart_ciz(30 + kart_w + 20, "b", sag_model_adi, C_CARD_B, "#be185d", C_PINK, "#38102d")

    # 4. 2x2 YÜKSEK ÇÖZÜNÜRLÜKLÜ MATPLOTLİB GRAFİK PANELİ
    y_graf = 900
    h_graf = 780
    pane_w, pane_h = 860, 380
    paneller = None
    try:
        paneller = _otonom_2x2_grafikler_olustur(sol_model_adi, sag_model_adi, otonom, w_pane=pane_w, h_pane=pane_h)
    except Exception:
        paneller = None

    if paneller and len(paneller) == 4:
        konumlar = [
            (30, y_graf),
            (30 + pane_w + 20, y_graf),
            (30, y_graf + pane_h + 20),
            (30 + pane_w + 20, y_graf + pane_h + 20),
        ]
        for (px, py), p_im in zip(konumlar, paneller):
            if p_im.size != (pane_w, pane_h):
                p_im = p_im.resize((pane_w, pane_h), Image.Resampling.LANCZOS)
            rgb_im = p_im.convert("RGB")
            im.paste(rgb_im, (px, py))
            draw.rounded_rectangle((px, py, px + pane_w, py + pane_h), radius=10, outline=C_BORDER, width=1)
    else:
        _yedek_grafik_ciz(draw, 30, y_graf, W - 60, h_graf, otonom, f_card_title, f_metric_lbl)

    # 5. OTONOM KARAR ŞEFFAFLIK ÖZETİ & VİDEO ZAMAN ÇİZELGESİ ŞERİDİ
    y_oz = 1695
    h_oz = 360
    draw.rounded_rectangle((30, y_oz, W - 30, y_oz + h_oz), radius=12, fill=C_BG_CARD, outline=C_BORDER, width=1)
    draw.text((55, y_oz + 16), "OTONOM KARAR ŞEFFAFLIĞI, BLOK DAĞILIMI & VİDEO ZAMAN ÇİZELGESİ", fill=C_CYAN, font=f_card_title)

    ko = otonom.get("kaynak_ozet", {})
    mutabakat = int(stats.get("mutabakat_sayisi", 0))
    yakin_g = int(stats.get("yakin_gecilen_sayisi", 0))
    islenen = max(1, int(stats.get("islenen_frame", 1)))
    mut_yuzde = (mutabakat / islenen) * 100.0

    col1 = [
        f"• Tam Mutabakat: {mutabakat} kare (%{mut_yuzde:.1f})",
        f"• Yakın / Üst Üste Geçilen: {yakin_g} kare",
        f"• Toplam Anlaşmazlık: {ko.get('toplam_blok', 0)} blok ({ko.get('toplam_ayrilik_kare', 0)} kare)",
    ]
    col2 = [
        f"» İki Uçtan Köprü Çözümü: A={ko.get('kopru_a_blok', 0)} / B={ko.get('kopru_b_blok', 0)} blok ({ko.get('kopru_kare', 0)} kare)",
        f"» Ayna Halüsinasyon Elenen: A={ko.get('ayna_hal_a_blok', 0)} / B={ko.get('ayna_hal_b_blok', 0)} blok ({ko.get('ayna_hal_kare', 0)} kare)",
        f"» Anlık Gürültü + Yörünge Otonom: {ko.get('anlik_gurultu_kare', 0) + ko.get('yorunge_ayna_kare', 0)} kare",
    ]
    col3 = [
        f"● İnsan Kritik Onayı: {ko.get('insan_blok', 0)} blok ({ko.get('insan_kare', 0)} kare)",
        f"● Belirsiz Pas Geçilen: {ko.get('pas_blok', 0)} blok ({ko.get('pas_kare', 0)} kare)",
        f"+ Haklı Dağılım: A={stats.get('hakli_a', 0)}k | B={stats.get('hakli_b', 0)}k | Hatalı={stats.get('ikisi_hatali', 0)}k",
    ]
    for i, ln in enumerate(col1):
        draw.text((55, y_oz + 54 + i * 24), ln, fill=C_TEXT, font=f_metric_lbl)
    for i, ln in enumerate(col2):
        draw.text((560, y_oz + 54 + i * 24), ln, fill=C_TEXT, font=f_metric_lbl)
    for i, ln in enumerate(col3):
        draw.text((1200, y_oz + 54 + i * 24), ln, fill=C_TEXT, font=f_metric_lbl)

    # Karar Kaynağı Dağılım Çubuğu
    bar_x = 55
    bar_y = y_oz + 138
    bar_w = W - 110
    bar_h = 26
    draw.rounded_rectangle((bar_x, bar_y, bar_x + bar_w, bar_y + bar_h), radius=6, fill="#040b15", outline=C_BORDER, width=1)
    k_kopru = ko.get("kopru_kare", 0)
    k_ayna = ko.get("ayna_hal_kare", 0) + ko.get("anlik_gurultu_kare", 0) + ko.get("yorunge_ayna_kare", 0)
    k_insan = ko.get("insan_kare", 0)
    k_pas = ko.get("pas_kare", 0)
    top_ay = max(1, k_kopru + k_ayna + k_insan + k_pas)
    parts = [
        (k_kopru, C_CYAN, f"■ Köprü Otonom ({k_kopru}k)"),
        (k_ayna, C_AMBER, f"■ Ayna & Yörünge Otonom ({k_ayna}k)"),
        (k_insan, C_EMERALD, f"■ İnsan Kritik Onay ({k_insan}k)"),
        (k_pas, "#94a3b8", f"■ Pas/Belirsiz ({k_pas}k)"),
    ]
    cx = bar_x
    for idx_pt, (val, col, leg) in enumerate(parts):
        w_p = (bar_x + bar_w - cx) if idx_pt == len(parts) - 1 else int((val / top_ay) * bar_w)
        if w_p > 0:
            draw.rectangle((cx, bar_y, cx + w_p, bar_y + bar_h), fill=col)
            cx += w_p
        draw.text((bar_x + idx_pt * 360, bar_y + 32), leg, fill=col, font=f_small)

    # Video Zaman Çizelgesi Şeridi (0 -> Son Kare)
    zaman_seridi = otonom.get("zaman_seridi") or []
    draw.text((55, y_oz + 206), "Videonun Tamamında Anlaşma & Üstünlük Zaman Çizelgesi (Kare 1  →  Son Kare):", fill=C_MUTED, font=f_metric_lbl)
    zt_y = y_oz + 232
    zt_h = 46
    draw.rounded_rectangle((bar_x, zt_y, bar_x + bar_w, zt_y + zt_h), radius=6, fill="#040b15", outline=C_BORDER, width=1)
    renk_z = {
        "mutabakat": C_EMERALD,
        "bos": "#1e293b",
        "ayrilik_a": C_CYAN,
        "ayrilik_b": C_PINK,
        "catisma": C_AMBER,
    }
    if zaman_seridi:
        n_s = len(zaman_seridi)
        dilim_w = bar_w / float(n_s)
        for i_s, durum in enumerate(zaman_seridi):
            rx1 = int(bar_x + i_s * dilim_w)
            rx2 = max(rx1 + 1, int(bar_x + (i_s + 1) * dilim_w))
            draw.rectangle((rx1, zt_y + 2, min(bar_x + bar_w, rx2), zt_y + zt_h - 2), fill=renk_z.get(durum, "#1e293b"))

    top_k = max(1, int(stats.get("islenen_frame", 1)))
    for frac in (0.0, 0.25, 0.50, 0.75, 1.0):
        tx = int(bar_x + frac * (bar_w - 50))
        draw.text((tx, zt_y + 52), f"#{int(round(frac * top_k))}", fill=C_MUTED, font=f_small)

    z_legends = [
        (C_EMERALD, "■ Mutabakat"),
        ("#64748b", "■ Boş Sahne"),
        (C_CYAN, f"■ {sol_model_adi[:14]} Tek Tespit"),
        (C_PINK, f"■ {sag_model_adi[:14]} Tek Tespit"),
        (C_AMBER, "■ Çatışma"),
    ]
    for i_zl, (zc, zt) in enumerate(z_legends):
        draw.text((55 + i_zl * 290, zt_y + 78), zt, fill=zc, font=f_small)

    # 6. OTOMATİK MÜHENDİSLİK TEŞHİSİ & KARAR ÖZETİ
    y_tes = 2070
    h_tes = 305
    draw.rounded_rectangle((30, y_tes, W - 30, y_tes + h_tes), radius=12, fill=C_BG_CARD, outline=C_BORDER, width=1)
    draw.text((55, y_tes + 16), "OTOMATİK MÜHENDİSLİK TEŞHİSİ & ÖZET BULGULAR", fill=C_CYAN, font=f_card_title)

    teshisler: List[str] = otonom.get("teshisler") or []
    cy_t = y_tes + 54
    for i_t, t_metin in enumerate(teshisler[:7]):
        sarmal = textwrap.wrap(f"{i_t + 1}. {t_metin}", width=175)
        for satir in sarmal:
            if cy_t < y_tes + h_tes - 24:
                draw.text((55, cy_t), satir, fill=C_TEXT, font=f_metric_lbl)
                cy_t += 22
        cy_t += 8

    # ALT BİLGİ / FOOTER
    draw.text((50, H - 32), f"ModelGen-X v4.1 Premium • Otonom Çift Model Karşılaştırma & Telemetri Motoru • {kayit_yolu}", fill="#475569", font=f_small)

    im.save(str(kayit_yolu), quality=96)
    return kayit_yolu


def karsilastirma_raporu_olustur(
    video_yolu: str,
    sol_model_adi: str,
    sag_model_adi: str,
    stats: Dict[str, Any],
    cikti_klasoru: str | None = None,
) -> Path:
    """Detaylı model karşılaştırma ve hakem analizini yüksek çözünürlüklü şık bir PNG olarak kaydeder."""
    video_p = Path(video_yolu)
    if cikti_klasoru and Path(cikti_klasoru).is_dir():
        hedef_dizin = Path(cikti_klasoru)
    elif video_p.parent.is_dir():
        hedef_dizin = video_p.parent
    else:
        hedef_dizin = Path.home() / "Downloads"

    hedef_dizin.mkdir(parents=True, exist_ok=True)
    tarih_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    onek = "Otonom_Rapor" if stats.get("otonom_analiz") else "Karsilastirma_Raporu"
    dosya_adi = f"{onek}_{video_p.stem}_{tarih_str}.png"
    kayit_yolu = hedef_dizin / dosya_adi

    if stats.get("otonom_analiz"):
        return _otonom_efsane_rapor_olustur(
            video_p=video_p,
            sol_model_adi=sol_model_adi,
            sag_model_adi=sag_model_adi,
            stats=stats,
            kayit_yolu=kayit_yolu,
        )

    # Manuel Mod Klasik Rapor Tuvali (1400x1040)
    W, H = 1400, 1040
    im = Image.new("RGB", (W, H), "#030712")
    draw = ImageDraw.Draw(im)

    C_BG_CARD = "#081424"
    C_BORDER = "#142c44"
    C_CYAN = "#38bdf8"
    C_EMERALD = "#10b981"
    C_PINK = "#ec4899"
    C_AMBER = "#f59e0b"
    C_TEXT = "#ffffff"
    C_MUTED = "#94a3b8"
    C_CARD_A = "#0d201a"
    C_CARD_B = "#240d1e"

    f_title = _font_al(26, kalin=True)
    f_sub = _font_al(12, kalin=False)
    f_card_title = _font_al(18, kalin=True)
    f_metric_big = _font_al(28, kalin=True)
    f_metric_lbl = _font_al(12, kalin=False)
    f_metric_val = _font_al(14, kalin=True)
    f_small = _font_al(10, kalin=False)

    # 1. ÜST BAŞLIK ALANI
    draw.rounded_rectangle((30, 25, W - 30, 115), radius=10, fill=C_BG_CARD, outline=C_BORDER, width=1)
    draw.text((50, 40), "🐺 MODELGEN-X  |  MODEL KARŞILAŞTIRMA & HAKEMLİK RAPORU", fill=C_CYAN, font=f_title)
    sub_text = (
        f"Video: {video_p.name}   |   Tarih: {datetime.now().strftime('%d.%m.%Y %H:%M')}   |   "
        f"İncelenen: {stats.get('islenen_frame', 0)}/{stats.get('toplam_kare', 0)} Kare   |   "
        f"Güven Eşiği: %{int(stats.get('guven_esigi', 0.35) * 100)}"
    )
    draw.text((50, 80), sub_text, fill=C_MUTED, font=f_sub)

    # 2. KAZANAN MODEL ROZETİ (WINNER BANNER)
    skor_a = stats.get("skor_a", 0.0)
    skor_b = stats.get("skor_b", 0.0)
    dogruluk_a = stats.get("dogruluk_a", 0.0)
    dogruluk_b = stats.get("dogruluk_b", 0.0)

    if skor_a > skor_b:
        kazanan_metin = f"👑  KAZANAN MODEL:  {sol_model_adi.upper()}  (Fark: +{skor_a - skor_b:.1f} Puan  |  Doğruluk: %{dogruluk_a:.1f})"
        kazanan_renk = C_EMERALD
        kazanan_bg = "#06281e"
    elif skor_b > skor_a:
        kazanan_metin = f"👑  KAZANAN MODEL:  {sag_model_adi.upper()}  (Fark: +{skor_b - skor_a:.1f} Puan  |  Doğruluk: %{dogruluk_b:.1f})"
        kazanan_renk = C_PINK
        kazanan_bg = "#2b0a20"
    else:
        kazanan_metin = f"🤝  BERABERLİK:  {sol_model_adi} ve {sag_model_adi} Eşit Başarı Gösterdi ({skor_a:.1f} Puan)"
        kazanan_renk = C_AMBER
        kazanan_bg = "#291a04"

    draw.rounded_rectangle((30, 130, W - 30, 190), radius=10, fill=kazanan_bg, outline=kazanan_renk, width=2)
    draw.text((50, 146), kazanan_metin, fill=kazanan_renk, font=f_card_title)

    # 3. İKİ SÜTUNLU MODEL DETAY KARTLARI
    kart_w = (W - 80) // 2
    y_kart = 205
    h_kart = 520

    odul_a_adet = stats.get("odul_a", 0)
    odul_b_adet = stats.get("odul_b", 0)
    toplam_odul_a = stats.get("toplam_odul_a", float(odul_a_adet))
    toplam_odul_b = stats.get("toplam_odul_b", float(odul_b_adet))

    # Sol Model Kartı (Model A - Yeşil)
    draw.rounded_rectangle((30, y_kart, 30 + kart_w, y_kart + h_kart), radius=12, fill=C_CARD_A, outline="#059669", width=2)
    draw.text((55, y_kart + 20), f"●  {sol_model_adi} (Model A)", fill=C_EMERALD, font=f_card_title)

    draw.text((55, y_kart + 60), "Net Hakem Skoru:", fill=C_MUTED, font=f_metric_lbl)
    draw.text((55, y_kart + 80), f"{skor_a:+.1f} Puan", fill=C_EMERALD, font=f_metric_big)

    metrikler_a = [
        ("Hakem Doğruluk Oranı:", f"%{dogruluk_a:.1f}", C_EMERALD),
        ("Doğru Karar Ödülü:", f"+{odul_a_adet} adet (+{toplam_odul_a:.1f} puan)", C_TEXT),
        ("Hatalı Karar / Ceza Sayısı:", f"-{stats.get('ceza_sayisi_a', 0)} adet", "#f87171"),
        ("Toplam Yenen Ceza:", f"-{stats.get('toplam_ceza_a', 0.0):.1f} puan", "#f87171"),
        (
            "Yanlış / Fazla Kutu Cezası:",
            f"{stats.get('fazla_kutu_sayisi_a', 0)} kutu (-{stats.get('fazla_kutu_cezasi_a', 0.0):.1f} puan)",
            "#fb923c",
        ),
        (
            "IoU & Uzaklık Sapma Cezası:",
            f"-{stats.get('iou_mesafe_cezasi_a', 0.0):.1f} puan (Ort. IoU: %{stats.get('ort_iou_a', 0.0) * 100:.0f})",
            "#facc15",
        ),
        (
            "Kaçırılan Nesneler (Missed):",
            f"{stats.get('kacirma_a', 0)} adet (-{stats.get('kacirma_cezasi_a', 0.0):.1f} puan)",
            C_MUTED,
        ),
        ("Ortalama Model Güveni (Conf):", f"%{stats.get('ort_conf_a', 0.0) * 100:.1f}", C_CYAN),
        ("Toplam Tespit Edilen Kutu:", f"{stats.get('toplam_kutu_a', 0)} kutu", C_TEXT),
        ("Tespit Sürekliliği (En Uzun Seri):", f"{stats.get('seri_a', 0)} ardışık kare", C_TEXT),
    ]

    curr_y = y_kart + 135
    for lbl, val, val_col in metrikler_a:
        draw.line((55, curr_y, 30 + kart_w - 25, curr_y), fill="#0f3427", width=1)
        draw.text((55, curr_y + 8), lbl, fill=C_MUTED, font=f_metric_lbl)
        draw.text((30 + kart_w - 260, curr_y + 6), val, fill=val_col, font=f_metric_val)
        curr_y += 36

    # Sağ Model Kartı (Model B - Pembe)
    x_b = 30 + kart_w + 20
    draw.rounded_rectangle((x_b, y_kart, x_b + kart_w, y_kart + h_kart), radius=12, fill=C_CARD_B, outline="#be185d", width=2)
    draw.text((x_b + 25, y_kart + 20), f"●  {sag_model_adi} (Model B)", fill=C_PINK, font=f_card_title)

    draw.text((x_b + 25, y_kart + 60), "Net Hakem Skoru:", fill=C_MUTED, font=f_metric_lbl)
    draw.text((x_b + 25, y_kart + 80), f"{skor_b:+.1f} Puan", fill=C_PINK, font=f_metric_big)

    metrikler_b = [
        ("Hakem Doğruluk Oranı:", f"%{dogruluk_b:.1f}", C_PINK),
        ("Doğru Karar Ödülü:", f"+{odul_b_adet} adet (+{toplam_odul_b:.1f} puan)", C_TEXT),
        ("Hatalı Karar / Ceza Sayısı:", f"-{stats.get('ceza_sayisi_b', 0)} adet", "#f87171"),
        ("Toplam Yenen Ceza:", f"-{stats.get('toplam_ceza_b', 0.0):.1f} puan", "#f87171"),
        (
            "Yanlış / Fazla Kutu Cezası:",
            f"{stats.get('fazla_kutu_sayisi_b', 0)} kutu (-{stats.get('fazla_kutu_cezasi_b', 0.0):.1f} puan)",
            "#fb923c",
        ),
        (
            "IoU & Uzaklık Sapma Cezası:",
            f"-{stats.get('iou_mesafe_cezasi_b', 0.0):.1f} puan (Ort. IoU: %{stats.get('ort_iou_b', 0.0) * 100:.0f})",
            "#facc15",
        ),
        (
            "Kaçırılan Nesneler (Missed):",
            f"{stats.get('kacirma_b', 0)} adet (-{stats.get('kacirma_cezasi_b', 0.0):.1f} puan)",
            C_MUTED,
        ),
        ("Ortalama Model Güveni (Conf):", f"%{stats.get('ort_conf_b', 0.0) * 100:.1f}", C_CYAN),
        ("Toplam Tespit Edilen Kutu:", f"{stats.get('toplam_kutu_b', 0)} kutu", C_TEXT),
        ("Tespit Sürekliliği (En Uzun Seri):", f"{stats.get('seri_b', 0)} ardışık kare", C_TEXT),
    ]

    curr_y = y_kart + 135
    for lbl, val, val_col in metrikler_b:
        draw.line((x_b + 25, curr_y, x_b + kart_w - 25, curr_y), fill="#38102d", width=1)
        draw.text((x_b + 25, curr_y + 8), lbl, fill=C_MUTED, font=f_metric_lbl)
        draw.text((x_b + kart_w - 260, curr_y + 6), val, fill=val_col, font=f_metric_val)
        curr_y += 36

    # 4. ALT ÖZET KARTI: HAKEMLİK & FİKİR AYRILIKLARI DAĞILIMI
    y_alt = 745
    h_alt = 240
    draw.rounded_rectangle((30, y_alt, W - 30, y_alt + h_alt), radius=12, fill=C_BG_CARD, outline=C_BORDER, width=1)

    draw.text((55, y_alt + 18), "⚖️  HAKEMLİK KARARLARI & FİKİR AYRILIKLARI ANALİZİ", fill=C_CYAN, font=f_card_title)

    ayrilik_sayisi = stats.get("ayrilik_sayisi", 0)
    mutabakat = stats.get("mutabakat_sayisi", 0)
    yakin_gecilen = stats.get("yakin_gecilen_sayisi", 0)
    toplam_islenen = max(1, stats.get("islenen_frame", 1))
    mutabakat_orani = (mutabakat / toplam_islenen) * 100

    sayi_a_hakli = stats.get("hakli_a", 0)
    sayi_b_hakli = stats.get("hakli_b", 0)
    sayi_ikisi_hatali = stats.get("ikisi_hatali", 0)
    sayi_ikisi_dogru = stats.get("ikisi_dogru", 0)

    ozet_col1 = [
        f"• Tam Mutabakat (Anlaşma):  {mutabakat} kare (%{mutabakat_orani:.1f})",
        f"• Yakın/Üst Üste Geçilen:  {yakin_gecilen} kare",
        f"• İncelenen Fikir Ayrılığı:  {ayrilik_sayisi} kare",
    ]
    for i, line in enumerate(ozet_col1):
        draw.text((55, y_alt + 56 + i * 26), line, fill=C_TEXT, font=f_metric_lbl)

    ozet_col2 = [
        f"✓ Model A Haklı Bulunan:  {sayi_a_hakli} kare",
        f"✓ Model B Haklı Bulunan:  {sayi_b_hakli} kare",
    ]
    for i, line in enumerate(ozet_col2):
        draw.text((460, y_alt + 56 + i * 26), line, fill=C_TEXT, font=f_metric_lbl)

    ozet_col3 = [
        f"✕ Boşluk / Yanlış Alarm Kararı:  {sayi_ikisi_hatali} kare",
        f"★ İkisi de Doğru Kabul Edilen:  {sayi_ikisi_dogru} kare (Çift Ödül)",
    ]
    for i, line in enumerate(ozet_col3):
        draw.text((870, y_alt + 56 + i * 26), line, fill=C_TEXT, font=f_metric_lbl)

    bar_y = y_alt + 150
    bar_w = W - 110
    bar_h = 24
    draw.rounded_rectangle((55, bar_y, 55 + bar_w, bar_y + bar_h), radius=6, fill="#040b15", outline=C_BORDER, width=1)

    toplam_karar = max(1, sayi_a_hakli + sayi_b_hakli + sayi_ikisi_hatali + sayi_ikisi_dogru)
    w_a = int((sayi_a_hakli / toplam_karar) * bar_w)
    w_b = int((sayi_b_hakli / toplam_karar) * bar_w)
    w_h = int((sayi_ikisi_hatali / toplam_karar) * bar_w)
    w_d = bar_w - (w_a + w_b + w_h)

    curr_x = 55
    if w_a > 0:
        draw.rectangle((curr_x, bar_y, curr_x + w_a, bar_y + bar_h), fill=C_EMERALD)
        curr_x += w_a
    if w_b > 0:
        draw.rectangle((curr_x, bar_y, curr_x + w_b, bar_y + bar_h), fill=C_PINK)
        curr_x += w_b
    if w_h > 0:
        draw.rectangle((curr_x, bar_y, curr_x + w_h, bar_y + bar_h), fill="#ef4444")
        curr_x += w_h
    if w_d > 0:
        draw.rectangle((curr_x, bar_y, curr_x + w_d, bar_y + bar_h), fill=C_AMBER)

    draw.text((55, bar_y + 32), f"■ Model A Haklı (%{sayi_a_hakli/toplam_karar*100:.0f})", fill=C_EMERALD, font=f_small)
    draw.text((260, bar_y + 32), f"■ Model B Haklı (%{sayi_b_hakli/toplam_karar*100:.0f})", fill=C_PINK, font=f_small)
    draw.text((470, bar_y + 32), f"■ İkisi de Hatalı (%{sayi_ikisi_hatali/toplam_karar*100:.0f})", fill="#ef4444", font=f_small)
    draw.text((680, bar_y + 32), f"■ İkisi Doğru (%{sayi_ikisi_dogru/toplam_karar*100:.0f})", fill=C_AMBER, font=f_small)

    draw.text((50, H - 35), f"ModelGen-X v4.1 Premium • Otonom Hakemli Video Karşılaştırma • Rapor: {kayit_yolu}", fill="#475569", font=f_small)

    im.save(str(kayit_yolu), quality=95)
    return kayit_yolu
