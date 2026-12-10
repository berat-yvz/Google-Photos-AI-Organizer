# API Kotaları, Fiyatlandırma, Token ve Maliyet Ekonomisi

**Alan:** 17 — API Kotaları, Fiyatlandırma, Token ve Maliyet Ekonomisi  
**Kapsam:** Google AI Studio (Gemini / Gemma), OpenRouter, Groq, Mistral, Together AI, Fireworks AI, Hugging Face Inference Providers; VLM görsel tokenizasyon formülleri (`media_resolution`, Gemma 4, OpenAI, Claude, Qwen2.5-VL / Qwen3-VL); Batch API (%50 indirim) ve Context/Prompt Caching ekonomisi; 1.000 – 100.000 fotoğraflık kütüphaneler için Toplam Sahip Olma Maliyeti (TCO) modellemesi.

---

## Yönetici Özeti

Büyük ölçekli (10.000–100.000+ fotoğraf) kişisel fotoğraf kütüphanelerinin yapay zeka ile analiz edilmesi ve albümlenmesinde birim maliyet, kullanılan modelin yalnızca "milyon token başına liste fiyatına" değil; **görsel tokenizasyon bütçesine**, **ön-filtreleme / burst tekilleştirme oranına**, **3×3 contact-sheet paketleme verimliliğine**, **asenkron Batch API kullanımına** ve **Prompt/Context Caching** tetikleme eşiklerine bağlıdır.

`Google-Photos-AI-Organizer` mimarisi halihazırda dört kritik maliyet azaltıcı katman barındırır:
1. **Sıfır-Token Yerel Ön-Filtreleme (`detect_zero_token_noise`)**: Sunucu gürültü indeksi, dosya adı sezgisi (`screenshot`, `ekran`), UI/düzlük oranı (`screen_aspect_ui_flatness_threshold: 0.22`) ve Laplacian bulanıklık filtresi (`blur_laplacian_threshold: 28.0`) ile teknik gürültüyü LLM'e göndermeden eler (~%10 tasarruf).
2. **64-bit dHash Burst Tekilleştirme (`assign_burst_groups`)**: Ardışık/benzer kareleri (`burst_hamming_threshold: 5`, `burst_max_gap_seconds: 180`) tek temsilciye indirgeyerek Vision API çağrı sayısını ~%15–20 daha düşürür.
3. **3×3 Contact Sheet Paketleme (`mode: "contact_sheet"`)**: 9 fotoğrafı tek bir görselde birleştirip `MEDIA_RESOLUTION_HIGH` (1.120 token) ile göndererek fotoğraf başına görsel maliyeti **1.120 token'dan ~124,4 token'a (~%88,9 düşüş)** indirir.
4. **Düşük Çözünürlüklü Tekil Doğrulama (`single_image_resolution: "LOW"`)**: Düşük güvenli (`< 0.65`) karelerin yeniden doğrulanmasında Gemini'nin varsayılan `HIGH` (1.120 token) ayarı yerine açıkça `LOW` (280 token) kullanarak tekil çağrılarda **%75 görsel token tasarrufu** sağlar.

Bu önlemlerle **100.000 fotoğraflık** bir kütüphanenin `gemini-3.5-flash-lite` ile senkron analizi **~$25,65**, **Batch API (%50 indirim)** ile **~$12,83** ve `gemini-2.5-flash-lite` Batch API ile **~$2,70** seviyesine inmektedir (hiçbir optimizasyon yapılmayan naif tekil kurguda ~$150+ olan maliyete kıyasla **%83–%98 tasarruf**).

---

## 1. Sağlayıcı Bazında Ücretsiz vs. Ücretli Kota Mimarisi (RPM, TPM, RPD)

Yapay zeka API'lerinde hız sınırları genellikle dört bağımsız boyutta uygulanır: **RPM** (dakika başına istek), **TPM** (dakika başına girdi token'ı), **RPD** (günlük istek) ve bazı modellerde **TPD** (günlük token) veya **IPM** (dakika başına görsel). Bu limitlerden **hangisi önce dolarsa** sistem `HTTP 429` (`RESOURCE_EXHAUSTED` / `Too Many Requests`) hatası döndürür.

### 1.1 Google AI Studio (Gemini API & Gemma)

Google AI Studio'da kotalar **API anahtarı bazında değil, Google Cloud Projesi bazında** uygulanır; aynı projede birden fazla API anahtarı oluşturmak kotayı artırmaz. Günlük (RPD) sayaçlar **Pasifik Saati (PT) ile gece yarısı** sıfırlanır.

| Kullanım Katmanı | Geçiş / Hak Kazanma Şartı | Aylık Harcama Limiti | 10 Dakikalık Kayan Harcama Limiti | Veri Gizliliği / Ürün Geliştirme | Öne Çıkan Özellikler |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Free Tier** | Aktif proje (kredi kartı gerekmez) | Yok ($0) | Yok | **Kullanılır** (AB/BK/AEA dışı) | Sınırlı RPM/RPD, Batch API ve bazı modeller kapalı |
| **Tier 1** | Aktif faturalandırma hesabı bağlama (Anında) | $250 | $10 | **Kullanılmaz** (Zero-training) | **Batch API (%50 indirim)**, Context Caching, yüksek RPM |
| **Tier 2** | $100 kümülatif ödeme + ilk ödemeden 3 gün | $2.000 | $200 | **Kullanılmaz** | Üretim ölçeğinde paralel işleme |
| **Tier 3** | $1.000 kümülatif ödeme + ilk ödemeden 30 gün | $20.000–$100.000+ | $200 | **Kullanılmaz** | Kurumsal hacim, Flash modellerde sınırsız RPD |

> [!IMPORTANT]
> Google, 2026 itibarıyla resmi dokümantasyonunda statik global ücretsiz katman tablolarını kaldırmış ve geliştiricileri doğrudan **Google AI Studio → Rate Limits** panelindeki canlı proje kotalarına yönlendirmiştir. Aşağıdaki model bazlı değerler, doğrulanan güncel proje kotaları ve resmi anlık görüntülerin birleşimidir.

| Model | Free Tier (RPM / TPM / RPD) | Tier 1 (RPM / TPM / RPD) | Tier 2 / Tier 3 (Özet) | Notlar |
| :--- | :--- | :--- | :--- | :--- |
| `gemini-3.5-flash-lite` | ~15 RPM / ~250K TPM / ~500 RPD | Yüksek (Proje panelinde dinamik) | Tier 2–3'te çok yüksek / Sınırsız RPD | Projemizin birincil Vision modeli (`config.yaml`) |
| `gemini-2.5-flash-lite` / `2.5-flash` | ~10 RPM / 250K TPM / ~250 RPD | 1.000 RPM / 4M TPM / 10.000 RPD | Tier 2: 2K RPM, 50K RPD · Tier 3: 4K RPM, Sınırsız | 250 RPD Free limiti toplu işlerde hızla dolar |
| `gemini-2.5-pro` | 5 RPM / 250K TPM / 25 RPD | 150 RPM / 4M TPM / 1.000 RPD | Tier 2: 1K RPM, 10K RPD · Tier 3: 2K RPM, 50K RPD | Ücretsiz katmanda yalnızca prototipleme içindir |
| `gemma-4-31b-it` | ~16–30 RPM / ~1.500–14.400 RPD (hesaba bağlı) | ~30+ RPM / Yüksek RPD | Tier'a göre ölçeklenir | Projemizin `fallback_model` ve `text_model` seçeneği |
| `gemini-embedding-001` / `2` | 100 RPM / 30K TPM / 1.000 RPD | 3.000 RPM / 1M TPM | Tier 2: 5K RPM, 5M TPM · Tier 3: 20K RPM, 20M TPM | 100 öğelik batch çağrılarla ücretsiz 1.000 RPD = 100K öğe/gün |

### 1.2 Diğer Sağlayıcıların Kota ve Ücretsiz Katman Mimarisi

| Sağlayıcı | Ücretsiz Katman (Kart Gerekli mi?) | Ücretsiz Limitler (RPM / RPD / Kredi) | Ücretli Ölçeklenme & Limit Kapsamı | Önemli Kısıtlar |
| :--- | :--- | :--- | :--- | :--- |
| **OpenRouter** (`:free` modeller) | Evet (Hayır) | **20 RPM** · **50 RPD** (<$10 bakiye) · **1.000 RPD** (≥$10 kredi yüklemesi ile) | **Hesap ID** bazlı (anahtar çoğaltmak limiti artırmaz); ücretli modellerde sağlayıcıya passthrough | `google/gemma-4-31b-it:free` (256K bağlam) sunar; upstream 429 yaşanabilir |
| **Groq** | Evet (Hayır) | **30 RPM** · **1.000 RPD** (örn. `gpt-oss-120b` / `llama-3.3-70b`: 8K–12K TPM, 100K–200K TPD; `llama-3.1-8b-instant`: 14.4K RPD) | **Organizasyon** bazlı; Developer planında ~1.000 RPM | Küçük TPD limiti nedeniyle büyük görsel/metin promptlarında TPD önce dolar |
| **Mistral (La Plateforme)** | Kısıtlı Experiment (Hayır) | Dinamik (Admin Panelden görüntülenir; Experiment verileri eğitimde kullanılabilir) | Pay-as-you-go → Tier 1; >$20 Tier 2, >$100 Tier 3, >$500 Tier 4 (**Workspace** bazlı) | `api.eu.mistral.ai` / `api.us.mistral.ai` bölgesel uç noktaları **1,1×** fiyatlıdır |
| **Together AI** | Deneme kredisi | Ücretsiz katmanda **60 RPM** | Varsayılan ücretli: **600 RPM / 1M TPM**; **%50 Batch indirimi** mevcut | Geniş açık kaynaklı VLM/LLM kataloğu (Qwen-VL vb.) |
| **Fireworks AI** | $1 başlangıç kredisi | Kartsız **10 RPM** | Ödeme yöntemi ile **6.000 RPM** tavanı ($50–$50.000/ay harcama katmanları) | Çok düşük gecikme ve yüksek eşzamanlılık |
| **Hugging Face Inference Providers** | Evet (Hayır) | Ücretsiz: **$0,10/ay** kredi · PRO ($9/ay): **$2,00/ay** kredi | İş ortağı sağlayıcılara komisyonsuz passthrough; Dedicated Endpoints ($0,03–$80/saat) | Ücretsiz $0,10 kredi yalnızca küçük testler için yeterlidir |

---

## 2. VLM Görsel Tokenizasyon ve Çözünürlük Formülleri

Aynı `1024×1024` piksellik bir fotoğraf, farklı VLM sağlayıcılarında **280 token ile 1.600+ token** arasında (~5,7× fark) faturalandırılabilir. Dolayısıyla token bütçelemesi model ailesine göre yapılmalıdır.

### 2.1 Sağlayıcı Bazında Görsel Token Formülleri

| Model Ailesi | Temel Mekanizma | Düşük / Minimum Mod | Yüksek / Varsayılan Mod | Kesin Token Formülü |
| :--- | :--- | :--- | :--- | :--- |
| **Gemini 3 / 3.5 / 4** (`media_resolution`) | Görsel boyutundan bağımsız **sabit token bütçesi** | `LOW`: **280 token** | `MEDIUM`: **560** · `HIGH` / `UNSPECIFIED`: **1.120** · `ULTRA_HIGH`: **2.240** | Sabit bütçe (piksel boyutundan bağımsız) |
| **Gemini 2.5** | 384px altı sabit, üstü 768×768 döşeme (tile) | `≤384×384`: **258 token** | 3072×3072 içine sığdırılıp 768×768 karelere bölünür | `tiles × 258` token |
| **Gemma 4** (`max_soft_tokens`) | Değişken görsel token bütçesi (9× yama üretip 3×3 ortalar) | **70** veya **140** token (sınıflandırma için) | **280** (Ollama varsayılanı), **560**, **1.120** token (OCR / 3×3 sheet için) | Seçilen bütçe: `{70, 140, 280, 560, 1120}` |
| **OpenAI (Klasik Tile: GPT-4o / GPT-4.1)** | 512×512 piksel döşeme + taban token | `detail: "low"`: **85 token** | 2048² kutuya sığdır, kısa kenarı 768px yap, 512×512 karelere böl | `85 + (170 × tiles)` *(1024² → 765 token)* |
| **OpenAI (Modern Patch: GPT-4.1 / GPT-5+)** | Granüler **32×32 piksel yamalar** | Model bütçesine göre ölçeklenir | Yama tavanı (örn. 1.536) + çarpan (örn. 1,2×) | `ceil(W/32) × ceil(H/32) × çarpan` |
| **Anthropic Claude** | **28×28 piksel yamalar** (1 yama = 1 token) | Pre-4.7: uzun kenar max 1.568px (**1.568 token** tavanı) | Claude 4.7+: uzun kenar max 2.576px (**4.784 token** tavanı) | Kesin: `ceil(W/28) × ceil(H/28)` · Yaklaşık: `(W × H) / 750` |
| **Qwen2.5-VL / Qwen3-VL** | Dinamik yerel çözünürlük (`min_pixels` / `max_pixels`) | Qwen2.5-VL: `256 × 28 × 28` (**256 token**) | Qwen2.5-VL: `1280 × 28 × 28` (**1.280 token**) · Qwen3-VL: 16×16 + 2×2 merge | `ceil(W/28) × ceil(H/28)` (sınırlar içinde) |

### 2.2 Kod Tabanımızdaki Karşılık (`src/vision_analyzer.py` & `config.yaml`)

- **`MEDIA_RESOLUTION_UNSPECIFIED` Tuzağı**: Gemini 3/4 modellerinde `media_resolution` parametresi verilmezse API **varsayılan olarak `HIGH` (1.120 token)** kullanır. Kod tabanımızda `_invoke_model_structured` (`src/vision_analyzer.py`) bu parametreyi açıkça geçirir:
  - `contact_sheet_resolution: "HIGH"` → 9 fotoğraflık 3×3 kolaj için **1.120 token** (fotoğraf başına **124,4 token**).
  - `single_image_resolution: "LOW"` → Düşük güvenli tekil doğrulama için **280 token** (varsayılana göre **%75 tasarruf**).
- **Gemma 4 Bütçe Uyumu**: `gemma-4-31b-it` fallback olarak kullanıldığında, 3×3 contact sheet'teki küçük nesneleri ve alt metinleri kaçırmamak için görsel token bütçesinin **560–1.120** bandında tutulması gerekir; yerel runner'larda (örn. Ollama) varsayılan 280 token değeri 3×3 kolajlarda doğruluk kaybına yol açabilir.

---

## 3. Batch API (%50 İndirim) vs. Gerçek Zamanlı (Senkron) İşleme

Büyük fotoğraf kütüphanelerinin ilk taramasında (initial backfill) kullanıcının 10 saniyede yanıt alması gerekmez; iş yükü tamamen asenkrondur.

| Sağlayıcı | Batch API İndirimi | SLA / Tamamlanma Süresi | İş / Dosya Limitleri | Caching ile Birleşir mi? |
| :--- | :--- | :--- | :--- | :--- |
| **Google (Gemini Batch API)** | **%50 indirim** (Girdi + Çıktı + Embedding) | 24 saat hedefi (çoğunlukla çok daha hızlı) | 2 GB girdi dosyası (inline <20 MB) | **Explicit Caching**: Evet (yayınlanmış indirimli tarife) · **Implicit**: Belgelenmemiş |
| **OpenAI (Batch API)** | **%50 indirim** (Girdi + Çıktı) | 24 saat penceresi | 50.000 istek/batch · 200 MB · 2.000 batch/saat | Kısmi (GPT-5+ modellerde; Flex tam caching destekler) |
| **Anthropic (Message Batches)** | **%50 indirim** (Girdi + Çıktı) | 24 saat tavanı (çoğu <1 saat; süresi dolan faturalandırılmaz) | 100.000 istek veya 256 MB/batch | **Evet** — çarpanlar birleşir (**%95'e kadar** girdi indirimi) |

### Birim Fiyat Karşılaştırması (Google AI Studio — 1M Token Başına USD)

| Model | Standart Girdi | Standart Çıktı | Batch Girdi (-%50) | Batch Çıktı (-%50) | Cache Okuma (Standart / Batch) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`gemini-3.5-flash-lite`** *(Varsayılan)* | $0,30 | $2,50 | **$0,15** | **$1,25** | $0,03 / **$0,015–$0,02** |
| **`gemini-2.5-flash-lite`** *(En Ekonomik)* | $0,10 | $0,40 | **$0,05** | **$0,20** | $0,01 / **$0,005** |
| **`gemini-2.5-flash`** | $0,30 | $2,50 | **$0,15** | **$1,25** | $0,03 / **$0,015** |
| **`gemini-embedding-001`** *(Mevcut)* | $0,15 | — | **$0,075** | — | — |
| **`gemini-embedding-2`** *(Multimodal)* | $0,20 | — | **$0,10** | — | — |

> [!TIP]
> **Mimari Fırsat (P0)**: `src/vision_analyzer.py` şu anda her 3×3 contact sheet'i senkron `generate_content()` ile tek tek göndermektedir. Tier 1 bir hesapta 10.000–100.000 fotoğraflık toplu analizleri **Gemini Batch API** JSONL kuyruğuna yönlendirmek hem faturayı doğrudan **%50 düşürür** hem de interaktif RPM sınırlarına takılma riskini ortadan kaldırır.

---

## 4. Prompt Caching / Context Caching Tasarruf Mekaniği

Her istekte tekrar eden sistem talimatları (`CONTACT_SHEET_SYSTEM`), JSON şeması ve mevcut albüm kataloğu (`_format_existing_albums_prompt`) gibi statik ön-ekler (prefix), önbellekleme ile **%90–%95** ucuza okunabilir.

### 4.1 Sağlayıcı Kuralları ve Eşik Değerleri

- **Gemini Implicit Caching (Otomatik)**: Gemini 2.5, 3 ve 4 modellerinde varsayılan olarak açıktır; **depolama ücreti ($0)** ve yazma ek ücreti yoktur.
  - **Minimum Ön-Ek Eşiği**: Gemini 2.5 için **2.048 token**, Gemini 3 ve 4 için **4.096 token**. Bu eşiğin altındaki promptlarda önbellek tetiklenmez.
  - **İndirim**: Gemini 2.5/3'te **%90**, Gemini 4'te **%95**'e kadar. Hit garantisi yoktur (best-effort).
- **Gemini Explicit Caching (`cached_content`)**: Gemini 2.5 ve 3'te desteklenir (Gemini 4 Argon ve sonrasında kaldırılmıştır). Garantili TTL sunar ve Batch API ile çalışır; ancak **saatlik depolama ücreti** alır (**Flash: $1,00 / 1M token / saat**, **Pro: $4,50 / 1M token / saat**).
- **Anthropic Prompt Caching**: `cache_control` kırılım noktaları gerektirir; 5 dakikalık TTL için **1,25× yazma**, 1 saatlik TTL için **2× yazma** alır, okumalar **%90–%95** indirimlidir. Batch API ile çarpımsal birleşir.
- **OpenAI Prompt Caching**: Otomatik ön-ek eşleşmesi (%50–%90 indirim); GPT-5.6+ ile açık kırılım noktaları da desteklenir.

### 4.2 Projemizde Caching Ne Zaman Tetiklenir?

Mevcut `src/vision_analyzer.py` yapısında sistem promptu + mevcut albüm listesi tipik olarak **500–1.200 token** civarındadır; yani 2.048 / 4.096 token eşiğinin altındadır. Ancak **150–200+ mevcut albümü** olan geniş kütüphanelerde albüm kataloğu + örnek etiketler **4.096 token** sınırını aşar. Bu durumda:
1. Statik sistem talimatı + albüm kataloğu + JSON şeması mutlaka promptun **en başında** sabit tutulmalıdır.
2. Her çağrıda değişen fotoğraf ipuçları (`_format_photo_hint`) ve görsel içeriği **en sona** eklenmelidir.
3. Explicit caching yalnızca tek seferde binlerce çağrının 5–15 dakika içinde tamamlanacağı yoğun senkron işlerde ($1,00/1M/saat depolama maliyeti düşük kalacağı için) kârlıdır; aksi halde ücretsiz **Implicit Caching** tercih edilmelidir.

---

## 5. Kütüphane Ölçeklerine Göre Toplam Sahip Olma Maliyeti (TCO) Modellemesi

Aşağıdaki TCO hesaplamaları doğrudan `src/maintenance.py` (`run_estimate`) ve `config.yaml` parametrelerine dayandırılmıştır:

### 5.1 Modelleme Varsayımları (Kod Tabanına Dayalı)

- **Ön-Filtre + Burst Tasarruf Hunisi**: Ham kütüphanenin (`N_raw`) yaklaşık **%10'u** yerel ön-filtrede (`detect_zero_token_noise`: ekran görüntüsü, UI düzlüğü, bulanıklık), **%15'i** 64-bit dHash burst tekilleştirmede elenir → Vision API'ye giden net temsilci sayısı **`N_eff = 0,75 × N_raw`**.
- **3×3 Contact Sheet (`per_sheet = 9`)**: `sheets = ceil(N_eff / 9)`.
- **Düşük Güvenli Tekil Doğrulama**: Net fotoğrafların **%5'i** (`0,05 × N_eff`) `single_image_resolution: "LOW"` ile yeniden doğrulanır.
- **Token Profili**:
  - *3×3 Contact Sheet*: **1.820 girdi token** (1.120 görsel `HIGH` + ~700 metin/albüm kataloğu) + **900 çıktı token** (9 adet yapılandırılmış `GridCellAnalysis` JSON).
  - *Tekil Doğrulama (`LOW`)*: **630 girdi token** (280 görsel `LOW` + ~350 metin) + **120 çıktı token**.
  - *Embedding (`gemini-embedding-001`)*: Fotoğraf başına ~40 token özet metni (`100` öğe/çağrı).
  - *Taxonomy Backfill (`gemma-4-31b-it`)*: 40 satır/çağrı (~$0,01 altı ihmal edilebilir).
- **Yerel GPU Elektrik Maliyeti**: Tekil **RTX 4090 (24 GB VRAM)** üzerinde 4-bit nicemlenmiş (`Q4_K_M`) `gemma-4-31b-it` (~300W sistem güç çekimi, ~30 tok/s, contact sheet başına ~4 sn toplam süre) ve `bge-m3` embedding; elektrik birim fiyatı **$0,15 / kWh** (saatlik elektrik maliyetinin ~$0,045 olduğu baz alınmıştır).

### 5.2 TCO Karşılaştırma Tablosu (1.000 – 100.000 Ham Fotoğraf)

| Senaryo / Strateji | 1.000 Fotoğraf *(750 net · 84 sheet)* | 10.000 Fotoğraf *(7.500 net · 834 sheet)* | 50.000 Fotoğraf *(37.500 net · 4.167 sheet)* | 100.000 Fotoğraf *(75.000 net · 8.334 sheet)* | Süre / Operasyonel Not |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **0. Naif Baz (Optimizasyonsuz)** *(Tekil `HIGH`, Prefilter/Burst yok, Sync `3.5-flash-lite`)* | **$1,55** *(1.000 çağrı)* | **$15,46** *(10.000 çağrı)* | **$77,30** *(50.000 çağrı)* | **$154,60** *(100.000 çağrı)* | Yüksek 429 riski, %83–90 gereksiz maliyet |
| **1. Free Tier Çoklu-Gün** *(`3.5-flash-lite` 500 RPD + `gemma-4-31b-it` fallback)* | **$0,00** *(~121 çağrı)* | **$0,00** *(~1.209 çağrı)* | **$0,00** *(~6.042 çağrı)* | **$0,00** *(~12.084 çağrı)* | 1K: <10 dk · 10K: ~1–2 gün · 50K: ~4–9 gün · 100K: ~8–17 gün *(veri Google ürün iyileştirmesinde kullanılabilir)* |
| **2. Ücretli Senkron Hızlı Hat** *(Tier 1+, 3×3 Sheet + Prefilter, `3.5-flash-lite`)* | **$0,26** | **$2,57** | **$12,83** | **$25,65** | 10K: <15 dk · 100K: ~1–2 saat (Tier 1/2 hızında), gizlilik korumalı |
| **3. Ücretli Batch API (-%50)** *(3×3 Sheet + Prefilter, `3.5-flash-lite` Batch)* | **$0,13** | **$1,28** | **$6,41** | **$12,83** | 24 saat SLA (genelde 1–4 saat); RPM darboğazı yok |
| **4. Ultra-Ekonomik Batch (-%50)** *(3×3 Sheet + Prefilter, `2.5-flash-lite` Batch)* | **$0,03** | **$0,27** | **$1,35** | **$2,70** | En düşük bulut maliyeti (100K fotoğraf ~2 kahve fiyatına) |
| **5. Tamamen Yerel (RTX 4090 + Ollama)** *(`gemma-4-31b-it` Q4 + `bge-m3`, yalnızca elektrik)* | **~$0,005** *(~6 dk)* | **~$0,05** *(~1,1 saat)* | **~$0,25** *(~5,5 saat)* | **~$0,50** *(~11 saat)* | $0 API maliyeti, %100 yerel gizlilik (donanım yatırımı hariç; ≥24 GB VRAM gerekir) |

> [!NOTE]
> `gemini-3.5-flash-lite` çıktısı ($2,50/1M), girdiden ($0,30/1M) **8,3× daha pahalıdır**. Projemizdeki `10K` senaryosunda toplam $2,57'lik faturanın **$1,99'u (%77,4)** çıktı tokenlarından, yalnızca **$0,53'ü (%20,6)** girdi görsellerinden gelmektedir. Bu nedenle JSON şemasındaki gereksiz açıklama metinlerini kısa tutmak (`max_output_tokens` ve şema alan uzunlukları), görsel çözünürlüğü düşürmekten bile daha yüksek maliyet etkisi yaratır.

---

## 6. Mimari ve Yol Haritası Önerileri (P0 / P1 / P2)

### P0 — Acil / Yüksek Etki
1. **Batch API Modu (`--batch`) Desteği**: `src/vision_analyzer.py` ve `src/maintenance.py` (`run_estimate`) içine Gemini Batch API (JSONL yükleme, job polling, sonuç birleştirme) akışı eklenmelidir. 10.000+ fotoğraflık kütüphanelerde maliyeti doğrudan **%50** düşürür ve interaktif `429` hatalarını sıfırlar.
2. **Çıktı Token Diyet Optimizasyonu**: `GridCellAnalysis` JSON şemasındaki `description` / `reason` alanlarının kelime/karakter sınırlarını sıkılaştırmak (örn. 1 kısa cümle), `gemini-3.5-flash-lite` çıktısının $2,50/1M olan ağırlığını **%25–35** azaltabilir.

### P1 — Orta Vadeli Verimlilik
3. **`run_estimate` İçinde Dolar Maliyet Projeksiyonu**: `src/maintenance.py` içindeki `run_estimate` tablosuna tahmini input/output token sayısı ile `Standard` vs. `Batch` USD maliyet sütunları eklenmelidir; böylece kullanıcı çalıştırmadan önce tam faturayı görür.
4. **Otomatik Prefix Sıralama ve Cache Eşiği Kontrolü**: Albüm kataloğu 150+ albümü geçtiğinde (≥2.048 / 4.096 token), sistem talimatı + albüm listesi sabit ön-ek olarak başa alınıp Gemini **Implicit Caching** (%90 indirim) otomatik tetiklenmelidir.

### P2 — Uzun Vadeli Esneklik
5. **Hibrit Yerel + Bulut Yönlendirme**: Kullanıcıda 24 GB+ VRAM GPU (Ollama) varsa standart kareleri sıfır API maliyetiyle yerelde işleyip yalnızca düşük güvenli (`< 0.65`) kareleri buluta gönderen hibrit yönlendirici eklenebilir.
6. **Gemma 4 Görsel Bütçe Parametresi**: `fallback_model: "gemma-4-31b-it"` kullanıldığında, 3×3 contact sheet'ler için görsel token bütçesinin `560` veya `1120` olarak açıkça ayarlanması desteklenmelidir.

---

## Kaynaklar ve Referanslar

| Başlık | Sağlayıcı / Kaynak | URL |
| :--- | :--- | :--- |
| Gemini API Pricing (Standard, Batch, Flex, Context Caching) | Google AI for Developers | https://ai.google.dev/gemini-api/docs/pricing |
| Gemini API Rate Limits & Usage Tiers (Tier 1/2/3, RPM/TPM/RPD) | Google AI for Developers | https://ai.google.dev/gemini-api/docs/rate-limits |
| Media Resolution & Token Counts (LOW/MEDIUM/HIGH/ULTRA_HIGH) | Google AI for Developers | https://ai.google.dev/gemini-api/docs/interactions/media-resolution |
| Gemma 4 Vision Overview & Variable Token Budgets (70–1120) | Google AI for Developers | https://ai.google.dev/gemma/docs/capabilities/vision |
| Gemini Embedding 2 & 001 Pricing Breakdown | EmbeddingCost | https://embeddingcost.com/google |
| Gemini 3.5 Flash-Lite API Pricing & Batch/Cache Specs | LiteLLM / Developers Digest | https://models.litellm.ai/models/gemini-3.5-flash-lite |
| OpenRouter Free Tier Limits (20 RPM, 50 / 1,000 RPD) | OpenRouter / Klymentiev | https://klymentiev.com/blog/openrouter-free-tier |
| Free Open-Model APIs: Groq, Cerebras, OpenRouter, HF | LeanOps | https://leanopstech.com/blog/free-open-model-apis |
| Mistral API Pricing 2026: Free Tier, Tiers & Regional Rates | AgentDeals | https://agentdeals.dev/mistral-api-pricing-2026 |
| Best LLM API Providers (Fireworks, Together, HF Inference) | Fireworks AI | https://fireworks.ai/blog/best-llm-api-providers |
| LLM Batch API: 50% Off OpenAI, Claude & Gemini | LeanLM | https://leanlm.ai/blog/llm-batch-api |
| Prompt Caching vs Batch Discounts: Effective API Rates | Zan Digital | https://zandigital.in/prompt-caching-batch-discount-rates |
| Image Token Calculation: OpenAI vs Claude vs Gemini | TokenCalculator | https://tokencalculator.dev/blog/image-token-calculation-openai-claude-gemini |
| How Image and Video Input Actually Bills Across Vendors | Digital Applied | https://www.digitalapplied.com/blog/multimodal-input-billing-reference |
| Gemma 4: Architectural Decisions & Serving Knob | Arun Baby | https://www.arunbaby.com/ml-system-design/0077-gemma4-architecture-deep-dive |
