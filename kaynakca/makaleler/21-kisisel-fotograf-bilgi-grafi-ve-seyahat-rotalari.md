# Alan 21: Kişisel Fotoğraf Bilgi Grafı, Otomatik Seyahat Rotaları ve Yapısal Belge Çıkarımı

Bu doküman, kişisel fotoğraf arşivleri üzerinde **çok atlamalı (multi-hop) bilgi grafı sorgulaması (GraphRAG)**, **coğrafi etiketli fotoğraflardan otomatik seyahat rotası ve hikaye haritası üretimi** ile **fiş, garanti belgesi, bilet ve rezervasyon görsellerinden gizlilik odaklı yapısal veri çıkarımı** konularındaki güncel akademik literatürü, endüstri ölçütlerini (benchmarks) ve mevcut kod tabanımıza (`src/` ve `config.yaml`) yönelik uygulanabilir mimari önerileri özetlemektedir.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Kişisel Fotoğraf Bilgi Grafı ve GraphRAG Mimarileri

Klasik vektör tabanlı RAG (Naive RAG) sistemleri tekil belge veya fotoğraf açıklaması eşleştirmede başarılı olsa da, kişisel arşivlerdeki *"2023 yazında Ahmet ile birlikte gittiğimiz Kapadokya gezisindeki akşam yemekleri"* gibi **Kişi–Konum–Olay–Zaman (Person–Location–Event–Time)** eksenlerini kesen çok atlamalı (multi-hop) sorularda ilişkisel bağı kuramaz.

#### GraphRAG Çerçevelerinin Karşılaştırmalı Analizi

| Çerçeve | Temel Mimari | İndeksleme Maliyeti (56K Token Kitap / 100K Belge) | Sorgu Başına Token (GraphRAG-Bench) | Çok Atlamalı Başarım (HotpotQA / 2WikiMultihopQA F1) | Güncellenebilirlik |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Microsoft GraphRAG** (`arXiv:2404.16130`) | Varlık/ilişki çıkarımı + Leiden hiyerarşik topluluk özetleme (Local, Global, DRIFT) | ~655K token (56K kitap); 100K belgede ~\$10.000 inşa maliyeti | Local: ~38.707 token (\$5,81 / 1K soru)<br>Global: ~331.375 token (\$49,71 / 1K soru) | Local F1: 27,77 / 26,65 (global özetleme odaklı) | Düşük (topluluk özetleri yeniden üretim gerektirir) |
| **LightRAG** (`arXiv:2410.05779`, EMNLP 2025) | Çift seviyeli (low-level varlık + high-level kavram) graf + vektör indeksi | ~474K token (56K kitap); MS GraphRAG'a kıyasla çok düşük toplam yük | ~100.832 token (GraphRAG-Bench); hedefli modda tek çağrı | HotpotQA: 60,68 F1 / 44,20 EM<br>2Wiki: 50,01 F1 / 41,60 EM | **Yüksek** (artımlı ekleme/silme `delete_by_doc_id` destekli) |
| **HippoRAG** (`arXiv:2405.14831`, NeurIPS 2024) | OpenIE üçlüleri + eşanlamlı bağlama + **Personalized PageRank (PPR)** | ~178K token (56K kitap) | ~7.208 token (\$1,08 / 1K soru) | HotpotQA: 67,80 F1 / 51,40 EM<br>2Wiki: 58,20 F1 / 48,90 EM | Orta-Yüksek |
| **HippoRAG 2** (`arXiv:2502.14802`, ICML 2025) | Pasaj + varlık birleşik grafı üzerinde sorgu anı PPR difüzyonu (parametrik olmayan sürekli öğrenme) | ~330K token (56K kitap); 100K belgede ~\$100 GPU sınıfı | **~1.008 token** (\$0,15 / 1K soru — Naive RAG'a yakın) | MuSiQue AC: %54,4–56,3; 2Wiki AC: %63,5–65,9 (en yüksek çok atlamalı doğruluk) | **Çok Yüksek** (artımlı düğüm/kenar ekleme) |

*Önemli Bulgu:* **GraphRAG-Bench** (`arXiv:2506.02404`) ve **RAGU** (`arXiv:2607.11683`) değerlendirmeleri, Microsoft GraphRAG'ın küresel tematik özetlemelerde güçlü olmasına karşın, indeksleme sırasında yoğun LLM çağrısı gerektirdiğini (orijinal makalede 1M token için 281 dakika) ve sık güncellenen kişisel arşivler için ağır kaldığını göstermektedir. Buna karşılık **HippoRAG 2**, pahalı ön-özetleme yerine sorgu anında Personalized PageRank (PPR) yayılımı kullanarak hem indeksleme maliyetini düşürmekte hem de 3–4 atlamalı ilişkisel sorularda yinelemeli ajanlardan (IRCoT) **10–30× daha hızlı** çalışmaktadır.

#### Gömülü Graf Motoru Seçimi: SQLite vs. KùzuDB vs. NetworkX

Kişisel bir masaüstü/Python fotoğraf düzenleyicide harici bir Neo4j JVM sunucusu çalıştırmak operasyonel açıdan ağır ve gereksizdir. Güncel kıyaslamalar ölçeğe göre net bir seçim matrisi sunmaktadır:

1. **100.000 Düğüme Kadar — SQLite Özellik Grafı + NetworkX:**
   - SQLite üzerinde `nodes` ve `edges(src, dst, type, weight, props_json)` tabloları ile 3 atlamaya kadar olan özyinelemeli CTE (Recursive CTE) sorguları milisaniye seviyesinde çalışır.
   - **Kritik İndeks Kuralı:** `edges(dst, type)` bileşik indeksi olmadan ters yönlü gezinmeler (ör. *"Bu geziye kimler katıldı?"*) tüm kenar tablosunu tarayarak çöker; bu indeks eklendiğinde sorgular onlarca milisaniye içinde kalır.
   - 5.000 düğüm ve 3 atlama altında Recursive CTE'ler yeterli olurken, PPR veya topluluk tespiti gibi algoritmalar için graf belleğe **NetworkX** (`DiGraph`) olarak yüklenebilir.
2. **100.000 – 1.000.000 Düğüm — KùzuDB (veya Çatalı LadybugDB):**
   - KùzuDB, C++ tabanlı, sunucusuz (in-process), sütunlu sıkıştırma ve bitişiklik listesi (adjacency-list) kullanan bir gömülü Cypher veritabanıdır.
   - 300K düğümlü yapılarda 3 atlamalı gezinme süresi SQLite'ta ~800 ms iken KùzuDB'de **40–80 ms** bandına düşmektedir; ayrıca yol bulma (path-finding) sorgularında Neo4j'ye kıyasla **374×'e varan** hızlanma raporlanmıştır.
   - **Bakım Notu:** KùzuDB ana deposu Ekim 2025 itibarıyla arşivlenmiştir; bu nedenle uzun vadeli projelerde topluluk çatalı (örn. LadybugDB) veya SQLite + NetworkX hibrit katmanı tercih edilmelidir.
3. **Multimodal GraphRAG Deseni:**
   - Görüntülerin yalnızca metin özetleriyle değil; nesneler, mekanlar, zaman damgaları ve yüz kümeleriyle düğümlenip vektör indeksi (embedding) ile birleştirilmesi, hem görsel benzerlik hem de yapısal ilişki üzerinden karma sorgulara olanak tanır.

---

### 1.2 Coğrafi Etiketli Fotoğraflardan Otomatik Seyahat Rotası, Hikaye Haritası ve GPX 1.1 / GeoJSON Üretimi

Fotoğraf arşivlerindeki GPS koordinatları seyrek (sparse) ve zaman zaman gürültülüdür (kapalı alan kaymaları, hücre kulesi konumları, eksik EXIF). Bu veriyi anlamlı bir seyahat rotasına dönüştürmek üç aşamalı bir boru hattı gerektirir:

#### 1. Yörünge Rekonstrüksiyonu ve Durak Noktası (Stay-Point) Tespiti
- Kronolojik sıralı GPS noktaları zaman ve mesafe eşiklerine göre **durak noktalarına (stay-points)** ve **hareket segmentlerine (legs)** ayrılır.
- Arka arkaya gelen noktalar arasında büyük zaman boşluğu (`breakage_distance` veya zaman eşiği) varsa, harita üzerinde sahte düz çizgiler (false straight lines) çizmek yerine `MultiLineString` geometrisi ile kesintili segmentler üretilmelidir.

#### 2. Harita Eşleştirme (Map Matching): Valhalla Meili vs. OSRM
- **OSRM (`match` servisi):** Hızlı ve basittir; ancak graf derleme (contraction) aşamasında tek bir sabit maliyet profili (ör. yalnızca araba) pişirilir. Karma ulaşım (yürüyüş, bisiklet, araç) içeren seyahat fotoğraflarında esnek değildir.
- **Valhalla (Meili):** Hidden Markov Model (HMM) + Viterbi algoritması kullanır ve maliyet modelini istek anında dinamik olarak değerlendirir. Aynı OpenStreetMap (OSM) karoları üzerinde `auto`, `bicycle`, `pedestrian` ve `multimodal` profillerini tek sunucuda destekler; ayrıca OSRM'ye göre belirgin biçimde **daha düşük RAM** tüketir.
- **HMM Emisyon ve Geçiş Olasılıkları:** Meili, GPS ölçüm gürültüsünü `gps_accuracy` standart sapmalı Gauss dağılımıyla modeller:
  `P_emit(edge | ping) ∝ exp(-0.5 × (dist_ping_to_edge / gps_accuracy)^2)`
  Zaman damgalarının (`time`, epoch saniye) gönderilmesi, iki nokta arasındaki gerçek süre ile en kısa yol süresini karşılaştırarak geçiş olasılıklarını ciddi ölçüde iyileştirir.
- **Kritik Entegrasyon Tuzakları:**
  - **Koordinat Sırası:** Valhalla, OSRM, GeoJSON (RFC 7946), MapLibre GL JS ve Turf.js **`[longitude, latitude]`** sırasını kullanırken; Leaflet ve Python `haversine` yardımcıları **`[latitude, longitude]`** bekler. Sessizce ters sıra göndermek hata fırlatmaz, anlamsız veya boş sonuç üretir.
  - **Polyline Hassasiyeti:** Valhalla varsayılan olarak **`polyline6`** (6 ondalık basamak) kullanır; `polyline5` kullanan bir kütüphaneyle çözülürse koordinatlar gerçek konumdan yüzlerce kilometre uzağa sapar.

#### 3. GPX 1.1, GeoJSON ve Etkileşimli Hikaye Haritası (Story Map)
- **Standart İhraç Formatları:**
  - **RFC 7946 GeoJSON:** Rota çizgileri için `LineString` / `MultiLineString`, fotoğraf durakları için `Point` özellikleri (`timestamp`, `city`, `photo_count`, `thumb_path` özellikleriyle `FeatureCollection`).
  - **GPX 1.1 (`topografix.com/GPX/1/1`):** `<trk>` / `<trkseg>` / `<trkpt lat="..." lon=""><time>ISO8601</time></trkpt>` ve önemli duraklar/fotoğraflar için `<wpt>` etiketleriyle Strava, Garmin, QGIS ve Dawarich gibi araçlarla tam uyumluluk.
- **Görselleştirme Katmanı (MapLibre GL JS vs. Leaflet):**
  - **MapLibre GL JS**, WebGL tabanlı vektör karo (vector tile) ve GeoJSON işleme motoruyla binlerce nokta ve büyük rota dosyalarında (ör. >10 MB GeoJSON) DOM tabanlı Leaflet işaretçilerine göre çok daha akıcı performans sunar.
  - **Hikaye Haritası (Scroll-driven Story Map) ve Zaman Çizelgesi:** MapLibre'nin `flyTo` / `jumpTo` kamera geçişleri, `@turf/turf` ile rota boyunca nokta/çizgi animasyonu ve tek dosyalı (self-contained) HTML çıktısı sayesinde tamamen çevrimdışı/yerel tarayıcıda çalışan etkileşimli seyahat özetleri üretilebilir.

---

### 1.3 Fotoğraf Koleksiyonlarındaki Fiş, Garanti, Bilet ve Rezervasyonlardan Yapısal Bilgi Çıkarımı

Kişisel fotoğraf arşivlerinin önemli bir bölümü fatura, market fişi, uçak/tren biniş kartı, otel rezervasyonu ve garanti belgesi ekran görüntülerinden veya fotoğraflarından oluşur. Bu belgelerin çıkarımında üç paradigma öne çıkmaktadır:

#### 1. Uzman Modeller: OCR-Tabanlı LayoutLMv3 vs. OCR-Free Donut (SROIE / CORD)
SROIE 2019 (taranmış İngilizce fişler) ve CORD (fiş satır kalemleri) ölçütlerinde klasik uzman modeller arasındaki farklar nettir:

| Model / Yaklaşım | Tür | SROIE 2019 Başarımı | Güçlü Yönü | Zayıf Yönü |
| :--- | :--- | :--- | :--- | :--- |
| **LayoutLMv3** | OCR-tabanlı (2D konum + metin) | **0,9409 Global F1** (Tarih: 0,9879 F1, Şirket: 0,9424 F1, Toplam: 0,8945 F1) | Yüksek uzamsal kesinlik; bulanık görüntülerde bile OCR kutu koordinatlarını `(x, y)` kullanır | Harici OCR motoruna bağımlıdır; yeni belge tipleri için ince ayar (fine-tuning) ister |
| **Donut** | OCR-free (pikselden JSON'a) | ~0,9000–0,9440 F1 (ince ayarlı); Exact Match: Şirket %82,74, Tarih %89,88, Toplam %87,50 | Ayrı OCR aşaması gerektirmez | VRAM kısıtı nedeniyle görseller küçültüldüğünde `8` ve `0` gibi rakamları karıştırabilir |

#### 2. Geleneksel OCR vs. Document Parsing VLM (2026 Güncel Ölçütler)
Güncel karşılaştırmalar (SROIE 361 örnek ve CORD v2 100 örnek üzerinde):
- **Geleneksel OCR + LLM Son İşleme Etkisi:** Ham OCR çıktısına sabit regex yerine hafif bir LLM ile alan çıkarımı uygulandığında F1 skoru **1,4× ile 8,1× arasında** artmaktadır. Örneğin SROIE üzerinde `PaddleOCR` regex F1'i **0,325** iken LLM sonrası **0,581**'e; `docTR` **0,6171**'e yükselmektedir. `Tesseract` ise CORD üzerinde 100 fişin 25'inde boş çıktı üreterek (0,1627 LLM F1) gürültülü mobil fotoğraflarda yetersiz kalmaktadır.
- **Gecikme ve Maliyet:** `docTR` (p50: 108,7 ms, 264,6 sayfa/dk) ve `PaddleOCR` (p50: 297,0 ms, 57,2 sayfa/dk) yüksek hacimde son derece hızlıdır. Document VLM'ler (`PaddleOCR-VL` p50: 694,3 ms, 61,8 sayfa/dk) karmaşık tablo ve çok sayfalı belgelerde öne çıksa da yalnızca fiş/bilet düzeyinde klasik OCR + yapısal LLM boru hattı maliyet-performans açısından çok rekabetçidir.
- **CPU Dostu Yerel Motor — RapidOCR:** PaddleOCR ağırlıklarını ONNX formatına taşıyan **RapidOCR**, ağır PaddlePaddle çalışma zamanı olmadan **ONNX Runtime** (veya OpenVINO) üzerinde çalışır. CPU'da tek görüntü için **0,1–0,5 saniye** (int8 niceleme, çoklu iş parçacığı ve uzun kenarın ≤2000 px ölçeklenmesiyle 0,05–0,2 sn) seviyesinde çevrimdışı çıkarım sağlar; Docling ve LangChain gibi üretim boru hatlarında yaygın olarak kullanılır.

#### 3. Frontier VLM Yapısal JSON Çıkarımı ve Gizlilik (Bulut Sızıntısı Olmadan)
- **Maliyet vs. Doğruluk Dengesi:** Kurumsal fatura kıyaslamalarında GPT-4o %94,2 alan doğruluğuna ~\$0,0085/sayfa maliyetle ulaşırken, **Gemini Flash** sınıfı modeller görüntü başına ~\$0,0002 düzeyinde (yaklaşık 40× daha ucuz) maliyetle aritmetik doğrulama (satır kalemleri toplamı = genel toplam kontrolü) ve katı **JSON Schema (`response_format` / `schema`)** uyumu sunar.
- **Yerel Gizlilik Katmanı (Local AI Privacy Proxy):** Kişisel fiş, garanti ve uçuş biletleri; TCKN/pasaport numarası, kredi kartı son 4 hanesi, telefon, e-posta, PNR ve açık adres gibi hassas kişisel veriler (PII) içerir. En güvenli mimari:
  1. Görüntüyü önce yerel **RapidOCR** ile metne ve koordinatlara dökmek,
  2. Yerel bir regex + hafif NER (ör. **GLiNER**) katmanıyla PII alanlarını maskelemek (`[CARD_1]`, `[PHONE_1]`, `[PNR_1]`),
  3. Yalnızca maskelenmiş yapısal metni (veya tamamen yerel **Ollama / Gemma** modelini) JSON Schema doğrulaması (Pydantic) ile işlemek ve yerel SQLite veritabanında yeniden birleştirmektir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı (`src/` & `config.yaml` & SQLite)

Mevcut projemizdeki veritabanı şeması ve coğrafi/olay segmentasyon modülleri, yukarıdaki üç alanın neredeyse tamamı için hazır bir iskelet sunmaktadır:

| Mevcut Bileşen | Mevcut Yetenek / Tablo Sütunları | Alan 21 ile Doğrudan Bağlantı |
| :--- | :--- | :--- |
| `src/db_schema.py` (`photos`) | `media_key`, `dedup_key`, `taken_at_ms`, `geo_lat`, `geo_lon`, `geo_city`, `geo_admin1`, `geo_country_name`, `distance_from_home_km`, `mobility_state` | Bilgi grafındaki **Photo** ve **Location** düğümlerinin, ayrıca seyahat rotası noktalarının temel kaynağıdır. |
| `src/db_schema.py` (`people_clusters`, `photo_people`) | `cluster_id`, `alias_code`, `display_name`, `is_pet`, `dedup_key` | Bilgi grafındaki **Person/Pet** düğümleri ve `APPEARED_IN` kenarları doğrudan bu tablolardan sıfır ek çıkarım maliyetiyle beslenebilir. |
| `src/db_schema.py` (`vision_analyses`) | `visual_summary`, `primary_domain`, `social_context`, `activity_label`, `theme`, `tags_json`, `is_noise`, `noise_type`, `embedding_blob` | 1) **Event/Activity/Theme** graf düğümlerini üretir.<br>2) `is_noise = 1` ve `noise_type` (`receipt`, `document`, `screenshot` vb.) sütunları, fiş/garanti/bilet çıkarım boru hattı için doğal bir ön-filtre (router) görevi görür. |
| `src/db_schema.py` (`albums`, `album_photos`) | `album_media_key`, `title`, `start_ts_ms`, `end_ts_ms`, `centroid_blob` | Mevcut albümler ve zaman aralıkları graf içinde üst seviye **Album/Collection** düğümleri olarak bağlanabilir. |
| `src/geo_intelligence.py` | Çevrimdışı GeoNames CC-BY-4.0 + SciPy `cKDTree`, ev üssü çıkarımı, `mobility_state` (`domestic_trip`, `international_trip`) | Seyahat segmentasyonu ve harita eşleştirme öncesi şehir/ülke zenginleştirmesini halihazırda çevrimdışı çözmektedir. |
| `src/event_segmenter.py` | `segment_photo_moments` (PhotoTOC log-gap + `MOM_0001`), `segment_trip_episodes` (`TRIP_0001`, `cities`, `span_days`), `infer_cluster_archetype` | Üretilen `MOM_*` ve `TRIP_*` kimlikleri, hem bilgi grafındaki **Moment/Trip** düğümlerine hem de GPX/GeoJSON seyahat rotası segmentlerine birebir karşılık gelir. |
| `config.yaml` | `vision.model: "gemini-3.5-flash-lite"`, `vision.fallback_model: "gemma-4-31b-it"`, `vision.noise_policy: "separate_albums"`, `privacy.send_person_names_to_llm: false` | `send_person_names_to_llm: false` ilkesi, GraphRAG ve belge OCR boru hatlarında `alias_code` ve PII maskeleme yaklaşımıyla birebir örtüşmektedir. |

---

## 3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

### P0 — Yüksek Öncelikli ve Hızlı Kazanımlar (Mevcut Altyapı Üzerinde)

1. **SQLite Tabanlı Kişi–Konum–Olay–Zaman Bilgi Grafı ve PPR Sorgu Motoru**
   - `src/db_schema.py` içine `kg_nodes (node_id, node_type, label, props_json)` ve `kg_edges (src_id, dst_id, rel_type, weight, ts_ms)` tablolarını ekleyin; ters yönlü gezinme performansı için **`CREATE INDEX idx_kg_edges_dst_type ON kg_edges(dst_id, rel_type)`** indeksini zorunlu kılın.
   - `photos`, `people_clusters`, `photo_people`, `vision_analyses` ile `segment_photo_moments` (`MOM_*`) ve `segment_trip_episodes` (`TRIP_*`) çıktılarını artımlı olarak bu grafa aktarın (LLM çağrısı gerektirmez).
   - Çok atlamalı sorular için grafı `NetworkX` veya `scipy.sparse` matrisine yükleyip **HippoRAG** yaklaşımındaki gibi **Personalized PageRank (PPR)** çalıştırarak ilgili fotoğraf/olay alt kümesini çıkarın; son yanıtı `privacy.send_person_names_to_llm: false` kuralına uyarak yerel `gemma-4-31b-it` veya maskelenmiş bağlamla sentezleyin.

2. **Seyahat Bölümlerinden (`TRIP_*`) Otomatik GPX 1.1, GeoJSON ve Çevrimdışı Hikaye Haritası Üretimi**
   - `segment_trip_episodes` ve `segment_photo_moments` çıktılarını kullanarak her gezi için:
     - RFC 7946 uyumlu `.geojson` (`MultiLineString` rota + `Point` durak/moment özellikleri; `[geo_lon, geo_lat]` sırasına dikkat ederek),
     - Standart **GPX 1.1** (`.gpx` `<trkseg>` + `<wpt>`) dosyası üretin.
   - Tek dosyalı (self-contained) bir **MapLibre GL JS** hikaye haritası şablonu oluşturarak kullanıcının tarayıcısında gezi duraklarını kronolojik zaman kaydırıcısı (timeline scrubber) ve küçük resim (thumbnail) önizlemeleriyle gezmesini sağlayın.

### P1 — Orta Öncelikli Derinleştirme

3. **Gürültü/Belge Görselleri İçin Yerel-Öncelikli Fiş, Bilet ve Garanti Çıkarım Boru Hattı**
   - `vision_analyses.is_noise = 1` veya `primary_domain` belge/ekran görüntüsü olarak işaretlenen öğeleri (`receipt`, `ticket`, `warranty`, `booking`) ayrı bir `document_extractions` tablosuna yönlendirin.
   - Görüntüyü önce yerel **RapidOCR** (ONNX Runtime, uzun kenar ≤2000 px) ile okuyun; regex + yerel NER ile hassas PII alanlarını (kart numarası, telefon, PNR, TCKN) maskeleyin.
   - Maskelenmiş metni Pydantic doğrulamalı **Gemini Structured Output (JSON Schema)** veya yerel `ollama` (`gemma-4-31b-it`) üzerinden geçirerek `doc_type`, `merchant_or_airline`, `date`, `total_amount`, `currency`, `warranty_expiry`, `pnr_masked` alanlarını yerel SQLite'a indeksleyin.

4. **İsteğe Bağlı Yerel Valhalla Meili ile Akıllı Harita Eşleştirme (Map Matching)**
   - Sadece GPS yoğunluğu yüksek yürüyüş veya araç yolculuğu segmentlerinde, isteğe bağlı bir yerel **Valhalla** konteyneri (`trace_route`, `shape_match: "walk_or_snap"`, `mode: "auto" | "pedestrian" | "bicycle"`) üzerinden seyrek fotoğraf koordinatlarını gerçek OpenStreetMap yol ağına oturtun (`polyline6` çözümüyle).

### P2 — İleri Faz ve Ölçekleme

5. **100K+ Düğüm Ölçeği İçin Gömülü Cypher Motoru ve Sürekli Bellek**
   - Arşiv boyutu 100.000+ düğümü aştığında, graf katmanını SQLite'tan **LadybugDB (KùzuDB çatalı)** veya benzeri bir gömülü Cypher motoruna taşıyarak 3+ atlamalı sorgu gecikmesini 40–80 ms bandında sabit tutun; yeni fotoğraflar eklendikçe tam yeniden indeksleme gerektirmeyen HippoRAG 2 tarzı artımlı bellek güncellemesi uygulayın.

6. **Çevrimdışı Vektör Karoları (PMTiles) ve Multimodal Graf Birleştirme**
   - Tamamen internet bağlantısız hikaye haritaları için bölgesel OSM verisini PMTiles formatında paketleyin ve `vision_analyses.embedding_blob` vektörlerini graf düğümleriyle birleştirerek hibrit görsel-ilişkisel arama sunun.

---

## 4. Kaynaklar ve Referanslar

| # | Kaynak / Makale / Araç | Odak Alanı | URL |
| :--- | :--- | :--- | :--- |
| 1 | Edge et al. (2024) — *From Local to Global: A Graph RAG Approach to Query-Focused Summarization* (`arXiv:2404.16130`) | Microsoft GraphRAG | https://arxiv.org/abs/2404.16130 |
| 2 | Guo et al. (2024/2025) — *LightRAG: Simple and Fast Retrieval-Augmented Generation* (`arXiv:2410.05779`) | LightRAG (Dual-level & artımlı graf) | https://arxiv.org/abs/2410.05779 |
| 3 | Gutiérrez et al. (2024) — *HippoRAG: Neurobiologically Inspired Long-Term Memory for LLMs* (`arXiv:2405.14831`) | HippoRAG & Personalized PageRank | https://arxiv.org/abs/2405.14831 |
| 4 | Gutiérrez et al. (2025) — *HippoRAG 2: From RAG to Memory* (`arXiv:2502.14802`) | Sürekli öğrenen çok atlamalı bellek | https://arxiv.org/abs/2502.14802 |
| 5 | *GraphRAG-Bench: Challenging Domain-Specific Reasoning* (`arXiv:2506.02404`) | GraphRAG indeks/sorgu maliyet ölçütü | https://arxiv.org/html/2506.02404v2 |
| 6 | *RAGU: A Multi-Step GraphRAG Engine with a Compact Domain-Adapted LLM* (`arXiv:2607.11683`) | Çok atlamalı QA & GPU maliyet analizi | https://arxiv.org/html/2607.11683v1 |
| 7 | Ivan Bardak — *GraphRAG cost: indexing, queries and freshness* | Token & maliyet karşılaştırması | https://bardak.ai/posts/graphrag-cost |
| 8 | *SQLite vs Kuzu vs Neo4j: Which Graph DB Survives 1M Code Nodes?* | Ölçek bazlı gömülü graf seçimi | https://dev.to/kenimo49/sqlite-vs-kuzu-vs-neo4j-which-graph-db-survives-1m-code-nodes-4nei |
| 9 | SitePoint — *Embedded Graphs: Kùzu vs SQLite Recursive CTEs* | Bitişiklik listesi vs B-tree CTE | https://www.sitepoint.com/embedded-graphs-nodejs-kuzu-sqlite-recursive-ctes |
| 10 | KùzuDB Graph RAG Reference Repository | Gömülü Cypher & NetworkX birlikte çalışabilirliği | https://github.com/kuzudb/graph-rag |
| 11 | Saki & Hagen (2022) — *A Practical Guide to an Open-Source Map-Matching Approach for Big GPS Data* | Valhalla vs OSRM açık kaynak harita eşleştirme | https://d-nb.info/1274817242/34 |
| 12 | RouteMatching — *Valhalla Meili Map Matching for Telematics* | HMM/Viterbi, `[lon, lat]` ve `polyline6` | https://www.routematching.com/routing-engine-integration-for-fleet-telematics/valhalla-meili-map-matching-for-telematics |
| 13 | Valhalla Docs — *Map Matching Service API Reference* | `trace_route`, `trace_attributes`, `walk_or_snap` | https://valhalla.github.io/valhalla/api/map-matching |
| 14 | Dawarich Atlas — *Map Matching Docs* | Epoch zaman damgalı GeoJSON/GPX eşleştirme | https://atlas.dawarich.app/docs/map-matching |
| 15 | MapLibre GL JS Examples & `maplibre-gl-geophoto` | Vektör hikaye haritası & geotagged foto eklentisi | https://www.maplibre.org/maplibre-gl-js/docs/examples |
| 16 | `opengeos/maplibre-gl-geophoto` | MapLibre üzerinde yerel geotagged fotoğraf yörüngesi | https://github.com/opengeos/maplibre-gl-geophoto |
| 17 | Solovev (2026) — *OCR-Based vs. End-to-End Transformer Pipelines for Receipt Information Extraction on SROIE 2019* | SROIE 2019 LayoutLM vs Donut karşılaştırması | https://sergeisolovev.com/papers/ocr-vs-donut.pdf |
| 18 | `ocr-layoutlmv3-vs-ocr-free-donut` Benchmark | LayoutLMv3 (0,9409 F1) vs Donut | https://github.com/PneumaGo/ocr-layoutlmv3-vs-ocr-free-donut |
| 19 | *Traditional OCR vs Document Parsing VLMs: Receipt Benchmark (2026)* | SROIE & CORD gecikme, maliyet ve F1 ölçütleri | https://imagetotable.ai/references/traditional-ocr-vs-document-parsing-vlm |
| 20 | *From Pixels to Pairs: LLM-Based Key–Value Extraction in Noisy Document Settings* (`arXiv:2609.17538`) | Gürültülü OCR (PaddleOCR vs Tesseract) + LLM | https://arxiv.org/html/2609.17538v1 |
| 21 | RapidOCR vs PaddleOCR CPU Speed Benchmark | RapidOCR + ONNX Runtime CPU performansı | https://github.com/RapidAI/RapidOCRDocs/blob/main/docs/blog/posts/rapidocr_vs_paddleocr_speed.md |
| 22 | Google AI Studio — *Structured Outputs (JSON Schema)* | Gemini şema zorlamalı JSON çıkarımı | https://aistudio.google.com/docs/structured-output |
| 23 | LogRocket — *Build a Local AI Proxy to Redact PII Before LLMs* | GLiNER ile yerel PII maskeleme katmanı | https://blog.logrocket.com/build-local-ai-proxy-redact-pii-before-llms |
