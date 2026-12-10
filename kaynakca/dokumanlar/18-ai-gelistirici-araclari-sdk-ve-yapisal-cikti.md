# Alan 18: AI Geliştirici Araçları, SDK'lar, Yapısal Çıktı Motorları ve Yerel Gözlemlenebilirlik

Bu doküman, **Google Photos AI Organizer** projesinin masaüstü Python CLI mimarisi (hafif bağımlılık ayak izi, çoklu görsel/metin çıkarımı, kesintiye dayanıklı toplu işlem ve yerel gizlilik) çerçevesinde **sağlayıcıdan bağımsız LLM/VLM geçitleri**, **çoklu sağlayıcı yedekleme ve hız sınırlama (rate-limit / circuit-breaker) desenleri**, **dilbilgisi güdümlü yapısal JSON çıkarım motorları (constrained decoding)** ve **yerel öncelikli token/maliyet/gecikme telemetrisi** konularındaki güncel akademik ve endüstriyel bulguları derler.

---

## 1. Mevcut Kod Tabanı ile Eşleştirme (Baseline Analizi)

Mevcut proje yığını (`requirements.txt`, `src/vision_analyzer.py`, `src/cluster_planner.py`, `src/models.py`, `src/db_schema.py`, `src/database.py`) halihazırda sade ve modüler bir temel üzerine kuruludur:

| Bileşen | Mevcut Durum (Kod Tabanı) | Tespit Edilen Sınırlar / Gelişim Alanları |
| :--- | :--- | :--- |
| **Bağımlılık Ayak İzi** | `requirements.txt` toplam 16 hafif paket içerir (`google-genai>=1.0.0`, `pydantic>=2.9.0`, `tenacity>=9.0.0`, `typer`, `rich`, vb.). | Ağır ağ geçidi veya ajan çatıları (ör. tam `litellm` veya tam `pydantic-ai`) soğuk başlatma ve disk ayak izini katlayabilir. |
| **LLM / VLM İstemcisi** | `src/vision_analyzer.py` doğrudan `google.genai.Client` kullanır; `types.GenerateContentConfig` ile `response_mime_type="application/json"` ve `response_schema` geçirir. | Yalnızca Gemini SDK'sına bağlıdır; Ollama, OpenRouter, Groq veya vLLM gibi OpenAI-uyumlu yerel/harici uç noktalara soyutlanmış bir adaptör katmanı yoktur. |
| **Yapısal Çıktı & Şema Desteği** | `src/models.py` içinde Pydantic v2 modelleri (`ContactSheetResponse`, `GridCellAnalysis`, `AlbumEnrichmentBatchResponse`, `ClusterNamingResponse`, `BorderlineJudgeResponse`, `TaxonomyBackfillResponse`) tanımlıdır. `_invoke_model_structured` şema hatasında `model_json_schema()` çıktısını prompt içine gömerek geri düşer. | `response_schema` (OpenAPI 3.0 alt kümesi) yerine modern Gemini 2.5+ modellerinde tam JSON Schema desteği sunan `response_json_schema` veya çapraz sağlayıcı doğrulama/onarım katmanı kullanılmamaktadır. |
| **Dayanıklılık & Kota Yönetimi** | `tenacity` (`@retry`, `wait_exponential_jitter(initial=2, max=45)`) + sabit `time.sleep(request_delay_sec)` + tekil `fallback_model` (429/kota hatasında) mevcuttur. | İstek öncesi proaktif Token Bucket (RPM/TPM) sınırlayıcı, durum makinesi tabanlı Circuit Breaker (soğuma/cooldown penceresi) ve `Retry-After` başlığına duyarlı dinamik bekleme yoktur. |
| **Telemetri & Maliyet Takibi** | `src/db_schema.py` içindeki `api_usage_log` tablosu yalnızca `phase`, `operation`, `model_name`, `request_count`, `item_count`, `fallback_count`, `created_at` sütunlarını tutar. | `response.usage_metadata` (`prompt_token_count`, `candidates_token_count`, `cached_content_token_count`, `thoughts_token_count`), `latency_ms`, `cost_usd`, sağlayıcı adı ve hata türü kaydedilmemektedir. |

---

## 2. Sağlayıcıdan Bağımsız LLM/VLM Geçit ve Yönlendirme Araçları

Hafif bir masaüstü Python CLI uygulaması için "tek bir dev kütüphane" seçmek yerine, **taşıma (transport)** katmanı ile **doğrulama/orkestrasyon** katmanını ayırmak en düşük gecikme ve en yüksek bakım kolaylığını sağlar.

### 2.1 SDK ve Çatı Karşılaştırması

| Araç / SDK | Rol | Kurulum & İçe Aktarma Maliyeti | VLM (Görsel) + Yapısal JSON Desteği | Masaüstü CLI İçin Uygunluk ve Ödünleşimler |
| :--- | :--- | :--- | :--- | :--- |
| **`google-genai`** | Resmi Gemini SDK | Hafif (mevcut bağımlılık) | Yerel `types.Part.from_bytes` görsel girdisi + `response_schema` / `response_json_schema`. | **Çok Yüksek (Birincil):** Gemini birincil sağlayıcı olduğu sürece en temiz ve düşük gecikmeli yol. Ancak `3.0.0` sürümünde kırıcı değişiklikler (breaking changes) bulunur ve Batch API'de karmaşık `response_schema` kullanımlarında hata bildirimleri raporlanmıştır. |
| **`openai` Python SDK** | İnce HTTP İstemcisi (OpenAI-uyumlu uç noktalar) | Düşük (~217 ms import, ~782 modül) | `base_url` parametresiyle Ollama, OpenRouter, Groq ve vLLM'e tek arayüzden bağlanır; `response_format` ile `json_schema` destekler. | **Çok Yüksek (İkincil/Yerel):** Yerel Ollama veya harici OpenRouter/Groq/vLLM desteği eklemek için ek geçit sunucusuna gerek bırakmaz. Sağlayıcı farkları (ör. Ollama'nın yerel API anahtarını yoksayması, Groq `strict: true` modunun belirli modellerle sınırlı olması) ince adaptörle yönetilmelidir. |
| **`litellm`** | Evrensel Çoklu Sağlayıcı Geçidi | **Yüksek** (~1.235 ms medyan import, ~2.502 modül, istek öncesi ~194 MiB RAM; varsayılan olarak import sırasında GitHub'dan fiyat haritası çeker) | 100+ sağlayıcıda çoklu mod desteği ve `completion_cost()` fiyatlandırma haritası sunar; ancak yapısal çıktıyı kendisi garanti etmez (Instructor veya manuel şema gerekir). | **Düşük (Masaüstü CLI için ağır):** `litellm-core` daha hafif bir yönelim sunsa da, tam `litellm` paketi CLI başlangıç süresini yavaşlatır ve hata ayıklamayı zorlaştıran ek bir soyutlama katmanı ekler. |
| **`instructor`** | Pydantic Doğrulama & Yeniden Deneme Sarmalayıcısı | Düşük | `google-genai`, `openai` ve `litellm` istemcilerini sarar; `Image` sınıfı ile yerel dosya/URL görselleri destekler (`TOOLS`, `JSON_SCHEMA`, `MD_JSON` modları). | **Orta-Yüksek:** Sağlayıcıdan bağımsız `@field_validator` tabanlı semantik doğrulama ve otomatik hata geri beslemeli yeniden deneme (self-correction retry) için idealdir. Not: `1.14.1` sürümünde streaming + `max_retries > 1` senaryosunda hata raporlanmıştır; toplu CLI işlerinde non-streaming kullanım tercih edilmelidir. |
| **`pydantic-ai`** | Tip Güvenli Ajan Çatısı | Tam paket: ağır (96 dağıtım, ~127.9 MB; OTel, `tiktoken`, MCP çeker). **`pydantic-ai-slim`**: hafif (17 dağıtım, ~23.8 MB). | `BinaryContent` / `ImageUrl` ile görsel girdi; `Tool Output`, `Native Output` ve `Prompted Output` modları; Ollama OpenAI-uyumlu desteği. | **Orta (Yalnızca slim + ajan döngüsü gerekirse):** Basit tek turlu sınıflandırma/çıkarım işleri için gereksiz ajan soyutlaması ekler. Çok adımlı araç çağrısı (tool calling) ve bağımlılık enjeksiyonu (`RunContext`) gerektiğinde `pydantic-ai-slim` olarak değerlidir. |
| **`outlines`** | Yerel Logit Maskeleme Motoru | Orta-Yüksek (arka uca bağlı) | Transformers, `llama.cpp`, `mlx-lm` ve vLLM çevrimdışı modunda token düzeyinde logit maskeleme yapar. | **Düşük (Bulut API'ler için uygun değil):** Bulut API'ler (Gemini, Groq, OpenRouter) ham logit'lere erişim vermediğinden kara kutudur. Yalnızca uygulama içi yerel `llama.cpp` / Transformers çıkarımı yapılırsa anlamlıdır. |

### 2.2 OpenAI-Uyumlu Uç Noktalar İçin Pratik Adaptör Farkları
`openai` Python SDK'sı (`OpenAI(base_url=..., api_key=...)`) üzerinden farklı sağlayıcılara yönlendirme yaparken dikkat edilmesi gereken belgelenmiş davranış farkları:
- **Ollama (Yerel):** `/api/chat` üzerinde `format` parametresi ve `/v1/chat/completions` üzerinde `response_format` ile JSON Schema destekler; ancak **Ollama Cloud** modellerinde yapısal çıktı henüz desteklenmemektedir. Yerel kurulumda API anahtarı yoksayılır.
- **OpenRouter:** Üst akış (upstream) sağlayıcı desteği zamanla değişebildiği için, yapısal çıktı destekleyen uç noktalara yönlendirmeyi garantilemek adına istek gövdesinde `provider: {"require_parameters": true}` bayrağı gönderilmelidir.
- **Groq:** `strict: true` ile kısıtlı kod çözme (constrained decoding) yalnızca seçili modellerde desteklenir ve yapısal çıktı modunda streaming ile araç kullanımı (tool use) desteklenmez.
- **vLLM:** V1 mimarisinde yapısal çıktı arka ucu (`xgrammar` veya `llguidance`) sunucu başlatma parametresidir; istek bazlı seçilmez ve kaldırılan `guided_json` alanı gönderilirse sessizce yoksayılır.

---

## 3. Çoklu Sağlayıcı Yedekleme, Devre Kesici (Circuit-Breaker) ve Kota Duyarlı Zamanlama

Gözetimsiz (unattended) binlerce fotoğraflık toplu işlerde yalnızca `tenacity` ile yeniden deneme yapmak yetersizdir. Üç katmanlı savunma mimarisi gereklidir:

### 3.1 Üç Katmanlı Dayanıklılık Mimarisi

```text
[İş Kuyruğu (SQLite)]
       │
       ▼
1. Proaktif Hız Sınırlayıcı (Token Bucket: aiolimiter / RPM + TPM)
       │  --> 429 hatasını oluşmadan önler; sabit time.sleep() yerine dinamik hız.
       ▼
2. Devre Kesici / Soğuma (Circuit Breaker: pybreaker veya hafif Cooldown tablosu)
       │  --> Ardışık N hata veya %50 hata oranında devreyi açar (ör. 30-60 sn).
       │  --> Retry döngüsünün ÖNÜNDE yer almalı ki açık devreye boşa retry atılmasın!
       ▼
3. Geçici Hata Yeniden Denemesi (Tenacity: Exponential Backoff + Full Jitter + Retry-After)
       │  --> Yalnızca 429, 503, ağ/zaman aşımı hatalarında; 400/401/404 asla retry edilmez.
       ▼
4. Sağlayıcı / Model Yedekleme Zinciri (Fallback Chain)
          --> Örn: Gemini Flash -> Gemini Flash-Lite -> OpenRouter/Groq -> Yerel Ollama
```

### 3.2 Kritik Tasarım İlkeleri ve Araçlar
1. **Devre Kesici ile Yeniden Deneme Sıralaması:** Yeniden deneme (`tenacity`) açık bir devre kesicinin dışına sarılırsa, her gelen istek hızlı başarısız olmak (fail-fast) yerine tüm retry bütçesini tüketerek kaynak yığılmasına yol açar. Doğru desen: **İstek -> Token Bucket -> Circuit Breaker -> (Kapalıysa) Tenacity Retry -> API Çağrısı**.
2. **`Retry-After` Başlığına Saygı:** `tenacity` özel bir `wait` geri çağrısı ile önce HTTP yanıtındaki `Retry-After` veya `x-ratelimit-reset-requests` / `x-ratelimit-reset-tokens` başlıklarını okumalı, başlık yoksa `wait_exponential_jitter` değerine düşmelidir.
3. **Proaktif Token Bucket (`aiolimiter`):** Sadece eşzamanlılık (concurrency) sınırlamak TPM (dakika başı token) sınırlarını aşmayı engellemez. `aiolimiter` ile hem RPM hem tahmini TPM için 60 saniyelik kayan pencere (token bucket) uygulanmalıdır.
4. **Araç Seçenekleri:**
   - **`tenacity` + `aiolimiter` + hafif özel Cooldown sınıfı:** Sıfır ek ağır bağımlılık; `src/vision_analyzer.py` ile tam uyumlu.
   - **`pybreaker`:** Saf Python, sıfır zorunlu çalışma zamanı bağımlılığı; ancak yerel `async/await` desteği yerine Tornado `call_async` üzerine kuruludur ve yerleşik retry/fallback içermez.
   - **`pyresilience`:** Sıfır bağımlılıkla `@resilient()` dekoratörü altında Retry, Circuit Breaker, Timeout, Bulkhead, Token Bucket (RPM+TPM) ve `Retry-After` desteğini birleştirir.
   - **LiteLLM Router (Referans Model):** Dağıtım (deployment) bazlı `cooldown_time` (varsayılan 5–30 sn), `allowed_fails`, `num_retries` ve `enable_weighted_failover` mekanizmalarıyla referans mimari sunar; ancak masaüstü CLI'da ağır import maliyeti nedeniyle aynı mantığın hafif Python sınıfı olarak uygulanması daha uygundur.
5. **SQLite Checkpoint ve Sürdürülebilir Kuyruklar:** Uzun toplu işlerde her fotoğraf/contact-sheet kalemi SQLite `WAL` modunda `pending -> processing (worker_id, started_at) -> analyzed | error` durum geçişleriyle izlenmelidir. Çökme sonrası yeniden başlatmada `processing` durumunda belirli eşikten (ör. 5 dk) uzun süre kalmış satırlar otomatik olarak `pending` durumuna geri alınarak kaldığı yerden devam eder.
6. **Asenkron Batch API Optimizasyonu (%50 Maliyet İndirimi):** Zaman açısından acil olmayan gözetimsiz gece işlerinde **Gemini Batch API** ve **Groq Batch API** etkileşimli fiyatlandırmanın **%50**'sine çalışır (Gemini: ~1–24 saat, Groq: 24 saat–7 gün; Groq'ta toplu indirim önbellek indirimiyle birleşmez). *Uyarı:* Gemini Batch API'de karmaşık `response_schema` yapılarının hata verebildiği raporlandığından üretime geçmeden önce entegrasyon testi yapılmalıdır.

---

## 4. Kısıtlı Kod Çözme (Constrained Decoding) ve Dilbilgisi Güdümlü Yapısal JSON Motorları

Yapısal JSON çıktısı elde etmenin iki temel yolu vardır: **(a) Çıktı Sonrası Doğrulama + Retry** (Instructor, Pydantic-AI) ve **(b) Üretim Sırasında Logit Maskeleme** (Constrained Decoding: XGrammar, llguidance, GBNF, Outlines, Gemini `response_json_schema`).

### 4.1 Motorların Teknik Karşılaştırması

| Motor / Mekanizma | Çekirdek Teknoloji | Soğuk Başlatma / Derleme Süresi | Token Başına Ek Gecikme | JSON Schema Kapsamı & Sınırlar | Kullanım Alanı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **XGrammar** (MLSys 2025; Dong et al., arXiv:2411.15100) | C++ / Python; Bağlamdan bağımsız tokenları önceden, bağlama bağımlı tokenları çalışma zamanında yığın (PDA) ile çözer. | Milisaniyeler (karmaşık gramerlerde birkaç sn; XGrammar-2 JIT + çapraz gramer önbelleği ile 6× daha hızlı) | **<40 µs** (önbellekli maskede tek haneli µs) | Yüksek (CFG / JSON Schema / regex). JSONSchemaBench'te Kubernetes şemalarında 0.07, GitHub Hard'da 0.28 ampirik kapsam. | vLLM ve SGLang'ın varsayılan yüksek verimli sunucu arka ucu. |
| **llguidance** (Microsoft) | Rust çekirdek; türev tabanlı sözcüksel çözümleyici (lexer) + tembel (lazy) Earley ayrıştırıcı + dilimleyici (slicer). | **~2 ms** (ön derleme gerektirmez) | **~50 µs** (128k sözlükte tek çekirdek CPU; slicer ile ort. <50 µs, tam maske ~1.5 ms) | **En Geniş Kapsam:** JSONSchemaBench'te 8 veri kümesinin 6'sında en yüksek ampirik kapsam (Kubernetes: 0.91, GitHub Hard: 0.41). | OpenAI Structured Outputs motoru; vLLM (`v0.8.2+`), SGLang (`--grammar-backend llguidance`), `llama.cpp` (`-DLLAMA_LLGUIDANCE=ON`). |
| **`llama.cpp` GBNF** | C++ geri izlemeli (backtracking) ayrıştırıcı, örnekleyici zincirinde (sampler chain) çalışır. | Basit gramerlerde anlık | **4–8 ms / token** (bir benchmarkta 33 ms kod çözmenin %12–24'ü) | JSON Schema'nın bir alt kümesini GBNF'e çevirir; desteklenmeyen anahtar sözcükleri (`pattern`, `minimum` vb.) **sessizce atlar**. | Yerel/çevrimdışı `llama-server` kurulumları (yerleşik varsayılan). |
| **Outlines (FSM)** | Python + Rust çekirdeği; Regex/JSON Schema'dan Sonlu Durum Makinesi (FSM) indeksi derler. | Karmaşık enum/iç içe şemalarda **3.5 sn – 10 dk** (zaman aşımı riski) | ~80–200 µs (bir benchmarkta ~1 ms; derleme sonrası hızlı) | Düz şemalarda iyi; özyinelemeli (recursive) veya karmaşık şemalarda zayıf (GitHub Hard: 0.03). | Uygulama içi HuggingFace Transformers / `mlx-lm` / `llama.cpp` Python entegrasyonu. |
| **Gemini `response_schema` vs `response_json_schema`** | Sağlayıcı tarafı sunucu kısıtlaması | İstemci tarafında sıfır | API gizli (sunucu tarafı) | `response_schema` (OpenAPI 3.0 alt kümesi): `additionalProperties`, `$ref`, `$defs`, `type: ["string", "null"]` için **HTTP 400** verir. **`response_json_schema`** (Gemini 2.5+): `anyOf`, `$ref`, `$defs`, `additionalProperties`, `minimum`/`maximum`, `prefixItems` destekler (`allOf` güvenilmez). | Birincil bulut API'miz olan Gemini çağrıları. |

### 4.2 JSONSchemaBench (arXiv:2501.10868) Bulguları ve Pratik Dersler
- **Beyan Edilen Kapsam vs. Ampirik Kapsam:** Bir motorun şemayı çökmeden kabul etmesi (declared coverage), ürettiği JSON'un tam JSON Schema doğrulamasından geçeceğini (empirical coverage) garanti etmez.
- **Sessizce Atlanan Kısıtlar:** Motorlar genellikle `minimum`, `maximum`, `pattern`, `uniqueItems` veya `allOf` gibi kısıtları sessizce yoksayar. Bu nedenle **kısıtlı kod çözme kullanılsa bile Pydantic v2 `model_validate_json()` ile çıktı sonrası doğrulama zorunludur.**
- **Gemini Şema İpucu:** Pydantic `model_json_schema()` çıktısı `$defs`, `$ref`, `anyOf` ve `additionalProperties` içerebildiğinden, `google-genai` çağrılarında eski OpenAPI tabanlı `response_schema` yerine mümkün olan modellerde `response_json_schema` alanına geçmek HTTP 400 hatalarını azaltır. Ayrıca şemayı hem `response_json_schema` ile gönderip hem de prompt metnine kopyalamak gereksiz girdi tokenı harcar ve kaliteyi düşürür.

---

## 5. Yerel AI Gözlemlenebilirliği, Token Muhasebesi ve Maliyet/Gecikme Telemetrisi

Masaüstü CLI uygulamalarında kullanıcı fotoğrafları ve kişisel albüm başlıkları işlendiği için **bulut telemetri sızıntısı (Langfuse/LangSmith bulutuna otomatik gönderim) kabul edilemez**. Tüm gözlemlenebilirlik **yerel öncelikli (local-first)** olmalıdır.

### 5.1 OpenTelemetry GenAI Semantik Kuralları (`gen_ai.*`) vs. Yerel SQLite

| Boyut | OpenTelemetry GenAI (`gen_ai.*`) | Yerel SQLite (`api_usage_log` + Genişletilmiş Şema) |
| :--- | :--- | :--- |
| **Kararlılık Durumu** | Aralık 2026 itibarıyla tüm `gen_ai.*` öznitelik ve metrikleri **Development** aşamasındadır (`v0.1.0` sürümünde çok sayıda kırıcı yeniden adlandırma yapılmıştır). | Şema tamamen projenin kontrolündedir; `db_schema.py` migrasyonlarıyla güvenle evrilir. |
| **Kurulum & Altyapı** | OTLP dışa aktarıcı + yerel toplayıcı (Arize Phoenix gömülü SQLite ile çalışır veya `otel-file-exporter` JSONL yazar; Jaeger yalnızca trace alır, metrik almaz). | Python standart kütüphanesi (`sqlite3` WAL modu); sıfır ek süreç veya ağ atlaması. |
| **Gizlilik & Veri Boyutu** | İstem/yanıt metinleri PII riski nedeniyle varsayılan olarak kapalıdır (opt-in event). | Tam yerel kontrol; ham görsel yerine `media_key` / dosya hash'i ve isteğe bağlı Gzip sıkıştırılmış gövde saklanabilir. |
| **Maliyet Takibi** | **OTel spesifikasyonunda fiyat/maliyet özniteliği yoktur**; token sayaçları yalnızca maliyet kestirimi için vekildir. | Hesaplanan `cost_usd` doğrudan satır bazında saklanır; sürüm sabitli (pinned) yerel fiyat tablosuyla anlık raporlanır. |
| **Öneri** | Yalnızca hata ayıklama sırasında isteğe bağlı `otel-file-exporter` JSONL çıktısı için adaptör katmanı olarak düşünülebilir. | **Birincil kayıt sistemi (System of Record)** olarak kullanılmalıdır. |

### 5.2 Token Muhasebesindeki Kritik Tuzaklar (Çift Sayım Hatası!)
Hem **OpenTelemetry GenAI** spesifikasyonu hem de **Google `google-genai` `usage_metadata`** yapısı aynı kritik kuralı uygular: **Önbellek (cache) ve akıl yürütme (reasoning) tokenları alt kümedir, eklenebilir (additive) değildir!**

- **Gemini `response.usage_metadata` alanları:**
  - `prompt_token_count`: Toplam girdi token sayısı (**önbellekten okunan tokenlar dahildir**).
  - `cached_content_token_count`: `prompt_token_count` içindeki önbellekten okunan (indirimli) alt küme. *Hata uyarısı:* `prompt_token_count + cached_content_token_count` toplamak girdi tokenını çift sayar! Doğru önbelleksiz girdi hesabı: `uncached_input = max(0, prompt_token_count - cached_content_token_count)`.
  - `candidates_token_count`: Üretilen yanıt token sayısı.
  - `thoughts_token_count`: Akıl yürütme (thinking) token sayısı (OTel'de `gen_ai.usage.reasoning.output_tokens`, `gen_ai.usage.output_tokens` alt kümesidir).
  - `total_token_count`: Toplam token sayısı.

### 5.3 `api_usage_log` İçin Önerilen Şema Genişletmesi
Mevcut `src/db_schema.py` içindeki `api_usage_log` tablosuna geriye dönük uyumlu `ALTER TABLE` migrasyonlarıyla aşağıdaki sütunların eklenmesi önerilir:
- `provider TEXT NOT NULL DEFAULT 'gemini'` (`gemini`, `openai_compat`, `ollama`, `groq`, `openrouter`)
- `input_tokens INTEGER NOT NULL DEFAULT 0`
- `output_tokens INTEGER NOT NULL DEFAULT 0`
- `cached_tokens INTEGER NOT NULL DEFAULT 0`
- `reasoning_tokens INTEGER NOT NULL DEFAULT 0`
- `cost_usd REAL NOT NULL DEFAULT 0.0`
- `latency_ms INTEGER NOT NULL DEFAULT 0`
- `status TEXT NOT NULL DEFAULT 'ok'` (`ok`, `rate_limited`, `schema_fallback`, `error`)
- `error_type TEXT`

Bu yapı ile ek bir sunucu veya bulut servisi olmadan SQLite üzerinden günlük/faz bazlı maliyet, önbellek tasarruf oranı ve gecikme **p50 / p95** yüzdelikleri (`PERCENT_RANK()` veya Python `statistics` / `numpy.percentile` ile) doğrudan `rich` CLI tablolarında raporlanabilir.

---

## 6. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 — Hemen Uygulanabilir, Sıfır/Düşük Bağımlılık İyileştirmeleri
1. **`api_usage_log` Token, Maliyet ve Gecikme Genişletmesi:** `src/vision_analyzer.py` ve `src/cluster_planner.py` içindeki her `generate_content` çağrısında `time.perf_counter()` ile `latency_ms` ölçülmesi; `response.usage_metadata` üzerinden `prompt_token_count`, `candidates_token_count`, `cached_content_token_count` ve `thoughts_token_count` değerlerinin alınıp çift sayım yapmadan yerel fiyat tablosuyla `cost_usd` hesaplanarak `Database.log_api_usage()` metoduna yazılması.
2. **Proaktif Token Bucket + `Retry-After` Duyarlı Yeniden Deneme:** `src/vision_analyzer.py` içindeki sabit `time.sleep(request_delay_sec)` yerine hafif bir Token Bucket (RPM/TPM) ve 429 yanıtlarındaki `Retry-After` başlığını okuyan `tenacity` özel bekleme stratejisi eklenmesi; `400/401/404` hatalarının kesinlikle retry dışı bırakılması.
3. **`response_json_schema` Geçişi & Şema Tekrarının Önlenmesi:** Desteklenen Gemini 2.5+ modellerinde `response_schema` yerine `response_json_schema` kullanımının test edilip etkinleştirilmesi; şema gönderilirken aynı JSON şemasının sistem istemine ikinci kez kopyalanmaması.

### P1 — Çoklu Sağlayıcı ve Gözetimsiz Toplu İş Dayanıklılığı
4. **İnce `VisionProvider` Adaptörü (`google-genai` + `openai` SDK):** `litellm` gibi ~1.2 sn import maliyetli ağır geçitler yerine, mevcut `google-genai` yanında yalnızca opsiyonel `openai` Python SDK'sını (`base_url` ile Ollama / OpenRouter / Groq / vLLM) saran hafif bir protokol sınıfı oluşturulması; OpenRouter için `require_parameters: true` desteğinin eklenmesi.
5. **Hafif Devre Kesici (Cooldown) + Çoklu Sağlayıcı Yedekleme Zinciri:** Ardışık 429/503 hatalarında ilgili modeli/sağlayıcıyı `cooldown_until` zaman damgasıyla geçici devre dışı bırakan (ve retry döngüsünün önünde çalışan) bir Circuit Breaker eklenmesi.
6. **Gecelik Büyük Kütüphaneler İçin Gemini Batch API Modu:** İsteğe bağlı `--batch` bayrağıyla %50 maliyet indirimli asenkron Batch API akışının (`batch_jobs` SQLite durum takibiyle) eklenmesi (karmaşık şemalarda önceden doğrulama testiyle).

### P2 — İleri Düzey Doğrulama ve Dışa Aktarım
7. **İsteğe Bağlı `instructor` / `@field_validator` Semantik Onarım Katmanı:** Yalnızca çok yüksek doğruluk gereken albüm isimlendirme veya sınır vakası hakemliği (`BorderlineJudgeResponse`) gibi adımlarda Pydantic doğrulama hatasını modele geri besleyen sarmalayıcı opsiyonu.
8. **Yerel OTel JSONL Dışa Aktarım Seçeneği:** Gelecekte Arize Phoenix veya yerel analiz araçlarıyla iz incelemesi gerekirse, `api_usage_log` veya çağrı sarmalayıcısından `gen_ai.*` semantik kurallarına eşlenmiş yerel JSONL üreten sıfır-bulut dışa aktarım komutu.

---

## 7. Kaynaklar ve Referanslar

| Başlık | URL | Odak Alanı |
| :--- | :--- | :--- |
| Why Is LiteLLM Slow? Import Time, Per-Call Overhead and How to Fix It | https://www.swarms.ai/blog/why-is-litellm-slow | LiteLLM import süresi (1.235 ms, 2.502 modül, 194 MiB) vs OpenAI SDK (217 ms) |
| Introducing litellm-core: the first step toward a leaner SDK | https://docs.litellm.ai/blog/introducing-litellm-core | LiteLLM çekirdek sadeleştirme çalışması |
| OpenAI SDK Compatible APIs 2027: What Actually Works | https://plugsky.com/articles/openai-sdk-compatible | Ollama, OpenRouter, Groq, vLLM OpenAI-uyumluluk farkları |
| Structured Outputs - GroqDocs | https://console.groq.com/docs/structured-outputs | Groq `strict: true` model kısıtları |
| OpenRouter Structured Outputs Docs | https://openrouter.ai/docs/guides/features/structured-outputs.md | `require_parameters: true` yönlendirme garantisi |
| Installation and Dependencies - pydantic/pydantic-ai | https://deepwiki.com/pydantic/pydantic-ai/1.2-installation-and-setup | `pydantic-ai` vs `pydantic-ai-slim` (96→17 paket, 127.9→23.8 MB) |
| Instructor vs BAML vs Outlines: Structured Output Architecture (2026) | https://agentic-pulse.dev/blog/2026-09-30-instructor-vs-baml-vs-outlines-structured-output-benchmark-2026 | Pydantic doğrulama döngüsü vs logit maskeleme |
| Retries, fallbacks and cooldowns - LiteLLM Docs | https://docs.litellm.ai/docs/router/learn/reliability | Router cooldown, `allowed_fails`, `Retry-After` mimarisi |
| Circuit Breakers for LLM and Tool Dependencies | https://blog.redlinesoft.net/posts/circuit-breakers-llm-tool-dependencies | Circuit breaker ve retry katmanlarının doğru sıralaması |
| Using tenacity with a circuit breaker in Python | https://baldur.sh/comparison/tenacity | `tenacity` vs `pybreaker` ödünleşimleri |
| pyresilience - Zero-dependency Python resilience library | https://github.com/AhsanSheraz/pyresilience/blob/main/README.md | Tek dekoratörde Retry, Circuit Breaker, Token Bucket (RPM/TPM) |
| Why Does OpenAI Rate Limiting Break Python Async Code? | https://www.pithycyborg.com/why-does-openai-rate-limiting-break-python-async-code | `aiolimiter` ile RPM/TPM token bucket ve 60 sn devre kesici |
| XGrammar: Flexible and Efficient Structured Generation Engine (MLSys 2025) | https://zylos.ai/research/2026-04-11-structured-output-constrained-decoding-production-agents-2026 | XGrammar, llguidance, Outlines, GBNF karşılaştırması |
| Every Structured Output Engine Still Needs Field-Level Validation (JSONSchemaBench) | https://www.beri.net/article/structured-output-engines-buyers-guide-llguidance-xgrammar-outlines-schema-validation | JSONSchemaBench (arXiv:2501.10868) kapsam ve gecikme bulguları |
| Constrained Decoding: XGrammar, Outlines and llguidance Compared | https://iotdigitaltwinplm.com/constrained-decoding-structured-generation-xgrammar-outlines-llguidance-grammar-guided-llm-2026 | Earley ayrıştırıcı, `llguidance` entegrasyonları ve sessizce atlanan anahtarlar |
| Google announces support for JSON Schema in Gemini API | https://blog.google/innovation-and-ai/technology/developers-tools/gemini-api-structured-outputs | Gemini JSON Schema (`anyOf`, `$ref`, `additionalProperties`) desteği |
| Which JSON Schema Keywords Gemini Structured Output Accepts, Tested | https://aiandsoftwarehub.com/blog/how-to-fix-json-schema-enforcement-failures-in-gemini-3-6-flash-structured-outpu | `responseSchema` vs `responseJsonSchema` HTTP 400 testleri |
| response_schema works with single request but fails in batch mode (Issue #1307) | https://github.com/googleapis/python-genai/issues/1307 | Gemini Batch API karmaşık `response_schema` hata bildirimi |
| OpenTelemetry GenAI Semantic Conventions Explained | https://safeguard.sh/resources/blog/opentelemetry-genai-semantic-conventions-explained-tracing-llm-calls-and-agents | `gen_ai.usage.*` öznitelikleri ve önbellek token aritmetiği |
| OpenTelemetry GenAI Semantic Conventions v0.1.0 Release | https://github.com/open-telemetry/semantic-conventions-genai/releases/tag/v0.1.0 | `gen_ai.*` Development durumu ve kırıcı değişiklikler |
| google-genai: cached_content_token_count double-counting (Issue #3013) | https://github.com/Arize-ai/openinference/issues/3013 | `prompt_token_count` içinde `cached_content_token_count` çift sayım uyarısı |
| OpenTelemetry Semantic Conventions and Model Pricing Staleness Checks | https://www.aledlie.com/reports/2026-otel-semconv-pricing-staleness | OTel'de maliyet özniteliği eksikliği |
| SQLite Schema and Core Operations (llm.log) | https://deepwiki.com/lanesket/llm.log/3.1-sqlite-schema-and-core-operations | Yerel SQLite WAL telemetri ve Gzip gövde ayrımı |
