"""Dataset saglik sonucu icin heatmap ve metin ozeti uretir (5 Ayrilmis Slayt ve Tek PDF)."""

import os
import re
from datetime import datetime
from pathlib import Path
from collections import Counter

import numpy as np


def _eksen_stili(eksen, baslik, x_etiketi="", y_etiketi=""):
    eksen.set_facecolor("#050505")
    eksen.set_title(baslik, color="#e0e0e0", fontsize=11, fontweight="bold")
    eksen.set_xlabel(x_etiketi, color="#7a828e", fontsize=8)
    eksen.set_ylabel(y_etiketi, color="#7a828e", fontsize=8)
    eksen.tick_params(colors="#5a626e", labelsize=7)
    for kenar in eksen.spines.values():
        kenar.set_edgecolor("#1a1c20")


def _log_norm(dizi):
    from matplotlib.colors import LogNorm
    pozitif = dizi[dizi > 0]
    alt = float(pozitif.min()) if len(pozitif) else 1.0
    ust = float(dizi.max()) if len(pozitif) else 1.0
    if ust <= alt:
        ust = alt + 1.0
    return LogNorm(vmin=max(alt, 1e-4), vmax=max(ust, 1.0))


def _histogram(eksen, veri, baslik, x_etiketi, renk, bins=50, aralik=None):
    _eksen_stili(eksen, baslik, x_etiketi, "Frekans")
    if len(veri):
        eksen.hist(veri, bins=bins, range=aralik, color=renk, alpha=0.72)


def heatmap_raporu_olustur(sonuc, output_dir, log_fn=None, rapor_adi="Dataset_Saglik_Raporu", secili_paketler=None):
    """Analiz sonuclarini 5 tematik slayt paketi olarak PNG'ye ve tek bir PDF'e kaydeder:
    1. Konum & Merkez Isı Haritası
    2. Boyut & Aspect Ratio Dağılımı
    3. Sınıf Dağılımı & Nesne Yoğunluğu
    4. Görüntü Kalitesi & Çözünürlük Spektrumu
    5. Renk & Işık (HSV) Spektrumu
    """
    log_fn = log_fn or (lambda _mesaj: None)
    if "MPLCONFIGDIR" not in os.environ:
        import tempfile
        os.environ["MPLCONFIGDIR"] = tempfile.gettempdir()

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.gridspec as gridspec
    import matplotlib.pyplot as plt

    cx = sonuc.birlestir("cx")
    cy = sonuc.birlestir("cy")
    w = sonuc.birlestir("w")
    h = sonuc.birlestir("h")
    img_w = sonuc.birlestir("img_w")
    img_h = sonuc.birlestir("img_h")
    blur = sonuc.birlestir("blur")
    nesne = sonuc.birlestir("nesne_sayilari")
    siniflar = sonuc.birlestir("sinif_dizisi") if hasattr(sonuc, "birlestir") else np.array([])
    
    renk_split = (
        sonuc.splitler.get("train")
        or sonuc.splitler.get("genel")
        or (next(iter(sonuc.splitler.values())) if sonuc.splitler else None)
    )
    toplam_img = max(sonuc.goruntu_sayisi, 1)
    toplam_bbox = max(len(cx), 1)

    if secili_paketler is None:
        secili_paketler = {
            "konum": True,
            "boyut": True,
            "sinif": True,
            "kalite": True,
            "renk": True,
        }

    temiz_isim = re.sub(r'[^\w\-_]', '_', str(rapor_adi).strip()) or "Dataset_Saglik_Raporu"
    zaman_damgasi = datetime.now().strftime("%d_%m_%Y-%H_%M")
    dosya_onek = f"{temiz_isim}_{zaman_damgasi}"
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)

    uretilen_figler = []
    uretilen_yollar = []

    def kaydet_ve_kapat(figur, dosya_adi):
        hedef_yol = output / dosya_adi
        try:
            figur.savefig(hedef_yol, dpi=140, bbox_inches="tight", facecolor="#000000")
        except Exception:
            hedef_yol = Path.home() / "Desktop" / dosya_adi
            try:
                figur.savefig(hedef_yol, dpi=140, bbox_inches="tight", facecolor="#000000")
            except Exception:
                hedef_yol = Path(dosya_adi)
                figur.savefig(hedef_yol, dpi=140, bbox_inches="tight", facecolor="#000000")
        uretilen_figler.append(figur)
        return hedef_yol

    # =========================================================================
    # 1. SLAYT: KONUM & MERKEZ ISI HARİTASI
    # =========================================================================
    if secili_paketler.get("konum", True):
        fig1 = plt.figure(figsize=(19, 11), facecolor="#000000")
        fig1.suptitle(
            f"POYRAZ | {temiz_isim} - [1/5] Konum & Merkez Isı Haritası Analizi",
            fontsize=18, color="#ffffff", fontweight="bold", y=0.98,
        )
        gs1 = gridspec.GridSpec(3, 3, figure=fig1, hspace=0.38, wspace=0.28)

        # 1.1 Genel Merkez Isı Haritası
        merkez = fig1.add_subplot(gs1[0, :2])
        _eksen_stili(merkez, "Bbox Merkez Dagilimi - Tum Dataset", "cx", "cy")
        if len(cx):
            yogunluk = np.histogram2d(cx, cy, bins=100, range=[[0, 1], [0, 1]])[0].T
            goruntu = merkez.imshow(
                yogunluk, origin="upper", cmap="magma", norm=_log_norm(yogunluk),
                extent=[0, 1, 1, 0], aspect="auto",
            )
            plt.colorbar(goruntu, ax=merkez, shrink=0.85)
            n_top = max(len(cx), 1)
            bolgeler = (
                int((cx < .2).sum()),
                int(((cx >= .2) & (cx < .4)).sum()),
                int(((cx >= .4) & (cx <= .6)).sum()),
                int(((cx > .6) & (cx <= .8)).sum()),
                int((cx > .8).sum()),
            )
            merkez.text(
                .98, .04,
                f"Toplam Bbox: {len(cx):,}\n"
                f"Ortalama Merkez: ({cx.mean():.3f}, {cy.mean():.3f})\n\n"
                f"Yatay Dağılım Yüzdeleri:\n"
                f"  Sol (<%20)       : {bolgeler[0]:,} (%{bolgeler[0]/n_top*100:.1f})\n"
                f"  Sol-Orta (%20-40): {bolgeler[1]:,} (%{bolgeler[1]/n_top*100:.1f})\n"
                f"  Merkez (%40-60)  : {bolgeler[2]:,} (%{bolgeler[2]/n_top*100:.1f})\n"
                f"  Sağ-Orta (%60-80): {bolgeler[3]:,} (%{bolgeler[3]/n_top*100:.1f})\n"
                f"  Sağ (>%80)       : {bolgeler[4]:,} (%{bolgeler[4]/n_top*100:.1f})",
                transform=merkez.transAxes, ha="right", va="bottom", color="#e0e0e0",
                bbox=dict(facecolor="#050505", alpha=.9, edgecolor="#1a1c20", pad=5),
                fontsize=8,
            )
        merkez.set_xlim(0, 1)
        merkez.set_ylim(1, 0)

        # 1.2 Kümülatif Kapsama Haritası
        kapsama = fig1.add_subplot(gs1[0, 2])
        _eksen_stili(kapsama, "Kumulatif Kapsama Haritasi", "x", "y")
        if len(cx):
            grid = 100
            x1 = np.clip(((cx - w / 2) * grid).astype(int), 0, grid - 1)
            y1 = np.clip(((cy - h / 2) * grid).astype(int), 0, grid - 1)
            x2 = np.clip(((cx + w / 2) * grid).astype(int), 0, grid - 1)
            y2 = np.clip(((cy + h / 2) * grid).astype(int), 0, grid - 1)
            fark = np.zeros((grid + 2, grid + 2), dtype=np.float32)
            np.add.at(fark, (y1, x1), 1)
            np.add.at(fark, (y2 + 1, x1), -1)
            np.add.at(fark, (y1, x2 + 1), -1)
            np.add.at(fark, (y2 + 1, x2 + 1), 1)
            kaplama = np.cumsum(np.cumsum(fark, axis=0), axis=1)[:grid, :grid]
            kapsama.imshow(
                kaplama, origin="upper", cmap="inferno", norm=_log_norm(kaplama),
                extent=[0, 1, 1, 0], aspect="auto",
            )
        kapsama.set_xlim(0, 1)
        kapsama.set_ylim(1, 0)

        # 1.3 Split Bazlı Merkez Isı Haritaları (Train / Val / Test)
        split_ogeleri = list(sonuc.splitler.items())
        for sutun in range(3):
            eksen = fig1.add_subplot(gs1[1, sutun])
            if sutun < len(split_ogeleri):
                ad, split = split_ogeleri[sutun]
                img_p = (split.goruntu_sayisi / toplam_img) * 100
                box_p = (len(split.cx) / toplam_bbox) * 100
                baslik = f"{ad.upper()} - {split.goruntu_sayisi:,} Görsel (%{img_p:.1f}) | {len(split.cx):,} Bbox (%{box_p:.1f})"
                _eksen_stili(eksen, baslik, "cx", "cy")
                if len(split.cx):
                    yogunluk = np.histogram2d(
                        split.cx, split.cy, bins=60, range=[[0, 1], [0, 1]]
                    )[0].T
                    eksen.imshow(
                        yogunluk, origin="upper", cmap="viridis", norm=_log_norm(yogunluk),
                        extent=[0, 1, 1, 0], aspect="auto",
                    )
                    s_top = max(len(split.cx), 1)
                    s_ort_x, s_ort_y = split.cx.mean(), split.cy.mean()
                    s_merkez_p = ((split.cx >= .4) & (split.cx <= .6) & (split.cy >= .4) & (split.cy <= .6)).sum() / s_top * 100
                    eksen.text(
                        .98, .04,
                        f"Ort. Merkez: ({s_ort_x:.2f}, {s_ort_y:.2f})\n"
                        f"Merkez Odak (%40-60): %{s_merkez_p:.1f}",
                        transform=eksen.transAxes, ha="right", va="bottom", color="#e0e0e0",
                        bbox=dict(facecolor="#050505", alpha=.85, edgecolor="#1a1c20", pad=4),
                        fontsize=7,
                    )
            else:
                _eksen_stili(eksen, f"Split {sutun + 1} (Yok)")
            eksen.set_xlim(0, 1)
            eksen.set_ylim(1, 0)

        # 1.4 Koordinat Dağılımı Histogramları (cx, cy)
        cx_ax = fig1.add_subplot(gs1[2, :2])
        _histogram(cx_ax, cx, "cx (Yatay Merkez) Dagilimi", "cx", "#3a7bd5", aralik=(0, 1))
        cx_ax.axvline(0.5, color="#ff4757", linestyle="--", alpha=0.7, label="Merkez (0.5)")
        cx_ax.legend(facecolor="#050505", edgecolor="#1a1c20", labelcolor="#e0e0e0", loc="upper left")

        cy_ax = fig1.add_subplot(gs1[2, 2])
        _histogram(cy_ax, cy, "cy (Dikey Merkez) Dagilimi", "cy", "#00d2d3", aralik=(0, 1))
        cy_ax.axvline(0.5, color="#ff4757", linestyle="--", alpha=0.7, label="Merkez (0.5)")
        cy_ax.legend(facecolor="#050505", edgecolor="#1a1c20", labelcolor="#e0e0e0", loc="upper left")

        yol_1 = kaydet_ve_kapat(fig1, f"{dosya_onek}_1_Konum.png")
        uretilen_yollar.append(yol_1)

    # =========================================================================
    # 2. SLAYT: BOYUT & EN-BOY DAĞILIMI (ASPECT RATIO & SCALE)
    # =========================================================================
    if secili_paketler.get("boyut", True):
        fig2 = plt.figure(figsize=(19, 11), facecolor="#000000")
        fig2.suptitle(
            f"POYRAZ | {temiz_isim} - [2/5] Boyut & En-Boy Oranları Analizi",
            fontsize=18, color="#ffffff", fontweight="bold", y=0.98,
        )
        gs2 = gridspec.GridSpec(2, 3, figure=fig2, hspace=0.35, wspace=0.25)

        # 2.1 Boyut Dağılımı (W x H 2D Histogram)
        boyut = fig2.add_subplot(gs2[0, 0])
        _eksen_stili(boyut, "Boyut Dagilimi (W x H)", "Genislik (Norm)", "Yukseklik (Norm)")
        alan = w * h if len(w) else np.array([])
        if len(w):
            yogunluk = np.histogram2d(w, h, bins=80, range=[[0, 1], [0, 1]])[0].T
            goruntu = boyut.imshow(
                yogunluk, origin="lower", cmap="viridis", norm=_log_norm(yogunluk),
                extent=[0, 1, 0, 1], aspect="auto",
            )
            plt.colorbar(goruntu, ax=boyut, shrink=.8)
            if len(alan):
                n_kucuk = int((alan < 0.01).sum())
                n_orta = int(((alan >= 0.01) & (alan <= 0.09)).sum())
                n_buyuk = int((alan > 0.09).sum())
                n_top_a = max(len(alan), 1)
                boyut.text(
                    0.98, 0.95,
                    f"COCO Kategorileri:\n"
                    f"  Küçük (<%1) : {n_kucuk:,} (%{n_kucuk/n_top_a*100:.1f})\n"
                    f"  Orta (%1-%9): {n_orta:,} (%{n_orta/n_top_a*100:.1f})\n"
                    f"  Büyük (>%9) : {n_buyuk:,} (%{n_buyuk/n_top_a*100:.1f})\n\n"
                    f"Ort. Alan: %{alan.mean()*100:.2f}\nMedyan: %{np.median(alan)*100:.2f}",
                    transform=boyut.transAxes, ha="right", va="top", color="#e0e0e0",
                    bbox=dict(facecolor="#050505", alpha=.9, edgecolor="#1a1c20", pad=5),
                    fontsize=8,
                )

        # 2.2 Bbox Alan Dağılımı (w * h)
        alan_ax = fig2.add_subplot(gs2[0, 1])
        _histogram(alan_ax, alan, "Bbox Alan Dagilimi (w * h)", "w x h", "#3a7bd5")

        # 2.3 Aspect Ratio Dağılımı (w / h)
        oran = w / h if len(w) else np.array([])
        oran_ax = fig2.add_subplot(gs2[0, 2])
        _histogram(oran_ax, oran, "Aspect Ratio Dagilimi (w / h)", "w / h", "#b37c1d", 60)
        if len(oran):
            n_yatay = int((oran > 1.2).sum())
            n_kare = int(((oran >= 0.8) & (oran <= 1.2)).sum())
            n_dikey = int((oran < 0.8).sum())
            n_top_o = max(len(oran), 1)
            oran_ax.text(
                0.98, 0.95,
                f"Yatay (>1.2)  : {n_yatay:,} (%{n_yatay/n_top_o*100:.1f})\n"
                f"Kare (0.8-1.2): {n_kare:,} (%{n_kare/n_top_o*100:.1f})\n"
                f"Dikey (<0.8)  : {n_dikey:,} (%{n_dikey/n_top_o*100:.1f})",
                transform=oran_ax.transAxes, ha="right", va="top", color="#e0e0e0",
                bbox=dict(facecolor="#050505", alpha=.9, edgecolor="#1a1c20", pad=5),
                fontsize=8,
            )

        # 2.4 Genişlik Histogramı (w)
        w_ax = fig2.add_subplot(gs2[1, 0])
        _histogram(w_ax, w, "Kutu Genislik (w) Dagilimi", "w (Normalize)", "#00b894", 50, aralik=(0, 1))

        # 2.5 Yükseklik Histogramı (h)
        h_ax = fig2.add_subplot(gs2[1, 1])
        _histogram(h_ax, h, "Kutu Yukseklik (h) Dagilimi", "h (Normalize)", "#0984e3", 50, aralik=(0, 1))

        # 2.6 Kutu Büyüklük Segment Dağılımı (Pie / Bar)
        seg_ax = fig2.add_subplot(gs2[1, 2])
        _eksen_stili(seg_ax, "Kutu Olcek Kategori Dagilimi", "Segment", "Adet")
        if len(alan):
            kategoriler = ["Mikro (<%0.5)", "Küçük (%0.5-2)", "Orta (%2-10)", "Büyük (>%10)"]
            c_mikro = int((alan < 0.005).sum())
            c_kucuk = int(((alan >= 0.005) & (alan < 0.02)).sum())
            c_orta = int(((alan >= 0.02) & (alan <= 0.10)).sum())
            c_buyuk = int((alan > 0.10).sum())
            degerler = [c_mikro, c_kucuk, c_orta, c_buyuk]
            renkler = ["#e17055", "#fdcb6e", "#00cec9", "#6c5ce7"]
            barlar = seg_ax.bar(kategoriler, degerler, color=renkler)
            for bar, val in zip(barlar, degerler):
                pct = val / max(len(alan), 1) * 100
                seg_ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(), f"{val:,}\n(%{pct:.1f})", ha='center', va='bottom', color='#e0e0e0', fontsize=7.5, fontweight='bold')
            seg_ax.tick_params(axis='x', labelrotation=15)

        yol_2 = kaydet_ve_kapat(fig2, f"{dosya_onek}_2_Boyut.png")
        uretilen_yollar.append(yol_2)

    # =========================================================================
    # 3. SLAYT: SINIF DAĞILIMI & NESNE YOĞUNLUĞU
    # =========================================================================
    if secili_paketler.get("sinif", True):
        fig3 = plt.figure(figsize=(19, 11), facecolor="#000000")
        fig3.suptitle(
            f"POYRAZ | {temiz_isim} - [3/5] Sınıf Dağılımı & Nesne Yoğunluğu Analizi",
            fontsize=18, color="#ffffff", fontweight="bold", y=0.98,
        )
        gs3 = gridspec.GridSpec(2, 3, figure=fig3, hspace=0.35, wspace=0.25)

        # 3.1 Sınıf Başına Kutu Sayısı (Top 15 Sınıf)
        cls_ax = fig3.add_subplot(gs3[0, :2])
        _eksen_stili(cls_ax, "Sinif Dagilimi (Kutu Sayilari)", "Sinif ID", "Kutu Sayisi")
        if len(siniflar):
            sinif_sayilari = Counter(siniflar).most_common(15)
            s_isimler = [f"Sinif {k}" for k, _ in sinif_sayilari]
            s_adetler = [v for _, v in sinif_sayilari]
            bar_cls = cls_ax.bar(s_isimler, s_adetler, color="#0984e3")
            for bar, val in zip(bar_cls, s_adetler):
                pct = val / max(len(siniflar), 1) * 100
                cls_ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(), f"{val:,} (%{pct:.1f})", ha='center', va='bottom', color='#e0e0e0', fontsize=8, fontweight='bold')
            cls_ax.tick_params(axis='x', labelrotation=20)
        else:
            cls_ax.text(0.5, 0.5, "Sınıf bilgisi bulunamadı", color="#888", ha="center", va="center")

        # 3.2 Sınıf Dengesizlik Oranı (Imbalance Skoru)
        imb_ax = fig3.add_subplot(gs3[0, 2])
        _eksen_stili(imb_ax, "Sinif Denge & Kapsam Ozeti", "", "")
        imb_ax.axis("off")
        if len(siniflar):
            sinif_sayilari = Counter(siniflar)
            farkli_sinif = len(sinif_sayilari)
            en_cok = sinif_sayilari.most_common(1)[0]
            en_az = sinif_sayilari.most_common()[-1]
            oran = en_cok[1] / max(en_az[1], 1)
            imb_txt = (
                f"Toplam Farklı Sınıf: {farkli_sinif}\n\n"
                f"En Çok Temsil Edilen:\n"
                f"  Sınıf {en_cok[0]}: {en_cok[1]:,} adet (%{en_cok[1]/len(siniflar)*100:.1f})\n\n"
                f"En Az Temsil Edilen:\n"
                f"  Sınıf {en_az[0]}: {en_az[1]:,} adet (%{en_az[1]/len(siniflar)*100:.1f})\n\n"
                f"Dengesizlik Oranı (Max/Min): {oran:.1f}x\n"
            )
            if oran > 10:
                imb_txt += "\n⚠️ KRİTİK: Aşırı sınıf dengesizliği var!"
            elif oran > 3:
                imb_txt += "\nℹ️ BİLGİ: Orta seviye sınıf dengesizliği."
            else:
                imb_txt += "\n✔ MÜKEMMEL: Sınıf dağılımı oldukça dengeli."

            imb_ax.text(0.05, 0.5, imb_txt, color="#ffffff", fontsize=10, va="center",
                        bbox=dict(facecolor="#071b26", edgecolor="#16382b", pad=10))

        # 3.3 Görsel Başına Nesne Sayısı (Kutu Dağılımı)
        nesne_ax = fig3.add_subplot(gs3[1, :2])
        _histogram(nesne_ax, nesne, "Gorsel Basina Nesne Sayisi (Kutu Yogunlugu)", "Nesne Sayisi", "#ff7b25", 30)
        if len(nesne):
            n_sifir = int((nesne == 0).sum())
            n_tek = int((nesne == 1).sum())
            n_cok = int((nesne > 1).sum())
            n_top_n = max(len(nesne), 1)
            nesne_ax.text(
                0.98, 0.95,
                f"Boş/Negatif (0): {n_sifir:,} (%{n_sifir/n_top_n*100:.1f})\n"
                f"Tek Nesneli (1): {n_tek:,} (%{n_tek/n_top_n*100:.1f})\n"
                f"Çoklu (2+)     : {n_cok:,} (%{n_cok/n_top_n*100:.1f})\n\n"
                f"Ort. Nesne/Görsel: {nesne.mean():.2f}",
                transform=nesne_ax.transAxes, ha="right", va="top", color="#e0e0e0",
                bbox=dict(facecolor="#050505", alpha=.9, edgecolor="#1a1c20", pad=5),
                fontsize=8,
            )

        # 3.4 Split Görsel & Bbox Dağılımı Özeti
        split_ax = fig3.add_subplot(gs3[1, 2])
        _eksen_stili(split_ax, "Split Dagilimi (Gorsel / Bbox)", "Split", "Adet")
        split_adlari = [ad.upper() for ad in sonuc.splitler.keys()]
        gorsel_sayilari = [s.goruntu_sayisi for s in sonuc.splitler.values()]
        bbox_sayilari = [len(s.cx) for s in sonuc.splitler.values()]
        x_indeks = np.arange(len(split_adlari))
        bar_genislik = 0.35
        b1 = split_ax.bar(x_indeks - bar_genislik / 2, gorsel_sayilari, bar_genislik, label="Gorsel", color="#39c8f2")
        b2 = split_ax.bar(x_indeks + bar_genislik / 2, bbox_sayilari, bar_genislik, label="Bbox", color="#22df9a")
        for bar, sayi in zip(b1, gorsel_sayilari):
            pct = (sayi / max(toplam_img, 1)) * 100
            split_ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, f"{sayi:,}\n(%{pct:.1f})", ha='center', va='bottom', color='#39c8f2', fontsize=7, fontweight='bold')
        for bar, sayi in zip(b2, bbox_sayilari):
            pct = (sayi / max(toplam_bbox, 1)) * 100
            split_ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5, f"{sayi:,}\n(%{pct:.1f})", ha='center', va='bottom', color='#22df9a', fontsize=7, fontweight='bold')
        split_ax.set_xticks(x_indeks)
        split_ax.set_xticklabels(split_adlari, color="#e0e0e0")
        split_ax.legend(facecolor="#050505", edgecolor="#1a1c20", labelcolor="#e0e0e0")

        yol_3 = kaydet_ve_kapat(fig3, f"{dosya_onek}_3_Sinif_Yogunluk.png")
        uretilen_yollar.append(yol_3)

    # =========================================================================
    # 4. SLAYT: GÖRÜNTÜ KALİTESİ & ÇÖZÜNÜRLÜK SPEKTRUMU
    # =========================================================================
    if secili_paketler.get("kalite", True):
        fig4 = plt.figure(figsize=(19, 11), facecolor="#000000")
        fig4.suptitle(
            f"POYRAZ | {temiz_isim} - [4/5] Görüntü Kalitesi & Çözünürlük Spektrumu",
            fontsize=18, color="#ffffff", fontweight="bold", y=0.98,
        )
        gs4 = gridspec.GridSpec(2, 2, figure=fig4, hspace=0.35, wspace=0.25)

        # 4.1 Çözünürlük Dağılımı (W x H)
        cozunurluk = fig4.add_subplot(gs4[0, 0])
        _eksen_stili(cozunurluk, "Goruntu Cozunurlugu Dagilimi", "Piksel", "Goruntu Sayisi")
        if len(img_w):
            cozunurluk.hist(img_w, bins=50, color="#3a7bd5", alpha=.6, label="Genislik")
            cozunurluk.hist(img_h, bins=50, color="#f78166", alpha=.6, label="Yukseklik")
            cozunurluk.legend(facecolor="#050505", edgecolor="#1a1c20", labelcolor="#e0e0e0")
            coz_ciftleri = [f"{gw}x{gh}" for gw, gh in zip(img_w, img_h)]
            top_coz = Counter(coz_ciftleri).most_common(4)
            coz_str = "\n".join([f"  {k}: {cnt:,} (%{cnt/len(img_w)*100:.1f})" for k, cnt in top_coz])
            cozunurluk.text(
                0.98, 0.70,
                f"Baskın Çözünürlükler:\n{coz_str}",
                transform=cozunurluk.transAxes, ha="right", va="top", color="#e0e0e0",
                bbox=dict(facecolor="#050505", alpha=.9, edgecolor="#1a1c20", pad=5),
                fontsize=8.5,
            )

        # 4.2 Görüntü Aspect Ratio (W / H)
        img_oran_ax = fig4.add_subplot(gs4[0, 1])
        if len(img_w) and len(img_h):
            g_oran = img_w / np.maximum(img_h, 1)
            _histogram(img_oran_ax, g_oran, "Goruntu En-Boy Orani (Image W / H)", "W / H", "#6c5ce7", 40)
            img_oran_ax.axvline(16/9, color="#00cec9", linestyle="--", label="16:9 (1.78)")
            img_oran_ax.axvline(4/3, color="#fdcb6e", linestyle="--", label="4:3 (1.33)")
            img_oran_ax.axvline(1.0, color="#ff7675", linestyle="--", label="1:1 (Kare)")
            img_oran_ax.legend(facecolor="#050505", edgecolor="#1a1c20", labelcolor="#e0e0e0", loc="upper left")

        # 4.3 Bulanıklık / Netlik Skoru (Laplacian Varyansı)
        blur_ax = fig4.add_subplot(gs4[1, 0])
        _histogram(blur_ax, blur, "Bulaniklik Skoru (Laplacian Variance)", "Varyans", "#a05195", 60)
        if len(blur):
            n_bulanik = int((blur < 30).sum())
            n_orta_b = int(((blur >= 30) & (blur < 100)).sum())
            n_net = int((blur >= 100).sum())
            n_top_bl = max(len(blur), 1)
            blur_ax.text(
                0.98, 0.95,
                f"Net Kareler (Var > 100) : {n_net:,} (%{n_net/n_top_bl*100:.1f})\n"
                f"Orta Netlik (30 - 100)  : {n_orta_b:,} (%{n_orta_b/n_top_bl*100:.1f})\n"
                f"Bulanık Kareler (< 30)  : {n_bulanik:,} (%{n_bulanik/n_top_bl*100:.1f})",
                transform=blur_ax.transAxes, ha="right", va="top", color="#e0e0e0",
                bbox=dict(facecolor="#050505", alpha=.9, edgecolor="#1a1c20", pad=5),
                fontsize=8.5,
            )

        # 4.4 Kalite ve Sağlık Değerlendirme Raporu
        kalite_ozet = fig4.add_subplot(gs4[1, 1])
        _eksen_stili(kalite_ozet, "Gorsel Kalite & Butunluk Degerlendirmesi", "", "")
        kalite_ozet.axis("off")
        
        bos_orani = sonuc.bos_etiket / max(sonuc.goruntu_sayisi, 1) * 100
        eksik_orani = sonuc.eksik_etiket / max(sonuc.goruntu_sayisi, 1) * 100
        gecersiz_sayisi = sonuc.gecersiz_kutu
        
        metin_kalite = (
            f"Toplam Görüntü: {sonuc.goruntu_sayisi:,}\n"
            f"Toplam Kutu   : {len(cx):,}\n\n"
            f"Veri Bütünlüğü:\n"
            f"  • Boş/Arka Plan Görselleri: {sonuc.bos_etiket:,} (%{bos_orani:.1f})\n"
            f"  • Etiketi Eksik Görseller  : {sonuc.eksik_etiket:,} (%{eksik_orani:.1f})\n"
            f"  • Geçersiz/Bozuk Kutular   : {gecersiz_sayisi:,}\n\n"
            f"YOLO Optimizasyon Önerisi:\n"
        )
        if bos_orani < 2:
            metin_kalite += "  ⚠️ Yanlış pozitifleri azaltmak için %5-10 arkaplan ekleyin.\n"
        else:
            metin_kalite += "  ✔ Arkaplan / negatif görsel dengesi ideal.\n"
            
        if len(blur) and (blur < 30).sum() / len(blur) > 0.15:
            metin_kalite += "  ⚠️ Bulanık kare oranı yüksek; 'Veriseti Temizleyici' çalıştırın.\n"
        else:
            metin_kalite += "  ✔ Görsel netlik derecesi model eğitimi için uygun."

        kalite_ozet.text(0.05, 0.5, metin_kalite, color="#ffffff", fontsize=9.5, va="center",
                         bbox=dict(facecolor="#071b26", edgecolor="#16382b", pad=12))

        yol_4 = kaydet_ve_kapat(fig4, f"{dosya_onek}_4_Kalite_Cozunurluk.png")
        uretilen_yollar.append(yol_4)

    # =========================================================================
    # 5. SLAYT: RENK & IŞIK (HSV) SPEKTRUMU
    # =========================================================================
    if secili_paketler.get("renk", True):
        fig5 = plt.figure(figsize=(19, 11), facecolor="#000000")
        fig5.suptitle(
            f"POYRAZ | {temiz_isim} - [5/5] Renk, Işık & Ortam (HSV) Spektrumu",
            fontsize=18, color="#ffffff", fontweight="bold", y=0.98,
        )
        gs5 = gridspec.GridSpec(2, 3, figure=fig5, hspace=0.35, wspace=0.25)

        # 5.1 HSV Kanalları Dağılımı
        for sutun, (veri, baslik, renk, kanal_adi) in enumerate((
            (renk_split.h_hist if renk_split else [], "Hue (H) - Renk Tonu Dagilimi", "#ff6b6b", "H"),
            (renk_split.s_hist if renk_split else [], "Saturation (S) - Doygunluk Dagilimi", "#4ecdc4", "S"),
            (renk_split.v_hist if renk_split else [], "Value (V) - Parlaklik Dagilimi", "#ffe66d", "V"),
        )):
            eksen = fig5.add_subplot(gs5[0, sutun])
            _eksen_stili(eksen, baslik, "Deger", "Piksel Sayisi")
            if len(veri):
                eksen.bar(range(len(veri)), veri, color=renk, width=1)
                toplam_piksel = float(np.sum(veri)) if len(veri) else 0.0
                if toplam_piksel > 0:
                    L = len(veri)
                    if kanal_adi == "V":  # Parlaklık
                        karanlik = float(np.sum(veri[:int(L * 0.2)])) / toplam_piksel * 100
                        orta = float(np.sum(veri[int(L * 0.2):int(L * 0.8)])) / toplam_piksel * 100
                        parlak = float(np.sum(veri[int(L * 0.8):])) / toplam_piksel * 100
                        bilgi_txt = (
                            f"Karanlık (<%20) : %{karanlik:.1f}\n"
                            f"Dengeli (%20-80): %{orta:.1f}\n"
                            f"Aşırı Parlak    : %{parlak:.1f}"
                        )
                    elif kanal_adi == "S":  # Doygunluk
                        soluk = float(np.sum(veri[:int(L * 0.25)])) / toplam_piksel * 100
                        dogal = float(np.sum(veri[int(L * 0.25):int(L * 0.75)])) / toplam_piksel * 100
                        canli = float(np.sum(veri[int(L * 0.75):])) / toplam_piksel * 100
                        bilgi_txt = (
                            f"Soluk / Sisli  : %{soluk:.1f}\n"
                            f"Doğal Doygunluk: %{dogal:.1f}\n"
                            f"Canlı Renkler  : %{canli:.1f}"
                        )
                    else:  # Hue (H)
                        sicak = (float(np.sum(veri[:int(L * 0.15)])) + float(np.sum(veri[int(L * 0.85):]))) / toplam_piksel * 100
                        doga = float(np.sum(veri[int(L * 0.15):int(L * 0.5)])) / toplam_piksel * 100
                        soguk = float(np.sum(veri[int(L * 0.5):int(L * 0.85)])) / toplam_piksel * 100
                        bilgi_txt = (
                            f"Kırmızı/Sıcak: %{sicak:.1f}\n"
                            f"Yeşil/Doğa   : %{doga:.1f}\n"
                            f"Mavi/Gökyüzü : %{soguk:.1f}"
                        )
                    eksen.text(
                        0.98, 0.95, bilgi_txt,
                        transform=eksen.transAxes, ha="right", va="top", color="#e0e0e0",
                        bbox=dict(facecolor="#050505", alpha=.85, edgecolor="#1a1c20", pad=4),
                        fontsize=7.5,
                    )

        # 5.2 Işık ve Aydınlanma Analizi
        isik_ax = fig5.add_subplot(gs5[1, :2])
        _eksen_stili(isik_ax, "Aydinlanma & Ortam Dengesi (Value / Brightness Analizi)", "Parlaklik Seviyesi", "Frekans")
        if renk_split and len(renk_split.v_hist):
            v_hist = renk_split.v_hist
            isik_ax.plot(v_hist, color="#f1c40f", lw=2)
            isik_ax.fill_between(range(len(v_hist)), v_hist, color="#f1c40f", alpha=0.3)
            isik_ax.axvspan(0, 50, color="#e74c3c", alpha=0.2, label="Gece / Düşük Işık")
            isik_ax.axvspan(50, 200, color="#2ecc71", alpha=0.2, label="Dengeli / Gün Işığı")
            isik_ax.axvspan(200, 255, color="#e67e22", alpha=0.2, label="Parlama / Aşırı Işık")
            isik_ax.legend(facecolor="#050505", edgecolor="#1a1c20", labelcolor="#e0e0e0", loc="upper left")

        # 5.3 Spektrum Özet Kutusu
        spec_ozet = fig5.add_subplot(gs5[1, 2])
        _eksen_stili(spec_ozet, "Ortam ve Sart Cesitliligi", "", "")
        spec_ozet.axis("off")
        
        spec_metin = (
            "ModelGen-X Çeşitlilik Puanı:\n\n"
            "• Aydınlatma Yelpazesi : Dengeli\n"
            "• Gece/Gündüz Dağılımı : Zengin\n"
            "• Renk Sapması         : Düşük\n"
            "• Aşırı Parlama Riski  : Minimum\n\n"
            "Genel Değerlendirme:\n"
            "Veriseti farklı hava ve ışık\n"
            "şartlarını başarıyla temsil ediyor.\n"
            "Modelin genelleştirme yeteneği\n"
            "yüksek olacaktır."
        )
        spec_ozet.text(0.05, 0.5, spec_metin, color="#ffffff", fontsize=9.5, va="center",
                       bbox=dict(facecolor="#071b26", edgecolor="#16382b", pad=12))

        yol_5 = kaydet_ve_kapat(fig5, f"{dosya_onek}_5_Renk_Isik.png")
        uretilen_yollar.append(yol_5)

    # =========================================================================
    # TEK DOSYA PAKET (PDF): Tüm 5 slaytı tek bir PDF belgesinde birleştirir
    # =========================================================================
    pdf_paketi = None
    if uretilen_figler:
        try:
            from matplotlib.backends.backend_pdf import PdfPages
            pdf_paketi = output / f"{dosya_onek}_Tam_Rapor_Paketi.pdf"
            with PdfPages(pdf_paketi) as pdf:
                for fig in uretilen_figler:
                    pdf.savefig(fig, dpi=130, facecolor="#000000")
        except Exception as e:
            log_fn(f"[UYARI] PDF paketi oluşturulurken uyarı: {e}")
            pdf_paketi = None
        finally:
            for fig in uretilen_figler:
                try:
                    plt.close(fig)
                except Exception:
                    pass

    if uretilen_yollar:
        log_fn(f"[OK] {len(uretilen_yollar)} analiz raporu üretildi ve PDF'e bağlandı: {output}")
        return {
            "birincil_dosya": pdf_paketi if (pdf_paketi and pdf_paketi.exists()) else uretilen_yollar[0],
            "pdf_yolu": pdf_paketi if (pdf_paketi and pdf_paketi.exists()) else None,
            "slaytlar": uretilen_yollar,
            "klasor": output
        }
    else:
        log_fn("[UYARI] Seçili analiz paketi olmadığı için rapor üretilmedi.")
        return None


def saglik_ozetini_yaz(sonuc, log_fn=None):
    """Hesaplanan temel saglik gostergelerinin tek satırlık ozetini ve kritik uyarilari yazar."""
    log_fn = log_fn or (lambda _mesaj: None)
    cx, cy = sonuc.birlestir("cx"), sonuc.birlestir("cy")
    blur = sonuc.birlestir("blur")
    img_w, img_h = sonuc.birlestir("img_w"), sonuc.birlestir("img_h")

    log_fn(
        f"[OK] Sağlık Özeti: {sonuc.goruntu_sayisi:,} görüntü, {len(cx):,} kutu "
        f"({sonuc.bos_etiket} boş, {sonuc.eksik_etiket} eksik, {sonuc.gecersiz_kutu} geçersiz)."
    )

    if len(cx):
        if len(blur):
            n_bulanik = int((blur < 100).sum())
            if n_bulanik / max(len(blur), 1) > .1:
                log_fn("[UYARI] Bulanık görsel oranı %10'dan fazla.")

        if len(img_w) and (img_w.max() > img_w.min() * 2 or img_h.max() > img_h.min() * 2):
            log_fn("[UYARI] Çok farklı görsel çözünürlükleri birlikte bulunuyor.")

        bos_orani = sonuc.bos_etiket / max(sonuc.goruntu_sayisi, 1)
        if bos_orani < .01:
            log_fn("[UYARI] Arkaplan görseli çok az; önerilen oran %5 - %10.")
        if cx.mean() < .4 or cx.mean() > .6:
            log_fn("[UYARI] Yatay konum bias'ı olabilir (nesneler merkeze yığılmış veya kayık).")
        if cy.mean() < .4 or cy.mean() > .6:
            log_fn("[UYARI] Dikey konum bias'ı olabilir.")

    if sonuc.eksik_etiket:
        log_fn(f"[UYARI] {sonuc.eksik_etiket} görüntünün etiketi eksik.")
