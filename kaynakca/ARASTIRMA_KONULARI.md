# Proje İle İlgili Araştırma Konuları Haritası

Bu belge, **Google Photos AI Organizer** projesinin mevcut mimarisini derinleştirmek, doğruluğunu artırmak, maliyetini düşürmek ve gelecekteki sürümlerine yön vermek için araştırılabilecek **tüm teknik ve akademik konuları** sistematik olarak listeler.

Her konu başlığı için ilgili kod modülleri (`src/`) ve somut araştırma soruları belirtilmiştir.

---

## 1. Çok Modlu Görsel Anlama (VLM) ve Maliyet / Kota Optimizasyonu
*İlgili modüller:* `src/vision_analyzer.py`, `src/contact_sheet.py`, `src/models.py`

1. **Contact-Sheet Izgara Yoğunluğu ve Çözünürlük Dengesi:** 3×3 (9 kare) vs. 2×2 (4 kare) vs. 4×4 (16 kare) ızgaralarda VLM nesne/mekân tanıma doğruluğu, hücre karışması (cross-cell hallucination) ve token/istek maliyeti karşılaştırması.
2. **Çoklu Model Yönlendirme (Model Cascading / Routing):** Hızlı ve ucuz modeller (`gemini-3.5-flash-lite`) ile açık ağırlıklı multimodal modeller (`gemma-4-31b-it`) arasında güven skoru ve kota bazlı dinamik geçiş stratejileri.
3. **Yapılandırılmış Çıktı (Structured Output) Güvenilirliği:** `response_schema` destekleyen ve desteklemeyen modellerde JSON şema uyumu, prompt mühendisliği ve deterministik alan sınıflandırması (`primary_domain`, `social_context`, `activity_label`).
4. **Çok Dilli Taksonomi ve Kültürel Bağlam:** Türkçe (`tr`) ve İngilizce (`en`) albüm adlandırmada kültürel etkinlikler, yerel mekân adları ve doğal başlık kalitesi (LLM-as-a-Judge değerlendirmesi).
5. **Yerel VLM Alternatifleri (Tam Çevrimdışı Çalışma):** Ollama / llama.cpp üzerinde nicemlenmiş (quantized) yerel VLM'ler (Gemma 4, Qwen2.5-VL, PaliGemma vb.) ile 8–16 GB RAM / tüketici GPU makinelerinde kalite-hız kıyaslaması.
6. **Video Anahtar Kare (Keyframe) Özetleme:** Videoları tamamen atlamak yerine (`skip_videos: true`) en temsili 1–3 karesini çıkarıp görsel analiz hattına düşük maliyetle dahil etme yöntemleri.

---

## 2. Vektör Temsilleri (Embeddings), Anizotropi ve Benzerlik Metrikleri
*İlgili modüller:* `src/embeddings.py`, `src/cluster_planner.py`

7. **Anizotropi Giderme Yöntemleri (ABTT vs. Whitening / ZCA):** Yüksek boyutlu metin embedding'lerinde `abtt_top_components` ($D=1, 2, 3$) seçiminin ve kovaryans beyazlatmanın (BERT-whitening / ZCA) kümeleme ARI/NMI skorlarına etkisi.
8. **Hubness Azaltma (CSLS ve Karşılıklı En Yakın Komşular):** Farklı kütüphane boyutlarında (200 vs. 5.000 vs. 50.000 fotoğraf) `CSLS` komşu sayısı ($k$) ve eşik kalibrasyonu; reciprocal k-NN ile karşılaştırma.
9. **Matryoshka Representation Learning (MRL) ve Boyut Sıkıştırma:** `gemini-embedding-001` ve `bge-m3` modellerinde 256 / 512 / 768 / 1536 / 3072 boyutlarının doğruluk, SQLite boyutu ve RAM tüketimi üzerindeki etkisi.
10. **Doğrudan Görsel + Metin Hibrit Embedding'ler:** VLM metin özeti üzerinden alınan metin embedding'i ile doğrudan pikselden üretilen çok modlu görsel embedding'lerin (SigLIP 2, OpenCLIP, Gemini Multimodal Embedding) birleştirilmesi (late fusion).
11. **Sıfır Kotalı Yerel Embedding Sağlayıcıları:** `local_tfidf` (BM25 / karakter n-gram / SVD-LSA) ve yerel `ollama` (`bge-m3`, `nomic-embed-text`, `mxbai-embed-large`) modellerinin Türkçe/İngilizce fotoğraf açıklamalarındaki başarımı.
12. **Albüm Centroid vs. Çoklu Prototip (Sub-Centroid / Medoid) Temsili:** Geniş kapsamlı mevcut albümleri (ör. "Doğa ve Yürüyüş") tek bir ortalama vektör (centroid) yerine $k$-medoid veya alt-prototiplerle temsil etmenin eşleştirme doğruluğuna etkisi.

---

## 3. Çok Görünümlü (Multi-View) Kümeleme, Olay Segmentasyonu ve Graf Algoritmaları
*İlgili modüller:* `src/clustering.py`, `src/event_segmenter.py`, `src/cluster_planner.py`

13. **Olay ve Gezi Segmentasyonu (PhotoTOC ve Ötesi):** Zaman boşlukları (log-gap) ve coğrafi sıçramalarla (2 km / 50 km) anı (`MOM_*`) ve gezi (`TRIP_*`) sınırlarının adaptif tespiti; çok günlük festivaller ve uzun yolculuklar için eşik optimizasyonu.
14. **Çok Görünümlü Benzerlik Grafı Ağırlıklandırması:** Semantik benzerlik + zaman yakınlığı + GPS/gezi ortaklığı + kişi ortaklığı bileşenlerinin statik ağırlıklar yerine veriye uyarlanabilir (self-tuning) veya öğrenilmiş ağırlıklarla birleştirilmesi.
15. **Kümeleme Algoritmaları Karşılaştırması:** `Agglomerative`, `HDBSCAN`, `FINCH`, `Leiden / Louvain` (graf topluluk tespiti) ve `Spectral Clustering` yöntemlerinin farklı fotoğraf kütüphanesi profillerinde (gezi ağırlıklı, aile ağırlıklı, karma) kıyaslanması.
16. **Yarı-Denetimli Kısıtlı Kümeleme (Must-Link & Cannot-Link):** Uzak şehirler arası `cannot-link` kurallarının ötesinde, kullanıcı geri bildirimlerinden türetilen `must-link` ve `cannot-link` kısıtlarının kümeleme algoritmasına (COP-KMeans, Constrained Agglomerative, Graf Kesimi) entegrasyonu.
17. **Cohesion Guard ve Aykırı Değer (Outlier) Tespiti:** Dağınık kümeleri ayırmak ve ilgisiz tekil fotoğrafları `unassigned_review` havuzuna yönlendirmek için iç tutarlılık (cohesion), Silhouette ve k-NN yoğunluk metrikleri.
18. **Artımlı (Incremental / Online) Kümeleme:** Kütüphaneye her hafta yeni 100–500 fotoğraf eklendiğinde tüm kütüphaneyi baştan kümelemek yerine mevcut albümleri ve taslak kümeleri kararlı biçimde güncelleme.
19. **Medoid ve Çeşitlilik Örneklemesiyle Küme İsimlendirme:** Büyük bir kümeden LLM'e gönderilecek temsilci kareleri seçerken salt rastgele seçim yerine medoid + Farthest Point Sampling (MMR / MaxMin diversity) yöntemlerinin başlık kalitesine etkisi.

---

## 4. Yerel Ön Filtreleme, Görüntü Kalitesi ve Seri Çekim (Burst) Seçimi
*İlgili modüller:* `src/contact_sheet.py`, `src/metadata_utils.py`, `src/auth_and_scraper.py`

20. **Algısal Özet (Perceptual Hashing) Karşılaştırması:** Seri çekim (burst) ve yakın-kopya (near-duplicate) tespitinde `dHash` vs. `pHash` vs. `wHash` vs. `SSIM` hız/doğruluk analizi; kırpma ve ışık değişimlerine dayanıklılık.
21. **Bulanıklık ve Odak Kalitesi Ölçümü:** `Laplacian` varyansı, `Tenengrad` gradyanı, FFT yüksek frekans enerjisi ve referanssız görüntü kalitesi (BRISQUE / NIQE) metriklerinin düşük çözünürlüklü (`512×512`) thumbnail'lerdeki güvenilirliği.
22. **Estetik Skorlama ve En İyi Burst Karesi Seçimi:** Seri çekim grubunda en keskin kare yerine göz açık/kapalı, gülümseme, kadraj ve estetik skor (NIMA, LAION-Aesthetics, CLIP-IQA) bazlı temsilci seçimi.
23. **Ekran Görüntüsü, Belge, Fiş ve Meme Tespiti:** Ekran oranı + UI düzlük ölçümü (`compute_ui_flatness_ratio`) ve dosya adı sezgilerinin yanında, milisaniyeler içinde çalışan hafif yerel sınıflandırıcılar (ör. MobileNetV3 / küçük ONNX modeli / renk histogramı + kenar yoğunluğu).
24. **Metin Yoğunluğu ve Hafif OCR Ön Sınıflandırması:** Fiş, fatura, ders notu, tahta ve slayt karelerini görsel API çağırmadan ayırmak için kenar/metin bölgesi tespiti (EAST / PaddleOCR / Tesseract lite).

---

## 5. Coğrafi Zekâ (Geo-Intelligence) ve Hareketlilik Modellemesi
*İlgili modüller:* `src/geo_intelligence.py`, `src/database.py`

25. **Ev Üssü (Home Base) ve Çoklu Yaşam Alanı Tespiti:** Yıl içinde taşınan, memleket–üniversite veya iş–ev arasında gidip gelen kullanıcılar için tek ev üssü yerine çoklu ev üssü (multi-home) tespiti.
26. **Durak Noktası (Stay-Point) ve İlgi Noktası (POI) Zenginleştirmesi:** GeoNames şehir düzeyinin ötesinde, OpenStreetMap / Overpass / yerel POI indeksleri ile müze, millî park, üniversite kampüsü, stadyum gibi semantik mekân etiketleri çıkarma.
27. **Zaman-Mekân Parantezleme (Spatiotemporal Interpolation):** GPS verisi eksik olan fotoğraflara (ör. WhatsApp'tan gelen veya DSLR'dan aktarılan kareler) komşu karelerden ve gezi aralıklarından yüksek güvenle konum atama sınırları.
28. **Uzamsal İndeksleme ve Koordinat Standartları:** `SciPy cKDTree` vs. Uber `H3` hekzagonal indeksleme; Google Fotoğraflar E7 mikro-derece normalizasyonu, saat dilimi (`timezone_offset_ms`) düzeltmeleri ve uluslararası tarih çizgisi kenar durumları.

---

## 6. Kişi, Yüz ve Sosyal Bağlam Modellemesi (Gizlilik Odaklı)
*İlgili modüller:* `src/auth_and_scraper.py`, `src/cluster_planner.py`, `src/safety.py`

29. **Ortak Görünüm (Co-Occurrence) Grafı ile Sosyal Çevre Tespiti:** Anonim kişi kimliklerinden (`PERSON_01`, `PERSON_02`...) yola çıkarak çekirdek aile, yakın arkadaş grubu, okul/iş çevresi gibi sosyal toplulukları otomatik keşfetme.
30. **Gizlilik Koruyucu Promptlama ve PII Kalkanı:** Kişi adlarını, plaka/kimlik/adres bilgilerini harici LLM API'lerine sızdırmadan (`send_person_names_to_llm: false`) yüksek kaliteli albüm önerisi üretme ve otomatik PII redaksiyon testleri.
31. **Evcil Hayvan ve Kişi Albüm Arketipleri:** Evcil hayvan (`PET_XX`) ve kişi odaklı albümlerin gezi/etkinlik albümleriyle çakışma öncelikleri (ör. "İzmir Tatili" vs. "Kedi Albümü").

---

## 7. İnsan-Döngüde (Human-in-the-Loop) Öğrenme ve Aktif Geri Bildirim
*İlgili modüller:* `src/database.py` (`user_feedback`), `src/cluster_planner.py`, `src/preview_report.py`

32. **Geri Bildirimden Centroid ve Eşik Uyarlaması:** Kullanıcının Web Kontrol Paneli'nde bir fotoğrafı farklı albüme taşıması veya reddetmesi (`user_feedback`) sonrası ilgili albüm centroid'ini Rocchio / pozitif-negatif güncelleme ile kaydırma.
33. **Aktif Öğrenme (Active Learning) ile Minimal İnceleme:** `unassigned_review` havuzunda kullanıcıya 200 kare göstermek yerine, küme sınırındaki en bilgilendirici 5–10 kareyi sorup tüm grubun kararını otomatik netleştirme.
34. **Kişiselleştirilmiş Albüm Adlandırma Stili:** Kullanıcının mevcut albüm başlıklarından ve manuel yeniden adlandırmalarından (few-shot) stil (kısa/uzun, emoji kullanımı, büyük/küçük harf, dil tonu) öğrenme.

---

## 8. Google Fotoğraflar Protokolü, Tarayıcı Otomasyonu ve Güvenilirlik
*İlgili modüller:* `src/gphotos_rpc.py`, `src/auth_and_scraper.py`, `src/executor.py`, `src/safety.py`

35. **`batchexecute` RPC Yapısı ve Şema Dayanıklılığı:** Google Fotoğraflar web istemcisinin kullandığı RPC yanıtlarının (`lcxiM`, `Z5xsfc`, `snAcKc`, `EWgK9e`, `EzkLib`, `OXvT9d`, `E1Cajb`) alan değişimlerine karşı dayanıklı ayrıştırıcı (defensive parser) tasarımı.
36. **Tarayıcı Otomasyonu ve Oturum Sürekliliği:** Patchright kalıcı profil ve CDP bağlantısında oturum yenileme, `SNlM0e` / `FdrFJe` token süresi dolduğunda otomatik toparlanma.
37. **Hız Sınırlama, Jitter ve Hata İzolasyonu:** Büyük yazma partilerinde (250+ öğe) adaptif bekleme (exponential backoff + jitter), `apply_with_bisection` ikili arama ile bozuk öğe ayıklama ve tam idempotent checkpoint kurtarma.
38. **Delta Senkronizasyon ve 20.000 Öğe Albüm Sınırı:** Büyük hesaplarda gereksiz ağ çağrılarını azaltan artımlı senkronizasyon stratejileri ve albüm kapasite sınırına yaklaşıldığında otomatik bölümleme.

---

## 9. Sistem Mimarisi, Veritabanı Performansı ve Web Kontrol Paneli (UX)
*İlgili modüller:* `src/database.py`, `src/db_schema.py`, `src/preview_report.py`, `src/job_runner.py`, `src/templates/*`

39. **Büyük Kütüphane Ölçekleme (10.000 – 200.000+ Fotoğraf):** Tam $N \times N$ benzerlik matrisi yerine seyrek k-NN grafı, `sqlite-vec` / `FAISS` / `HNSW` ile yaklaşık en yakın komşu araması ve düşük RAM ayak izi.
40. **SQLite WAL Performansı ve Yedekleme Stratejileri:** Yoğun toplu eklemelerde (bulk upsert) indeks tasarımı, `PRAGMA` ayarları, çevrimiçi yedekleme (`sqlite3.Connection.backup`) ve şema göç güvenliği.
41. **Fotoğraf-Öncelikli Arayüz ve Yüksek Hızlı Triyaj UX:** 1.000+ kartlık önizlemelerde sanal kaydırma (virtual scrolling), klavye kısayolları, toplu seçim (`Shift+Tık`), geri alma/yineleme (undo/redo) ve canlı iş ilerleme (SSE / polling) akışı.
42. **Disk Önbelleği ve Thumbnail Yaşam Döngüsü:** `=w512-h512-no` vs. WebP sıkıştırma, LRU önbellek temizliği ve tamamlanmış görsellerin otomatik budanması.

---

## 10. Değerlendirme (Benchmarking), Metrikler ve Güvenlik / Gizlilik
*İlgili modüller:* `tests/test_phase6_benchmark_and_hygiene.py`, `src/safety.py`

43. **Fotoğraf Albümleme Kıyaslama (Benchmark) Veri Setleri:** Sentetik ve anonimleştirilmiş gerçek kişisel fotoğraf koleksiyonları üzerinde tekrarlanabilir değerlendirme paketi (ARI, NMI, V-Measure, Fowlkes-Mallows, Albüm Saflığı / Purity, Kapsama Oranı).
44. **LLM-as-a-Judge ile Albüm Kalite Değerlendirmesi:** Üretilen albüm başlıklarının ve üye tutarlılığının otomatik hakem modellerle kör (blind) puanlanması ve insan değerlendirmesiyle korelasyonu.
45. **Deterministik Güvenlik ve Halüsinasyon Kalkanı:** Tarih/dönem yasağı (`validate_thematic_album_title`), dondurulmuş albüm koruması, salt-okunur/yazma RPC allowlist doğrulaması ve uç durum (adversarial) testleri.
46. **Açık Kaynak Paketleme, Çapraz Platform ve CI/CD Hijyeni:** Windows (PowerShell/CMD, CP1254/UTF-8 kodlama), macOS ve Linux uyumluluğu; sıfır canlı API bağımlılığıyla deterministik çevrimdışı test mimarisi.

---

## 11. Kişisel Çok Modlu Bellek ve Doğal Dil Arama (Personal Multimodal Memory & RAG)
*İlgili modüller:* `src/db_schema.py`, `src/embeddings.py`, `src/cluster_planner.py`, `src/event_segmenter.py` · *Rapor:* [11-kisisel-cok-modlu-bellek-ve-dogal-dil-arama.md](makaleler/11-kisisel-cok-modlu-bellek-ve-dogal-dil-arama.md)

47. **Kişisel Fotoğraf Arşivleri Üzerinde Çok Modlu RAG ve Doğal Dil ile Anı Arama:** *PhotoBench*, *ReaLMem*, *camroll* ve *MuRAG* mimarileriyle SQLite + FTS5 + vektör indeksinde çok katmanlı bellek sorgulama.
48. **Niyet Odaklı Kişisel Fotoğraf Getirimi ve Semantik Sorgu Genişletme:** Modalite boşluğunu aşmak için nöro-sembolik zaman/mekân/kişi filtre ayrıştırma, *HyDE* ve adaptif IDF-RRF hibrit arama (*vstash*).
49. **Ajan Tabanlı İsteğe Bağlı Bellek Kürasyonu:** *MemPilot*, *Pensieve*, *MIRIX-2.0*, *ReMAP* ve *TierMem* ile kademeli (`ANSWER`/`ESCALATE`) görsel bellek erişimi ve token/gecikme optimizasyonu.
50. **Uzun Dönemli Kişisel Yaşam Çizelgesi ve "Bugün Geçmişte" Anı Özetleme:** Conway otobiyografik hiyerarşisi, olay önemi, çeşitlilik/tekrar cezaları ve kullanıcı kontrollü `memory_exclusions`.

---

## 12. Akıllı Tekrar / Benzerlik Temizliği ve Albüm Kürasyonu
*İlgili modüller:* `src/contact_sheet.py`, `src/cluster_planner.py`, `src/event_segmenter.py`, `src/safety.py` · *Rapor:* [12-akilli-tekrar-temizligi-ve-album-kurasyonu.md](makaleler/12-akilli-tekrar-temizligi-ve-album-kurasyonu.md)

51. **Tam ve Yakın-Kopya Fotoğraf Tespiti, En İyi Kare Seçimi ve Depolama Tasarruf Önerileri:** *Photo Triage* (SIGGRAPH 2016) ve *BI-SQA* (2025) yaklaşımlarıyla yıkıcı-olmayan (salt-rapor/öneri) tekrar yönetimi.
52. **Albüm Kapak Fotoğrafı ve Öne Çıkan Kare Otomatik Seçimi:** Alt-modüler özetleme, Fast Greedy MAP-DPP, olay-özgü önem (ML-CUFED/PEC) ve *ECCV 2026* albüm öne çıkanları.
53. **Kırpılmış, Yeniden Boyutlandırılmış veya WhatsApp Kopyalarının Orijinallerle Eşleştirilmesi:** Meta AI *SSCD* (*ISC21/DISC21*) ile zaman penceresinden bağımsız, EXIF'siz ve sıkıştırılmış kopya eşleştirme.
54. **Anlamsal Hikâye Akışı ile Albüm İçi Kronolojik ve Görsel Sıralama:** *VIST*, yapısal SVM ve Shot-Scale / CIELAB renk ritmi tabanlı albüm dizilimi.

---

## 13. Ajan Protokolleri (MCP) ve Ekosistem Entegrasyonları
*İlgili modüller:* `src/gphotos_rpc.py`, `src/executor.py`, `main.py` · *Rapor:* [13-ajan-protokolleri-mcp-ve-ekosistem-entegrasyonlari.md](dokumanlar/13-ajan-protokolleri-mcp-ve-ekosistem-entegrasyonlari.md)

55. **Projeyi Yerel Bir MCP (Model Context Protocol) Sunucusu Olarak Sunma:** `FastMCP`, `stdio` / Streamable HTTP, `ToolAnnotations`, Elicitation ve iki aşamalı `plan_digest` onay kapısı.
56. **Google Takeout Arşivleri (JSON Yan-Dosyaları) ile Çevrimdışı Tam Kütüphane İçe Aktarma:** `.supplemental-metadata.json` 51-karakter kesme, asimetrik `(N)` numaralandırma ve `immich-go` desenleri.
57. **Immich, PhotoPrism ve Yerel NAS/Disk Klasörleri İçin Çoklu Hedef Adaptör Mimarisi:** `PhotoReadBackend` / `PhotoWriteBackend` protokolleri, Immich v3 API ve XMP yan-dosya uyumu.
58. **Google Photos Picker API ve Mart 2025 Sonrası Library API Değişiklikleriyle Hibrit Çalışma:** Picker oturum akışı (2.000 öğe / 60 dk `baseUrl`) ve `appendonly` tamamlayıcı kullanım senaryoları.

---

## 14. Medya Türleri, Metadata Kurtarma ve Görsel Zenginleştirme
*İlgili modüller:* `src/metadata_utils.py`, `src/db_schema.py`, `src/auth_and_scraper.py` · *Rapor:* [14-medya-turleri-metadata-kurtarma-ve-gorsel-zenginlestirme.md](notlar/14-medya-turleri-metadata-kurtarma-ve-gorsel-zenginlestirme.md)

59. **Live Photo / Motion Photo Tespiti, Eşleştirme ve Albümleme Politikaları:** Android Motion Photo 1.0, Apple `ContentIdentifier` (HEIC+MOV), Samsung SEF ve `skip_videos` koruması.
60. **RAW + JPEG Çiftlerinin Tekil Temsilci Altında Birleştirilmesi:** Kök ad + zaman yakınlığı + `EWgK9e` `size_bytes` ile ikiz eşleme ve VLM maliyetinde %50 tasarruf.
61. **EXIF/IPTC/XMP Metaverisi Eksik Eski Tarama ve Sosyal Medya Fotoğraflarında Tarih Tahmini:** *DEW*, *Blind Dates*, *WACV 2026* yüz yaşı kümeleme ve `date_confidence` katmanı.
62. **Doğal Dil Albüm Açıklaması ve Otomatik Alt Etiket Üretimi:** W3C WCAG 2.2 SC 1.1.1 & IPTC 2025.1 uyumlu `alt_text`, FTS5 arama ve 5–8 kareden albüm anlatı özeti.

---

## 15. İleri Düzey Gizlilik, Yerel Çıkarım ve Yaşam Evreleri
*İlgili modüller:* `src/safety.py`, `src/config.py`, `src/db_schema.py`, `src/vision_analyzer.py` · *Rapor:* [15-ileri-gizlilik-yerel-cikarim-ve-yasam-evreleri.md](notlar/15-ileri-gizlilik-yerel-cikarim-ve-yasam-evreleri.md)

63. **Tamamen Cihaz İçi Çıkarım İçin Model Nicemleme ve NPU Hızlandırma:** AWQ vs GGUF (`Q4_K_M` + `mmproj` F16), 4–16 GB RAM dizüstü kademeleri ve ONNX Runtime DirectML/OpenVINO/CoreML/QNN.
64. **Hassas Fotoğraf Tespiti ve Otomatik Karantina Kalkanı (`sensitive_excluded`):** Buluta thumbnail göndermeden önce NudeNet/*UnsafeBench* + RapidOCR/ICAO MRZ/TCKN/Luhn/tıbbi belge yerel filtresi.
65. **Aile Paylaşımı (Partner Sharing) ve Ortak Albüm Çakışma/Senkronizasyon Çözümlemesi:** `is_owned=false` sanal görünüm vs Auto-Save, `laUYf` koruması ve çok-katkıcı tekilleştirme.
66. **Kullanıcı Alışkanlıklarına Göre Kişisel Yaşam Evreleri Modellemesi:** *ReaLMem / ChronoProfiler*, *NTCIR-Lifelog* ve PELT/BOCPD kırılma noktası algoritmalarıyla tam yerel profilleme.

---

## 16. Bulut ve Açık Ağırlıklı VLM / LLM / Embedding Model Ekosistemi
*İlgili modüller:* `config.yaml`, `src/vision_analyzer.py`, `src/embeddings.py` · *Rapor:* [16-bulut-ve-acik-agirlikli-ai-modelleri-karsilastirmasi.md](dokumanlar/16-bulut-ve-acik-agirlikli-ai-modelleri-karsilastirmasi.md)

67. **Fotoğraf Etiketleme ve Contact-Sheet Anlama İçin VLM Seçim Matrisi:** Gemini Flash-Lite, Gemma 4 (`E4B`/`26B-A4B`/`31B`), GPT-4.1/4o-mini, Claude Haiku 4.5, Qwen3-VL ve Llama 4 Scout kıyaslaması.
68. **Yüksek RPD Sınırda Hakemlik ve Albüm Adlandırma İçin Metin Modelleri:** Gemma 4 31B (~14.400 RPD), Qwen3 (Groq), Mistral Small 3.1/3.2 ve DeepSeek V3 TR/EN değerlendirmesi.
69. **Çok Dilli (TR/EN) Fotoğraf Getirimi İçin Çok Modlu vs. Metin Gömme Modelleri:** `gemini-embedding-001/2`, `text-embedding-3`, Cohere Embed v4, `bge-m3`, `SigLIP 2`, `OpenCLIP` ve `Jina CLIP v2`.
70. **Uzmanlaşmış Hafif Görsel ve Yardımcı ONNX Modelleri:** `NIMA`, `CLIP-IQA`, `SSCD`, `NudeNet v3`, `RapidOCR PP-OCRv4/v5/v6` ve `MobileNetV3`.

---

## 17. API Kotaları, Fiyatlandırma, Token Limitleri ve Ücretsiz/Ücretli Plan Ekonomisi
*İlgili modüller:* `config.yaml`, `src/maintenance.py`, `src/vision_analyzer.py` · *Rapor:* [17-api-kotalari-fiyatlandirma-token-ve-maliyet-ekonomisi.md](dokumanlar/17-api-kotalari-fiyatlandirma-token-ve-maliyet-ekonomisi.md)

71. **Sağlayıcılar Arası Ücretsiz vs. Ücretli Plan Hız/Günlük Kota Mimarisi (RPM/TPM/RPD):** Google AI Studio, OpenRouter, Groq, Mistral, Together, Fireworks ve Hugging Face Inference.
72. **VLM'lerde Görsel Tokenizasyon ve Çözünürlük Maliyet Formülleri:** Gemini 280/560/1120/2240, Gemma 4 değişken bütçe, OpenAI tile/patch, Claude `(W*H)/750` ve Qwen2.5/3-VL dinamik yamaları.
73. **Büyük Kütüphaneler İçin %50 İndirimli Asenkron Batch API vs. Gerçek Zamanlı Pipeline:** Gemini Batch API ve çıktı token hakimiyetini düşürme.
74. **Tekrarlayan Sistem Yönergeleri ve Albüm Katalogları İçin Prompt/Context Caching:** Gemini Implicit/Explicit Caching (≥2.048/4.096 token statik önek).
75. **1.000 / 10.000 / 50.000 / 100.000 Fotoğraflık Kütüphaneler İçin TCO Modellemesi:** Çok günlü ücretsiz katman, ücretli hızlı/batch katman ve yerel elektrik maliyeti karşılaştırması.

---

## 18. AI Geliştirici Araçları, SDK'lar, Yönlendirme ve Yapısal Çıktı Çerçeveleri
*İlgili modüller:* `requirements.txt`, `src/vision_analyzer.py`, `src/database.py`, `src/models.py` · *Rapor:* [18-ai-gelistirici-araclari-sdk-ve-yapisal-cikti.md](dokumanlar/18-ai-gelistirici-araclari-sdk-ve-yapisal-cikti.md)

76. **Sağlayıcıdan Bağımsız LLM/VLM Geçidi ve Yönlendirme Araçları:** `google-genai`, `openai` SDK uyumlu uç noktalar, `litellm` import maliyeti, `instructor`, `outlines` ve `pydantic-ai`.
77. **Katılımsız Toplu İşler İçin Çoklu Sağlayıcı Yük Devretme, Devre Kesici ve Kota Zamanlayıcıları:** Token Bucket + Circuit Breaker + Tenacity jitter 3 katmanlı savunma.
78. **Kısıtlı Kod Çözme (Constrained Decoding) ve Dilbilgisi Güdümlü JSON Motorları:** `XGrammar`, `llguidance`, `llama.cpp` GBNF ve Gemini `response_json_schema`.
79. **Yerel AI Gözlemlenebilirliği, Token Muhasebesi ve Maliyet/Gecikme Telemetrisi:** OpenTelemetry GenAI `gen_ai.*`, `api_usage_log` genişletmeleri ve `cached_content_token_count` çift-sayım koruması.

---

## 19. Yerel Model Çalıştırma Motorları ve Çıkarım Optimizasyonu
*İlgili modüller:* `src/embeddings.py`, `config.yaml`, `src/vision_analyzer.py` · *Rapor:* [19-yerel-model-calistirma-motorlari-ve-optimizasyon.md](dokumanlar/19-yerel-model-calistirma-motorlari-ve-optimizasyon.md)

80. **Tüketici Donanımı İçin Yerel Çıkarım Motoru Karşılaştırması:** `Ollama`, `llama.cpp` (`llama-server`), `LM Studio`, `mlx-vlm`, `OpenVINO GenAI`, `vLLM`, `SGLang` ve `ONNX Runtime`.
81. **Çok Modlu VLM'lerde Ağırlık, KV-Cache ve `mmproj` Kuantizasyon Dengesi:** `GGUF Q4_K_M`/`Q5_K_M`, `q8_0` KV-cache ve `mmproj` F16/Q8_0 hassasiyet koruması.
82. **Tüketici Cihazlarında Donanım Hızlandırma Arka Uçları:** `CUDA`, `Vulkan`, `ROCm`, `Metal/MLX`, `DirectML`, `OpenVINO`, `QNN NPU` ve `AVX2/AVX-512`.
83. **Bellek Ayak İzi Optimizasyonu:** Fazlar arası dinamik model boşaltma (`keep_alive: 0`), `num_ctx` ayarı, Flash Attention, Speculative Decoding ve `mmap`.

---

## 20. Donanım Gereksinimleri, Termal Kısıtlar ve Çalışma Süresi Benchmarkları
*İlgili modüller:* `config.yaml`, `src/auth_and_scraper.py`, `src/clustering.py` · *Rapor:* [20-donanim-gereksinimleri-termal-ve-calisma-suresi-benchmark.md](benchmarklar/20-donanim-gereksinimleri-termal-ve-calisma-suresi-benchmark.md)

84. **Minimum, Önerilen ve Optimal Donanım Kademeleri:** 4–8 GB CPU, 16 GB iGPU/NPU, 8–16 GB VRAM dGPU ve Apple Silicon 16–32 GB+ Unified Memory kapasite sınırları.
85. **Kütüphane Boyutuna Göre Uçtan Uca Çalışma Süresi ve Verim Modellemesi:** 200 / 2.000 / 10.000 / 50.000 / 200.000 fotoğraf için faz bazlı süre tabloları.
86. **Darboğaz Profilleme:** Ağ/RPC gecikmesi vs. thumbnail I/O vs. VLM TTFT vs. `clustering.py` $13N^2$ bellek duvarı.
87. **Termal Kısma, Pil/Güç Tüketimi ve Hibrit Split-Pipeline Mimarileri:** PL1/PL2 `Tau` penceresi, AC güç zorunluluğu, görev-döngüsü soğutma ve bulut+yerel bölünmüş hatlar.
