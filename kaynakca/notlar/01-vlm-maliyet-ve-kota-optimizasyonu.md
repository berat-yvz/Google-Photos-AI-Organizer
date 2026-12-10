# Alan 1 — VLM Maliyet, Kota Optimizasyonu ve Çoklu-Görüntü Güvenilirliği

> **Kapsam:** Google Photos AI Organizer projesinin Faz 2 görsel analiz hattı (`src/vision_analyzer.py`, `src/contact_sheet.py`, `config.yaml`) için akademik literatür taraması, sayısal karşılaştırmalar, mevcut mimari analizi ve uygulanabilir mühendislik yol haritası.

---

## Yönetici Özeti

Büyük ölçekli kişisel fotoğraf kütüphanelerini (10.000+ medya öğesi) ücretsiz veya düşük maliyetli API kotaları altında güvenilir biçimde sınıflandırmak, **görsel token ekonomisi**, **çoklu-görüntü uzamsal bağlama (spatial binding)**, **çoklu-model yönlendirme (routing/cascading)** ve **yapısal çıktı determinizmi** eksenlerinde hassas bir denge gerektirir.

Mevcut mimarimiz; sıfır-token ön filtreler (`detect_zero_token_noise`), 64-bit dHash patlama (burst) gruplama (`assign_burst_groups`), `3×3` yüksek kontrastlı contact-sheet (`build_contact_sheet`) ve `gemini-3.5-flash-lite` ↔ `gemma-4-31b-it` yedekleme (`_call_structured`) mekanizmalarıyla halihazırda güçlü bir temel sunmaktadır. Bu doküman, 6 alt başlıkta güncel akademik bulguları (2023–2026) mevcut kod tabanımızla eşleştirerek somut iyileştirme deneyleri tanımlar.

---

## 1. Contact-Sheet Izgara Yoğunluğu (2×2 vs 3×3 vs 4×4) ve Hücreler Arası Halüsinasyon / Uzamsal Bağlama Hataları

### 1.1 Literatür & Teknik Bulgular

Çoklu görseli tek bir birleşik görüntüde (collage / contact-sheet) paketlemek API istek sayısını (RPM/RPD) ve görsel token maliyetini dramatik biçimde düşürür; ancak akademik literatür, ızgara yoğunluğu arttıkça üç temel hata kipinin keskin biçimde ortaya çıktığını göstermektedir:

1. **Hücreler Arası Bilgi Sızıntısı (Cross-Image Information Leakage / Adjacent Bleeding):**
   - **Collage Prompting** (*arXiv:2403.11468*, NAACL 2025 Findings), ImageNet-1K üzerinde GPT-4V ile `2×2` ve `3×3` kolaj düzenlerini test etmiştir. Bulgular:
     - `2×2` kolajda hücre başına ortalama sınıflandırma doğruluğu **%44.0–%45.5** bandındayken, `3×3` kolajda **%27–%31** aralığına düşmektedir.
     - Yanlış etiketlerin önemli bir kısmı **komşu hücrelerdeki nesnelerden sızmakta** (adjacent cell bleeding) ve ızgara içi pozisyona göre doğruluk değişmektedir.
     - Aynı veya yakın kategorideki görsellerin yan yana gruplanması (semantik dizilim), rastgele dizilime kıyasla tanıma doğruluğunu belirgin biçimde artırmaktadır.
   - **FOCUS** (*arXiv:2508.13744*), çoklu-görüntü girdilerinde farklı görsellerin görsel ipuçlarının model temsillerinde birbirine dolanmasını *cross-image information leakage* olarak resmileştirmiş; eğitim gerektirmeyen maskeleme/logit rafinasyonuyla bu sızıntının bastırılabileceğini göstermiştir.
   - **CAPL** (*arXiv:2603.07048*), standart çoklu-görüntü dikkat (attention) dağılımlarının görüntüler arası ince farkları ayırt etmekte yetersiz kaldığını ve özellikle heterojen görsellerde semantik karışıklığa yol açtığını ortaya koymuştur.

2. **Dijital Agnozi ve Izgara Yoğunluğu Çöküşü (Grid Density Collapse):**
   - **Grid2Matrix (G2M)** (*arXiv:2604.09687*, 2026), VLM'lerin ızgara hücrelerini eksiksiz okuma kapasitesini ölçmüş ve küçük modellerde ızgara yoğunluğu arttıkça doğruluğun kademeli değil **erken ve keskin biçimde çöktüğünü** göstermiştir (ör. 1B–2B sınıfı açık VLM'lerde `2×2` → `3×3` → `4×4` geçişinde hücre doğruluğu sırasıyla `%78.4 → %63.9 → %58.7` veya `%68.3 → %57.7 → %43.4` seviyelerine inmektedir; 8B+ ve frontier modellerde `2×2` ve `3×3` %95–%100 bandında korunurken `4×4` ve üzeri yoğunluklarda yama (patch) sınırlarıyla hizalama bozulduğu için hata oranları tırmanmaktadır).
   - Yazarlar, görsel kodlayıcıda (vision encoder) bilginin korunduğunu ancak dil modeline aktarımda (projection bottleneck) kaybolduğunu kanıtlayarak bu duruma **Digital Agnosia** adını vermektedir.

3. **Görsel Yapılandırma ve Metin Çapalarının (Text Anchors) Uzamsal Bağlamaya Etkisi:**
   - **VISER** (*arXiv:2506.22146*), görsel girdiye yüksek kontrastlı numaralandırılmış bölme çizgileri ve ızgara hatları eklemenin, VLM'lerde bir tür *görsel Chain-of-Thought* işlevi görerek nesne-özellik bağlama (binding) hatalarını ve çapraz etkileşimi azalttığını kanıtlamıştır.
   - **Can Vision-Language Models See Squares?** (*arXiv:2602.15950*, 2026), VLM'lerin saf görsel hücreleri yerelleştirmekte zorlandığını, buna karşılık hücrelere **açık metinsel/alfanümerik kimlik (text symbol)** verildiğinde Claude, ChatGPT ve Gemini 3 ailelerinde hücre doğruluğunun `%60–73` bandından **`%84–91`** bandına (F1 skorunda **+34 ila +54 puan** artış) sıçradığını göstermiştir.

4. **Gemini & Gemma 4 Görsel Token Matematiği:**
   - Google Cloud & Gemini API resmi dokümantasyonuna göre `media_resolution` token bütçeleri:
     - `MEDIA_RESOLUTION_LOW`: **280 token**
     - `MEDIA_RESOLUTION_MEDIUM`: **560 token**
     - `MEDIA_RESOLUTION_HIGH`: **1120 token**
     - `MEDIA_RESOLUTION_ULTRA_HIGH`: **2240 token**
   - Gemma 4 Vision dokümantasyonuna göre değişken çözünürlük bütçeleri **70, 140, 280, 560 veya 1120 token** olup her görsel token, `3×3` komşu yamanın ortalamasından oluşur (`1120 token = 10.080 başlangıç yaması`).
   - Bu bütçe ızgara boyutlarına bölündüğünde hücre başına düşen görsel temsil yoğunluğu şöyledir:

| Izgara Düzeni | Fotoğraf / İstek | `HIGH` (1120 tok) Hücre Başına Token | `MEDIUM` (560 tok) Hücre Başına Token | RPD Tasarrufu (vs Tekil) | Sızıntı / Bağlama Riski |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Tekil (`multi_image`, `LOW`) | 1 | — (280 tok/foto) | — | 1× | En düşük |
| **2×2** | 4 | **280 tok/hücre** | 140 tok/hücre | 4× | Düşük (yüksek detay) |
| **3×3 (Mevcut)** | 9 | **~124 tok/hücre** | ~62 tok/hücre | **9×** | Orta (metin rozeti + gutter ile kontrol edilebilir) |
| **4×4** | 16 | **70 tok/hücre** | 35 tok/hücre | 16× | **Yüksek** (küçük metin/yüz ve sınır karışımı riski) |

### 1.2 Mevcut Kod Tabanımızla Bağlantı

- `src/contact_sheet.py` içindeki `build_contact_sheet()` varsayılan olarak `rows=3`, `cols=3`, `cell_size=384`, `header_height=34`, `gutter=8` ve koyu arka plan `(20, 24, 33)` üzerinde sarı `A1..C3` koordinat rozetleri çizer (toplam tuval: `1184 × 1286 px`, JPEG `quality=88`). Bu tasarım, *VISER* ve *arXiv:2602.15950* bulgularıyla (alfanümerik metin çapası + yüksek kontrastlı ayrım çizgisi) doğrudan örtüşmektedir.
- `config.yaml` içinde `contact_sheet_resolution: "HIGH"` (1120 token → hücre başına ~124 token) ve `single_image_resolution: "LOW"` (280 token) tanımlıdır. `choose_grid_dimensions()` fonksiyonu batch boyutu 12'yi aşarsa `4×4`'e kadar çıkabilmektedir.
- `src/vision_analyzer.py` içindeki `_VISION_SYSTEM_INSTRUCTION` Kural 2 ("HÜCRE İZOLASYONU / SIZINTI YASAĞI") ve `run_analyze()` içindeki düşük güven yeniden doğrulaması (`cell_res.confidence < low_confidence_threshold`, eşik `0.65`) hücre sızıntısına karşı aktif savunma hattıdır.
- **Kritik Boşluk:** `vision_queue` şu an veritabanından gelen sıraya göre paketlenmektedir; `4×4` seçildiğinde hücre başına 70 tokene düşülmesi, özellikle belge/slayt/küçük yüz içeren karelerde kaliteyi hızla düşürebilir. Ayrıca `build_contact_sheet()` içine konulan fotoğraflar görsel/zamansal benzerliğe göre değil, karışık sırada dizildiğinde *Collage Prompting* bulgularına göre çapraz bağlam sızıntısı artabilir.

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **Adaptif Izgara Yoğunluğu (Adaptive Grid Sizing):**
   - `config.yaml` altında `grid_rows: 3, grid_cols: 3` varsayılan olarak korunmalı, `4×4` yalnızca açık kullanıcı seçimiyle açılmalıdır.
   - Metin/belge yoğunluğu yüksek veya `source_hint == "whatsapp"` / yüksek kenar yoğunluklu kareler için dinamik olarak **`2×2`** (hücre başına 280 token) seçen bir kural eklenmelidir.
2. **Gutter ve Yama-Sınırı (Patch-Boundary) Hizalaması:**
   - *Grid2Matrix* bulgularına göre hücre sınırlarının VLM vision encoder yama sınırlarına (tipik olarak 14px veya 16px katları) denk gelmesi kanama hatalarını azaltır. `cell_size=384` (16 ve 24'ün tam katı) iyidir; `header_height=34` ve `gutter=8` değerlerinin toplam slot yüksekliği (`418 + 8 = 426`) yerine **16'nın tam katına** (ör. `header_height=32`, `gutter=16` → `slot_h=416`, `slot_w+gutter=400`) yuvarlanması test edilmelidir.
3. **Kontrollü A/B Sızıntı Testi (Benchmark):**
   - 90 etiketli fotoğraftan oluşan bir doğrulama setinde `2×2 (HIGH)`, `3×3 (HIGH)`, `3×3 (MEDIUM)` ve `4×4 (HIGH)` düzenlerinin: (i) yanlış albüm eşleştirme oranı, (ii) komşu hücreden mekan/tema sızıntı oranı, (iii) `low_conf_reverified` oranı ve (iv) toplam görsel token/RPD maliyeti ölçülmelidir.

---

## 2. Çoklu-Model Yönlendirme ve Kademelendirme (Multi-Model Routing / Cascading)

### 2.1 Literatür & Teknik Bulgular

Tek bir pahalı veya düşük kotalı modeli tüm girdilere uygulamak yerine, görev zorluğuna ve kota durumuna göre modelleri birleştiren iki ana paradigma vardır: **Ön-Yönlendirme (Routing)** ve **Kademelendirme (Cascading)**.

1. **FrugalGPT (*arXiv:2305.05176*, Chen, Zaharia & Zou):**
   - En ucuz/hızlı modelden başlayarak sırayla modelleri çağıran ve her adımda bir **güvenilirlik skorlayıcısı (reliability scorer)** eşiği aşarsa duran kademeli mimariyi (LLM Cascade) tanımlamıştır.
   - Deneylerde GPT-4 doğruluğunu koruyarak **%98'e varan maliyet düşüşü** veya aynı maliyetle **+%4 doğruluk artışı** raporlanmıştır.
   - **Kritik Uyarı:** Elle sabitlenmiş ("confidence < 0.65 ise yükselt") eşikler kalibre edilmezse ya sessiz hata sızıntısına ya da gereksiz çift ödemeye (double-paying) yol açar; eşiklerin doğrulama verisinden elde edilen maliyet-kalite eğrisine göre kalibre edilmesi gerekir.

2. **RouteLLM (*arXiv:2406.18665*, Ong et al., LMSYS):**
   - İstek gönderilmeden önce hangi modelin seçileceğine karar veren, insan tercih verisiyle (Chatbot Arena) eğitilmiş 4 açık kaynaklı yönlendirici (matrix factorization, similarity-weighted ranking, BERT classifier, causal-LLM classifier) sunmuştur.
   - GPT-4 kalitesinin **%95'ini koruyarak** MT-Bench'te **>%85**, MMLU'da **%45**, GSM8K'da **%35** maliyet tasarrufu sağlamıştır.

3. **Modern Kademelendirme & Kalibrasyon (2025–2026):**
   - **Dynamic Model Routing and Cascading Survey (*arXiv:2603.04445*):** Modern yönlendirme sistemlerini üç aşamalı bir hat olarak tanımlar: *(1) Pre-router* (girdi karmaşıklığına göre ilk model seçimi), *(2) Quality Estimator* (çıktı güvenilirliği — logprobs, şema tutarlılığı veya hafif doğrulayıcı), *(3) Escalation Policy* (üst modele veya tekil yüksek çözünürlüğe terfi).
   - **RouteNLP (*arXiv:2604.23577*, 2026):** Conformal cascading ile 4 katmanlı model portföyünde FrugalGPT (`cost ratio 0.284`, `quality 0.967`) ve RouteLLM'i (`cost ratio 0.246`, `quality 0.969`) kıyaslamış; **kapalı döngü kalibrasyon** ile maliyet oranını `0.159`'a çekerken kaliteyi `0.971`'de tutmuştur. İkili (2-tier) statik sistemlerin, katmanlı/uyarlanabilir yönlendirmeye göre **2.1–3.4× daha maliyetli** olabildiğini göstermiştir.

4. **Gemini ↔ Gemma 4 Maliyet ve Kota Profili:**
   - OpenRouter / Google Cloud API verilerine göre `gemma-4-31b-it` açık ağırlıklı barındırma maliyeti **\$0.05–\$0.072 / 1M giriş token**, **\$0.10–\$0.222 / 1M çıkış token** (262K bağlam, yerel görsel + yapısal JSON desteği) bandındadır ve Google AI Studio ücretsiz katmanında ayrı bir RPD/RPM havuzuna sahiptir.

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml`:
  - `model: "gemini-3.5-flash-lite"` (birincil görsel model)
  - `fallback_model: "gemma-4-31b-it"` (kota/429 yedeği)
  - `text_model: "gemma-4-31b-it"` (`run_backfill_taxonomy()` ve metin işleri için sıfır Vision kotası)
  - `low_confidence_threshold: 0.65`
- `src/vision_analyzer.py` içinde şu an **iki ayrı ama birbirine bağlanmamış** mekanizma çalışmaktadır:
  1. **Kota Tabanlı Reaktif Yedekleme (`_call_structured`):** `primary` model `429 / RESOURCE_EXHAUSTED` döndürdüğünde o istek için `fallback` (`gemma-4-31b-it`) çağrılır. Ancak **yapışkan devre kesici (sticky circuit-breaker)** yoktur: `primary` günlük kotayı (`is_daily_quota_error`) doldurduğunda bile sonraki her batch önce `primary`'yi deneyip hata alır ve gecikme ekler!
  2. **Güven Tabanlı Çözünürlük Kademelendirmesi (`run_analyze`):** Contact-sheet içindeki bir hücrede `cell_res.confidence < 0.65` ise aynı modelle `analyze_single_photo()` çağrılır; ancak burada `single_image_resolution: "LOW"` (280 token) kullanılır ve daha güçlü bir modele veya `MEDIUM`/`HIGH` çözünürlüğe yükseltme yapılmaz.
  3. **Sıfır-Token Katman 0 (Tier-0 Pre-router):** `detect_zero_token_noise()` + `assign_burst_groups()` aslında klasik bir kademeli mimarinin **0. katmanıdır** (sıfır maliyetli deterministik filtre).

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **Yapışkan Devre Kesici (Sticky Quota Circuit-Breaker):**
   - `GeminiVisionService` içine `primary_exhausted_until: float` (RPM için 60–120 sn bekleme, `is_daily_quota_error` için oturum boyu kalıcı geçiş) eklenmelidir. Böylece günlük kota dolduğunda sonraki 200 batch boşuna `primary`'ye vurmadan doğrudan `gemma-4-31b-it`'e yönlendirilir.
2. **İki Eksenli Kademelendirme (Confidence + Disagreement Escalation):**
   - `confidence` alanı LLM'in kendi ürettiği (self-reported) bir sayı olduğu için aşırı özgüvenli (overconfident) olabilir. Yalnızca `confidence < 0.65` değil, şu **nesnel çelişki sinyalleri** de tekil doğrulama (veya üst model) tetikleyicisi yapılmalıdır:
     - `matched_existing_album != ""` ama `existing_album_titles` içinde yok (halüsinasyonlu albüm adı),
     - `suggested_album` içinde tarih/yasaklı torba kelime tespit edilip `sanitize_thematic_title()` tarafından kırpılmış olması,
     - `primary_domain == "other"` veya `visual_summary` kelime sayısının `< 4` olması.
3. **Maliyet-Duyarlı Ön-Yönlendirme (Pre-routing):**
   - Metin/taksonomi backfill (`run_backfill_taxonomy`) ve albüm zenginleştirme (`enrich_album_batch`) zaten ayrılmıştır; buna ek olarak **yüksek gürültü olasılıklı** ama ön-filtreyi kıl payı geçen adaylar (ör. `0.15 <= flat_ratio < 0.22` veya `28 <= sharpness < 45`) düşük maliyetli yerel/fallback modele, kritik tatil/etkinlik kareleri birincil modele yönlendirilebilir.
4. **Karar Günlüğü ve Eşik Kalibrasyonu:**
   - Her kademelendirme kararını (`grid_conf`, `reverify_triggered`, `label_changed_after_reverify`) SQLite `api_usage` veya yeni bir `routing_audit` tablosuna loglayıp `low_confidence_threshold` değerinin gerçekten etiket değiştirdiği (katma değer ürettiği) noktayı ölçmek gerekir.

---

## 3. Yapısal Çıktı Güvenilirliği (`response_schema` / Constrained Decoding vs Prompt Tabanlı JSON)

### 3.1 Literatür & Teknik Bulgular

Üretim ortamında VLM çıktılarının doğrudan SQLite ve kümeleme hattına beslenmesi, hem **sözdizimsel geçerlilik (syntactic validity)** hem de **anlamsal doğruluk (value accuracy)** gerektirir.

1. **JSONSchemaBench (*arXiv:2501.10868*, Geng et al., 2025):**
   - 10.000 gerçek dünya JSON şeması üzerinde 6 kısıtlı çözümleme (constrained decoding) motorunu (**Guidance, Outlines, llama.cpp, XGrammar, OpenAI, Gemini**) karşılaştırmıştır.
   - Temel bulgular:
     - "JSON Schema desteği" ikili (evet/hayır) değil, bir spektrumdur; en kapsamlı motor en dar motorun **2 katı** şema özelliğini destekler.
     - Kısıtlı çözümleme (constrained decoding), şema uyumluluğunu neredeyse %100'e çıkarırken aşağı akış (downstream) görev doğruluğunu da **+%4'e kadar** iyileştirebilmektedir.
2. **XGrammar (*arXiv:2411.15100*, Dong et al.):**
   - Sözlükteki (vocabulary) bağlamdan bağımsız tokenları önceden maskeleyip GPU yürütmesiyle çakıştırarak önceki kısıtlı çözümleme yaklaşımlarına göre **100×'e varan hızlanma** ve uçtan uca neredeyse sıfır gecikme ek yükü elde etmiştir (Ollama / llama.cpp / vLLM ekosisteminde aktif kullanılmaktadır).
3. **Biçim Kısıtlarının Akıl Yürütmeye Etkisi — *Let Me Speak Freely?* (*arXiv:2408.02442*, Tam et al., 2024):**
   - Katı JSON/XML/YAML kısıtlamalarının, modelden doğrudan etiket/sınıf üretmesi istendiğinde **akıl yürütme (reasoning) performansını düşürebildiğini** göstermiştir.
   - **Çözüm (Schema Ordering / Field-First CoT):** Şemada önce serbest metinli betimleme/gerekçe alanının (`visual_summary`), ardından kategorik sınıflandırma alanlarının (`primary_domain`, `suggested_album`) yer alması, otoregresif üretim sırasında modelin önce görseli betimleyip sonra sınıflandırmasını sağlayarak bu kaybı telafi eder.
4. **Geçerli JSON ≠ Doğru JSON — *The Structured Output Benchmark* (*arXiv:2604.25359*, 2026):**
   - 21 model üzerinde yapılan ablasyonda **JSON Pass Rate** ile **Value Accuracy** arasındaki büyük makas ölçülmüştür (tüm modeller >%84 JSON Pass sağlarken hiçbiri %80.4 Value Accuracy'yi geçememiştir).
   - **Gemini API Ablasyon Sonuçları (Prompt-only vs Explicit `response_schema`):**

| Model | JSON Pass (Sadece Prompt) | JSON Pass (`+response_schema`) | Değer Doğruluğu (Prompt) | Değer Doğruluğu (`+response_schema`) |
| :--- | :---: | :---: | :---: | :---: |
| **Gemini-2.5-Flash** | %86.0 | **%95.6 (+9.6 puan)** | %23.7 | **%27.0 (+3.3 puan)** |
| **Gemini-3-Flash-Preview** | %77.3 | **%86.9 (+9.6 puan)** | %19.0 | **%21.2 (+2.2 puan)** |

5. **Gemini API Resmi Şema Kısıtları (`ai.google.dev`):**
   - Gemini `response_schema` (OpenAPI 3.0 alt kümesi); `properties`, `required`, `enum`, `nullable`, `items`, `minItems`, `maxItems`, `minimum`, `maximum` ve `propertyOrdering` alanlarını destekler.
   - **Kritik Detay:** `minLength`, `maxLength`, `minProperties` ve `maxProperties` kısıtları sunucu tarafında çözümleme sırasında **uygulanmaz / sessizce soyulur**; uygulama katmanında (Pydantic) doğrulanmalıdır. Ayrıca resmi dokümantasyon, `response_schema` aktifken aynı şemayı metin prompt içine tekrar kopyalamamayı ("unexpected or low quality results" uyarısı) önerir.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py` içindeki `_invoke_model_structured()` fonksiyonu, akademik bulgularla yüksek uyum içindedir:
  - Önce `response_mime_type="application/json"` + `response_schema=response_schema` + `temperature=0.0` ile **constrained decoding** dener.
  - Eğer model/uç nokta şema modunu desteklemezse (`_is_schema_unsupported_error`), otomatik olarak `response_schema.model_json_schema()`'yı prompt sonuna ekleyip `extract_json_object()` + Pydantic `model_validate_json()` ile **prompt-tabanlı yedek yola** düşer.
  - `GridCellAnalysis` şemasında `visual_summary` alanının `primary_domain`, `activity_label` ve `suggested_album` alanlarından **önce** gelmesi, *Tam et al. (2024)* bulgusundaki "önce betimle, sonra sınıfla" ilkesini zaten karşılamaktadır.
- **Kritik Boşluklar:**
  1. `response_schema` kullanıldığında Gemini API, Pydantic modelinin alan sırasını her zaman garanti etmeyebilir; `propertyOrdering` açıkça tanımlanmazsa JSON anahtarları alfabetik üretilebilir (bu durumda `activity_label` veya `confidence`, `visual_summary`'den önce üretilir ve otoregresif akıl yürütme avantajı kaybolur!).
  2. Prompt-tabanlı yedek yolda (`use_schema_config=False`), `extract_json_object()` kırpılmış veya tek bir tırnak hatası olan JSON'da `ValidationError` fırlatıp tüm 9 fotoğraflık batch'i başarısız kılar (`_is_retryable_api_error` ise `ValueError` alt sınıfı olan Pydantic `ValidationError`'ı yeniden denemez!).

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **Kesin Alan Sıralaması (`propertyOrdering`):**
   - `ContactSheetResponse` ve `GridCellAnalysis` için Gemini `response_schema` üretiminde `propertyOrdering` sırasının kesinlikle `["cell", "visual_summary", "primary_domain", "social_context", "activity_label", "theme", "tags", "suggested_album", "matched_existing_album", "is_noise", "noise_type", "confidence"]` olması doğrulanmalıdır. Özellikle `confidence` en sonda üretilmelidir ki model kendi çıktısını gördükten sonra güven puanı atasın.
2. **Kısmi JSON Kurtarma ve `ValidationError` Yeniden Deneme:**
   - `use_schema_config=False` yolunda (ör. yerel Ollama/Gemma fallback'inde) Pydantic `ValidationError` oluştuğunda, tüm batch'i düşürmek yerine: (a) `grid_evaluations` dizisindeki geçerli hücreleri tek tek kurtaran kısmi ayrıştırıcı (per-item lenient validation) eklenmeli, (b) eksik kalan hücreler doğrudan tekil doğrulamaya düşürülmelidir.
3. **Enum Kısıtlamalarının Sıkılaştırılması:**
   - `primary_domain`, `social_context` ve `noise_type` alanlarının Pydantic tarafında `Literal[...]` (OpenAPI `enum`) olarak tanımlı kalması sağlanmalı; `matched_existing_album` için ise mevcut albüm sayısı küçükse (`<= 30`) dinamik `enum` (mevcut albüm adları + `""`) geçirilerek albüm adı halüsinasyonu sıfırlanmalıdır.

---

## 4. Çok Dilli (`tr`/`en`) Taksonomi ve Kültürel Bağlam Kalitesi

### 4.1 Literatür & Teknik Bulgular

Fotoğraf sınıflandırma ve albüm adlandırma yalnızca nesne tespiti (object detection) değil, **kültürel bağlam ve dilbilimsel doğallık** problemidir (ör. Türk kültüründe *bayram sofrası*, *kına gecesi*, *yayla gezisi*, *çay bahçesi*, *kampüs mezuniyeti* gibi kavramlar İngilizce doğrudan çeviriyle anlam kaybeder).

1. **MaRVL — Çok Kültürlü ve Çok Dilli Görsel Akıl Yürütme (*Liu et al., 2021*; analiz: *arXiv:2509.22123*):**
   - İngilizce veri setlerinin çevirisi yerine **Türkçe dahil 5 dilde** (Türkçe, Swahili, Çince, Endonezce, Tamilce) anadil konuşurlarınca yerel görseller ve yerel kavramlarla sıfırdan oluşturulmuştur.
   - Çeviri tabanlı kıyaslamaların aksine, kültüre özgü görsel kavramlarda (yemekler, törenler, mimari, günlük yaşam) İngilizce ağırlıklı eğitilmiş VLM'lerin performansının keskin biçimde düştüğünü göstermiştir.
2. **Crossmodal-3600 (XM3600, *arXiv:2205.12522*, Google Research):**
   - 36 dilde (Türkçe dahil) coğrafi olarak çeşitlendirilmiş 3.600 görsel için çeviri artefaktı olmadan doğrudan insan tarafından yazılmış açıklamalar sunar. Çok dilli VLM değerlendirmesinde çeviri yanlılığını (translationese) ölçmek için standart referanstır.
3. **Multilingual CLIP & Türkçe Görsel-Metin Temsil Kalitesi (*arXiv:2502.06600*, 2025):**
   - Çok dilli ve çok kültürlü görsel-metin eşleştirmede (MaRVL/XVNLI) Türkçe üzerinde doğrudan çok dilli modellerin (`ML`) doğruluğu **%93.5 (Acc1) / %87.0 (Acc2)** iken, İngilizceye çevirerek çalışan (`EN`) hattın **%87.7 / %79.1** seviyesinde kaldığı (Türkçe yerel model lehine **+5.8 ila +7.9 puan** fark) gösterilmiştir. Bu sonuç, Türkçe görsel-metin görevlerinde "önce İngilizceye çevir" yaklaşımının kültürel nüans kaybına yol açtığını kanıtlar.
4. **Türkçe Görsel Açıklama Veri Setleri ve Çeviri Etkisi (*arXiv:2407.09495*):**
   - *TasvirEt* (Unal et al., 2016) ve *MS-COCO TR* (Golech et al., 2022) çalışmaları, Türkçe gibi eklemeli (agglutinative) dillerde doğrudan üretilen başlıkların doğal tamlama yapısını koruduğunu; makine çevirisiyle üretilen başlıkların ise yapay ve aşırı genel kaldığını raporlamaktadır.
5. **Kültürel Üstveri Çıkarımı — *Appear2Meaning* (*arXiv:2604.07338*, 2026):**
   - VLM'lerin görüntülerden yapılandırılmış kültürel üstveri (köken, dönem, yerel bağlam) çıkarımında kültürler arasında ciddi performans dalgalanması yaşadığını; ancak **önce görsel betimleme → ardından yapısal alana eşleme (two-stage grounding)** yaklaşımının doğruluğu belirgin biçimde artırdığını göstermiştir.

### 4.2 Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py`, `config.yaml` içindeki `vision.language: "tr" | "en"` ayarına göre tamamen ayrı yazılmış yerel sistem yönergeleri (`_VISION_SYSTEM_INSTRUCTION` ve `_VISION_SYSTEM_INSTRUCTION_EN`, `_ENRICHMENT_SYSTEM_INSTRUCTION`, `_TAXONOMY_BACKFILL_INSTRUCTION`) kullanmaktadır. Bu tasarım *XM3600* ve *arXiv:2502.06600* bulgularıyla (çeviriye dayanmadan hedef dilde doğrudan üretim) uyumludur.
- Yapısal taksonomi alanları (`primary_domain`, `social_context`) dil-bağımsız İngilizce enum sabitleri (`travel`, `food_cafe`, `campus_work`, `family_gathering` vb.) olarak tutulurken, kullanıcıya dönük `visual_summary`, `activity_label`, `theme` ve `suggested_album` alanları hedef dilde (`tr` veya `en`) üretilmektedir. Bu **hibrit tasarım** (kanonik İngilizce ontoloji + yerel dil yüzey metni) kümeleme ve kural motoru için en doğru mimaridir.
- `config.yaml` içinde `embedding_model: "gemini-embedding-001"` ve yerel alternatif olarak `ollama_embedding_model: "bge-m3"` (100+ dilde güçlü Türkçe desteği olan çok dilli gömme modeli) bulunmaktadır.
- **Kritik Boşluklar:**
  1. `_VISION_SYSTEM_INSTRUCTION` içindeki `suggested_album` ve `activity_label` örnekleri geneldir; Türkçeye özgü kültürel sahneler (ör. *Kahvaltı & Çay Sofraları*, *Bayram & Aile Ziyaretleri*, *Tarihi Camiler ve Çarşılar*, *Sahil ve Yayla Gezileri*) için few-shot yönlendirme yoktur. Bu nedenle modeller zaman zaman "Yemek ve İçecek", "Bina ve Mimari" gibi İngilizce kalıp çevirisi ("Food and Drinks", "Buildings and Architecture") tarzı soğuk/genel başlıklar üretebilmektedir.
  2. `primary_domain` listesi (13 kategori) genel amaçlıdır; Türkçedeki `ekran görüntüsü`, `fiş/fatura`, `slayt/tahta` ayrımı iyi çalışsa da, İngilizce/Türkçe karma isimli mevcut albümlerde (`matched_existing_album`) dil-ötesi eşleştirme (cross-lingual matching) yönergede açıkça teşvik edilmemektedir.

### 4.3 Uygulanabilir Geliştirme Önerileri

1. **Kültürel Few-Shot Çapa Örnekleri (TR & EN Ayrı):**
   - `_VISION_SYSTEM_INSTRUCTION` içine 3–4 kısa pozitif/negatif Türkçe albüm adlandırma örneği eklenmelidir (ör. ❌ *"Yemek ve İçecek"* → ✅ *"Kahvaltı ve Kafe Buluşmaları"*; ❌ *"İnsanlar ve Etkinlik"* → ✅ *"Mezuniyet ve Kampüs Anıları"*).
2. **Dil-Ötesi Mevcut Albüm Eşleştirme Kuralı:**
   - Kullanıcının kütüphanesinde İngilizce adlandırılmış mevcut bir albüm (ör. `"Istanbul Architecture"`) varken `language: "tr"` seçiliyse, modelin bunu anlamca eşleştirebileceğini açıkça belirten bir cümle Kural 4'e eklenmelidir.
3. **Türkçe Morfolojik Normalizasyon (Kümeleme Öncesi):**
   - Aynı temanın farklı eklerle parçalanmasını önlemek için (ör. *"Doğa Yürüyüşü"* vs *"Doğa Yürüyüşleri"*) `suggested_album` ve `tags` alanlarında hafif Türkçe tekilleştirme/normalizasyon veya `bge-m3` / `gemini-embedding-001` üzerinde Türkçe eşanlamlılık eşik doğrulaması yapılmalıdır.

---

## 5. Tamamen Çevrimdışı Yerel VLM Alternatifleri (Ollama / llama.cpp — 8–16 GB RAM / Tüketici Donanımı)

### 5.1 Literatür & Teknik Bulgular

API kotası, internet bağımlılığı ve kişisel fotoğraf gizliliği (privacy) nedeniyle tamamen yerel (offline) VLM çalıştırma kapasitesi 2025–2026 döneminde tüketici donanımında (8–16 GB VRAM veya 16 GB birleşik RAM) üretim kalitesine ulaşmıştır.

1. **Öne Çıkan Yerel VLM Aileleri (8–16 GB Donanım Sınıfı):**
   - **Gemma 4 (E4B / 12B / 26B-A4B MoE):**
     - `Gemma 4 E4B` (etkin ~4.5B, QAT `Q4_0` dosya boyutu **~5.15 GB**, Ollama çekimi 6.6–9.5 GB): **8 GB VRAM** kartlarda ve 16 GB RAM'li dizüstü bilgisayarlarda rahatça çalışır; değişken görsel token bütçesini (70–1120 token) destekler.
     - `Gemma 4 12B` (QAT `Q4_0` **~6.98 GB**, 64K bağlamda ~7.8 GiB): **12–16 GB VRAM** veya 16 GB Apple Silicon (M4) için en dengeli çok modlu seçenek.
     - `Gemma 4 26B-A4B` (MoE, QAT): 16 GB VRAM'de kısmi CPU offload ile çalışabilir (`llama.cpp` + `--cpu-moe` veya `q8_0` KV cache ile optimize edilir); 18–24 GB VRAM'de tam GPU hızına ulaşır.
   - **Qwen2.5-VL 7B & Qwen3-VL 8B / Qwen3.5 9B (*Qwen2.5-VL Technical Report*, 2025):**
     - **Dinamik yerel çözünürlük (Native Dynamic Resolution)** ve **Window Attention** sayesinde contact-sheet gibi yüksek çözünürlüklü veya alışılmadık en-boy oranlı görüntülerde kırpma/bozulma olmadan üstün performans verir.
     - Çok dilli metin/OCR (Türkçe dahil) ve belge/fiş tanımada açık modellerin lideridir.
     - `qwen2.5vl:7b` ve `qwen3-vl:8b` (`Q4_K_M`, **~6.0–6.2 GB VRAM**) doğrudan `ollama run` ile 8 GB VRAM GPU'larda çalışır.
   - **MiniCPM-V (v2.6 / 4.5 / 4.6, OpenBMB):**
     - `MiniCPM-V 2.6` (8B, ~5.5 GB Ollama) ve `MiniCPM-V 4.5` (8.7B, Q4 ~6 GB VRAM; OpenCompass ortalaması **77.0** raporlanmaktadır): **8 GB VRAM** sınıfında RTX 4070 üzerinde **~12–18 token/sn**, Apple Silicon üzerinde **~15–20 token/sn** hızla yapısal JSON üretebilir.
     - `MiniCPM-V 4.6` (~1.6 GB): 4 GB VRAM veya yalnızca CPU çalışan uç (edge) cihazlar için ultra hafif alternatiftir.
   - **PaliGemma 2 (*arXiv:2412.03555*, Google, 2024):**
     - SigLIP-So400m + Gemma 2 (3B / 10B / 28B) mimarisindedir (`224×224`, `448×448`, `896×896` çözünürlük). Ancak PaliGemma 2 bir genel sohbet/zero-shot JSON modeli değil, **görev-özel ince ayar (fine-tuning / transfer learning)** için tasarlanmıştır. Dolayısıyla sıfırdan prompt ile karmaşık 9-hücreli Türkçe contact-sheet JSON üretimi için uygun değildir; ancak ince ayarlı bir **Tier-0 gürültü/kategori sınıflandırıcısı** olarak çok hızlıdır.

2. **Donanım Katmanlarına Göre Karşılaştırma Tablosu (Q4 Kuantizasyon):**

| Model | Boyut (Q4) | Min. VRAM / RAM | Hız (RTX 4070 / 16GB GPU) | Türkçe + OCR | Contact-Sheet Uygunluğu | Ollama / llama.cpp |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Gemma 4 E4B (QAT)** | ~5.2–6.6 GB | 8 GB VRAM / 16 GB RAM | Yüksek (~20–30 tok/s) | İyi | Orta-İyi (2×2 önerilir) | Her ikisi |
| **Qwen2.5-VL 7B / Qwen3-VL 8B** | ~6.0–6.2 GB | 8 GB VRAM / 16 GB RAM | Orta-Yüksek (~15–22 tok/s) | **Çok İyi** | **Yüksek** (dinamik çözünürlük) | Her ikisi |
| **MiniCPM-V 2.6 / 4.5 (8B)** | ~5.5–6.0 GB | 8 GB VRAM / 16 GB RAM | ~12–18 tok/s | İyi | İyi (2×2 / 3×3) | Ollama (2.6) / llama.cpp (4.5) |
| **Gemma 4 12B (QAT)** | ~7.0–8.0 GB | 12–16 GB VRAM / 16 GB Mac | ~12–18 tok/s | Çok İyi | **Yüksek** (3×3 destekli) | Her ikisi |
| **PaliGemma 2 (3B/10B)** | ~2.5–6.5 GB | 6–12 GB VRAM | Çok Yüksek | Sınırlı (FT gerekir) | Düşük (tekil FT için) | llama.cpp / HF |

3. **Ollama & llama.cpp Kritik Yapılandırma Tuzakları:**
   - **Varsayılan Bağlam Penceresi (4K Context Trap):** Ollama, 24 GB altı VRAM'e sahip GPU'larda `num_ctx` değerini varsayılan olarak **4096 token** başlatır. `3×3` contact-sheet görsel tokenları + sistem yönergesi + mevcut albüm kataloğu + 9 hücrelik JSON çıktısı kolayca 4K sınırını aşabilir; bu nedenle `num_ctx: 8192` açıkça gönderilmelidir.
   - **GBNF / Yapısal Çıktı Desteği:** Ollama'nın `/api/chat` uç noktası `format: <json_schema>` parametresiyle **llama.cpp GBNF grammar constrained decoding** uygular; böylece yerel modellerde bile Pydantic şemasına %100 sözdizimsel uyum sağlanır.

### 5.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` içinde `ollama_base_url: "http://127.0.0.1:11434"` ve `ollama_embedding_model: "bge-m3"` halihazırda mevcuttur (embedding tarafında Ollama desteği kuruludur).
- Ancak `src/vision_analyzer.py` içindeki `GeminiVisionService` yalnızca `google.genai.Client` ile bulut API'sine bağlıdır; henüz bir `vision.provider: "gemini" | "ollama"` soyutlaması yoktur.
- `privacy.send_person_names_to_llm: false` ayarı gizlilik odaklı bir başlangıçtır, fakat tam gizlilik isteyen kullanıcılar için fotoğrafların hiç buluta çıkmadığı **%100 yerel Ollama Vision modu** eksik halkadır.

### 5.3 Uygulanabilir Geliştirme Önerileri

1. **`OllamaVisionService` Sağlayıcı Soyutlaması:**
   - `config.yaml` altına `vision.provider: "gemini" | "ollama"` ve `vision.ollama_vision_model: "qwen2.5vl:7b"` (veya `"gemma4:e4b"` / `"gemma4:12b"`) alanları eklenmelidir.
   - Ollama `/api/chat` isteğinde `images: [base64_jpeg]`, `format: response_schema.model_json_schema()`, `options: {"temperature": 0.0, "num_ctx": 8192}` gönderilerek mevcut `ContactSheetResponse` Pydantic şeması birebir yeniden kullanılmalıdır.
2. **Yerel Donanım İçin Otomatik 2×2 Izgara Düşümü:**
   - `provider == "ollama"` ve 8B altı/8B sınıfı bir yerel model seçildiğinde (ör. `gemma4:e4b`, `qwen2.5vl:7b`), *Grid2Matrix* bulgularına paralel olarak varsayılan ızgara otomatik `2×2` (veya tekil görüntü) moduna çekilmeli; böylece 8 GB VRAM üzerinde hem KV-cache taşması hem de uzamsal bağlama kaybı önlenmelidir.
3. **Hibrit Gizlilik / Kota Yedeği:**
   - Bulut `gemini-3.5-flash-lite` + `gemma-4-31b-it` günlük kotalarının ikisi de tükendiğinde (`DailyQuotaExhaustedError`), istenirse otomatik olarak yerel Ollama VLM'e devreden 3. katman (`tier-3 local fallback`) seçeneği eklenebilir.

---

## 6. Düşük Maliyetli Video Anahtar Kare (Keyframe) Çıkarımı ve Özetleme

### 6.1 Literatür & Teknik Bulgular

Kişisel fotoğraf kütüphanelerinde videolar genellikle toplam öğe sayısının %5–%15'ini oluşturur; ancak ham video akışını doğrudan VLM'e yüklemek (ör. 1 FPS'te 60 saniyelik video = 60 kare × 280 token = **16.800 token/video**) hem kota hem bant genişliği açısından sürdürülemezdir. Akademik literatür, videoyu **tek bir contact-sheet görseline sıkıştırmanın** olağanüstü verimli olduğunu kanıtlamaktadır:

1. **IG-VLM (*arXiv:2403.18406*, "An Image Grid Can Be Worth a Video"):**
   - Bir videodan örneklenen kareleri tek bir **görüntü ızgarasına (image grid / contact sheet)** yerleştirip standart bir görüntü-tabanlı VLM'e göndermenin, 10 farklı video soru-cevap (VideoQA) kıyaslamasında sıfır-atışlı (zero-shot) olarak özelleşmiş video modellerini yakaladığını veya geçtiğini göstermiştir.
   - **Tasarım Bulguları:**
     - Kare dizilimi soldan sağa, yukarıdan aşağıya (kronolojik okuma sırası) ve kareye yakın en-boy oranında (`2×2` = 4 kare veya `2×3` = 6 kare) olmalıdır.
     - Aşırı yoğun ızgaralarda (ör. `4×4` = 16 kare) çözünürlük kaybı uzamsal ve zamansal detayları bozmaktadır; kısa kişisel klipler (5–60 sn) için **4–6 karelik (`2×2` veya `2×3`) ızgara** en iyi maliyet/doğruluk dengesini verir.
2. **Sahne Değişimi Tespiti vs Tekdüze (Uniform) Örnekleme (*arXiv:2506.00667*, Korolkov, 2025):**
   - Üretim ölçekli video analizinde tekdüze örnekleme, kamera sarsıntısı veya bulanık geçiş karelerini seçme riski taşır.
   - Önerilen hafif (deep model gerektirmeyen) iki aşamalı boru hattı:
     1. **Ön Örnekleme:** `ffmpeg` ile video en fazla **1–2 FPS** hızında ve düşük çözünürlükte (`256×144`) çözülür.
     2. **Adaptif Sahne Sınırı Tespiti:** Komşu kareler arası renk histogramı / piksel gradyan farkı (`Δ(f_t, f_{t-1})`) hesaplanır; kısa kliplerde eşik düşürülür, 3'ten az sahne bulunursa içerik-tabanlı yedek geçiş uygulanır. Minimum sahne uzunluğu (`minlen`) ablasyonu, `3–5 sn`'nin gürültülü/tekrarlı kesimler ürettiğini, orta/uzun videolarda `10–15 sn`'nin ideal olduğunu göstermiştir.
     3. **Bileşik Kalite Puanlı Anahtar Kare Seçimi:** Her sahne segmenti içinden rastgele kare yerine şu hafif puanı maksimize eden kare seçilir:
        $$\text{score}(f_t) = \alpha \cdot \text{Sharpness}(f_t) + \beta \cdot \text{Brightness}(f_t)$$
        (Buradaki `Sharpness` metriği, bizim `src/contact_sheet.py` içinde halihazırda kullandığımız **Laplacian varyansı** ile birebir uyumludur!)
3. **AKeyS & VideoTree (*arXiv:2503.16032*, 2025):**
   - Tüm kareler için CLIP özelliği çıkarıp k-means kümeleyen *VideoTree*'ye kıyasla, adaptif anahtar kare seçimi (*AKeyS*) aynı doğruluk seviyesinde (%66 EgoSchema) **4× daha az kare** kullanmaktadır. Kişisel video kütüphanesi sınıflandırması (albüm atama) için ağır CLIP/saliency ağları yerine **dHash tekilleştirme + Laplacian keskinlik + zaman yayılımı** kombinasyonu sıfır GPU maliyetiyle benzer verimlilik sağlar.

### 6.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` içinde şu an hem `scan.skip_videos: true` hem de `vision.skip_videos: true` ayarlıdır; yani videolar varsayılan olarak atlanmaktadır.
- Buna karşın altyapıda önemli parçalar şimdiden hazırdır:
  - `src/contact_sheet.py` içindeki `build_contact_sheet()`, `is_video=True` olduğunda hücre başlığına kırmızı **`[VIDEO]`** etiketi basmaktadır.
  - `src/vision_analyzer.py` içindeki `_format_photo_hint()`, `is_video` için `tür=video` ipucunu eklemekte ve `detect_zero_token_noise()` mesajlaşma ekran kayıtlarını (`aspect` + `is_video`) sıfır tokenla yakalayabilmektedir.
  - `src/contact_sheet.py` içindeki `compute_laplacian_sharpness()` ve `compute_dhash_hex()` fonksiyonları, video anahtar kare seçiminin temel yapı taşları olarak doğrudan yeniden kullanılabilir.
- **Kritik Eksiklik:** Google Fotoğraflar'dan video akışı indirmeden yalnızca **tek bir kapak küçük resmi (thumbnail)** alındığında, özellikle ilk karesi siyah/bulanık veya sahne değişimi içeren videolarda sınıflandırma hatalı olur.

### 6.3 Uygulanabilir Geliştirme Önerileri

1. **İki Katmanlı Video Analiz Stratejisi (Zero-Download vs Keyframe Grid):**
   - **Katman A (Sıfır Video İndirme — Varsayılan Hızlı Mod):** Google Fotoğraflar'ın sunduğu kapak küçük resmi (thumbnail) üzerinden `compute_laplacian_sharpness()` kontrolü yap; keskin ve anlamlıysa mevcut `3×3` fotoğraf contact-sheet'ine `[VIDEO]` rozetiyle dahil et (ek maliyet = **0**).
   - **Katman B (Çok Kareli Video Contact-Sheet — IG-VLM Modu):** Yalnızca kapak karesi bulanık/karanlık (`sharpness < 28.0`), düşük güvenli (`confidence < 0.65`) veya süresi uzun (`> 15 sn`) videolarda; `ffmpeg` (veya HTTP range/stream preview) ile **0.5–1 FPS** örnekleyip:
     1. 64-bit `dHash` ile birbirine çok yakın kareleri (`Hamming <= 5`) ele,
     2. Zaman pencereleri içinden `Sharpness (Laplacian) + Brightness` puanı en yüksek **4 kareyi (`2×2`)** seç,
     3. Bu 4 kareyi tek bir `2×2` video contact-sheet'i (`MEDIA_RESOLUTION_MEDIUM` = **560 token/video**) olarak VLM'e gönder (`"Bu 2×2 ızgara tek bir videonun kronolojik 4 karesini gösterir"` yönergesiyle).
2. **Maliyet Karşılaştırması:**
   - 1 dakikalık videoyu doğrudan Gemini Video API'ye göndermek (~16.800 token) yerine `2×2` anahtar kare contact-sheet'i (`MEDIUM` = 560 token) kullanmak **~30× token tasarrufu** sağlar ve mevcut `build_contact_sheet()` + `GridCellAnalysis` yapısını neredeyse hiç değiştirmeden videolara genişletir.

---

## Önceliklendirilmiş Mühendislik Deney Planı

| Öncelik | Alt Alan | Somut Değişiklik / Deney | Beklenen Etki |
| :---: | :--- | :--- | :--- |
| **P0** | Routing (2) | `GeminiVisionService` içine **sticky quota circuit-breaker** (`primary_exhausted_until`) ekle | Günlük kota dolduğunda batch başına gereksiz 429 denemelerini ve gecikmeyi sıfırlar |
| **P0** | Structured Output (3) | `GridCellAnalysis` şemasında açık `propertyOrdering` (`visual_summary` ilk, `confidence` son) + kısmi JSON kurtarma | Sözdizimsel ve anlamsal doğruluk artışı; tek hücre hatasında 9'lu batch kaybını önler |
| **P1** | Contact-Sheet (1) | `header_height=32, gutter=16` yama-hizalaması + 90 fotoğraflık `2×2` vs `3×3` vs `4×4` sızıntı benchmark'ı | Hücreler arası bağlam sızıntısını (bleeding) sayısal olarak ölçer ve azaltır |
| **P1** | Multilingual (4) | TR/EN kültürel few-shot albüm örnekleri + dil-ötesi mevcut albüm eşleştirme kuralı | "Genel torba başlık" oranını düşürür, Türkçe tamlama kalitesini artırır |
| **P2** | Offline VLM (5) | `vision.provider: "ollama"` (`qwen2.5vl:7b` / `gemma4:e4b`, `num_ctx: 8192`, GBNF JSON schema, oto `2×2`) | %100 çevrimdışı / gizlilik odaklı, sıfır API maliyetli çalışma modu |
| **P2** | Video Keyframe (6) | IG-VLM tarzı `2×2` anahtar kare contact-sheet (`dHash` + `Laplacian` + `Brightness`, `MEDIUM` 560 tok) | Ham video API maliyetine kıyasla ~30× token tasarrufuyla `skip_videos: false` desteği |

---

## Kaynaklar ve Referanslar

| # | Başlık / Kaynak | Yazarlar / Kurum | Yıl | Bağlantı |
| :-: | :--- | :--- | :-: | :--- |
| 1 | *Collage Prompting: Budget-Friendly Visual Recognition with GPT-4V* | Xu et al. (NAACL 2025 Findings) | 2025 | https://arxiv.org/pdf/2403.11468.pdf |
| 2 | *Mitigating Cross-Image Information Leakage in Multi-Image Understanding with Large Vision-Language Models (FOCUS)* | arXiv:2508.13744 | 2025 | https://arxiv.org/abs/2508.13744 |
| 3 | *Looking Back and Forth: Cross-Image Attention Calibration and Attentive Preference Learning (CAPL)* | arXiv:2603.07048 | 2026 | https://arxiv.org/html/2603.07048 |
| 4 | *Visual Structures Helps Visual Reasoning: Addressing the Binding Problem in VLMs (VISER)* | arXiv:2506.22146 | 2025 | https://arxiv.org/html/2506.22146v3 |
| 5 | *Can Vision-Language Models See Squares? Text-Recognition Mediates Spatial Reasoning Across Three Model Families* | arXiv:2602.15950 | 2026 | https://ar5iv.labs.arxiv.org/html/2602.15950 |
| 6 | *Grid2Matrix: Revealing Digital Agnosia in Vision-Language Models* | Zhang, Yang et al. (arXiv:2604.09687) | 2026 | https://arxiv.org/pdf/2604.09687 |
| 7 | *FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance* | Chen, Zaharia & Zou (Stanford) | 2023 | https://arxiv.org/abs/2305.05176 |
| 8 | *RouteLLM: Learning to Route LLMs with Preference Data* | Ong et al. (LMSYS) | 2024 | https://ar5iv.labs.arxiv.org/html/2406.18665 |
| 9 | *Dynamic Model Routing and Cascading for Efficient LLM Inference: A Survey* | arXiv:2603.04445 | 2026 | https://arxiv.org/html/2603.04445v2 |
| 10 | *RouteNLP: Closed-Loop LLM Routing with Conformal Cascading and Distillation Co-Optimization* | arXiv:2604.23577 | 2026 | https://arxiv.org/html/2604.23577 |
| 11 | *JSONSchemaBench: Generating Structured Outputs from Language Models: Benchmark and Studies* | Geng et al. (arXiv:2501.10868) | 2025 | https://ar5iv.labs.arxiv.org/html/2501.10868 |
| 12 | *Let Me Speak Freely? A Study on the Impact of Format Restrictions on Performance of Large Language Models* | Tam, Wu et al. (arXiv:2408.02442) | 2024 | https://arxiv.org/pdf/2408.02442 |
| 13 | *The Structured Output Benchmark: A Multi-Source Benchmark for Evaluating Structured Output Quality in LLMs* | arXiv:2604.25359 | 2026 | https://arxiv.org/html/2604.25359v1 |
| 14 | *Gemini API — Structured Outputs & Image Understanding (`media_resolution`)* | Google AI for Developers / Google Cloud | 2026 | https://ai.google.dev/gemini-api/docs/structured-output?hl=en |
| 15 | *Image Understanding & Media Resolution Token Counts* | Google Cloud Documentation | 2026 | https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/image-understanding |
| 16 | *Gemma 4 Vision Overview (Variable Resolution & Token Budgets)* | Google AI for Developers | 2026 | https://ai.google.dev/gemma/docs/capabilities/vision |
| 17 | *Multilingual Vision-Language Models, A Survey (MaRVL, XM3600, XTD)* | arXiv:2509.22123 | 2025 | https://arxiv.org/html/2509.22123v2 |
| 18 | *Crossmodal-3600: A Massively Multilingual Multimodal Evaluation Dataset* | Thapliyal et al. (Google Research) | 2022 | https://arxiv.org/html/2205.12522v2 |
| 19 | *Evaluation of Multilingual Image Captioning: How far can we get with CLIP models?* | arXiv:2502.06600 | 2025 | https://arxiv.org/html/2502.06600v2 |
| 20 | *Appear2Meaning: A Cross-Cultural Benchmark for Structured Cultural Metadata Inference from Images* | arXiv:2604.07338 | 2026 | https://ar5iv.labs.arxiv.org/html/2604.07338 |
| 21 | *PaliGemma 2: A Family of Versatile VLMs for Transfer* | Steiner et al. (Google DeepMind) | 2024 | https://ar5iv.labs.arxiv.org/html/2412.03555 |
| 22 | *Qwen2.5-VL Technical Report (Dynamic Resolution & Window Attention)* | Qwen Team (Alibaba) | 2025 | https://summary-of-some-paper-in-cuda.readthedocs.io/en/latest/multimodal/Qwen2.5-VLTechnicalReport |
| 23 | *Local Vision Models Benchmark & 8–16 GB VRAM Deployment Guides (Gemma 4, Qwen3-VL, MiniCPM-V)* | InsiderLLM / LocalAIMaster / PromptQuorum | 2026 | https://insiderllm.com/guides/vision-models-locally |
| 24 | *An Image Grid Can Be Worth a Video: Zero-shot Video Question Answering Using a VLM (IG-VLM)* | Kim et al. (arXiv:2403.18406) | 2024 | https://arxiv.org/html/2403.18406v1 |
| 25 | *Scene Detection Policies and Keyframe Extraction Strategies for Large-Scale Video Analysis* | Korolkov (arXiv:2506.00667) | 2025 | https://arxiv.org/abs/2506.00667 |
| 26 | *Agentic Keyframe Search for Video Question Answering (AKeyS)* | arXiv:2503.16032 | 2025 | https://ar5iv.labs.arxiv.org/html/2503.16032 |
