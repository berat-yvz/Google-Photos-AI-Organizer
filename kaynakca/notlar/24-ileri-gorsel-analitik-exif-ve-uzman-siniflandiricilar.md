# İleri Görsel Analitik, EXIF Pozlama Alışkanlıkları ve Uzman Alan Sınıflandırıcıları

Bu doküman, **Google-Photos-AI-Organizer** projesinin mevcut zaman-mekân ve temel görüntü analizi hattını (`lcxiM`, `EWgK9e`, dHash, Laplacian keskinlik, Gemini Vision kontakt sayfaları) bir üst seviyeye taşıyarak; **fotoğrafçı çekim alışkanlıkları (EXIF/kamera/lens analitiği)**, **renk paleti ve güneş açısı tabanlı estetik profilleme** ve **uzmanlaşmış alan alt-sınıflandırıcıları (anıt, evcil hayvan ırkı, bitki/kuş/doğa türleri)** konularında akademik ve mühendislik referanslarını derler.

Amaç, "Gezi", "Doğa" veya "Evcil Hayvan" gibi jenerik albüm başlıklarını ve sıradan gruplamaları **yüksek çözünürlüklü semantik bağlama** (ör. *"Altın Saat – Galata Kulesi"*, *"Golden Retriever – Park Günleri"*, *"50mm f/1.8 Portre Seçkisi"*) dönüştürmek ve kullanıcıya kişisel fotoğrafçılık profilini sunmaktır.

---

## 1. Kamera, Lens ve EXIF Pozlama Analitiği (Çekim Alışkanlıkları)

### 1.1. Pozlama Üçgeni ve $\text{EV}_{100}$ İle Sahne Parlaklığı Modellemesi
Fotoğrafçının çekim koşullarını ve donanım tercihlerini tek bir fiziksel ölçeğe indirgemek için **Pozlama Değeri (Exposure Value – EV)** standardı kullanılır. Diyafram ($N$, f-number), enstantane süresi ($t$, saniye) ve sensör hassasiyeti ($\text{ISO}$) şu temel denklemlerle birleştirilir:

$$\text{EV} = \log_2\left(\frac{N^2}{t}\right)$$

$$\text{EV}_{100} = \text{EV} - \log_2\left(\frac{\text{ISO}}{100}\right) = \log_2\left(\frac{N^2}{t}\right) - \log_2\left(\frac{\text{ISO}}{100}\right)$$

$\text{EV}_{100}$ değeri, farklı kamera ve lens kombinasyonlarıyla çekilen fotoğrafların **sahne aydınlatma şiddetini** ISO-bağımsız biçimde karşılaştırmayı sağlar:
- **$\text{EV}_{100} \ge 14$**: Parlak güneş ışığı (açık hava gündüz, sahil, kar).
- **$\text{EV}_{100} \in [11, 13]$**: Bulutlu gündüz / açık gölge (dış mekan yürüyüşleri).
- **$\text{EV}_{100} \in [8, 10]$**: Alacakaranlık, gün doğumu/batımı veya çok aydınlık iç mekan.
- **$\text{EV}_{100} \in [4, 7]$**: Standart ev/ofis/restoran iç mekanları.
- **$\text{EV}_{100} < 4$**: Gece sokak fotoğrafçılığı, konser, mum ışığı veya astrofotoğrafçılık.

**Analitik Çıkarımlar:**
- **El Titremesi / Hareket Bulanıklığı Riski:** Enstantane süresi $t > \frac{1}{\text{FocalLengthIn35mm}}$ (reciprocal rule) kuralını aşıyorsa (`1/30s` ile `200mm` çekim gibi), yerel `sharpness_score` düşüklüğünün optik odak hatasından değil *hareket bulanıklığından* kaynaklandığı tespit edilebilir.
- **Odak Uzaklığı Dağılımı (`FocalLengthIn35mmFormat`):**
  - **$< 24\text{ mm}$:** Ultra-geniş açı (mimari, manzara, iç mekan).
  - **$24\text{--}35\text{ mm}$:** Sokak, belgesel, günlük yaşam.
  - **$50\text{--}85\text{ mm}$:** Portre ve izole konu kompozisyonları.
  - **$> 100\text{ mm}$:** Telefoto (yaban hayatı, spor, konser, detay sıkıştırma).

### 1.2. Google Photos RPC (`lcxiM` / `EWgK9e` / `fDcn4b`), Takeout JSON ve Yerel EXIF Karşılaştırması

Mevcut kod tabanımızda `src/gphotos_rpc.py` içindeki `parse_library_item` (`lcxiM`) ve `parse_bulk_media_info` (`EWgK9e`) yalnızca zaman damgası, dosya adı, boyut, konum ve medya türünü çeker. Kamera üreticisi, lens ve pozlama üçgeni verileri farklı kaynaklarda farklı kapsamlarla bulunur:

| Veri Kaynağı | Erişim Yöntemi | Kamera Make/Model | Lens & 35mm Odak | Pozlama (`FNumber`, `ExposureTime`, `ISO`) | Toplu Çekim Maliyeti | Notlar |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- |
| **Google Photos `lcxiM`** | Sayfalı timeline RPC (500 öğe/istek) | Yok | Yok | Yok | Çok düşük | Mevcut `src/gphotos_rpc.py` temel tarama katmanı |
| **Google Photos `EWgK9e`** | Toplu metadata RPC (500 anahtar/istek) | Yok | Yok | Yok | Düşük | `file_name`, `description_full`, `size_bytes`, `timestamp` döndürür |
| **Google Photos `fDcn4b`** | Tekil genişletilmiş öğe RPC (`getItemInfoExt`) | Var (`cameraInfo`) | Kısmi | Kısmi / Arayüz özeti | Yüksek (öğe başı 1 RPC) | Yalnızca seçili/temsilci fotoğraflar (`is_burst_rep = 1`) için çağrılabilir |
| **Google Takeout JSON** | `.supplemental-metadata.json` (2024+ adlandırma) | Yok (yalnızca `googlePhotosOrigin.mobileUpload.deviceType`) | Yok | Yok | Sıfır (yerel dosya) | `photoTakenTime`, `geoData`, `geoDataExif`, `description` taşır |
| **Yerel Orijinal Dosya EXIF** | `ExifTool`, `Pillow` / `piexif` | Tam (`Make`, `Model`) | Tam (`LensModel`, `FocalLength`, `FocalLengthIn35mmFormat`) | Tam (`FNumber`, `ExposureTime`, `ISOSpeedRatings`, `ExposureBiasValue`, `Flash`, `ExposureProgram`) | Çok düşük (yerel I/O) | Google Photos'tan *Original* kalitede indirilen dosyalarda korunur; sosyal medya/WhatsApp kopyalarında silinmiş olabilir |

> [!IMPORTANT]
> Google Photos web arayüzünde kullanıcı tarih veya konumu manuel düzenlediğinde bu değişiklik orijinal dosyanın EXIF bloğuna yazılmaz, Google'ın kendi veritabanında tutulur ve Takeout sırasında `.supplemental-metadata.json` yan dosyasına aktarılır. Buna karşılık kamera/lens/pozlama bilgileri (`Make`, `Model`, `FNumber`, `ISO`) yalnızca orijinal medya dosyasında (veya tekil `fDcn4b` / Google Photos Library API `mediaMetadata.photo` yanıtında) tam olarak yer alır.

---

## 2. Görsel Renk Paleti, Mevsimsel Aydınlatma ve Kompozisyon Tabanlı Estetik Profilleme

### 2.1. CIELAB Renk Uzayı ve K-Means ile Dominant & Belirgin Renk Çıkarımı
Ham RGB/sRGB uzayında Öklid uzaklığı insan görsel algısıyla uyumlu değildir; bu nedenle piksellerin **CIE $L^*a^*b^*$ (CIELAB)** uzayına dönüştürülmesi gerekir:
1. **Dönüşüm Zinciri:** $\text{sRGB} \rightarrow \text{Lineer sRGB} \rightarrow \text{CIE XYZ (D65 standart aydınlatıcı)} \rightarrow \text{CIELAB } (L^*, a^*, b^*)$.
2. **Kümeleme ve Algısal Fark ($\Delta E$):** Küçültülmüş görsel (ör. $128 \times 128$) üzerinde `k-means++` ($k \in [5, 16]$) uygulanır. Birbirine çok yakın kümeler **CIE94** veya **CIEDE2000** ($\Delta E_{00} < \text{eşik}$, JND $\approx 1$) metriğiyle birleştirilir.
3. **Sınır Artefaktı ve Belirginlik (Saliency) Filtrelemesi:** Siyah/beyaz çerçeveli ekran görüntülerini veya geniş tekdüze gökyüzü/duvar alanlarını baskın sanmamak için:
   - Görselin dış %5–10 sınır pikselleri elenir veya ağırlığı düşürülür.
   - Kroma ($C^* = \sqrt{a^{*2} + b^{*2}}$) ve görsel belirginlik (spectral residual saliency haritası) ile ağırlıklandırılarak yalnızca *alan olarak büyük* değil, *estetik olarak dikkat çekici* paletler çıkarılır.
4. **Mevsimsel & Duygusal Etiketleme:** $L^*$ (parlaklık), $a^*$ (kırmızı-yeşil) ve $b^*$ (sarı-mavi) dağılımları üzerinden albümlere *"Sıcak Pastel / Sonbahar Tonları"*, *"Yüksek Kontrastlı Gece Neonları"*, *"Soğuk Kış Mavisi"* gibi estetik etiketler üretilebilir.

### 2.2. `(lat, lon, timestamp)` Üzerinden Güneş Yüksekliği, Altın Saat ve Mavi Saat Hesabı
Mevcut `photos` tablomuzdaki `geo_lat`, `geo_lon`, `taken_at_ms` ve `timezone_offset_ms` sütunları, hiçbir harici API çağrısı yapmadan her fotoğraf için **Güneş Yüksekliği (Solar Elevation)** ve **Azimut (Solar Azimuth)** hesaplamaya yeterlidir:

- **Astronomik / Fotovoltaik Referans (`pvlib.solarposition`):** Reda & Andreas (2004) tarafından geliştirilen **NREL Solar Position Algorithm (SPA)**, 2000 BCE – 6000 CE aralığında $\pm 0.0003^\circ$ hassasiyetle güneş zenit/yükseklik ve azimut açılarını hesaplar (atmosferik kırılma düzeltmesi dahil).
- **Fotoğrafçılık Standardı (`astral` kütüphanesi / PhotoPills tanımı):**
  - **Mavi Saat (Blue Hour):** Güneş yüksekliği $\alpha \in [-6^\circ, -4^\circ]$ (ufkun $4^\circ$ ile $6^\circ$ altı; soğuk kobalt gökyüzü + sıcak yapay şehir ışıkları dengesi).
  - **Altın Saat (Golden Hour):** Güneş yüksekliği $\alpha \in [-4^\circ, +6^\circ]$ (ufkun $4^\circ$ altından $6^\circ$ üstüne kadar; düşük açılı sıcak, yumuşak gölgeli ışık).
  - **Sert Öğle Işığı (Harsh Midday):** $\alpha > 35^\circ$ (yüksek kontrast, kısa gölgeler).
  - **Gece / Astronomik Alacakaranlık:** $\alpha < -12^\circ$ veya $\alpha < -18^\circ$.

> [!TIP]
> Güneş yüksekliği $\alpha$, `taken_at_ms` (UTC epoch) ve `(geo_lat, geo_lon)` bilindiğinde yerel saat dilimi hatalarından bağımsız olarak deterministik hesaplanır. Bu sayede `primary_domain = 'landscape'` veya `'travel'` olan bir albüm, yalnızca tarih/yer yerine *"Kapadokya – Altın Saat Balonları"* veya *"İstanbul Boğazı Mavi Saat"* olarak adlandırılabilir.

### 2.3. Kompozisyon, Estetik Kalite (NIMA) ve Çekim Ölçeği (Shot Scale) Profilleme
Kullanıcının kişisel estetik profilini oluşturmak için üç tamamlayıcı görsel sinyal birleştirilebilir:

1. **Estetik Kalite Puanı — NIMA (*Neural Image Assessment*, Talebi & Milanfar, IEEE TIP 2018):**
   - İkili (iyi/kötü) sınıflandırma yerine AVA veri seti üzerinden **1–10 arası insan puan dağılımını** Earth Mover's Distance (EMD) kaybıyla tahmin eder.
   - Hem teknik kaliteyi (gürültü, bulanıklık) hem estetik çekiciliği ölçer; burst gruplarında (`assign_burst_groups`) mevcut `compute_laplacian_sharpness` metriğinin yanında en estetik temsilci kareyi seçmek için ideal bir sıralama sinyalidir.
2. **Üçler Kuralı (Rule-of-Thirds) vs. Merkezî Belirginlik (Salient-Centeredness):**
   - Liu et al. (2010) formülasyonunda, belirgin nesnenin ($S_i$) dört güç noktasına ($G_j$) veya üçler çizgilerine ($R_j$) olan normalize uzaklığı Gauss çekirdeğiyle ($\sigma \approx 0.17$) puanlanır.
   - Güncel araştırmalar (*Salient-Centeredness and Saliency Size in Computational Aesthetics*, ACM TAP 2023), tek baskın nesneli portre/ürün karelerinde izleyicinin çoğu zaman **merkezî yerleşim + dengeli negatif alan (border)** tercih ettiğini, üçler kuralının ise çoklu/manzara kompozisyonlarında daha geçerli olduğunu göstermiştir.
3. **Çekim Ölçeği (Shot Scale — MovieNet / MovieShots Taksonomisi, Rao et al. ECCV 2020):**
   - Sinematografik ölçek 5 sınıfa ayrılır: **Extreme Close-up (ECS)** (göz/detay), **Close-up (CS)** (yüz/el), **Medium Shot (MS)** (diz/bel üstü), **Full Shot (FS)** (tam vücut), **Long Shot (LS)** (geniş mekan/manzara).
   - MovieCLIP (WACV 2023) ve benzeri çalışmalar, CLIP zero-shot ile çekim ölçeği ve sahne türünün makul doğrulukla etiketlenebildiğini göstermiştir. Kullanıcının kütüphanesindeki ECS/CS/MS/FS/LS oranları, *"Geniş Açı Manzara Fotoğrafçısı"* veya *"Yakın Plan Portre/Detay Odaklı"* gibi kişisel stil profilleri üretir.

---

## 3. Uzmanlaşmış Alan Alt-Sınıflandırıcıları (Anıt, Evcil Hayvan, Doğa/Tür)

Genel amaçlı VLM/CLIP modelleri "bina", "köpek", "çiçek" veya "kuş" diyebilirken, albüm adlandırmasını gerçekten anlamlı kılmak için **ince taneli (fine-grained) uzman veri setleri ve modeller** gerekir:

### 3.1. Anıt ve Yer İşareti Tanıma (Landmark Recognition)
- **Referans Veri Seti:** **Google Landmarks Dataset v2 (GLDv2)** (Weyand et al., CVPR 2020) — Wikimedia Commons kaynaklı **5M+ görsel** ve **200k+ insan yapımı/doğal anıt sınıfı** içerir. Gerçek dünya dağılımını yansıtmak için test setinin %99'u alan-dışı (out-of-domain) görsellerden oluşur ve uzun kuyruklu (long-tail) sınıf dağılımına sahiptir.
- **Pratik Mimari (GPS + CLIP Zero-Shot Daraltma):**
  - 200k sınıf üzerinde doğrudan görsel arama yapmak yerine, fotoğrafın `(geo_lat, geo_lon)` koordinatı etrafındaki (ör. 1–5 km yarıçap) OpenStreetMap / Wikidata / Wikipedia POI adayları çekilir.
  - CLIP (`ViT-L/14` veya `SigLIP`) ile yalnızca bu yerel 10–30 aday anıt ismi arasında zero-shot kosinüs benzerliği hesaplanır. Bu sayede yanlış pozitif oranı dramatik biçimde düşer ve *"Roma Gezisi"* yerine *"Kolezyum & Roma Forumu"* başlığı üretilir.

### 3.2. Evcil Hayvan Irk Sınıflandırması (Pet Breed Classification)
- **Referans Veri Seti:** **Oxford-IIIT Pet Dataset** (*Cats and Dogs*, Parkhi, Vedaldi, Zisserman & Jawahar, CVPR 2012) — **37 evcil hayvan ırkı** (25 köpek, 12 kedi ırkı) ve **7.349 görsel** içerir.
- **Model Performans Karşılaştırması:**
  - `openai/clip-vit-large-patch14` ile **zero-shot** sınıflandırmada **%88.00** doğruluk (precision: 0.8768, recall: 0.8800) elde edilir.
  - Oxford-IIIT Pet üzerinde fine-tune edilmiş `ViT-Base` (`google/vit-base-patch16-224`) modeli **%94.32** doğruluğa ulaşır.
- **Pipeline Entegrasyonu:** Mevcut `people_clusters` tablomuzdaki `is_pet = 1` kümeleri için (ör. bir kullanıcının kendi köpeği veya kedisi), kümedeki temsili fotoğraflar üzerinden ırk tahmini yapılıp `display_name` boşsa *"Golden Retriever"*, *"British Shorthair"* gibi otomatik alt-etiket önerilebilir.

### 3.3. Doğa, Bitki ve Kuş Türleri (iNaturalist & BioCLIP)
- **Referans Veri Seti:** **iNaturalist Species Classification and Detection Dataset** (Van Horn et al., CVPR 2018) — **859.000 görsel** ve **5.000+ bitki/hayvan türü** içerir; doğadaki aşırı sınıf dengesizliğini ve görsel olarak birbirine çok benzeyen türleri modellemek için standart kıyaslama (benchmark) setidir.
- **Uzman Foundation Model — BioCLIP** (*BioCLIP: A Vision Foundation Model for the Tree of Life*, Stevens et al., CVPR 2024 Best Student Paper):
  - **TreeOfLife-10M** veri seti (440K+ takson, 10M+ biyolojik görsel) üzerinde taksonomik hiyerarşi (Alem → Şube → Sınıf → Takım → Aile → Cins → Tür) metinleriyle eğitilmiştir.
  - Standart CLIP ve OpenCLIP modellerine kıyasla 10 biyoloji veri setinde **zero-shot ve few-shot görevlerde ortalama +16 ile +17 mutlak puan** iyileşme sağlar; özellikle daha önce görülmemiş nadir türlerde (*Rare Species*) yüksek genelleme sunar.
- **Kullanım Stratejisi:** Eğer VLM/CLIP aşaması bir fotoğrafı `nature`, `wildlife`, `bird` veya `plant` olarak işaretlerse, görsel yalnızca o dal için **BioCLIP** alt-sınıflandırıcısına yönlendirilir (hierarchical routing). Böylece *"Doğa Yürüyüşü"* albümü *"Kızılgerdan & Sonbahar Ormanı"* veya *"Orkide Bahçesi"* gibi spesifik başlıklara kavuşur.

### Uzman Alt-Sınıflandırıcıların Karşılaştırmalı Özeti

| Alan | Temel Veri Seti | Önerilen Model / Yaklaşım | Kapsam & Ölçek | Tipik Doğruluk / Avantaj | Ne Zaman Tetiklenmeli? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Anıt & Yer İşareti** | Google Landmarks Dataset v2 (GLDv2, CVPR 2020) | GPS yarıçapı + CLIP/SigLIP Zero-Shot veya DELG/DELF retrieval | 5M+ görsel, 200k+ anıt | Coğrafi filtreyle yüksek kesinlik, %99 out-of-domain direnci | `mobility_state` seyahat iken veya `location_name` / bina içeriği varken |
| **Evcil Hayvan Irkı** | Oxford-IIIT Pet (CVPR 2012) | CLIP `ViT-L/14` zero-shot veya fine-tuned `ViT-Base` | 37 ırk (25 köpek, 12 kedi), 7.349 görsel | Zero-shot %88.0, Fine-tuned ViT %94.3 | `people_clusters.is_pet = 1` veya VLM etiketi `pet/dog/cat` olduğunda |
| **Bitki / Kuş / Yaban Hayatı** | iNaturalist (CVPR 2018) & TreeOfLife-10M (CVPR 2024) | **BioCLIP** (`ViT-B/16` hiyerarşik taksonomi) | 440K+ takson (hayvan, bitki, mantar) | CLIP/OpenCLIP'e göre +16–17 puan zero-shot artış | VLM `primary_domain = 'nature'` veya `'wildlife'` döndürdüğünde |

---

## 4. Mevcut Kod Tabanına Eşleştirme ve P0 / P1 / P2 Yol Haritası

Mevcut mimarimizde (`src/gphotos_rpc.py`, `src/db_schema.py`, `src/contact_sheet.py`) bu bulguları aşamalı olarak entegre etmek için önerilen önceliklendirme:

### P0 — Sıfır GPU / Mevcut Veri İle Hemen Uygulanabilir (Yüksek Etki)
1. **Güneş Açısı ve Aydınlatma Fazı (`astral` / `pvlib`):**
   - `photos` tablosundaki mevcut `geo_lat`, `geo_lon`, `taken_at_ms` kullanılarak `solar_elevation_deg` ve `lighting_phase` (`golden_hour`, `blue_hour`, `daylight`, `night`) alanları hesaplanabilir. Harici ağ çağrısı gerektirmez.
2. **CIELAB Dominant Renk Paleti (`src/contact_sheet.py` hattı):**
   - Zaten yerel diske indirilen `thumb_path` küçük görselleri üzerinde `compute_laplacian_sharpness` ve `compute_dhash_hex` çalıştırılırken, aynı okuma döngüsünde $64 \times 64$ küçültme + CIELAB $k$-means ($k=5$) ile `dominant_colors_json` ve ortalama sıcaklık/parlaklık çıkarılabilir.
3. **Takeout / Yerel EXIF Okuyucu + $\text{EV}_{100}$:**
   - İsteğe bağlı yerel klasör veya Takeout `.supplemental-metadata.json` taramasında `Make`, `Model`, `FocalLengthIn35mmFormat`, `FNumber`, `ExposureTime`, `ISOSpeedRatings` okunup `EV100` hesaplanabilir.

### P1 — Seçici API ve Hafif Yerel Uzman Yönlendirmesi
1. **Seçici `fDcn4b` RPC Zenginleştirmesi (`src/gphotos_rpc.py`):**
   - `EWgK9e` kamera bilgisi döndürmediği için, yalnızca `is_burst_rep = 1` olan seçili albüm adayları için hız sınırlı (rate-limited) `fDcn4b` (`getItemInfoExt`) çağrısıyla `cameraInfo` çekilebilir.
2. **Koşullu Uzman Alt-Sınıflandırıcı Yönlendirmesi (Hierarchical Routing):**
   - `vision_analyses.primary_domain` veya `tags_json` çıktısına göre yalnızca ilgili fotoğraflar uzman modellere gönderilir:
     - `is_pet = 1` → Oxford-IIIT Pet ırk sınıflandırıcı (veya CLIP zero-shot).
     - `nature` / `wildlife` / `bird` / `plant` → **BioCLIP** ile tür/cins tahmini.
     - `travel` + GPS koordinatı → Yerel POI listesi + CLIP/SigLIP anıt doğrulaması.
3. **NIMA Estetik Puanı ile Burst Temsilcisi Seçimi:**
   - `assign_burst_groups` (`src/contact_sheet.py`) içindeki sıralama anahtarına `(is_favorite, nima_score, sharpness_score)` eklenerek yalnızca en keskin değil, en estetik karenin albüme alınması sağlanabilir.

### P2 — Kişisel Fotoğrafçılık Alışkanlıkları ve Estetik Profil Panosu
- **Kullanıcı Profili SQLite Görünümleri / Tabloları:**
  - `photo_aesthetics` tablosu (`media_key`, `solar_elevation`, `lighting_phase`, `ev100`, `focal_len_35mm`, `f_number`, `iso`, `nima_score`, `shot_scale`, `dominant_lab_json`).
  - Yıllık/mevsimsel "Fotoğrafçılık Özeti" (en çok kullanılan odak uzaklığı, altın saat başarı oranı, baskın renk paleti, en sık karşılaşılan türler/ırklar).

---

## 5. Kaynaklar ve Referanslar

| Konu / Çalışma | Yazar / Kurum | Kaynak URL |
| :--- | :--- | :--- |
| **Google Photos API `mediaMetadata.photo` Şeması** | Google Developers | https://developers.google.com/photos/library/reference/rest/v1/mediaItems |
| **Google Photos Toolkit (GPTK) Parser (`EWgK9e`, `fDcn4b`)** | xob0t (GitHub) | https://raw.githubusercontent.com/xob0t/Google-Photos-Toolkit/main/src/api/parser.ts |
| **Google Takeout `.supplemental-metadata.json` Davranışı** | Metadata Cleaner | https://metadatacleaner.app/blog/google-photos-exif-data |
| **Exposure Value ($\text{EV}_{100}$) Formülü ve Standardı** | Joe Edelman / Photography Math | https://www.joeedelman.com/exposure-value |
| **Astral v3.2 (Golden Hour / Blue Hour Tanımları)** | sffjunkie / Astral Docs | https://sffjunkie.github.io/astral/package.html |
| **pvlib Solar Position Algorithm (NREL SPA — Reda & Andreas 2004)** | pvlib-python | https://github.com/pvlib/pvlib-python/blob/master/pvlib/solarposition.py |
| **CIELAB K-Means ile Dominant Renk Çıkarımı** | MDPI Remote Sensing (2020) | https://www.mdpi.com/2072-4292/12/3/520 |
| **Saliency + Renk Uzayı ile Belirgin Renk Paleti** | MDPI Technologies (2025) | https://www.mdpi.com/2227-7080/13/6/230 |
| **NIMA: Neural Image Assessment** | Talebi & Milanfar (Google Research, IEEE TIP 2018) | https://ai.googleblog.com/2017/12/introducing-nima-neural-image-assessment.html?m=1 |
| **Optimizing Photo Composition (Rule-of-Thirds & Visual Balance)** | Liu et al. (2010) | https://www.cs.jhu.edu/~misha/ReadingSeminar/Papers/Liu10.pdf |
| **Salient-Centeredness & Saliency Size in Aesthetics** | ACM Trans. Appl. Percept. (2023) | https://dl.acm.org/doi/fullHtml/10.1145/3588317 |
| **MovieShots / MovieNet Shot Scale Classification** | Rao et al. (ECCV 2020) | https://arxiv.org/pdf/2008.03548 |
| **MovieCLIP: Visual Scene Recognition in Movies** | Bose et al. (WACV 2023) | https://openaccess.thecvf.com/content/WACV2023/papers/Bose_MovieCLIP_Visual_Scene_Recognition_in_Movies_WACV_2023_paper.pdf |
| **Google Landmarks Dataset v2 (GLDv2)** | Weyand et al. (Google Research, CVPR 2020) | https://openaccess.thecvf.com/content_CVPR_2020/html/Weyand_Google_Landmarks_Dataset_v2_-_A_Large-Scale_Benchmark_for_Instance-Level_CVPR_2020_paper.html |
| **Oxford-IIIT Pet Dataset (Cats and Dogs)** | Parkhi, Vedaldi, Zisserman & Jawahar (CVPR 2012) | http://www.robots.ox.ac.uk/~vgg/publications/2012/parkhi12a |
| **Zero-Shot CLIP vs Fine-Tuned ViT on Oxford-IIIT Pet** | Hugging Face Model Card | https://huggingface.co/weileluc/vit-base-oxford-iiit-pets |
| **iNaturalist Species Classification Dataset** | Van Horn et al. (CVPR 2018) | https://openaccess.thecvf.com/content_cvpr_2018/html/Van_Horn_The_INaturalist_Species_CVPR_2018_paper.html |
| **BioCLIP: A Vision Foundation Model for the Tree of Life** | Stevens et al. (CVPR 2024 Best Student Paper) | https://hyper.ai/en/papers/cvpr__2024__Stevens_BioCLIP_A_Vision_Foundation_Model_for_the_Tree_of_Life_CVPR_2024_paper |
