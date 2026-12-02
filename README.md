# 🐺 ModelGenX — Masaüstü Veri Seti Üretim, AI Video Madenciliği & EVREN Eğitim Platformu

<div align="center">

![ModelGenX Banner](resimler/logo.png)

[![Python Sürümü](https://img.shields.io/badge/Python-3.10%20%7C%203.11-38bdf8?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Arayüz](https://img.shields.io/badge/Arayüz-CustomTkinter%20OLED%20Dark-be123c?style=for-the-badge&logo=tkinter&logoColor=white)](https://github.com/TomSchimansky/CustomTkinter)
[![YOLO Desteği](https://img.shields.io/badge/YOLO-v8%20%2F%20v11%20%2F%20v26%20Ready-10b981?style=for-the-badge&logo=ultralytics&logoColor=white)](https://docs.ultralytics.com/)
[![Bulut Senkronu](https://img.shields.io/badge/Bulut-Supabase%20Sync-0284c7?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)
[![EVREN AI](https://img.shields.io/badge/EVREN%20AI-H200%20GPU%20API-f59e0b?style=for-the-badge)](https://evren.ssyz.org.tr)
[![Lisans](https://img.shields.io/badge/Lisans-MIT-a855f7?style=for-the-badge)](LICENSE)

**ModelGenX**, bilgisayarlı görü (Computer Vision) araştırmacıları ve İHA/havacılık yapay zeka ekipleri için; **çok iş parçacıklı video indirme**, **sıralı kişi kotası dağıtımlı hassas kare çıkarma**, **tek hedef/uçak filtreli GPU batch konsensüs etiketleme & Active Learning düzenleyicisi**, **çift model senkron benchmark**, **pHash & SSIM mükerrer temizliği**, **3'lü veri seti sağlık ısı haritaları** ve **EVREN AI Platformu (H200 GPU kümesi & Deney Yönetimi)** entegrasyonunu tek bir yüksek performanslı masaüstü arayüzünde birleştiren uçtan uca veri mühendisliği platformudur.

</div>

---

## 📌 İçindekiler
- [🎯 Proje Vizyonu ve Çekirdek İlkeler](#-proje-vizyonu-ve-çekirdek-i̇lkeler)
- [🖥️ Ana Sayfa, Arayüz Mimarisi & Akıllı Terminal](#️-ana-sayfa-arayüz-mimarisi--akıllı-terminal)
  - [Üst Bar, Kategori Kartları & OLED Tema](#üst-bar-kategori-kartları--oled-tema)
  - [Durum Koruyucu Çoklu Görünüm (PanelHost Multi-View)](#durum-koruyucu-çoklu-görünüm-panelhost-multi-view)
  - [Animasyonlu Akıllı Canlı Log Paneli (TerminalPanel)](#animasyonlu-akıllı-canlı-log-paneli-terminalpanel)
- [🧩 Modüller ve Detaylı Kullanım Rehberi](#-modüller-ve-detaylı-kullanım-rehberi)
  - [1. Frame Çekme İşlemleri (Kırmızı Tema)](#1-frame-çekme-i̇şlemleri-kırmızı-tema)
    - [1.1. Video İndir & Playlist Yöneticisi](#11-video-i̇ndir--playlist-yöneticisi)
    - [1.2. Sayfa İçi Açılır Bulut Akordiyonu (Supabase)](#12-sayfa-i̇çi-açılır-bulut-akordiyonu-supabase)
    - [1.3. Videodan Frame Çek, Sıralı Dağıt & Dataset Hazırla](#13-videodan-frame-çek-sıralı-dağıt--dataset-hazırla)
  - [2. Veriseti Oluşturma İşlemleri (Mavi Tema)](#2-veriseti-oluşturma-i̇şlemleri-mavi-tema)
    - [2.1. Modeli Videoda Uygula & Canlı Analiz](#21-modeli-videoda-uygula--canlı-analiz)
    - [2.2. Bölgesel Veri Madencisi (ROI Mining & 10×10 Izgara)](#22-bölgesel-veri-madencisi-roi-mining--1010-ızgara)
  - [3. Etiket İşlemleri (Mor Tema)](#3-etiket-i̇şlemleri-mor-tema)
    - [3.1. Model Karşılaştır (Video & Frame Sekmeli Analiz)](#31-model-karşılaştır-video--frame-sekmeli-analiz)
    - [3.2. Frame Etiketle, Hedef Filtresi & GPU Batch Konsensüsü](#32-frame-etiketle-hedef-filtresi--gpu-batch-konsensüsü)
  - [4. Analiz & Temizlik (Zümrüt Yeşil Tema)](#4-analiz--temizlik-zümrüt-yeşil-tema)
    - [4.1. Dataset Sağlık Analizi & 3'lü Heatmap Paketi](#41-dataset-sağlık-analizi--3lü-heatmap-paketi)
    - [4.2. Cloud Temizlik (Görsel Benzerlik & Kalite Denetimi)](#42-cloud-temizlik-görsel-benzerlik--kalite-denetimi)
  - [5. Uygulamalar (Turuncu Tema)](#5-uygulamalar-turuncu-tema)
    - [5.1. EVREN AI Platformu Stüdyosu (4 Ana Sekmeli MLOps Merkezi)](#51-evren-ai-platformu-stüdyosu-4-ana-sekmeli-mlops-merkezi)
      - [Sekme 1: Veri Setlerim & Proje Yönetimi](#sekme-1-veri-setlerim--proje-yönetimi)
      - [Sekme 2: Model Eğit & H200 GPU Hiperparametre Stüdyosu](#sekme-2-model-eğit--h200-gpu-hiperparametre-stüdyosu)
      - [Sekme 3: Devam Eden Eğitimler & 6'lı KPI Detay Kartı](#sekme-3-devam-eden-eğitimler--6lı-kpi-detay-kartı)
      - [Sekme 4: Deneylerim, F1-Score & Karşılaştırma Analizi](#sekme-4-deneylerim-f1-score--karşılaştırma-analizi)
  - [6. Genişletilebilir Modül Yuvaları (Gri Tema)](#6-genişletilebilir-modül-yuvaları-gri-tema)
- [📂 Dizin Yapısı ve Kod Tabanı İstatistikleri](#-dizin-yapısı-ve-kod-tabanı-i̇statistikleri)
- [⚙️ Sistem Gereksinimleri](#️-sistem-gereksinimleri)
- [🚀 Kurulum ve Çalıştırma Adımları](#-kurulum-ve-çalıştırma-adımları)
- [☁️ Supabase & EVREN API Yapılandırması](#️-supabase--evren-api-yapılandırması)
- [💡 Klavye Kısayolları ve İpuçları](#-klavye-kısayolları-ve-i̇puçları)

---

## 🎯 Proje Vizyonu ve Çekirdek İlkeler

Bilgisayarlı görü modellerinin sahadaki başarısı, doğrudan eğitildikleri veri setinin çeşitliliğine, temizliğine ve etiket doğruluğuna bağlıdır. **ModelGenX**, veri toplama ile model eğitimi arasındaki tüm darboğazları ortadan kaldırır:

* **Veritabanı Korumalı Akıllı Keşif**: Yerel (`indirme_gecmisi.json`) ve ekip bulut (Supabase `video_registry`) veritabanı denetimi ile aynı videonun tekrar indirilmesini veya taranmasını engeller.
* **Sıralı Kota & Veri Ezberleme Koruması**: Videodan frame çekerken modelin aynı sahneyi ezberlemesini engelleyen "Videoya Göre Ayır" mekanizması ve kısa kalan videolarda kişi kotasını sonraki videodan tamamlayan **Sıralı Video Dağıtımı**.
* **Maksimum Hedef / Uçak Filtresi**: Etiketleme motorunda tek hedefli senaryolarda aynı kareye çift kutu çizilmesini (asıl hedef + yanlış kuş/gölge) önleyen güven öncelikli dinamik filtreleme.
* **GPU Batch Çoklu Model Konsensüsü**: Birden fazla YOLO ağırlığını FP16 Tensor Cores ve 8 iş parçacıklı paralel ön-okuma ile çalıştırıp, **Sıfır Cezalı Konsensüs** kuralıyla şüpheli kareleri Active Learning editörüne ayırır.
* **Uçtan Uca MLOps & Deney Yönetimi (EVREN AI)**: Hazırlanan veri setlerini parçalı (`32 MB chunk`) yükler; H200 GPU kümesinde eğitir; `mAP@50`, `mAP@50-95`, `Precision`, `Recall`, `F1-Score` ve kayıp metriklerini karşılaştırmalı grafiklerle analiz eder.

---

## 🖥️ Ana Sayfa, Arayüz Mimarisi & Akıllı Terminal

ModelGenX, **OLED Derin Siyahı (`#030712`)**, derin lacivert kart yüzeyleri ve her modül kategorisine özgü yüksek kontrastlı vurgu renkleriyle göz yormayan bir mühendislik arayüzü sunar.

<div align="center">
  <img src="docs/images/01_ana_sayfa.png" alt="ModelGenX Ana Sayfa" width="95%" />
  <p><em>Görsel 1: ModelGenX v4.0 Premium — Ana Çalışma Alanı, Kategori Kartları ve Akıllı Menü Yapısı</em></p>
</div>

### Üst Bar, Kategori Kartları & OLED Tema
* **Kurumsal Başlık Barı**: Sol üstte `56×56` piksel ModelGenX kurt logosu ile beyaz `MODEL` / siber camgöbeği (`#38bdf8`) `GEN-X` tipografisi; sağ üstte sürüm rozeti (`v4.0 Premium`) ve güvenli çıkış butonu.
* **6 Temalı Kategori Kartı**: `menu_config.json` üzerinden dinamik yüklenen; **Frame Çekme İşlemleri** (Kırmızı), **Veriseti Oluşturma İşlemleri** (Mavi), **Etiket İşlemleri** (Mor), **Analiz & Temizlik** (Zümrüt Yeşili), **Uygulamalar** (Turuncu) ve **Eklenecek** (Gri) blokları.

### Durum Koruyucu Çoklu Görünüm (PanelHost Multi-View)
* **Sıfır Durum Kaybı**: Herhangi bir modülde form doldururken, model veya klasör seçtikten sonra `← Ana Sayfa` butonuna basılsa ya da başka bir modüle geçilse bile açılan modülün widget ağacı, kaydırma pozisyonu ve arka plan durumu **`PanelViewRecord`** üzerinde canlı tutulur.
* **Asenkron Modül Yükleyici (`ModulYukleyici`)**: Ağır kütüphaneler (`torch`, `ultralytics`, `cv2`) arka plan iş parçacığında önbelleğe alınarak yüklenir; arayüz hiçbir zaman donmaz.

### Animasyonlu Akıllı Canlı Log Paneli (TerminalPanel)
* **Gürültü Filtreli Optimize Akış**: Video oynatma, etiket çizimi veya arama gibi işlemler esnasında terminale yüzlerce satır tekrarlayan önemsiz log dolması engellendi. Yalnızca işlem başlangıcı, bitişi ve kritik uyarılar kaydedilir.
* **Yumuşak Kademeli Açılma/Kapanma Animasyonu**: Sağ kenardaki tutamaca (`◀`) tıklandığında log paneli ani sıçrama yerine kademeli genişlik interpolasyonuyla açılıp kapanır.
* **İç İçe Akıllı Log Gruplama**: Tekrarlayan benzer satırları tek satırlık açılır-kapanır akordeon başlıkları altında gruplar (`▶ [+4 benzer log - aç ▼]`).
* **Kalıcı JSONL Geçmişi**: Loglar arka plan `queue.Queue` yazıcısı üzerinden `logs/terminal_gecmisi.jsonl` dosyasına yazılır.

---

## 🧩 Modüller ve Detaylı Kullanım Rehberi

---

### 1. Frame Çekme İşlemleri (Kırmızı Tema)

#### 1.1. Video İndir & Playlist Yöneticisi
Tekil YouTube videolarını veya tüm oynatma listelerini (`playlist`) çok iş parçacıklı `yt-dlp` motoruyla yerel diske indirir.

<div align="center">
  <img src="docs/images/02_video_indir.png" alt="Video İndirici Modülü" width="95%" />
  <p><em>Görsel 2: Video İndirici & Playlist Yöneticisi — Çözünürlük Hapları, Çoklu Kuyruk ve Canlı İndirme Monitörü</em></p>
</div>

##### Yetenekler:
* **Sadeleştirilmiş Çözünürlük Profilleri**: `🎬 Orijinal`, `💎 1080p`, `⚡ 720p`, `🎵 Yalnızca Ses` ve özel çözünürlük/format girişi (`🎯 Özel`).
* **Panodan Akıllı Yakalama & Kuyruk Yönetimi**: `Panodan Yapıştır` ile panodaki bağlantıyı anında kuyruğa alır; playlist öğelerini önizleme penceresinde inceler.
* **Dış Modül Entegrasyonu (`disaridan_kuyruga_ekle`)**: `Video Geçmişi` üzerinden seçilen videolar tek tıkla bu kuyruğa aktarılır.
* **Veritabanı Korumalı İndirme Kilidi**: Bulut veritabanı bağlantısı aktif olmadan mükerrer indirmeyi engeller.

---

#### 1.2. Sayfa İçi Açılır Bulut Akordiyonu (Supabase)
Sağ üst köşedeki `[ ☁️ Bulut: Bağlı / Çevrimdışı ▾ ]` kapsülüne tıklandığında sayfa üzerine açılan senkronizasyon kartıdır.

<div align="center">
  <img src="docs/images/03_video_indir_bulut_akordiyon.png" alt="Açılır Bulut Akordiyon Kartı" width="95%" />
  <p><em>Görsel 3: Sayfa İçi Açılır Bulut Senkronizasyon, Oturum Yönetimi & yt-dlp Güncelleme Paneli</em></p>
</div>

* **Kayıtlı Oturum Geri Yükleme**: Supabase oturumunu açılışta otomatik geri yükler.
* **Mükerrer Video Koruması**: İndirilen her video Supabase `video_registry` tablosuna işlenir; mevcut videolar otomatik atlanır.
* **Tek Tıkla `yt-dlp` Güncelleme**: YouTube akış değişikliklerine karşı arayüz içinden motoru son sürüme yükseltir.

---

#### 1.3. Videodan Frame Çek, Sıralı Dağıt & Dataset Hazırla
Videolardan veya görsel klasörlerinden belirli aralıklarda kareler çıkarır; kilitlenebilir Train/Val/Test oranları ve ekip kişi kotalarına göre YOLO formatında dağıtır.

<div align="center">
  <img src="docs/images/04_frame_cek.png" alt="Videodan Frame Çek Modülü" width="95%" />
  <p><em>Görsel 4: Videodan Frame Çek — Sıralı Kota Dağıtımı, Önizleme Tablosu ve Otomatik ZIP</em></p>
</div>

##### Yetenekler:
* **Ezberlemeyi Önleyen Ayırma Yöntemleri**: Modelin aynı videonun karesini hem Train hem Val içine alıp ezberlemesini önlemek için "Orana Göre Ayır" kaldırılmıştır. **`Videoya Göre Ayır`** (her videoyu tam olarak Train, Val veya Test kümesine atama) ve **`Frame'e Göre Ayır`** kullanılır.
* **Sıralı Video Dağıtımı (Kişi Kotası Tamamlama)**: Bir ekip üyesine belirlenen hedef kota (ör. 150 kare) ilk videodan dolmazsa (video 100 kare ise), sistem sıradaki videodan kalan 50 kareyi çekerek kotayı tamamlar.
* **Detaylı Dağıtım Önizleme Penceresi (`frame_cek_onizleme.py`)**: İşlem başlatılmadan önce hangi kişinin hangi videodan kaç kare alacağını gösteren renkli satır satır dağıtım tablosu ve istatistik özeti.
* **Genişletilmiş ZIP Butonu**: Kayıt hedef klasörünün yanındaki büyük ve kolay tıklanabilir **`📦 ZIP Olarak Arşivle`** kutucuğu ile işlem sonunda veri setini tek tıkla arşivleme.
* **Kilitlenebilir Split Oranları**: `Val %20` kilitlendiğinde diğer kaydırıcılar toplam `%100` kalacak şekilde otomatik dengelenir.
* **%100 Güvenli Bitiş**: Takılma olmadan kesin `%100` bildirimi ve temiz RAM serbest bırakma.

---

### 2. Veriseti Oluşturma İşlemleri (Mavi Tema)

#### 2.1. Bölgesel Veri Madencisi (ROI Mining & 10×10 Izgara)
Sahnedeki belirli bölgeleri (köşeler, ufuk çizgisi, pist yakını vb.) hedefleyerek yalnızca belirlenen güven aralığındaki tespitleri veya negatif kareleri toplar.

<div align="center">
  <img src="docs/images/06_bolgesel_veri_madencisi.png" alt="Bölgesel Veri Madencisi" width="95%" />
  <p><em>Görsel 6: Bölgesel Veri Madencisi — 10×10 İnteraktif Bölge Fırçası, Güven Bandı ve Manuel/Otomatik Kayıt</em></p>
</div>

* **10×10 İnteraktif Filtre Izgarası**: Yeşil (Ara), Kırmızı (Yasakla), Nötr (Temizle) hücre boyama ve hızlı şablonlar.
* **Min–Max Güven Aralığı**: Zorlu/şüpheli vakaları yakalamak için esnek güven bantları (`%10–%65`, `%25–%75`).
* **3 Kayıt Modu**: Manuel Onay (`A/D/Q`), Tam Otomatik ve Yarı Otomatik.

---

### 3. Etiket İşlemleri (Mor Tema)

#### 3.1. Model Karşılaştır (Video & Frame Sekmeli Analiz)
İki YOLO ağırlığını (`Model A` vs `Model B`) eşzamanlı çalıştırarak video veya görsel klasörü üzerinde performanslarını nesnel olarak kıyaslar.

<div align="center">
  <img src="docs/images/07_model_karsilastir_video.png" alt="Model Karşılaştır Video Sekmesi" width="95%" />
  <p><em>Görsel 7: Model Karşılaştır — Eşzamanlı Çift Model Benchmark ve Orijinal Çözünürlük Desteği</em></p>
</div>

* **Çift Sekmeli Düzen**: `🎬 Video Bazında Karşılaştırma` ve `🖼️ Frame (Görsel) Bazında Karşılaştırma`.
* **Orijinal Çözünürlük**: Küçültme yapmayan `Orijinal` modu ile uzak/küçük hedeflerde sıfır piksel kaybı.
* **Sorunlu Kare Yakalama (Hard-Example Mining)**: İki modelin farklı karar verdiği kareleri `SPACE` tuşuyla doğrudan `SorunluKareler/` klasörüne kaydetme.

---

#### 3.2. Frame Etiketle, Hedef Filtresi & GPU Batch Konsensüsü
Tekil veya çoklu YOLO modellerini ham görsel klasörüne uygulayarak otomatik etiketleme yapar; şüpheli kareleri ayırıp dahili editörde insan denetimiyle doğrular.

<div align="center">
  <img src="docs/images/11_frame_etiketle.png" alt="Frame Etiketle Modülü" width="95%" />
  <p><em>Görsel 8: Frame Etiketle — Maksimum Uçak Filtresi, GPU Batch Konsensüsü ve Active Learning Editörü</em></p>
</div>

##### Yetenekler:
* **Maksimum Uçak / Hedef Sınırı (Kare Başı Filtreleme)**:
  - Videoda tek uçak olmasına rağmen yapay zekanın aynı kareye 2 kutu çizmesini (asıl uçak + yanlış gölge/kuş) engeller.
  - Arayüzde tek tıkla **`1 (Tek Uçak)`** butonu veya istenen adet için **`Özel Sayı`** kutusu yer alır.
  - Motor seviyesinde tespitler güven puanına göre büyükten küçüğe sıralanır; karede birden fazla kutu çıkarsa yalnızca en yüksek güvene sahip ilk N kutu tutulup zayıf olanlar otomatik elenir.
* **GPU Batch Hızlandırma (~25x)**: PyTorch GPU Batch (`batch=16`), FP16 Tensor Cores ve 8 iş parçacıklı paralel ön-okuma.
* **Sıfır Cezalı Konsensüs**: Modeller arası IoU eşleşmesinde (`iou >= 0.45`) nesneyi bulamayan modelin skoru `0.0` sayılır. Kesin eşik (`%70`) üstü `Dogrulanmis/`, kararsız aralık (`%20–%70`) `Inceleme_Bekleyen/` klasörüne ayrılır.
* **Entegre Active Learning Editörü**: `A/D` gezinme, fareyle bbox çizme, `Delete` silme ve `SPACE` ile tek hamlede onaylama.

---

### 4. Analiz & Temizlik (Zümrüt Yeşil Tema)

#### 4.1. Dataset Sağlık Analizi & 3'lü Heatmap Paketi
YOLO veri setinin konum dağılımını, kutu boyut oranlarını, RGB tutarlılığını ve üst üste binmiş etiketleri analiz eder.

<div align="center">
  <img src="docs/images/09_dataset_saglik.png" alt="Dataset Sağlık Analizi" width="95%" />
  <p><em>Görsel 9: Dataset Sağlık Analizi — 3'lü Heatmap Slayt Paketi ve Ayarlanabilir IoU Çakışma Ayıklama</em></p>
</div>

* **3'lü Analiz Paketi**: `[1/3] Konum & Merkez Isı Haritası`, `[2/3] Büyüklük & En-Boy Oranları`, `[3/3] Renk, Parlaklık & Kalite Spektrumu`.
* **Ayarlanabilir IoU Eşiği**: `%70 / %80 / %85 / %90 / %95` hapları ve `0.50–0.99` hassas slider ile aşırı çakışan kutuları ayıklama.

---

#### 4.2. Cloud Temizlik (Görsel Benzerlik & Kalite Denetimi)
Algısal özetleme (`pHash`) ve yapısal benzerlik (`SSIM`) motorlarıyla veri setindeki mükerrer, bulanık veya bozuk etiketli kareleri temizler.

<div align="center">
  <img src="docs/images/10_cloude_temizlik.png" alt="Cloud Temizlik Modülü" width="95%" />
  <p><em>Görsel 10: Cloud Temizlik — pHash & SSIM Mükerrer Ayıklama, Laplacian Netlik Koruma ve Önizleme</em></p>
</div>

* **Laplacian Netlik Puanı**: Birbirinin kopyası olan kareler arasında en keskin ve net olan görseli otomatik korur.
* **5 Akıllı Kalite Filtresi**: Roboflow isim temizleme, SSIM yapısal benzerlik, hatalı/boş etiket ayıklama ve silme öncesi görsel önizleme (`mukerrer_onizleme.py`).

---

### 5. Uygulamalar (Turuncu Tema)

#### 5.1. EVREN AI Platformu Stüdyosu (4 Ana Sekmeli MLOps Merkezi)
T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı koordinasyonundaki yerli MLOps platformu **EVREN (`evren.ssyz.org.tr`)** ile tam entegre çalışan H200 GPU eğitim ve deney yönetim merkezidir.

<div align="center">
  <img src="docs/images/13_evren_projeler.png" alt="EVREN AI Stüdyosu" width="95%" />
  <p><em>Görsel 12: EVREN AI — 4 Ana Sekmeli Modern & Sade MLOps Çalışma Alanı</em></p>
</div>

##### Sekme 1: Veri Setlerim & Proje Yönetimi
* **Zarif Proje Listesi & 76×76 İkonlu Kartlar**: Sol panelde projeler, sağ panelde seçilen projeye ait veri setleri kartları.
* **Tek Tıkla Eğitime Aktarma**: Veri seti kartındaki **`🚀 Bu Veri Setiyle Model Eğit`** butonuna basıldığında hedef proje ve veri seti seçilmiş olarak doğrudan 2. Sekmeye (`Model Eğit`) geçiş yapılır.
* **Chunked Yükleme**: Büyük veri setlerini `32 MB` parçalara bölerek güvenle buluta aktarır.

##### Sekme 2: Model Eğit & H200 GPU Hiperparametre Stüdyosu
* **Gelişmiş Gradyanlı Mavi Kartlar**: 7 temel hiperparametre grubu ferah 2 sütunlu kartlar halinde düzenlenmiştir.
* **Hızlı Önayarlar**: `⚡ Hızlı Test`, `⚖️ Standart`, `💎 Yüksek Kalite`, `🔍 Yüksek Çözünürlük`.
* **Slurm H200 GPU Seçimi & Dry-Run**: `1x H200`, `2x H200`, `4x H200`, `8x H200` GPU katmanları ve eğitim öncesi tahmini kredi (`CR`) hesaplayıcısı.

##### Sekme 3: Devam Eden Eğitimler & 6'lı KPI Detay Kartı
* **Sadeleştirilmiş Tablo Düzeni**: Gereksiz başarı skoru sütunu kaldırılmış; model adlarına geniş alan bırakılmıştır. Durum sütunundaki çift tik kutucukları (`☑ ☑`) temizlenerek tekil ve net durum simgesi (`✅ Tamamlandı`, `🔥 Eğitiliyor`, `⏳ Kuyrukta`) getirilmiştir.
* **6'lı KPI Sonuç Kartı Izgarası**:
  - `🎯 mAP@50` (Genel Doğruluk)
  - `📈 mAP@50-95` (Zorlu / Sıkı IoU Şartları)
  - `⭐ F1-Score` (Harmonik Denge Skoru)
  - `🎯 Precision` (Kesinlik / Doğru Tespit)
  - `🔍 Recall` (Duyarlılık / Yakalama Oranı)
  - `📉 Box Loss` (veya Fitness Skoru)
* **Kapsamlı Model Karnesi & Raporu**:
  - **Sınıf Bazlı Başarı Analizi**: Her sınıf için ayrı ayrı `mAP@50`, `mAP@50-95`, `Precision`, `Recall`, `F1`.
  - **Kayıp Değerleri**: `Box Loss`, `Cls Loss`, `DFL Loss`, `Val Loss`.
  - **Donanım, Süre & Tüketim**: GPU sayısı/saati, harcanan `CR`, tamamlanan `Epoch`, veri seti görsel adedi.
  - **Epoch İlerleme Özeti**: İlk epoch'tan son epoch'a model gelişiminin karşılaştırması.

##### Sekme 4: Deneylerim, F1-Score & Karşılaştırma Analizi
* **İngilizce Standart Teknik Terimler**: Arayüzdeki kafa karıştırıcı Türkçe çeviriler uluslararası ML standartlarına dönüştürüldü (`Kesinlik` ➔ **`Precision`**, `Duyarlılık` ➔ **`Recall`**, `Doğruluk` ➔ **`mAP@50`**).
* **5 Metrikli Karşılaştırma Çubuk Grafiği (`Metrics Comparison (%)`)**:
  - Modellerin `mAP@50`, `mAP@50-95`, `Precision`, `Recall` ve **`F1-Score`** değerlerini renkli çubuklarla yan yana görselleştirir.
  - F1-Score, model çıktılarında varsa doğrudan alınır; yoksa $F1 = 2 \times \frac{P \times R}{P + R}$ formülüyle dinamik hesaplanır.
* **Epoch Öğrenme Eğrisi (`Epoch Learning Curve (mAP@50 %)`):** Modellerin tur bazında öğrenme dinamiklerini gösteren eşzamanlı çizgi grafiği.
* **Şampiyon Model Hero Kartı & Birebir VS Kıyaslama**: İki modeli yan yana getirerek parametre farklarını ve `mAP@50` / `F1-Score` kazanımlarını analiz eder.
* **11 Sütunlu Tüm Modeller Tablosu (Runs Treeview)**:
  `Run Name` · `Architecture` · `Dataset / Version` · `Status` · `Hyperparameters` · `mAP@50` · `mAP@50-95` · `Precision` · `Recall` · `F1-Score` · `GPU / CR`.
* **Model Kayıt Defteri (Model Registry)**: Eğitilen modellerin sürümlerini listeleme, format dönüştürme (`.pt`, `.onnx`, `.engine`, `.tflite`) ve doğrudan indirme.

---

### 6. Genişletilebilir Modül Yuvaları (Gri Tema)

Ana sayfa ve sol menüde yer alan **Eklenecek** kategorisi (`Eklenecek-1`, `Eklenecek-2`), `menu_config.json` üzerinden yeni araçların sisteme tek satırla dahil edilmesi için hazır yuva olarak tasarlanmıştır.

---

## 📂 Dizin Yapısı ve Kod Tabanı İstatistikleri

ModelGenX kod tabanı, **78 Python dosyasında 34.356 satır** (28.156 salt kod satırı) ile modüler bir mimari üzerinde inşa edilmiştir:

```plaintext
poyraz-dataset-generator/
├── analiz/                             # Veri seti sağlık analizi & benzerlik temizliği (8 dosya / 3.696 satır)
│   ├── benzerlik_motoru.py             # Algısal hash (pHash) matris hesaplayıcısı
│   ├── dataset_saglik.py               # Sağlık analizi & ayarlanabilir IoU eşiği arayüzü
│   ├── dataset_saglik_motor.py         # YOLO etiket denetimi & IoU çakışma motoru
│   ├── dataset_saglik_rapor.py         # 3'lü heatmap slayt paketi oluşturucu
│   ├── mukerrer_onizleme.py            # Dry-Run elenecek kare önizleme penceresi
│   ├── mukerrer_temizleme.py           # Cloud Temizlik arayüzü & canlı dağılım metrikleri
│   └── mukerrer_temizleme_motor.py     # pHash, Laplacian netlik & SSIM motoru
├── arayuz/                             # Temel GUI altyapısı ve pencere yönetimi (11 dosya / 4.124 satır)
│   ├── anasayfa.py                     # Dashboard (LaunchPage) & kategori kartları
│   ├── bilesenler.py                   # Yeniden kullanılabilir UI bileşenleri
│   ├── embedded.py                     # Dinamik panel gömme katmanı
│   ├── menu.py                         # menu_config.json okuyucusu
│   ├── modul_yukleyici.py              # Thread-güvenli önbellekli modül yükleyici
│   ├── panel_host.py                   # Çoklu sekme & durum koruyucu View yöneticisi
│   ├── sidebar.py                      # Sol açılır/kapanır navigasyon menüsü
│   ├── tema.py                         # OLED renk paletleri & kategori stilleri
│   ├── terminal.py                     # Animasyonlu, filtreli, kalıcı JSONL log paneli
│   └── uygulama.py                     # KontrolPaneli ana döngüsü & pencere kontrolü
├── etiket_islemleri/                   # Model benchmark & akıllı etiketleme (11 dosya / 5.193 satır)
│   ├── frame_etiketle.py               # Ensemble etiketleme & Maksimum Uçak Filtresi arayüzü
│   ├── frame_etiketle_editor.py        # Active Learning şüpheli kare görsel düzenleyicisi
│   ├── frame_etiketle_modeller.py      # Checkpoint analizli model havuzu kart bileşeni
│   ├── frame_etiketle_motor.py         # GPU batch + FP16 + 8-thread prefetch konsensüs motoru
│   ├── model_karsilastir.py            # Video & Frame birleşik kıyaslama arayüzü
│   ├── model_karsilastir_frame.py      # Statik görsel klasörü etkileşimli kıyaslama tuvali
│   ├── model_karsilastir_frame_motor.py# Görsel klasörü çift model çıkarım motoru
│   ├── model_karsilastir_video.py      # Senkron video oynatıcı penceresi
│   └── model_karsilastir_video_motor.py# Orijinal çözünürlük destekli video benchmark motoru
├── frame_islemleri/                    # Video indirme, kare çıkarma & kota (15 dosya / 7.688 satır)
│   ├── frame_cek.py                    # Videodan Frame Çek & Sıralı Dağıtım arayüzü
│   ├── frame_cek_akisi.py              # Thread-güvenli sıralı kare dağıtım orkestratörü
│   ├── frame_cek_motor.py              # OpenCV hızlı kare okuma & boyutlandırma
│   ├── frame_cek_onizleme.py           # Kişi bazlı dağıtım tablosu önizleme penceresi
│   ├── frame_cek_sonuc.py              # Çıktı doğrulama & ZIP paketleme yardımcısı
│   ├── kisi_yonetimi.py                # Ekip kişi kotaları & JSON kalıcılığı
│   ├── split_plani.py                  # Sıralı video kota planlayıcısı
│   ├── video_gecmis_arayuzu.py         # Ortak video geçmişi modal penceresi
│   ├── video_indir.py                  # Video İndirici ana arayüzü
│   ├── video_indir_bulut.py            # Açılır Supabase bulut akordiyonu bileşeni
│   ├── video_indir_diyaloglar.py       # Playlist içerik detay diyaloğu
│   ├── video_indir_motor.py            # Paralel yt-dlp indirme motoru
│   └── video_kirp.py                   # Entegre video kırpma aracı
├── uygulamalar/                        # İleri seviye AI otomasyon & platform
│   ├── evren_api.py                    # Gerçek EVREN REST API (/api/v1) & chunked upload istemcisi
│   ├── evren_egitim_motor.py           # İzole alt süreç yerel GPU YOLO eğitim motoru
│   └── evren_platformu.py              # EVREN AI Stüdyosu (4 Sekmeli MLOps, H200 GPU, 6'lı KPI, F1 Kıyas)
├── veriseti_olusturma/                 # Video çıkarımı & ROI madenciliği (3 dosya)
│   ├── bolgesel_veri_madencisi.py      # 10×10 ızgaralı ROI veri madencisi arayüzü
│   └── bolgesel_veri_madencisi_motor.py# Bölge kesişim hesaplama & madencilik motoru
├── ortak/                              # Paylaşılan servisler ve araçlar (21 dosya / 1.793 satır)
│   ├── arkaplan.py, arayuz.py, bolge.py, config.py, dosya.py, gorsel.py
│   ├── guvenli_oturum.py, hata_yonetimi.py, ilerleme.py, indirme_servisi.py
│   ├── iou.py, kaydirma.py, log.py, log_kurulumu.py, ortak_video_gecmisi.py
│   └── phash.py, roboflow_ayarlar.py, sabitler.py, video.py
├── menu_config.json                    # Dinamik kategori ve modül yapılandırması
├── requirements.txt                    # Python paket bağımlılıkları
├── baslat.bat                          # Windows tek tık başlatıcı
└── baslat.py                           # Python doğrudan başlatıcı
```

---

## ⚙️ Sistem Gereksinimleri

| Bileşen | Minimum | Önerilen |
| :--- | :--- | :--- |
| **İşletim Sistemi** | Windows 10 (64-bit) | Windows 11 (64-bit) |
| **Python** | Python 3.10 | Python 3.11 |
| **Ek Araçlar** | `ffmpeg` (PATH içinde) | `ffmpeg` + `deno` / `node` (yt-dlp YouTube JS çözücü) |
| **İşlemci (CPU)** | 4 Çekirdek Intel / AMD | 8+ Çekirdek Intel i7 / Ryzen 7 |
| **Bellek (RAM)** | 8 GB RAM | 16 GB veya 32 GB RAM |
| **Ekran Kartı (GPU)** | CPU Çıkarımı Desteklenir | NVIDIA RTX Serisi (CUDA & FP16 Tensor Cores) |
| **Depolama** | 2 GB boş disk alanı | 50+ GB NVMe SSD |

---

## 🚀 Kurulum ve Çalıştırma Adımları

### 1. Depoyu Klonlayın
```bash
git clone https://github.com/kullanici/poyraz-dataset-generator.git
cd poyraz-dataset-generator
```

### 2. Sanal Ortam (Virtual Environment) Oluşturun
PowerShell veya Komut İstemcisinde:
```powershell
python -m venv poyraz.env
.\poyraz.env\Scripts\Activate.ps1
```

### 3. Bağımlılıkları Yükleyin
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```
> **Önemli Not:** **Video İndirici** modülünün YouTube akışlarından yüksek hızda kare okuyup birleştirebilmesi için sisteminizde `ffmpeg` kurulu ve `PATH` üzerinde erişilebilir olmalıdır.

### 4. Uygulamayı Başlatın
Tek tıkla başlatmak için:
```powershell
.\baslat.bat
```
veya doğrudan Python üzerinden:
```powershell
python baslat.py
```

---

## ☁️ Supabase & EVREN API Yapılandırması

### 1. Supabase Ortak Video Geçmişi
Ekip çalışmasında aynı videoların tekrar indirilmesini önlemek için kök dizinde `.env` dosyası oluşturun:
```env
POYRAZ_SUPABASE_URL=https://your-project.supabase.co
POYRAZ_SUPABASE_PUBLISHABLE_KEY=your-publishable-key
```
`Video İndir` modülünde sağ üstteki `[ ☁️ Bulut: Çevrimdışı ▾ ]` butonundan açılan akordiyonda giriş yapıp **Bağlan** butonuna tıklayın (oturum güvenle hatırlanır).

### 2. EVREN AI Platformu (H200 GPU Kümesi)
1. `https://evren.ssyz.org.tr` üzerinden hesabınıza giriş yapıp `evren_pl...` önekli **API Anahtarı**nızı oluşturun.
2. ModelGenX'te **EVREN AI** başlığının sağındaki **🔑 Anahtar** butonuna basarak açılan pencereye API anahtarınızı yapıştırıp kaydedin. Anahtarınız `config_evren.local.json` dosyasında yerel olarak güvenle saklanır.

---

## 💡 Klavye Kısayolları ve İpuçları

> [!TIP]
> **Frame Etiketle (Active Learning Editörü)**: Şüpheli kareleri incelerken sonraki kareye geçmek için `D`, öncekine dönmek için `A`, hatalı kutuyu silmek için `Delete`, kareyi onaylayıp `Dogrulanmis/` klasörüne aktarmak için `SPACE` (Boşluk) tuşunu kullanabilirsiniz.

> [!TIP]
> **Model Karşılaştır (Frame Modu)**: İki modelin tespitlerini incelerken `[D]` İleri, `[A]` Geri, `[SPACE]` Sorunlu Kare Olarak Kaydet, `[Q]` Çıkış kısayollarıyla saniyeler içinde zorlu örnek (hard-example) veri seti toplayabilirsiniz.

> [!TIP]
> **Modeli Videoda Uygula & Bölgesel Veri Madencisi**: Video incelemede `SPACE` ile duraklatabilir, `A`/`D` ile ±5 saniye sarabilir, `T` ile izleme çizgisini, `H` ile telemetri HUD'unu açıp kapatabilirsiniz.
