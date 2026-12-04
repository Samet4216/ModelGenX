# 🐺 ModelGenX v4.1 Premium — Masaüstü Veri Seti Üretim, Analiz, EVREN MLOps & Hailo-8 HEF Platformu

<div align="center">

![ModelGenX Banner](docs/images/logo.png)

[![Sürüm](https://img.shields.io/badge/Sürüm-v4.1%20Premium-38bdf8?style=for-the-badge)](baslat.py)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%2B-0284c7?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Arayüz](https://img.shields.io/badge/Arayüz-CustomTkinter%20OLED%20Dark-be123c?style=for-the-badge&logo=tkinter&logoColor=white)](https://github.com/TomSchimansky/CustomTkinter)
[![YOLO](https://img.shields.io/badge/YOLO-v8%20%2F%20v9%20%2F%20v10%20%2F%20v11%20%2F%20v26-10b981?style=for-the-badge&logo=ultralytics&logoColor=white)](https://docs.ultralytics.com/)
[![Supabase](https://img.shields.io/badge/Bulut-Supabase%20Sync-059669?style=for-the-badge&logo=supabase&logoColor=white)](https://supabase.com/)
[![EVREN AI](https://img.shields.io/badge/EVREN%20AI-H200%20GPU%20MLOps-f59e0b?style=for-the-badge)](https://evren.ssyz.org.tr)
[![Hailo-8](https://img.shields.io/badge/Hailo--8-26%20TOPS%20HEF-64748b?style=for-the-badge)](https://hailo.ai/)

**ModelGenX**, bilgisayarlı görü (Computer Vision) ekipleri ve İHA / savunma sanayii yapay zeka geliştiricileri için uçtan uca tasarlanmış modüler bir masaüstü veri mühendisliği ve MLOps platformudur. **4 kanallı paralel video indirme**, **Supabase ortak video geçmişi**, **kişi kotalı & canlı önizlemeli kare çıkarma**, **5 tematik slaytlı veri seti sağlık analizi**, **pHash & SSIM mükerrer temizleme**, **EVREN AI (H200 GPU kümesi, deney ve VS karşılaştırma)** ve **POYRAZ PyTorch (`.pt`) → Hailo-8 (`.hef`) 26 TOPS otonom dönüştürücü** araçlarını tek bir OLED koyu tema arayüzünde birleştirir.

</div>

---

## 📌 İçindekiler
- [🎯 Proje Vizyonu ve Temel İlkeler](#-proje-vizyonu-ve-temel-i̇lkeler)
- [🖥️ Ana Sayfa, Arayüz Mimarisi & Canlı Log Terminali](#️-ana-sayfa-arayüz-mimarisi--canlı-log-terminali)
- [🧩 Modüller ve Detaylı Kullanım Rehberi](#-modüller-ve-detaylı-kullanım-rehberi)
  - [1. Frame Çekme İşlemleri (Kırmızı Tema)](#1-frame-çekme-i̇şlemleri-kırmızı-tema)
    - [1.1. Video İndirici & 4 Kanallı Playlist Yöneticisi](#11-video-i̇ndirici--4-kanallı-playlist-yöneticisi)
    - [1.2. Sayfa İçi Açılır Supabase Bulut Akordiyonu & Ortak Geçmiş](#12-sayfa-i̇çi-açılır-supabase-bulut-akordiyonu--ortak-geçmiş)
    - [1.3. Videodan Frame Çek, Kişi Kotası & Canlı Dağıtım Önizlemesi](#13-videodan-frame-çek-kişi-kotası--canlı-dağıtım-önizlemesi)
  - [2. Analiz & Temizlik (Zümrüt Yeşil Tema)](#2-analiz--temizlik-zümrüt-yeşil-tema)
    - [2.1. Dataset Sağlık Analizi & 5'li Tematik Slayt Paketi](#21-dataset-sağlık-analizi--5li-tematik-slayt-paketi)
    - [2.2. Cloud Temizlik (Görsel Benzerlik & Kalite Denetimi)](#22-cloud-temizlik-görsel-benzerlik--kalite-denetimi)
  - [3. Uygulamalar (Turuncu Tema) — EVREN AI Platformu Stüdyosu](#3-uygulamalar-turuncu-tema--evren-ai-platformu-stüdyosu)
    - [Sekme 1: Veri Setlerim & Proje Yönetimi](#sekme-1-veri-setlerim--proje-yönetimi)
    - [Sekme 2: Model Eğit & H200 GPU Hiperparametre Stüdyosu](#sekme-2-model-eğit--h200-gpu-hiperparametre-stüdyosu)
    - [Sekme 3: Eğitimlerim & 6'lı KPI Model Karnesi](#sekme-3-eğitimlerim--6lı-kpi-model-karnesi)
    - [Sekme 4: Deneylerim, Birebir VS Kıyaslama & Başarı Grafikleri](#sekme-4-deneylerim-birebir-vs-kıyaslama--başarı-grafikleri)
  - [4. Otomasyonlar (Gri Tema) — POYRAZ HEF Dönüştürücü](#4-otomasyonlar-gri-tema--poyraz-hef-dönüştürücü)
  - [5. Genişletilebilir Modül Yuvaları (Mavi & Mor Tema)](#5-genişletilebilir-modül-yuvaları-mavi--mor-tema)
- [📂 Modüler Dizin Yapısı ve Kod Tabanı İstatistikleri](#-modüler-dizin-yapısı-ve-kod-tabanı-i̇statistikleri)
- [⚙️ Sistem Gereksinimleri](#️-sistem-gereksinimleri)
- [🚀 Kurulum ve Çalıştırma](#-kurulum-ve-çalıştırma)
- [☁️ Supabase, EVREN API & Hailo-8 WSL2 Yapılandırması](#️-supabase-evren-api--hailo-8-wsl2-yapılandırması)

---

## 🎯 Proje Vizyonu ve Temel İlkeler

Sahadaki bir nesne tespit modelinin doğruluğu; veri toplama, temizleme, eğitim ve kenar donanıma (edge NPU) derleme aşamalarının tutarlılığına bağlıdır. **ModelGenX v4.1 Premium** bu zincirin tamamını tek bir masaüstü merkezinde toplar:

* **Ekip Çapında Mükerrer Video Koruması**: Yerel (`indirme_gecmisi.json`) ve bulut (Supabase `video_registry`) senkronizasyonu ile aynı videonun ekip üyeleri tarafından tekrar indirilmesini önler.
* **Ezberleme Korumalı Kare Dağıtımı**: Videodan kare çekerken kişilere eşit/kotalı dağıtım, video bazlı Train/Val/Test ayrımı, canlı dağıtım önizlemesi ve tek tıkla ZIP arşivleme sunar.
* **Veri Kalitesi & Sağlık Denetimi**: 5 tematik slaytlı sağlık raporu, ayarlanabilir IoU çakışma ayıklama (`IoU > 0.90`) ve pHash/SSIM + Laplacian netlik tabanlı mükerrer temizleme ile gürültülü veriyi eğitim öncesi eler.
* **Uçtan Uca Bulut MLOps (EVREN AI)**: Parçalı (`chunked`) veri seti yükleme, sürümleme, H200 GPU kümesinde eğitim, Excel (`.xlsx`) parametre/sonuç dışa aktarımı, `matplotlib` tabanlı karşılaştırma grafikleri ve Birebir VS kıyaslama sunar.
* **Tek Tıkla Kenar Donanım Derlemesi (Hailo-8 26 TOPS)**: Eğitilen PyTorch `.pt` modellerini `768×576` (4:3) standardında ONNX'e çevirip kalibrasyon seti + `.alls` betiği üretir ve WSL2 / Linux üzerindeki Hailo DFC ile `.hef` çıktısı alır.
* **Paylaşılan Ortak Altyapı (`ortak/`)**: Tüm modüller ortak UI bileşen fabrikalarını (`duz_buton`, `kart_olustur`, `etiket`, `stil_entry`), güvenli arka plan iş parçacığı yöneticisini (`arkaplanda_calistir`) ve kalıcı log sistemini paylaşır.

---

## 🖥️ Ana Sayfa, Arayüz Mimarisi & Canlı Log Terminali

ModelGenX, **OLED Derin Siyahı (`#030712`)** zemini, kategori bazlı yüksek kontrastlı tema renkleri ve durum koruyucu çoklu görünüm (`PanelHost`) mimarisi ile uzun mühendislik oturumlarında göz yormayan bir çalışma alanı sunar.

<div align="center">
  <img src="docs/images/01_ana_sayfa.png" alt="ModelGenX v4.1 Premium Ana Sayfa" width="95%" />
  <p><em>Görsel 1: ModelGenX v4.1 Premium — 6 Kategorili OLED Ana Ekran ve Dinamik Menü Yapısı</em></p>
</div>

### Mimari Öne Çıkanlar
* **Dinamik Menü Yapılandırması (`menu_config.json`)**: Tüm kategoriler, temalar (`red`, `blue`, `green`, `orange`, `gray`, `purple`), simgeler ve modül giriş noktaları tek bir JSON dosyasından yüklenir.
* **Durum Koruyucu Çoklu Görünüm (`PanelHost`)**: Modüller arası geçişte veya `← Ana Sayfa` dönüşünde açık ekranların durumu, form verileri ve arka plan işlemleri kaybolmadan bellekte tutulur.
* **Asenkron Modül Yükleyici (`ModulYukleyici`)**: Ağır yapay zeka kütüphaneleri (`torch`, `ultralytics`, `cv2`, `matplotlib`) arayüzü kilitlemeden arka planda yüklenir.
* **Sağ Kenar Akıllı Log Paneli (`TerminalPanel`)**: Sağ kenardaki tutamaç (`◀`) ile yumuşak animasyonla açılıp kapanır; benzer logları gruplar ve tüm işlem geçmişini `logs/terminal_gecmisi.jsonl` dosyasına kaydeder.

---

## 🧩 Modüller ve Detaylı Kullanım Rehberi

---

### 1. Frame Çekme İşlemleri (Kırmızı Tema)

#### 1.1. Video İndirici & 4 Kanallı Playlist Yöneticisi
YouTube tekil videolarını veya tam oynatma listelerini 4 eşzamanlı kanal (`T1`–`T4`) üzerinden yüksek hızda yerel diske indirir; dahili video kırpma aracı (`video_kirp.py`) ile istenen sahne aralıklarını kesebilir.

<div align="center">
  <img src="docs/images/02_video_indir.png" alt="Video İndirici ve 4 Kanallı Canlı İndirme Monitörü" width="95%" />
  <p><em>Görsel 2: Video İndirici & Playlist Yöneticisi — Orijinal/Özel Çözünürlük, Kuyruk ve 4 Kanallı (T1–T4) Canlı Monitör</em></p>
</div>

* **Çözünürlük Seçimi**: `🎬 Orijinal` kalite veya `🎯 Özel` çözünürlük belirleme.
* **Akıllı Kuyruk & Pano Yakalama**: `Panodan Yapıştır` ve `+ Listeye Ekle` ile anında kuyruk oluşturma, playlist öğelerini diyalogda önizleme.
* **4 Paralel İş Parçacığı (`T1–T4`)**: Her slot kendi ilerleme yüzdesini ve durumunu canlı gösterir; altta `İndirilen / Atlanan / Hata` sayaçları yer alır.

---

#### 1.2. Sayfa İçi Açılır Supabase Bulut Akordiyonu & Ortak Geçmiş
Sağ üstteki `[ ☁️ Bulut: Bağlı ▾ ]` kapsülüne tıklandığında açılan bulut senkronizasyon panelidir.

<div align="center">
  <img src="docs/images/03_video_indir_bulut_akordiyon.png" alt="Açılır Supabase Bulut Akordiyonu" width="95%" />
  <p><em>Görsel 3: Ortak Video Geçmişi — Supabase Oturumu, Tek Tıkla Geçmiş Penceresi ve yt-dlp Güncelleyici</em></p>
</div>

* **Kayıtlı Oturum Geri Yükleme**: Supabase kimlik bilgileri güvenle saklanır ve açılışta otomatik bağlanır.
* **Ortak Video Geçmişi (`video_gecmis_arayuzu.py`)**: Ekipçe indirilen tüm videoları tarih, süre ve kaynak bağlantısıyla kartlar halinde listeler; Excel dışa aktarımı ve kuyruğa geri ekleme destekler.
* **Tek Tıkla İndirici Güncelleme**: `İndiriciyi Güncelle` butonuyla `yt-dlp` motorunu doğrudan arayüzden günceller.

---

#### 1.3. Videodan Frame Çek, Kişi Kotası & Canlı Dağıtım Önizlemesi
Videolardan veya mevcut görsel klasörlerinden belirli kare aralıklarıyla çerçeve çıkarır; ekip üyelerine (`Kişiler & Dağıtım`) planlı şekilde dağıtır.

<div align="center">
  <img src="docs/images/04_frame_cek.png" alt="Videodan Frame Çek ve Dataset Hazırla" width="95%" />
  <p><em>Görsel 4: Videodan Frame Çek — Kişi Seçimi, Canlı Dağıtım Önizlemesi, Çıktı Çözünürlüğü ve ZIP Arşivleme</em></p>
</div>

* **Çift Kaynak Modu**: Hem `🎬 Video` hem `🖼️ Frame` klasörü üzerinden sürükle-bırak desteğiyle çalışma.
* **Kişi Yönetimi & Sıralı Kota Dağıtımı**: Sol panelden ekip üyelerini (`ayarlar_kisiler.json`) seçip ekleyebilir; kısa kalan videolarda kişi kotasını sıradaki videodan otomatik tamamlayabilirsiniz.
* **Canlı Dağıtım Önizlemesi**: İşleme başlamadan sol altta `Train / Val / Test` tahmini kare dağılımını gerçek zamanlı hesaplar.
* **Çözünürlük & Tek Tık ZIP**: `Orijinal Boyut` veya `Özel` boyut seçimi; `📦 ZIP` kutucuğuyla çıktıyı doğrudan arşivleme.

---

### 2. Analiz & Temizlik (Zümrüt Yeşil Tema)

#### 2.1. Dataset Sağlık Analizi & 5'li Tematik Slayt Paketi
YOLO formatındaki veri setlerinin mekansal dağılımını, nesne boyutlarını, sınıf dengesini, çözünürlük tutarlılığını ve ışık/renk spektrumunu derinlemesine analiz ederek görsel raporlar üretir.

<div align="center">
  <img src="docs/images/09_dataset_saglik.png" alt="Dataset Sağlık Analizi ve 5 Tematik Slayt Paketi" width="95%" />
  <p><em>Görsel 5: Dataset Sağlık Analizi — 5 Tematik Slayt Paketi, Hızlı Önizleme Kartları ve IoU Çakışma Ayıklama</em></p>
</div>

* **5 Tematik Analiz Slaydı (`dataset_saglik_rapor.py`)**:
  1. `[1/5] Konum` — Nesne merkez ısı haritası (Heatmap) ve kenar yoğunluğu
  2. `[2/5] Boyut` — Kutu genişlik/yükseklik dağılımı ve en-boy oranları
  3. `[3/5] Sınıf Dağılımı` — Sınıf frekansları ve dengesizlik tespiti
  4. `[4/5] Çözünürlük` — Görsel boyut tutarlılığı analizi
  5. `[5/5] Renk, Işık` — Parlaklık, kontrast ve RGB kanal spektrumu
* **Anlık Hızlı Önizleme**: Kaynak klasör seçilir seçilmez `Görsel`, `Toplam Kutu`, `Yapı`, `Kutusuz (0)`, `1 Kutulu`, `2 Kutulu` ve `2+ Kutulu` metriklerini anında gösterir.
* **Aşırı Çakışan Etiket Ayıklama**: Ayarlanabilir IoU hassasiyeti (`IoU > 0.90` varsayılan) ile üst üste binmiş hatalı/mükerrer etiketleri temiz kopyaya aktarır.

---

#### 2.2. Cloud Temizlik (Görsel Benzerlik & Kalite Denetimi)
Algısal özetleme (`pHash`) ve yapısal benzerlik (`SSIM`) motorlarıyla veri setindeki neredeyse aynı, tekrarlayan veya bozuk etiketli kareleri tespit edip ayıklar.

<div align="center">
  <img src="docs/images/10_cloude_temizlik.png" alt="Cloud Temizlik Modülü" width="95%" />
  <p><em>Görsel 6: Veriseti Temizleyici — Video/Grup Bazlı Kare Analizi, Benzerlik Eşiği (%80) ve İki Aşamalı Analiz/Temizle Akışı</em></p>
</div>

* **Video/Grup Bazlı Tablo**: Veri setini video önekine göre gruplayarak her videoda `Toplam Frame`, `Benzer / Silinecek` ve `Kalan Frame` sayılarını gösterir.
* **Laplacian Netlik Koruması**: Benzer bulunan kare grupları içinde en keskin/net görseli otomatik olarak korur, bulanık kopyaları eler.
* **Güvenli 2 Aşamalı Akış**: Önce `Analiz Et` ile silinecek adayları ve `Bozuk Etiket` sayısını raporlar, onay sonrası `Temizle` ile hedef klasöre tertemiz veri seti yazar.

---

### 3. Uygulamalar (Turuncu Tema) — EVREN AI Platformu Stüdyosu

T.C. Cumhurbaşkanlığı Savunma Sanayii Başkanlığı koordinasyonundaki **EVREN AI Platformu (`evren.ssyz.org.tr`)** REST API'si ile tam entegre, **12 modüler dosyaya** ayrılmış 4 sekmeli masaüstü MLOps stüdyosudur.

#### Sekme 1: Veri Setlerim & Proje Yönetimi
<div align="center">
  <img src="docs/images/13_evren_projeler.png" alt="EVREN Sekme 1: Veri Setlerim ve Projeler" width="95%" />
  <p><em>Görsel 7: EVREN AI Sekme 1 — Canlı Hesap/Kredi/GPU Durumu, Proje Filtreleme ve Veri Seti Kartları</em></p>
</div>

* **Üst Durum Çubuğu**: Canlı kullanıcı adı, kredi bakiyesi (`CR`), aktif H200 GPU küme kapasitesi (`16/16 GPU`), tek tık `Senkronize Et` ve `Evren Web` bağlantısı.
* **Proje & Veri Seti Kartları**: Her kartta görsel/sınıf sayısı, `Veri Ekle`, ortak canlı ilerleme pencereli `İndir (.zip)` (otomatik YOLO klasör düzenlemeli), `Sürümler` (donmuş versiyon & split yönetimi) ve doğrudan eğitime geçen **`🚀 Bu Veri Setiyle Model Eğit`** butonu.

#### Sekme 2: Model Eğit & H200 GPU Hiperparametre Stüdyosu
<div align="center">
  <img src="docs/images/14_evren_egitim.png" alt="EVREN Sekme 2: Model Eğit ve Hiperparametre Stüdyosu" width="95%" />
  <p><em>Görsel 8: EVREN AI Sekme 2 — 1x–8x H200 GPU Seçimi, Hızlı Önayarlar ve JSON Kataloglu Hiperparametre Grupları</em></p>
</div>

* **Hızlı Önayarlar**: `10 Tur (Hızlı Test)`, `100 Tur (Standart)`, `300 Tur (Yüksek Kalite)` ve `1280px (Yüksek Çöz.)`.
* **Geniş Mimari & Görev Desteği**: `yolo11`, `yolo26`, `yolov10`, `yolov9`, `yolov8`, `rtdetr`, `rfdetr`, `dfine` mimarileri; `Detect`, `Segment`, `Classify`, `Pose`, `OBB`, `Fine-Tuning` görev türleri.
* **JSON Kataloglu Hiperparametreler (`katalog.json`)**: 7 grupta 50+ hiperparametre arama, profil yükleme/kaydetme, çoklu tarama (sweep) ve eğitim öncesi **`Maliyet Hesapla` (Dry-Run)** aracı.

#### Sekme 3: Eğitimlerim & 6'lı KPI Model Karnesi
<div align="center">
  <img src="docs/images/15_evren_isler.png" alt="EVREN Sekme 3: Eğitimlerim ve 6'lı KPI Model Karnesi" width="95%" />
  <p><em>Görsel 9: EVREN AI Sekme 3 — Tarih Gruplu Eğitim Geçmişi, 6'lı KPI Izgarası, Excel Parametre İndirme ve Model Ağırlığı İndirici</em></p>
</div>

* **6'lı KPI Kartları**: `mAP@50`, `mAP@50-95`, `F1-Score`, `Precision`, `Recall` ve `En İyi Tur` metrikleri.
* **Model Karnesi & Hiperparametreler**: Oluşturma tarihi, hedef proje, veri seti sürümü, kullanıcı notları (`Not Ekle / Düzenle`) ve tek tıkla **`Parametreleri İndir (Excel / .xlsx)`**.
* **Ortak Canlı Model İndirici (`CanliIndiriciPenceresi`)**: `Modeli İndir (.pt)` ile hız/ETA göstergeli indirme, yanında otomatik `-sonuçlar.xlsx` ve `-param.xlsx` dosyalarının oluşturulması, `Tekrar Eğit` kısayolu.

#### Sekme 4: Deneylerim, Birebir VS Kıyaslama & Başarı Grafikleri
<div align="center">
  <img src="docs/images/16_evren_deneyler.png" alt="EVREN Sekme 4: Deneylerim ve Birebir VS Kıyaslama" width="95%" />
  <p><em>Görsel 10: EVREN AI Sekme 4 — Proje Ağacı, Şampiyon vs Aday Birebir VS Kıyaslama Kartı ve Başarı Grafikleri</em></p>
</div>

* **Birebir Model Kıyaslaması (VS)**: Deneydeki en iyi iki adayı yan yana getirir; `mAP@50`, `mAP@50-95`, `Precision`, `Recall`, `F1-Score` farklarını (`+0.61% fark`, `★ DAHA İYİ`) ve ağırlıklı zafer skorunu (`2 — 3`) anında hesaplar.
* **Başarı Grafikleri (`matplotlib`)**: 5 metrikli gruplanmış çubuk grafiği (`Metrics Comparison %`) ve eşzamanlı `Epoch mAP@50` öğrenme eğrileri.
* **Kayıtlı Modellerim (Model Registry)**: Sürüm yönetimi, dışa aktarım ve tek tıkla indirme.

---

### 4. Otomasyonlar (Gri Tema) — POYRAZ HEF Dönüştürücü

Eğitilmiş PyTorch (`.pt` veya `.zip`) modellerini kaliteden ödün vermeden **Hailo-8 (26 TOPS)** veya **Hailo-8L (13 TOPS)** NPU donanımları için `.hef` formatına derleyen 5 aşamalı otonom dönüşüm kokpitidir.

<div align="center">
  <img src="docs/images/12_hef_donusturucu.png" alt="POYRAZ HEF Dönüştürücü (PyTorch to Hailo-8 26 TOPS)" width="95%" />
  <p><em>Görsel 11: POYRAZ HEF Dönüştürücü — 5 Aşamalı Otonom Derleme Hattı, 768×576 (4:3) Standardı ve Akıllı Kalibrasyon Seçici</em></p>
</div>

##### 5 Aşamalı Otonom Dönüşüm Hattı (`hef_donusturucu_motor.py`):
1. **`[1/5] PyTorch (.pt) → ONNX`**: Modelin mimarisini (`YOLO11`, `YOLOv8`, `YOLOv10`, `YOLOv9`), sınıf sayısını ve katmanlarını otomatik analiz eder; kamera uyumlu `768×576` (4:3) kod boyutunu Ultralytics export sırasıyla `(576, 768)` sabit ONNX (`opset 11`) olarak dışa aktarır.
2. **`[2/5] ONNX Grafiği Analizi`**: ONNX grafiğini tarayıp YOLO Detect başlığına giren son 6 Conv düğümünü (End-Nodes) ve `cv2`/`cv3` dallarını otomatik tespit eder.
3. **`[3/5] Kalibrasyon Veri Setinin Hazırlanması`**: **Akıllı Çeşitlilik Motoru** ile klasörden veya ZIP arşivinden en çeşitli `256 / 512 / 1024` kareyi seçerek `(N, H, W, 3)` RGB `uint8` `.npy` kalibrasyon paketi oluşturur.
4. **`[4/5] Hailo-8 Model Script (.alls) Üretimi`**: Optimizasyon, sıkıştırma, opsiyonel `Bias Correction`, `16-bit` hassas kutu katmanları ve `Kod İçinde (Varsayılan)` / `HEF Cihaz İçi` NMS seçeneklerine göre `.alls` betiği ve `compile_hef.py` derleyicisini üretir.
5. **`[5/5] Hailo (.hef) Derlemesi`**: Sistemdeki **WSL2 (Ubuntu)**, yerel Linux veya Docker üzerindeki Hailo Dataflow Compiler'ı (DFC) otomatik algılayıp tetikler ve nihai `.hef` dosyasını çıktı klasörüne alır.

---

### 5. Genişletilebilir Modül Yuvaları (Mavi & Mor Tema)

Ana ekrandaki **Veriseti Oluşturma İşlemleri** (*Model Karşılaştır*, *Bölgesel Veri Madencisi*) ve **Eklenecek** kategorileri, `menu_config.json` üzerinden yeni veya güncellenmiş modüllerin tek satırda sisteme bağlanabilmesi için hazır yuva olarak yapılandırılmıştır.

---

## 📂 Modüler Dizin Yapısı ve Kod Tabanı İstatistikleri

ModelGenX v4.1 Premium, **67 Python dosyasında toplam 24.360 satır** temiz ve modüler koddan oluşur (tüm dosyalar `ruff` statik analizinden 0 hata ile geçer):

```plaintext
ModelGenX/
├── analiz/                             # Veri seti sağlık analizi & temizlik (7 dosya · 3.076 satır)
│   ├── benzerlik_motoru.py             # Algısal hash (pHash) benzerlik hesaplayıcısı
│   ├── dataset_saglik.py               # Sağlık analizi, hızlı önizleme & IoU ayıklama arayüzü
│   ├── dataset_saglik_motor.py         # YOLO etiket denetimi & IoU çakışma motoru
│   ├── dataset_saglik_rapor.py         # 5 tematik slayt paketi & PDF rapor üreticisi
│   ├── mukerrer_temizleme.py           # Cloud Temizlik arayüzü & video bazlı tablo
│   └── mukerrer_temizleme_motor.py     # pHash, Laplacian netlik & SSIM temizlik motoru
├── arayuz/                             # Temel GUI altyapısı & pencere yönetimi (10 dosya · 2.456 satır)
│   ├── anasayfa.py                     # v4.1 Premium Dashboard & kategori kartları
│   ├── embedded.py                     # Dinamik panel ve diyalog gömme katmanı
│   ├── menu.py                         # menu_config.json okuyucusu
│   ├── modul_yukleyici.py              # Thread-güvenli önbellekli modül yükleyici
│   ├── panel_host.py                   # Durum koruyucu çoklu görünüm yöneticisi
│   ├── sidebar.py                      # Sol navigasyon menüsü
│   ├── tema.py                         # OLED renk paletleri & 6 kategori teması
│   ├── terminal.py                     # Animasyonlu, gruplamalı, kalıcı JSONL log paneli
│   └── uygulama.py                     # KontrolPaneli ana pencere döngüsü
├── frame_islemleri/                    # Video indirme, kırpma & kare çıkarma (14 dosya · 5.548 satır)
│   ├── frame_cek.py                    # Videodan Frame Çek, kişi kotası & canlı önizleme UI
│   ├── frame_cek_akisi.py              # Thread-güvenli sıralı kare dağıtım orkestratörü
│   ├── frame_cek_motor.py              # OpenCV hızlı kare okuma & boyutlandırma motoru
│   ├── frame_cek_sonuc.py              # Çıktı doğrulama & ZIP paketleme yardımcısı
│   ├── kisi_yonetimi.py                # Ekip kişi kotaları & JSON kalıcılığı
│   ├── split_plani.py                  # Sıralı video kota planlayıcısı
│   ├── video_gecmis_arayuzu.py         # Ortak video geçmişi penceresi & Excel aktarımı
│   ├── video_indir.py                  # 4 kanallı Video İndirici ana arayüzü
│   ├── video_indir_bulut.py            # Açılır Supabase bulut akordiyonu bileşeni
│   ├── video_indir_diyaloglar.py       # Playlist içerik önizleme diyaloğu
│   ├── video_indir_motor.py            # Paralel yt-dlp indirme motoru
│   ├── video_kirp.py                   # Dahili video kırpma arayüzü
│   └── video_kirp_motor.py             # FFmpeg / OpenCV hassas video kesme motoru
├── otomasyonlar/                       # Kenar yapay zeka derleme otomasyonu (3 dosya · 1.633 satır)
│   ├── hef_donusturucu.py              # POYRAZ .pt -> Hailo-8 (.hef) 5 aşamalı kokpit arayüzü
│   └── hef_donusturucu_motor.py        # ONNX export, End-Node tarama, .npy/.alls & WSL2 DFC motoru
├── uygulamalar/                        # Modüler EVREN AI MLOps Platformu (12 dosya · 10.345 satır)
│   ├── evren_api.py                    # EVREN REST API (/api/v1) & parçalı yükleme istemcisi
│   ├── evren_platformu.py              # EvrenPlatformuPaneli ana koordinatör sınıfı
│   └── evren/                          # Domain bazlı ayrıştırılmış EVREN alt paketi
│       ├── deneyler_mixin.py           # Deneyler, Birebir VS Kıyaslama & matplotlib grafikleri
│       ├── egitim_mixin.py             # Model Eğit sekmesi, H200 GPU & hiperparametre kartları
│       ├── isler_mixin.py              # Eğitimlerim sekmesi, 6'lı KPI & Excel karne dışa aktarımı
│       ├── modeller_mixin.py           # Model Havuzu, Fine-Tuning seçici & ağırlık indirici
│       ├── projeler_mixin.py           # Proje yönetimi, API bağlantısı & senkronizasyon
│       ├── veriseti_mixin.py           # Parçalı yükleme, sürümleme, split & ZIP indirici
│       ├── ui_yardimci.py              # Ortak CanliIndiriciPenceresi & KPI kartları
│       ├── sabitler.py                 # Tema sabitleri & katalog yükleyici
│       └── katalog.json                # Hiperparametre grupları & preset tanımları (JSON)
├── ortak/                              # Proje geneli paylaşılan servisler (20 dosya · 1.258 satır)
│   ├── arayuz.py                       # Ortak UI fabrikaları (duz_buton, kart_olustur, etiket, stil_entry)
│   ├── arkaplan.py                     # Güvenli arka plan thread yöneticisi (arkaplanda_calistir)
│   ├── ortak_video_gecmisi.py          # Supabase REST istemcisi & mükerrer kontrolü
│   ├── indirme_servisi.py, ilerleme.py, kaydirma.py, surukle_birak.py
│   ├── dosya.py, gorsel.py, video.py, phash.py, iou.py, config.py
│   └── bildirim.py, guvenli_oturum.py, hata_yonetimi.py, log.py, log_kurulumu.py, sabitler.py
├── docs/images/                        # Güncel v4.1 Premium ekran görüntüleri & uygulama logoları (logo.png, logo.ico)
├── sql/                                # Supabase tablo şeması (ortak_video_gecmisi.sql)
├── menu_config.json                    # Dinamik kategori ve modül yapılandırması
├── requirements.txt                    # Python bağımlılıkları
├── baslat.bat                          # Windows tek tık akıllı başlatıcı
└── baslat.py                           # Python doğrudan başlatıcı (44 satır)
```

---

## ⚙️ Sistem Gereksinimleri

| Bileşen | Minimum | Önerilen |
| :--- | :--- | :--- |
| **İşletim Sistemi** | Windows 10 (64-bit) | Windows 11 (64-bit) + WSL2 (Hailo HEF için) |
| **Python** | Python 3.10 | Python 3.11+ |
| **Harici Araçlar** | `ffmpeg` (PATH içinde) | `ffmpeg` + `deno` / `node` (`yt-dlp` için) + WSL2 Ubuntu (Hailo DFC) |
| **İşlemci (CPU)** | 4 Çekirdek Intel / AMD | 8+ Çekirdek Intel i7 / Ryzen 7 |
| **Bellek (RAM)** | 8 GB RAM | 16 GB – 32 GB RAM |
| **Ekran Kartı (GPU)** | CPU Desteklenir | NVIDIA RTX Serisi (CUDA) veya EVREN H200 Bulut GPU |
| **Depolama** | 2 GB boş alan | 50+ GB NVMe SSD |

---

## 🚀 Kurulum ve Çalıştırma

### 1. Depoyu Klonlayın
```bash
git clone https://github.com/kullanici/ModelGenX.git
cd ModelGenX
```

### 2. Sanal Ortam Oluşturun ve Etkinleştirin
```powershell
python -m venv poyraz.env
.\poyraz.env\Scripts\Activate.ps1
```

### 3. Bağımlılıkları Yükleyin
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```
> **Not:** Video İndirici ve Video Kırpma modüllerinin sorunsuz çalışması için sisteminizde `ffmpeg` kurulu ve `PATH` üzerinde tanımlı olmalıdır.

### 4. Uygulamayı Başlatın
Tek tıkla başlatmak için:
```powershell
.\baslat.bat
```
veya doğrudan Python ile:
```powershell
python baslat.py
```

---

## ☁️ Supabase, EVREN API & Hailo-8 WSL2 Yapılandırması

### 1. Supabase Ortak Video Geçmişi
Ekipçe ortak video takibi için `sql/ortak_video_gecmisi.sql` şemasını Supabase projenizde çalıştırın ve `config.example.json` dosyasını `config.json` olarak kopyalayıp proje URL/anahtar bilgilerinizi (veya `.env` içinde `POYRAZ_SUPABASE_URL` / `POYRAZ_SUPABASE_PUBLISHABLE_KEY`) tanımlayın.

### 2. EVREN AI Platformu (H200 GPU Kümesi)
1. [evren.ssyz.org.tr](https://evren.ssyz.org.tr) üzerinden hesabınıza girip API anahtarınızı oluşturun.
2. ModelGenX'te **EVREN** modülünü açıp üst bağlantı menüsünden anahtarınızı kaydedin. Ayarlar yerel `config_evren.local.json` dosyasında güvenle saklanır.

### 3. POYRAZ HEF Dönüştürücü (WSL2 + Hailo DFC)
1. Windows üzerinde **WSL2 (Ubuntu)** kurulu ve içinde **Hailo Dataflow Compiler (DFC)** sanal ortamı hazır olduğunda modül bunu açılışta otomatik algılar.
2. WSL2 kurulu değilse bile `[1/5]`–`[4/5]` aşamalarını Windows'ta tamamlayarak taşınabilir `.onnx`, kalibrasyon `.npy`, `.alls` ve `compile_hef.py` derleme paketini eksiksiz hazırlar.
