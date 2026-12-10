# Domain 16: Bulut ve Açık Ağırlıklı AI Modelleri Karşılaştırması (VLM, Metin Muhakemesi, Embedding ve Hafif ONNX Modelleri)

Bu belge, **Google Photos AI Organizer** mimarisinde kullanılan ve kullanılabilecek bulut (API) tabanlı ile açık ağırlıklı (open-weight / yerel) yapay zeka modellerini dört ana katmanda kapsamlı biçimde karşılaştırır:

1. **Görsel-Dil Modelleri (VLM):** Contact-sheet anlama, görsel özet çıkarma, gürültü tespiti ve yapılandırılmış JSON üretimi.
2. **Metin-Odaklı Muhakeme ve Küme Adlandırma Modelleri:** Yüksek günlük istek (RPD) gerektiren sınır kararı (*borderline judging*), taksonomi tamamlama (*taxonomy backfill*) ve Türkçe/İngilizce albüm başlığı üretimi.
3. **Gömme (Embedding) Modelleri:** Çok dilli (TR/EN) anlamsal kümeleme ve çapraz-modal (*text-image*) erişim için metin-tabanlı ve multimodal vektör modelleri.
4. **Özelleşmiş Hafif Görüntü ve Yardımcı ONNX Modelleri:** Sıfır API kotası tüketen ön-filtreleme (bulanıklık, estetik, kopya tespiti, OCR, ekran görüntüsü ve güvenlik sınıflandırması).

---

## 1. Fotoğraf Etiketleme ve Contact-Sheet Anlama için VLM Seçim Matrisi

Google Photos AI Organizer, Phase 2 aşamasında 3×3 ızgara (*contact sheet*) görüntülerini tek bir API çağrısında işleyerek hücre bazlı (`A1..C3`) yapılandırılmış JSON çıktısı üretir. Bu iş yükü için bir VLM'de aranan temel nitelikler şunlardır:
- **Hücre İzolasyonu ve Uzamsal Dikkat:** Komşu hücreler arasında mekan/konu sızıntısı (*bleeding*) olmadan her hücreyi bağımsız okuyabilme.
- **Yapılandırılmış JSON Güvenilirliği:** `response_schema` (veya `response_format`) ile şema ihlali yapmadan geçerli JSON döndürme.
- **Yüksek Günlük Kota / Düşük Maliyet:** Binlerce fotoğraftan oluşan arşivlerde ücretsiz katman (RPD/RPM) veya düşük token maliyeti.
- **Türkçe (TR) ve İngilizce (EN) Kalitesi:** Doğal, tarih içermeyen tematik albüm başlıkları üretebilme.

### 1.1. Bulut ve Açık Ağırlıklı VLM Karşılaştırma Tablosu

| Model | Sağlayıcı / Aile | Parametre / Mimari | Bağlam Uzunluğu (Max Çıktı) | Çok Modlu Doğruluk & Öne Çıkan Güçler | JSON / Şema Güvenilirliği | TR/EN Desteği | Lisans & Fiyat / Ücretsiz Katman |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Gemini 3.5 Flash-Lite** | Google | Kapalı (Hafif Muhakeme) | 1.05M (65K) | Arena Text 1435 Elo, ECI 145.6; ses/video/görsel/metin; yüksek hız ve düşük gecikme | Yerleşik `response_schema` + `media_resolution` kontrolü ile çok yüksek | Çok güçlü (doğal Türkçe başlıklar) | Kapalı / API (\$0.30/\$2.50 per 1M token); AI Studio Free Tier (~15 RPM, ~500 RPD*) |
| **Gemini 3.1 Flash-Lite** | Google | Kapalı | 1.05M (64K) | MRCR v2 (128k): %60.1; yüksek hacimli sınıflandırma ve çeviri için optimize (~205 tok/s) | Yerleşik `response_schema` desteği | Çok güçlü | Kapalı / API (\$0.25/\$1.50 per 1M); AI Studio Free Tier (~15 RPM, ~500 RPD*) |
| **Gemini 2.5 Flash-Lite** | Google | Kapalı | 1.05M (65K) | Düşük maliyetli klasik hafif VLM; 3.x serisine göre daha düşük muhakeme | Yerleşik `response_schema` | Güçlü | Kapalı / API (\$0.10/\$0.40 per 1M); AI Studio Free Tier (daha kısıtlı RPD) |
| **Gemma 4 31B Dense** (`gemma-4-31b-it`) | Google DeepMind | 30.7B Dense (+550M Vision Encoder) | 256K | MMMU Pro %76.9, OmniDocBench 1.5: 0.131, MATH-Vision %85.6, MRCR v2 128k %66.4 | Yerel sistem istemi (*system prompt*) + gramer kısıtlaması olmadan bile yüksek JSON/bbox uyumu | Güçlü (262K kelime dağarcığı) | **Apache 2.0**; AI Studio Free Tier (~30 RPM, ~14.400 RPD*); Q4_K_M ~19.6 GB VRAM |
| **Gemma 4 26B A4B** (`gemma-4-26b-a4b-it`) | Google DeepMind | 25.2B Toplam / 3.8B Aktif (MoE) | 256K | MMMU Pro %73.8, OmniDocBench 1.5: 0.149; 31B Dense'e göre yerel GPU'da 4–5× daha hızlı (35–128 tok/s) | Native system prompt + JSON uyumu yüksek | Güçlü | **Apache 2.0**; AI Studio Free Tier; Q4_K_M ~16.8 GB VRAM |
| **Gemma 4 12B Unified** | Google DeepMind | 12B Dense | 256K | Metin + Görsel + Ses destekli orta ölçekli iş istasyonu modeli | Yüksek | Güçlü | **Apache 2.0**; 16 GB VRAM sınıfı GPU veya birleşik bellekli dizüstü |
| **Gemma 4 E4B** (`gemma4:e4b`) | Google DeepMind | 4.5B Efektif (8.0B embedding dahil) | 128K | MMMU Pro %52.6, OmniDocBench 1.5: 0.181; Gemma 3 27B'yi (%49.7) geçen uç-cihaz performansı | Düşük sıcaklık (`0.0–0.1`) + şema ipucu ile güvenilir | Orta-İyi (basit etiketlemede yeterli) | **Apache 2.0**; Ollama ile CPU/8 GB RAM üzerinde çevrimdışı çalışabilir |
| **GPT-4.1 mini** | OpenAI | Kapalı | 1.05M (~33K) | IFEval %84.1; güçlü talimat takibi ve uzun bağlam; görsel/PDF desteği | OpenAI `Strict Structured Outputs` ile %100 şema garantisi | Çok güçlü | Kapalı / API (\$0.40/\$1.60 per 1M; cached \$0.10) |
| **GPT-4o mini** | OpenAI | Kapalı | 128K (16K) | MMLU %82; hızlı ve ekonomik genel amaçlı VLM | `Strict Structured Outputs` ile çok yüksek | Çok güçlü | Kapalı / API (\$0.15/\$0.60 per 1M; cached \$0.075) |
| **Claude Haiku 4.5** | Anthropic | Kapalı | 200K (64K) | MMLU %90.8, MMMU %80.7, GPQA %73; yüksek görsel ve belge anlama | Tool-use tabanlı JSON çıktısı çok tutarlı | Çok güçlü | Kapalı / API (\$1.00/\$5.00 per 1M; cached \$0.10) |
| **Qwen3-VL (8B / 30B-A3B / 235B)** | Alibaba Qwen | 8B Dense / 30B-A3B MoE / 235B-A22B | 256K (1M'e genişletilebilir) | Interleaved-MRoPE + DeepStack ViT; 32 dilde OCR; Qwen3-VL-8B, 2.5-VL-7B'den %15–60 daha hızlı | Instruct ve Thinking modları; iyi JSON uyumu | Çok güçlü (çok dilli odaklı) | **Apache 2.0** (açık ağırlık); API \$0.18–\$0.26 input / \$0.70–\$1.60 output |
| **Qwen2.5-VL (7B / 32B)** | Alibaba Qwen | 7B / 32B Dense | 32K–128K | Dinamik çözünürlük ve güçlü belge/fatura OCR; Qwen3-VL tarafından geride bırakıldı | İyi | Güçlü | **Apache 2.0**; API ~\$0.20/\$0.20 (7B) |
| **Llama 4 Scout** | Meta | 109B Toplam / 17B Aktif (16 Expert MoE) | **10M** | Tek H100'de INT4 sığabilen dev bağlamlı yerel multimodal MoE | Orta-İyi (Gemini/GPT kadar katı şema garantisi yok) | Orta-İyi (İngilizce ağırlıklı) | Llama 4 Community License; API ~\$0.08–\$0.10 input / \$0.30 output |

> **Not (\*):** Google AI Studio ücretsiz katman RPM/RPD limitleri dinamik olarak proje bazında uygulanır ve resmi dokümanlarda sabit tablo olarak yayımlanmaz; yukarıdaki sayılar (Flash-Lite ~15 RPM / 500 RPD; Gemma 4 ~30 RPM / 14.400 RPD) 2026 yılı üçüncü taraf gözlemlerine dayanmaktadır.

### 1.2. Contact-Sheet İş Yükü Açısından Değerlendirme

3×3 contact-sheet görüntülerinde en kritik risk **komşu hücre sızıntısı** (*cross-cell bleeding*) ve **küçük nesne/metin kaybıdır**.
- **Gemini 3.5 Flash-Lite**, `media_resolution="HIGH"` ayarı ve yerleşik `response_schema` desteği sayesinde hem 9 hücreyi aynı anda net okuyabilmekte hem de her istekte şema hatası riskini sıfıra yaklaştırmaktadır.
- **Gemma 4 31B (`gemma-4-31b-it`)**, Google AI Studio ücretsiz katmanında sunduğu **14.400 RPD** gibi olağanüstü yüksek günlük kota nedeniyle, Flash-Lite 500 RPD sınırına ulaştığında devreye giren **birincil yedek (fallback)** olarak ideal konumdadır. Ancak Gemma 4 ailesi Google GenAI API'sinde `response_mime_type="application/json"` + `response_schema` yapılandırmasını her zaman desteklemediğinden, kod tarafında JSON şemasını metin istemine gömen geri dönüş (*schema fallback*) mekanizması kritik önem taşır.
- **Yerel/Çevrimdışı Senaryo:** Gizlilik veya sıfır bulut bağımlılığı istendiğinde **Gemma 4 26B-A4B** (24 GB VRAM) veya **Qwen3-VL-8B** / **Gemma 4 E4B** (8–16 GB RAM/VRAM) Ollama üzerinden çalıştırılabilir. Ollama'nın varsayılan `num_ctx=4096` değerinin 128K/256K modellerde mutlaka artırılması gerekir.

---

## 2. Yüksek RPD'li Sınır Kararı ve Küme Adlandırma için Metin Modelleri

Faz 3 ve Faz 4 aşamalarında üç yoğun metin-odaklı iş yükü ortaya çıkar:
1. **Borderline Judging:** CSLS skoru belirsiz aralıkta (`csls_borderline_threshold` ile `csls_vision_confirm_threshold` arası) kalan fotoğraf-albüm eşleşmelerini görsel özet ve konum ipuçlarıyla değerlendirme.
2. **Taksonomi Tamamlama (*Taxonomy Backfill*):** Mevcut özetlerden sıfır Vision kotası harcayarak `primary_domain`, `social_context` ve `activity_label` üretme.
3. **Küme Adlandırma (*Cluster Naming*):** Küme içindeki fotoğrafların özetlerinden tarih/yıl içermeyen, özgül Türkçe veya İngilizce albüm başlıkları üretme.

Bu görevler yüksek istek sayısı (yüksek RPD) gerektirir ve görüntü girişi gerektirmez.

### 2.1. Metin-Odaklı Muhakeme Modelleri Karşılaştırması

| Model | Parametre / Mimari | Bağlam Penceresi | TR/EN Kalitesi & Adlandırma Yeteneği | Ücretsiz Katman RPD / RPM (Sağlayıcı Bazlı) | Maliyet (Ücretli API, 1M Token) | Uygunluk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Gemma 4 31B (`gemma-4-31b-it`)** | 30.7B Dense | 256K | Türkçe deyim ve yer adlarında çok doğal; yüksek muhakeme | **Google AI Studio:** ~30 RPM, **~14.400 RPD** | Ücretsiz (AI Studio Free) / Açık Ağırlık (Apache 2.0) | **Birincil öneri** (Yüksek RPD + sıfır maliyet) |
| **Gemma 4 26B A4B** | 25.2B / 3.8B Aktif MoE | 256K | 31B'ye yakın kalite, 4–5× daha hızlı çıkarım | Google AI Studio / Ollama yerel | Açık Ağırlık (Apache 2.0) | Yerel Ollama veya hızlı batch işleme |
| **Gemini 3.5 / 3.1 Flash-Lite** | Kapalı | 1.05M | En yüksek Türkçe doğallığı ve katı JSON şema uyumu | Google AI Studio: ~15 RPM, ~500 RPD | \$0.25–\$0.30 / \$1.50–\$2.50 | Düşük-orta hacimli kesin JSON görevleri |
| **Qwen3 (8B / 14B / 32B / 235B)** | Dense & MoE | 128K | Çok dilli (TR dahil) performansı çok yüksek; Thinking/Instruct ayrımı | **Groq:** ~30 RPM, 1.000 RPD (8K TPM, 200K TPD); **OpenRouter `:free`:** 20 RPM, 50 RPD (<\$10 kredi) / 1.000 RPD (≥\$10) | \$0.05–\$0.20 arası | Groq/Ollama üzerinden güçlü alternatif |
| **Mistral Small 3.1 / 3.2 (24B)** | 24B Dense | 128K | Boyutuna göre çok düşük gecikme; Llama 3.3 70B ile rekabetçi; Türkçe komut takibi iyi | OpenRouter `:free` (dönemsel) / Mistral La Plateforme | ~\$0.10 / \$0.30 | Apache 2.0; yerel 24 GB GPU veya API |
| **Llama 3.3 70B / Llama 4 Scout** | 70B Dense / 109B (17B Aktif) MoE | 128K / 10M | İngilizce muhakemede çok güçlü; Türkçe başlık üretiminde Gemma 4 ve Qwen3'ün bir adım gerisinde | Groq'ta ağırlıklı olarak ücretli/Developer katmanına taşındı; OpenRouter `:free` (dönemsel) | \$0.08–\$0.59 | İngilizce arşivler (`language: "en"`) için ideal |
| **DeepSeek V3** | 671B / 37B Aktif MoE | 128K | Karmaşık sınır kararlarında (borderline judging) üst düzey mantık; güçlü çok dilli destek | OpenRouter `:free` (dönemsel, 50–1.000 RPD) | ~\$0.27 / \$1.10 | Zorlu küme birleştirme kararları |

### 2.2. Ücretsiz Katman Kota Dinamikleri (Özet)

- **Google AI Studio:** Kredi kartı gerektirmez. Kotalar **API anahtarı bazında değil, Google Cloud proje bazında** hesaplanır; aynı projede birden fazla anahtar açmak kotayı artırmaz. Günlük RPD sayacı Pasifik saatiyle gece yarısı sıfırlanır. Ücretsiz katmanda veriler Google ürünlerini iyileştirmek için incelenebilir (Tier 1 için \$5 ön ödeme veriyi eğitim dışı bırakır).
- **Groq API:** Organizasyon düzeyinde kota uygular (`~30 RPM`, `~1.000 RPD`, `~200K TPD` standart ücretsiz modeller için). Ağır Llama 3.3 70B ve Llama 4 Scout modelleri büyük ölçüde ücretli Developer katmanına kaydırılmıştır.
- **OpenRouter:** Yaşam boyu en az \$10 kredi yüklenmemiş hesaplarda tüm `:free` modeller toplamda **50 RPD** (20 RPM) ile sınırlıdır; ≥\$10 yükleme yapılmış hesaplarda bu sınır **1.000 RPD**'ye çıkar.

---

## 3. Çok Dilli (TR/EN) Fotoğraf Erişimi için Embedding Modeli Karşılaştırması

Fotoğraf kümeleme ve mevcut albümlerle eşleştirme aşamasında (Faz 3), metin özetleri ile albüm başlık/açıklamaları vektör uzayına projekte edilir. Burada iki farklı paradigma vardır:
1. **Metin-Odaklı Embedding Modelleri:** VLM'in ürettiği Türkçe/İngilizce `visual_summary` + `activity_label` + konum bilgisini gömer.
2. **Multimodal (Görsel + Metin) Embedding Modelleri:** Ham fotoğraf piksellerini ve Türkçe/İngilizce metin sorgularını **aynı ortak vektör uzayına** gömer; VLM metin özetine bağımlılığı azaltır.

### 3.1. Metin ve Multimodal Embedding Modelleri Karşılaştırma Tablosu

| Model | Tür | Boyut (Matryoshka / MRL) | Bağlam Uzunluğu | Çok Dilli / Türkçe Performansı (MTEB / XM3600) | Maliyet & Lisans |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Gemini Embedding 2** (`gemini-embedding-2`) | **Natif Multimodal** (Metin, Görsel, Video ≤120s, Ses, PDF) | 3072 (MRL: **128 / 768 / 1536 / 3072**) | 8.192 token | **MTEB Multilingual Mean: 69.9**; TextCaps R@1: %89.6 (T2I) / %97.4 (I2T); Docci R@1: %93.4; 100+ dil | Preview API; \$0.20 / 1M metin token (\$0.10 batch); AI Studio Free: ~100 RPM, 1.000 RPD |
| **Gemini Embedding 001** (`gemini-embedding-001`) | Metin-Odaklı | 3072 (MRL: **256 / 768 / 1536 / 3072**) | 2.048 token | **MTEB Multilingual Mean: 68.32** (768-dim'de 67.99 ile neredeyse kayıpsız); 100+ dil (TR dahil) | GA API; \$0.15 / 1M token (\$0.075 batch); `task_type` desteği |
| **OpenAI `text-embedding-3-large`** | Metin-Odaklı | 3072 (MRL: 256–3072) | 8.191 token | MTEB Genel: ~64.6, MMTEB (ACL MRL çalışması): ~59.27; İngilizce güçlü, Türkçe/uzmanlık alanlarında Gemini ve Cohere'in gerisinde | GA API; \$0.13 / 1M (\$0.065 batch) |
| **OpenAI `text-embedding-3-small`** | Metin-Odaklı | 1536 (MRL: 512–1536) | 8.191 token | MTEB Genel: 62.26; düşük maliyetli İngilizce ağırlıklı baseline | GA API; \$0.02 / 1M |
| **Cohere Embed v4** (`embed-v4`) | **Multimodal** (Metin + Görsel) | 256–1536 (MRL) | **128K** (API'ye göre 512–128K) | MTEB v2 ~65.2; 100+ dilde kurumsal çok dilli liderlerden; özel VPC/on-prem dağıtım seçeneği | GA API (\$0.10–\$0.12 / 1M) |
| **BGE-M3** (BAAI) | Metin-Odaklı (Dense + Sparse + Multi-Vec) | 1024 (MRL yok) | 8.192 token | ~568M param; 100+ dil; **TR-MTEB** (26 Türkçe veri seti) üzerinde açık ağırlıklı temel referans; MIRACL SOTA; hibrit yoğun+seyrek arama | **MIT Lisansı**; Ollama / Hugging Face ile %100 yerel ve ücretsiz |
| **SigLIP 2** (`ViT-SO400M` / `B-16`) | Multimodal Dual-Encoder (Görsel + Metin) | 1152 (SO400M) / 768 (B-16) | Kısa metin (64–256 token) | **Crossmodal-3600 (XM3600, 36 dil):** B/16 ile ~41.4 R@1 (512 px), SO400M ile mSigLIP'e yakın çok dilli performans ve üstün İngilizce | **Apache 2.0**; yerel GPU/CPU (Infinity / ONNX) |
| **Jina CLIP v2** | Multimodal Dual-Encoder (Görsel + Metin) | 1024 (MRL: **64–1024**) | 8.192 token | ~0.9B param; **89 dil**; XM3600 I2T R@5: **%83.23** (NLLB-SigLIP-Large %80.16'dan +3.8% iyi); 256-dim'de %99+ kalite koruma | **Apache 2.0**; yerel çalıştırma veya Jina API |
| **OpenCLIP (`ViT-B/16`, `ViT-L/14`)** | Multimodal Dual-Encoder | 512 (`ViT-B/16`) / 768 (`ViT-L/14`) | 77 token (standart) | Görsel: ~86M (`B/16`) / ~304M (`L/14`) param; İngilizce zero-shot güçlü ancak Türkçe için NLLB/XLM-R tabanlı varyantlar gerekir | **MIT / Açık Ağırlık**; kolay ONNX dönüşümü |

### 3.2. Matryoshka (MRL) Boyut İndirgemesi ve Türkçe (TR-MTEB) Bulguları

- **Matryoshka Verimliliği:** `gemini-embedding-001` üzerinde 3072 boyuttan **768 boyuta** inildiğinde MTEB Multilingual skoru yalnızca `68.32 -> 67.99` düşerken (0.33 puan kayıp), SQLite BLOB depolama ve kosinüs benzerliği hesaplama maliyeti **%75 azalır** (4× küçülme). Benzer şekilde `jina-clip-v2`, 1024'ten **256 boyuta** indirildiğinde geri getirme kalitesinin %99'undan fazlasını korur.
- **Türkçe Değerlendirme (TR-MTEB):** Boğaziçi Üniversitesi tarafından oluşturulan **TR-MTEB** (sınıflandırma, kümeleme, çift sınıflandırma, erişim, bitext madenciliği ve STS olmak üzere 6 kategoride ~26 veri seti), Türkçe gibi sondan eklemeli dillerde `bge-m3` ve çok dilli Gemini/Cohere modellerinin klasik tek dilli modellere göre üstünlüğünü ölçmede standart haline gelmiştir.
- **CLIP Dual-Encoder "Multimodal Gap" Uyarısı:** `SigLIP 2` ve `Jina CLIP v2` gibi çift kodlayıcılı (*dual-encoder*) modellerde metin ve görsel gömmeleri vektör uzayında farklı kümelerde toplanabilir (*modality gap*). Bu durum, metin-metin benzerliği ile görsel-metin benzerliğini aynı kosinüs eşiğinde karıştırırken dikkatli kalibrasyon (veya ABTT/CSLS normalizasyonu) gerektirir. Buna karşılık **Gemini Embedding 2**, birleşik çok modlu mimarisiyle fotoğraf piksellerini ve Türkçe albüm tanımlarını tek uzayda yüksek tutarlılıkla hizalar.

---

## 4. Özelleşmiş Hafif Görüntü ve Yardımcı ONNX Modelleri

Mevcut mimaride Faz 2 öncesi uygulanan sıfır-token ön-filtreler (dosya adı regex'leri, Laplacian bulanıklık varyansı, UI düzlüğü oranı) tamamen deterministik sinyal işleme yöntemleridir. Bu katmanı derin öğrenme tabanlı ancak **CPU üzerinde milisaniyeler içinde çalışan ONNX modelleriyle** güçlendirmek, VLM kotasını %15–30 oranında daha da koruyabilir.

| Model / Araç | Görev | Mimari / Omurga | Parametre Sayısı | ONNX Dosya Boyutu | CPU Gecikmesi (Tek Görüntü) | Çıktı & Pratik Notlar |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **NIMA (Aesthetics / Technical)** | Estetik kalite & teknik bulanıklık/gürültü puanlaması | MobileNetV2 (`224×224`) | ~3.5M | **~13–14 MB** (FP32)<br>**~6.5–7 MB** (FP16)<br>**~3.5–4 MB** (INT8) | **5–15 ms** (Masaüstü/Sunucu CPU)<br>15–40 ms (Mobil CPU) | 1–10 arası 10 kutulu olasılık dağılımı döndürür; *Technical* varyantı hareket/odak bulanıklığını, *Aesthetics* varyantı bokeh ile gerçek bulanıklığı ayırt eder |
| **CLIP-IQA** | Sıfır-referans görsel kalite & estetik | CLIP ViT (`224×224` / `336×336`) | **~257.2M** (tam model) | ~350–600+ MB | GPU'da ~19 ms; CPU'da birkaç yüz ms | Doğal dil çiftleriyle (*"good photo"* vs *"bad photo"*) kalite ölçer; CPU toplu taramada NIMA'ya göre çok ağırdır |
| **SSCD** (Meta AI) | Kırpılmış, filtrelenmiş, ekran görüntüsü alınmış **kopya/yakın-kopya tespiti** | ResNet-50 + GeM Pooling (`288×288` / `320×320`) | ~23.5M–25.6M | **~97.4–98 MB** (FP32) | **~1.5–5.0 ms** (modern x86 CPU) / ~10–25 ms (yüksek çözünürlük) | **512-boyutlu** L2-normalize vektör üretir; kosinüs > `0.75` %90 kesinlikle kopyadır; algısal hash'lerin (dHash/PDQ) kaçırdığı kırpma ve filtreli kopyaları yakalar |
| **NudeNet v3** (`320n`) | Yerel NSFW / hassas içerik & güvenlik tespiti | YOLOv8n-tabanlı ONNX (`320×320`) | ~3.2M | **~12 MB** | **30–40 ms** (dizüstü CPU) | Tamamen çevrimdışı çalışır; API'ye gönderilmeden önce hassas kareleri filtreleyip gizliliği korur |
| **RapidOCR (`PP-OCRv4`)** | Sahne & belge metni tespiti/tanıma (fiş, slayt, tahta) | DBNet (`det`) + LCNet (`cls`) + CRNN/SVTR (`rec`) | ~5–15M | `det`: **4.5 MB**<br>`rec`: **10 MB** (Toplam ~15.8 MB) | `det`: ~225 ms (ONNX CPU)<br>OpenVINO E2E: ~76 ms | `det` H-mean: %84.76, `rec` karakter doğruluğu: %93.55; fiş/belge/slayt ayrımında yüksek doğruluk |
| **RapidOCR (`PP-OCRv5` / `v6`)** | Çok dilli sahne/el yazısı/karmaşık OCR | SVTR-HGNet (v5) / MetaFormer + LightSVTR (v6) | ~70M (v5 tam) | v5 `det` mobile: **4.6 MB**<br>v5 `rec` mobile: **16 MB** | v5 `det` ONNX CPU: **~165 ms**<br>v5 `rec`: **~71 ms** (>370 kar/sn CPU) | v5 el yazısı ve 30+ dilde v4'e göre E2E +13 puan iyileşme (Latince set Türkçe karakterler için uygun); v6 50+ dil ve %86.2 det H-mean |
| **MobileNetV3 (`Small` / `Large`)** | Ekran görüntüsü / belge / meme / normal fotoğraf sınıflandırma | Inverted Residual + SE + h-swish (`224×224`) | Small: **2.54M**<br>Large: **5.4M** | Small: **~9.7 MB** (FP32) / **2.6 MB** (INT8)<br>Large: ~21–22 MB | Small: **~1–2 ms** (CPU)<br>Large: **~2–4 ms** (CPU) | ResNet-50'den 6–15× daha hızlı; ince ayarlı 4–5 sınıflı hafif gürültü sınıflandırıcısı için ideal omurga |

---

## 5. Mevcut Kod Tabanımızla Bağlantı (`src/` & `config.yaml`)

Projede halihazırda kurulu olan yapı, yukarıdaki bulgularla yüksek oranda örtüşmektedir:

1. **VLM Birincil & Yedek Zinciri (`config.yaml` & `src/vision_analyzer.py`):**
   - `config.yaml` içinde `vision.model: "gemini-3.5-flash-lite"`, `vision.fallback_model: "gemma-4-31b-it"` ve `vision.text_model: "gemma-4-31b-it"` tanımlıdır.
   - `src/vision_analyzer.py` içindeki `_call_structured()` metodu, birincil model (`gemini-3.5-flash-lite`) 429/kota hatasına (`_is_quota_or_rate_error`) çarptığında otomatik olarak `gemma-4-31b-it` modeline geçiş yapar. Ayrıca `_invoke_model_structured()` içinde `response_schema` desteklenmeyen modellerde şemayı prompt sonuna ekleyen `_is_schema_unsupported_error()` geri dönüşü mevcuttur.
   - Bu tasarım, Flash-Lite'ın ~500 RPD sınırından Gemma 4 31B'nin ~14.400 RPD ücretsiz kotasına kesintisiz geçiş sağladığı için mimari olarak çok isabetlidir.

2. **Metin Modelleri ve Taksonomi / Sınır Kararı (`src/vision_analyzer.py` & `src/cluster_planner.py`):**
   - `backfill_taxonomy()` ve küme adlandırma / borderline judging (`src/cluster_planner.py`) için `text_model: "gemma-4-31b-it"` birincil, `vision.model` ise yedek olarak kullanılmaktadır. Bu sayede pahalı/kısıtlı VLM kotası metin görevlerine harcanmaz.

3. **Embedding Altyapısı (`config.yaml` & `src/embeddings.py` & `src/cluster_planner.py`):**
   - `config.yaml` şu an `embedding_provider: "gemini"`, `embedding_model: "gemini-embedding-001"`, `embedding_output_dim: null` (varsayılan 3072 boyut) ve yerel alternatif olarak `ollama_embedding_model: "bge-m3"` kullanmaktadır.
   - Dikkat çekici şekilde `src/cluster_planner.py` (satır 273) içinde `gemini-embedding-2` için ön hazırlık kontrolü (`if not self.config.vision.embedding_model.startswith("gemini-embedding-2"):`) halihazırda bulunmaktadır.

4. **Ön-Filtreleme Katmanı (`src/contact_sheet.py` & `src/vision_analyzer.py`):**
   - Şu an `compute_laplacian_sharpness()` (`blur_laplacian_threshold: 28.0`), `compute_ui_flatness_ratio()` (`screen_aspect_ui_flatness_threshold: 0.22`) ve dosya adı regex'leri (`_SCREENSHOT_FILENAME_RE`, `_MESSAGING_FILENAME_RE`) kullanılmaktadır.
   - Laplacian varyansı yalnızca yüksek frekanslı kenarları ölçtüğünden, **sanatsal arka plan bulanıklığı (bokeh/portre)** ile **gerçek hareket/odak bulanıklığını** ayırt etmekte zorlanabilir.

---

## 6. Uygulanabilir Geliştirme Önerileri (Öncelik Sırasıyla)

### P0 — Hemen Uygulanabilir (Düşük Efor, Yüksek Etki)
1. **Matryoshka Boyut İndirgemesi (`embedding_output_dim: 768`):**
   - `config.yaml` içinde `embedding_output_dim: null` (3072-d) yerine `768` değerini aktifleştirin. `gemini-embedding-001` MTEB Multilingual skorunda yalnızca `~0.33` puan kaybederken (`68.32 -> 67.99`), SQLite `organizer.db` vektör BLOB boyutunu ve ABTT/CSLS SVD hesaplama süresini **4× azaltır**. (Not: Mevcut gömmelerin `maintenance.py` ile yeniden hesaplanması gerekir.)
2. **`gemini-embedding-2` Geçişinin Tamamlanması:**
   - Metin özetine ek olarak, özellikle metni zayıf veya belirsiz karelerde ham küçük resmi (*thumbnail*) doğrudan `gemini-embedding-2` (1000 RPD ücretsiz / \$0.20/1M) ile gömmek, çok dilli (TR/EN) kümeleme tutarlılığını ve mevcut albüm eşleştirme (*Recall@1*) başarısını belirgin şekilde artıracaktır.

### P1 — Orta Vadeli Mimari İyileştirmeler
3. **Laplacian + NIMA-Technical Hibrit Bulanıklık Filtresi:**
   - Mevcut `compute_laplacian_sharpness` filtresinin gri alanda bıraktığı (ör. `20.0–45.0` varyans aralığındaki) kareler için `~7 MB` FP16 ONNX boyutundaki **NIMA-Technical (MobileNetV2)** modelini opsiyonel bir katman olarak ekleyin. CPU'da 5–15 ms gecikme ile portre bokeh fotoğraflarının yanlışlıkla `blurry` olarak elenmesini önler.
4. **Hafif ONNX Gürültü & Kopya Katmanı (`MobileNetV3-Small` + `SSCD` + `NudeNet v3`):**
   - `ui_flatness_ratio` yerine/yanına `2.6 MB` INT8 **MobileNetV3-Small** tabanlı bir `screenshot / receipt_doc / slide_board / photo` ön sınıflandırıcısı eklemek, VLM'e giden gürültü oranını ciddi ölçüde düşürür.
   - Burst/benzer kare tekilleştirmede `dHash` yetersiz kaldığında (kırpılmış veya WhatsApp'tan sıkıştırılmış kopyalar), **SSCD ResNet50** (512-d, ~98 MB ONNX, ~2–5 ms CPU) ile `cos_sim > 0.75` kontrolü yapılabilir.
   - Gizlilik odaklı arşivlerde `NudeNet v3` (~12 MB ONNX, 30–40 ms CPU) ile hassas kareler bulut API'ye gönderilmeden yerel olarak işaretlenebilir.
5. **Belge/Fiş/Slayt Yoğun Karelerde RapidOCR (`PP-OCRv5 Latin`) Desteği:**
   - `ui_flatness_ratio` yüksek çıkan veya belge şüphesi taşıyan karelerde `PP-OCRv5` mobil ONNX (~20 MB toplam) ile metin çıkarıp `text_model` (`gemma-4-31b-it`) üzerinden sınıflandırmak, pahalı Vision kotasını korur.

### P2 — Uzun Vadeli / Çevrimdışı & Çok Sağlayıcılı Esneklik
6. **Tam Çevrimdışı (Local-First) VLM + Embedding Profili:**
   - Ollama üzerinde **VLM:** `gemma4:26b` (24 GB VRAM) veya `gemma4:e4b` (8 GB RAM/VRAM) + **Embedding:** `bge-m3` veya `Jina CLIP v2` (256-dim Matryoshka) kombinasyonu ile sıfır bulut API bağımlılığı sunan "Offline Privacy Mode" profili eklenebilir. (Ollama çağrılarında `num_ctx` değerinin varsayılan 4096 yerine en az 16384–32768 olarak ayarlanması şarttır.)
7. **Çok Sağlayıcılı Metin Yönlendirici (Groq / OpenRouter Fallback):**
   - Google AI Studio projesi hem Flash-Lite hem Gemma 4 sınırlarına ulaştığında, `text_model` çağrıları için Groq (`qwen3` serisi, 1.000 RPD) veya OpenRouter ücretsiz/düşük maliyetli uç noktalarına düşen ikincil bir OpenAI-uyumlu adaptör eklenebilir.

---

## 7. Kaynaklar ve Referanslar

| Başlık / Kaynak | Kapsam | URL |
| :--- | :--- | :--- |
| **Gemini 3.5 Flash-Lite vs GPT-4.1 mini** | Bağlam uzunluğu, fiyat, Elo ve Epoch karşılaştırması | https://vandatateam.com/ai-model-benchmarks/compare/gemini-3-5-flash-lite-vs-gpt-4-1-mini |
| **Llama 4 Scout vs Gemini 3.1 Flash-Lite (DocsBot)** | MRCR v2, bağlam penceresi, multimodal özellikler | https://docsbot.ai/models/compare/llama-3-2-11b-vision-instruct/gemini-3-1-flash-lite |
| **Gemini 2.5 Flash-Lite vs Llama 4 Scout (LLM-Stats)** | Fiyatlandırma, 10M vs 1M bağlam, parametreler | https://llm-stats.com/models/compare/gemini-2.5-flash-lite-vs-llama-4-scout |
| **GPT-4.1 mini vs Llama 4 Scout (Roboflow)** | Vision görevleri, fiyat ve bağlam karşılaştırması | https://playground.roboflow.com/models/compare/gpt-4-1-mini-vs-llama-4-scout |
| **Gemini API Free Tier Rate Limits (AI Free API)** | Flash-Lite (500 RPD), Gemma 4 (14.400 RPD), Embedding 2 (1.000 RPD) | https://www.aifreeapi.com/en/posts/gemini-api-free-tier-20-rpd-limit-bypass |
| **Google AI Studio Free Tier Limits (TwitterAPI.io)** | Proje bazlı kota, 429 davranışı ve veri gizliliği | https://twitterapi.io/blog/google-ai-studio-free-tier-limits |
| **Gemini API Free Tier Guide (Apidog)** | Ücretsiz katman model listesi ve Tier 1 geçişi | https://apidog.com/blog/gemini-api-free-tier |
| **Gemma 4 Model Library & Benchmarks (Ollama)** | E2B, E4B, 12B, 26B-A4B, 31B MMMU Pro, OmniDocBench 1.5 skorları | https://ollama.com/library/gemma4:26b |
| **Google Gemma 4 Technical Deep Dive (Qubrid)** | Mimari, PLE, MoE, 128K/256K bağlam, JSON/bbox uyumu | https://www.qubrid.com/blog/google-gemma-4-technical-deep-dive-architecture-moe-benchmarks-production-guide |
| **Gemma 4 Review & Local Hardware Guide (BinaryVerseAI)** | 12B Unified dahil VRAM ve donanım gereksinimleri | https://binaryverseai.com/google-gemma-4-review-best-local-llm-benchmarks |
| **Gemma 4 on Ollama Speed Benchmarks (Markaicode)** | 26B-A4B vs 31B tok/s ve `num_ctx` uyarısı | https://markaicode.com/benchmarks/gemma-4-ollama-benchmark |
| **Qwen3-VL vs Qwen2.5-VL (AI/TLDR)** | Bağlam penceresi, fiyat ve benchmark kıyaslaması | https://ai-tldr.dev/models/compare/qwen3-vl-vs-qwen2-5-vl |
| **Qwen3-VL Overview** | Interleaved-MRoPE, DeepStack, 32 dil OCR | http://qwen3-vl.com |
| **Claude Haiku 4.5 Specs & Pricing (BenchLM / AnotherWrapper)** | 200K bağlam, \$1/\$5 fiyat, MMMU/MMLU skorları | https://benchlm.ai/models/claude-haiku-4-5 |
| **Gemini Embedding 2 (Google DeepMind)** | Multimodal MTEB Multilingual (69.9), TextCaps, Docci skorları | https://deepmind.google/models/gemini/embedding |
| **gemini-embedding-001 Specs (Python Alchemist)** | 68.32 MTEB, Matryoshka, 2.048 token sınırı | https://www.pythonalchemist.com/embeddings/gemini-embedding-001 |
| **Gemini Embedding 2 Complete Guide (o-mega)** | Matryoshka boyut/kalite tablosu (3072 -> 256) | https://o-mega.ai/articles/gemini-embedding-2-complete-multimodal-guide-2026 |
| **Embedding Models 2026 Compared (Blck Alpaca)** | OpenAI, Cohere Embed v4, BGE-M3, Jina v3/v4 | https://blckalpaca.at/en/knowledge-base/ai-agents/what-is-a-rag-system/embedding-models-2026-compared-text-embedding-3-cohere-bge-m3-voyage-jina |
| **Universal Embeddings for Multimodal Multilingual Retrieval (ACL 2025)** | Çok dilli multimodal erişim kıyaslamaları | https://aclanthology.org/2025.mrl-main.36.pdf |
| **Jina CLIP v2 Paper & Blog (arXiv / Jina AI)** | 89 dil, XM3600, Matryoshka 64–1024 tablosu | https://arxiv.org/html/2412.08802v1 |
| **Multimodal Embeddings: SigLIP-2, JinaCLIP-v2, Cohere (Spheron)** | Çıktı boyutları, çözünürlük ve sunum araçları | https://www.spheron.network/blog/multimodal-embedding-models-gpu-cloud-siglip2-jinaclip-cohere |
| **Multilingual SigLIP 2 Analysis (EmergentMind)** | Crossmodal-3600 ve İngilizce-çok dilli dengesi | https://www.emergentmind.com/topics/multilingual-siglip |
| **RapidOCR PP-OCRv5 ONNX Benchmarks** | PP-OCRv4 vs v5 ONNX CPU hız ve H-mean metrikleri | https://rapidai.github.io/RapidOCRDocs/v3.7.0/blog/2025/05/26/rapidocr-%E9%9B%86%E6%88%90-pp-ocrv5_det-%E6%A8%A1%E5%9E%8Bmobileserver%E8%AE%B0%E5%BD%95/ |
| **Fast OCR in Production: RapidOCR & ONNX Runtime (PolyReID)** | 15.8 MB PP-OCRv4 pipeline bellek ve gecikme analizi | https://polyreid.com/blog/en/rapidocr-onnx-runtime-production |
| **PP-OCRv5 on Hugging Face** | 0.07B parametre, CPU 370+ karakter/sn, VLM karşılaştırması | https://huggingface.co/blog/baidu/ppocrv5 |
| **NudeNet v3 in Python (AI Engine)** | ~12 MB ONNX, CPU'da 30–40 ms çıkarım süresi | https://ai-engine.net/blog/nsfw-detection-api-vs-nudenet-open-source |
| **SSCD Copy Detection (Meta Research GitHub)** | 512-d L2-normalize tanımlayıcı, `cos_sim > 0.75` eşiği | https://github.com/facebookresearch/sscd-copy-detection/blob/main/README.md |
| **CLIP-IQA (TorchMetrics) & NR-IQA Complexity (PMC)** | 257.2M parametre ve gecikme karşılaştırması | https://pmc.ncbi.nlm.nih.gov/articles/PMC13278474 |
| **MobileNetV3 ARM CPU Latency Benchmark** | MobileNetV3-Small vs EfficientNet-Lite gecikme analizi | https://buttondown.com/ckae930413/archive/mobilenetv3-vs-efficientnet-lite-arm-cpu-latency |
