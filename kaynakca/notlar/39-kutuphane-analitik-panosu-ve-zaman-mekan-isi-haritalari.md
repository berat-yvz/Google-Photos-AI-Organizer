# Domain 39: Kütüphane Analitik Panosu ve Zaman-Mekân Isı Haritaları

**Kapsam:** Yerel Web Kontrol Merkezi (`src/preview_report.py`, `src/templates/preview.html`, `src/templates/preview.js`) ve SQLite WAL veritabanı (`src/db_schema.py`, `src/database.py`) üzerinde; (1) Takvim ısı haritaları, Yıllık Özet (Year-in-Review) zaman çizelgeleri ve kütüphane kapsama burndown grafikleri, (2) Coğrafi fotoğraf yoğunluğu için hexbin/H3 ve kümeleme ısı haritaları, (3) API kota yakım hızı (burn-rate), model fallback ve ön-filtre tasarruf telemetrisi panolarının mimari ve görselleştirme standartları.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Takvim Isı Haritaları, Yıllık Özet (Year-in-Review) ve Kapsama Burndown Grafikleri

Kişisel fotoğraf arşivlerinde zamansal yoğunluğu (hangi günlerde/aylarda çekim patlamaları yaşandığını) ve düzenleme ilerlemesini göstermek için kullanılan üç temel görselleştirme deseni vardır: **53×7 Takvim Isı Haritası (Contribution Heatmap)**, **Yıllık/Çok Yıllı Zaman Çizelgesi** ve **Kapsama Burndown Grafiği**.

#### A. Sıfır Bağımlılıklı Saf SVG (Vanilla JS) vs. Kütüphane Yaklaşımları
`preview_report.py` tek dosyalı, npm/bundler adımı olmayan (`serve_mode` veya çevrimdışı HTML) bir mimariye sahip olduğundan, istemci tarafı paket boyutu (bundle footprint) kritik bir tasarım kısıtıdır:

| Yaklaşım | Paket Boyutu (Min / Gzip) | Render Motoru | Çevrimdışı / Sıfır Build Uyumu | Öne Çıkan Teknik Özellikler |
| :--- | :--- | :--- | :--- | :--- |
| **Saf Vanilla JS + Inline SVG (`<rect>` ızgarası)** | **0 KB** (harici bağımlılık yok) | DOM / SVG | Tam uyumlu (tek HTML içi) | CSS custom properties (`--cell-0`..`--cell-4`) ile anında Light/Dark tema geçişi; `<title>` veya delegasyonlu tooltip. |
| **Apache ECharts (`echarts.min.js`)** | ~1.1 MB / ~359 KB (tam) | Canvas veya SVG (`ZRender`) | CDN veya özel `build.js` çıktısı gerekir | Yerleşik `Calendar` koordinat sistemi (`CalendarModel`, `CalendarView`), `visualMap` ve `heatmap` serisi entegrasyonu. |
| **Cal-Heatmap (`v4`)** | D3.js bağımlı (~100+ KB toplam) | SVG (D3) | CDN/ESM ile mümkün | `ghDay` alt-alanı, animasyonlu tarih gezintisi, eklenti tabanlı `Tooltip` ve `CalendarLabel`. |

* **53×7 SVG Izgara Geometrisi ve UTC Hizalaması:** GitHub katkı grafiği standardında bir yıl `weeks.length` (genellikle 52 veya 53 sütun) ve 7 satırdan (Pazar=0 .. Cumartesi=6) oluşur. `CELL_SIZE = 10` px ve `CELL_GAP = 3` px (`STEP = 13` px) ile `viewBox="0 0 (X_OFFSET + totalWeeks * STEP) (Y_OFFSET + 7 * STEP)"` (ör. 52 hafta için `~673 × 88` en-boy oranı) tanımlandığında 365 hücrelik bir yıl yalnızca ~365 `<rect>` elemanı üretir; modern tarayıcılarda DOM maliyeti ihmal edilebilir düzeydedir (<2 ms).
* **Yaz Saati (DST) Kayması Önlemi:** ApexCharts ve benzeri takvim uygulamalarında vurgulandığı üzere, gün hesaplamaları yerel saat yerine **UTC milisaniyesi** (`DAY = 86_400_000 ms`) veya fotoğrafın kendi `taken_at_ms + timezone_offset_ms` kaydırılmış UTC günü üzerinden yapılmalıdır. Aksi hâlde DST geçiş günlerinde bir gün 23 veya 25 saat çekerek hücreyi yanlış haftanın sütununa kaydırabilir.
* **Eşik Ölçekleme (Quantile / Threshold Bucketing):** Fotoğraf sayıları günlük 0 ile tatil günlerinde 300+ arasında çarpık (skewed) dağıldığından doğrusal renk ölçeği yerine logaritmik veya yüzdelik dilim (quartile/threshold: `0`, `1–5`, `6–20`, `21–60`, `61+`) sınıflandırması görsel kontrastı korur.

#### B. Kütüphane Kapsama Burndown ve Yıllık Özet (Year-in-Review) Desenleri
* **Burndown / Kapsama Eğrisi:** Çevik (agile) burndown grafiklerindeki *ideal çizgi* vs. *gerçekleşen kalan iş* (`total → 0`) modeli, fotoğraf arşivinde **"Düzenlenmemiş (Unorganized) Kütüphane Burndown'ı"** olarak uyarlanabilir:
  * X ekseni: Yıllar veya tarama/planlama çalıştırmaları (veya fotoğraf çekim yılı kohortları: örn. 2018–2026).
  * Y ekseni: `pending` + `analyzed` (henüz albüme girmemiş) fotoğraf sayısı vs. `in_existing_album = 1` + `plan_actions (writable)` ile kapsanan kümülatif oran (%).
  * Kapsam değişikliği anotasyonları (scope-change deltas): Yeni bir tarama (`scan`) ile kütüphaneye +X fotoğraf eklendiğinde veya yeni bir tematik albüm planı onaylandığında grafikte sıçrama/düşüş noktaları işaretlenir.
* **Yıllık Özet Şeridi (Year-in-Review Strip):** Yıl bazlı küçük çoklu (small multiples) veya yatay yığılmış çubuk (stacked bar): Her yıl için *Ev Üssü (`home_base`)*, *Günübirlik (`day_trip`)* ve *Seyahat (`domestic_trip` / `international_trip`)* oranlarını ve albümlenme yüzdesini tek bakışta özetler.

---

### 1.2 Mekânsal Fotoğraf Yoğunluğu: Hexbin, H3 ve Kümeleme Isı Haritaları

Fotoğraf kütüphanelerinde `10.000` ile `500.000+` arasındaki koordinat noktasını (`geo_lat`, `geo_lon`) tarayıcıda akıcı (60 fps) biçimde görselleştirmek için üç ana mimari yaklaşım bulunur:

#### A. Yaklaşımların Karşılaştırmalı Performansı ve Kullanım Senaryoları

| Teknik | Mekanizma | Ölçek / Performans | Avantajlar | Sınırlamalar |
| :--- | :--- | :--- | :--- | :--- |
| **MapLibre GL JS `cluster: true` (Supercluster)** | Web Worker içinde hiyerarşik açgözlü (greedy) kümeleme + KD-ağacı (`RBush` / `kdbush`) | 400.000 nokta ~972 ms indeksleme; ekran sorgusu <1 ms; 1M noktaya kadar akıcı | `point_count`, `point_count_abbreviated` (`1.2k`), `getClusterExpansionZoom()` ile tıklayınca yakınlaştırma | Görsel çıktı daire (circle) tabanlıdır; altıgen (hexbin) yoğunluk yüzeyi üretmez. |
| **MapLibre GL JS `heatmap` Katmanı** | GPU üzerinde her nokta için Gauss/radyal yoğunluk birikimi | 500.000+ nokta için 60 fps GPU render | Sıfır ön-gruplama maliyeti; düşük zoom'da (`maxzoom: 9–12`) kesintisiz yoğunluk gradyanı | Sayısal doğruluk yerine görsel yoğunluk verir; z12 üzerinde anlamsızlaşır (yerini `circle` katmanına bırakmalıdır). |
| **H3 (`h3-js`) İstemci Tarafı Hexbin + MapLibre `fill` Katmanı** | `h3.latLngToCell(lat, lon, res)` ile nokta→altıgen ID eşleme, `cellToBoundary()` ile poligon üretimi | 100K noktaya kadar JS Map gruplaması ~50–150 ms; sabit coğrafi hücreler | Zoom'dan bağımsız tutarlı alan/çözünürlük; hücre başına `count`, `sum`, `mean` ve `mobility_state` dağılımı | `h3-js` (~431 KB min / ~125 KB gzip) bağımlılığı; antimeridyen (±180°) poligon bölme gereksinimi. |
| **Deck.gl `HexagonLayer`** | WebGL/WebGPU GPU veya CPU tabanlı `d3-hexbin` kümeleme + 3B yükseklik | GPU modu 100K nesnede CPU'dan **%267**, 1M nesnede **%1144** daha hızlı | 3B yükseltilmiş (extruded) yoğunluk sütunları | Ağır paket yükü (`@deck.gl/core` + `aggregation-layers` + `luma.gl`); basit yerel araç için aşırı mühendislik riski. |

#### B. Uber H3 Çözünürlük Tablosu (Fotoğraf Arşivi Ölçeği İçin Seçim)
Resmî H3 teknik özelliklerine göre, fotoğraf yoğunluğu haritalarında zoom seviyesine bağlı olarak önerilen çözünürlükler:

| H3 Çözünürlüğü | Ortalama Altıgen Alanı ($\text{km}^2$) | Ortalama Kenar Uzunluğu ($\text{km}$) | Fotoğraf Arşivinde Kullanım Bağlamı |
| :--- | :--- | :--- | :--- |
| **Res 3** | 12.392,26 | 59,81 | Kıtalar / ülkeler arası seyahat yoğunluğu (Dünya görünümü, z0–z4) |
| **Res 5** | 252,90 | 8,54 | Bölgesel / büyükşehir ölçeği (z5–z7) |
| **Res 7** | 5,16 | 1,22 | İlçe / şehir merkezi / tatil beldesi yoğunluğu (z8–z10) — *varsayılan genel bakış* |
| **Res 9** | 0,105 | 0,174 | Mahalle / kampüs / turistik meydan hassasiyeti (z11–z13) |

* **Önemli Konfigürasyon Kuralı (`heatmap-color`):** MapLibre `heatmap` katmanında `0` yoğunluk durağı (stop) mutlaka tam saydam (`rgba(33,102,172,0)`) tanımlanmalıdır; aksi hâlde noktasız bölgeler de renklenir. Ayrıca yüksek zoom'da (`z >= 12`) ısı haritası kapatılıp `circle` / `cluster` katmanına devir (hand-off) yapılmalıdır.
* **Çevrimdışı / Hafif Harita Alternatifi:** `preview_report.py` yerel ve çevrimdışı da çalışabildiği için, MapLibre GL JS (~1.1 MB min / ~299 KB gzip) harici tile sunucusu (ör. `demotiles.maplibre.org` veya OpenFreeMap) gerektirir. İnternet erişimi olmayan ortamlarda veya sıfır bağımlılık tercihinde, sunucu tarafında (Python `sqlite3`) H3/grid veya kaba GeoJSON kümelemesi yapılıp istemcide yalnızca özet GeoJSON/SVG dünya haritası çizilmesi güvenli bir geri dönüş (fallback) yoludur.

---

### 1.3 API Kota Yakım Hızı (Burn-Rate), Model Fallback ve Tasarruf Telemetrisi

Modern LLM/AI Gateway gözlemlenebilirlik platformları (Elastic Observability, Azure AI Gateway, Agentgateway, Otoroshi LLM Extension, TrueFoundry) ve Google Gemini API dokümantasyonu, kota ve maliyet panoları için aşağıdaki çekirdek metrikleri ve tasarım ilkelerini tanımlar:

#### A. Gemini API Kota Boyutları ve "Peak-Minute" İlkesi
Google Gemini API kotaları üç eksende ve **proje bazında** (API anahtarı bazında değil) uygulanır:
1. **RPM** (Requests Per Minute — Dakikalık İstek)
2. **TPM** (Tokens Per Minute — Dakikalık Girdi Token'ı)
3. **RPD** (Requests Per Day — Günlük İstek; **Pasifik Saati (PT) gece yarısı 00:00'da** sıfırlanır)

Ayrıca ücretli katmanlarda (Tier 1: $10/10dk, Tier 2: $50/10dk, Tier 3: $200/10dk) 10 dakikalık kayan pencere (rolling window) harcama limiti uygulanır; aşım durumunda `429 RESOURCE_EXHAUSTED` döner.
* **Elastic 80% Headroom Kuralı:** Kota doluluk oranı (headroom utilization) asla 5 veya 15 dakikalık ortalamalarla gizlenmemelidir; anlık patlamaları yakalamak için **en yüksek 1 dakikalık kova (peak 1-minute bucket)** izlenmeli ve kullanım yapılandırılmış limitin **%80'ini** aştığında proaktif uyarı verilmelidir.
* **Yakım Hızı (Burn-Rate) ve Tükenme Tahmini (Time-to-Exhaustion):**
  $$\text{Burn Rate (req/saat)} = \frac{\sum \text{request\_count}_{\Delta t}}{\Delta t_{\text{saat}}}, \quad \text{Kalan RPD Süresi (saat)} = \frac{\text{RPD}_{\text{limit}} - \text{RPD}_{\text{used}}}{\text{Burn Rate}}$$
  Bu metrik, toplu bir `analyze` veya `plan` işi başlatılmadan önce mevcut günlük kotanın işi tamamlayıp tamamlamayacağını öngörür.

#### B. Model Fallback ve Hata Takibi
Azure AI Gateway ve TrueFoundry mimarilerinde olduğu gibi, **istenen model (`requested_model`)** ile **yanıt veren gerçek model (`responding_model` / fallback)** birbirinden ayrılmalıdır:
* `fallback_rate = SUM(fallback_count) / SUM(request_count)` metriği, birincil modelin (ör. `gemini-2.5-flash`) 429/503 hataları nedeniyle ikincil/daha hafif modele veya yedek anahtara düşme oranını gösterir.
* Yüksek fallback oranı, eşzamanlılık (concurrency) veya RPM ayarının kısılması gerektiğinin en net sinyalidir.

#### C. Ön-Filtre ve Önbellek Tasarrufu (Cost & Quota Avoidance)
TrueFoundry'nin *Cache % & Cost Savings* ve Databricks *Smart Routing Savings* panellerindeki gibi, yapay zekâya gönderilmeden yerel deterministik kurallarla elenen öğelerin sağladığı tasarruf **somut istek ve maliyet birimiyle** gösterilmelidir:
$$\text{Ön-Filtre Tasarrufu (\%)} = \frac{N_{\text{burst\_dup}} + N_{\text{phash\_dup}} + N_{\text{local\_noise\_skip}}}{N_{\text{total\_candidates}}} \times 100$$
$$\text{Kurtarılan API İsteği} = \left\lceil \frac{N_{\text{elenen}}}{\text{batch\_size}} \right\rceil$$
Burada `batch_size` (ör. görsel analizde çoklu fotoğraf yığın boyutu) kullanılarak kaç adet Gemini API isteğinin ve ne kadar RPD kotasının harcanmaktan kurtarıldığı hesaplanır. Gemini 2.5+ modellerinde **Implicit Caching** (2.048–4.096 token üzeri ortak ön-eklerde otomatik indirim) veya **Flex/Batch Tier** (%50 indirim) kullanımı da ayrı bir tasarruf kalemi olarak raporlanabilir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızda bu üç analitik sütunu besleyecek veri altyapısının büyük bölümü halihazırda SQLite WAL veritabanında (`src/db_schema.py` ve `src/database.py`) mevcuttur, ancak henüz `src/preview_report.py` Web UI'ına yansıtılmamıştır:

1. **Zaman ve Kapsama Verisi (`photos` & `plan_actions`):**
   * `photos` tablosunda `taken_at_ms`, `timezone_offset_ms`, `status`, `is_burst_rep`, `in_existing_album` sütunları ve `idx_photos_taken_at` indeksi tanımlıdır.
   * `src/database.py` içindeki `get_pipeline_stats()` metodu toplam, bekleyen, analiz edilen, düzenlenen fotoğraf ve albüm sayılarını döndürmekte ve `/api/status` üzerinden `preview.js` tarafından tüketilmektedir. Ancak **günlük/yıllık zaman serisi (takvim ısı haritası)** ve **kapsama burndown** agregasyonu henüz yoktur.
2. **Mekânsal Veri (`photos` coğrafi sütunları):**
   * `photos` tablosu `geo_lat`, `geo_lon` (E7 mikrodereceden WGS84 ondalık dereceye migrasyonu `apply_schema_migrations` içinde yapılmıştır), `geo_city`, `geo_country_code`, `distance_from_home_km` ve `mobility_state` (`home_base`, `day_trip`, `domestic_trip`, `international_trip`) sütunlarını içerir.
   * Bu sütunlar şu an yalnızca `geo_intelligence.py`, `clustering.py` ve `event_segmenter.py` içinde kullanılmakta; `preview.html` arayüzünde herhangi bir harita veya mekânsal yoğunluk görünümü bulunmamaktadır.
3. **API Kota ve Fallback Telemetrisi (`api_usage_log`):**
   * `src/db_schema.py` içinde `api_usage_log (id, phase, operation, model_name, request_count, item_count, fallback_count, created_at)` tablosu tanımlıdır.
   * `src/database.py` içinde `record_api_usage()` yazma metodu ve `get_api_usage_summary(hours=24)` sorgu metodu **hazır durumdadır**, fakat `src/preview_report.py` içindeki `PreviewRequestHandler.do_GET` yalnızca `/api/status` ve `/api/jobs` uçlarını sunmaktadır; `get_api_usage_summary()` henüz hiçbir HTTP uç noktasına bağlı değildir.

---

## 3. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 (Hemen Uygulanabilir — Sıfır Dış Bağımlılık, Maksimum Görünürlük)
1. **`/api/analytics` Uç Noktası (`src/preview_report.py` & `src/database.py`):**
   * `PreviewRequestHandler.do_GET` içine `/api/analytics` rotası eklenmeli; tek bir SQLite okuma işleminde:
     * **Takvim Isı Haritası Verisi:** `date((taken_at_ms + COALESCE(timezone_offset_ms, 0)) / 1000, 'unixepoch')` gruplamasıyla son 365 gün + yıl bazlı özetler (`total`, `in_album`, `travel_count`).
     * **Kapsama Burndown Özeti:** Yıllara göre `total_photos`, `in_existing_album`, `planned_writable`, `unorganized_remaining`.
     * **API Kota & Tasarruf Telemetrisi:** Mevcut `db.get_api_usage_summary(hours=24)` çıktısı + son 1 saatlik/dakikalık yakım hızı + `is_burst_rep = 0` ve yerel gürültü ön-filtresinden elenen fotoğraf sayısına dayalı *kurtarılan RPD/istek* hesabı.
2. **Sıfır Bağımlılıklı Inline SVG 53×7 Takvim Isı Haritası & Kota Kartları (`src/templates/preview.html`, `src/templates/preview.js`):**
   * `preview.html` üst sekmelerine (`main-tabs` içinde *Albümler* ve *İşlemler* yanına) **"Analitik"** sekmesi eklenmeli.
   * Takvim ısı haritası harici kütüphane olmadan saf SVG `<rect>` ızgarası + mevcut CSS değişkenleriyle (`preview.css` Light/Dark temasına uyumlu) çizilmeli; bir güne tıklandığında *Albümler* sekmesinde o güne/aya göre hızlı filtreleme tetiklenmelidir.
   * Kota panelinde **RPD Headroom Çubuğu** (Pasifik Saati gece yarısı sıfırlama geri sayımı ile), %80 uyarı eşiği ve model bazlı `fallback_count / request_count` oranı gösterilmelidir.

### P1 (Orta Vadeli — İnteraktif Mekânsal Keşif ve Yıllık Özet)
1. **Sunucu Tarafı Grid/Hexbin Agregasyonu + Hafif İstemci Haritası:**
   * `10.000+` fotoğrafı ham nokta olarak tarayıcıya göndermek yerine, Python tarafında (`GET /api/analytics/geo?res=...` veya `/api/analytics` içinde) koordinatları H3 veya sabit enlem/boylam ızgarasına (grid bin) indirgeyen hafif bir agregasyon (`count`, `mobility_state` dağılımı, örnek `thumb_path`) döndürülmeli.
   * Harita motoru olarak çevrimiçi modda **MapLibre GL JS** (`cluster: true` + `heatmap` katmanı, `z12` devirli) veya çevrimdışı/izole modda kendi kendine yeten SVG/Canvas dünya & ülke yoğunluk haritası kullanılmalıdır.
2. **Yıllık Özet (Year-in-Review) & Seyahat/Ev Üssü Dağılımı:**
   * `mobility_state` (`home_base`, `day_trip`, `domestic_trip`, `international_trip`) ve `distance_from_home_km` verileri yıl bazlı yığılmış çubuklarla görselleştirilerek kullanıcının hangi yıllarda ne kadar seyahat fotoğrafı çektiği ve bunların yüzde kaçının albümlendiği sunulmalıdır.

### P2 (İleri Vadeli — Gerçek Zamanlı Akış ve Maliyet Simülasyonu)
1. **Canlı İşlem (Job) Sırasında Gerçek Zamanlı Burn-Rate ve 429 Telemetrisi:**
   * `api_usage_log` tablosuna isteğe bağlı `input_tokens`, `output_tokens`, `cached_tokens` ve `latency_ms` sütunları eklenerek `/api/jobs` yoklaması sırasında anlık TPM/RPM grafiği ve tahmini kalan süre/maliyet (`estimate` komutuyla uyumlu) canlı çizilebilir.
2. **İnteraktif H3 Çözünürlük Geçişi ve Harita Üzerinden Albüm Seçimi:**
   * `h3-js` ile haritada yakınlaştırma seviyesine göre otomatik H3 çözünürlüğü (Res 3 → Res 5 → Res 7 → Res 9) değiştirilerek bir altıgene tıklandığında o bölgedeki fotoğrafların albüm önizleme ızgarasında filtrelenmesi sağlanabilir.

---

## 4. Kaynaklar ve Referanslar

| Başlık | URL | Konu / Katkı |
| :--- | :--- | :--- |
| Timeline and Calendar \| apache/echarts \| DeepWiki | https://deepwiki.com/apache/echarts/3.9-timeline-and-calendar | ECharts `CalendarModel` ve `CalendarView` render hattı |
| Create Custom Build of ECharts | https://apache.googlesource.com/echarts-doc/+/refs/heads/v4/en/tutorial/custom-build.md | ECharts özel paket (`build.js`) ile boyut küçültme |
| Building a GitHub Activity Heatmap \| Risan Bagja | https://risanb.com/posts/building-a-github-activity-heatmap | Sıfır kütüphaneli 53×7 SVG `<rect>` ızgarası ve CSS tema değişkenleri |
| Calendar Heatmap — ApexCharts.js | https://apexcharts.com/javascript-chart-demos/heatmap-charts/calendar-heatmap | UTC (`86400000 ms`) gün hizalaması ile DST kaymasını önleme |
| Cal-Heatmap (v4) & GitHub Repository | https://cal-heatmap.com/ / https://github.com/wa0x6e/cal-heatmap | `ghDay` alt-alanı ve zaman serisi takvim ısı haritası mimarisi |
| `<burndown-chart>` — VB Project Planning | https://profpowell.github.io/vb-project-planning/elements/burndown-chart | İdeal çizgi, gerçekleşen kalan iş ve kapsam değişikliği anotasyonları |
| HexagonLayer \| deck.gl | https://deck.gl/docs/api-reference/aggregation-layers/hexagon-layer | GPU/CPU hexbin kümeleme özellikleri ve `d3-hexbin` |
| Aggregation Layers Overview \| deck.gl | https://deck.gl/next/docs/api-reference/aggregation-layers/overview | CPU vs. GPU kümeleme performans kıyaslaması (100K %267, 1M %1144) |
| HeatmapLayer \| deck.gl | https://deck.gl/docs/api-reference/aggregation-layers/heatmap-layer | Gauss KDE ısı haritası ve `weightsTextureSize` bellek/hız dengesi |
| Clustering millions of points on a map with Supercluster | https://blog.mapbox.com/clustering-millions-of-points-on-a-map-with-supercluster-272046ec5c97 | 400K nokta için Web Worker + KD-ağacı (~972 ms) kıyaslaması |
| mapbox/supercluster \| GitHub | https://github.com/mapbox/supercluster | `getClusters`, `getClusterExpansionZoom` ve `map`/`reduce` API |
| Performance Testing on Marker Clustering and Heatmap Visualization (MDPI) | https://www.mdpi.com/2220-9964/8/8/348 | Supercluster vs. OpenLayers/Leaflet 1.5M–3M nokta akademik testi |
| Optimising MapLibre Performance: Large GeoJSON Datasets | https://maplibre.org/maplibre-gl-js/docs/guides/large-data/ | MapLibre GL JS `cluster: true`, `clusterMaxZoom`, `clusterRadius` |
| Create a heatmap layer & Style Spec — MapLibre GL JS | https://www.maplibre.org/maplibre-gl-js/docs/examples/create-a-heatmap-layer | `heatmap-weight`, `heatmap-color` saydam 0-stop kuralı ve `maxzoom` devri |
| uber/h3-js \| GitHub | https://github.com/uber/h3-js | İstemci tarafı `latLngToCell` ve `cellToBoundary` H3 v4 API |
| hexbin-heatmap: H3 & Geohash in Browser (MapLibre) | https://dev.to/abdeldjalilchougui/hexbin-heatmap-binning-points-into-h3-hexagons-and-geohash-cells-in-browser-and-cli-5877 | Tarayıcıda H3 + MapLibre step-expression ve antimeridyen bölme |
| Lightdash `hexbinUtils.ts` | https://github.com/lightdash/lightdash/blob/main/packages/frontend/src/components/SimpleMap/hexbin/hexbinUtils.ts | `latLngToCell` ile `count/sum/min/max/avg` toplama deseni |
| Rate limits \| Gemini API \| Google AI for Developers | https://ai.google.dev/gemini-api/docs/rate-limits | RPM, TPM, RPD (gece yarısı PT sıfırlama) ve 10dk harcama limitleri |
| Gemini API optimization and inference | https://ai.google.dev/gemini-api/docs/optimization | Standard, Flex (%50), Batch (%50) ve Implicit Caching (%90) tasarrufları |
| OpenAI rate limit monitoring with 80% throttling alert \| Elastic | https://www.elastic.co/observability-labs/blog/openai-rate-limit-monitoring | Peak 1-minute bucket headroom hesabı ve %80 darboğaz uyarısı |
| Cost dashboard \| agentgateway | https://agentgateway.dev/docs/standalone/main/documentation/llm/cost-controls/dashboard | Harici Prometheus/Grafana olmadan yerel SQLite veritabanından dashboard |
| Built-in dashboards \| Otoroshi LLM Extension | https://cloud-apim.github.io/otoroshi-llm-extension/docs/reporting/dashboards | Yakım eğrisi (burn curve), kota olayları ve rate-limit headroom panoları |
| Observability in Azure AI Gateway | https://ai.gateway.azure.com/docs/observability | `Alias` vs. `Responding model` (fallback) izleme ayrımı |
| Metrics Dashboard \| TrueFoundry Docs | https://www.truefoundry.com/docs/ai-gateway/analytics | Önbellek oranı ve otomatik yönlendirme kaynaklı maliyet tasarrufu metrikleri |
| Analytics \| Cloudflare AI Gateway | https://developers.cloudflare.com/ai-gateway/observability/analytics/ | İstek, token, önbellek ve hata zaman serisi filtreleme desenleri |
