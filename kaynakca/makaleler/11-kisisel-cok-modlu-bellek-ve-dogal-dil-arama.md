# Alan 11: Kişisel Çok-Modlu Bellek, Doğal Dil Arama ve Uzun Vadeli Anı Sentezi

> **Kapsam:** Kişisel fotoğraf arşivleri üzerinde çok-modlu RAG (Multimodal RAG), niyet odaklı doğal dil geri çağırma ve sorgu genişletme, ajan tabanlı isteğe bağlı bellek kürasyonu (agentic on-demand memory curation) ile uzun vadeli kişisel yaşam zaman çizelgeleri / "Bugün Geçmişte" (On This Day / Throwback) anı özetleme mimarileri.
> **Kod Tabanı Bağlamı:** `src/db_schema.py`, `src/embeddings.py`, `src/cluster_planner.py`, `src/event_segmenter.py` ve `config.yaml` üzerindeki mevcut SQLite WAL bellek ve kümeleme altyapısının etkileşimli bir kişisel bellek arama ve özetleme motoruna evrimi.

---

## Yönetici Özeti

Geleneksel fotoğraf düzenleme sistemleri yalnızca **görsel benzerlik eşleştirme** (CLIP/SigLIP) veya statik albüm sınıflandırmasına odaklanır. Ancak 2025–2026 dönemindeki akademik literatür (*PhotoBench*, *camroll-agent*, *MemPilot*, *Pensieve*, *MIRIX-2.0*, *ReMAP*, *TierMem*, *vstash*), gerçek kişisel fotoğraf arşivlerindeki doğal dil aramalarının saf görsel eşleştirmeden kökten farklı olduğunu ortaya koymaktadır:

1. **Modalite Boşluğu (Modality Gap) ve Çok-Kaynaklı Akıl Yürütme:** *PhotoBench* (2026), birleşik çok-modlu gömme (embedding) modellerinin yalnızca görsel sorgularda güçlü olduğunu, ancak tarih, konum ve sosyal kimlik kısıtları eklendiğinde çöktüğünü kanıtlamıştır.
2. **Hiyerarşik Bellek Piramidi ve Token Verimliliği:** *camroll-agent* (2026), SQLite + FTS5 (BM25) + yoğun vektör indeksi üzerinde **Pikseller → Altyazı+Metadata → Olay Özetleri** piramidi kurarak tüm altyazıları bağlama vermeye (150k token) kıyasla yalnızca **3,2k token** ile daha yüksek doğruluk elde etmektedir.
3. **Hibrit Arama ve Sorgu Genişletme:** *vstash* (2026) ve *HyDE* (Gao et al., 2023), tek bir SQLite dosyasında FTS5 BM25 ile yoğun vektör aramasını **Uyarlamalı IDF-Ağırlıklı RRF** ile birleştirmenin ve sıfır-atış (zero-shot) hipotetik belge üretiminin geri çağırma kalitesini %17–26+ artırdığını göstermektedir.
4. **İsteğe Bağlı ve Katmanlı Bellek Kürasyonu:** *Pensieve* yazma zamanında hatırlama-odaklı zenginleştirme yaparken, *MIRIX* altı tipli ajan belleğiyle depolamayı %99,9 küçültür; *MemPilot* ve *TierMem* ise sorgu anında ucuz özet katmanından ham görsel/sayfa katmanına yalnızca gerektiğinde eskalasyon yaparak token maliyetini %54+ düşürür.
5. **Anı Özetleme ve Olay-Özgü Belirginlik:** Uzun vadeli zaman çizelgelerinde ve "Bugün Geçmişte" özetlerinde fotoğraf seçimi tekil estetikten çok **olay-özgü önem**, **zamansal benzersizlik**, **çeşitlilik/tekrar cezası** ve **kullanıcı kontrollü hassasiyet korumalarına** dayanmalıdır.

---

## 1. Çok-Modlu RAG ve Kişisel Fotoğraf Arşivleri Üzerinde Doğal Dil Bellek Araması

### 1.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf akışları, web tabanlı görsel-metin veri setlerinden (ör. MS-COCO, WebQA) üç kritik noktada ayrılır: (i) yoğun zamansal süreklilik ve seri çekim (burst) tekrarları, (ii) EXIF/GPS/kimlik gibi görsel-dışı üstverilerin anlamla iç içe geçmesi ve (iii) tek bir "en iyi eşleşme" yerine ilgili **tüm** fotoğrafların eksiksiz döndürülmesi (one-to-many retrieval) ile arşivde karşılığı olmayan sorgularda **çekimser kalabilme (zero-ground-truth abstention)** zorunluluğu.

#### PhotoBench (Zhang, Wang & Lin, 2026)
*PhotoBench* (arXiv:2603.01493v2), gerçek kişisel albümlerden oluşturulan ilk **kişiselleştirilmiş, niyet odaklı fotoğraf geri çağırma** kıyaslamasıdır.
- **Veri Seti:** 2018–2025 aralığını kapsayan 3 gerçek kişisel albümden **3.582 fotoğraf** (%83,4'ü geçerli yüksek hassasiyetli GPS ve zaman damgalı, 20 tekrarlayan kişi, %25,1 portre) ve **1.188 iki dilli (EN/ZH) sorgu**.
- **Çok-Kaynaklı Profil Modeli:** Her fotoğraf $P_i = \{V_i, M_i, F_i, E_i\}$ dörtlüsü olarak modellenir: görsel semantik ($V_i$), uzamsal-zamansal metadata ($M_i$), yüz/sosyal kimlik ($F_i$) ve zamansal olay bağlamı ($E_i$).
- **Temel Teşhisler:**
  - *Modality Gap:* VLM2Vec veya RzenEmbed gibi birleşik çok-modlu gömme modelleri salt görsel sorgularda başarılıyken, açık metadata veya kişi doğrulaması gerektiren sorgularda dramatik biçimde çöker.
  - *Source Fusion Paradox:* Harici araçlara sahip büyük ajan modelleri tek kaynaklı sorgularda gömme modellerini geçse de, birden fazla kısıt birleştiğinde araç orkestrasyonundaki hatalar nedeniyle doğrusal olmayan performans düşüşü yaşar.
- **Nicel Bulgular:**
  - En güçlü gömme modeli **RzenEmbed-v2-7B**: İngilizce R@1=25,6, R@5=48,5, R@10=56,5, R@20=64,1 (NDCG@20=55,8); Çince R@20=65,1.
  - Altyazı-tabanlı metin gömme (**Qwen3-Embedding-4B**): Çince R@1=25,6, R@10=51,6, R@20=57,9 (NDCG@20=51,4).
  - Araç kullanan genel ajanlar: **Claude-Opus-4.5** (Çince R@10=68,7, R@20=71,7; küme F1=50,5), **OpenAI-o3** (İngilizce R@20=71,1; Zero-GT Reject-F1=33,9), **Qwen3-235B-A22B** (küme F1=51,9).
  - **Uzmanlaşmış 3-Fazlı Ajan Çerçevesi** (4B VLM planlayıcı/değerlendirici/altyazıcı + 2B VLM gömme + 3 aşamalı yönlendirme: *kural eşleştirme → niyet odaklı metadata/hibrit yönlendirme → ajan planlayıcıya eskalasyon*): Normal sorgularda **%63,3 F1**, **%70,2 Recall** ve Zero-GT sorgularda **%52,0 Reject-F1** ile tüm genel ajanları geride bırakır.

#### camroll / camroll-agent (2026)
*Personal AI Agent for Camera Roll VQA* (arXiv:2606.05275v1), 2–6 yıllık uzun erimli kişisel kamera ruloları üzerinde doğal dil soru-cevap (VQA) ve bellek araması sunar.
- **Veri Seti ve Soru Anatomisi:** 50 kullanıcı, **31.476 fotoğraf**, **2.500 QA çifti**. Episodik sorular (zaman/yer/olay) semantik sorulardan ~2 kat daha uzundur (**15,9 vs. 7,3 kelime**). Soruların yalnızca **%46,2'si** tek bir fotoğraftan yanıtlanabilirken, **%32,2'si** çoklu fotoğraf, **%20,0'ı** ise tüm kamera rulosu bağlamı gerektirir.
- **Üç Katmanlı Bellek Piramidi ve SQLite Altyapısı:**
  1. *Pikseller:* Ham fotoğraflar.
  2. *Görüntü Altyazıları:* Kişiselleştirilmiş altyazı + zaman damgası/konum üstverisi.
  3. *Olay Özetleri:* Kronolojik olarak bitişik grupların doğal dil özetleri.
  - Tüm indeks **SQLite** içinde iki normalize tabloda (`image/caption` ve `event`, `event_id` yabancı anahtarıyla bağlı) tutulur; sözcüksel arama **SQLite FTS5 (BM25)**, anlamsal arama ise **FAISS** (`all-MiniLM-L6-v2`) ile yürütülür.
- **5 Özel Araçlı ReAct Döngüsü:** `search(query)` (anlamsal vektör), `grep(keyword)` (FTS5 BM25), `list(condition)` (tarih/konum SQL filtresi), `get(id)` (tam metin kaydı), `view(id, prompt)` (metin yetersiz kaldığında VLM ile ham piksel/OCR inceleme; en fazla 25 araç adımı, en fazla 5 `view` çağrısı, çağrı başı en fazla 6 görsel).
- **Nicel Karşılaştırma ve Token Verimliliği:**

| Sistem / Yöntem | İnşa Süresi | Sorgu Token | Çoktan Seçmeli Recall / Acc | Serbest Metin Recall / Judge |
| :--- | :---: | :---: | :---: | :---: |
| All Captions (Brute-force MLLM) | 1,5 sa | 150,0k | 100,0 / 63,4 | 100,0 / 3,82 |
| All Images (Brute-force MLLM) | 0,0 sa | 750,0k | 100,0 / 76,5 | 100,0 / 5,01 |
| Self-RAG | 1,5 sa | 2,0k | 25,8 / 46,2 | 19,8 / 2,41 |
| HippoRAG2 | 1,6 sa | 1,0k | 50,1 / 48,5 | 50,1 / 2,58 |
| Mem0 (Memory Layer) | 1,5 sa | 1,0k | 75,3 / 53,2 | 75,3 / 2,68 |
| ClaudeCode (Genel Ajan) | 0,0 sa | 59,0k | — / 54,0 | — / 3,77 |
| **camroll-agent** | **1,5 sa** | **3,2k** | **88,5 / 70,5** | **83,1 / 4,11** |
| Oracle (Üst Sınır) | 0,0 sa | 2,0k | 100,0 / 86,4 | 100,0 / 6,33 |

#### MuRAG, RealMem, mmRAG ve MemexQA
- **MuRAG** (Chen et al., EMNLP 2022, arXiv:2210.02928): 527M parametreli (ViT-Large 307M + T5-Base 220M) ilk çok-modlu RAG mimarisidir. `[CLS]` vektörü üzerinden Maksimum İç Çarpım Araması (MIPS) ile Top-K görsel/metin getirir; WebQA full-wiki'de **31,5 Overall** (CLIP+VLP: 16,1), MultimodalQA'da **51,4 EM** (AutoRouting+CLIP: 34,7) elde eder. Ancak her görselin **196 yama tokenı** (16×16 patch) tüketmesi nedeniyle karesel dikkat maliyeti Top-K büyüdükçe ölçeklenmeyi sınırlar.
- **RealMem** (arXiv:2601.06966v1): Uzun erimli proje diyaloglarında (2.000+ oturum, 1.415 sorgu) bellek sistemlerinin sistem verimliliğini ölçer. Bellek ekleme (ingestion) tüm sistemlerde geri çağırmadan çok daha yavaştır: **A-mem** (ekle 8,66s / getir 0,013s / 500 token), **Graph Mem** (26,90s / 0,188s / 1.224 token), **Mem0** (11,75s / 1,261s / 4.178 token), **MemoryOS** (14,76s / 0,151s / 9.201 token). Ayrıca yalnızca sıkıştırılmış bellek yerine ilgili ham oturumların (session-based) getirilmesi QA skorunu belirgin biçimde artırır (ör. Mem0 0,514 → 0,609).
- **mmRAG** (arXiv:2505.11180v1): Metin, tablo ve bilgi grafiği (3,2M parça) üzerinde modüler RAG kıyaslamasıdır; yoğun geri çağırıcı olarak **BGE**'nin (NDCG@1=0,617, Hits@1=0,703) BM25'i (0,531) ve Contriever'ı (0,216) geçtiğini, **LLM tabanlı sorgu yönlendiricinin** (query router) anlamsal yönlendiriciden tutarlı biçimde üstün olduğunu gösterir.
- **MemexQA / FVTA** (Jiang et al., 2018, arXiv:1806.01873v2): 101 gerçek Flickr kullanıcısının 13.591 fotoğrafı ve 20.563 QA çifti ile kişisel albüm QA alanının öncüsüdür; odaklanmış görsel-metin dikkati (FVTA) mAP=0,312 ve HIT@3=%35,66 ile kanıt fotoğrafları (grounding photos) döndürme yaklaşımını başlatmıştır.

### 1.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut veritabanı şemamız (`src/db_schema.py`), *PhotoBench*'in $P_i = \{V_i, M_i, F_i, E_i\}$ profil yapısının ve *camroll-agent*'ın üç katmanlı piramidinin büyük bölümünü halihazırda barındırmaktadır:
- **Görsel Semantik ($V_i$) ve Altyazı Katmanı:** `vision_analyses` tablosu `visual_summary`, `primary_domain`, `social_context`, `activity_label`, `theme`, `tags_json`, `is_noise`, `noise_type`, `confidence` ve `embedding_blob` (`embedding_model`, `embedding_dim`) sütunlarını saklar. `src/cluster_planner.py` içindeki `_build_photo_semantic_text()` fonksiyonu bu alanları tek bir zenginleştirilmiş Türkçe/İngilizce metne dönüştürür.
- **Uzamsal-Zamansal Metadata ($M_i$):** `photos` tablosu `taken_at_ms`, `timezone_offset_ms`, `geo_lat`, `geo_lon`, `geo_city`, `geo_admin1`, `geo_country_code`, `geo_country_name`, `distance_from_home_km`, `mobility_state`, `location_name`, `is_favorite`, `sharpness_score`, `burst_group_id` ve `is_burst_rep` alanlarına sahiptir.
- **Sosyal Kimlik ($F_i$):** `people_clusters` (`cluster_id`, `alias_code`, `display_name`, `is_pet`, `photo_count`) ve `photo_people` (`dedup_key`, `cluster_id`) tabloları mevcuttur (`config.yaml` içinde `scan.enable_people_sync` ve `privacy.send_person_names_to_llm: false` ile gizlilik kontrollüdür).
- **Eksik Katman (Olay Özetleri $E_i$):** `src/event_segmenter.py` (`segment_photo_moments`, `segment_trip_episodes`) anları ve gezileri çalışma zamanında bölümleyebilse de, bu olaylar henüz kalıcı bir `memory_events` tablosunda özetlenip indekslenmemekte ve doğal dil arama (CLI/API) uç noktası bulunmamaktadır.

### 1.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **P0 — Kalıcı Olay Özetleri Katmanı (`memory_events`):** `src/db_schema.py` içine `memory_events` (`event_id`, `start_ts_ms`, `end_ts_ms`, `geo_city`, `mobility_state`, `people_aliases_json`, `event_summary`, `centroid_blob`, `photo_count`) ve `event_photos` tabloları eklenerek *camroll-agent* benzeri 3 katmanlı bellek piramidi tamamlanmalıdır.
- **P1 — Doğal Dil Bellek Arama Komutu (`search`):** `photos`, `vision_analyses`, `people_clusters` ve `memory_events` üzerinde çalışan, sonuçları kanıt fotoğraflarıyla (`media_key`, `thumb_path`, `visual_summary`) döndüren ve Zero-GT eşiği altında "eşleşen anı bulunamadı" diyebilen (`abstention`) bir `src/memory_search.py` modülü geliştirilmelidir.
- **P2 — `view()` Eskalasyonlu Çoklu-Fotoğraf VQA:** *camroll-agent*'ın %52'lik çoklu-fotoğraf / tüm-rulo soru dağılımı dikkate alınarak, metin özetlerinin yetersiz kaldığı ince detay/OCR sorularında en fazla 4–6 adayın `thumb_path` dosyasını `config.yaml`'daki `vision.model` (`gemini-3.5-flash-lite`) ile anlık inceleyen bir VQA döngüsü eklenmelidir.

---

## 2. Niyet Odaklı Kişisel Fotoğraf Geri Çağırma ve Semantik Sorgu Genişletme

### 2.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf aramasında kullanıcı sorguları genellikle kısadır ve örtük kısıtlar içerir (ör. *"geçen yaz ailemle deniz kenarında gün batımı"* veya *"fişteki IBAN numarası"*). Bu sorguları tek bir kosinüs benzerliği adımına indirmek hem **modalite boşluğuna** hem de **sözcüksel uyuşmazlığa (vocabulary mismatch)** yol açar.

#### Yapısal Kısıt Ayrıştırma (Temporal / Spatial / Entity Query Parsing)
*PhotoBench* (2026) analizine göre birleşik vektör araması açık tarih, yer ve kişi kısıtlarını koruyamadığı için sorgunun geri çağırma öncesinde **nöro-sembolik** olarak ayrıştırılması gerekir:
- **Zaman Ayrıştırma:** Göreli ifadeler ("geçen yaz", "2024 Ramazan", "geçen hafta sonu") mutlak `[start_ts_ms, end_ts_ms]` aralığına çevrilir.
- **Mekân ve Hareketlilik Ayrıştırma:** Şehir/ülke adları (`geo_city`, `geo_country_name`), ev çevresi vs. seyahat ayrımı (`mobility_state IN ('domestic_trip', 'international_trip')`) yapısal SQL filtresine dönüştürülür.
- **Varlık/Kişi Ayrıştırma:** Kişi/evcil hayvan adları `people_clusters` üzerinden `cluster_id` veya gizlilik-korumalı `alias_code` kümesine çözümlenir.

#### HyDE (Hypothetical Document Embeddings) ve Sorgu Genişletme
*Precise Zero-Shot Dense Retrieval without Relevance Labels* (Gao et al., ACL 2023, arXiv:2212.10496), kısa kullanıcı sorgusunu doğrudan gömmek yerine bir LLM'ye hipotetik bir belge/altyazı ürettirip bunu belge-belge gömme uzayında aramanın gücünü göstermiştir:
- **TREC DL19 / DL20 Sonuçları:** Denetimsiz Contriever'ın nDCG@10 skoru **44,5 → 61,3** (DL19) ve **42,1 → 57,9** (DL20) seviyesine yükselerek BM25'i (50,6 / 48,0) geride bırakır ve MS MARCO üzerinde denetimli eğitilmiş Contriever-FT'ye (62,1) yaklaşır; Recall@1k **%88,0**'e çıkar.
- **Düşük Kaynaklı ve Çok-Dilli Görevler:** BEIR TREC-COVID'de nDCG@10 **27,3 → 59,3**, SciFact'te **64,9 → 69,1** (Contriever-FT: 67,7); çok-dilli Mr.TyDi'de Korece MRR@100 **22,3 → 30,6**, Japonca **19,5 → 30,7** olur.
- **Asimetrik Hibrit Etki (SemEval 2026, Kim et al.):** HyDE'ın **BM25 üzerinde +%26,7 nDCG@10**, yoğun arama üzerinde ise **+%4,0** iyileştirme sağladığı; buna karşılık anahtar kelime tabanlı sorgu sadeleştirmesinin performansı **%11–28 düşürdüğü** gösterilmiştir.
- **Paraphrasing Uyarısı (UTokyo-HitU, TREC 2025 RAG):** Sorgunun serbestçe başka cümlelere çevrilmesi (query paraphrasing) anlamsal kayma (semantic drift) nedeniyle doğruluğu tutarlı biçimde düşürürken, dört yöntemli hibrit geri çağırma (BM25 + SPLADE + BGE-small + Qwen3-Embedding-0.6B) + RRF + LLM yeniden sıralama en yüksek kararlılığı verir.

#### SQLite Üzerinde Yerel-Öncelikli Hibrit Arama (FTS5 BM25 + Vektör + Uyarlamalı RRF)
Harici vektör veritabanı kurmadan tek bir SQLite dosyasında yüksek kaliteli hibrit arama mümkündür:
- **Reciprocal Rank Fusion (RRF):** SQLite FTS5'in negatif BM25 skorları ile kosinüs mesafesi (0..2) doğrudan toplanamaz. RRF skor kalibrasyonu gerektirmeden yalnızca sıralamaları birleştirir:
  $$\text{RRF}(d) = \sum_{i} \frac{w_i}{k + \text{rank}_i(d)}, \quad k = 60$$
- **vstash — Uyarlamalı IDF-Ağırlıklı RRF** (Steffens, 2026, arXiv:2604.15484v1): Tek SQLite dosyasında `FTS5` + `sqlite-vec` + `fts5vocab` sanal tablosu kullanır. Sabit RRF ağırlıkları (0,6 vektör / 0,4 FTS) uzun ve anlamsal sorgularda başarısız olur: ArguAna kıyaslamasında sabit ağırlıklar **0,3599** NDCG@10 alırken, sorgu terimlerinin ortalama IDF değerini sigmoid ile ağırlığa çeviren **Uyarlamalı IDF RRF** (nadir/özel terimlerde FTS'yi, yaygın sözcüklerde vektörü yükseltir) **0,4370**'e (**+%17,6 göreceli artış**) ulaşır.
- **Gecikme ve Doğruluk Ablasyonu (`vstash`):** 2.602 parçalık korpusta Hibrit RRF yalnızca **4,78 ms** gecikme ile 0,758 NDCG@10 elde eder (yalnızca vektör: 21,0 ms / 0,742; yalnızca FTS: 1,94 ms / 0,699). 786 parçalık LLM bellek korpusunda ise P@3 **1,000** ve gecikme **1,61 ms**'dir.
- **Üretim Ölçeği Kanıtı:** Alex Garcia'nın `sqlite-vec` + FTS5 tek-CTE RRF deseni ve 16.894 dosya / 49.746 parça için yalnızca **83 MB** tek SQLite dosyasında çalışan yerel hibrit sistemler, kişisel fotoğraf arşivlerinin (10k–100k fotoğraf) tamamen yerel ve sıfır-altyapı (zero-infra) ile milisaniyeler içinde aranabileceğini kanıtlar.

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- **Mevcut Gömme Altyapısı (`src/embeddings.py`):** `pack_vector`/`unpack_vector` ile float32 vektörler `vision_analyses.embedding_blob` ve `albums.centroid_blob` içinde saklanıyor. Sağlayıcı olarak `gemini-embedding-001`, yerel Ollama `bge-m3` (`embed_texts_ollama`) ve çevrimdışı `local_tfidf` (`fit_transform_local_tfidf`) destekleniyor. Ayrıca `apply_abtt()` (All-but-the-Top anizotropi giderme) ve `compute_csls()` (hubness giderme) fonksiyonları halihazırda mevcut.
- **Eksik Sözcüksel ve Yapısal İndeksler:** `src/db_schema.py` içinde henüz bir `FTS5` sanal tablosu (`vision_analyses_fts`) veya `sqlite-vec` (`vec0`) tablosu bulunmuyor. `photos` tablosunda `idx_photos_taken_at` mevcut ancak `geo_city`, `mobility_state` ve `is_favorite` üzerinde bileşik filtre indeksleri yok.
- **Dil ve Gizlilik Uyumu:** `config.yaml`'da `vision.language: "tr"` ve `privacy.send_person_names_to_llm: false` tanımlı. Türkçe eklemeli dil yapısı nedeniyle FTS5'te `unicode61` tokenizer'a ek olarak `trigram` veya kök/önek eşleştirme, kişi adları için ise yerel SQLite `people_clusters.display_name → alias_code` çözümlemesi (LLM'ye gerçek isim göndermeden) kritik önem taşır.

### 2.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **P0 — `vision_analyses_fts` (SQLite FTS5) + `fts5vocab` Kurulumu:** `src/db_schema.py` göçlerine `visual_summary`, `activity_label`, `theme`, `tags_json`, `location_name`, `geo_city` ve `description` sütunlarını indeksleyen bir FTS5 sanal tablosu ve `AFTER INSERT/UPDATE/DELETE` tetikleyicileri eklenmelidir.
- **P1 — Nöro-Sembolik Sorgu Ayrıştırıcı + Uyarlamalı RRF:** Yerel/hafif metin modeli (`config.yaml` → `vision.text_model: "gemma-4-31b-it"`) ile sorgudan yapısal SQL filtreleri (`taken_at_ms`, `geo_city`, `mobility_state`, `people_clusters`, `is_noise=0`) çıkarılmalı; kalan anlamsal sorgu için `FTS5 BM25` ve ABTT-normalize edilmiş yoğun vektör sıralamaları *vstash* tarzı **Uyarlamalı IDF-Ağırlıklı RRF** ($k=60$) ile birleştirilmelidir.
- **P2 — Fotoğraf-Altyazı HyDE Genişletmesi ve `sqlite-vec` Geçişi:** Kısa veya soyut niyet sorgularında ("huzurlu doğa yürüyüşü", "eski araba tamiri") LLM'ye `_build_photo_semantic_text()` şablonuyla uyumlu 1–2 cümlelik hipotetik görsel özet ürettirilerek (HyDE) hem BM25 hem yoğun arama güçlendirilmeli; 50.000+ fotoğraf ölçeğinde bellek içi NumPy matris taraması yerine isteğe bağlı `sqlite-vec` (`vec0` yardımcı kolon destekli ön-filtreleme) etkinleştirilmelidir.

---

## 3. Ajan Tabanlı İsteğe Bağlı Bellek Kürasyonu (Agentic On-Demand Memory Curation)

### 3.1 Literatür ve Teknik Bulgular

Kişisel çok-modlu arşivlerde temel mimari soru şudur: **"Hangi bilgi yazma zamanında çıkarılıp saklanmalı, hangisi sorgu zamanında ham veriden yeniden türetilmeli ve buna kim karar vermeli?"** 2025–2026 literatürü bu karar noktasını dört özgün mimari desen etrafında çözümler.

#### 1. Yazma-Zamanı Zenginleştirme: Pensieve / Memory-QA (2025)
*Memory-QA* (arXiv:2509.18436v2), bir anıyı `(image, invocation_command, timestamp, location)` dörtlüsü olarak tanımlar.
- **Çevrimdışı (Write-Time) Kürasyon:** Her görüntüye (i) **Lumos OCR** metni, (ii) gelecekte sorulabilecek hatırlama sorularını öngörerek yazılmış **Llama3.2-90B** altyazısı ve (iii) kısa komut tamamlama (ör. *"bunu hatırla"* → *"142 numaralı park yerine park ettiğimi hatırla"*) eklenir.
- **Çok-Sinyalli Geri Çağırma:** Sorgu zamanında anlamsal benzerlik + güncellik (recency) + tarih + konum sinyalleri birleştirilir; üretici model ilgisiz sonuçları yok sayacak şekilde gürültü enjeksiyonuyla eğitilir.
- **Nicel Sonuç:** 9.357 hatırlama soruluk kıyaslamada VISTA ve RagVL gibi MM-RAG sistemlerini **+%14** doğrulukla geçer. En çarpıcı bulgu: **zenginleştirilmiş metin anılarını okuyan salt-metin bir LLM, ham pikselleri okuyan bir VLM ile aynı doğruluğa ulaşır.** Bu durum, yazma zamanında kaliteli metinleştirme yapıldığında sorgu zamanı maliyetinin dramatik biçimde düşürülebileceğini kanıtlar.

#### 2. Tipli Çok-Ajanlı Kalıcı Bellek: MIRIX & MIRIX-2.0 (2025–2026)
*MIRIX* (arXiv:2507.07957) ve *MIRIX-2.0* (arXiv:2611.12068), heterojen kişisel verileri tek bir düz tabloya yığmak yerine **altı tipli bellek bileşenine** ayırır:
1. **Core Memory:** Kullanıcı profili/persona (kapasite %90'ı aşınca kontrollü yeniden yazım).
2. **Episodic Memory:** Zaman damgalı olaylar (`event_type`, `summary`, `details`, `actor`, `timestamp`).
3. **Semantic Memory:** Kavramsal/ilişkisel bilgiler (`name`, `summary`, `details`, `source`).
4. **Procedural Memory:** Adım adım alışkanlık/iş akışları.
5. **Resource Memory:** Belgeler, fişler, referans içerikler.
6. **Knowledge Vault:** Hassas veriler (`sensitivity`, `secret_value` — yüksek hassasiyetli kayıtlar sıradan aramalardan yalıtılır).
- **Aktif Geri Çağırma ve Depolama Verimliliği:** Bir *Meta Memory Manager* gelen veriyi ilgili yöneticilere paralel yönlendirir. Sorgu anında iki aşamalı *Active Retrieval* (`embedding_match`, `bm25_match`, `string_match`) her bileşenden top-10 kayıt çeker. **ScreenshotVQA** kıyaslamasında (3 kullanıcı, ~29k ekran görüntüsü, Gemini-2.5-flash-preview) MIRIX **0,5950** doğruluk ve yalnızca **15,89 MB** depolama ile SigLIP@50'yi (0,4410 doğruluk, **15,07 GB** depolama) **+%35 doğruluk ve %99,9 depolama tasarrufuyla** geçer.
- **MIRIX-2.0:** Epizodik ve semantik kayıtları n-ary çerçevelerle birbirine bağlayan bir **köken hipergrafı (provenance hypergraph)** ve açık kanıt bütçesi ekler; LoCoMo'da **%91,4** (v1: %85,38), LongMemEval-S'de **%72,6** (+14,3 puan) skoruna ulaşır.

#### 3. Çalışma-Zamanı Öğrenilmiş Orkestrasyon: MemPilot (2026)
*MemPilot* (arXiv:2610.06830), yazma zamanında belleği ucuz ve sorgudan bağımsız tutup asıl kürasyon kararını **çalışma zamanına** taşır.
- **Çift Görünümlü Bellek:** (i) LLMLingua-2 (0,4 sıkıştırma oranı) ile oluşturulmuş sorgudan bağımsız sıkıştırılmış bellek bankası (`Qwen3-Embedding-0.6B`) ve (ii) ham 256-token çok-modlu geçmiş parçaları.
- **Ayrıştırılmış Ajan Eylemleri:** Metin-tabanlı orkestratör (`Qwen3-4B-Instruct`) ham piksel görmez; `Retrieve` (ne getirilecek?) ile `Curate` (ham kanıt hangi modelle, hangi talimatla ve görsel erişimle işlenecek?) eylemlerini birbirinden ayırır ve heterojen harici LLM/VLM havuzuna delege eder.
- **Kaynak-Farkında GRPO Eğitimi:** Kalite, parasal maliyet ve gecikmeyi birlikte optimize eder (*objective-wise advantage decoupling* + *prefix-based marginal utility*).
- **Ablasyon Sonuçları (Qwen3-VL-4B-Instruct cevap modeli):** Tam MemPilot-Bal **37,40 LLM-Judge** (maliyet $1.1 \times 10^{-2}$) elde ederken; LLM/VLM delegasyonu kaldırıldığında **14,58**, marjinal fayda kaldırıldığında **14,82**, `Retrieve`–`Curate` ayrıştırması kaldırıldığında **15,35**'e düşer. Maliyet/gecikme ağırlığı artırıldığında politika yalnızca kanıt sayısını değil, `Curate` sıklığını ve görsel erişim oranını da uyarlamalı olarak azaltır.

#### 4. Akıl Yürütme-Zamanı ve Katmanlı Kanıt Geri Çağırma: ReMAP & TierMem (2026)
- **ReMAP** (arXiv:2610.05097v1): Statik **Global Bellek** (görüntü başı yalnızca 4 token + 4 çapraz-görüntü token) ile dinamik **Local Bellek** (akıl yürütme sırasında seçilen en fazla 3 görüntüden kırpılan ROI bölgelerinin 32-latent tokena sıkıştırılması) arasında ARPO dallı RL ile anlık geçiş yapar. Qwen2.5-VL-7B üzerinde görsel tokenları **%51,0–76,8** azaltırken MuirBench'te (+8,38 → 65,38) ve MIMIC'te (+14,84 → 68,00) yeni en yüksek skorları elde eder.
- **TierMem** (arXiv:2602.17913): İki katmanlı köken-farkında mimaridir:
  - *Tier-1 (Provenance Index):* Kısa özet + yoğun vektör + Tier-2 sayfa kimliklerine işaret eden köken bağları ($\rho$).
  - *Tier-2 (Immutable Paged Raw Log):* ~1.000 tokenlık değişmez ham kayıt sayfaları.
  - Hafif yönlendirici ($\pi_\theta$) her sorguda **`ANSWER`** (yalnızca Tier-1 özetleriyle yanıtla) veya **`ESCALATE`** ($\rho$ bağlantılı Tier-2 ham sayfalarına in, gerekirse $T_{\max}$ sınırlı çok-adımlı arama yap) kararı verir. Doğrulanmış bulgular deterministik eşleştirme ile Tier-1'e geri yazılır (`SKIP` / `UPDATE` / `ADD`).
  - **Nicel Etki (LoCoMo, GPT-4.1-mini):** Ham-only (0,873 doğruluk, 7.398 token/sorgu, 17,18s) karşısında TierMem **0,851 doğrulukla girdi tokenlarını %54,1 (3.980 token) ve gecikmeyi %60,7 (6,76s) azaltır**. Köken bağlantılarının ($\rho$) varlığı eskalasyon doğruluğunu **%77,5 → %81,7 (+4,2 puan)** artırır. Hata analizinde 431 hatanın **%34,3'ü** erken `ANSWER` kararından, **%55,7'si** ise doğru eskalasyon sonrası alt-akış geri çağırma/çıkarma hatasından kaynaklanır.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut sistemimiz aslında *Pensieve* ve *TierMem* çizgisine çok yakın bir temel üzerine kuruludur:
- **Katmanlı Yapı (Tier-1 ↔ Tier-2):** `vision_analyses` tablosundaki yapısal özetler (`visual_summary`, `tags_json`, `activity_label`, `primary_domain`) bir **Tier-1 Özet İndeksi** görevi görürken; `photos.thumb_path` (yerel `data/.cache/thumbnails/` önbelleği) ve `photos.url` **Tier-2 Ham Görsel Katmanı**dır.
- **MIRIX Benzeri Tip Ayrımı Tohumları:** `vision_analyses.is_noise` + `noise_type` (`receipt_doc`, `slide_board`, `screenshot`, `product_label`, `meme_graphic`) halihazırda kişisel anıları (*Episodic*) belge/fiş/ekran görüntülerinden (*Resource / Knowledge Vault*) ayırabilmektedir (`NOISE_ALBUM_TITLES`).
- **Maliyet/Kota Farkındalığı:** `api_usage_log` tablosu faz ve model bazında istek/öğe/fallback sayılarını takip eder; `config.yaml` üzerinde `vision.model` (`gemini-3.5-flash-lite`), `vision.fallback_model` ve `vision.text_model` (`gemma-4-31b-it`) heterojen bir model havuzu oluşturur. Ayrıca `src/cluster_planner.py` içindeki *Borderline Judge* mekanizması, zaten belirsiz durumlarda üst katmana eskalasyon yapan bir ilk örnektir.

### 3.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **P0 — Hassas Belge / Knowledge Vault Yalıtımı (MIRIX Deseni):** `vision_analyses` içindeki `noise_type IN ('receipt_doc', 'screenshot')` kayıtları için opsiyonel `sensitivity_level` (`normal`, `sensitive_doc`) alanı eklenmeli; kimlik/banka/fatura içeren ekran görüntüleri genel "anı araması" ve "throwback" özetlerinden varsayılan olarak hariç tutulup yalnızca açık belge/fiş sorgularında erişilebilir kılınmalıdır.
- **P1 — TierMem Tarzı `ANSWER` / `ESCALATE` Yönlendiricisi ve Verified Write-Back:** Doğal dil sorgusunda önce Tier-1 (`vision_analyses` + `memory_events`) taranmalı; hafif yönlendirici metin özetlerinin yeterli olduğuna karar verirse (`ANSWER`) sıfır görsel tokenla yanıt dönmeli, ince detay/OCR gerektiğinde (`ESCALATE`) yalnızca seçili 3–6 fotoğrafın `thumb_path` görüntüsü VLM ile incelenmelidir. Yeni çıkarılan OCR/detay bilgileri (`UPDATE`) köken bağı (`media_key`) korunarak SQLite'a geri yazılmalı, aynı fotoğrafın tekrar VLM ile taranması önlenmelidir.
- **P2 — MemPilot Tarzı Maliyet-Farkında Orkestrasyon:** `api_usage_log` verileriyle beslenen basit bir bütçe politikası (`--budget low|balanced|high`) eklenerek, düşük bütçe modunda yalnızca yerel FTS5 + Ollama/TF-IDF + `gemma-4-31b-it`, yüksek bütçe modunda ise çok-adımlı VLM `Curate` eskalasyonu çalıştırılmalıdır.

---

## 4. Uzun Vadeli Kişisel Yaşam Zaman Çizelgeleri ve "Bugün Geçmişte / Throwback" Anı Özetleme

### 4.1 Literatür ve Teknik Bulgular

Tüketici sistemleri (*Apple Photos Memories*, *Google Photos Memories*) ve akademik yaşam günlüğü (lifelogging) literatüründe uzun vadeli anı özetleme **beş aşamalı ortak bir boru hattına** yakınsar:
**Olay Bölütleme → Olay-Özgü Önem/Belirginlik Puanlama → Çeşitlilik & Kapsama Kısıtlı Seçim → Zamansal/Anlatısal Sentez → Duygusal/Hassasiyet Korumaları**.

#### 1. Otobiyografik Hiyerarşi ve Olay Bölütleme
- **Conway'in Hiyerarşik Otobiyografik Bellek Modeli** (Conway & Pleydell-Pearce, 2000; PMC3746456): İnsan otobiyografik belleği üç iç içe katmandan oluşur: *Olay-Özgü Bilgi (tekil anlar)* → *Genelleştirilmiş Olaylar (tekrarlayan olaylar ve çok günlü geziler)* → *Yaşam Dönemleri (extended timelines)*; tümü üstte *Yaşam Öyküsü Şeması* ile bütünleşir.
- **NTCIR Lifelog (LEST / LADT / LifeIR):** Sürekli akışlarda kullanıcı bekleme noktaları (*user-linger-points*) olay bölütlemede en başarılı yaklaşım olmuştur. NTCIR-18 LifeIR'de en iyi sistem (LSAT06) mAP=**0,2652**, P@10=**0,3038**, Recall@10=**0,2617** elde ederek CLIP tabanlı başlangıç modelini (LSAT01: mAP=0,1492, P@10=0,2423) belirgin biçimde aşmıştır.
- **CARE-ET** (2025, PMC13052383): Uzun vadeli yaşam öyküsü yapılandırmasında BiLSTM ile olay çıkarımı, GAT + DBN ile olaylar arası ilişki modellemesi ve 6 olay öğesini önceliklendiren hiyerarşik dikkat kullanarak gereksiz tekrarı azaltıp anlatı sürekliliğini korur.

#### 2. Olay-Özgü Önem, Zamansal Benzersizlik ve İkonik Sahne Puanlama
- **Event-Specific Image Importance** (Wang et al., CVPR 2016; BMVC 2017 CUFED): Bir fotoğrafın özet için önemi tekil estetik veya genel ilginçlikten çok **ait olduğu albümün olay türüne** bağlıdır (23 olay türü, iki aşamalı öğrenme, MAP@t% ve P@t% değerlendirmesi). Örneğin bir düğünde pasta kesimi veya grup portresi kritikken, doğa gezisinde panoramik manzara öne çıkar.
- **7 Günlük Kayan Pencere Benzersizlik Puanı (DCU Lifelog):** Rutin etkinlikler (ör. her gün aynı ofis masası) son 7 günde sık tekrarlandığı için düşük benzersizlik puanı alırken, nadir/tekil olaylar (ör. beklenmedik buluşma, seyahat) yüksek önem puanıyla öne çıkarılır.
- **Apple Photos Memories & Diferansiyel Gizlilikle İkonik Sahneler:** Cihaz içi ML, kalabalık/benzer çekimleri gizleyerek gün/ay/yıl görünümlerinde iyi aydınlatılmış ve gülümseyen yüz içeren fotoğrafları büyütür. Ayrıca iOS 16+ sürümlerinde yerel gürültü + güvenli toplama (differential privacy) ile **1,5 milyon konum × 100 kategori = 4,5 milyon ikonik sahne frekansı** öğrenilerek *Memories* anahtar fotoğraf seçimi güçlendirilmiştir.

#### 3. Çeşitlilik ve Kapsama Kısıtlı Özet Seçimi
- **Ölçek-Uyarlamalı Özetleme** (Sinha, Pirsiavash & Jain, UC Irvine): Tek gün (doğum günü), hafta (seyahat) ve yıl (*Yearbook*) olayları farklı zamansal/uzamsal dağılımlara sahiptir; yıllık özetlerde zaman-eşikli makro bölümleme, gezilerde konum-tabanlı bölümleme gerekir.
- **Estetik + Yakın-Kopya Eleme** (Kim & Lee, APSIPA 2016): Belirginlik + 1/3 kuralı tabanlı estetik puanlama ve SURF öznitelik eşleştirmesiyle yakın-kopyaların düşük estetikli olanını eleme.
- **Diverse Neural Photo Album Summarization** (IPTA 2019): Seçilen her $i$. fotoğraf için $k$ uzunluğundaki zamansal pencerede tekrar cezası uygulanır:
  $$d_i = \max_{j=i-k}^{i-1} \mathrm{CosSim}(y_j, y_i)$$
  Bu ceza terimi ($\lambda \cdot s_{\text{rep}}$) özetin aynı sahnenin art arda gelen benzer karelerine sıkışmasını engeller. NTCIR özetleme değerlendirmesinde resmi F1@10 metriği de **ilgililik (P@10)** ile **çeşitliliği (Cluster Recall@10)** eşit ağırlıklandırır (en iyi organizatör-dışı koşu F1@10=**0,497**).

#### 4. Anlatı Sentezi ve Duygusal / Hassasiyet Korumaları
- **VIST ve RoViST:** *VIST* (81.743 fotoğraf, 20.211 dizi) sıralı görsel hikâyeleştirme için standarttır (Ordered Attention: METEOR %36,8, BLEU-1 %68,4, ROUGE-L %30,2). Ancak *RoViST* (NAACL 2022 Findings), n-gram metriklerinin tekrarlı hikâyeleri ödüllendirdiğini ve geçerli farklı anlatıları cezalandırdığını göstererek anlamsal tutarlılık tabanlı değerlendirmeyi önerir.
- **Hatırlanabilirlik ve Duygu Modelleme (LaMem, ICCV 2015; VAMOS, 2024):** *VAMOS* çalışması, görsel duygusal değerlik (valence) ve uyarılmanın (arousal) hatırlanabilirlik varyansının **%8'inden azını** açıkladığını; hatta **hafif negatif ve yüksek uyarılmış** görüntülerin aşırı pozitif/düşük uyarılmış görüntülerden daha hatırlanabilir olduğunu göstermiştir. Dolayısıyla "negatif duygu = otomatik gizle" gibi kaba bir kural bilimsel olarak yetersizdir; acı verici anıların (kayıp, ayrılık, hastane) bastırılması mutlaka **kullanıcı tanımlı kişi, tarih aralığı ve konum dışlama kurallarıyla** desteklenmelidir.

### 4.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut şemamız ve modüllerimiz, uzun vadeli zaman çizelgesi ve "Bugün Geçmişte" özetleyici için güçlü yapı taşlarına sahiptir:
- **Zamansal ve Coğrafi Omurga:** `photos.taken_at_ms`, `timezone_offset_ms`, `mobility_state` (`home_base`, `day_trip`, `domestic_trip`, `international_trip`), `distance_from_home_km`, `geo_city` ve `geo_country_name` ile Conway'in hiyerarşik bellek katmanları (günlük anlar → çok günlü geziler → yıllık dönemler) doğrudan sorgulanabilir.
- **Kalite ve Tekrar Sinyalleri:** `photos.is_favorite`, `photos.sharpness_score`, `photos.burst_group_id`, `photos.is_burst_rep` (seri çekim temsilcisi), `photos.phash` ve `vision_analyses.embedding_blob` sayesinde hem yakın-kopya temizliği hem de *IPTA 2019* tarzı kosinüs tekrar cezası ($d_i$) doğrudan uygulanabilir.
- **Olay Türü ve Gürültü Filtresi:** `vision_analyses.is_noise = 0`, `primary_domain`, `social_context`, `activity_label` ve `src/event_segmenter.py` içindeki `infer_cluster_archetype()` çıktıları (`travel_destination`, `event`, `people` vb.) *Wang et al.* tarzı olay-özgü önem ağırlıklandırması için hazırdır.
- **Eksikler:** `user_feedback` tablosu şu an yalnızca albüm atama geri bildirimi tutmaktadır; "Bu anıyı/kişiyi/tarihi throwback'lerde gösterme" gibi hassasiyet dışlama (suppression) kuralları ile "Bugün Geçmişte" / Yıllık Özet (`src/timeline_summarizer.py`) modülü henüz yoktur.

### 4.3 Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **P0 — Çok-Sinyalli Anı Belirginlik Puanı ve Çeşitlilik Seçici:** Bir olay veya "Bugün Geçmişte" (±3 gün, önceki yıllar) penceresi için şu bileşik puanlama uygulanmalıdır:
  $$S(p) = w_1 \cdot \mathbb{I}(\text{is\_favorite}) + w_2 \cdot \text{norm}(\text{sharpness\_score}) + w_3 \cdot \text{Rarity}(p) + w_4 \cdot \text{SocialBonus}(p) + w_5 \cdot \text{TripBonus}(p)$$
  Seçim aşamasında `is_burst_rep = 1` ve `is_noise = 0` ön filtresi uygulanmalı, ardından *Maximal Marginal Relevance (MMR)* veya *IPTA 2019* tekrar cezası ($\max \mathrm{CosSim}(y_j, y_i)$) ile görsel çeşitlilik garanti edilmelidir.
- **P1 — Kullanıcı Kontrollü Hassasiyet Korumaları (`memory_exclusions`):** `src/db_schema.py` içine `memory_exclusions` (`exclusion_type`: `person_cluster` | `date_range` | `geo_city` | `media_key`, `value`, `reason`) tablosu ve `config.yaml` altında `memories.excluded_date_ranges` / `memories.excluded_people_aliases` ayarları eklenmelidir.
- **P2 — Etkileşimli Yaşam Zaman Çizelgesi ve Anlatı Sentezi (`timeline_report.html`):** Mevcut `src/preview_report.py` HTML rapor altyapısına benzer şekilde, yıl/ay/gezi bazında öne çıkan kareleri, konum haritası özetini ve `vision.text_model` ile üretilmiş kısa, olgusal (halüsinasyonsuz, yalnızca SQLite metadata + `visual_summary` kaynaklı) bölüm anlatılarını içeren çevrimdışı bir yaşam zaman çizelgesi üreticisi eklenmelidir.

---

## Bütünleşik Mimari Yol Haritası (Özet)

| Öncelik | Bileşen | Etkilenen Dosyalar | Akademik Dayanak |
| :---: | :--- | :--- | :--- |
| **P0** | SQLite FTS5 (`vision_analyses_fts`) + `fts5vocab` | `src/db_schema.py`, `src/database.py` | *vstash* (2026), *camroll-agent* (2026) |
| **P0** | Kalıcı `memory_events` tablosu (3. katman) | `src/db_schema.py`, `src/event_segmenter.py` | *camroll-agent* (2026), Conway (2000) |
| **P0** | Hassas belge yalıtımı & Throwback MMR seçici | `src/db_schema.py`, yeni `src/timeline_summarizer.py` | *MIRIX* (2025), *IPTA 2019*, *Wang et al.* (2016) |
| **P1** | Nöro-sembolik sorgu ayrıştırıcı + Uyarlamalı IDF RRF | Yeni `src/memory_search.py`, `config.yaml` | *PhotoBench* (2026), *vstash* (2026) |
| **P1** | Tier-1/Tier-2 `ANSWER`/`ESCALATE` yönlendiricisi + Write-Back | `src/memory_search.py`, `src/vision_analyzer.py` | *TierMem* (2026), *Pensieve* (2025) |
| **P1** | `memory_exclusions` hassasiyet korumaları | `src/db_schema.py`, `config.yaml` | *VAMOS* (2024), *Apple Photos* |
| **P2** | Fotoğraf-altyazı HyDE + opsiyonel `sqlite-vec` | `src/memory_search.py`, `src/embeddings.py` | *HyDE* (Gao et al., 2023), *SemEval 2026* |
| **P2** | Maliyet-farkında VLM `Curate` orkestrasyonu & HTML Zaman Çizelgesi | `src/memory_search.py`, `src/preview_report.py` | *MemPilot* (2026), *ReMAP* (2026), *VIST/RoViST* |

---

## Kaynaklar ve Referanslar

| # | Başlık / Çalışma | Yıl | Alan | Bağlantı |
| :---: | :--- | :---: | :--- | :--- |
| 1 | **PhotoBench:** Beyond Visual Matching Towards Personalized Intent-Driven Photo Retrieval | 2026 | Çok-Modlu RAG & Niyet Arama | https://arxiv.org/html/2603.01493v2 |
| 2 | **camroll / camroll-agent:** Personal AI Agent for Camera Roll VQA | 2026 | Kişisel Kamera Rulosu VQA | https://arxiv.org/html/2606.05275v1 |
| 3 | **MuRAG:** Multimodal Retrieval-Augmented Generator for Open QA over Images and Text (EMNLP) | 2022 | Çok-Modlu RAG Mimarisi | https://aclanthology.org/2022.emnlp-main.375.pdf |
| 4 | **RealMem:** Benchmarking LLMs in Real-World Memory-Driven Interaction | 2026 | Uzun Vadeli Bellek Kıyaslama | https://arxiv.org/html/2601.06966v1 |
| 5 | **mmRAG:** A Modular Benchmark for RAG over Text, Tables, and Knowledge Graphs | 2025 | Modüler RAG & Yönlendirme | https://arxiv.org/html/2505.11180v1 |
| 6 | **MemexQA / FVTA:** Focal Visual-Text Attention for Memex Question Answering | 2018 | Kişisel Albüm QA | https://arxiv.org/html/1806.01873v2 |
| 7 | **HyDE:** Precise Zero-Shot Dense Retrieval without Relevance Labels (Gao et al., ACL 2023) | 2023 | Semantik Sorgu Genişletme | https://arxiv.org/pdf/2212.10496 |
| 8 | **vstash:** Local-First Hybrid Retrieval with Adaptive Fusion for LLM Agents | 2026 | SQLite FTS5 + sqlite-vec + RRF | https://arxiv.org/html/2604.15484v1 |
| 9 | **SemEval 2026:** Dense-Only vs Hybrid Retrieval and HyDE Asymmetry (Kim et al.) | 2026 | Hibrit BM25 + HyDE | https://aclanthology.org/2026.semeval-1.351.pdf |
| 10 | **UTokyo-HitU at TREC 2025 RAG Track:** HyDE-Enhanced Sparse-Dense Fusion with LLM Reranking | 2025 | Çok-Yöntemli Hibrit RRF | https://trec.nist.gov/pubs/trec34/papers/UTokyo.rag.pdf |
| 11 | **Hybrid Full-Text Search and Vector Search with SQLite** (Alex Garcia) | 2024 | SQLite CTE RRF Uygulaması | https://alexgarcia.xyz/blog/2024/sqlite-vec-hybrid-search/index.html |
| 12 | **MemPilot:** Orchestrating On-Demand Multimodal Memory Curation for LLM Agents | 2026 | Ajan Tabanlı Bellek Kürasyonu | https://arxiv.org/html/2610.06830 |
| 13 | **Pensieve / Memory-QA:** Answering Recall Questions Based on Multimodal Memories | 2025 | Yazma-Zamanı Bellek Zenginleştirme | https://arxiv.org/html/2509.18436v2 |
| 14 | **MIRIX:** Multi-Agent Memory System for LLM-Based Agents | 2025 | Tipli Çok-Ajanlı Bellek | https://arxiv.org/pdf/2507.07957 |
| 15 | **MIRIX-2.0:** Multi-Agent Memory System (Provenance Hypergraph) | 2026 | Köken Hipergraflı Bellek | https://arxiv.org/abs/2611.12068 |
| 16 | **ReMAP:** Reasoning-Time Visual Memory Curation (Global + Local Latent Memory) | 2026 | Akıl Yürütme-Zamanı Bellek | https://arxiv.org/html/2610.05097v1 |
| 17 | **TierMem:** From Lossy to Verified: A Provenance-Aware Tiered Memory for Agents | 2026 | Katmanlı Kanıt Geri Çağırma | https://arxiv.org/pdf/2602.17913 |
| 18 | **Event-Specific Image Importance** (Wang et al., CVPR 2016) | 2016 | Olay-Özgü Önem Puanlama | https://openaccess.thecvf.com/content_cvpr_2016/papers/Wang_Event-Specific_Image_Importance_CVPR_2016_paper.pdf |
| 19 | **Diverse Neural Photo Album Summarization** (IPTA 2019) | 2019 | Çeşitlilik & Tekrar Cezası | https://web.cs.hacettepe.edu.tr/~erkut/publications/neural_summarization_ipta2019.pdf |
| 20 | **Personal Photo Album Summarization** (Sinha, Pirsiavash & Jain) | 2011 | Ölçek-Uyarlamalı Özetleme | https://web.cs.ucdavis.edu/~hpirsiav/papers/other/Personal%20photo%20album%20summarization.pdf |
| 21 | **Adaptive Visual Summary of LifeLog Photos** (DCU) | 2008 | Zamansal Benzersizlik Puanı | https://doras.dcu.ie/16131/1/Adaptive_Visual_Summary_of_LifeLog_Photos_for_Personal_Information_Management.pdf |
| 22 | **LifeIR at NTCIR-18 Lifelog-6 Task** | 2025 | Lifelog Geri Çağırma & Özetleme | https://arxiv.org/pdf/2505.20987 |
| 23 | **Learning Iconic Scenes with Differential Privacy** (Apple Machine Learning Research) | 2023 | Tüketici Anı Seçimi & Gizlilik | https://machinelearning.apple.com/research/scenes-differential-privacy |
| 24 | **VIST: Visual Storytelling Dataset** & **RoViST** (NAACL 2022 Findings) | 2016/2022 | Sıralı Görsel Hikâyeleştirme | https://aclanthology.org/2022.findings-naacl.206.pdf |
| 25 | **LaMem** (Khosla et al., ICCV 2015) & **VAMOS:** Predicting Image Memorability from Evoked Feelings | 2015/2024 | Hatırlanabilirlik & Duygu | https://link.springer.com/article/10.3758/s13428-024-02510-4 |
| 26 | **CARE-ET:** AI-Enhanced Automatic Life Story Structuring for Reminiscence | 2025 | Uzun Vadeli Yaşam Zaman Çizelgesi | https://pmc.ncbi.nlm.nih.gov/articles/PMC13052383 |
