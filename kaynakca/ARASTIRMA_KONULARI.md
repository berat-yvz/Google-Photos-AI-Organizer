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

---

## 21. Bilgi Grafı (Knowledge Graph) ve İleri Anlamsal İlişkilendirme
*İlgili modüller:* `src/db_schema.py`, `src/geo_intelligence.py`, `src/event_segmenter.py` · *Rapor:* [21-kisisel-fotograf-bilgi-grafi-ve-seyahat-rotalari.md](makaleler/21-kisisel-fotograf-bilgi-grafi-ve-seyahat-rotalari.md)

88. **Kişisel Fotoğraf Bilgi Grafı (*Personal Photo GraphRAG*):** *HippoRAG 2* / *LightRAG* + SQLite/KùzuDB ile Kişi–Mekân–Etkinlik–Zaman çoklu ilişki sorgulama.
89. **Fotoğraflardan Otomatik Seyahat Rotası, Durak Haritası (*Story Map*) ve GPX Zaman Çizelgesi Üretimi:** *Valhalla Meili*, *MapLibre GL JS*, GPX 1.1 ve RFC 7946 GeoJSON dışa aktarımı.
90. **Fotoğraf Koleksiyonlarından Çoklu Belge / Fiş / Garanti / Seyahat Rezervasyonu Yapılandırılmış Veri Çıkarma:** *LayoutLMv3*, *Donut* ve *RapidOCR* + PII redaksiyonlu Gemini JSON şema ayrıştırması.

---

## 22. Otomasyon, Zamanlanmış Görevler ve Akıllı Bakım
*İlgili modüller:* `main.py`, `src/database.py`, `src/job_runner.py` · *Rapor:* [22-zamanlanmis-otomasyon-ve-akilli-dinamik-albumler.md](dokumanlar/22-zamanlanmis-otomasyon-ve-akilli-dinamik-albumler.md)

91. **Arka Planda Zamanlanmış Artımlı Senkronizasyon ve Gece Kota Doldurma:** Windows Task Scheduler, macOS `launchd`, Linux `systemd --user` ve `filelock` ile `00:00 PT` sonrası otomatik devam.
92. **Kural Tabanlı Akıllı Dinamik Albümler (*Rule-Engine*):** *Apple Smart Albums* / *digiKam 9.2* / *immich-smart-albums* esinli Allowlist JSON AST → parametreli SQLite derleyicisi.
93. **Albüm Kayması (*Album Drift*) ve Otomatik Bildirim / Özet Raporlama:** `centroid_blob` kosinüs mesafesi izleme, yerel HTML/Markdown digest ve opt-in masaüstü bildirimleri.

---

## 23. Masaüstü Paketleme, Dağıtım ve Çoklu Kullanıcı Mimarisi
*İlgili modüller:* `pyproject.toml`, `src/config.py`, `src/preview_report.py` · *Rapor:* [23-masaustu-paketleme-dagitim-ve-coklu-profil.md](dokumanlar/23-masaustu-paketleme-dagitim-ve-coklu-profil.md)

94. **Tek Tıkla Masaüstü Uygulama Paketleme ve Dağıtım:** `PyInstaller` (`channel="chrome"` ile hafif Patchright), `Tauri v2` sidecar, `WinGet` ve `Homebrew Cask`.
95. **Sistem Tepsisi Arka Plan Servisi ve Otomatik Güncelleme:** `pystray`, `Tauri TrayIconBuilder`, `tufup` ve Ed25519 imzalı güncelleme akışları.
96. **Çoklu Google Hesabı ve Aile Üyesi Profil İzolasyonu:** `profiles/<ad>/` + `platformdirs` ile tamamen izole SQLite, tarayıcı profili ve plan yönetimi.

---

## 24. İleri Görsel Analitik ve Kamera / Fotoğrafçılık Zekâsı
*İlgili modüller:* `src/gphotos_rpc.py`, `src/db_schema.py`, `src/contact_sheet.py` · *Rapor:* [24-ileri-gorsel-analitik-exif-ve-uzman-siniflandiricilar.md](notlar/24-ileri-gorsel-analitik-exif-ve-uzman-siniflandiricilar.md)

97. **Kamera, Lens ve EXIF Pozlama Analitiği (*Shooting Habits*):** `EV100` formülü ve `fDcn4b`/Takeout/yerel EXIF kamera metadata ayrımı.
98. **Görsel Renk Paleti, Mevsimsel Işık ve Kompozisyon Profilleme:** CIELAB k-means renk paleti, `astral`/`pvlib` Golden/Blue Hour güneş açısı, *NIMA* ve *MovieShots* çekim ölçeği.
99. **Landmark, Evcil Hayvan Irkı ve Bitki/Doğa Türü Uzman Alt-Sınıflandırıcıları:** *Google Landmarks v2*, *Oxford-IIIT Pet*, *iNaturalist* ve *BioCLIP*.

---

## 25. Veri Taşınabilirliği, Standartlar ve Küresel Yerelleştirme
*İlgili modüller:* `src/safety.py`, `src/preview_report.py`, `src/templates/preview.html` · *Rapor:* [25-veri-tasinabilirligi-yerellestirme-ve-fotograf-kitabi.md](dokumanlar/25-veri-tasinabilirligi-yerellestirme-ve-fotograf-kitabi.md)

100. **Tam Veri Taşınabilirliği İçin Standart XMP / IPTC / GeoJSON / Parquet Dışa Aktarma:** ISO 16684-1 XMP, RFC 7946 GeoJSON ve `VACUUM INTO`/DuckDB ZSTD Parquet (~6.8× sıkıştırma).
101. **TR/EN Dışında Çoklu Alfabe ve RTL/CJK Albüm Başlığı Yerelleştirmesi:** CSS Mantıksal Özellikleri (`dir="rtl"`), `Intl.Segmenter`, `regex \p{L}` ve *Mozilla Fluent*.
102. **Çevrimdışı Statik Web Galerisi ve Paylaşılabilir PDF Fotoğraf Kitabı Üretimi:** Self-contained statik HTML galeri ve *Typst* / *WeasyPrint* BRIC sayfa düzeni.

---

## 26. El Yazısı Tanıma (HTR) ve Fiziksel Fotoğraf Arşivi Dijitalleştirme
*İlgili modüller:* `src/contact_sheet.py`, `src/db_schema.py`, `src/vision_analyzer.py` · *Rapor:* [26-el-yazisi-tanima-htr-ve-fiziksel-arsiv-dijitallestirme.md](makaleler/26-el-yazisi-tanima-htr-ve-fiziksel-arsiv-dijitallestirme.md)

103. **Transformer Tabanlı El Yazısı Tanıma (`olmOCR 2`, `TrOCR`, `Gemma-3-27B`, `Qwen2.5-VL`):** Taranmış kartpostallar, günlükler ve fotoğraf arkası el yazısı notlarının okunması.
104. **Fiziksel Albüm Taramaları İçin İkili Dönüştürme, Perspektif/Eğrilik Düzeltme ve Soluk Mürekkep Restorasyonu:** *SauvolaNet*, *DewarpNet*, *DocRes* ve OpenCV ön işleme.
105. **Bulut Sızıntısı Olmadan Karma Alfabeli ve Çok Dilli Arşiv Metni İndeksleme:** Türkçe noktasız `ı` (`U+0131`) & Arapça hareke normalizasyonlu yerel SQLite FTS5 (`unicode61` + `trigram`).

---

## 27. Sıfır-Bilgi Şifreleme, Yerel Kasalar ve Çoklu Cihaz Senkronizasyonu
*İlgili modüller:* `src/database.py`, `src/db_schema.py`, `src/config.py` · *Rapor:* [27-sifir-bilgi-sifreleme-yerel-kasa-ve-coklu-cihaz-senkronu.md](dokumanlar/27-sifir-bilgi-sifreleme-yerel-kasa-ve-coklu-cihaz-senkronu.md)

106. **`organizer.db` ve `plan.json` İçin Çakışmasız Çoğaltılan Veri Türleri (CRDT):** `cr-sqlite` (`crsql_changes`) ve `pycrdt` (`Yjs`/`Yrs`) ile çevrimdışı çoklu cihaz eşitleme.
107. **Hassas Yerel Fotoğraf İndeksleri İçin Durağan Veritabanı ve Thumbnail Şifrelemesi:** `SQLCipher` (4 KiB sayfa + Argon2id) ve `AES-256-GCM` thumbnail önbelleği (~9.05 GB/s).
108. **Gizlilik Odaklı Depolama Arka Uçları Olarak Uçtan Uca Şifreli Bulut Kasa Adaptörleri:** *Ente Photos* CLI/API ve *Cryptomator* (Format 8 + FUSE) entegrasyonu.

---

## 28. Yaşa Dayanıklı Yüz Eşleştirme ve Olay Bazlı Kişi Yeniden Tanıma (Re-ID)
*İlgili modüller:* `src/auth_and_scraper.py`, `src/db_schema.py`, `src/clustering.py` · *Rapor:* [28-yasa-dayanikli-yuz-eslestirme-ve-olay-bazli-kisi-yeniden-tanima.md](makaleler/28-yasa-dayanikli-yuz-eslestirme-ve-olay-bazli-kisi-yeniden-tanima.md)

109. **Çok On Yıllık Kütüphanelerde Yaşa Dayanıklı Yüz Tanıma (AIFR) ve Çocuk–Yetişkin Kimlik Bağlama:** *AdaFace*, *MTLFace*, *MT-MIM* ve köprü-düğüm zamansal pencere birleştirme.
110. **Örtülü veya Arkadan Görünümlü Etkinlik Kareleri İçin Kıyafet ve Görünüm Tabanlı Kişi Yeniden Tanıma (Re-ID):** `45 dk / 500 m` oturum içi *OSNet* / *CLIP-ReID* ve aynı kare `cannot-link`.
111. **Kimlik Kümelemeden Önce Yerel Yüz İşaret Noktası Kalite Süzgeci (FIQA):** *RetinaFace*, *MediaPipe Face Landmarker*, *SER-FIQ* ve *CR-FIQA* poz/bulanıklık/aydınlatma eşikleri.

---

## 29. Sesli-Görsel Konuşma, Akustik Sahne ve Sesli Komutla Triyaj
*İlgili modüller:* `config.yaml`, `src/db_schema.py`, `src/preview_report.py`, `src/templates/preview.js` · *Rapor:* [29-ses-konusma-akustik-sahne-ve-sesli-komut-kurasyonu.md](notlar/29-ses-konusma-akustik-sahne-ve-sesli-komut-kurasyonu.md)

112. **Video Kliplerdeki Konuşma Bağlamını İndekslemek İçin Yerel Otomatik Konuşma Tanıma (ASR):** `faster-whisper` / `whisper.cpp` + Silero VAD ile TR/EN video transkripsiyonu.
113. **Etkinlik Doğrulama İçin Çevresel Akustik Sahne Sınıflandırması:** *AudioSet*, *PANNs*, *AST* ve *LAION-CLAP* (konser, tribün, dalga sesi, doğum günü şarkısı).
114. **Yerel Web Arayüzünde Sesli Not Ekleme ve Eller Serbest Sesli Komutla Fotoğraf Triyajı:** `MediaRecorder` → `127.0.0.1` yerel Whisper uç noktası ve niyet eşleme.

---

## 30. Ortak Kürasyon, Erişilebilirlik ve Geri Alınabilir Plan Versiyonlama
*İlgili modüller:* `src/preview_report.py`, `src/templates/preview.*`, `src/maintenance.py`, `src/db_schema.py` · *Rapor:* [30-ortak-kurasyon-erisilebilirlik-ve-plan-versiyonlama.md](dokumanlar/30-ortak-kurasyon-erisilebilirlik-ve-plan-versiyonlama.md)

115. **Sıfır Kimlik Bilgili Paylaşılabilir `plan.json` İnceleme Paketleriyle Aile Ortak Kürasyonu:** Çevrimdışı inceleme paketi, RFC 6902 JSON Patch ve RFC 8785 JCS üç yollu birleştirme.
116. **Fotoğraf Triyaj Izgaralarında WCAG 2.2 AA Ekran Okuyucu Ergonomisi, Yüksek Kontrast ve Odak Yönetimi:** W3C APG Roving `tabindex`, `scroll-padding`, `forced-colors` ve `aria-live`.
117. **Zaman Yolculuğu Anlık Görüntüleri ve Çok Dallı Plan Versiyonlama (`plan_v1` vs `plan_v2`):** İçerik adreslemeli `plan_snapshots`, yapısal diff ve `cherry-pick` / `merge-plans`.

---

## 31. Renk Bilimi, HDR Profiller ve Yeni Nesil Kodek Hatları
*İlgili modüller:* `src/contact_sheet.py`, `src/auth_and_scraper.py`, `src/templates/preview.js` · *Rapor:* [31-renk-bilimi-hdr-profiller-ve-yeni-nesil-kodekler.md](dokumanlar/31-renk-bilimi-hdr-profiller-ve-yeni-nesil-kodekler.md)

118. **Küçük Resim Ölçeklemede Geniş Gamut (Display P3 / Rec. 2020) ve UltraHDR Kazanç Haritası (ISO 21496-1) Koruma:** `ImageCms` önbellekli ICC dönüşümü ve `libultrahdr`/`libvips` ikincil harita ölçekleme.
119. **ICC Renk Profili Normalizasyonlu HEIC, AVIF, JPEG XL ve Kamera RAW Çözümleme Hatları:** `pillow-heif`, Pillow AVIF, `pyjpegxl` ve `rawpy`/`LibRaw` (`extract_thumb()` + `half_size=True`).
120. **Yerel Triyaj Galerisinde Tahribatsız Düşük Işık ve Pozlama Önizleme İyileştirme:** WebGL2 fragment shader (gamma lift + ACES roll-off) ve CSS `filter` fallback.

---

## 32. Uzamsal 360°, Derinlik Haritası ve Hesaplamalı Fotoğrafçılık Modaliteleri
*İlgili modüller:* `src/contact_sheet.py`, `src/vision_analyzer.py`, `config.yaml` · *Rapor:* [32-uzamsal-360-derinlik-haritasi-ve-hesaplamali-fotografcilik.md](makaleler/32-uzamsal-360-derinlik-haritasi-ve-hesaplamali-fotografcilik.md)

121. **`GPano` XMP Metaverisiyle 360° Equirectangular Panorama ve Photosphere Tespiti:** Ekran görüntüsü oran filtresi yanlış pozitiflerini engelleme ve Pannellum/Three.js önizleme.
122. **Ön Plan Konu Ayrımı İçin Portre Modu Derinlik Haritası (`GDepth` / Apple Portrait Matte) Analizi:** Bokeh portrelerin `blur_laplacian_threshold` tarafından elenmesini önleme (`Depth Anything V2`).
123. **Astrofotoğrafçılık, Uzun Pozlama ve Yavaş Enstantane Işık İzi Tespiti:** EXIF `ExposureTime >= 1.0s` muafiyeti, *DAOStarFinder* ve Fast Radon Transform.

---

## 33. Bağlam Çapraz Referanslama ve İnce Yaşam Tarzı Taksonomisi
*İlgili modüller:* `src/event_segmenter.py`, `src/cluster_planner.py`, `src/vision_analyzer.py` · *Rapor:* [33-takvim-baglam-capraz-referanslama-ve-yasam-tarzi-taksonomisi.md](notlar/33-takvim-baglam-capraz-referanslama-ve-yasam-tarzi-taksonomisi.md)

124. **Kesin Etkinlik ve Konferans Albüm Adlandırması İçin Takvim (`iCalendar` RFC 5545 / `.ics`) ve E-posta/Itinerary Çapraz Referanslama:** `icalendar` eşleme ve katılımcı PII maskeleme.
125. **Seyahat Yeme-İçme Alt Koleksiyonları İçin Mutfak, Tabak ve Kafe/Restoran Tanıma:** *Food-101*/*Food2K* + Overture Maps/OSM POI birleşimi.
126. **Geziler ve Kutlamalarda Grup Duygusu, Duygu Yörüngesi ve Doğal-vs-Pozlu Sınıflandırma:** *AffectNet*, *EMOTIC*, *GroupEmoW* ve FACS `AU6+AU12`.

---

## 34. Kaos Mühendisliği, Tanılama ve Kendi Kendini İyileştiren Operasyonlar
*İlgili modüller:* `src/maintenance.py`, `src/gphotos_rpc.py`, `src/executor.py` · *Rapor:* [34-kaos-muhendisligi-tanilama-ve-kendi-kendini-iyilestirme.md](benchmarklar/34-kaos-muhendisligi-tanilama-ve-kendi-kendini-iyilestirme.md)

127. **RPC Şema Kayması, SQLite Kilit Çekişmesi ve Kısmi Ağ Kesintileri İçin Kaos & Hata Enjeksiyon Testleri:** `BEGIN IMMEDIATE` ve `page.route()` tabanlı dayanıklılık doğrulama.
128. **Metaveri Sızıntısı Olmadan Gizlilik Korumalı Destek ve Çökme Tanı Paketleri (`doctor --export-support-bundle`):** Kapalı allowlist, tuzlanmış psödonimizasyon ve sabit-nokta son muhafız.
129. **VLM Prompt Düzenlemeleri ve Kümeleme Eşik Ayarları İçin Otomatik Altın-Set Regresyon Tekrarı:** *Promptfoo*, *DeepEval*, `pytest-recording` ve B-Cubed/ARI PR kapısı.

---

## 35. Dijital Koruma, Bit-Rot Bütünlüğü ve Miras Arşivleme
*İlgili modüller:* `src/db_schema.py`, `src/maintenance.py`, `src/preview_report.py` · *Rapor:* [35-dijital-koruma-bit-rot-butunlugu-ve-miras-arsivleme.md](dokumanlar/35-dijital-koruma-bit-rot-butunlugu-ve-miras-arsivleme.md)

130. **Uzun Vadeli Soğuk Depolama Bütünlüğü İçin Kriptografik Sağlama Toplamı Bildirimleri (SHA-256 / BLAKE3, BagIt RFC 8493):** `bagit-python` ve sessiz veri bozulması (bit-rot) doğrulaması.
131. **Dönüştürme Gerektiren Eski Video/Görüntü Kodeklerini Tespit İçin Medya Format Eskimesi Denetimi:** Library of Congress RFS, PRONOM, *Siegfried* ve *FFprobe* iki katmanlı denetim.
132. **Kendi Kendini Açıklayan Dijital Miras ve Aile Devri Arşiv Yapıları:** OAIS (ISO 14721:2025), ISO 16684-1 XMP yan dosyaları ve sunucusuz statik aile mirası paketi.

---

## 36. Filigran, QR/2D Barkod ve Ekran Görüntüsü Uygulama Kökeni Adli Analizi
*İlgili modüller:* `src/vision_analyzer.py`, `src/contact_sheet.py` · *Rapor:* [36-filigran-qr-barkod-ve-ekran-goruntusu-koken-analizi.md](makaleler/36-filigran-qr-barkod-ve-ekran-goruntusu-koken-analizi.md)

133. **Biniş Kartı, Bilet ve Wi-Fi Paylaşımı İçin QR/2D Barkod Tespiti:** `zxing-cpp` (Aztec/PDF417/QR), IATA BCBP Resolution 792 ve sıfır-VLM-token `receipt_doc` sınıflandırması.
134. **Görünür/Görünmez Filigran ve Meme Şablonu Tespiti:** *PITA*, *LOGO-Full*, *WMD* (ECCV 2024), *SynthID* vs C2PA sıyrılma dayanıklılığı ve *MetaMeme*.
135. **Ekran Görüntüsü Uygulama Kökeni Adli Analizi:** PNG `iDOT`/`CgBI` chunk'ları, cihaz çözünürlük tabloları, JPEG Q-table (`Qtable-Analyzer`) ve durum çubuğu bant düzlüğü.

---

## 37. Yönlü Hareket Bulanıklığı, Odak Yerelleştirme ve Uzay-Zamansal Tekilleştirme
*İlgili modüller:* `src/contact_sheet.py`, `config.yaml`, `src/vision_analyzer.py` · *Rapor:* [37-hareket-bulanikligi-deblur-ve-uzay-zamansal-tekillestirme.md](makaleler/37-hareket-bulanikligi-deblur-ve-uzay-zamansal-tekillestirme.md)

136. **Yönlü Hareket Bulanıklığı vs. Kamera Sarsıntısı vs. Kasıtlı Panning/Spor Aksiyonu:** Radon / yapı tensörü anizotropisi ve *GoPro*/*HIDE*/*RealBlur* kıyaslamaları.
137. **Tahribatsız Odak ve Bulanıklık Yerelleştirme:** *HiFST*, *LBP*, *SBIBLE* ve 4×4 blok+saliency ağırlıklı keskinlik ölçümü.
138. **Video/Live Kareleri ile Bitişik Burst Fotoğrafları Arasında Uzay-Zamansal Tekilleştirme:** *vPDQ*, `pHash → CLIP` kademesi ve *MLT-Dedup* (KDD 2026).

---

## 38. Vektör İndeksi Yaşam Döngüsü, Karma Model Koruması ve Sıfır-Kesintili Gömme Göçü
*İlgili modüller:* `src/db_schema.py`, `src/cluster_planner.py`, `src/album_auditor.py`, `src/maintenance.py` · *Rapor:* [38-vektor-indeksi-yasam-dongusu-ve-model-gocu.md](dokumanlar/38-vektor-indeksi-yasam-dongusu-ve-model-gocu.md)

139. **`vision_analyses` ve `albums.centroid_blob` İçin Karma Model/Boyut Korumaları:** `expected_output_dim` uyumluluk kontrolü ve sıfır-API MRL dilimleme.
140. **Sıfır Kesintili Aşamalı Yeniden Gömme ve Önbellek Göçü:** Çok modelli `photo_embeddings` / `album_centroids` tabloları, `text_hash` ve atomik kesim.
141. **Kota Kısıtlı Geçişlerde Modeller Arası Gömme Uzayı Hizalama:** *CKA* uyumluluk kapısı, *Orthogonal Procrustes* ve *Ridge Mapping*.

---

## 39. Kütüphane Analitik Panosu ve Zaman-Mekân Isı Haritaları
*İlgili modüller:* `src/preview_report.py`, `src/templates/preview.*`, `src/db_schema.py`, `src/database.py` · *Rapor:* [39-kutuphane-analitik-panosu-ve-zaman-mekan-isi-haritalari.md](notlar/39-kutuphane-analitik-panosu-ve-zaman-mekan-isi-haritalari.md)

142. **Takvim Isı Haritaları, Yıllık Özet ve Kapsama Burndown Grafikleri:** 0 KB Vanilla JS + Inline SVG 53×7 ızgara ve UTC hizalamalı zaman serileri.
143. **Mekânsal Fotoğraf Yoğunluğu Hexbin ve Kümeleme Isı Haritaları:** *MapLibre Supercluster* (`<1 ms`), `h3-js` ve *Deck.gl* `HexagonLayer`.
144. **Yerel Web Kontrol Merkezinde API Kota Burn-Rate, Fallback ve Tasarruf Telemetrisi:** `api_usage_log` → `/api/analytics`, peak 1-dk bucket ve %80 headroom uyarısı.

---

## 40. Telif, GDPR Hane İçi Muafiyet, C2PA Kökeni ve Sorumlu Kişisel AI Yönetişimi
*İlgili modüller:* `src/safety.py`, `src/auth_and_scraper.py`, `config.yaml` · *Rapor:* [40-telif-gdpr-riza-ve-sorumlu-kisisel-ai-yonetisimi.md](notlar/40-telif-gdpr-riza-ve-sorumlu-kisisel-ai-yonetisimi.md)

145. **Kişisel Fotoğraf Düzenleyicilerde GDPR Hane İçi Muafiyeti (Md. 2(2)(c)) ve Biyometri (Md. 9) Sınırları:** CJEU *Ryneš*/*Buivids* içtihatları ve paylaşılan albüm/API riski.
146. **AI Üretimi vs. Kamera Çekimi Görsel Köken Doğrulaması:** *C2PA v2.5* (`c2pa-python`) ve IPTC `DigitalSourceType` ayrıştırması.
147. **Sorumlu Kişisel Tarayıcı Otomasyonu ve Kullanım Koşulları Etiği:** RFC 9309, EDPB 03/2026 web kazıma rehberi, hız sınırlama ve tahribatsız güvenlik duvarları.

---

## 41. Kavram Kayması ve Uzun Dönemli Albüm Evrimi
*İlgili modüller:* `src/album_auditor.py`, `src/database.py`, `src/cluster_planner.py`, `src/safety.py` · *Rapor:* [41-kavram-kaymasi-ve-uzun-donemli-album-evrimi.md](makaleler/41-kavram-kaymasi-ve-uzun-donemli-album-evrimi.md)

148. **Süregelen Kişisel Koleksiyonlarda Kavram Kayması ve Konu Evrimi:** *ADWIN*, *Page-Hinkley*, *KSWIN* ve tam gömme uzayında *MMD* (`MMDDriftOnline`) ile albüm anlam kayması tespiti.
149. **Otomatik Albüm Bölme vs. Arşiv Dondurma Politikaları:** *Dip-means*, *BIRCH* CF-Tree yarıçapı, *CluStream* ve *DenStream* ile `is_thematic_eligible` dondurma eşikleri.
150. **Boylamsal Küme Kararlılığı ve Salınım Önleyici Histerezis:** Haftalık `plan` turları arasında histerezis marjı ($\Delta_{\text{hyst}}$) ve `update_album_centroid` çıpa kilitleme.

---

## 42. Açık Kelime Dağarcıklı Nesne Tespiti ve Mikro-Taksonomi
*İlgili modüller:* `src/vision_analyzer.py`, `src/contact_sheet.py`, `config.yaml` · *Rapor:* [42-acik-kelime-dagarcigi-nesne-tespiti-ve-mikro-taksonomi.md](makaleler/42-acik-kelime-dagarcigi-nesne-tespiti-ve-mikro-taksonomi.md)

151. **Sıfır-Token Yerel Nesne Tespiti ve Temellendirme:** *YOLO-World* (52 FPS), *Grounding DINO*, *OWLv2* ve *Florence-2* ile kullanıcı tanımlı nesnelerin tespiti.
152. **Örnek Düzeyinde Kişisel Eşya ve Evcil Hayvan Tanıma:** *MyVLM*, *Yo'LLaVA*, *R2P/PerVA* ve *DINOv2* / *MegaDescriptor* ile yıllar arası çapraz tanıma.
153. **İnce Taneli Mikro-Taksonomi Yönlendirme ve ROI Kırpma:** *V\**/SEAL*, *ViCrop*, *ZoomEye* ve *SAHI* ile `analyze_single_photo()` yakınlaştırma akışı.

---

## 43. Asenkron Boru Hattı Geri Basıncı ve Yüksek Verimli Görüntü I/O
*İlgili modüller:* `src/auth_and_scraper.py`, `src/contact_sheet.py` · *Rapor:* [43-asenkron-boru-hatti-geri-basinci-ve-yuksek-verimli-io.md](dokumanlar/43-asenkron-boru-hatti-geri-basinci-ve-yuksek-verimli-io.md)

154. **Asyncio Üretici-Tüketici Geri Basıncı ve Sınırlı Kuyruklar:** `asyncio.Queue(maxsize=...)` ve sabit işçi havuzuyla bellek taşmasını önleme.
155. **Yüksek Verimli Görüntü Çözümleme ve Ölçekleme:** `io.BytesIO` tek-decode (`to_thread`), `Image.draft()` ve `pyvips` (`libvips` shrink-on-load).
156. **HTTP/2 Bağlantı Havuzlama ve Windows/Linux Port Sınırları:** Tekil paylaşımlı `httpx.AsyncClient(http2=True)` ile `WinError 10055` ve `EMFILE` önleme.

---

## 44. Açıklanabilir Yapay Zekâ (XAI) ve Albüm Atama Gerekçelendirme
*İlgili modüller:* `src/clustering.py`, `src/models.py`, `src/cluster_planner.py`, `src/templates/preview.js` · *Rapor:* [44-aciklanabilir-yapay-zeka-ve-album-atama-gerekcelendirme.md](notlar/44-aciklanabilir-yapay-zeka-ve-album-atama-gerekcelendirme.md)

157. **Fotoğraf Kümelemede Çoklu-Görünüm Skor Ayrıştırması:** `PlanActionItem.score_breakdown` ile semantik + zaman + konum + kişi katkılarının $O(1)$ gösterimi.
158. **İnsan-Döngüde Triyajda Karşı-Olgusal ve Kural-İzi Açıklamaları:** Miller (2019) & Wachter (2017) ilkeleriyle Lightbox'ta `unassigned_review` nedenleri.
159. **Web Galerilerinde Güven Kalibrasyonu ve Belirsizlik Görselleştirmesi:** Temperature Scaling, Konformal Tahmin aday kümeleri ve Amershi (2019) aşamalı açıklama.

---

## 45. Medya Ayrıştırıcı Güvenliği, Exif-Bomb ve DoS Dayanıklılığı
*İlgili modüller:* `src/contact_sheet.py`, `src/geo_intelligence.py`, `src/preview_report.py`, `src/templates/preview.js` · *Rapor:* [45-medya-ayristirici-guvenligi-exif-bomb-ve-dos-dayanikliligi.md](benchmarklar/45-medya-ayristirici-guvenligi-exif-bomb-ve-dos-dayanikliligi.md)

160. **Decompression Bomb ve Ayrıştırıcı CVE Dayanıklılığı:** `MAX_IMAGE_PIXELS` (`safe_open_image`) ve Pillow/`libjpeg-turbo`/`libheif` sertleştirmesi.
161. **Arşiv Dizin Geçişi (Zip-Slip/Tar-Slip), Symlink ve Yol Temizliği:** PEP 706, `is_relative_to()` ve Windows `CON`/`NUL` cihaz adı koruması.
162. **Yerel Web Arayüzlerinde Polyglot, SVG/HTML XSS ve Script-Breakout Sertleştirmesi:** `_safe_json_for_script` (`\u003c`/`\u003e`/`\u0026`), CSP ve `X-Content-Type-Options: nosniff`.

---

## 46. Kompozisyon Skoru, Estetik ve Belirginlik Odaklı Akıllı Kırpma
*İlgili modüller:* `src/contact_sheet.py`, `src/templates/preview.css`, `src/templates/preview.js` · *Rapor:* [46-kompozisyon-skoru-estetik-ve-akilli-kirpma.md](makaleler/46-kompozisyon-skoru-estetik-ve-akilli-kirpma.md)

163. **Belirginlik Güdümlü Akıllı Kırpma ve En-Boy Oranı Yeniden Hedefleme:** *Spectral Residual*, `smartcrop.js`, *U²-Net*, *FastSAM*, *GAIC* ve *CACNet* ile yüz/özne kesmeden kırpma.
164. **Contact-Sheet Letterboxing vs. Center-Crop'un VLM Tanıma Başarımına Etkisi:** `ImageOps.pad` (`3×3`, `cell_size=384`) ve Gemini `768×768` karo bütçesi analizi.
165. **Duyarlı Web Fotoğraf Izgaralarında CSS `object-position` Odak Noktası Metaverisi:** `[0.0, 1.0]` normalize `focal_x`/`focal_y` ve `--fx`/`--fy` CSS değişkenleri.

---

## 47. Prompt Derleme, Semantik Önbellekleme ve Token Bütçesi Cebiri
*İlgili modüller:* `src/vision_analyzer.py`, `src/cluster_planner.py` · *Rapor:* [47-prompt-derleme-semantik-onbellekleme-ve-token-cebiri.md](dokumanlar/47-prompt-derleme-semantik-onbellekleme-ve-token-cebiri.md)

166. **Tekrarlayan LLM Hakemlik ve Küme Adlandırma Çağrıları İçin Semantik Önbellekleme:** *GPTCache* + `sqlite-vec` ve *vCache* yanlış pozitif kalibrasyonu.
167. **Örtük Bağlam Önbellek İsabetini En Üst Düzeye Çıkarmak İçin Deterministik Prompt Kanonikleştirme:** `contents=[img_part, prompt]` ön ek sırası düzeltmesi ve `sort_keys=True`.
168. **Büyük Mevcut Albüm Katalogları İçin Token Bütçesi Sırt Çantası (Knapsack) Paketleme:** 500+ albümde *Lost in the Middle* önleme ve *SEER* 0-1 Knapsack seçimi.

---

## 48. Albüm Hiyerarşisi Projeksiyonu, Çoklu Etiket ve Çapraz Albüm Graf Tekilleştirme
*İlgili modüller:* `src/album_auditor.py`, `src/cluster_planner.py`, `src/config.py` · *Rapor:* [48-album-hiyerarsisi-coklu-etiket-ve-graf-tekillestirme.md](makaleler/48-album-hiyerarsisi-coklu-etiket-ve-graf-tekillestirme.md)

169. **Google Fotoğraflar İçin Düzden Hiyerarşiye Taksonomi Projeksiyonu:** Fasetli sanal klasör ağacı (`Seyahat / Avrupa / Viyana`) ve 2–5 kelimelik çatı albüm dengesi.
170. **Kontrollü Çoklu Albüm Üyeliği ve Çok Anlamlı Fotoğraf Yönlendirme:** *BigCLAM* / *SLPA* esinli `max_albums_per_photo` ve ortogonal arketip kapısı.
171. **Çapraz Albüm Örtüşme ve Yedeklilik Grafı Çözümlemesi:** *Jaccard* + *Szymkiewicz–Simpson* alt-küme tespiti ve Union-Find yerine *Center Clustering*.

---

## 49. Farksal Gizlilik, Sentetik Veri Üretimi ve Gizlilik Korumalı Kıyaslama
*İlgili modüller:* `tests/test_phase6_benchmark_and_hygiene.py`, `src/db_schema.py` · *Rapor:* [49-farksal-gizlilik-sentetik-veri-ve-gizli-kiyaslama.md](benchmarklar/49-farksal-gizlilik-sentetik-veri-ve-gizli-kiyaslama.md)

172. **Açık CI Kıyaslamaları İçin Sentetik Kişisel Fotoğraf Kütüphanesi Üreticileri:** *Hawkes*, *TimeGeo* ve *von Mises–Fisher* ($\mathbb{S}^{d-1}$) modelleri.
173. **Toplu Kütüphane Telemetrisi ve Hata Raporları İçin Yerel Farksal Gizlilik ve k-Anonimlik:** *RAPPOR*, *Apple CMS* ve *Geo-Indistinguishability*.
174. **Anonimleştirilmiş Gömme ve Metaveri Yeniden Kimliklendirme Riskleri:** *Vec2Text* (%92 geri kazanım) ve *CLIP inversion* karşısında `embedding_blob` paylaşım yasağı.

---

## 50. Eklenti Mimarisi, Kanca Sistemi ve Korumalı Kullanıcı Betikleri
*İlgili modüller:* `src/safety.py`, `src/config.py`, `main.py` · *Rapor:* [50-eklenti-mimarisi-kanca-sistemi-ve-kullanici-betikleri.md](dokumanlar/50-eklenti-mimarisi-kanca-sistemi-ve-kullanici-betikleri.md)

175. **Python Eklenti ve Kanca Mimarileri (`pluggy`, `importlib.metadata`, `stevedore`):** `on_prefilter`, `on_post_analyze`, `on_post_plan`, `on_pre_execute` yaşam döngüsü kancaları.
176. **Rastgele Python `eval` Yerine Korumalı Kullanıcı Kuralları ve Bildirimsel DSL'ler:** *CEL* (`cel-python`) ve *JSON-Logic* ile `RestrictedPython` kaçışlarını önleme.
177. **Eklenti Yalıtımı, Sürümleme ve Güvenlik Muhafızı Zorunluluğu:** Salt-okunur DTO, `safety.py` zorunlu geçidi, PEP 578 ve *Wasmtime/Pyodide* WASI yalıtımı.

---

## 51. İkili Vektör Kuantizasyonu ve Disk Tabanlı ANN İndeksleme
*İlgili modüller:* `src/embeddings.py`, `src/db_schema.py`, `src/clustering.py` · *Rapor:* [51-ikili-vektor-kuantizasyonu-ve-disk-tabanli-ann.md](dokumanlar/51-ikili-vektor-kuantizasyonu-ve-disk-tabanli-ann.md)

178. **Yüksek Boyutlu Gömmeler İçin İkili / Çok-Bitli Kuantizasyon ve RaBitQ:** 1-bit/2-bit BQ (32× sıkıştırma), `popcount` Hamming ve oversampling + `rescoring`.
179. **4–8 GB RAM'de 500.000+ Fotoğraf İçin Disk Tabanlı ve `mmap` ANN İndeksleri:** *USearch* `mmap`, *FAISS* `OnDiskInvertedLists` ve *DiskANN* (Vamana).
180. **Kuantizasyon Farkındalıklı ABTT ve Normalizasyon Sıralaması:** Kuantizasyon öncesi akışsal `apply_abtt` ($\mu$ ve $U_{\text{top}}$) ile bit entropisi koruma.

---

## 52. Çoklu Kamera Saat Kayması Senkronizasyonu ve Zaman Dilimi Onarımı
*İlgili modüller:* `src/metadata_utils.py`, `src/database.py`, `src/event_segmenter.py`, `src/clustering.py` · *Rapor:* [52-coklu-kamera-saat-kaymasi-ve-zaman-dilimi-onarimi.md](notlar/52-coklu-kamera-saat-kaymasi-ve-zaman-dilimi-onarimi.md)

181. **Cihazlar Arası Çoklu Kamera Saat Sapması Senkronizasyonu:** *VisualSync* ve 1D RANSAC ile DSLR/telefon/arkadaş çekimlerinin zaman eksenini hizalama.
182. **EXIF `OffsetTimeOriginal` vs. `timezone_offset_ms` ve Eksik TZ Normalizasyonu:** `timezonefinder` + `zoneinfo` ile GPS→IANA çözümlemesi ve WhatsApp yerel/UTC düzeltmesi.
183. **Büyük Saat Hataları İçin Güneş Konumu / Gün Işığı Tutarlılık Denetimi:** NREL SPA / `astral` ile 12 saatlik AM/PM ve TZ sapması tespiti.

---

## 53. Ekran Görüntüsü Aksiyon Çıkarımı ve Özel Medya Alt-Sınıfları
*İlgili modüller:* `src/vision_analyzer.py`, `src/cluster_planner.py` · *Rapor:* [53-ekran-goruntusu-aksiyon-cikarimi-ve-ozel-medya-siniflari.md](makaleler/53-ekran-goruntusu-aksiyon-cikarimi-ve-ozel-medya-siniflari.md)

184. **Ekran Görüntüleri ve Kaydedilmiş Grafiklerin Aksiyon Odaklı Alt-Sınıflandırması:** *ScreenAI*, *Screen2Words* ve *UIBert* ile tarif, okuma, alışveriş, kod ve bilet ayrımı.
185. **Kitap Kapağı, ISBN, Plak/Poster ve Ürün Referansı Tanıma:** `product_label` / `meme_graphic` ayrıştırması ve *MemeCLIP*.
186. **Aksiyon Odaklı Referans Koleksiyonlarını Kişisel Anı Akışından İzole Etme:** `noise_subtype` alt-albümlerini kronolojik anı albümlerine karıştırmama.

---

## 54. Dosya Sistemi İzleme, Güç Farkındalıklı İndeksleme ve Atomik Yazım
*İlgili modüller:* `src/job_runner.py`, `src/executor.py`, `src/cluster_planner.py`, `src/auth_and_scraper.py` · *Rapor:* [54-dosya-sistemi-izleme-ve-guc-farkindalikli-indeksleme.md](dokumanlar/54-dosya-sistemi-izleme-ve-guc-farkindalikli-indeksleme.md)

187. **Çapraz Platform Dosya Sistemi İzleyicileri (`watchdog`, `watchfiles`):** `ReadDirectoryChangesW` / `FSEvents` / `inotify` + NAS polling ve 3 aşamalı kopya kararlılık hattı.
188. **OS Pil, Termal ve CPU-Idle Farkındalıklı Arka Plan İndeksleme:** `psutil`, `GetSystemPowerStatus`, `SetThreadExecutionState` ve `NSProcessInfo.thermalState`.
189. **Atomik Dosya Yazımı, Çökme-Güvenli Hazırlama ve Kısmi Aktarım Koruması:** `.tmp` staging, `FlushFileBuffers` / `fsync` ve `os.replace`.

---

## 55. Web Arayüzü E2E, Erişilebilirlik ve Görsel Regresyon Test Otomasyonu
*İlgili modüller:* `src/preview_report.py`, `src/templates/preview.*`, `tests/test_job_runner.py`, `.github/workflows/ci.yml` · *Rapor:* [55-web-arayuzu-gorsel-regresyon-ve-e2e-test-otomasyonu.md](benchmarklar/55-web-arayuzu-gorsel-regresyon-ve-e2e-test-otomasyonu.md)

190. **Yerel Web Kontrol Merkezleri İçin Otomatik Tarayıcı E2E Testleri:** `create_preview_http_server(port=0)` + `page.route()` çevrimdışı Playwright testi.
191. **CI'da Otomatik Erişilebilirlik Denetimi (`axe-core` / `axe-playwright-python`):** Açık/koyu tema matrisinde WCAG 2.2 AA kontrast ve ARIA doğrulaması.
192. **Görsel Anlık Görüntü (Snapshot) Regresyon Testi:** `to_have_screenshot(mask=[...])`, `pixelmatch-py` ve *skimage* SSIM doğrulaması.

---

## 56. Aşamalı Küçük Resim Çözümleme, ThumbHash/BlurHash ve Web Galerisi Algılanan Hızı
*İlgili modüller:* `src/db_schema.py`, `src/preview_report.py`, `src/templates/preview.js`, `src/templates/preview.css` · *Rapor:* [56-asama-cozumleme-blurhash-thumbhash-ve-algilanan-hiz.md](dokumanlar/56-asama-cozumleme-blurhash-thumbhash-ve-algilanan-hiz.md)

193. **ThumbHash vs. BlurHash Kompakt Görüntü Yer Tutucuları:** ~21–28 B alfa+oran kodlaması, `thumbhash-rs` (~1.12 ms) ve sıfır-I/O galeri iskeletleri.
194. **Tarayıcı Görüntü Çözümleme ve Öncelik Zamanlaması:** `decoding="async"`, `fetchPriority="high"`, `loading="lazy"` ve `content-visibility: auto`.
195. **`IntersectionObserver` Kaydırma Öncesi Önyükleme ve İptal:** `rootMargin: "120% 0px"` ve hızlı kaydırmada `AbortController` iptali.

---

## 57. Çapraz Dilli Başlık Kanonikleştirme, Türkçe Ek Katlama ve Emoji Duyarlı Kümeleme
*İlgili modüller:* `src/album_auditor.py`, `src/metadata_utils.py`, `src/safety.py` · *Rapor:* [57-capraz-dilli-baslik-kanoniklestirme-ve-emoji-duyarli-kumeleme.md](makaleler/57-capraz-dilli-baslik-kanoniklestirme-ve-emoji-duyarli-kumeleme.md)

196. **Unicode Grafem Kümesi Emoji Temizliği (`UAX #29`, `UTS #51`):** `carpedm20/emoji` ve `regex \X` ile ZWJ/bayrak (`🇧🇦`) atomik temizliği.
197. **Çapraz Dilli Bulanık ve Fonetik Başlık Eşleme:** *RapidFuzz*, Türkçe `İ/ı` katlama, Snowball ek temizliği ve *GeoNames `alternateNamesV2`* (`"Viyana"`↔`"Vienna"`).
198. **`audit-albums` İçin Kanonik Başlık Seçimi ve Gürültüsüz Kümeleme:** *Star/Correlation Clustering* ve temizlik odaklı *Survivorship Rules*.

---

## 58. Olay Sınırı Belirsizliği, Transit Bastırma ve Çok Günlü Gezi Birleştirme
*İlgili modüller:* `src/geo_intelligence.py`, `src/event_segmenter.py` · *Rapor:* [58-olay-siniri-belirsizligi-ve-cok-gunlu-gezi-birlestirme.md](makaleler/58-olay-siniri-belirsizligi-ve-cok-gunlu-gezi-birlestirme.md)

199. **Hareketlilik Segmentasyonunda Havalimanı Aktarma / Transit Bastırma:** Kalış süresi (*dwell time*) ve hız temelli sahte gezi albümü önleme.
200. **HMM / Viterbi Yumuşatmayla Çok Şehirli Kara ve Gemi Turu Birleştirme:** `home_base` dönüşü olmayan ardışık şehirleri tek `multi_city_trip` altında toplama.
201. **Olay Sınırı Belirsizliği ve Yumuşak Zamansal Geçişler:** 04:00 AM operasyonel gün sınırı, çok günlü konferanslar ve *BOCPD* güven skoru.

---

## 59. Bağımlılık Tedarik Zinciri Güvenliği, SBOM Üretimi ve Tekrarlanabilir Derleme
*İlgili modüller:* `requirements.txt`, `pyproject.toml`, `.github/workflows/ci.yml` · *Rapor:* [59-bagimlilik-tedarik-zinciri-guvenligi-sbom-ve-tekrarlanabilir-derleme.md](benchmarklar/59-bagimlilik-tedarik-zinciri-guvenligi-sbom-ve-tekrarlanabilir-derleme.md)

202. **Hash-Pinli Tekrarlanabilir Python Kilit Dosyaları:** PEP 735 `[dependency-groups]`, `uv.lock`, PEP 751 `pylock.toml` ve `--require-hashes --only-binary :all:`.
203. **Otomatik Zafiyet Denetimi ve Tedarik Zinciri Hijyeni:** `pip-audit`, Google *OSV-Scanner*, *OpenSSF Scorecard* ve SHA-pinli GitHub Actions.
204. **SBOM Üretimi (CycloneDX/SPDX) ve SLSA Derleme Kanıtı:** `cyclonedx-py` ve `actions/attest-build-provenance`.

---

## 60. CLI Ergonomisi, Kabuk Otomatik Tamamlama ve Sinyal/Hata Kurtarma UX
*İlgili modüller:* `main.py`, `gphotos.cmd`, `src/auth_and_scraper.py` · *Rapor:* [60-cli-ergonomisi-otomatik-tamamlama-ve-hata-kurtarma-ux.md](dokumanlar/60-cli-ergonomisi-otomatik-tamamlama-ve-hata-kurtarma-ux.md)

205. **CLIG ve Yapılandırılmış `--json` Çıktı Modu:** `Console(stderr=True)`, `NO_COLOR`/`FORCE_COLOR`, TTY algılama ve `stdout` saf JSON çıktısı.
206. **Kabuk Otomatik Tamamlama ve Standart Çıkış Kodları:** `[project.scripts]`, `typer --install-completion` ve `<sysexits.h>` semantik çıkış kodları (`75/77/78/130`).
207. **Windows/POSIX Sinyal Yönetimi ve Kesinti-Güvenli Kurtarma:** `Ctrl+C` (`SIGINT`) SQLite WAL checkpoint, `atexit` imleç kurtarma ve *Windows Job Object* (`taskkill /T`) yetim Chrome temizliği.

---

## 61. Negatif Uzay Temizliği, Arşiv/Çöp Senkronizasyonu ve Unutulma Hakkı
*İlgili modüller:* `src/auth_and_scraper.py`, `src/db_schema.py`, `src/database.py`, `src/cluster_planner.py`, `src/maintenance.py` · *Rapor:* [61-negatif-uzay-arsiv-cop-senkronizasyonu-ve-unutulma-hakki.md](dokumanlar/61-negatif-uzay-arsiv-cop-senkronizasyonu-ve-unutulma-hakki.md)

208. **Google Fotoğraflar Arşiv, Çöp Kutusu ve Kilitli Klasör Senkronizasyonu:** `is_archived` ve `deleted_at` (soft-delete tombstone) sütunları ile `WHERE deleted_at IS NULL AND is_archived = 0` kısmi indeksi.
209. **İstenmeyen Kişi / Tarih / Anı Bastırma (*Negative Space Curation*):** `excluded_person_ids`, `excluded_date_ranges` ve `excluded_keywords` ile deterministik eleme.
210. **Vektör İndeksi ve Önbelleklerde Unutulma Hakkı:** Silinen/gizlenen fotoğrafların `embedding_blob`, `thumbnail_cache`, FTS5 ve HNSW tombstone'larından temizlenmesi.

---

## 62. Otomatik Albüm Kapağı Estetiği, Kolaj Düzeni ve Paylaşım Kartları
*İlgili modüller:* `src/cluster_planner.py`, `src/preview_report.py`, `src/templates/preview.html`, `src/templates/preview.css` · *Rapor:* [62-album-kapagi-estetigi-kolaj-duzeni-ve-paylasim-kartlari.md](makaleler/62-album-kapagi-estetigi-kolaj-duzeni-ve-paylasim-kartlari.md)

211. **Yüz-Farkındalıklı ve Odak-Noktalı Albüm Kapağı Seçimi:** Keskinlik + yüz kapsama + `16:9`/`1:1` oran uyumuyla `cover_media_key` puanlaması (*Cropper*, *Shen et al.*).
212. **Otomatik Çoklu Kare Kolaj ve Bento Izgara Yerleşimi:** 3–4 temsilci kare için en-boy oranı koruyan Bento kolaj ve CSS `object-position`.
213. **Paylaşılabilir Albüm Özet Kartları (`og:image`):** Statik HTML dışa aktarımları için başlık, tarih aralığı ve kolajlı yerel önizleme kartı.

---

## 63. Çoklu Dil ve Kültürel Takvim, Tatil ve Dini Etkinlik Zekâsı
*İlgili modüller:* `src/event_segmenter.py`, `src/cluster_planner.py`, `config.yaml` · *Rapor:* [63-kulturel-takvim-tatil-ve-dini-etkinlik-zekasi.md](notlar/63-kulturel-takvim-tatil-ve-dini-etkinlik-zekasi.md)

214. **Gregoryen, Hicri ve Ay-Güneş Takvimlerinde Hareketli Tatil Tespiti:** `holidays`, `hijridate` (*Umm al-Qura*) ve `lunardate` ile bayram ve kültürel gün eşleme.
215. **Üçlü Sinyal Füzyonuyla Yanlış Pozitif Önleme:** Tatil günü + kişi sayısı + sahne türü birleşimiyle sıradan fiş/ekran görüntüsü elemeleri.
216. **Bölgesel Okul Tatilleri ve Mevsimsel Dönem Bağlamı:** Sömestr ve yaz tatili pencerelerinin çok günlük gezi birleştirmede destekleyici bağlam olarak kullanımı.

---

## 64. Belge, Makbuz, Bilet ve Garanti Yaşam Döngüsü
*İlgili modüller:* `src/vision_analyzer.py`, `src/db_schema.py`, `src/cluster_planner.py`, `src/preview_report.py` · *Rapor:* [64-belge-makbuz-bilet-ve-garanti-yasam-dongusu.md](makaleler/64-belge-makbuz-bilet-ve-garanti-yasam-dongusu.md)

217. **Süresi Dolmuş Bilet, QR ve Geçici Yardımcı Kare Yaşam Döngüsü:** `ephemeral_ticket`, `receipt_invoice` ve `ui_screenshot` alt-türleriyle anı albümlerinden yalıtım.
218. **Fatura, Garanti ve Biletlerin Yapısal Çıkarımı:** *Donut* / *LayoutLMv3* / yerel VLM ile satıcı, tarih, tutar ve garanti süresi çıkarımı.
219. **Belgeler & Geçici Kareler Sanal Görünümü:** Web Kontrol Paneli'nde salt-okunur belge sekmesi ve süresi geçmiş bilet raporu.

---

## 65. Anı Videosu (Highlight Reel), Ken Burns ve Slayt Gösterisi Üretimi
*İlgili modüller:* `main.py`, `src/preview_report.py`, `src/cluster_planner.py` · *Rapor:* [65-ani-videosu-ken-burns-ve-slayt-gosterisi-uretimi.md](dokumanlar/65-ani-videosu-ken-burns-ve-slayt-gosterisi-uretimi.md)

220. **Yüz-Odaklı `zoompan` ve `xfade` ile Çevrimdışı MP4 Anı Videosu:** `scale=8000:-1` alt-piksel ölçeklemeyle titremesiz Ken Burns efekti.
221. **Çeşitlilik Odaklı Kare Seçimi:** Medoid + MaxMin diversity ile albümden en temsili 10–20 karenin seçilmesi.
222. **Donanım Hızlandırmalı Yerel Video Kodlama:** `h264_nvenc`, `h264_qsv` ve `h264_videotoolbox` otomatik algılama + `libx264` fallback.

---

## 66. Çoklu Çözünürlük Piramidi ve Kaba-İnce (Coarse-to-Fine) Ön-Kümeleme
*İlgili modüller:* `src/clustering.py`, `src/cluster_planner.py`, `src/embeddings.py` · *Rapor:* [66-coklu-cozunurluk-piramidi-ve-kaba-ince-on-kumeleme.md](benchmarklar/66-coklu-cozunurluk-piramidi-ve-kaba-ince-on-kumeleme.md)

223. **Kaba-İnce İki Aşamalı Mikrokümeleme:** Zaman + GPS + `dHash` ile mikrokümeler kurup yalnızca temsilciler üzerinde $O(M^2)$ semantik graf çalıştırma.
224. **İki Aşamalı MRL (Matryoshka) Getirimi:** İlk 128 boyutla hızlı aday eleme + tam boyutla (768d/3072d) yeniden sıralama.
225. **Sıfır-Kopya Vektör Tarama:** `np.frombuffer` / `np.memmap` ile SQLite `embedding_blob` toplu matris okuma.

---

## 67. Koleksiyon Boşluk Analizi ve Hikâye Tamamlama
*İlgili modüller:* `src/cluster_planner.py`, `src/event_segmenter.py`, `main.py` · *Rapor:* [67-koleksiyon-bosluk-analizi-ve-hikaye-tamamlama.md](notlar/67-koleksiyon-bosluk-analizi-ve-hikaye-tamamlama.md)

226. **Olay/Gezi Hikâyesi Eksik Aşama Tespiti (*Story Arc Completeness*):** Çok günlük gezilerde `unassigned_review` havuzuna düşen gün/alt-olay boşluklarının tespiti.
227. **Kişi ve Aile Albümlerinde Temsil Adaleti (*Representation Fairness*):** `person_coverage_ratio` ile tüm katılımcıların adil temsili.
228. **Yıllık "En İyi Anlar" (`Year-in-Review`) Şablonu:** 12 aya dengeli dağılmış, tekrar etmeyen yıllık özet albümü üretimi.

---

## 68. Yerel Ağ (LAN) Mobil Triyaj ve QR Kod Eşleştirme
*İlgili modüller:* `src/preview_report.py`, `src/templates/preview.html`, `src/templates/preview.js`, `src/job_runner.py` · *Rapor:* [68-yerel-ag-mobil-triyaj-ve-qr-eslestirme.md](dokumanlar/68-yerel-ag-mobil-triyaj-ve-qr-eslestirme.md)

229. **Sıfır-Bulut LAN Mobil Triyaj ve Geçici Bearer Token:** `--lan-mobile` ile QR kod eşleştirme ve oturum-süreli kriptografik token doğrulaması.
230. **Dokunmatik Odaklı 60 FPS Kaydırma Jestleri:** Mobil tarayıcıda sağ/sol kaydırmalı hızlı triyaj kartları.
231. **Gerçek Zamanlı Masaüstü–Mobil Senkronizasyonu:** Mobil `user_feedback` kararlarının SSE ile masaüstü arayüze anlık yansıması.

---

## 69. Kütüphane Sağlık Skoru ve Kalite Borcu (Quality Debt) Denetimi
*İlgili modüller:* `src/maintenance.py`, `src/db_schema.py`, `src/database.py`, `src/preview_report.py` · *Rapor:* [69-kutuphane-saglik-skoru-ve-kalite-borcu-denetimi.md](benchmarklar/69-kutuphane-saglik-skoru-ve-kalite-borcu-denetimi.md)

232. **Bileşik Kütüphane Sağlık Skoru (`Library Health Index`):** Albümsüz, bulanık, EXIF-eksik ve çakışan albüm oranlarından 0–100 arası tek skor.
233. **Zaman Serisi Kalite Borcu Trend Takibi:** `library_health_snapshots` tablosuyla her `scan`/`plan` sonrası sağlık trendi.
234. **Eyleme Dönüştürülebilir Bakım Reçeteleri (`doctor --health-report`):** Etki sıralı en yüksek kazançlı 3 bakım adımı.

---

## 70. Yeşil Yapay Zekâ, Karbon ve Enerji Verimli İndeksleme
*İlgili modüller:* `src/vision_analyzer.py`, `src/database.py`, `src/maintenance.py`, `src/job_runner.py` · *Rapor:* [70-yesil-yapay-zeka-karbon-ve-enerji-verimli-indeksleme.md](notlar/70-yesil-yapay-zeka-karbon-ve-enerji-verimli-indeksleme.md)

235. **Karbon-Farkındalıklı Gece Zamanlaması (`CodeCarbon`):** Şebeke karbon yoğunluğunun düşük olduğu saatlere toplu VLM/GPU indeksleme kaydırma.
236. **Sıfır-Token Ön-Eleme ile Enerji Tasarrufu:** `detect_zero_token_noise`, `RAW+JPEG` ve `3×3` paketlemenin Wh/fotoğraf etkisi.
237. **Enerji ve Kota Tasarruf Telemetrisi:** `api_usage_log` içinde `saved_api_calls` ve tahmini Wh raporlaması.

---

## 71. Yapay Zekâ Üretimi (Sentetik) Görsel Tespiti ve Anı Koruması
*İlgili modüller:* `src/contact_sheet.py`, `src/db_schema.py`, `src/cluster_planner.py`, `src/preview_report.py` · *Rapor:* [71-yapay-zeka-uretimi-sentetik-gorsel-tespiti-ve-ani-korumasi.md](makaleler/71-yapay-zeka-uretimi-sentetik-gorsel-tespiti-ve-ani-korumasi.md)

238. **Frekans (FFT) ve CLIP Özellikleriyle Sentetik Görsel Tespiti:** *Synthbuster*, *DIRE* ve *UnivFD* ile C2PA/EXIF'siz AI görsellerinin yakalanması.
239. **JPEG Sıkıştırma Dayanıklılığı:** Sosyal medya sıkıştırmasına rağmen sentetik görsel tespitinin korunması.
240. **Gerçek Anı Albümlerinden Yalıtım:** `is_synthetic_ai = 1` karelerin ayrı sanal koleksiyonda toplanması.

---

## 72. Fonetik ve Yazım Hatası Toleranslı Çoklu Dil Arama
*İlgili modüller:* `src/db_schema.py`, `src/database.py`, `src/preview_report.py`, `src/metadata_utils.py` · *Rapor:* [72-fonetik-ve-yazim-hatasi-toleransli-coklu-dil-arama.md](dokumanlar/72-fonetik-ve-yazim-hatasi-toleransli-coklu-dil-arama.md)

241. **SQLite FTS5 `trigram` + *RapidFuzz* İki Aşamalı Arama:** <5 ms'de yazım hatası toleranslı çoklu dil aday getirimi ve yeniden sıralama.
242. **Türkçe-İngilizce Karakter Katlama (`NFKD`):** `İ/ı/ş/ğ/ü/ö/ç` normalizasyonuyla diakritik kaynaklı kaçırmaları sıfırlama.
243. **Fonetik Eşleştirme (*Double Metaphone*):** Telaffuzu benzeyen kişi ve yer adları için `phonetic_key` indeksi.

---

## 73. Çoklu Bulut Bağımsızlığı, 3-2-1-1-0 Yedekleme ve `restic`/`rclone`
*İlgili modüller:* `src/maintenance.py`, `src/database.py`, `src/cluster_planner.py`, `main.py` · *Rapor:* [73-coklu-bulut-bagimsizligi-3-2-1-yedekleme-ve-rclone.md](dokumanlar/73-coklu-bulut-bagimsizligi-3-2-1-yedekleme-ve-rclone.md)

244. **3-2-1-1-0 Yedekleme ve `restic`/`rclone` Otomasyonu:** `sqlite3.Connection.backup()` anlık görüntüsü ve Object Lock destekli şifreli bulut yedekleme.
245. **Otomatik Kurtarma Tatbikatı (*Restore Drill*):** `restic check` + `PRAGMA integrity_check` ile sıfır-hata doğrulaması.
246. **Sağlayıcı-Bağımsız Taşınabilirlik:** `album_membership` ve `plan_items` yapısının Immich/iCloud/OneDrive uyumlu JSON/XMP değişim formatına aktarımı.

---

## 74. Medya Kaynak Uygulaması ve Köken (*Provenance*) Sınıflandırması
*İlgili modüller:* `src/metadata_utils.py`, `src/contact_sheet.py`, `src/cluster_planner.py` · *Rapor:* [74-medya-kaynak-uygulamasi-ve-koken-siniflandirmasi.md](notlar/74-medya-kaynak-uygulamasi-ve-koken-siniflandirmasi.md)

247. **Dosya Adı ve EXIF İmzalarıyla Kaynak Tespiti:** `camera_original`, `whatsapp_compressed` ve `downloaded_media` ayrımı.
248. **Kamera Orijinali Önceliklendirmesi:** Albüm kapağı ve burst seçiminde sıkıştırılmış WhatsApp kopyaları yerine kamera orijinaline öncelik.
249. **Çıkartma/Meme Ayıklama:** 512×512 WebP çıkartmaların ve şeffaf PNG'lerin anı albümlerinden dışlanması.

---

## 75. Video Bölümleme, Otomatik Altyazı ve Filmstrip Önizleme
*İlgili modüller:* `src/vision_analyzer.py`, `src/preview_report.py`, `src/db_schema.py` · *Rapor:* [75-video-bolumleme-otomatik-altyazi-ve-sesli-anlatim.md](makaleler/75-video-bolumleme-otomatik-altyazi-ve-sesli-anlatim.md)

250. **`PySceneDetect` Sahne Değişimi Bölümleme:** Uzun videolarda her sahneden 1 temsili anahtar kare seçimi.
251. **`faster-whisper` WebVTT Altyazı İndeksleme:** Video içi konuşmaların `photos_fts` üzerinden aranabilir hale getirilmesi.
252. **Sprite Sheet ve `#xywh=` WebVTT Hover Önizleme:** Web Kontrol Paneli'nde `160×90` filmstrip şeridiyle anlık zaman çubuğu önizlemesi.

---

## 76. Sadık Albüm Başlığı Üretimi ve Çok Modlu Halüsinasyon Önleme
*İlgili modüller:* `src/cluster_planner.py`, `src/safety.py`, `src/vision_analyzer.py`, `src/models.py` · *Rapor:* [76-sadik-album-basligi-uretimi-ve-halusinasyon-onleme.md](makaleler/76-sadik-album-basligi-uretimi-ve-halusinasyon-onleme.md)

253. **Çok Modlu Halüsinasyon Tespiti ve Sadakat (Faithfulness) Doğrulaması:** *CHAIR*, *POPE*, *FaithScore*, *HallusionBench* ve *VCD* bulgularıyla albüm başlıklarının yalnızca küme kanıtlarına dayanmasını sağlayan deterministik sadakat doğrulayıcısı.
254. **Özgüllük vs. Genellik Dengesi ve Aşırı Genel Başlık Bastırma:** *CLIPScore* ve küme centroid ayırt edicilik marjı ($\text{sim}(t, c_i) - \max_{j \neq i}\text{sim}(t, c_j)$) ile genel/çakışan başlıkların elenmesi.
255. **Deterministik Çok Dilli Başlık Kalite Kapısı (TR/EN):** `validate_thematic_album_title` tarih yasağına ek olarak `OfflineGeoResolver` destekli kanıtsız yer adı (toponim) halüsinasyon kalkanı ve dil tutarlılığı kontrolü.

---

## 77. Uzun-Kuyruk Dağılımı ve Mikro-Küme Konsolidasyonu
*İlgili modüller:* `src/cluster_planner.py`, `src/clustering.py`, `src/event_segmenter.py`, `src/db_schema.py` · *Rapor:* [77-uzun-kuyruk-dagilimi-ve-mikro-kume-konsolidasyonu.md](makaleler/77-uzun-kuyruk-dagilimi-ve-mikro-kume-konsolidasyonu.md)

256. **Kişisel Fotoğraf Arşivlerinde Uzun-Kuyruk (Long-Tail) Dağılımı:** *OLTR*, *GCD*, *P²OT* ve *ROLSSL* çerçeveleriyle kuyruk-farkındalıklı minimum albüm boyutu ve aşamalı yüksek-güven atama.
257. **Hiyerarşik Çatı (Umbrella) Konsolidasyonu ve Semantik Birleştirme:** Yetim mikro-kümelerin (`M_i`) aynı `primary_domain` ve `cannot_link` kısıtları altında ikincil agglomerative birleştirme ile çatı albümlerine terfisi.
258. **Artımlı Birikim (Accumulation Buffer) ve Gecikmeli Albüm Mezuniyeti:** *BIRCH* `partial_fit` yaklaşımıyla `pending_micro_clusters` birikim tamponu ve Web Kontrol Paneli'nde "Biriken Anılar" rozeti.

---

## 78. Yerel Web Kontrol Paneli Güvenliği ve API Sertleştirme
*İlgili modüller:* `src/preview_report.py`, `src/job_runner.py`, `src/templates/preview.*`, `src/db_schema.py` · *Rapor:* [78-yerel-web-kontrol-paneli-guvenligi-ve-api-sertlestirme.md](dokumanlar/78-yerel-web-kontrol-paneli-guvenligi-ve-api-sertlestirme.md)

259. **Loopback (`127.0.0.1`) Sunucularda DNS Rebinding ve `Host` Başlığı Doğrulaması:** *WICG Private Network Access* (§5.3–5.4) doğrultusunda katı `Host` allowlist kapısı (`127.0.0.1:<port>`, `localhost:<port>`).
260. **Oturum-İçi CSRF Token, `Sec-Fetch-Site` ve `/api/jobs/run` Yetki Koruması:** *OWASP CSRF* ve *W3C Fetch Metadata* uyumlu 4 katmanlı CSRF kalkanı (`Sec-Fetch-Site`, `Origin`, `Content-Type: application/json`, `X-CSRF-Token`) ve tek-kullanımlık `execute` onay jetonu.
261. **Yerel Sunucu Güvenlik Başlıkları ve Yürütme Denetim İzi:** *OWASP HTTP Headers* (`CSP`, `X-Frame-Options: DENY`, `nosniff`, `CORP: same-origin`, `Referrer-Policy`) ve kalıcı yerel `ui_audit_log` tablosu.

---

## 79. SQLite 200K+ Sorgu Planı Optimizasyonu, FTS5 Hibrit Sıralama ve Göç Güvenliği
*İlgili modüller:* `src/database.py`, `src/db_schema.py`, `src/preview_report.py`, `src/maintenance.py` · *Rapor:* [79-sqlite-200k-sorgu-plani-fts5-ve-goc-guvenligi.md](dokumanlar/79-sqlite-200k-sorgu-plani-fts5-ve-goc-guvenligi.md)

262. **200K+ Ölçekte Örtücü (Covering) İndeksler ve `PRAGMA optimize`:** Bileşik/örtücü indeksler, `EXPLAIN QUERY PLAN` regresyon testleri ve bağlantı `busy_timeout`/`temp_store`/`optimize` profili.
263. **Harici İçerikli (External Content) FTS5 ve Artımlı İndeks Bakımı:** Metin kopyalamadan `vision_fts` (`unicode61 remove_diacritics 2`) + tetikleyici senkronu ve artımlı `merge` / `integrity-check`.
264. **`PRAGMA user_version` Kapılı Tek-Seferlik Göç ve 12 Adımlı Şema Güvenliği:** Her açılışta tekrarlanan `UPDATE photos` tam taramalarının sürüm kapısıyla önlenmesi ve `PRAGMA foreign_key_check` göç prosedürü.

---

## 80. Çok Modlu Görsel Prompt Enjeksiyonu ve OCR Güvenliği
*İlgili modüller:* `src/vision_analyzer.py`, `src/contact_sheet.py`, `src/safety.py`, `tests/` · *Rapor:* [80-cok-modlu-gorsel-prompt-enjeksiyonu-ve-ocr-guvenligi.md](benchmarklar/80-cok-modlu-gorsel-prompt-enjeksiyonu-ve-ocr-guvenligi.md)

265. **Dolaylı Görsel ve Tipografik Prompt Enjeksiyonu Vektörleri:** *Bagdasaryan vd.*, *FigStep* ve *OWASP LLM01:2025* doğrultusunda 3×3 contact-sheet cross-cell poisoning dedektörü ve güvenilmez medya trust-tier izolasyonu.
266. **Metaveri İpuçlarında Spotlighting ve Sınır İzolasyonu:** `sanitize_hint_text` kontrol karakteri/uzunluk sertleştirmesi, *Spotlighting* sınır etiketleri ve `matched_existing_album` kapalı-liste zorunluluğu.
267. **Çevrimdışı Karşıt-Örnek (Adversarial) Prompt Enjeksiyon Test Paketi:** Sıfır canlı API ile çok satırlı metaveri, sahte albüm adı ve cross-cell çökme senaryolarının `pytest` doğrulaması.

---

## 81. Çevrimdışı Altın-Set Değerlendirme ve Regresyon Kapıları
*İlgili modüller:* `tests/test_phase6_benchmark_and_hygiene.py`, `src/maintenance.py`, `src/clustering.py`, `.github/workflows/ci.yml` · *Rapor:* [81-cevrimdisi-altin-set-degerlendirme-ve-regresyon-kapilari.md](benchmarklar/81-cevrimdisi-altin-set-degerlendirme-ve-regresyon-kapilari.md)

268. **Şans-Düzeltmeli ve Hata-Ayrıştırıcı Kümeleme Metrik Paketi:** *V-Measure*, *AMI* (Vinh vd. 2010), *ARI*, *FMI* ve *Coverage* metrikleriyle 4-profilli deterministik altın-set kıyaslaması.
269. **Pertürbasyon ve Artımlı Küme Kararlılığı (Clustering Stability):** *von Luxburg (2010)* çerçevesiyle `compare-plans` `stability_ari`, sıra-değişmezlik (`shuffle`) ve %90→%100 artımlı kararlılık testleri.
270. **Sıfır Canlı API'li CI Regresyon Kapıları ve `eval-offline` Komutu:** `baseline_metrics.json` tabanlı $\Delta \le 0.02$ kalite düşüşü kilidi ve çok-algoritmalı çevrimdışı kıyaslama raporu.

---

## 82. Tekrarlayan Yaşam Olayları ve Mevsimsellik Örüntü Madenciliği
*İlgili modüller:* `src/event_segmenter.py`, `src/cluster_planner.py`, `src/clustering.py`, `src/safety.py` · *Rapor:* [82-tekrarlayan-yasam-olaylari-ve-mevsimsellik-oruntu-madenciligi.md](makaleler/82-tekrarlayan-yasam-olaylari-ve-mevsimsellik-oruntu-madenciligi.md)

271. **Seyrek ve Patlamalı (Burst) Fotoğraf Akışlarında Olay Modellemesi:** *Stopwatch HMM* (*Bossard vd., ICCV 2013*) ve çok-yıllı `distinct_years` / `distinct_moments` arketip sinyalleri.
272. **Dairesel İstatistik (*Von Mises*) ile Mevsimsellik ve Yıllık Döngü Tespiti:** Yıllık dairesel yoğunlaşma ($\bar{R}$) ile aynı haftada tekrarlanan kutlamaların tarihsiz tematik çatıda birleştirilmesi.
273. **Yaşam Dönemi Sınırları (*PELT*) ve Tarihsiz Tematik Çatı Dengesi:** $O(N)$ *PELT* değişim noktası tespitiyle taşınma/evre sınırlarının keskinleştirilmesi ve `validate_thematic_album_title` regresyon testi.

---

## 83. Küçük VLM Damıtma ve Hibrit Bulut–Yerel Yönlendirme
*İlgili modüller:* `src/vision_analyzer.py`, `src/embeddings.py`, `src/cluster_planner.py`, `config.yaml` · *Rapor:* [83-kucuk-vlm-damitma-ve-hibrit-bulut-yerel-yonlendirme.md](notlar/83-kucuk-vlm-damitma-ve-hibrit-bulut-yerel-yonlendirme.md)

274. **Ultra-Hafif Çok Modlu Modeller (`SmolVLM` ve `MobileCLIP`):** `<1 GB` bellekli çevrimdışı VLM ve 2,3× hızlı opsiyonel ONNX sıfır-token ön-sınıflandırıcı.
275. **Kalite-Farkındalıklı Hibrit Bulut–Yerel Yönlendirme (*Hybrid LLM*):** `vision.hybrid_router_threshold` ile kolay kareleri yerelde çözüp bulut VLM çağrılarını %30–40 azaltma.
276. **Kullanıcı Kütüphanesine Özgü Yerel Bilgi Damıtma (*Personal Distillation*):** `vision_analyses` + `user_feedback` etiketlerinden `scikit-learn` CPU öğrenci sınıflandırıcı eğitimi ve `precision >= 0.95` holdout denetimi.

---

## 84. Karar Yorgunluğu ve Progresif Açıklama Triyaj UX
*İlgili modüller:* `src/templates/preview.html`, `src/templates/preview.js`, `src/templates/preview.css`, `src/preview_report.py` · *Rapor:* [84-karar-yorgunlugu-ve-progresif-aciklama-triyaj-ux.md](notlar/84-karar-yorgunlugu-ve-progresif-aciklama-triyaj-ux.md)

277. **İçsel vs. Dışsal Bilişsel Yük ve Seçim Aşırı Yükü:** Top-3 semantik önerili albüm taşıma seçicisi ve 2-seviyeli kart dışsal yük temizliği.
278. **Progresif ve Aşamalı Açıklama (*Progressive vs. Staged Disclosure*):** 3 adımlı "Hızlı Triyaj" (Staged Focus) akışıyla dikkati yeni başlıklara ve düşük güvenli %10–20 kareye odaklama.
279. **İnsan–Yapay Zekâ Etkileşim İlkeleri (*ACM CHI 2019*):** `user_feedback` öğrenme geri bildirim bandı, tek tuşlu Lightbox triyajı (`A`/`X`/`M`/`→`) ve `localStorage` otomatik taslak kurtarma.

---

## 85. Hiyerarşik Taksonomi Evrimi ve Kullanıcı-Tanımlı Ontoloji
*İlgili modüller:* `src/models.py`, `src/vision_analyzer.py`, `src/cluster_planner.py`, `src/config.py`, `config.yaml` · *Rapor:* [85-hiyerarsik-taksonomi-evrimi-ve-kullanici-tanimli-ontoloji.md](makaleler/85-hiyerarsik-taksonomi-evrimi-ve-kullanici-tanimli-ontoloji.md)

280. **Öz-Denetimli Taksonomi Genişletme ve LLM Tabanlı Taksonomi Üretimi:** *TaxoExpan* ve *TnT-LLM* ile `other`/`hobby_tech` özetlerinden iki aşamalı kişisel alt-taksonomi keşfi.
281. **W3C SKOS Veri Modeli ile Kullanıcı-Tanımlı Kişisel Ontoloji:** `prefLabel`/`altLabel`/`broader` uyumlu isteğe bağlı `taxonomy.yaml` ve eş anlamlı genişletmeli eşleştirme.
282. **IPTC Photo Metadata 2025.1 Kontrollü Sözlük Taşınabilirliği:** 13 `PrimaryDomain` → IPTC `CV-Term`/XMP eşleme ve çevrimdışı SKOS S14 bütünlük doğrulaması.

---

## 86. Yapısal Günlükleme ve Gizlilik-Temiz Yerel Telemetri
*İlgili modüller:* `src/executor.py`, `src/job_runner.py`, `src/maintenance.py`, `src/database.py`, `src/vision_analyzer.py` · *Rapor:* [86-yapisal-gunlukleme-ve-gizlilik-temiz-yerel-telemetri.md](dokumanlar/86-yapisal-gunlukleme-ve-gizlilik-temiz-yerel-telemetri.md)

283. **JSONL Yapısal Günlükleme ve Log Injection (CWE-93/117) Koruması:** *OWASP Logging* ve *OpenTelemetry Logs Data Model* uyumlu standart kütüphane JSONL günlükleyici.
284. **Merkezi PII / Sır Redaksiyon Filtresi ve Gizlilik Kalkanı:** `PrivacyRedactionFilter` (`logging.Filter`) ile API anahtarı, token, e-posta ve yerel kullanıcı yollarının maskelenmesi + `contextvars` `run_id` korelasyonu.
285. **Sınırlı Disk Kullanımı, Döndürme (Rotation) ve Yerel Telemetri:** `RotatingFileHandler` + `gzip` arşivleme, 30 günlük `cleanup` saklama ve sıfır-dış-ağ `status --verbose` performans özeti.

---

## 87. Eşzamanlılık Kilitleri ve Kesinti-Dayanıklı Checkpoint Mimarisi
*İlgili modüller:* `src/executor.py`, `src/job_runner.py`, `src/preview_report.py`, `src/database.py`, `src/cluster_planner.py` · *Rapor:* [87-eszamanlilik-kilitleri-ve-kesinti-dayanikli-checkpoint-mimarisi.md](dokumanlar/87-eszamanlilik-kilitleri-ve-kesinti-dayanikli-checkpoint-mimarisi.md)

286. **Süreçler Arası (Cross-Process) İş Kilidi ve `BEGIN IMMEDIATE`:** Çapraz-platform çekirdek kilidi (`data/.pipeline.lock`) ve `SQLITE_BUSY` deadlock önleyen `BEGIN IMMEDIATE` yazma bağlamı.
287. **Windows / POSIX Atomik Dosya Yazımı ve `fsync` Dayanıklılığı:** `flush` + `os.fsync` + Windows `PermissionError` yeniden denemeli `atomic_write_text` yardımcısı.
288. **Kesinti-Dayanıklı (Crash-Consistent) Faz 4 Checkpoint Mimarisi:** `SIGINT`/`SIGTERM` zarif durdurma (mevcut parti drain + checkpoint) ve `doctor` hot-WAL/kilit/checkpoint denetimi.
