# Alan 36: Filigran, QR/Barkod ve Ekran Görüntüsü Köken Analizi (Sıfır-Token Ön Filtreleme)

## Yönetici Özeti

Kişisel fotoğraf arşivlerinde (Google Photos dışa aktarımları, telefon yedekleri) yalnızca kamera ile çekilmiş anılar değil; biniş kartları, konser/etkinlik biletleri, kargo/alışveriş fişleri, Wi-Fi şifre etiketleri, stok görseller, meme şablonları, yapay zekâ (AIGC) çıktıları ve farklı uygulamalardan alınmış ekran görüntüleri bir arada bulunur. Bu teknik olmayan veya ikincil görselleri doğrudan Büyük Görme-Dil Modeline (VLM) göndermek hem token maliyetini artırır hem de albüm/etiketleme kalitesini düşürür.

Bu araştırma raporu, **sıfır VLM token'ı** harcayarak yerel CPU üzerinde çalıştırılabilecek üç tamamlayıcı köken ve içerik analizi katmanını incelemektedir:
1. **QR / 2D Barkod ve Bilet/Fiş Tespiti:** `zxing-cpp`, `pyzbar` ve OpenCV `WeChatQRCode` karşılaştırması; IATA BCBP (Resolution 792) biniş kartları, Wi-Fi QR (`WIFI:T:...`) ve perakende/fatura barkodlarının deterministik ayrıştırılması.
2. **Filigran, Stok Görsel ve AI Rozeti/Köken Tespiti:** Görünür filigran veri setleri (CLWD, LVW, LOGO-Multi/Full, PITA), görünmez/kriptografik köken sinyalleri (C2PA Content Credentials, SynthID, TikTok VeraDura, WAVES, WMD) ve sosyal medya / meme şablonu kümeleme (ImgFlip, MetaMeme, MemeMatch, SigLIP2+DINOv2).
3. **Ekran Görüntüsü Uygulama Kökeni Adli Analizi (Screenshot Forensics):** PNG chunk imzaları (`iDOT`, `CgBI`, `pHYs`, `iTXt`), JPEG nicemleme tabloları (quantization tables, `Qtable-Analyzer`), cihaz ekran çözünürlüğü/Dynamic Island geometrisi, renk aralığı histogramları ve UI krom (status bar/navigation bar) ayrıştırması.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 QR / 2D Barkod ve Biniş Kartı / Bilet Tespiti

Mobil fotoğraflar ve ekran görüntülerindeki barkodların yerel olarak çözülmesi, görselin `receipt_doc`, `travel_ticket` veya `wifi_share` gibi sınıflara VLM çağrısı yapılmadan atanmasını sağlar.

#### Kütüphane ve Performans Kıyaslaması
2025–2026 tarihli sentetik ve gerçek dünya kıyaslamaları, Python ekosistemindeki başlıca okuyucular arasında belirgin farklar göstermektedir:

| Kütüphane / Motor | Lisans | Desteklenen 2D Sembolojiler | 8.000 Sentetik JPEG (Tam Görsel / Sembol Recall) | 780 Bozulmuş QR Senaryosu (Başarı / Ort. Süre) | Kurulum & Bakım |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`zxing-cpp`** (v3.1.1 / 3.2.1) | Apache 2.0 | QR, Micro QR, rMQR, Aztec, PDF417, Data Matrix, MaxiCode (kısmi) | %48,15 / %49,38 (**14,12 ms/görsel**) | **%93,3** (728/780), 92,8 ms | `pip install zxing-cpp` (nanobind, harici bağımlılık yok, aktif bakım) |
| **`pyzbar`** (v0.1.9 / libzbar 0.10.1) | LGPL-2.1 | Yalnızca QR + 10 adet 1D barkod (**Aztec, PDF417, Data Matrix yok**) | %33,21 / %34,99 (17,96 ms/görsel) | — | Linux/macOS'ta `libzbar0` gerektirir; bakım durgun (2022) |
| **OpenCV `WeChatQRCode`** | Apache 2.0 | Yalnızca QR (CNN tespit + QRSR süper çözünürlük) | — | %87,6 (683/780), **56,1 ms** | `opencv-contrib-python` + 4 Caffe model dosyası |
| **OpenCV `QRCodeDetector`** | Apache 2.0 | Yalnızca QR | — | %51,8 (404/780), 137,6 ms | Ek model yok; yoğun/bozuk QR'da zayıf (>600 karakterde sert düşüş) |
| **Dynamsoft Barcode Reader** | Ticari | 23/24 semboloji | **%83,76 / %84,96** (51,88 ms) | — | Ticari lisans gerektirir |

**Kritik Bulgular:**
* **Format Kapsamı:** `pyzbar` içindeki `libzbar 0.10.1` yalnızca 11 sembolojiyi destekler; havayolu biniş kartları ve tren/etkinlik biletlerinde standart olan **Aztec**, **PDF417** ve **Data Matrix** kodlarını hiç okuyamaz. `zxing-cpp` ise tüm bu matris kodlarını (ISO 24778 Aztec, PDF417, ISO 16022 Data Matrix) tek pakette destekler.
* **Sıfır Yanlış Pozitif (Zero False Positive):** Dynamsoft'un 200 arka plan kontrol görselinde hem `zxing-cpp` hem `pyzbar` %0 yanlış tahmin üretmiştir (`zxing-cpp` precision: %98,93). Bu özellik, ön-filtreleme pipeline'ında kişisel fotoğrafların yanlışlıkla belge sanılmaması açısından kritiktir.
* **Zorlu Koşullarda Hibrit Strateji:** `zxing-cpp` `try_rotate=True`, `try_invert=True`, `try_downscale=True` ve `binarizer=Binarizer.LocalAverage` varsayılanlarıyla gelir; `try_denoise=True` bayrağı özellikle Aztec, Data Matrix ve QR için morfolojik kapatma (closing) uygular. Ancak çok küçük veya perspektif bozulmalı QR kodlarında `WeChatQRCode` (SSD + MobileNetV2 benzeri tespitçi ve QRSR süper çözünürlük CNN'i) tamamlayıcı ikinci aşama olarak yüksek başarı sunar.
* **PDF417 Zorluğu:** iPhone 13 üzerinde yapılan bir PDF417 kıyaslamasında `zxing-cpp` %56,82 (143,8 ms), Google ML Kit %63,64 (64,1 ms) ve Apple Vision %93,18 (33,3 ms) okuma oranına ulaşmıştır. Mobil fotoğraflarda PDF417 için ön işleme (gri tonlama, yerel kontrast artırma / CLAHE ve döndürme) kritik önem taşır.

#### Biniş Kartı (IATA BCBP) ve Wi-Fi QR Ayrıştırma
* **IATA Resolution 792 (BCBP):** Havayolu biniş kartları PDF417, Aztec veya Data Matrix/QR içinde sabit formatlı ASCII payload taşır. Örneğin `M1` öneki ile başlayan (1 bacaklı uçuş: `M1LEOPOLD/EMR EZQ7O92 GVALHRBA ...`) dizgeler `iata` (`jqssun/iata-api`) veya `boarding-pass-kit` (`anomaddev/BoardingPassKit`, Rust/Python PyO3) ile doğrulanarak doğrudan **uçuş tarihi, PNR, kalkış/varış havalimanı kodu ve taşıyıcı** bilgilerine dönüştürülebilir.
* **Wi-Fi QR (`WIFI:`):** ZXing MECARD tabanlı standart (`WIFI:T:WPA;S:<SSID>;P:<PASSWORD>;H:true;;`) Android 10+ ve iOS 11+ tarafından üretilir. `WIFI:` öneki ve `;` ayırıcıları (kaçış karakterleri `\;`, `\\`, `\"`, `\:`) regex ile deterministik olarak yakalanıp görsel doğrudan `wifi_share` / `receipt_doc` olarak etiketlenebilir (ve güvenlik amacıyla şifre ham metni loglara yazılmadan maskelenmelidir).

---

### 1.2 Filigran, Stok Görsel ve AI Rozeti / Köken Tespiti

Kişisel fotoğraf arşivlerindeki "indirilmiş/paylaşılmış gürültü" (stok fotoğraflar, TikTok/CapCut/Instagram indirmeleri, meme'ler ve üretken AI görselleri) üç alt katmanda ele alınmalıdır:

#### Görünür Filigran Tespiti ve Veri Setleri
* **Akademik Veri Setleri:**
  * **CLWD** (*Colored Large-scale Watermark Dataset*, Liu et al. WACV 2021 / WDNet): COCO görüntüleri üzerine rastgele konum ve opaklıkta renkli filigranlar.
  * **LVW** (*Large-scale Visible Watermark*, Cheng et al. 2018): PASCAL VOC 2012 üzerinde 80 farklı filigran (Çince/İngilizce metin, logo) ile 60.000 görüntü.
  * **LOGO-Multi & LOGO-Full** (TIFS 2025, `WendellH/Watermark_dataset_LOGO-Full_Multi`): Her biri 12.000 eğitim / 2.000 test örneği içeren çoklu kısmi ve tam ekran filigran veri setleri.
  * **PITA** (`bastienp/visible-watermark-pita`, Hugging Face): ~19.500 görüntü ile filigran kaldırma yerine doğrudan **filigran tespiti** (logo + metin bounding box) odaklı ilk açık veri setlerinden biri (Open Logo Detection Challenge + COCO).
* **Tespit Mimarileri:** YOLO tabanlı çok dallı adaptif dedektörler (ör. Improved YOLOv3 / Perceptual Attention, mAP 0.981) ve SLBR (*Self-calibrated Localization and Background Refinement*, ACM MM 2021) filigran maskesi lokalizasyonunda standart referanslardır.
* **Pratik AI/Uygulama Rozetleri:** `remove-ai-watermarks` projesi; Google Gemini/Nano Banana parlama ikonu, Meta AI, TikTok `AI-generated` rozeti, CapCut AI, Microsoft AI rozeti, Samsung Galaxy AI alt-sağ/sol etiketleri ve Xiaomi/vivo galeri `AI生成` damgaları için kalibre edilmiş köşe/şablon dedektörleri sunar. Kişisel fotoğraf sınıflandırmasında görselin dört köşesindeki yüksek kontrastlı yarı saydam metin/logo ROI'lerinin taranması stok/sosyal indirmeleri yakalamada düşük maliyetli bir yöntemdir.

#### Görünmez Filigran ve Kriptografik Köken (C2PA & SynthID)
* **C2PA Content Credentials:** `c2pa-python` ve `ai-mark-lint` ile JPEG/PNG/WebP içindeki C2PA manifestosu, IPTC `DigitalSourceType` (`trainedAlgorithmicMedia`) ve `c2pa.ai-disclosure` alanları okunabilir.
* **Gerçek Dünya Kırılganlığı (Kritik Bulgu):** 2026 tarihli iki bağımsız çalışma (Zenodo 22734204 ve arXiv:2608.08129), C2PA meta verisinin WhatsApp aktarımı, Instagram yüklemesi, Canva dışa aktarımı veya ekran görüntüsü alma gibi **ilk sıradan işlemde %99–%100 oranında silindiğini** (sağkalım oranı: %0 / 50 kontrol; manipülasyon sonrası %71,0'dan %0,47'ye düşüş) göstermektedir.
* **Piksel Düzeyinde Görünmez Filigranlar:** Google DeepMind **SynthID** (Google, OpenAI Mayıs 2026 itibarıyla, Apple, Nvidia) ve TikTok **VeraDura** piksel uzayında taşınır ve WhatsApp/Instagram yeniden sıkıştırmasından sağ çıkar. Ancak bu dedektörler kapalı/üreticiye özeldir. Açık literatürde **WAVES** (ICML 2024) sağlamlık kıyaslaması, **WMD** (*WaterMark Detector*, ECCV 2024, arXiv:2403.15955) temiz referans veri seti kullanarak offset learning ile kara-kutu tespit (tek filigran AUC >0,90) ve **WMarkGPT** (ICML 2025) MLLM tabanlı filigran görünürlük/konum değerlendirmesi öne çıkmaktadır. Ayrıca `Rinne414/SynthID-detector` çalışması, statik piksel korelasyon şablonlarının yeni/görülmemiş AI görsellerine genelleşemediğini (0/33 held-out), buna karşılık **CLIP + doğrusal prob (linear probe)** yaklaşımının görülmemiş üreticilere ~0,99 AUC ile genelleştiğini raporlamaktadır.

#### Sosyal Medya ve Meme Şablonu Tespiti
* **Yarı-Açık Küme (Semi-Open-Set) Gerçeği:** arXiv:2408.08126v2 (1,1M görsel + 1.704 ImgFlip şablonu) çalışması, sosyal medyadaki meme paylaşımlarının yalnızca %21'inin bilinen şablonlara uyduğunu, %58'inin şablonsuz meme, %21'inin ise hiç meme olmadığını göstermektedir.
* **Temsil ve Kümeleme:**
  * **Algısal Hash (pHash / dHash):** Hızlıdır ancak metin bindirme (overlay) ve kırpmaya karşı hassastır.
  * **SigLIP2 + DINOv2 Birleşimi** ve **MetaMeme** (NAACL 2025 SRW, 274.748 meme / 2.059 şablon) / **MemeMatch** (ICWSM 2026, ~1M meme): Yerel metin (OCR) ve küresel görsel şablon (DINOv2/CLIP embedding) bağlamını ayırarak hem bilinen şablonları hem de tekrarlayan viral görselleri ayırır. ICWSM 2025 (`tygobl/meme-clustering`) ise ön-tanımlı veritabanı olmadan çok boyutlu benzerlikle meme kümeleme sunar.

---

### 1.3 Ekran Görüntüsü Uygulama Kökeni Adli Analizi (Screenshot Forensics)

Ekran görüntüsü ile kamera fotoğrafını (ve ekran görüntüsünün hangi işletim sistemi / uygulamadan alındığını) ayırmak için dosya kapsayıcı (container) adli analizi ile piksel/UI istatistikleri birlikte kullanılmalıdır.

#### PNG Chunk Adli Analizi (Dosyayı Çözmeden / Milisaniye Altı)
Bir PNG dosyası IHDR, IDAT ve IEND dışında kritik ve yardımcı (ancak dosya başlığında okunabilen) chunk'lar taşır:
* **`iDOT` (Apple Özel Chunk):** iOS ve macOS ekran görüntülerinde düzenli olarak bulunur (`forensic_metadata.py` ve Jake Kara'nın PNG analizi). PNG standardında yer almayan bu chunk, dosyanın Apple ekran yakalama hattından çıktığının çok güçlü bir göstergesidir.
* **`CgBI` (Apple Optimize PNG):** iOS cihaz içi optimize PNG'lerde `IHDR`'den bile önce gelir, piksel sırasını BGRA'ya çevirir ve standart zlib başlığını atlar.
* **`pHYs` (Fiziksel Piksel Yoğunluğu):** 2835 piksel/metre (~72 DPI) ekran görüntülerinde ve web grafiklerinde sık görülürken tarayıcı/baskı belgelerinde 11811 (~300 DPI) görülür.
* **`tEXt` / `iTXt` / `zTXt` ve `eXIf`:** Android üreticileri (ör. Pixel) ekran görüntüsünde genellikle EXIF yazmaz ancak dosya adına (`Screenshot_YYYYMMDD-HHMMSS_AppName.png`, Android 12+) doğrudan kaynak uygulamayı yazar. Samsung gibi üreticiler JPEG ekran görüntüsü seçeneğinde `EXIF:Software` alanı üretebilir. `iTXt` içinde `XML:com.adobe.xmp` veya `Software` anahtarları da uygulama izi taşır.

#### JPEG Nicemleme Tabloları (Quantization Tables) ve Yeniden Sıkıştırma
* **Kamera vs. Uygulama İmzası:** Mullan et al. (DFRWS EU 2019, *Digital Investigation* 28) ve Mullan et al. (2020, *Forensic Science International*, Open-Set Source Grouping) çalışmaları, akıllı telefonlarda JPEG nicemleme tablolarının (64 elemanlı Luminance + 64 elemanlı Chrominance matrisleri) donanımdan çok **işletim sistemi sürümünü ve kullanılan uygulamayı** (ör. Camera+, Snapseed) yüksek doğrulukla parmak izlediğini göstermiştir. Buna karşın Instagram ve Flickr gibi platformlar agresif yeniden sıkıştırma ile jenerik tablolar kullandığından, jenerik/düşük kaliteli nicemleme tabloları görselin bir sosyal medya indirmesi veya yeniden kodlanmış ekran görüntüsü olduğuna işaret eder.
* **Açık Araçlar ve Veri Setleri:** `Qtable-Analyzer` (`gabrielerandazzo/Qtable-Analyzer`) Pillow üzerinden luma/chroma tablolarını çıkarıp L1 mesafesiyle imza eşleştirir. **FloreView** (2023, 46 akıllı telefon, 9.000+ medya) ve **VISION** (34.427 görsel, Facebook/YouTube/WhatsApp versiyonları dahil) veri setleri sosyal medya yeniden sıkıştırma etkilerini modellemek için standarttır.

#### Ekran Çözünürlüğü, Dynamic Island / Çentik ve UI Krom Tespiti
* **Kesin Cihaz Çözünürlük Tabloları:** Fiziksel bir iPhone ekran görüntüsü tam dikdörtgendir; donanımsal Dynamic Island veya çentik (notch) bitmap'te siyah delik açmaz (yalnızca Live Activity aktifken yazılım UI'ı olarak çizilir). Buna karşın piksel boyutları doğrudan cihaz sınıfını ele verir:
  * Dynamic Island (Orta): `1179×2556`, `1206×2622`
  * Dynamic Island (Büyük): `1260×2736`, `1290×2796`, `1320×2868`
  * Face ID (Orta/Büyük): `1080×2340`, `1125×2436`, `1170×2532`, `1242×2688`, `1284×2778`
  * Android tipik ekranlar: `1080×2400`, `1080×2340`, `1440×3088`
* **Status Bar ve Navigation Bar Bant Analizi:** Android ve iOS ekran görüntülerinin en üst ~%4–%7'lik şeridinde saat, pil, sinyal ikonları (monokrom veya yüksek kontrastlı küçük glifler üzerinde tekdüze arka plan) ve alt ~%3–%5'inde gezinme çubuğu (home indicator çizgisi veya 3 buton) yer alır. DOSUD (ACM TOSEM 2026) çalışması, bu bantların uygulama içeriğinden bağımsız sabit gürültü taşıdığını doğrulamakta ve üst/alt kırpma ile ayrıştırılabileceğini göstermektedir.
* **Renk Aralığı Histogramı (Colour-Range Histogram) ve Çoklu Renk Uzayı:**
  * *Informatica* (2020) çalışması, bilgisayar üretimi / UI görsellerinde (CGI/ekran görüntüsü) belirli bir referans RGB rengine yakın piksel oranının çok yüksek ve yatay seyrettiğini (Grup 1 tam eşleşme %69,8, Grup 2 ±10 tolerans %92,9), doğal kamera fotoğraflarında ise sensör gürültüsü ve aydınlatma gradyanları nedeniyle Grup 1'de %31,1'de kalıp Grup 2'de %82,6'ya sıçradığını kanıtlamıştır (%81,6 CGI / %87,0 NI doğruluğu).
  * Derin öğrenme tarafında **Multi-Colorspace EfficientNet** (RGB + LCH + HSV, %89,38 doğruluk) ve **Multi-Colorspace Enriched ViT** (RGB + YCbCr, %94,25 doğruluk) JPEG sıkıştırmasına karşı dayanıklı sınıflandırma sunar.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut projemizde sıfır-token ön-filtreleme mimarisi halihazırda sağlam bir temel üzerine kuruludur:

1. **`src/vision_analyzer.py` — `detect_zero_token_noise(row, config)`:**
   * Sırasıyla `server_index_prefilter` (`server_noise_hint in {"screenshot", "receipt_doc"}`), `filename_prefilter` (`is_unambiguous_screenshot_filename`), `aspect_prefilter` ve `blur_prefilter` adımlarını çalıştırır.
   * **Mevcut Kısıtlamalar:**
     * `aspect_prefilter` yalnızca `geo_lat is None` ve `2.04 <= aspect <= 2.42` aralığında çalışır ve sadece `(is_messaging or is_png)` koşulunu kontrol eder. Eski cihaz oranları (16:9 = 1.78, iPad 4:3 = 1.33), WhatsApp/Instagram'dan kırpılmış veya JPEG'e dönüştürülmüş ekran görüntüleri bu filtreden kaçar.
     * `receipt_doc` sınıfı şu an yalnızca Google Photos sunucu indeksine (`server_noise_hint`) bağımlıdır; yerel bir barkod/QR okuyucu veya belge sınıflandırıcı yoktur.
     * Filigranlı stok görseller, meme'ler veya AIGC rozetli görseller için herhangi bir yerel ön-filtre mevcut değildir; tümü VLM'e gitmektedir.

2. **`src/contact_sheet.py` — `compute_ui_flatness_ratio(image_path, diff_threshold=2.0)`:**
   * Komşu gri tonlama pikselleri arasındaki mutlak farkı (`<= 2.0`) ölçerek UI/sohbet arka planı düzlüğünü hesaplar.
   * **Literatürle Örtüşme:** Bu metrik, *Informatica* (2020) çalışmasındaki "tam/yakın renk kümeleme" ilkesinin yerel uzamsal türev versiyonudur. Ancak bir ekran görüntüsü karanlık bir tam ekran fotoğrafı gösteriyorsa veya tam tersi sade gökyüzü/duvar içeren bir kamera fotoğrafıysa tek başına yanılabilir; üst/alt status-bar bandı düzlüğü ve PNG `iDOT`/`pHYs` chunk sinyalleriyle birleştirildiğinde keskinliği dramatik biçimde artar.

3. **`src/config.py` (`VisionConfig`):**
   * `enable_filename_prefilter`, `enable_screen_aspect_prefilter`, `screen_aspect_ui_flatness_threshold` (0.22) ve `enable_blur_prefilter` bayrakları yeni modüler ön-filtrelerin (ör. `enable_barcode_prefilter`, `enable_container_forensics_prefilter`) aynı mimariyle eklenmesine doğrudan uygundur.

---

## 3. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 — Hemen Uygulanabilir, Sıfır GPU / Düşük Bağımlılık Kazanımları

1. **`zxing-cpp` ile Sıfır-Token Barkod/Bilet/Wi-Fi Ön-Filtresi (`enable_barcode_prefilter`):**
   * `detect_zero_token_noise` içine (veya `blur_prefilter` öncesine) `zxingcpp.read_barcodes()` entegre edilmelidir (`pip install zxing-cpp`, ~14 ms/görsel, harici C kütüphanesi gerektirmez).
   * **Sınıflandırma Kuralları:**
     * `WIFI:T:` öneki → `wifi_share` (veya `receipt_doc` altında alt etiket); VLM'e göndermeden arşivle/gizle.
     * `Aztec` / `PDF417` / `DataMatrix` + `M1` IATA BCBP deseni → `travel_ticket` / `receipt_doc` (PNR/uçuş kodu yerel regex ile çıkarılabilir).
     * `EAN_13` / `UPC_A` / `Code128` + yüksek UI düzlüğü veya belge en-boy oranı → `receipt_doc` (fiş/fatura/kargo etiketi).
   * **Koruma:** Kişisel bir fotoğrafın arka planında küçük bir QR kod (ör. kafe masası) olması ihtimaline karşı, tespit edilen barkodun görsel alanına oranı (`bbox_area / image_area`) veya sayısı kontrol edilmeli; yalnızca barkod alanı anlamlı büyüklükteyse veya görsel yüksek UI/kağıt düzlüğüne sahipse VLM atlanmalıdır.

2. **PNG Chunk ve Cihaz Ekran Çözünürlüğü Adli Analizi:**
   * Görseli piksel olarak açmadan önce yalnızca ilk birkaç KB başlığı okuyarak `iDOT` veya `CgBI` chunk'ı tespit edildiğinde `screenshot` (Apple cihaz) güven skorunu yükselt.
   * `aspect_prefilter` içindeki `2.04 <= aspect <= 2.42` aralığına ek olarak, bilinen tam ekran cihaz çözünürlük setini (ör. `1179x2556`, `1290x2796`, `1080x2400`, `1080x2340`, `750x1334`, `1170x2532` vb.) doğrudan eşleştir.
   * `compute_ui_flatness_ratio` fonksiyonuna ek olarak **üst %6 ve alt %5 şerit (status bar / nav bar) düzlüğü** hesaplanmalı: tam ekran fotoğrafında gökyüzü/zemin değişkendir, oysa ekran görüntüsünde üst şerit tekdüze arka plan + keskin ikon kenarları (yüksek kenar yoğunluğu + yüksek arka plan düzlüğü) gösterir.

### P1 — Orta Vadeli İyileştirmeler (Uygulama Kökeni ve AI/Stok Tespiti)

3. **Ekran Görüntüsü Uygulama Kökeni (App-Origin) Çıkarımı:**
   * Android `Screenshot_YYYYMMDD-HHMMSS_<AppName>.png` dosya adı deseninden uygulama adını (`WhatsApp`, `Instagram`, `Chrome`, `Garanti`, `X` vb.) regex ile çıkarıp `app_origin` meta verisi olarak kaydetmek; böylece bankacılık/finans ekran görüntülerini doğrudan `receipt_doc` veya `sensitive_screen` olarak ayırmak.
   * **Renk Aralığı Histogramı + Üst/Alt Bant Renk Profili:** WhatsApp (koyu yeşil/koyu gri baloncuklar), X/Twitter (tam siyah `#000000` veya tam beyaz `#FFFFFF` + mavi aksan), Instagram (beyaz/siyah şerit + alt navigasyon) gibi uygulamaların üst/alt UI krom renk imzalarını hafif bir karar ağacıyla sınıflandırmak.

4. **JPEG Nicemleme Tablosu ve C2PA/XMP Köken Taraması:**
   * Pillow `img.quantization` sözlüğünden luma/chroma nicemleme tablolarını okuyarak; EXIF kamera bilgisi (`Make`, `Model`, `ExposureTime`, `FNumber`) olmayan ve jenerik sosyal medya/tarayıcı nicemleme tablosu taşıyan JPEG'leri "sosyal medya indirmesi / yeniden kodlanmış görsel" adayı olarak işaretlemek.
   * `c2pa-python` veya hafif XMP/IPTC taramasıyla `DigitalSourceType=trainedAlgorithmicMedia` etiketli AI görsellerini VLM token'ı harcamadan `ai_generated` olarak etiketlemek.

### P2 — Uzun Vadeli Araştırma ve Çoklu-Modal Genişleme

5. **OpenCV `WeChatQRCode` Yedek (Fallback) Hattı:**
   * `zxing-cpp`'nin okuyamadığı, ancak kenar yoğunluğu ve bulucu desen (finder pattern) adayları barındıran bulanık/perspektifli bilet fotoğrafları için isteğe bağlı `WeChatQRCode` ikinci geçişi.
6. **Görünür Filigran ve Meme Kümeleme:**
   * PITA / LOGO-Multi üzerinde eğitilmiş hafif bir YOLO-nano modeliyle stok filigranlarını tespit etme; DINOv2 / SigLIP2 embedding'leri ile tekrarlayan meme şablonlarını ve WhatsApp/Telegram çıkartma/indirme gürültüsünü otomatik gruplama.

---

## 4. Kaynaklar ve Referanslar

| Başlık | URL |
| :--- | :--- |
| Python Barcode Library Benchmark: ZXing-C++ vs PyZBar vs Dynamsoft on 8,000 Images | https://www.dynamsoft.com/codepool/python-zxing-zbar-barcode.html |
| ZXing-C++ Official Repository & Python Bindings | https://github.com/zxing-cpp/zxing-cpp |
| zxing-cpp · PyPI | https://pypi.org/project/zxing-cpp |
| python-qrcode-synthetic-benchmark (zxing-cpp vs WeChatQRCode vs OpenCV QR) | https://github.com/Kazuhito00/python-qrcode-synthetic-benchmark |
| OpenCV WeChatQRCode Module README | https://github.com/opencv/opencv_contrib/blob/master/modules/wechat_qrcode/README.md |
| PDF417 Barcode Scanner SDK Benchmark: Accuracy and Speed Compared | https://www.dynamsoft.com/codepool/pdf417-reading-benchmark-and-comparison.html |
| IATA Bar Coded Boarding Pass (BCBP) Implementation Guide v7 | http://www.iata.org/contentassets/1dccc9ed041b4f3bbdcf8ee8682e75c4/2021_03_02-bcbp-implementation-guide-version-7-.pdf |
| iata-api: Python Library for IATA BCBP (Resolution 792) | https://github.com/jqssun/iata-api |
| BoardingPassKit: IATA 2D Boarding Pass Parser (Swift/Node/Rust/Python) | https://github.com/anomaddev/BoardingPassKit |
| WiFi QR Code Decoder Python Tutorial & Format Specification | https://wifiqrscan.com/guide/qr-code-decoder-python-tutorial |
| The WIFI: QR Code Format, Explained | https://lunchboxhands.com/blog/wifi-qr-code-format-explained |
| Awesome-Visible-Watermark-Removal (Datasets: CLWD, LVW, LOGO) | https://github.com/bcmi/Awesome-Visible-Watermark-Removal |
| WendellH/Watermark_dataset_LOGO-Full_Multi (TIFS 2025) | https://huggingface.co/datasets/WendellH/Watermark_dataset_LOGO-Full_Multi |
| bastienp/visible-watermark-pita (PITA Visible Watermark Detection Dataset) | https://huggingface.co/datasets/bastienp/visible-watermark-pita |
| Detection and Removal of Visible Watermarks Combined with Perceptual Attention (ACM) | https://dl.acm.org/doi/fullHtml/10.1145/3548608.3559273 |
| Finding needles in a haystack: A Black-Box Approach to Invisible Watermark Detection (ECCV 2024) | https://arxiv.org/html/2403.15955v3 |
| WAVES: Benchmarking the Robustness of Image Watermarks (ICML 2024) | http://proceedings.mlr.press/v235/an24a.html |
| WMarkGPT: Watermarked Image Understanding via MLLMs (ICML 2025) | https://proceedings.mlr.press/v267/tan25f.html |
| A Real-World Robustness Evaluation of AI-Image Provenance: C2PA vs SynthID | https://zenodo.org/records/22734204 |
| Understanding Security and Privacy Perceptions of Content Creators Regarding AI Labels | https://arxiv.org/html/2608.08129 |
| ai-mark-lint: Machine-Readable AI-Content Marks (C2PA, IPTC, AIGC) | https://github.com/easybytehub/ai-mark-lint |
| remove-ai-watermarks (Visible AI Badges & Forensic PNG/JPEG Metadata) | https://github.com/wiltodelta/remove-ai-watermarks |
| SynthID-detector (CLIP Linear Probe vs Watermark Templates) | https://github.com/Rinne414/SynthID-detector |
| Meme Template Identification in the Wild: Semi-Open-Set Recognition | https://arxiv.org/html/2408.08126v2 |
| MetaMeme: A Dataset for Meme Template and Meta-Category Classification (NAACL 2025) | https://aclanthology.org/2025.naacl-srw.35.pdf |
| Clustering Internet Memes Through Template Matching (ICWSM 2025) | https://arxiv.org/html/2505.00056 |
| MemeMatch: Dual-Context Multimodal Dataset and Retrieval System (ICWSM 2026) | https://ojs.aaai.org/index.php/ICWSM/article/download/42785/50345/46886 |
| Forensic Source Identification using JPEG Image Headers: The Case of Smartphones (DFRWS 2019) | https://www.sciencedirect.com/science/article/pii/S174228761930026X |
| Towards Open-Set Forensic Source Grouping on JPEG Header Information (FSI 2020) | https://faui1-files.cs.fau.de/public/publications/mmsec/2020-Mullan-OSCI.pdf |
| Qtable-Analyzer: JPEG Quantization Table Forensic Tool | https://github.com/gabrielerandazzo/Qtable-Analyzer |
| FloreView: An Image and Video Dataset for Forensic Analysis | https://flore.unifi.it/retrieve/42787c75-3dd2-42c6-ba2a-988377190e6e/FloreView_An_Image_and_Video_Dataset_for_Forensic_Analysis.pdf |
| Apple Screenshot PNGs Contain Non-Standard Chunk (iDOT) | https://jakekara.com/blog/2016/12/11/png-explorations |
| PNG CgBI Format - The Apple Wiki | https://theapplewiki.com/wiki/PNG_CgBI_Format |
| Do Screenshots Have Metadata? What Phones and Laptops Record | https://toolfiddle.com/blog/exif-viewer/do-screenshots-have-metadata |
| App Store Screenshot Sizes 2026: iPhone, iPad, Google Play | https://asogauge.com/blog/app-store-screenshot-sizes |
| Dynamic Island in App Store Screenshots | https://appshotmaker.com/en/articles/app-store-screenshot-dynamic-island-mask |
| Colour-Range Histogram Technique for Automatic Image Source Detection (Informatica 2020) | https://www.informatica.si/index.php/informatica/article/view/2601 |
| Multi-Colorspace Enriched Vision Transformer for Natural vs CG Images | https://arxiv.org/html/2308.07279v2 |
| Detecting Outdated Screenshot from GUI Document (DOSUD, ACM TOSEM 2026) | https://dl.acm.org/doi/10.1145/3750041 |
