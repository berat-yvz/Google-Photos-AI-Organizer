# 14. Medya Türleri, Metadata Kurtarma ve Görsel Zenginleştirme

Bu doküman, kişisel fotoğraf arşivlerinin yapay zekâ destekli organizasyonunda karşılaşılan dört kritik medya ve metadata problemini akademik literatür, resmî dosya/standart spesifikasyonları ve mevcut Google Photos AI Organizer kod tabanı (`src/metadata_utils.py`, `src/db_schema.py`, `src/auth_and_scraper.py`, `src/gphotos_rpc.py`, `src/models.py`) ekseninde derinlemesine incelemektedir:

1. **Live Photo & Motion Photo Tespiti, Eşleştirme ve Albümleme Politikaları**
2. **RAW + JPEG Çiftlerinin Tek Temsilci Altında Birleştirilmesi**
3. **Eski Taramalar ve Sosyal Medya Fotoğrafları İçin Görsel Tarih Tahmini ve Eksik EXIF/IPTC/XMP Kurtarma**
4. **Doğal Dil Albüm Anlatısı / Başlıklandırma (Storytelling) ve Otomatik Alt-Etiket (Alt-Text) Üretimi**

---

## 1. Live Photo & Motion Photo Tespiti, Eşleştirme ve Albümleme Politikaları

### 1.1 Literatür ve Teknik Bulgular

Hareketli fotoğraflar (deklanşör anının öncesi ve sonrasında ~1,5 saniyelik, toplam ~3 saniyelik sesli video klibi ile yüksek çözünürlüklü sabit karenin birleşimi) mobil ekosistemde iki zıt mühendislik yaklaşımıyla temsil edilir: **tek kapsayıcı dosya (Android/Google/Samsung)** ve **eşleştirilmiş çift dosya (Apple)**.

| Özellik | Google Motion Photo (v1 / v2) | Samsung Motion Photo (SEF) | Apple Live Photo |
|---|---|---|---|
| **Dosya Yapısı** | Tek dosya: JPEG/HEIC/AVIF sonuna ekli MP4 | Tek dosya: JPEG/HEIC sonuna ekli SEF trailer + MP4 | İki ayrı dosya: `IMG_XXXX.HEIC/JPG` + `IMG_XXXX.MOV` (veya `.livp` ZIP) |
| **Kapsayıcı / İşaretleyici** | XMP `Camera:MotionPhoto="1"` + `Container:Directory` (eski: `GCamera:MicroVideo="1"` + `MicroVideoOffset`) | `SEFH` ... `MotionPhoto_Data` (`\x00\x00\x30\x0A`) ... `SEFT` (yeni modellerde ayrıca XMP `MotionPhoto` ve HEIC `mpvd`/`sefd` box'ları) | EXIF MakerNote (`0x0011`, key `"17"`) + QuickTime `com.apple.quicktime.content.identifier` (UUID) |
| **Anahtar Kare (Shutter) Zamanı** | `Camera:MotionPhotoPresentationTimestampUs` (mikrosaniye; `-1` = tanımsız) | XMP `MotionPhotoPresentationTimestampUs` veya SEF meta | QuickTime timed metadata track: `com.apple.quicktime.still-image-time` |
| **Dosya Adı Konvansiyonu** | `PXL_YYYYMMDD_HHMMSSmmm.MP.jpg` (eski: `MVIMG_...jpg`) | Zorunlu ön ek yok (`YYYYMMDD_HHMMSS.jpg`) | Aynı kök ad (`IMG_1234.HEIC` + `IMG_1234.MOV`) |
| **Platform Dışı Dayanıklılık** | Zarif bozulma (graceful degradation): standart JPEG olarak açılır, video gizli kalır | Standart JPEG olarak açılır; düzenleyiciler offset/SEF'i bozabilir | Kırılgan: tek dosya taşındığında veya sohbet uygulamasından atıldığında `.MOV` eşleşmesi kopar |

#### A. Google Motion Photo 1.0 ve Eski MicroVideo Spesifikasyonu
Resmî Android Motion Photo 1.0 spesifikasyonu (`developer.android.com/media/platform/motion-photo-format`), iki XMP ad alanı (namespace) tanımlar:
- **Camera XMP (`http://ns.google.com/photos/1.0/camera/`):**
  - `Camera:MotionPhoto` (Integer): `1` ise dosya Motion Photo'dur; `0` veya diğer tüm değerler normal fotoğraf sayılır.
  - `Camera:MotionPhotoVersion` (Integer): Güncel sürüm `1`.
  - `Camera:MotionPhotoPresentationTimestampUs` (Long): Sabit kareye karşılık gelen video çerçevesinin mikrosaniye cinsinden zaman damgası.
  - Eski MicroVideo V1 etiketleri (`GCamera:MicroVideo`, `MicroVideoVersion`, `MicroVideoOffset`, `MicroVideoPresentationTimestampUs`) yeni spesifikasyonda **kaldırılmıştır** (`MicroVideoOffset` yerine `Container:Directory` içindeki `Item:Length` kullanılır). Ancak Pixel 2–3 dönemi `MVIMG_*.jpg` arşivleri hâlâ bu etiketleri taşır.
- **Container XMP (`http://ns.google.com/photos/1.0/container/`):**
  - Dosyadaki sıkı paketlenmiş medya öğelerinin sırasını tanımlar. Her `Container:Item` şu alanları içerir: `Item:Mime` (`image/jpeg`, `image/heic`, `image/avif`, `video/mp4`, `video/quicktime`), `Item:Semantic` (`Primary`, `GainMap` [Ultra HDR], `MotionPhoto`), `Item:Length` (ikincil öğeler için bayt uzunluğu; `Primary` için `0`) ve `Item:Padding` (HEIC/AVIF için `mpvd` box başlığı nedeniyle `8` bayt).
  - `MotionPhoto` semantiğine sahip öğe **dosyanın en sonunda** bulunmalı ve ardından hiçbir bayt gelmemelidir.
  - **Offset Güvenilirlik Sorunu:** Düzenleme uygulamaları veya OEM sapmaları (OPPO `OpCamera`, vivo `VCamera`, Samsung `SEFT`) XMP `Item:Length` değerini birkaç yüz bayt kaydırabildiğinden, sağlam okuyucular (örn. `zeitkapsl`, `lossless-motionphoto-mux`) JPEG EOI (`FFD9`) sonrası ham baytlarda MP4 `ftyp` kutu imzasını (`ftypmp42` / `ftypisom`) tarayarak doğrulama yapar.

#### B. Apple Live Photos (`ContentIdentifier` / `AssetIdentifier`)
Apple ekosisteminde Live Photo, iki sıradan dosyanın üç meta veri parçasıyla bağlanmasıdır:
1. **Sabit görüntüde (HEIC/JPG):** EXIF Apple MakerNote içinde `0x0011` etiketi (`kCGImagePropertyMakerAppleDictionary` altında `"17"` anahtarı; ExifTool'da `ContentIdentifier`).
2. **Videoda (MOV):** QuickTime meta verisi altında `com.apple.quicktime.content.identifier` (`AVMetadataQuickTimeMetadataKeyContentIdentifier`).
3. **Zaman senkronizasyonu:** `.MOV` içindeki `com.apple.quicktime.still-image-time` zamanlı meta veri izi.

Eğer bu iki dosya Google Takeout veya yerel kablo aktarımıyla dışa aktarılırsa ve UUID eşleşmesi korunmamışsa (örneğin bir dosya yeniden adlandırılmışsa `IMG_1234.HEIC` + `IMG_1234(2).MOV`), `MotionPhoto2` ve `AppleLivePhotoConvert` gibi araçlar ikinci savunma hattı olarak **çekim zamanı yakınlığı (≤ 3 saniye) + video süresi (≤ 30 saniye)** sezgiselini kullanır.

#### C. Samsung Motion Photo (SEF — Samsung Extended Format)
Samsung cihazlar, JPEG sonuna özel bir ikili kuyruk (trailer) ekler:
- Alan yapısı: `[\x00\x00][marker(ule16)][name_size(ule32)][name][data]` — video bloğu için marker `\x30\x0A` ve ad `"MotionPhoto_Data"` şeklindedir.
- Doğrulama dizini: `["SEFH"][version][field_count]...[sef_size]["SEFT"]`.
- Galaxy S23/Tab S9 ve sonrası (`mpv2`/`mpv3`) hem standart Google XMP `Container:Directory` hem de HEIC için `mpvd`/`sefd` MP4 üst düzey kutularını destekler.

#### D. Google Photos Temsili ve Albümleme Politikaları
Google Photos, iOS uygulamasından yedeklenen Live Photo'ları ve Android Motion Photo'ları sunucu tarafında **tek bir birleşik kütüphane öğesi** olarak saklar (Web RPC `lcxiM` yanıtında `item_data[-1]["146008172"]` alanının varlığı bu öğenin Live/Motion Photo olduğunu gösterir). Ancak kritik bir uç durum vardır:
- Kullanıcı bir iPhone Live Photo'sunu Google Photos masaüstü/web arayüzünden veya bozuk bir üçüncü parti aktarımla yüklediğinde, `.HEIC` ve `.MOV` iki ayrı öğe (1 fotoğraf + 1 ~3 saniyelik video) olarak kütüphaneye düşebilir.
- Google Takeout veya üçüncü parti aktarım araçlarında Motion/Live Photo'nun video kısmı bazen kaybolur veya ayrı `.MP4`/`.MOV` eşleniği olarak çıkar.
- **Albümleme Politikası:** Bir Live/Motion Photo **her zaman fotoğraf olarak** (sabit anahtar kare üzerinden) VLM analizine girmeli, `skip_videos=True` filtresi tarafından yanlışlıkla atlanmamalı ve eşleştirilmemiş kopuk `.MOV` yan dosyaları (süre ≤ 4 sn, aynı kök ad + ≤ 3 sn çekim farkı) bağımsız bir video gibi ayrı albüm aksiyonu üretmemelidir.

### 1.2 Mevcut Kod Tabanımızla Bağlantı

- `src/gphotos_rpc.py` (satır 236–238): `parse_library_item` fonksiyonu `is_live_photo=safe_get(item_data, -1, "146008172") is not None` şeklinde Google Photos'un dahili Live/Motion Photo bayrağını başarıyla okuyor ve `video_duration` alanını `item_data[-1]["76647426"][0]` konumundan çekiyor.
- `src/db_schema.py` (satır 67–71): `photos` tablosunda `is_video`, `video_duration_ms`, `is_live_photo` ve `source_hint` sütunları zaten tanımlı.
- `src/metadata_utils.py` (satır 180–181): `classify_media_source()` fonksiyonu `is_live_photo=True` ise doğrudan `"live_camera"` kaynağını atıyor.
- `src/auth_and_scraper.py` (satır 754–756): `if effective_skip_videos and item.video_duration is not None:` kontrolü bulunuyor. Google Photos RPC yanıtlarında Live Photo'lar bazen `is_live_photo=True` iken `video_duration` alanı dolu gelebilir (veya tam tersi kopuk iOS `.MOV` parçası `video_duration <= 3500` ms ile ayrı öğe olarak düşebilir). Şu anki kodda `is_live_photo` kontrolü `skip_videos` filtresinden önce istisna olarak tanımlanmamış; ayrıca kopuk `HEIC/JPG + MOV` Live Photo eşleniklerini tespit eden bir eşleştirici yok.
- `src/metadata_utils.py` (satır 34–37): `_CAMERA_FILENAME_RE` içinde `MVIMG_` mevcut, ancak Pixel Motion Photo v2 kalıbı olan `*.MP.jpg` veya Samsung/OPPO Motion Photo sinyalleri için ayrı bir sınıflandırma yok.

### 1.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] `skip_videos` Filtresinde Live Photo Koruması (`src/auth_and_scraper.py`):**
  `effective_skip_videos` kontrolünü `if effective_skip_videos and item.video_duration is not None and not item.is_live_photo:` biçiminde güncelleyerek, Google Photos'un süre bilgisi döndürdüğü Motion/Live Photo'ların `skipped_video` statüsüne düşmesini kesin olarak engelleyin. Aynı korumayı `compute_laplacian_sharpness` çağrısında (satır 840) da uygulayın.
- **[P1] Kopuk Apple Live Photo (`.HEIC/.JPG` + `.MOV`) Eşleştirme Dedektörü (`src/metadata_utils.py` & `src/database.py`):**
  Kütüphanede aynı dosya kökü (`IMG_1234`), biri görsel (`.heic`/`.jpg`/`.jpeg`) diğeri kısa video (`.mov`/`.mp4`, `video_duration_ms <= 4500`) olan ve `|taken_at_ms_A - taken_at_ms_B| <= 3000` ms koşulunu sağlayan çiftleri `companion_pair_group` (veya mevcut `burst_group_id` mekanizmasına paralel `media_pair_id`) altında bağlayın. Video yan dosyası VLM analizinden muaf tutulur (`is_pair_rep = 0`), ancak temsilci fotoğraf bir albüme eklendiğinde kullanıcı politikasına göre (`include_live_companion_videos: bool = False`) yönetilir.
- **[P2] Yerel Dosya/Takeout İşleme İçin XMP & SEF Motion Photo Okuyucu Yardımcı Modülü:**
  İleride yerel klasör veya Google Takeout desteği eklendiğinde, XMP `Camera:MotionPhoto` / `Container:Directory` + `GCamera:MicroVideoOffset` + Samsung `SEFT` + MP4 `ftyp` imza taraması yapan hafif bir Python ayrıştırıcı (`src/motion_photo.py`) eklenerek hem sabit anahtar kare hem gömülü video bütünlüğü doğrulanabilir.

---

## 2. RAW + JPEG Çiftlerinin Tek Temsilci Altında Birleştirilmesi

### 2.1 Literatür ve Teknik Bulgular

DSLR ve aynasız fotoğraf makinesi kullanıcıları (Canon, Nikon, Sony, Fujifilm, Olympus/OM System, Panasonic, Leica) ile akıllı telefon ProRAW / Expert RAW (iPhone DNG, Pixel RAW, Samsung Expert RAW) kullanıcıları sıklıkla **RAW + JPEG/HEIC** modunda çekim yapar. Google Photos, pek çok RAW formatını (`.dng`, `.cr2`, `.cr3`, `.nef`, `.arw`, `.raf`, `.orf`, `.rw2`, `.pef`, `.srw`) yedekleyebilir; ancak sunucu tarafında RAW ve JPEG dosyalarını **iki bağımsız kütüphane öğesi** (farklı `media_key` ve `dedup_key`) olarak indeksler.

#### A. Endüstri Standartları ve Açık Kaynak Fotoğraf Yöneticisi Yaklaşımları
1. **Immich (`immich-stack` & `immich-go`):**
   - `immich-go` RAW + JPEG eşleştirme algoritması 4 aşamalıdır: (1) **Kök dosya adı eşleşmesi** (aynı stem, farklı uzantı: `IMG_1234.CR3` + `IMG_1234.JPG`), (2) **Klasör/bağlam yakınlığı**, (3) **Zaman damgası yakınlığı** (tipik eşik: `≤ 1–2 saniye`), (4) **Dosya boyutu doğrulaması** (RAW dosyası JPEG'den belirgin biçimde büyüktür; örn. `size_raw > 1.5 * size_jpg`).
   - `immich-stack` yığınlama (stacking) motoru, kök adı `.` ve `~` karakterlerinden bölerek çıkarır ve `PARENT_EXT_PROMOTE = .jpg, .png, .jpeg, .heic, .dng` öncelik listesiyle işlenmiş formatı (JPEG/HEIC) yığının **temsilci (parent) karesi** yapar.
   - **Özel Akıllı Telefon Kalıpları:** Google Pixel RAW çekimleri farklı sonekler üretir: `PXL_20260121_195958829.RAW-01.COVER.jpg` ve `PXL_20260121_195958829.RAW-02.ORIGINAL.dng`. Bu durumda basit `Path(name).stem` eşleşmez; `.RAW-\d+\.(COVER|ORIGINAL|MP)` gibi üretici soneklerinin normalize edilmesi gerekir.
2. **Adobe Lightroom Classic & Darktable / digiKam:**
   - Lightroom Classic, RAW dosyaları (`.NEF`, `.CR2`, `.ARW`) için `.xmp` sidecar okurken JPEG/TIFF için meta veriyi doğrudan dosyanın içine gömer; "Treat JPEG files next to raw files as separate photos" seçeneği kapalıyken çifti tek mantıksal varlık olarak yönetir.
   - `digiKam` ve Immich topluluğunda (Discussion #23397) vurgulanan temel mimari ayrım şudur: **Burst/Panorama yığını** (birden fazla farklı kare) ile **RAW + JPEG ikizi** (aynı deklanşör anının iki temsili) aynı şey değildir. İkizlere uygulanan etiketleme, yüz tanıma ve albüm aksiyonları çift işleme (double VLM analysis) veya kopya albüm girişine yol açmamalıdır.
3. **Çift Kartlı Kameralar ve Çakışma Önleme:**
   - Çift SD kartlı makinelerde (Slot 1: RAW, Slot 2: JPEG) veya aynı `IMG_0001` sayacının yıllar sonra sıfırlanması durumunda yalnızca dosya adı köküne bakmak yanlış eşleşme (false merge) üretir. Bu nedenle **kök ad + çekim zamanı (`|Δt| ≤ 2 sn`) + en-boy oranı (aspect ratio) veya kamera modeli/boyut oranı** birlikte doğrulanmalıdır.

#### B. Maliyet ve Kalite Etkisi
- Google Photos'ta bir RAW dosyasının thumbnail URL'si genellikle RAW içine gömülü önizleme JPEG'inden üretilir; ancak bazı RAW dosyaları düz (flat/log) renk profiline veya düşük kontrastlı önizlemeye sahip olabilir.
- JPEG/HEIC temsili her zaman kameranın renk bilimini (color science) taşır ve VLM analizi için daha yüksek görsel tutarlılık sunar.
- Çiftleri birleştirmek, RAW+JPEG çalışan fotoğrafçılarda **VLM token maliyetini tam %50 azaltır** ve aynı fotoğrafın bir albüme hem `.CR3` hem `.JPG` olarak iki kez eklenmesini engeller.

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `src/db_schema.py` (satır 48–50): `photos` tablosunda `burst_group_id`, `is_burst_rep` ve `file_name` alanları mevcut; ancak RAW formatı bayrağı (`is_raw`), dosya boyutu (`size_bytes` — `RpcBulkMediaInfo.size_bytes` RPC'den geldiği hâlde `photos` tablosunda saklanmıyor!) veya RAW+JPEG eşleştirme bağlantısı (`raw_pair_group_id` / `paired_media_key`) henüz yok.
- `src/models.py` (satır 137–146): `RpcBulkMediaInfo` modelinde `file_name` ve `size_bytes` alanları `EWgK9e` RPC çağrısıyla zaten çekiliyor!
- `src/auth_and_scraper.py` (satır 869–875): Faz 1 taraması sonunda `assign_burst_groups()` yalnızca `phash` (dHash Hamming mesafesi) ve zaman farkına bakarak seri çekimleri grupluyor. RAW + JPEG çiftleri, renk profili/kontrast/kırpma farkı nedeniyle bazen dHash eşiğinin dışında kalabilir ve **iki ayrı temsilci** olarak VLM analizine girer; girseler bile `is_burst_rep` politikası rastgele RAW dosyasını temsilci seçebilir.
- `src/metadata_utils.py`: `classify_media_source` fonksiyonunda RAW uzantıları (`.cr2`, `.cr3`, `.nef`, `.nrw`, `.arw`, `.raf`, `.orf`, `.rw2`, `.dng`, `.pef`, `.srw`, `.x3f`) tanımlı değil.

### 2.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] RAW Uzantı Tespiti ve Normalleştirilmiş Kök Ad Çıkarıcı (`src/metadata_utils.py`):**
  `RAW_EXTENSIONS = frozenset({".cr2", ".cr3", ".nef", ".nrw", ".arw", ".raf", ".orf", ".rw2", ".dng", ".pef", ".srw", ".sr2", ".x3f", ".iiq", ".3fr"})` sabitini ve Pixel/DSLR soneklerini temizleyen `normalize_pair_stem(file_name: str) -> str` fonksiyonunu ekleyin (örn. `PXL_20260121_195958829.RAW-01.COVER.jpg` ve `...RAW-02.ORIGINAL.dng` → `PXL_20260121_195958829`).
- **[P1] Deterministik RAW + JPEG Eşleştirme ve Temsilci Seçimi (`src/db_schema.py`, `src/database.py`, `src/auth_and_scraper.py`):**
  1. `photos` tablosuna idempotent migrasyonla `size_bytes INTEGER`, `is_raw INTEGER NOT NULL DEFAULT 0` ve `raw_pair_group_id TEXT` sütunlarını ekleyin (`EWgK9e` çıktısındaki `size_bytes` verisini kaydedin).
  2. Faz 1'de `assign_burst_groups` öncesinde `assign_raw_jpeg_pairs()` çalıştırın. Eşleştirme kriteri:
     - Aynı `normalize_pair_stem(file_name)` (boş veya UUID değilse),
     - Biri RAW (`is_raw = 1`), diğeri işlenmiş görsel (`.jpg`/`.jpeg`/`.heic`/`.heif`),
     - `|taken_at_ms_A - taken_at_ms_B| <= 2000` ms (veya her ikisinde de `taken_at_ms` eşit/yakın),
     - Opsiyonel doğrulama: `size_bytes` mevcutsa `size_raw >= size_jpg` veya en-boy oranı farkı `< %5`.
  3. **Temsilci Önceliği:** İşlenmiş format (`.jpg`/`.jpeg` > `.heic` > `.dng` > proprietary RAW) daima analiz temsilcisi (`is_burst_rep = 1`) seçilir; RAW ikizi VLM'ye gönderilmez (`is_burst_rep = 0`).
- **[P2] Albüm Yazma Politikası Seçeneği (`config.yaml` — `raw_pair_album_policy`):**
  Faz 3 (Planlama) ve Faz 4 (Uygulama) aşamalarında kullanıcıya üç mod sunun:
  - `jpeg_only` (varsayılan): Yalnızca JPEG/HEIC temsilci albüme eklenir, RAW ana akışta/arşivde kalır (albümde çift kare oluşmaz).
  - `both`: VLM analizi tek kez yapılır, ancak hem JPEG hem RAW aynı hedef albüme eklenir.
  - `raw_only`: Profesyonel iş akışları için yalnızca RAW albümlenir.

---

## 3. Eski Taramalar ve Sosyal Medya Fotoğrafları İçin Görsel Tarih Tahmini ve Eksik EXIF/IPTC/XMP Kurtarma

### 3.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf kütüphanelerinde iki büyük "tarihsiz veya yanlış tarihli" küme bulunur: (1) **Sosyal medya / mesajlaşma uygulamalarından (WhatsApp, Instagram, Telegram, Messenger) kaydedilenler** ve (2) **taranmış analog/basılı aile fotoğrafları**.

#### A. Akademik Görsel Tarihlendirme (Visual Date Estimation) Literatürü
1. **Renk Kimyası ve Kamera Yanıt Fonksiyonları — Palermo, Hays & Efros (ECCV 2012, *Dating Historical Color Images*):**
   - 1930–1970'ler arası 1.326 renkli fotoğraf üzerinde yapılan bu öncü çalışma, renkli film kimyasının (Kodachrome, Ektachrome, Agfacolor vb.) evrimini yansıtan renk histogramı, doygunluk-ton dağılımı `P(Sat|Hue)` ve veri güdümlü Kamera Yanıt Fonksiyonu (CRF) özellikleriyle on yıl (decade) sınıflandırmasında **%45,7** doğruluğa ulaşarak eğitimsiz insanların (**%26,0**) neredeyse iki katı performans elde etmiştir.
2. **Büyük Ölçekli Kriter Veri Kümesi — Müller, Springstein & Ewerth (ECIR 2017, *DEW — Date Estimation in the Wild*):**
   - 1930–1999 yılları arasından **1 milyondan fazla** Flickr fotoğrafı (şehir, aile, doğa, tarihi olay) içeren DEW veri kümesini tanıtmıştır. Derin CNN (ResNet) tabanlı regresyon ve sınıflandırma modelleri DEW üzerinde ~7,1–7,5 yıl Ortalama Mutlak Hata (MAE) düzeyine inerken, insan katılımcıların ortalama hatası **10,9 yıl** olarak ölçülmüştür.
3. **Sıralama / Geri Getirme (Retrieval) Tabanlı Tarihlendirme — Molina et al. (ICDAR 2021, *Date Estimation in the Wild of Scanned Historical Photos: An Image Retrieval Approach*):**
   - Tarih tahminini doğrudan sınıflandırma/regresyon yerine **smooth-nDCG sıralama kaybı (ranking loss)** ile bir görsel geri getirme (image retrieval) problemi olarak formüle etmiştir. Bu yaklaşımın arşiv düzenleme açısından büyük avantajı vardır: kesin yıl bilinmese bile koleksiyon içindeki fotoğraflar arasında **göreli kronolojik sıralama** ("Fotoğraf A, Fotoğraf B'den daha eskidir") üretebilir. 2025 tarihli *Guess the Age of Photos* çalışması da insanların göreli karşılaştırmada (%65,9) mutlak yıl tahminine (%25,6) kıyasla çok daha başarılı olduğunu doğrulamıştır.
4. **Temel Modeller (CLIP/VLM) ve Tarihsel Önyargı — Wevers, van Noord et al. (2023, *Blind Dates: Examining the Expression of Temporality in Historical Photographs*, arXiv:2310.06633):**
   - OpenCLIP'in zero-shot `"a photograph from the year X"` istemiyle tarihlendirmede **15,8 yıl MAE** ile zayıf kaldığını ve özellikle **siyah-beyaz (grayscale) fotoğrafları sistematik olarak gerçek tarihinden daha eskiye itme önyargısı (past-bias)** taşıdığını göstermiştir.
   - Buna karşın, OpenCLIP gömme vektörleri üzerine hafif bir doğrusal/lojistik sınıflandırıcı eğitildiğinde bu önyargı tamamen ortadan kalkmakta ve model renk/film dokusundan ziyade **nesnelere (otomobiller, kıyafet modası, mimari, tabela tipografisi)** odaklanmaktadır.
5. **Yüz Yaşı Kümelemesiyle Fotoğraf Tarihlendirme — Paplhám & Franc (WACV 2026, *Photo Dating by Facial Age Aggregation*):**
   - Kişisel/aile fotoğraf arşivleri için devrim niteliğinde bir yöntem sunar: Bir fotoğraftaki bilinen kişilerin (veya yüz kümelerinin) tahmin edilen yaş olasılık dağılımlarını (`p_age`) ve sahne/dönem önselini (`p_I` / `p_D`) Bayesyen biçimde birleştirir. Fotoğraftaki yüz sayısı arttıkça yıl bazlı MAE keskin biçimde düşer ve bilinen doğum yılları veya tarihli referans fotoğraflar mevcutsa kişisel arşivlerde **1–3 yıl hassasiyetinde** tarihlendirme mümkün hâle gelir.

#### B. Deterministik Metadata Kurtarma Sezgisel Kuralları (Sosyal Medya & Mesajlaşma)
Bağımsız adli bilişim (forensic) testleri (örn. Soni, 2025; ViewExif; MetaRemove), WhatsApp, Instagram, Telegram ve Messenger'ın normal "fotoğraf" modunda görüntüyü yeniden sıkıştırarak **tüm EXIF (`DateTimeOriginal`, GPS, kamera modeli)** alanlarını sildiğini göstermektedir (yalnızca "Belge/Dosya olarak gönder" modunda EXIF korunur). Bu kayıplarda deterministik kurtarma katmanları hiyerarşik uygulanmalıdır:
1. **Dosya Adı Zaman Sınırları:**
   - WhatsApp Android: `IMG-YYYYMMDD-WAxxxx.jpg` → çekim tarihi değil **teslim/kayıt tarihinin üst sınırı (upper bound)** verir (`taken_at <= wa_date`). Aynı gün içindeki `WA0001..WA0045` sıra numaraları olay içi göreli sırayı korur.
   - Telegram: `photo_YYYY-MM-DD_HH-MM-SS.jpg` → benzer şekilde paylaşım zamanı üst sınırıdır.
   - Instagram / Snapchat / Facebook: Çoğu zaman UUID veya rastgele hex/sayısal dizge (`123456789_..._n.jpg`) üretir; dosya adından tarih çıkmaz.
2. **Hatalı Kamera Saatleri ve Epoch Anomalileri:**
   - `1970-01-01`, `1980-01-01`, `2000-01-01` gibi fabrika varsayılanı tarihler veya `taken_at_ms > uploaded_at_ms + 24h` (gelecek tarihli) kayıtlar güvenilmez olarak işaretlenmelidir.
   - **Yükleme Zamanı Üst Sınırı (Upload-Time Upper Bound):** Fiziksel olarak bir fotoğraf yüklendiği tarihten sonra çekilmiş olamaz (`true_taken_at <= uploaded_at_ms`). Ancak taranmış eski bir fotoğraf 2025'te yüklendiyse `taken_at_ms ≈ uploaded_at_ms` olur; görsel dönem tahmini (örn. "1980s analog print") ile `uploaded_at_ms` arasındaki büyük sapma bu fotoğrafın **taranmış/yeniden fotoğraflanmış eski baskı** olduğunu ele verir.
3. **Komşu Kare ve Olay Bağlamı Yayılımı:**
   - Aynı WhatsApp gün/seri kümesindeki (`IMG-YYYYMMDD-WA*`) fotoğraflar, kullanıcının kamerasıyla çekilmiş gerçek EXIF'li bir fotoğrafla yüksek görsel/kişi benzerliğine (CLIP + `people_clusters` Jaccard) sahipse, gerçek tarih ve konum bilgisi bu referanstan taşınabilir.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

- `src/metadata_utils.py`:
  - `parse_date_from_filename()` (satır 82–152): `1990 <= year <= 2039` aralığında `YYYYMMDDHHMMSS`, `YYYYMMDD_HHMMSS(mmm)` ve ayrık `YYYY-MM-DD` formatlarını başarıyla çıkarıyor; UUID/hex adları eliyor.
  - `extract_whatsapp_batch_info()` (satır 155–163): `(YYYYMMDD, sequence_number)` döndürüyor.
  - `classify_media_source()` (satır 173–198): `"whatsapp"`, `"messaging"`, `"camera"`, `"social_dl"`, `"screenshot"` sınıflandırmasını yapıyor.
- `src/db_schema.py` (satır 53–56): `taken_at_ms`, `timezone_offset_ms`, `uploaded_at_ms`, `filename_parsed_ts_ms` sütunları zaten var; ayrıca `people_clusters` ve `photo_people` tabloları (satır 126–143) kişi kümelerini tutuyor.
- **Eksikler:**
  1. `parse_date_from_filename` alt sınırı `1990` olduğundan eski taranmış arşiv adları (`1978_yaz_tatili.jpg`, `1984-06-12_mezuniyet.jpg`) yakalanamıyor.
  2. `taken_at_ms` değerinin **güven düzeyi (`date_confidence`)** veya kaynağı (`exif` vs `filename` vs `upload_fallback` vs `visual_era_estimate`) veritabanında izlenmiyor. WhatsApp'tan gelen ve EXIF'i silinmiş bir fotoğrafın `taken_at_ms` alanı Google Photos tarafından yükleme/indirme tarihine set edildiğinde, sistem bunu gerçek çekim tarihi sanarak yanlış kronolojik albümlere/olaylara yerleştirebiliyor.
  3. Taranmış analog fotoğraflar için VLM dönem/on yıl tahmini (`estimated_era`) veya `people_clusters` üzerinden yaş/dönem çapraz doğrulaması bulunmuyor.

### 3.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Tarih Güvenilirlik Etiketi (`date_source` / `date_confidence`) ve Anomali Tespiti (`src/metadata_utils.py`, `src/db_schema.py`):**
  - `parse_date_from_filename` yıl aralığını `1900 <= year <= 2039` olarak genişletin (eski taramalar için).
  - Her fotoğraf için deterministik bir `date_confidence` skoru hesaplayın:
    - `high`: `source_hint in ("camera", "live_camera")` ve `taken_at_ms` geçerli (epoch anomalisi yok, `taken_at_ms <= uploaded_at_ms + 1 gün`).
    - `medium`: `filename_parsed_ts_ms` mevcut (`whatsapp`/`messaging`) ve `|taken_at_ms - filename_parsed_ts_ms| <= 48 saat`.
    - `low_upload_fallback`: `source_hint in ("whatsapp", "social_dl", "other")` ve `|taken_at_ms - uploaded_at_ms| < 5 dakika` (EXIF silinmiş, Google Photos yükleme saatini çekim tarihi yapmış!).
- **[P1] VLM Görsel Dönem & Analog Tarama Tespiti (`src/models.py`, Faz 2 Prompt):**
  - Yalnızca `date_confidence == "low_upload_fallback"` veya `source_hint == "other"` olan şüpheli karelere yönelik (veya genel 3×3 contact sheet şemasına isteğe bağlı hafif alan olarak) `is_scanned_old_photo: bool` ve `estimated_decade: str` (`"1970s"`, `"1980s"`, `"1990s"`, `"2000s"`, `"modern"`, `"unknown"`) alanları ekleyin.
  - **Önyargı Koruması (Blind Dates bulgusu):** VLM prompt'una *"Sırf siyah-beyaz filtre veya nostaljik renk tonu var diye eski dönem tahmini yapma; kıyafet, araç, ekran/telefon, fotoğraf kenarlığı/tarama dokusu ve mimari ipuçlarına bak"* talimatını ekleyin.
- **[P2] Kişi Kümesi (`people_clusters`) Tabanlı Göreli Tarih Çapası (Paplhám & Franc, WACV 2026 esinli):**
  - Tarih güvenilirliği düşük (`low_upload_fallback`) ancak `photo_people` tablosunda 1+ kişi kümesine bağlı bir fotoğraf için, aynı kişi kümelerinin yüksek güvenilirlikli fotoğraflarındaki zamansal dağılımı referans alarak olası yıl aralığı (`[min_year, max_year]`) öneren çevrimdışı bir bağlam çözücü ekleyin.

---

## 4. Doğal Dil Albüm Anlatısı / Başlıklandırma (Storytelling) ve Otomatik Alt-Etiket (Alt-Text) Üretimi

### 4.1 Literatür ve Teknik Bulgular

#### A. Albüm Düzeyinde Görsel Hikâyeleştirme (Visual Storytelling & Album Summarization)
1. **VIST (Visual Storytelling Dataset) — Huang et al. (NAACL-HLT 2016):**
   - 10.117 Flickr albümü ve 210.819 benzersiz fotoğraftan oluşan VIST, **tekil görüntü başlıklandırma (Image Captioning — DII: Descriptions of Images in Isolation)** ile **albüm düzeyinde hikâye anlatımı (SIS: Stories of Images in Sequence)** arasındaki temel farkı ortaya koymuştur. Tekil başlıklar nesneleri listeler (*"Bir masada pasta ve insanlar var"*), albüm anlatısı ise kronolojik ilerleme, olay akışı ve duygusal/bağlamsal bütünlük kurar (*"Akşam ailesiyle buluşup doğum günü pastasını kestiler"*).
2. **Uçtan Uca Albüm Özetleme — Yu, Bansal & Berg (EMNLP 2017, *Hierarchically-Attentive RNN for Album Summarization and Storytelling*):**
   - Büyük albümlerde (10–50+ fotoğraf) tüm karelerden tek seferde özet çıkarmak yerine üç aşamalı bir mimari önermiştir: **(1) Album Encoder** (tüm fotoğrafların bağlamsal kodlanması), **(2) Photo Selector** (albümü en iyi temsil eden 5–8 anahtar karenin çeşitlilik/önem sırasına göre seçilmesi — DPP/sıralama kaybı ile), **(3) Story Generator** (seçilen anahtar kareler üzerinden tutarlı anlatı üretimi).
3. **Değerlendirme ve Tutarlılık — RoViST (Findings of NAACL 2022) & Güncel VLM Yaklaşımları (2024–2025):**
   - Klasik n-gram metriklerinin (BLEU/ROUGE) hikâye kalitesiyle zayıf korelasyon gösterdiği; iyi bir albüm anlatısının **görsel temellendirme (visual grounding — uydurma/halüsinasyon olmaması)**, **tekrarsızlık (non-redundancy)** ve **anlatı tutarlılığı (coherence)** boyutlarında değerlendirilmesi gerektiği kanıtlanmıştır.
   - Modern VLM + LLM boru hatlarında, her fotoğraf için önceden çıkarılmış yapısal meta veriler (`visual_summary`, `activity_label`, `geo_city`, `taken_at_ms`, anonimleştirilmiş `people_hint`) kronolojik olarak gruplanıp (gün/alt-olay kırılımlarıyla) bir metin/çok-kipli LLM'e verildiğinde, sıfırdan tüm ham görselleri tekrar göndermeden çok düşük maliyetle yüksek kaliteli albüm özeti ve başlığı üretilebilmektedir.

#### B. WCAG 2.2 ve IPTC Erişilebilirlik Alt-Metin Standartları
1. **W3C WCAG 2.2 Başarı Kriteri 1.1.1 (Non-text Content — Seviye A) ve `alt` Karar Ağacı:**
   - Her bilgilendirici görsel, eşdeğer amacı taşıyan bir metin alternatifine sahip olmalıdır; yalnızca dekoratif görseller `alt=""` alır.
   - **Alt-Metin Yazım Kuralları (W3C WAI, Harvard Digital Accessibility, EAA 2025):**
     - **Kısa ve öz:** Genellikle 1–2 cümle; ekran okuyucuların (JAWS, NVDA, VoiceOver) akıcı okuması için yaygın endüstri konvansiyonu **≤ 125–150 karakter** (kesin bir WCAG tavanı olmasa da pratik üst sınır).
     - **"Fotoğrafı / görseli" gibi gereksiz öneklerden kaçın:** Ekran okuyucu zaten öğenin görsel olduğunu anons eder (*"Bir sahilin fotoğrafı"* yerine *"Gün batımında dalgalı kumsalda yürüyen iki kişi."*). Ancak illüstrasyon, ekran görüntüsü, harita veya belge/fiş gibi biçim farkı anlam taşıyorsa belirtilmelidir.
     - **Bağlam ve amaç odaklılık:** Görselin neyi anlattığı ön planda olmalı; yanındaki albüm başlığı veya metinle birebir tekrar yapılmamalıdır.
     - **Metin içeren görseller (ekran görüntüsü, tabela, belge):** Okunabilir kritik metin OCR/VLM ile alt-metne dahil edilmelidir.
     - **Nokta ile bitir:** Ekran okuyucunun doğru duraklaması için cümle sonuna nokta konur.
2. **IPTC Photo Metadata Standard (2021.1 – 2025.1) Erişilebilirlik Alanları:**
   - IPTC, erişilebilirlik metinlerini geleneksel fotoğraf açıklaması/başlığından (`dc:description` / `IPTC:Caption-Abstract` — kim, ne, nerede, ne zaman) **kesin olarak ayırmıştır**:
     - `XMP-iptcCore:AltTextAccessibility` (`Lang Alt`): Kısa ekran okuyucu alt-metni (≤ 1–2 cümle, görselde yalnızca görüneni aktarır).
     - `XMP-iptcCore:ExtDescrAccessibility` (`Lang Alt`): Kısa alt-metnin yetersiz kaldığı karmaşık görseller (grafik, infografik, yoğun sahne) için uzun açıklama; `AltTextAccessibility` metnini tekrarlamaz.
   - Bu alanlar ExifTool (`-XMP-iptcCore:AltTextAccessibility=...`) ile standart XMP içine gömülebilir ve Adobe Bridge, Photo Mechanic gibi profesyonel araçlarca okunur.

#### C. Google Photos Açıklama ve Yerel Aranabilir Metadata Zenginleştirme
- Google Photos her fotoğrafta bir `description` alanı (Web RPC `lcxiM` içinde `description_short`, `EWgK9e` içinde `description_full`) barındırır; bu alan Google Photos arama motoru tarafından doğrudan indekslenir.
- Ancak proje güvenlik ilkeleri gereği kullanıcı açıkça istemedikçe mevcut kullanıcı açıklamalarının üzerine yazılmamalıdır (`description` boşsa opsiyonel zenginleştirme veya yalnızca yerel SQLite FTS5 + dışa aktarılabilir XMP/JSON katmanı).

### 4.2 Mevcut Kod Tabanımızla Bağlantı

- `src/db_schema.py`:
  - `albums.description_enriched` (satır 17): Mevcut albümler için Faz 2'de örnek karelerden üretilen kısa tematik profili saklıyor (`AlbumRowEnrichment.enriched_summary`, `src/models.py` satır 203–205). Ancak bu alan yalnızca **mevcut albümleri eşleştirme (centroid/routing)** amaçlı kullanılıyor; yeni oluşturulan albümler için zengin doğal dil anlatısı (narrative summary) veya kronolojik hikâye üretimi henüz yok.
  - `vision_analyses.visual_summary` (satır 89): Her analiz edilen fotoğraf için 5–12 kelimelik olgusal görsel özet (`GridCellAnalysis.visual_summary`, `src/models.py` satır 163) üretiliyor. Bu alan, WCAG alt-metni için mükemmel bir temel taşıdır; ancak şu an WCAG kurallarına (≤125 karakter kontrolü, önek temizliği, noktalama, ekran görüntüsü/belge metni kuralı) göre doğrulanmamakta ve yerel tam-metin arama (SQLite FTS5) indeksine bağlı değildir.
  - `photos.description` (satır 51): Google Photos'tan gelen mevcut açıklama saklanıyor; ancak otomatik alt-metin veya IPTC XMP dışa aktarım boru hattı bulunmuyor.

### 4.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Yerel Tam-Metin Arama (SQLite FTS5) ve WCAG Uyumlu Alt-Text Üretim Kuralı (`src/db_schema.py`, `src/models.py`):**
  1. `vision_analyses` tablosuna `alt_text TEXT` (WCAG 2.2 SC 1.1.1 uyumlu, 1 cümle, ≤ 125 karakter, "fotoğrafı/görüntüsü" öneki olmayan, nokta ile biten erişilebilirlik metni) alanı ekleyin veya mevcut `visual_summary` üretim prompt'unu doğrudan WCAG kurallarına hizalayarak sıfır ek token maliyetiyle elde edin.
  2. `photos` + `vision_analyses` (`visual_summary`, `alt_text`, `tags_json`, `activity_label`, `geo_city`, `description`) üzerinde bir **SQLite FTS5 sanal tablosu (`photos_fts`)** oluşturarak yerel arşivde anlık doğal dil araması sağlayın.
- **[P1] Yeni ve Mevcut Albümler İçin İki Aşamalı Albüm Anlatısı Üretici (VIST / Yu et al. Mimarisi):**
  - Faz 3'te bir albüm kümesi kesinleştiğinde, tüm ham görselleri tekrar VLM'ye göndermek yerine:
    1. **Anahtar Kare Seçimi:** Kümedeki fotoğraflardan zaman dilimine ve görsel çeşitliliğe (embedding uzaklığı + `sharpness_score` + `is_favorite`) göre 5–8 temsilci kare seçin.
    2. **Anlatı Sentezi:** Seçilen karelerin `visual_summary`, `activity_label`, `geo_city`, `taken_at_ms` ve gizlilik-güvenli `people_hint` verilerini kronolojik sırayla bir metin LLM'e verip 2–3 cümlelik akıcı bir **Albüm Anlatısı (`albums.narrative_summary`)** üretin.
    3. **Temellendirme (Grounding) Kontrolü:** Prompt'ta yalnızca girdi meta verilerinde bulunan yer, aktivite ve görsel unsurların kullanılması (halüsinasyon yasağı) zorunlu kılınır.
- **[P2] IPTC XMP Erişilebilirlik Dışa Aktarımı ve Opsiyonel Google Photos Açıklama Senkronizasyonu:**
  - Yerel raporlama/dışa aktarım komutuna, her fotoğraf için IPTC Photo Metadata 2025.1 uyumlu JSON/XMP sidecar çıktısı (`XMP-iptcCore:AltTextAccessibility` ← `alt_text`, `dc:description` ← `visual_summary`, `dc:subject` ← `tags`) üretme özelliği ekleyin.
  - İleri aşamada, yalnızca kullanıcının açık onayı (`--enrich-empty-descriptions`) ve `photos.description` alanı tamamen boş olan öğeler için Google Photos açıklama alanına güvenli yazım (opt-in) seçeneği sunulabilir.

---

## Önceliklendirilmiş Uygulama Yol Haritası (Özet)

| Öncelik | Alt Konu | Hedef Modül | Beklenen Etki |
|---|---|---|---|
| **P0** | Live Photo `skip_videos` koruması | `src/auth_and_scraper.py` | Motion/Live Photo'ların yanlışlıkla video diye atlanmasını önler |
| **P0** | RAW uzantı & normalize stem tespiti | `src/metadata_utils.py` | DSLR & Pixel RAW+JPEG eşleştirmesinin temelini kurar |
| **P0** | Tarih güvenilirliği (`date_confidence`) + 1900–2039 yıl desteği | `src/metadata_utils.py`, `src/db_schema.py` | EXIF'siz WhatsApp/sosyal medya tarihlerinin kronolojiyi bozmasını engeller |
| **P0** | WCAG uyumlu `alt_text` kuralı + SQLite FTS5 indeksi | `src/db_schema.py`, `src/models.py` | Ek token maliyeti olmadan erişilebilirlik ve anlık yerel arama sağlar |
| **P1** | RAW+JPEG ikiz birleştirme (`size_bytes` + `raw_pair_group_id`) | `src/database.py`, `src/auth_and_scraper.py` | RAW+JPEG arşivlerinde VLM maliyetini %50 düşürür, çift albümlemeyi bitirir |
| **P1** | Kopuk Apple Live Photo (`HEIC+MOV`) eşleştirici | `src/metadata_utils.py`, `src/database.py` | Kopuk kısa `.MOV` yan dosyalarının albümleri kirletmesini önler |
| **P1** | Şüpheli taramalar için VLM dönem tahmini (`estimated_decade`) | `src/models.py`, Faz 2 prompt | Eski taranmış analog fotoğrafları modern yükleme tarihinden ayırır |
| **P1** | Temsilci kare tabanlı albüm anlatısı (`narrative_summary`) | Faz 3 planlayıcı, `src/db_schema.py` | Albümlere insan okunabilir hikâye özeti ve zengin raporlama kazandırır |
| **P2** | `people_clusters` destekli göreli tarih çapası | `src/database.py` | Aile arşivlerinde tarihsiz kareler için yıl aralığı tahmini |
| **P2** | IPTC XMP (`AltTextAccessibility`) dışa aktarımı & yerel Motion Photo ayrıştırıcı | Yeni yardımcı modüller | Standartlara tam uyumlu taşınabilir arşiv ve erişilebilirlik çıktısı |

---

## Kaynaklar ve Referanslar

| # | Kaynak / Makale / Spesifikasyon | Kategori | URL |
|---|---|---|---|
| 1 | Android Developers — *Motion Photo Format 1.0 Specification* | Standart / Spesifikasyon | https://developer.android.com/media/platform/motion-photo-format |
| 2 | FindUtils — *How Live Photos Work: HEIC, MOV and the Content Identifier That Pairs Them* | Teknik Rehber (Apple) | https://findutils.com/blog/how-live-photos-work-heic-mov-and-the-content-identifier-that-pairs-them |
| 3 | LivePhotoTools — *The Live Photo Format Explained (.livp, HEIC + MOV)* | Teknik Spesifikasyon | https://livephototools.com/docs/live-photo-format |
| 4 | doodspav/motionphoto — *Google and Samsung Motion Photo (SEF / SEFH / SEFT) Binary Format* | Açık Kaynak Referans | https://github.com/doodspav/motionphoto |
| 5 | PetrVys/MotionPhoto2 — *Mux HEIC and JPG Live Photos into Google/Samsung Motion Photos (mpv2/mpv3)* | Açık Kaynak Referans | https://github.com/PetrVys/MotionPhoto2 |
| 6 | Zeitkapsl — *Live and Motion Photos Support (XMP & MP4 `ftyp` Fallback)* | Mühendislik Makalesi | https://zeitkapsl.eu/en/articles/live-photos |
| 7 | Google Photos Help — *Back up photos & videos (Supported RAW, Live & Motion Photo Formats)* | Resmî Dokümantasyon | https://support.google.com/photos/answer/6193313?hl=en |
| 8 | Immich-Go — *Technical Documentation: RAW + JPEG Pairing & Supported Formats* | Açık Kaynak Mimari | https://raw.githubusercontent.com/simulot/immich-go/main/docs/technical.md |
| 9 | Immich Stack — *Real-World Examples: RAW + JPEG Pairing (Canon, Nikon, Sony, Fuji, Pixel, ProRAW)* | Açık Kaynak Mimari | https://majorfi.github.io/immich-stack/how-to/real-world-examples |
| 10 | Immich Discussions #23397 — *RAW + JPEG Sidecar Semantics vs. Automatic Stacking* | Mimari Tartışma | https://github.com/immich-app/immich/discussions/23397 |
| 11 | Palermo, F., Hays, J., & Efros, A. A. (ECCV 2012) — *Dating Historical Color Images* | Akademik Makale | http://graphics.cs.cmu.edu/projects/historicalColor/HistoricalColor-ECCV2012.pdf |
| 12 | Müller, E., Springstein, M., & Ewerth, R. (ECIR 2017) — *"When Was This Picture Taken?" – Image Date Estimation in the Wild (DEW)* | Akademik Makale | https://www.semanticscholar.org/paper/%22When-Was-This-Picture-Taken%22-Image-Date-Estimation-M%C3%BCller-Springstein/abd5617644181ec7ffbff650538fadb3ea9d97e3 |
| 13 | Molina, A. et al. (ICDAR 2021) — *Date Estimation in the Wild of Scanned Historical Photos: An Image Retrieval Approach* | Akademik Makale | https://ar5iv.labs.arxiv.org/html/2106.05618 |
| 14 | Wevers, M., van Noord, N. et al. (2023) — *Blind Dates: Examining the Expression of Temporality in Historical Photographs* | Akademik Makale | https://arxiv.org/pdf/2310.06633 |
| 15 | Paplhám, J., & Franc, V. (WACV 2026) — *Photo Dating by Facial Age Aggregation* | Akademik Makale | https://openaccess.thecvf.com/content/WACV2026/papers/Paplham_Photo_Dating_by_Facial_Age_Aggregation_WACV_2026_paper.pdf |
| 16 | MetaRemove — *Do WhatsApp, Instagram, TikTok and Telegram Remove Metadata?* | Teknik / Adli Analiz | https://metaremove.com/en/blog/do-whatsapp-instagram-tiktok-telegram-remove-metadata |
| 17 | ViewExif — *Does WhatsApp Remove EXIF Data? Photos, Dates, and GPS Explained* | Teknik Rehber | https://www.viewexif.com/blog/does-whatsapp-remove-exif-data |
| 18 | Yu, L., Bansal, M., & Berg, T. L. (EMNLP 2017) — *Hierarchically-Attentive RNN for Album Summarization and Storytelling (VIST)* | Akademik Makale | https://aclanthology.org/D17-1101.pdf |
| 19 | RoViST (Findings of NAACL 2022) — *Learning Robust Metrics for Visual Storytelling* | Akademik Makale | https://aclanthology.org/2022.findings-naacl.206.pdf |
| 20 | Survey (arXiv:2406.02748) — *Story Generation from Visual Inputs: Techniques, Related Tasks, and Challenges* | Akademik Derleme | https://arxiv.org/html/2406.02748v2 |
| 21 | IPTC — *IPTC Photo Metadata Standard 2025.1 (`AltTextAccessibility` & `ExtDescrAccessibility`)* | Standart / Spesifikasyon | https://www.iptc.org/std/photometadata/specification/IPTC-PhotoMetadata |
| 22 | W3C WAI — *An `alt` Decision Tree & Images Tutorial (WCAG SC 1.1.1)* | Standart / Rehber | https://www.w3.org/WAI/tutorials/images/decision-tree |
| 23 | W3C WAI — *Understanding Success Criterion 1.1.1: Non-text Content* | Standart / Spesifikasyon | https://www.w3.org/WAI/WCAG21/Understanding/non-text-content.html |
| 24 | Harvard Digital Accessibility Services — *Write Helpful Alt Text to Describe Images* | Erişilebilirlik Rehberi | https://accessibility.huit.harvard.edu/describe-content-images |
