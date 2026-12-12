# Domain 25: Tam Veri Taşınabilirliği, Küresel Yerelleştirme ve Çevrimdışı Fotoğraf Kitabı / Galeri Üretimi

Bu doküman, **Google Photos AI Organizer** projesinin **veri dışa aktarım ve taşınabilirlik standartları** (XMP Sidecar, IPTC Photo Metadata, GeoJSON RFC 7946, SQLite → Parquet/DuckDB), **TR/EN ötesinde küresel yerelleştirme mimarisi** (RTL Arapça/İbranice/Farsça arayüz, CJK kelime bölümleme ve başlık uzunluğu kuralları, çok dilli tarih-yasak regex'leri, Fluent/gettext/JSON i18n) ve **sunucusuz çevrimdışı statik web galerisi ile otomatik PDF fotoğraf kitabı üretimi** konularındaki uluslararası standartları, akademik algoritmaları ve mühendislik kıyaslamalarını içerir.

---

## 1. Tam Veri Taşınabilirliği ve Standart Dışa Aktarım Formatları

Kullanıcıların AI ile düzenlenmiş albüm, etiket, kişi, konum ve gömme (embedding) verilerini yalnızca yerel SQLite veritabanında veya Google Fotoğraflar bulutunda tutmak yerine **açık, satıcıdan bağımsız (vendor-neutral)** standartlara aktarabilmesi uzun vadeli dijital arşivleme (digital preservation) açısından kritiktir.

### 1.1 XMP Sidecar (ISO 16684-1) ve Dublin Core / Lightroom Eşlemesi

Adobe tarafından geliştirilen ve **ISO 16684-1** ile standartlaştırılan **XMP (Extensible Metadata Platform)**, XML/RDF tabanlı bir üstveri kapsayıcısıdır. RAW, HEIC, MP4/MOV gibi dosyalara doğrudan gömülmesinin riskli veya yavaş olduğu senaryolarda `.xmp` uzantılı **sidecar (yan dosya)** olarak saklanır.

* **Dosya Adlandırma Kuralı:**
  * Darktable / DigiKam / PhotoPrism uyumu için `IMG_1234.JPG.xmp` (tam dosya adı + `.xmp`) veya Adobe Lightroom uyumu için `IMG_1234.xmp` (kök ad + `.xmp`) konvansiyonu kullanılır. Taşınabilirlik için `photo.jpg.xmp` varsayılan, Lightroom modu ise opsiyonel bayrak olarak sunulmalıdır.
* **Temel XMP Ad Alanları (Namespaces):**
  * **Dublin Core (`dc:`):** `dc:title` (albüm/fotoğraf başlığı), `dc:description` (AI görsel özeti / `visual_summary`), `dc:subject` (düz anahtar kelimeler / `rdf:Bag` listesi).
  * **Adobe Lightroom (`lr:`):** `lr:hierarchicalSubject` — Hiyerarşik etiketleme için endüstri standardıdır (ör. `Seyahat|Japonya|Kyoto`, `Tema|Doğa|Gün Batımı`).
  * **XMP Basic (`xmp:`):** `xmp:Rating` (1–5 yıldız, estetik skora göre), `xmp:Label` (renk etiketi), `xmp:CreateDate`.
* **Gerçek Dünya Birlikte Çalışabilirlik Tuzağı (Immich #28015 Vakası):**
  * Bazı fotoğraf yönetim sistemleri (ör. Immich'te raporlanan #28015 hatası), dosyada hem `XMP-lr:HierarchicalSubject` hem de `XMP-dc:Subject` / `IPTC:Keywords` bulunduğunda düz etiketleri yok sayabilmektedir. Bu nedenle XMP sidecar üretirken hem `dc:subject` (`rdf:Bag`) hem de `lr:hierarchicalSubject` (`rdf:Bag`) tutarlı ve senkronize biçimde yazılmalı, `ExifTool` (`exiftool -j`) doğrulamasından geçirilmelidir.

### 1.2 IPTC Photo Metadata Standardı (2024.1)

**IPTC Photo Metadata Standard 2024.1**, haber ajansları, DAM (Digital Asset Management) sistemleri ve modern fotoğraf arşivleri için semantik alanları tanımlar. XMP içinde iki şema ile taşınır:

| Alan | XMP Ad Alanı / Etiketi | Proje Veri Karşılığı | Açıklama |
| :--- | :--- | :--- | :--- |
| **Anahtar Kelimeler** | `dc:subject` + `IPTC:Keywords` | `theme`, `tags` | Düz kavram etiketleri |
| **Gösterilen Kişiler** | `Iptc4xmpExt:PersonInImage` | Yüz kümesi / kişi adları | `people_pets` arketipi için standart liste |
| **Etkinlik** | `Iptc4xmpExt:Event` | `event_celebration` başlığı | Düğün, mezuniyet, konser vb. etkinlik adı |
| **Gösterilen Konum** | `Iptc4xmpExt:LocationShown` | `location_name`, GPS | Ülke, şehir, alt konum (`Sublocation`) yapısı |
| **Görsel Açıklama** | `dc:description` / `Iptc4xmpCore:AltTextAccessibility` | `visual_summary` | Erişilebilirlik ve tam metin arama açıklaması |

### 1.3 GeoJSON (RFC 7946) ile Konum ve Seyahat Rotaları

IETF **RFC 7946** (Ağustos 2016) standardına göre **GeoJSON** (`application/geo+json` MIME tipi), web haritaları ve coğrafi veri paylaşımı için evrensel formattır.

* **Zorunlu Kurallar:**
  * Koordinat sırası daima **`[boylam, enlem]`** (ve opsiyonel `[boylam, enlem, yükseklik]`) şeklindedir — `[lat, lon]` hatası yapılmamalıdır.
  * Referans sistemi yalnızca **WGS 84 (EPSG:4326)**'dır (2008 taslağındaki `crs` alanı RFC 7946'da kaldırılmıştır).
  * Çokgenlerde (Polygon) dış halkalar saat yönünün tersine (right-hand rule) sarılır.
* **Fotoğraf ve Seyahat İzi Modellemesi:**
  * Her jeo-etiketli fotoğraf bir `Feature` (`geometry.type: "Point"`) olarak kodlanır; `properties` içinde `media_key`, `timestamp_utc`, `album_title`, `location_name`, `thumb_rel_path` taşınır.
  * Aynı seyahat kümesindeki fotoğraflar kronolojik sıralanarak bir `LineString` (veya çok günlü gezilerde `MultiLineString`) rota katmanı üretilir; harita odaklaması için kök nesneye `bbox: [minLon, minLat, maxLon, maxLat]` eklenir.
  * Çok büyük arşivler (50.000+ nokta) için satır akışlı **GeoJSON-Sequence (RFC 8142)** veya ikili **FlatGeobuf** alternatif olarak sunulabilir.

### 1.4 SQLite → Parquet / DuckDB Analitik Dışa Aktarımı

Kullanıcıların binlerce fotoğrafın gömme vektörlerini (embeddings), LLM analizlerini ve zaman serisi istatistiklerini Python/R/BI araçlarında sorgulayabilmesi için sütun tabanlı **Apache Parquet** formatı en verimli seçenektir.

* **WAL-Güvenli Anlık Görüntü (Snapshot):** SQLite veritabanı çalışırken kilit çakışması yaşamamak için önce `VACUUM INTO 'snapshot.db'` (veya `sqlite3.Connection.backup()`) ile tutarlı bir kopya alınmalıdır.
* **DuckDB `sqlite_scanner` Pipeline'ı:**
  * DuckDB'nin çekirdek `sqlite` eklentisi doğrudan SQLite tablolarını okuyup ZSTD sıkıştırmalı Parquet dosyalarına dönüştürebilir:
    ```sql
    INSTALL sqlite; LOAD sqlite;
    ATTACH 'snapshot.db' AS src (TYPE SQLITE, READ_ONLY);
    COPY src.photos TO 'photos.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);
    ```
* **Performans ve Sıkıştırma Kıyaslaması:**
  * MotherDuck kıyaslamalarına göre ZSTD sıkıştırmalı Parquet dosyaları eşdeğer CSV'ye kıyasla **~6,8 kat daha küçük** ve analitik sorgularda **22–60 kat daha hızlıdır**.
  * Vektör gömmeleri (`embedding`) Parquet içinde `FIXED_SIZE_LIST<FLOAT>` veya `LIST<FLOAT>` tipiyle saklanarak `PyArrow` / `Polars` / `DuckDB` üzerinde sıfır kopyalama (zero-copy) ile yüklenebilir.

| Dışa Aktarım Formatı | Standart / RFC | Birincil Kullanım Amacı | Önerilen Python Aracı | Güçlü / Zayıf Yönü |
| :--- | :--- | :--- | :--- | :--- |
| **XMP Sidecar** | ISO 16684-1 | Lightroom, Darktable, Immich, PhotoPrism senkronizasyonu | `ExifTool` (JSON/XMP) veya `lxml` şablonu | Orijinal dosyayı bozmaz; dosya sayısını 2x artırır |
| **IPTC Core/Ext** | IPTC 2024.1 | Kişi, etkinlik, konum ve erişilebilirlik alt metni | `ExifTool` / `pyexiv2` | Endüstri standardı; ikili IIM eskimiştir, XMP tercih edilmeli |
| **GeoJSON** | IETF RFC 7946 | Seyahat rotaları (`LineString`) ve fotoğraf noktaları (`Point`) | `json` (standart kütüphane) | Leaflet/MapLibre ile doğrudan çalışır; 100k+ noktada dosya büyür |
| **Parquet (ZSTD)** | Apache Parquet | Analitik sorgular, vektör gömme yedeği, BI raporlama | `duckdb` (`sqlite_scanner`) / `pyarrow` | 6.8x sıkıştırma, 22-60x hızlı okuma; insan tarafından okunamaz |

---

## 2. TR/EN Ötesinde Küresel Yerelleştirme (i18n & l10n)

Mevcut kod tabanında yerelleştirme yalnızca Türkçe (`tr`) ve İngilizce (`en`) ile sınırlıdır. Küresel ölçekte Arapça/İbranice/Farsça (RTL), Çince/Japonca/Korece (CJK) ve başlıca Avrupa dillerini (DE/FR/ES/PT/IT) desteklemek için hem arayüz hem de NLP/güvenlik katmanları yeniden tasarlanmalıdır.

### 2.1 Sağdan Sola (RTL) Arayüz Mimarisi (Arapça, İbranice, Farsça, Urduca)

Dünyada 500 milyondan fazla kullanıcı sağdan sola (RTL) alfabeler kullanmaktadır. RTL desteği yalnızca metni çevirmek değil, düzen akışını ve çift yönlü (bidirectional) metinleri doğru yönetmektir:

* **HTML Yön Belirteci:** Kök etikete `<html lang="ar" dir="rtl">` (veya dinamik olarak `document.documentElement.dir = isRtl ? "rtl" : "ltr"`) eklenmelidir. Kullanıcı tarafından girilen karışık alfabeli albüm başlıklarında veya dosya adlarında **Unicode Çift Yönlü Algoritması (UAX #9)** koruması için `<bdi>` etiketi veya `dir="auto"` kullanılmalıdır.
* **CSS Mantıksal Özellikleri (CSS Logical Properties):**
  * Fiziksel `margin-left`, `padding-right`, `left`, `right`, `border-left`, `text-align: left` kuralları yerine **mantıksal eşdeğerleri** kullanılmalıdır: `margin-inline-start`, `padding-inline-end`, `inset-inline-start`, `border-inline-start`, `text-align: start`.
  * CSS Flexbox ve Grid, `dir="rtl"` altında eksen yönünü otomatik olarak tersine çevirir; fiziksel konumlandırma kullanılmadığı sürece ek RTL CSS dosyasına gerek kalmaz.
* **İkon Aynalama (Icon Mirroring) Kuralları:**
  * **Aynalanması gerekenler:** Yön belirten oklar (`←` / `→`), geri/ileri navigasyon ikonları, kenar çubuğu açma/kapama okları (`transform: scaleX(-1)`).
  * **Aynalanmaması gerekenler:** Kamera ikonu, oynat/duraklat (play/pause), onay işareti (checkmark), saat/takvim ikonları ve fotoğraf küçük resimleri.
* **Sayı ve Tarih Biçimlendirme:** `Intl.NumberFormat(locale)` ve `toLocaleString(locale)` kullanılarak Arapça Doğu rakamları (`٠١٢٣٤٥٦٧٨٩`) veya Batı rakamları yerel tercihe göre işlenmelidir.

### 2.2 CJK (Çince, Japonca, Korece) Kelime Bölümleme ve Başlık Uzunluğu Kuralları

CJK dilleri kelimeler arasında boşluk kullanmaz; bu durum hem albüm adı benzerlik eşleşmesini hem de arayüz metin kırmayı (line-wrapping) etkiler:

* **Kelime Bölümleme (Word Segmentation) Motorları:**
  * **Çince (ZH):** `jieba` (hafif, Python saf/C hibrit, `cut` ve `cut_for_search` modları) veya `pkuseg`.
  * **Japonca (JA):** `MeCab` (C++ tabanlı en hızlı motor) veya `SudachiPy` (Rust/Python bağlamalı güncel sürüm, çoklu bölme modu A/B/C ile bileşik adları yönetir).
  * **Korece (KO):** `kiwipiepy` (C++ tabanlı hızlı ve saf Python kurulumu kolay morfolojik çözümleyici) veya `KoNLPy`.
  * **Tarayıcı / JS Tarafı:** Modern tarayıcıların tamamında yerleşik bulunan **`Intl.Segmenter(locale, { granularity: 'word' })`** (UAX #29), harici paket gerektirmeden CJK arama ve kelime sayımı sağlar.
* **Başlık Uzunluğu ve Bilgi Yoğunluğu:**
  * CJK karakterleri Latin harflerine göre 2–3 kat daha fazla anlam taşır. İngilizce/Türkçe için 40–60 karakterlik bir albüm başlığı sınırı, CJK dillerinde **15–25 karakter** ile eşdeğerdir. Sabit karakter sınırı yerine görsel genişlik (`wcswidth` / `east_asian_width`) veya dile özgü eşik kullanılmalıdır.
* **CSS Satır Kırma Kuralları:**
  * Korece kelimeler boşlukla ayrıldığı için **`word-break: keep-all`** kullanılmalıdır (aksi halde heceler ortadan bölünür).
  * Çince ve Japonca için varsayılan `word-break: normal` + `overflow-wrap: break-word` uygulanmalı; uzun dosya adları/URL'ler için `overflow-wrap: anywhere` tercih edilmelidir.

### 2.3 Çok Dilli Tarih-Yasak Regex'leri ve Unicode Tuzakları

Avrupa (DE, FR, ES, PT, IT) ve Asya/Orta Doğu (JA, KO, AR) dillerinde tarih tabanlı albüm başlıklarını engellemek için Python standart `re` modülünün kritik bir tuzağına dikkat edilmelidir:

* **Python `re` vs `regex` Modülü Tuzağı:**
  * Standart `re` modülünde `\b` (kelime sınırı) ve `\w`, birleşik aksan işaretleri (combining diacritics — NFD formu) ile tutarsız davranabilir. Tüm giriş metinleri önce **`unicodedata.normalize("NFC", text)`** ile normalize edilmeli; mümkünse PyPI **`regex`** modülü (`regex.WORD` bayrağı ve `\p{L}` Unicode harf sınıfı) kullanılmalıdır.
* **Dillere Göre Ay, Mevsim ve Tarih Kalıpları:**

| Dil | Ay Adları (Örnekler) | Mevsim / Zaman İfadeleri | Özgün Tarih / Rakam Kalıpları |
| :--- | :--- | :--- | :--- |
| **DE** | `januar`, `februar`, `märz`, `maerz`, `mai`, `oktober`, `dezember` | `frühling`, `sommer`, `herbst`, `winter`, `letztes jahr` | `DD.MM.YYYY`, `1. Mai` |
| **FR** | `janvier`, `février`, `fevrier`, `août`, `aout`, `décembre` | `printemps`, `été`, `ete`, `automne`, `hiver`, `année` | `1er janvier`, `DD/MM/YYYY` |
| **ES** | `enero`, `febrero`, `marzo`, `abril`, `mayo`, `agosto`, `diciembre` | `primavera`, `verano`, `otoño`, `otono`, `invierno` | `12 de mayo de 2024` |
| **PT** | `janeiro`, `fevereiro`, `março`, `marco`, `maio`, `agosto`, `dezembro` | `primavera`, `verão`, `verao`, `outono`, `inverno` | `12 de maio` |
| **IT** | `gennaio`, `febbraio`, `marzo`, `maggio`, `agosto`, `dicembre` | `primavera`, `estate`, `autunno`, `inverno` | `DD/MM/YYYY` |
| **JA** | `1月`–`12月` (`一月`–`十二月`) | `春`, `夏`, `秋`, `冬`, `去年`, `今年` | `2024年`, İmparatorluk dönemleri (`令和6年` / Reiwa) |
| **KO** | `1월`–`12월` | `봄`, `여름`, `가을`, `겨울`, `작년`, `올해` | `2024년 5월` |
| **AR** | `يناير/كانون الثاني`, `فبراير/شباط`, `مارس/آذار`, `أغسطس/آب` + Hicri (`محرم`, `رمضان`, `شوال`) | `ربيع`, `صيف`, `خريف`, `شتاء`, `العام الماضي` | Doğu Arap rakamları `[٠-٩]{4}` |

### 2.4 i18n Paket Mimarisi: `gettext` vs Mozilla Fluent vs ICU MessageFormat 2 vs JSON

Diller arası çoğul kuralları büyük farklılık gösterir (ör. Japonca/Türkçe 1–2 biçim, İngilizce 2 biçim, Rusça 3–4 biçim, **Arapça 6 CLDR çoğul kategorisi**: `zero`, `one`, `two`, `few`, `many`, `other`).

| Mimari | Dosya Formatı | Çoğul & Dilbilgisi Desteği | Python / JS Ekosistemi | Uygunluk |
| :--- | :--- | :--- | :--- | :--- |
| **GNU `gettext`** | `.po` / `.mo` | Sadece sayısal `Plural-Forms`; cinsiyet/hal desteği zayıf | Python yerleşik `gettext` / `Babel` | Klasik CLI araçları için iyi; karmaşık UI'da yetersiz |
| **Mozilla Fluent** | `.ftl` | Asimetrik çoğul, cinsiyet, hal çekimi, değişken seçiciler | `fluent.runtime` (Python), `@fluent/bundle` (JS) | Doğal ve hatasız çeviriler için **en modern mimari** |
| **ICU MessageFormat 2** | JSON / ARB | Unicode LDML 45+ standardı, tam CLDR çoğul/cinsiyet | `PyICU`, `@messageformat/core` | Kurumsal standart; öğrenme eğrisi yüksek |
| **Anahtar-Değer JSON** | `.json` | Manuel veya `i18next` eklentisi ile CLDR çoğulu | Sıfır bağımlılık (Vanilla JS / Python `json`) | Tek dosyalı çevrimdışı HTML çıktısı için **en pratik** |

---

## 3. Çevrimdışı Statik Web Galerisi ve Paylaşılabilir PDF Fotoğraf Kitabı

### 3.1 Sunucusuz (Zero-Server) Çevrimdışı Statik HTML Galeri Paketi

Bir klasörü zipleyip paylaşılabilen veya tarayıcıda doğrudan `file://` protokolüyle açılabilen statik HTML galerilerinde karşılaşılan temel mühendislik kısıtları şunlardır:

* **`file://` CORS Kısıtı:** Modern tarayıcılar (Chrome, Firefox, Edge), güvenlik nedeniyle `file://` üzerinden `fetch()` veya `XMLHttpRequest` ile harici `.json` dosyalarını okumayı CORS hatasıyla engeller. Bu nedenle tüm galeri indeksi HTML içine `<script type="application/json">` veya `window.__GALLERY_DATA__` olarak gömülmelidir (XSS önlemi için `</` ve `<!--` kaçışlı).
* **Büyük Koleksiyonlarda Performans (10.000+ Fotoğraf):**
  * Tüm `<img>` etiketlerini aynı anda DOM'a basmak tarayıcı belleğini tüketir. **`loading="lazy"`** niteliği ile birlikte **`IntersectionObserver`** tabanlı sanal kaydırma (virtual scrolling) veya albüm içi sayfalama kullanılmalıdır.
  * Görseller WebP (kalite 80–82) veya AVIF formatında 400px küçük resimler olarak `./thumbs/` klasöründe tutulmalıdır; Base64 data URI yalnızca küçük ikonlar veya tek dosyalı kompakt raporlar için uygundur (dosya boyutunu ~%33 şişirir).
  * Izgara düzeni için **Justified Gallery / Pig.js** (satır yüksekliğini koruyarak fotoğraf en-boy oranlarını bozmayan düzen) + tam ekran inceleme için **PhotoSwipe** mimarisi endüstri standardıdır.
* **Harici Sunucusuz Çevrimdışı Harita (Leaflet / Canvas):**
  * OpenStreetMap sunucularına ağ çağrısı yapmadan harita göstermek için iki yol vardır:
    1. **Gömülü Vektör Harita (Zero-Network):** Natural Earth (1:50m veya 1:110m) sınır verisinin TopoJSON/GeoJSON olarak sıkıştırılıp (<300 KB) doğrudan Leaflet vektör katmanına veya HTML5 `<canvas>` / `<svg>` Mercator/Equirectangular çizicisine gömülmesi.
    2. **Çevrimdışı Tile Paketi:** `leaflet.offline` veya **Protomaps PMTiles** (tek dosya vektör/raster tile arşivi; `file://` yerine yerel HTTP veya IndexedDB önbelleği gerektirir). Tamamen sunucusuz paylaşım için **1. yöntem (gömülü Natural Earth GeoJSON + Canvas/Leaflet)** sıfır bağımlılıkla çalışır.

### 3.2 Otomatik PDF Fotoğraf Kitabı Üretimi

AI ile kürasyonu yapılmış bir gezi veya etkinlik albümünü basılabilir/paylaşılabilir bir **PDF Fotoğraf Kitabı**na dönüştürmek için motor seçimi ve sayfa yerleşim algoritması belirleyicidir.

#### PDF Motorları Kıyaslaması

| Motor | Teknoloji / Girdi | Hız ve Bellek | RTL & CJK Desteği | Baskı / Fotoğraf Kitabı Uygunluğu |
| :--- | :--- | :--- | :--- | :--- |
| **Typst** | Rust tabanlı modern dizgi dili (`.typ`) | **En hızlı** (100+ sayfa milisaniyeler içinde); düşük bellek | Yerleşik güçlü Unicode, CJK ve RTL desteği | `typst` Python paketiyle doğrudan PDF üretir; çok sütunlu/ızgaralı kitaplar için ideal |
| **WeasyPrint** | Python + HTML/CSS (`@page` Paged Media) | Orta (~55 ms / basit belge; çok görselli 200+ sayfada RAM artar) | Pango/HarfBuzz sayesinde **mükemmel RTL ve CJK** | Mevcut HTML/CSS şablon bilgisiyle kolay tasarım; PDF/A-1b..PDF/A-4 desteği |
| **ReportLab** | Saf Python Canvas / Platypus API | Çok hızlı, düşük bellek | **Zayıf** (`python-bidi` + `arabic-reshaper` gerekir) | Piksel hassasiyetli teknik raporlar için iyi; karmaşık görsel kitaplarda geliştirme maliyeti yüksek |
| **Playwright / Chromium** | Headless tarayıcı `page.pdf()` | Ağır (Chromium süreci başlatma maliyeti) | Tarayıcı motoruyla tam destek | CSS Grid/Flexbox birebir çalışır ancak masaüstü araç için ağır bağımlılık |

#### Otomatik Sayfa Yerleşim (Photobook Layout) Algoritmaları

Fotoğrafları rastgele kırpmadan, doğal en-boy oranlarını (`aspect_ratio = width / height`) koruyarak sayfalara yerleştirmek için literatürde şu algoritmalar kullanılır:

1. **Blocked Recursive Image Composition (BRIC — C. Brian Atkins):**
   * İkili uzay bölümleme (Binary Space Partitioning — BSP) ağacı kullanır. Yaprak düğümler fotoğraflardır; iç düğümler yatay (`H`) veya dikey (`V`) bölünmeleri temsil eder. Her düğümün en-boy oranı alt düğümlerden yukarı doğru hesaplanır ve sayfa alanını boşluksuz dolduracak şekilde ölçeklenir.
2. **En-Boy Oranı Uyumlu Şablon Seçimi ve Dinamik Programlama (DP):**
   * Önceden tanımlı dengeli sayfa şablonları (ör. 1 tam sayfa hero, 2 dikey yan yana, 1 büyük yatay + 2 küçük kare) tanımlanır.
   * Dinamik programlama (Knuth-Plass satır kırma mantığına benzer) ile ardışık $k \in \{1..4\}$ fotoğraf grubu için kırpma kaybı (crop distortion) + estetik skor cezası minimize edilerek en uygun sayfa kırılımları seçilir.
3. **Baskı ve Anlatı Katmanı:**
   * **Baskı Standartları:** 300 DPI görsel çözünürlüğü, 3 mm taşma payı (bleed), cilt payı (gutter margin) ve sRGB renk profili.
   * **Bölüm Anlatıları (Chapter Narratives):** Her albüm bölümünün başına VLM/LLM tarafından üretilen kısa gezi/etkinlik özeti, tarih aralığı, konum listesi ve GeoJSON rotasından üretilen statik SVG/Canvas harita önizlemesi eklenir.

---

## 4. Mevcut Kod Tabanı ile Eşleştirme (Codebase Mapping)

Projedeki mevcut dosyaların bu bulgularla doğrudan ilişkisi aşağıdadır:

* **`src/safety.py`:**
  * `NOISE_ALBUM_TITLES_SET`, `CATCHALL_ALBUM_TITLES_SET` ve `GENERIC_SUGGESTED_TITLES_SET` yalnızca `tr` ve `en` dizeleri içerir.
  * `_MONTH_TOKENS`, `_SEASON_TEMPORAL_PATTERN`, `_HOLIDAY_THEMATIC_ALLOW_RE` ve `_SINGLE_EVENT_TEMPORAL_PATTERN` yalnızca Türkçe ve İngilizce kalıpları kapsar; standart `re` modülü kullanır ve `unicodedata.normalize("NFC", ...)` uygulanmamıştır.
  * `explain_existing_album_eligibility()` fonksiyonu sabit kodlanmış Türkçe açıklama dizeleri döndürmektedir (yerelleştirilmemiştir).
* **`src/preview_report.py`:**
  * `generate_plan_preview_html()` içinde `eff_lang = "en" if (language or "tr").strip().lower() == "en" else "tr"` satırı dili iki seçenekle sınırlar.
  * `_safe_json_for_script()` fonksiyonu `<script>` içi XSS/etiket kırılmasını önleyerek `file://` CORS kısıtını başarıyla aşmaktadır — bu yapı statik web galerisi ihracı için sağlam bir temeldir.
  * `_to_preview_img_src()` yerel küçük resimleri göreli yola çevirir; ancak harici paylaşılabilir bir zip paketi için küçük resimlerin hedef klasöre kopyalanması (self-contained bundle) gerekir.
* **`src/templates/preview.html` ve `src/templates/preview.js`:**
  * `<html lang="__HTML_LANG__">` etiketinde **`dir="rtl"` / `dir="ltr"`** desteği yoktur.
  * `src/templates/preview.js` içinde `const I18N = { tr: {...}, en: {...} }` sözlüğü düz anahtar-değer biçimindedir ve çoğul (plural) kuralları içermez; CSS'te fiziksel yön özellikleri kullanılmaktadır.

---

## 5. Önceliklendirilmiş Mühendislik Önerileri (P0 / P1 / P2)

### P0 — Kritik / Yüksek Etki, Hızlı Kazanım
1. **Unicode NFC Normalizasyonu ve Çok Dilli Tarih-Yasak Regex Genişletmesi (`src/safety.py`):**
   * `validate_thematic_album_title()` ve `strip_date_tokens()` girişlerine `unicodedata.normalize("NFC", ...)` eklenmesi.
   * `regex` kütüphanesi (`\p{L}`, `regex.WORD`) veya dil paketli ay/mevsim tabloları ile DE, FR, ES, PT, IT, JA, KO, AR tarih kalıplarının eklenmesi.
2. **XMP Sidecar (`.xmp`) ve GeoJSON (RFC 7946) Dışa Aktarımı:**
   * Onaylanan `plan.json` ve SQLite üstverisinden `dc:subject`, `dc:description`, `lr:hierarchicalSubject` ve `Iptc4xmpExt` alanlarını içeren `.xmp` yan dosyaları ile jeo-etiketli `FeatureCollection` (`Point` + `LineString`) GeoJSON üretici CLI komutu (`export --format xmp|geojson`).
3. **HTML `dir` Özniteliği ve CSS Mantıksal Özellikleri (`src/templates/`):**
   * `preview.html` içine `dir="__HTML_DIR__"` eklenmesi ve `preview.css` içindeki fiziksel `left`/`right` boşluklarının `margin-inline-start` / `padding-inline-end` ile değiştirilmesi.

### P1 — Orta Vadeli Mimari İyileştirmeler
1. **DuckDB / Parquet Analitik Dışa Aktarımı:**
   * `VACUUM INTO` ile WAL-güvenli anlık görüntü alıp DuckDB `sqlite_scanner` üzerinden ZSTD sıkıştırmalı `.parquet` (gömme vektörleri dahil) dışa aktarımı.
2. **Taşınabilir Çevrimdışı Statik Web Galeri Paketi:**
   * `preview_report.py` mantığının genişletilerek küçük resimleri (`thumbs/*.webp`) ve gömülü Natural Earth vektör GeoJSON haritasını tek bir taşınabilir klasöre (`export_gallery/`) kopyalayan, sunucusuz `file://` uyumlu arşiv üreticisi.
3. **CLDR Uyumlu i18n Paketi ve CJK Bölümleme:**
   * `preview.js` için JSON tabanlı CLDR çoğul destekli (veya Fluent `.ftl` derlemeli) i18n yapısı; başlık uzunluğu kontrollerinde `east_asian_width` / CJK karakter yoğunluğu eşiği ve tarayıcı tarafında `Intl.Segmenter` kullanımı.

### P2 — İleri Düzey Özellikler
1. **Otomatik PDF Fotoğraf Kitabı Üreticisi (`export --format photobook`):**
   * **Typst** (hız ve modern dizgi için birincil öneri) veya **WeasyPrint** (HTML/CSS Paged Media) motoru üzerinde, **BRIC / en-boy oranı uyumlu DP yerleşim algoritması** ile LLM bölüm anlatılarını ve statik gezi haritalarını birleştiren baskıya hazır PDF üretici.
2. **ExifTool Tabanlı Gömülü IPTC/XMP Yazma Seçeneği:**
   * Kullanıcı tercihine bağlı olarak yalnızca sidecar değil, yerel JPEG/HEIC dosyalarının içine doğrudan IPTC 2024.1 (`PersonInImage`, `LocationShown`, `Event`) yazımı.

---

## 6. Kaynaklar ve Referanslar

| Kaynak / Standart | Konu Alanı | URL |
| :--- | :--- | :--- |
| IPTC Photo Metadata Standard 2024.1 | IPTC Core & Extension Şeması | https://iptc.org/std/photometadata/specification/IPTC-PhotoMetadata-2024.1.html |
| PhotoPrism Developer Guide: Adobe XMP | XMP Sidecar & ExifTool Mimarisi | https://github.com/photoprism/photoprism-docs/blob/develop/docs/developer-guide/metadata/xmp.md |
| PhotoPrism Metadata Compatibility | EXIF / XMP / IPTC / DCMI Eşlemesi | https://www.photoprism.app/kb/metadata |
| Immich Issue #28015 | `lr:hierarchicalSubject` & `dc:subject` Çakışması | https://github.com/immich-app/immich/issues/28015 |
| Parergon Photo Metadata Reference | `Iptc4xmpExt` & ExifTool Alan Rehberi | https://parergon.io/fields |
| GeoJSON (RFC 7946) Explained | RFC 7946 Koordinat, WGS 84 & Geometri | https://www.coordinately.org/learn/geojson-rfc-7946-explained |
| DuckDB SQLite Extension Docs | `sqlite_scanner` & `ATTACH (TYPE SQLITE)` | https://duckdb.org/docs/2.0/core_extensions/sqlite.html |
| MotherDuck: CSV vs Parquet Benchmark | ZSTD Parquet Boyut & Hız Kıyaslaması | https://motherduck.com/learn/csv-vs-parquet-benchmark |
| Crossref Engineering DR-0450 | Fluent vs gettext vs ICU Karar Kaydı | https://crossref.gitlab.io/engineering/decision-records/dr-0450 |
| Locize: Fluent (.ftl) Format & Workflow | Mozilla Project Fluent Özellikleri | https://www.locize.com/file-formats/fluent |
| QubitTool: Unicode Text Segmentation | UAX #29 & `Intl.Segmenter` Rehberi | https://qubittool.com/blog/text-tools-complete-guide |
| Wikimedia T111179: CJK Tokenization | MeCab vs SudachiPy Performans Analizi | https://phabricator.wikimedia.org/T111179 |
| TheLinuxCode: CSS `word-break` vs `overflow-wrap` | CJK / Korece `keep-all` Satır Kırma | https://thelinuxcode.com/css-word-break-vs-overflow-wrap-break-all-vs-break-word-in-real-ui-2026-practical-guide |
| Python `re` Documentation | Standart `re` Modülü & Unicode Sınırları | https://docs.python.org/3/library/re.html |
| Py4U: Python `regex` vs `re` Module | `\p{L}` ve `regex.WORD` Farkları | https://www.py4u.org/blog/python-regex-module-vs-re-module-pattern-mismatch |
| Quarto Static Photo Gallery | Statik PhotoSwipe + EXIF Galeri Deseni | https://github.com/andrewheiss/quarto-static-photo-gallery |
| Justified Gallery | En-Boy Oranı Koruyan Izgara Düzeni | https://miromannino.github.io/Justified-Gallery |
| Leaflet.offline | Çevrimdışı Leaflet Harita Katmanı | https://github.com/allartk/leaflet.offline |
| Speedata Typesetting Benchmark (2026) | 6 PDF Motoru Kıyaslaması (Typst, WeasyPrint vb.) | https://news.speedata.de/2026/02/10/typesetting-benchmark |
| Orshot: Compare Python PDF Libraries | WeasyPrint / ReportLab Hız & Mimari | https://orshot.com/blog/python-generate-pdf |
| ReportLab vs WeasyPrint (2026) | Piksel Yerleşim vs HTML/CSS Paged Media | https://pdf4.dev/blog/reportlab-vs-weasyprint |
| DEV: Report Generation Using Typst | Python'da Typst ile Hızlı PDF Üretimi | https://dev.swastikgn.com/posts/report-typst/report-typst |
| BRIC Collage (`stefanwayon/collage`) | Blocked Recursive Image Composition | https://github.com/stefanwayon/collage |
| Callista: Genetic Algorithms for Collage | Genetik Algoritma ile Fotoğraf Yerleşimi | https://callistaenterprise.se/blogg/teknik/2025/06/11/genetic-algorithms-collage-creation |
