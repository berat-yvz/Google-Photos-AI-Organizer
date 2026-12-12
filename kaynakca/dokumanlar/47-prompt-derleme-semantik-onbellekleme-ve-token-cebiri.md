# Domain 47: Prompt Derleme, Semantik Önbellekleme ve Token Cebiri

> **Kapsam:** Tekrarlayan LLM hakemlik (`judge_borderline_matches`) ve küme isimlendirme (`name_umbrella_clusters`) çağrıları için semantik önbellekleme; Gemini/OpenAI örtük bağlam önbelleklemesini (implicit context caching) maksimize eden deterministik prompt kanonikleştirme; ve 500+ mevcut albüme sahip kullanıcılarda bağlam/TPM bütçesini aşmadan en alakalı albümleri seçip sıkıştıran token-bütçesi sırt çantası (knapsack) paketleme teknikleri.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Tekrarlayan LLM Çağrıları için Semantik Önbellekleme ve Yanlış Pozitif Kalibrasyonu

Üretim ortamındaki LLM boru hatlarında, birbirine anlamsal olarak çok yakın veya tekrarlayan sorguların her seferinde modele gönderilmesi hem maliyet hem de gecikme (latency) açısından en büyük darboğazlardan biridir. **GPTCache** (Bang, ACL NLP-OSS 2023), geleneksel tam-eşleşme (exact-match) önbelleklerinin ötesine geçerek gömme vektörleri (embeddings) ve vektör benzerliği üzerinden çalışan açık kaynaklı bir semantik önbellek mimarisi sunar.

#### Çift Katmanlı SQLite + Vektör Mimari Deseni
Yerel (local-first) Python uygulamalarında semantik önbellek, harici bir vektör veritabanı sunucusu gerektirmeden iki bileşenle kurulabilir:
1. **Skaler/İlişkisel Katman (SQLite):** Orijinal girdi metnini (veya kanonikleştirilmiş JSON yükünü), model adını, prompt şema sürümünü, üretilen yapılandırılmış JSON yanıtını (`verdict`, `reason`, `album_title`), zaman damgasını ve TTL bilgisini saklar.
2. **Vektör İndeks Katmanı (`sqlite-vec` / FAISS):** Gömme vektörlerini `float32` veya `int8` formatında tutarak kosinüs benzerliği ($\cos(\theta) = \frac{A \cdot B}{\|A\|\|B\|}$) veya L2 mesafesi üzerinden en yakın $k$ adayı getirir. `sqlite-vec` eklentisi, vektör aramasını doğrudan mevcut SQLite veritabanı dosyasının içine gömerek operasyonel karmaşıklığı sıfıra indirir.

#### Eşik Kalibrasyonu ve Yanlış Pozitif (False Positive) Önleme
Ham kosinüs benzerliği eşiklerine körü körüne güvenmek, yüksek riskli **semantik çarpışmalara (false positives)** yol açar. İki girdi vektör uzayında birbirine yakın görünse bile tek bir varlık adı, sayı veya olumsuzluk eki nedeniyle tamamen farklı kararlar gerektirebilir:
- **Kalibrasyon vs. Sıralama Ayrımı:** *Closing the Calibration Gap in Semantic Caching* (arXiv:2606.19719), semantik önbelleklemenin bir sıralama (ranking) değil bir **kalibrasyon** problemi olduğunu gösterir. PR-AUC skoru yüksek olan gömme modelleri bile sabit bir karar eşiğinde operasyonel olarak başarısız olabilir; bu nedenle *Precision–Cache Hit Ratio (P-CHR)* ve *Calibration Retention Rate (CRR)* metrikleri ile canlı eşik doğrulaması yapılmalıdır.
- **Gri Bölge (Gray-Zone) Doğrulaması:** *vCache: Verified Semantic Prompt Caching* (arXiv:2502.03771) ve *CacheVerifier* çalışmaları, tek bir küresel benzerlik eşiği kullanıldığında %11–%34 oranında hatalı önbellek isabeti oluşabildiğini ortaya koyar. Çözüm olarak **iki aşamalı doğrulama** önerilir:
  1. **Sert Eşikler (Hard-Hit vs. Miss):** Çok yüksek benzerlik (ör. $\ge 0.96$) ve aynı yapısal anahtarlar (ör. aynı `album_id`, aynı `mobility_state`) varsa doğrudan önbellekten dön; düşük benzerlikte ($< 0.82$) doğrudan LLM'e git.
  2. **Sözlüksel / Yapısal Koruma Filtresi (Lexical Guardrail):** Gri bölgede ($0.82 \le s < 0.96$) bulunan adaylarda kritik alanlar (albüm başlığı, kişi adları, coğrafi konum, dosya kaynağı) üzerinde tam eşleşme veya Jaro-Winkler / token örtüşme kontrolü uygulanmadan önbellek yanıtı kabul edilmemelidir.
  3. **Şema ve Model Versiyonlama:** Önbellek anahtarına mutlaka `system_instruction_hash`, `response_schema_hash` ve `model_name` dahil edilmelidir; aksi halde prompt veya şema güncellendiğinde bayat (stale) kararlar servis edilir.

---

### 1.2. Örtük Bağlam Önbelleklemesi için Deterministik Prompt Kanonikleştirme

Modern LLM sağlayıcıları (Google Gemini ve OpenAI), ardışık istekler aynı token ön ekini (prefix) paylaştığında KV-cache tensörlerini yeniden kullanarak hem giriş token maliyetini %90–%95 düşürür hem de Time-To-First-Token (TTFT) gecikmesini azaltır. Akademik tarafta **Prompt Cache** (Gim et al., arXiv:2311.04934) modüler dikkat durumlarının şema tabanlı yeniden kullanımını, **SGLang / RadixAttention** (Zheng et al., arXiv:2312.07104) ise KV önbelleğini bir radix ağacı (sıkıştırılmış ön ek ağacı) üzerinde LRU tahliyesiyle yöneterek çoklu çağrılarda otomatik ön ek paylaşımını formalize etmiştir.

#### Sağlayıcı Eşikleri ve Mekanikleri
- **Google Gemini Örtük Bağlam Önbelleklemesi (Implicit Context Caching):** Gemini 2.5 ve üzeri modellerde varsayılan olarak etkindir. Paylaşılan ön ek minimum token tabanını aştığında otomatik devreye girer:
  - **Gemini 2.5 Flash / Pro:** Minimum **2.048 token** ön ek gerektirir; önbellek isabetinde **%90 giriş token indirimi** sağlar.
  - **Gemini 3 / 4 serisi:** Minimum **4.096 token** ön ek gerektirir; **%90–%95** arası indirim sunar.
  - Başarılı isabetler yanıttaki `usage_metadata.cached_content_token_count` alanı üzerinden doğrulanabilir.
- **OpenAI Otomatik Prompt Önbelleklemesi:** Minimum **1.024 token** uzunluğundaki statik ön eklerde 128 token'lık bloklar halinde tam token-token eşleşmesi arar.

#### Altın Kural: "Statik İlk, Dinamik Son" (Static First, Dynamic Last)
Ön ek önbelleklemesi ilk token'dan itibaren kesintisiz eşleşme gerektirir. **İki istek arasında farklılaşan ilk token, ondan sonra gelen tüm bağlamın önbelleğini geçersiz kılar.**
1. **Mutlak Sıralama Hiyerarşisi:**
   - **Katman 1 (En Baş):** `system_instruction` ve JSON `response_schema` tanımları.
   - **Katman 2 (Statik/Yarı-Statik Referans):** Mevcut albüm kataloğu (`existing_albums`), taksonomi kuralları ve few-shot örnekler.
   - **Katman 3 (Dinamik/Değişken İçerik — En Son):** Zaman damgaları, görsel baytları (`img_part`), hücre ipuçları (`hints_block`) ve parti (batch) öğeleri.
2. **Kanonik Serileştirme Kuralları:**
   - **Sözlük Anahtarı Sıralaması:** Tüm JSON yükleri `json.dumps(..., ensure_ascii=False, sort_keys=True, separators=(",", ":"))` (veya tutarlı girintileme) ile serileştirilmelidir.
   - **Kararlı Liste Sıralaması:** Katalog öğeleri veritabanından rastgele veya `item_count` gibi sık değişen bir metrikle değil, kararlı bir anahtar (ör. `album_id` veya normalize edilmiş `title.casefold()`) ile sıralanmalıdır.
   - **Multimodal Sıra Tuzağı:** Eğer görsel parçası (`img_part`) `contents` listesinde metin kataloğundan **önce** verilirse (`[img_part, prompt]`), her görsel farklı olduğu için ön ek hemen 1. görsel token'ında kırılır ve albüm kataloğu hiçbir zaman önbelleklenmez! Katalog `system_instruction` içine veya `[static_catalog_prompt, img_part, dynamic_hints_prompt]` sırasıyla görselin önüne alınmalıdır.

---

### 1.3. Büyük Mevcut Albüm Katalogları için Token-Bütçesi Sırt Çantası (Knapsack) Paketleme

Bir kullanıcının 500+ mevcut albümü olduğunda, tüm albüm listesini ve özetlerini her `analyze_contact_sheet` veya `name_umbrella_clusters` çağrısına koymak iki ciddi soruna yol açar:
1. **TPM ve Maliyet Patlaması:** 500 albüm × ~30 token = çağrı başına ~15.000 giriş token'ı; 1.000 contact-sheet çağrısında yalnızca katalog tekrarı 15M token'a ulaşır.
2. **Ortada Kaybolma (Lost in the Middle) Etkisi:** Liu et al. (*Lost in the Middle: How Language Models Use Long Contexts*, TACL 2023, arXiv:2307.03172), LLM'lerin bağlamın en başındaki (primacy bias) ve en sonundaki (recency bias) bilgilere çok iyi odaklanırken ortadaki uzun katalog öğelerini gözden kaçırdığını kanıtlamıştır.

#### 0-1 Sırt Çantası (Knapsack) Formülasyonu
Katalog seçimini kör bir `[:K]` kesmesi yerine bir **0-1 Knapsack (Sırt Çantası) Problemi** olarak modellemek, sabit bir token bütçesi ($W$) altında toplam alaka değerini maksimize eder (bkz. *SEER: A Knapsack approach to Exemplar Selection*, Tonglet et al., EMNLP / arXiv:2310.06675):

$$\max \sum_{i=1}^{N} v_i x_i \quad \text{kısıt:} \quad \sum_{i=1}^{N} w_i x_i \le W, \quad x_i \in \{0, 1\}$$

- **$x_i$:** $i$. albümün prompt'a dahil edilip edilmeyeceği.
- **$v_i$ (Değer / Alaka Puanı):** Mevcut batch'teki fotoğrafların coğrafi konum (`geo_city`, `geo_country`), kişi (`people_hint`), tarih/mobilite (`mobility_state`) ve gömme benzerliği ile $i$. albüm arasındaki birleşik alaka skoru.
- **$w_i$ (Ağırlık / Token Maliyeti):** Albüm satırının token uzunluğu (tam özetli satır vs. başlıksız sıkıştırılmış satır).
- **$W$ (Token Bütçesi):** $\text{Hedef Bütçe} - (\text{Sistem Promptu} + \text{Görsel/Batch Tokenları} + \text{Çıktı Rezervi})$.

#### Çok Aşamalı Paketleme ve Sıkıştırma Hattı
1. **Değer-Yoğunluğu Açgözlü Seçimi veya Çoklu-Seçimli Sırt Çantası (MCKP):** Her albüm için iki temsil düzeyi tanımlanabilir: *Tam* (başlık + özet, yüksek $w_i$) ve *Özetlenmiş/Minimal* (sadece başlık + öğe sayısı, düşük $w_i$). Yüksek alaka skorlu ($v_i$) top-20 albüm tam özetiyle, orta alaka skorlu sonraki 50 albüm minimal formatta paketlenir; alakasız 430 albüm ise prompt'tan çıkarılır.
2. **Önbellek-Dostu Hibrit Bölme (Prefix-Safe Knapsack):** Eğer her batch için katalog tamamen yeniden sıralanırsa örtük önbellek (Section 1.2) bozulur! Bunu önlemek için katalog iki bölgeye ayrılır:
   - **Sabit Çekirdek Katalog (Prefix — %70 bütçe):** Kullanıcının en büyük/en sık eşleşen Top-N ana albümü, deterministik sırada `system_instruction` veya ilk metin bloğunda sabit tutulur (yüksek önbellek isabeti).
   - **Dinamik Batch Adayları (Suffix — %30 bütçe):** Yalnızca mevcut batch'teki fotoğraf ipuçlarına göre Knapsack ile seçilen niş/uydu albümler dinamik bloğun sonuna eklenir.
3. **Konum-Duyarlı Yerleşim ve Metin Sıkıştırma:** *LLMLingua* (Jiang et al., EMNLP 2023, arXiv:2310.05736) ve *LongLLMLingua* (ACL 2024, arXiv:2310.06839) yaklaşımlarından esinlenerek, albüm özetlerindeki dolgu kelimeleri ayıklanır (kuru anahtar-değer etiketleri: `yer=Kapadokya, tema=balon`) ve en yüksek skorlu adaylar bloğun en başına/sonuna yerleştirilerek *Lost in the Middle* etkisi azaltılır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Doğrudan incelenen kod noktaları üzerinden tespit edilen somut iyileştirme fırsatları şunlardır:

1. **`src/vision_analyzer.py` — `_format_existing_albums_prompt` (satır 381–391) ve `analyze_contact_sheet` / `analyze_single_photo` (satır 601–667):**
   - **Ön Ek Sırası Sorunu:** `analyze_contact_sheet` ve `analyze_single_photo` içinde `_call_structured(contents=[img_part, prompt], system_instruction=...)` çağrısı yapılıyor. `img_part` (her çağrıda benzersiz olan JPEG baytları) `contents` listesinin ilk elemanı olduğu ve `albums_block` `prompt` içinde kaldığı için, Gemini'nin örtük bağlam önbelleklemesi yalnızca `system_instruction` ile sınırlı kalıyor; büyük `existing_albums` kataloğu her çağrıda önbellek dışı (uncached) yeniden işleniyor.
   - **Kanonik Sıralama Eksikliği:** `_format_existing_albums_prompt` albümleri kendisine gelen liste sırasıyla basıyor ve `item_count` değerini her satıra yazıyor (`({alb['item_count']} öğe)`). Albüm sayısı veya sıra ufak bir değişiklik gösterdiğinde tüm ön ek önbelleği bozuluyor.
   - **Büyük Katalog Sınırı Yok:** 500+ albüm durumunda `_format_existing_albums_prompt` tüm albümleri koşulsuz olarak metne döküyor; token bütçesi veya Knapsack seçimi bulunmuyor.

2. **`src/cluster_planner.py` — `name_umbrella_clusters` (satır 412–440):**
   - `existing_titles` ve `cluster_briefs` doğrudan `json.dumps(..., ensure_ascii=False, indent=2)` ile serileştiriliyor; `sort_keys=True` kullanılmadığı için sözlük anahtar sırası veya küme sırası değiştiğinde ön ek eşleşmesi bozuluyor.
   - Tekrarlayan çalıştırmalarda benzer küme özetleri için yerel bir semantik/kanonik önbellek katmanı yok.

3. **`src/cluster_planner.py` — `judge_borderline_matches` (satır 442–488):**
   - `pairs` listesi `batch_size=25` parçalar halinde LLM hakeme gönderiliyor. Fotoğraf ve aday albüm çiftleri artımlı (incremental) taramalarda tekrar ortaya çıktığında daha önce verilmiş hakem kararları SQLite'tan önbelleklenmeden yeniden soruluyor.
   - `chunk` serileştirmesinde `sort_keys=True` bulunmuyor ve çiftler içinde deterministik bir sıralama (`pair_id` veya `(media_key, album_id)`) zorunlu kılınmıyor.

---

## 3. P0 / P1 / P2 Önerileri

| Öncelik | Öneri | Hedef Modül / Fonksiyon | Beklenen Etki |
| :--- | :--- | :--- | :--- |
| **P0** | **Multimodal Ön Ek Sırasını Düzeltme ve Deterministik Kanonikleştirme:** `analyze_contact_sheet` ve `analyze_single_photo` içinde statik `albums_block` içeriğini `system_instruction` bloğunun sonuna veya `[static_albums_part, img_part, dynamic_hints_part]` sırasıyla görselin **önüne** taşıyın. `_format_existing_albums_prompt` içinde albümleri kararlı bir anahtara (`title.casefold()`) göre sıralayın; `name_umbrella_clusters` ve `judge_borderline_matches` içindeki tüm `json.dumps` çağrılarına `sort_keys=True` ekleyin. | `src/vision_analyzer.py` (`_format_existing_albums_prompt`, `analyze_contact_sheet`, `analyze_single_photo`), `src/cluster_planner.py` | Gemini 2.5+ örtük bağlam önbelleklemesi (`cached_content_token_count`) aktifleşir; giriş token maliyetinde %50–%90 tasarruf sağlanır. |
| **P1** | **SQLite Tabanlı Hakem ve Küme İsimlendirme Önbelleği (Tam + Kalibreli Semantik):** `judge_borderline_matches` ve `name_umbrella_clusters` için SQLite içinde `llm_decision_cache` tablosu ekleyin. Önbellek anahtarına `model_name`, `prompt_hash`, `schema_hash` ve kanonik girdi hash'ini koyun; benzerlik tabanlı eşleşmelerde sıkı kosinüs eşiği ($\ge 0.94$) + albüm/varlık adı sözlüksel koruma filtresi (lexical guardrail) uygulayın. | `src/cluster_planner.py` (`judge_borderline_matches`, `name_umbrella_clusters`), `src/database.py` | Artımlı çalıştırmalarda hakem LLM ve isimlendirme çağrılarını %60–%85 azaltır; yanlış pozitifleri önler. |
| **P2** | **500+ Albüm için Hibrit Knapsack Katalog Paketleyici:** Mevcut albüm sayısı eşiği (ör. >100 albüm) aşıldığında, `existing_albums` listesini ikiye bölün: (1) Önbellek dostu sabit Top-K çekirdek katalog (en yüksek öğe sayısına veya geçmiş eşleşme sıklığına sahip albümler, deterministik sıra), (2) Batch ipuçlarına (`geo_city`, `people_hint`, `mobility_state`) göre 0-1 Knapsack / değer-yoğunluğu ($v_i / w_i$) ile seçilen dinamik aday albümler. Özetleri yoğun anahtar-değer biçimine sıkıştırın. | `src/vision_analyzer.py` (`_format_existing_albums_prompt`) | 500+ albümlü arşivlerde TPM taşmasını önler, *Lost in the Middle* kaynaklı yanlış sınıflandırmaları azaltır. |

---

## 4. Kaynaklar ve Referanslar

| Başlık / Kaynak | Yazar / Kurum | Yıl | URL |
| :--- | :--- | :--- | :--- |
| **GPTCache: An Open-Source Semantic Cache for LLM Applications Enabling Faster Answers and Cost Savings** | Fu Bang (Zilliz, ACL NLP-OSS) | 2023 | https://github.com/zilliztech/GPTCache |
| **Closing the Calibration Gap in Semantic Caching** | arXiv:2606.19719 | 2026 | https://arxiv.org/abs/2606.19719 |
| **vCache: Verified Semantic Prompt Caching** | arXiv:2502.03771 | 2025 | https://arxiv.org/abs/2502.03771 |
| **sqlite-vec: A vector search SQLite extension** | Alex Garcia (`asg017`) | 2024 | https://github.com/asg017/sqlite-vec |
| **Gemini API — Context Caching (Implicit & Explicit Caching)** | Google AI for Developers | 2025 | https://ai.google.dev/gemini-api/docs/caching |
| **OpenAI Platform — Prompt Caching Guide** | OpenAI | 2024 | https://platform.openai.com/docs/guides/prompt-caching |
| **Prompt Cache: Modular Attention Reuse for Low-Latency Inference** | In Gim et al. (arXiv:2311.04934) | 2023 | https://arxiv.org/abs/2311.04934 |
| **Efficiently Programming Large Language Models using SGLang (RadixAttention)** | Lianmin Zheng et al. (arXiv:2312.07104) | 2023 | https://arxiv.org/abs/2312.07104 |
| **Lost in the Middle: How Language Models Use Long Contexts** | Nelson F. Liu et al. (TACL, arXiv:2307.03172) | 2023 | https://arxiv.org/abs/2307.03172 |
| **LLMLingua: Compressing Prompts for Accelerated Inference of Large Language Models** | Huiqiang Jiang et al. (EMNLP, arXiv:2310.05736) | 2023 | https://arxiv.org/abs/2310.05736 |
| **LongLLMLingua: Accelerating and Enhancing LLMs in Long Context Scenarios via Prompt Compression** | Huiqiang Jiang et al. (ACL, arXiv:2310.06839) | 2024 | https://arxiv.org/abs/2310.06839 |
| **SEER: A Knapsack approach to Exemplar Selection for In-Context HybridQA** | Jonathan Tonglet et al. (EMNLP, arXiv:2310.06675) | 2023 | https://arxiv.org/abs/2310.06675 |
