# Domain 15: İleri Gizlilik, Tam Yerel Çıkarım (Edge/NPU), Paylaşımlı Kütüphane Senkronizasyonu ve Yaşam Evreleri Modellemesi

Bu doküman, kişisel fotoğraf arşivlerinin buluta bağımlı kalmadan veya buluta minimum veri sızdırarak işlenmesi için dört ileri düzey araştırma alanını birleştirir: (1) model kuantizasyonu ve NPU hızlandırmasıyla tamamen cihaz-içi (on-device) görsel/çok-kipli çıkarım, (2) bulut API'lerine gönderim öncesi yerel hassas içerik (NSFW, kimlik, pasaport, kredi kartı, tıbbi belge) ön-tarama ve karantina kalkanı, (3) Google Fotoğraflar Partner Sharing ve paylaşımlı albüm sahiplik/çakışma semantiği, (4) uzunlamasına (longitudinal) fotoğraf akışlarından tam yerel gizlilikle yaşam evreleri ve persona çıkarımı.

---

## 1. Model Kuantizasyonu (GGUF / ONNX / INT4 / Q4_K_M / AWQ) ve NPU Hızlandırmasıyla Tamamen Yerel Çıkarım

### 1.1. Literatür ve Teknik Bulgular

Tüketici sınıfı dizüstü bilgisayarlarda (4–16 GB RAM/VRAM) çok-kipli görme-dil modellerinin (VLM) ve gömme (embedding) modellerinin yerel olarak çalıştırılması, bellek bant genişliği ve ağırlık depolama darboğazlarını aşan düşük bitli kuantizasyon ve donanım-özel çalıştırma motorlarına (runtime) dayanır.

#### Kuantizasyon Formatları ve Algoritmik Farklar
- **AWQ (Activation-aware Weight Quantization — Lin et al., MLSys 2024 Best Paper):** Tüm ağırlıkların eşit önemde olmadığını, yalnızca ~%1'lik "belirgin" (salient) ağırlık kanallarının korunmasının kuantizasyon hatasını dramatik biçimde azalttığını gösterir. Önemli kanalları ağırlık büyüklüğünden değil **aktivasyon dağılımından** tespit eder ve karma-hassasiyetli (mixed-precision) donanım verimsizliğinden kaçınmak için kanal bazlı eşdeğer ölçekleme (per-channel scaling) uygular. Geri yayılım (backpropagation) veya kalibrasyon kümesine aşırı uyum gerektirmediği için çok-kipli VLM'lere doğrudan genellenebilir; W4A16 (4-bit ağırlık, 16-bit aktivasyon) düzeninde TinyChat/Marlin GPU çekirdekleriyle FP16'ya kıyasla ~3x hızlanma sağlar. Ancak AWQ ve GPTQ temelde CUDA/GPU sunucu (vLLM, TensorRT-LLM, SGLang) ekosistemine yöneliktir; saf CPU veya kısıtlı VRAM'li dizüstü makinelerde katman taşırma (offloading) desteği zayıftır.
- **GGUF ve K-Quants (`Q4_K_M`, `Q5_K_M`, `IQ4_XS`):** `llama.cpp` ve Ollama ekosisteminin standart tek-dosya (ağırlıklar + tokenizer + şablon + `mmap` destekli bellek eşleme) formatıdır. `Q4_K_M` (4-bit K-quant Medium), ağırlık bloklarına önem derecesine göre karma bit genişliği (çoğu katman 4-bit, kritik dikkat/projeksiyon katmanları 6-bit) uygular; FP16'ya göre bellek kullanımını %70–75 azaltırken (örneğin 7B–8B model ~16 GB FP16'dan ~4.5–4.9 GB'a düşer) perplexity/MMLU kalite kaybını yalnızca %1–3 bandında tutar. AVX2/AVX-512 (x86), ARM NEON ve Apple Metal/CUDA hibrit katman bölüştürme (`CPU RAM + GPU VRAM`) desteği sayesinde tüketici dizüstü bilgisayarlar için en pratik yerel VLM/LLM formatıdır.
- **Çok-Kipli Projektör (`mmproj`) Hassasiyet Kuralı:** `llama.cpp` ve topluluk GGUF dağıtımlarında (ör. Qwen2.5-VL 7B, Gemma 3/4, MiniCPM-V) dil modeli ile görsel kodlayıcı/projektör (`mmproj`) ayrı tutulur. Literatür ve pratik kıyaslamalar, dil ağırlıkları `Q4_K_M` olsa dahi `mmproj` dosyasının `F16`/`BF16` (veya en az `Q8_0`) tutulması gerektiğini gösterir; görsel projektörün agresif 4-bit kuantizasyonu küçük metin/OCR ve ince sahne ayrıntılarında belirgin doğruluk kaybına yol açar.

#### Tüketici Donanımı (4–16 GB RAM/VRAM) İçin Yerel VLM ve Gömme Matrisi

| Bellek Kademesi | Önerilen Yerel VLM (GGUF / INT4) | Yaklaşık Ayak İzi (Model + `mmproj`) | Kullanım Profili |
| :--- | :--- | :--- | :--- |
| **4–6 GB RAM/VRAM** | `Gemma 3 4B (Q4_K_M)`, `SmolVLM2 2.2B` | ~2.0–3.2 GB | Düşük bellekli dizüstülerde temel sahne betimleme ve sınıflandırma |
| **8–12 GB RAM/VRAM** | `Qwen2.5-VL 7B (Q4_K_M + Q8_0 mmproj)` veya `Qwen3-VL 8B`, `MiniCPM-V` | ~5.5–6.8 GB | Contact-sheet / tekil fotoğraf analizi, güçlü OCR ve yapısal JSON üretimi |
| **16 GB RAM/VRAM** | `Qwen2.5-VL 7B (Q5_K_M/Q6_K)` veya MoE (`--n-cpu-moe` ile uzman taşırma) | ~7.0–14.5 GB | Yüksek doğruluklu yapısal taksonomi ve sınır-vaka (borderline) hakemliği |

#### ONNX Runtime Execution Providers (EP) ve NPU Hızlandırması
ONNX Runtime, tek bir `.onnx` grafiğini düğüm/alt-grafik düzeyinde (`GetCapability()`) donanıma özel Execution Provider'lara (EP) yönlendirir ve sabit katlama (constant folding), operatör birleştirme (operator fusion) ile QDQ (Quantize/Dequantize) INT8/INT4 düğümlerini yerel çekirdeklere gömer:
- **DirectML EP (Windows):** DirectX 12 uyumlu tüm NVIDIA, AMD, Intel ve Qualcomm GPU'larda CUDA bağımlılığı olmadan tek API ile hızlandırma sunar.
- **OpenVINO EP (Intel CPU / iGPU / NPU):** Intel Meteor Lake / Core Ultra ve sonrası NPU'lar ile entegre GPU'larda NNCF (INT8/INT4/NF4) ağırlık sıkıştırması ile görüntü dönüştürücülerinde (ViT/CLIP/OCR) genel DirectML yoluna kıyasla ~%30'a kadar daha düşük gecikme sağlayabilir.
- **CoreML EP (Apple Silicon):** macOS'ta Apple Neural Engine (ANE) ve Metal GPU'ya alt-grafik yönlendirmesi yapar (Apple Silicon üzerinde büyük VLM'ler için `MLX` de yüksek bellek bant genişliği avantajı sunar).
- **QNN EP (Qualcomm Hexagon NPU):** Windows Copilot+ PC (Snapdragon X Elite) cihazlarda INT4/INT8 kuantize modelleri doğrudan Hexagon NPU üzerinde düşük güç tüketimiyle çalıştırır.
- **CPU EP (MLAS / XNNPACK):** AVX-512 ve ARM NEON SIMD çekirdekleriyle evrensel geri dönüş (fallback) katmanı sağlar.

### 1.2. Mevcut Kod Tabanımızla Bağlantı

- `src/config.py` içinde `VisionConfig` halihazırda gömme (embedding) aşaması için hibrit yerel altyapıya sahip: `embedding_provider: Literal["gemini", "ollama", "local_tfidf"] = "gemini"`, `ollama_base_url = "http://127.0.0.1:11434"` ve `ollama_embedding_model = "bge-m3"`. Bu sayede `src/cluster_planner.py` yerel Ollama gömme hattını destekliyor.
- Ancak **görsel analiz katmanı (`src/vision_analyzer.py`)** tamamen bulut tabanlı `GeminiVisionService` (`gemini-3.5-flash-lite` / `gemma-4-31b-it` fallback) üzerine kurulu; `VisionConfig` içinde yerel bir `vision_provider` (`"gemini" | "ollama" | "llama_cpp"`) veya ONNX Runtime Execution Provider seçimi bulunmuyor.
- Ayrıca `src/vision_analyzer.py` içindeki sıfır-token ön-filtre (`detect_zero_token_noise`) yalnızca dosya adı regex'i, ekran en-boy oranı/düzlük (`compute_ui_flatness_ratio`) ve Laplacian keskinliği (`compute_laplacian_sharpness`) gibi klasik sinyal yöntemlerini kullanıyor; henüz ONNX tabanlı yerel bir görsel sınıflandırıcı veya gömme motoru devrede değil.

### 1.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Yerel VLM Sağlayıcı Soyutlaması (`vision_provider: "gemini" | "ollama" | "openai_compat"`):** `src/vision_analyzer.py` içindeki `GeminiVisionService` arayüzünü `BaseVisionService` soyut sınıfına ayırın. Ollama (`/api/chat` + `format: json_schema`) ve `llama-server` (OpenAI uyumlu `/v1/chat/completions`) üzerinden yerel `Qwen2.5-VL-7B (Q4_K_M)` veya `Gemma 3 4B` çalıştırılabilmesini sağlayın. `mmproj` hassasiyeti ve küçük model bağlam sınırı nedeniyle yerel VLM modunda `contact_sheet` yerine otomatik `2x2` ızgara veya `single_image` moduna düşen güvenli bir ön-ayar ekleyin.
- **[P1] ONNX Runtime Çok-Donanımlı EP Seçici (`src/local_runtime.py`):** Yerel güvenlik tarayıcısı, OCR ve CLIP/SigLIP gömme çıkarıcıları için otomatik EP öncelik zinciri (`["OpenVINOExecutionProvider", "QNNExecutionProvider", "CoreMLExecutionProvider", "DmlExecutionProvider", "CUDAExecutionProvider", "CPUExecutionProvider"]`) tanımlayan bir yardımcı modül ekleyin; `onnxruntime.get_available_providers()` çıktısına göre kurulum gerektirmeden en hızlı yerel donanıma (NPU/iGPU/GPU/CPU) düşsün.
- **[P2] Bellek Bütçesine Duyarlı Otomatik Model Profili ve Hibrit Yönlendirme:** Sistem RAM/VRAM bilgisini (`psutil` / donanım yoklaması) okuyarak 4–6 GB, 8–12 GB ve 16+ GB profillerine göre uygun kuantizasyon (`Q4_K_M` vs `Q5_K_M`) öneren bir `--privacy-mode local_only` CLI bayrağı sunun; düşük güven skorlu (`confidence < low_confidence_threshold`) ve hassas olmayan kareler için isteğe bağlı bulut yükseltmesi (hybrid escalation) seçeneğini koruyun.

---

## 2. Hassas Fotoğraf Tespiti (NSFW, Kimlik, Pasaport, Kredi Kartı, Tıbbi Belge) ve Otomatik Yerel Karantina Kalkanı

### 2.1. Literatür ve Teknik Bulgular

Kişisel fotoğraf kütüphanelerinde bulut VLM API'lerine (Gemini vb.) küçük resim (thumbnail) gönderilmeden önce **sıfır-bulut (zero-cloud) yerel ön-tarama** yapılması hem mahremiyet hem de API güvenlik politikası (safety block / hesap ihlali) açısından kritiktir. Literatür, tek bir dedektöre güvenmek yerine çok katmanlı (savunma derinliği / defense-in-depth) yerel tarama mimarisini önerir.

#### Katman 1: Yerel NSFW ve Uygunsuz Görsel Ön-Taraması
- **NudeNet v3 (ONNX / YOLOv8 tabanlı):** TensorFlow bağımlılığını kaldırarak doğrudan ONNX Runtime üzerinde çalışan (~46 MB) bölge tabanlı (spatial object detection) bir vücut parçası dedektörüdür. `EXPOSED_GENITALIA`, `EXPOSED_BREAST`, `EXPOSED_BUTTOCKS` gibi açık sınıflarla `FACE`, `FEET`, `BELLY` gibi zararsız sınıfları ayırır; böylece politika bazlı ince eşikleme ("plaj/mayo serbest, açık çıplaklık karantinaya") yapılabilir. CPU üzerinde kare başına ~18–26 ms mertebesinde çalışır.
- **OpenNSFW2 ve ViT Toplulukları (Ensemble):** OpenNSFW2 (~11 MB CNN, 224×224) çok hızlı bir genel NSFW olasılık skoru üretir ancak bağlamı (sanat, heykel, tıbbi/bebek fotoğrafı) ayırt etmekte zorlanır. Pratik cihaz-içi sistemler (ör. `MajorityEnsemble` / `detect-then-classify`), düşük boyutlu CNN + NudeNet uzamsal kutularını birleştirerek yanlış pozitifleri (false positive) azaltır.
- **CLIP Sıfır-Atış Güvenlik Probları (Q16, MultiHeaded, Safe-CLIP & UnsafeBench — Qu et al., CCS 2025 / arXiv:2405.03486):** *UnsafeBench* çalışması, sıfırdan eğitilen küçük dedektörlerin (NudeNet gibi) gürültü/bozulmalara ve bağlam kaymalarına karşı kırılgan olduğunu (ortalama gürbüz doğruluk ~0.293), buna karşılık önceden eğitilmiş CLIP tabanlı güvenlik sınıflandırıcılarının (Q16 soft-prompt cosine benzerliği, MultiHeaded doğrusal problar) çok daha yüksek gürbüzlük ve çok-kategorili kapsama (şiddet, kendine zarar verme, cinsel içerik, şok edici tıbbi/yaralanma görüntüleri) sunduğunu kanıtlar. *Safe-CLIP* (arXiv:2311.16254) ve *UnsafeBench*, `Q16 + NudeNet` gibi hibrit toplulukların (ensemble) tekil modellere göre açıkça üstün olduğunu raporlar.

#### Katman 2: Yerel OCR + Deterministik Sağlama (Checksum) ile Hassas Belge / PII Tespiti
Fotoğraf arşivlerindeki en yüksek gizlilik riski çoğu zaman NSFW değil, yanlışlıkla çekilmiş **pasaport, ulusal kimlik kartı, kredi/banka kartı ve tıbbi rapor** fotoğraflarıdır:
- **Hafif Yerel OCR Motoru (`RapidOCR` / `PaddleOCR` ONNX):** `RapidOCR`, PaddleOCR'ın metin tespit (DBNet) ve tanıma (SVTR/CRNN) modellerini doğrudan ONNX Runtime üzerinde (Apache-2.0, PaddlePaddle bağımlılığı olmadan) çalıştırır; CPU veya DirectML/OpenVINO ile milisaniyeler içinde metin çıkarır.
- **Pasaport ve Ulusal Kimlik Kartı — ICAO Doc 9303 MRZ Doğrulaması:** Uluslararası tüm pasaportlar (**TD3**: 2 satır × 44 karakter) ve Türkiye Yeni Kimlik Kartı ile AB ulusal kimlikleri (**TD1**: 3 satır × 30 karakter; EU Regulation 2019/1157) alt bölümde OCR-B yazı tipinde, `<` dolgu karakterli Makinece Okunabilir Bölge (MRZ) taşır. ICAO 9303, her kritik alan (belge no, doğum tarihi, son geçerlilik) için **7-3-1 ağırlıklı modülo-10 sağlama basamağı (check digit)** tanımlar. OCR çıktısında `<<` kalıbı + MRZ satır uzunluğu + 7-3-1 mod-10 doğrulamasının geçmesi, neredeyse sıfır yanlış pozitif ile kesin pasaport/kimlik tespiti sağlar. Ayrıca Türkiye bağlamında 11 haneli **T.C. Kimlik Numarası algoritması** (ilk 10 hanenin mod-10 ve tek/çift basamak sağlama kuralı) ile OCR metni yerel olarak doğrulanabilir.
- **Kredi / Banka Kartı — Luhn (Mod-10) Algoritması + BIN/Son Kullanma Kalıbı:** 13–19 haneli kart numarası adayları yerel **Luhn algoritması** ile doğrulanır; aynı görselde `MM/YY` (son kullanma tarihi) veya `CVV/CVC` / kart şeması anahtar kelimesi (`VISA`, `MASTERCARD`, `TROY`, `IBAN` — `TR` + 24 hane mod-97) birlikte bulunduğunda yüksek güvenle finansal PII olarak işaretlenir.
- **Tıbbi Belge ve Reçete Tespiti:** Microsoft **Presidio** (`presidio-analyzer` + `presidio-image-redactor`) gibi yerel PII çerçevelerine ek olarak, yerel OCR çıktısında tıbbi anahtar terimler (`e-Nabız`, `ICD-10`, `epikriz`, `radyoloji`, `hemogram`, `reçete`, `patoloji`, `laboratuvar sonucu`, `MRI/CT`, `blood test`, `prescription`) veya CLIP sıfır-atış tıbbi/röntgen probu ile birleştirilmiş kural motoru, kişisel sağlık verilerinin (KVKK/GDPR Özel Nitelikli Kişisel Veri) buluta çıkmasını engeller.

### 2.2. Mevcut Kod Tabanımızla Bağlantı

- `src/safety.py` içinde `FORBIDDEN_RPC_IDS` kümesi `StLnCe` (Move to locked folder) ve `Pp2Xxe` (Remove from locked folder) RPC'lerini **kalıcı olarak yasaklar**. Bu son derece doğru bir güvenlik sınırıdır; araç kullanıcının Google Fotoğraflar Kilitli Klasörüne uzaktan müdahale etmemelidir.
- Ancak `src/vision_analyzer.py` içindeki `detect_zero_token_noise()` fonksiyonu şu anda yalnızca teknik gürültüyü (`screenshot`, `receipt_doc`, `blurry`) yakalar. Hatta `receipt_doc` için Google sunucu indeksi ipucu (`server_noise_hint`) yoksa, kimlik/pasaport/kredi kartı/tıbbi belge veya mahrem (NSFW) fotoğraflar doğrudan `build_contact_sheet()` ile contact-sheet'e girip **Gemini bulut API'sine gönderilmektedir**.
- `src/db_schema.py` içindeki `photos.status` sütunu şu an `pending`, `analyzed`, `skipped` vb. durumları taşır; buluta gönderilmeden yerel karantinaya alınan hassas öğeler için özel bir `sensitive_excluded` durumu veya `sensitivity_reason` alanı yoktur.
- `src/config.py` içinde `PrivacyConfig` yalnızca `send_person_names_to_llm: bool = False` ve `pet_cluster_names` alanlarını içerir; yerel hassas içerik kalkanı ayarları henüz tanımlanmamıştır.

### 2.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Sıfır-Bulut Yerel Karantina Kalkanı (`src/sensitive_shield.py` + `status='sensitive_excluded'`):**
  - `src/vision_analyzer.py` içinde `build_contact_sheet()` ve `analyze_single_photo()` çağrılarından **kesinlikle önce** çalışan yerel bir `screen_sensitive_photo(thumb_path, row, config)` kapısı ekleyin.
  - Tespit edilen görselleri buluta hiç göndermeden `photos.status = 'sensitive_excluded'` ve `photos.error_message` (veya yeni `sensitivity_flags_json` sütunu: `nsfw_explicit`, `id_mrz`, `tckn`, `credit_card_luhn`, `iban`, `medical_doc`) olarak işaretleyin; yerel önbellekteki thumbnail dosyasını isteğe bağlı anında silin (`purge_sensitive_thumbnails: bool = True`).
  - `src/config.py` → `PrivacyConfig` altına `enable_local_sensitive_shield: bool = True`, `block_nsfw_before_cloud: bool = True`, `block_pii_documents_before_cloud: bool = True`, `nsfw_threshold: float = 0.60` alanlarını ekleyin.
- **[P1] Çok-Katmanlı ONNX Ön-Tarama Boru Hattı (Hızlı → Derin Kademe):**
  - *Aşama A (Maliyet < 5 ms):* Dosya adı / EXIF / `server_noise_hint == 'receipt_doc'` tetikleyicileri. `receipt_doc` olarak işaretli belgeleri zaten buluta göndermeyin; ek olarak `RapidOCR` (ONNX) çalıştırarak ICAO 9303 MRZ (7-3-1 mod-10), T.C. Kimlik No mod-10, Luhn kredi kartı, TR-IBAN mod-97 ve tıbbi anahtar kelime kontrolü yapın.
  - *Aşama B (Maliyet ~20–40 ms):* NudeNet v3 ONNX (yalnızca açık cinsel sınıflar: `FEMALE_GENITALIA_EXPOSED`, `MALE_GENITALIA_EXPOSED`, `FEMALE_BREAST_EXPOSED`, `ANUS_EXPOSED`, `BUTTOCKS_EXPOSED`) + isteğe bağlı OpenNSFW2/CLIP Q16 eşik birleşimi. Plaj/spor/bebek fotoğraflarındaki yanlış pozitifleri önlemek için `COVERED` sınıfları dışarıda bırakın.
- **[P2] Yerel "Kilitli Klasör Öneri Raporu" (Salt-Okunur):** `StLnCe` RPC'si yasaklı kalmaya devam ederken, `plan_preview.html` içinde ayrı ve şifrelenebilir/gizlenebilir bir "Hassas İçerik Karantinası (Buluta Gönderilmedi)" sekmesi sunun; kullanıcı isterse bu öğelerin Google Fotoğraflar URL'lerini açıp manuel olarak kendi Kilitli Klasörüne taşıyabilsin.

---

## 3. Partner Sharing (Eş Paylaşımı) ve Paylaşımlı Albüm Çakışma / Senkronizasyon Çözümlemesi

### 3.1. Literatür ve Teknik Bulgular

Google Fotoğraflar'da paylaşımlı medya iki tamamen farklı veri modeli üzerinden çalışır ve ikisinin sahiplik, depolama kotası, tekilleştirme ve yazma semantiği birbirinden keskin biçimde ayrılır:

#### A. Partner Sharing (Eş Paylaşımı) Semantiği
Resmi Google Fotoğraflar dokümantasyonu (`support.google.com/photos/answer/7378858`) ve topluluk tersine mühendislik analizlerine (`Google-Photos-Toolkit` / GPTK) göre:
1. **Tek Yönlü, 1-e-1 İlişki:** Her hesap yalnızca tek bir eşle paylaşım yapabilir; paylaşım tek yönlüdür (karşılıklı olması için iki tarafın ayrı ayrı etkinleştirmesi gerekir). Paylaşım tüm kütüphane, belirli bir tarihten itibaren veya seçili yüz gruplarıyla filtrelenebilir.
2. **Sanal Görünüm (Virtual View) vs. Otomatik Kaydetme (Auto-Save):**
   - *Sanal Görünüm:* Eşin fotoğrafları yalnızca "Paylaşım / Eşin Fotoğrafları" sekmesinde görünür; ana kütüphaneye, aramaya veya albüm organizasyonuna dahil değildir ve kota harcamaz.
   - *Auto-Save (Kütüphaneye Kaydetme):* Eşin fotoğrafları alıcının kendi kütüphanesine (`Photos` akışına) kopyalanır/bağlanır. Bu öğeler **eş paylaşımı sürdüğü sürece alıcının depolama kotasından düşmez**; ancak eş paylaşımı sonlandırır veya fotoğrafı silerse kaydedilmiş kopya alıcıda kalmaya devam eder ve anında alıcının kotasına yazılır.
   - **Kritik Sahiplik (`is_owned`) ve Ayrışma (Fork) Kuralı:** Eşin kaydettiğiniz fotoğraflarında orijinal sahip eşiniz olarak kalır (`is_owned = false`, `getItemInfoExt` üzerinde `owner.name` farklıdır). Orijinal sahibin sonradan yaptığı düzenlemeler, silmeler veya Kilitli Klasöre taşıma işlemleri, sizin zaten kaydettiğiniz kopyalara **yansımaz** (ayrışmış kopya / forked copy). Ayrıca **arşivlenmiş (archived)** ve Kilitli Klasördeki fotoğraflar Partner Sharing ile aktarılmaz; eşin albüm yapısı da aktarılmaz.

#### B. Paylaşımlı Albümler (Shared Albums) ve `batchexecute` RPC Semantiği
Resmi Google Photos Library API (`ShareInfo` protobuf: `is_owned`, `is_joined`, `is_joinable`, `share_token`) ve web `batchexecute` protokolü (`Google-Photos-Toolkit` / `src/safety.py`) şu kısıtları dayatır:
- **Albüm-Kapsamlı Anahtar vs. Kütüphane Anahtarı:** Kütüphanedeki bir fotoğrafın `media_key` ve içerik tabanlı `dedup_key` kimliği vardır. Ancak bir fotoğraf paylaşımlı albüme eklendiğinde albüm içinde ayrı bir `album_item_media_key` alır; paylaşımlı albümden çıkarma (`LjmOue`) veya paylaşımlı albüme ekleme (`laUYf`) RPC'leri standart sahip olunan albüm RPC'lerinden (`E1Cajb`, `OXvT9d`, `ycV3Nd`) farklıdır.
- **Çoklu Katkıcı (Multi-Contributor) Çakışma ve Tekilleştirme Riskleri:**
  - *Görünürlük ve Bildirim Yan Etkisi:* Paylaşımlı bir albüme (`is_shared = 1`) toplu fotoğraf eklemek (`laUYf`), albümdeki **tüm katılımcılara anlık bildirim** gönderir ve yanlış pozitif bir fotoğrafın üçüncü kişilere sızmasına (privacy leak) yol açar!
  - *Katkıcı Ayrılması (Leave Album):* Google Fotoğraflar kurallarına göre bir katılımcı paylaşımlı albümden ayrıldığında, o katılımcının eklediği tüm fotoğraflar, yorumlar ve beğeniler albümden otomatik silinir.
  - *Çift Kopya (Duplicate) Çakışması:* İki eş aynı tatil fotoğrafını (ör. WhatsApp'tan paylaşılan veya Partner Sharing ile kaydedilmiş) aynı paylaşımlı albüme eklediğinde, farklı yükleyicilerden gelen öğeler farklı `media_key` (ve yeniden sıkıştırma varsa farklı `dedup_key`) taşıyabilir; algısal özet (pHash) + zaman damgası eşleştirmesi olmadan görsel kopya oluşur.

### 3.2. Mevcut Kod Tabanımızla Bağlantı

- `src/safety.py` içinde `SHARED_WRITE_RPC_IDS = frozenset({"laUYf"})` ayrı bir güvenlik kapısı arkasındadır ve `src/config.py` içinde `AlbumsConfig.allow_shared_album_writes: bool = False` varsayılan olarak kapalıdır. `LjmOue` (paylaşımlı albümden silme) ise `FORBIDDEN_RPC_IDS` içinde kalıcı olarak yasaklıdır.
- `src/auth_and_scraper.py` (satır 743–745) tarama sırasında `if not item.is_owned: skipped_non_owned += 1; continue` diyerek **sahip olunmayan tüm Partner Sharing öğelerini tamamen atlamaktadır**. Bu, kazara yazma/sahiplik hatalarını önleyen güvenli bir başlangıçtır; ancak eşiyle birlikte ortak yaşam arşivi kuran (Partner Sharing Auto-Save kullanan) kullanıcıların kaydettiği eş fotoğrafları hiç organize edilememekte veya albüm kapsamı dışında kalmaktadır.
- `src/db_schema.py` içinde `photos.is_owned` ve `albums.is_shared` sütunları mevcuttur; ancak `photos` tablosunda **katkıcı/sahip kimliği (`owner_alias` / `contributor_id`)**, `shared_origin` (`owned | partner_saved | shared_album_saved`) ve `albums` tablosunda `is_album_owned` (paylaşımlı albümün sahibi biz miyiz yoksa sadece katılımcı mıyız?) alanları henüz ayrıştırılmamıştır.

### 3.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Partner Sharing Kaydedilmiş Öğeleri İçin Politika Seçeneği (`ScanConfig.partner_shared_policy`):**
  - `src/config.py` → `ScanConfig` altına `partner_shared_policy: Literal["skip", "organize_into_owned_only"] = "skip"` ekleyin.
  - `"organize_into_owned_only"` seçildiğinde, `is_owned = 0` olan ancak kullanıcının kütüphanesine kaydedilmiş (Auto-Save) öğeler taranabilsin, **yalnızca kullanıcının kendi sahip olduğu (`is_shared = 0`) albümlere** önerilebilsin ve hiçbir koşulda paylaşımlı albümlere (`laUYf`) yazılmasın.
- **[P1] Paylaşımlı Albüm Yazma Koruyucusu ve Çift-Katkıcı Tekilleştirme:**
  - `albums` tablosuna `is_album_owned INTEGER NOT NULL DEFAULT 1` ve `contributor_count INTEGER DEFAULT 1` alanları ekleyin. `allow_shared_album_writes = True` olsa bile, yalnızca `is_album_owned = 1` olan veya `allowlist_existing_albums` içinde açıkça onaylanan paylaşımlı albümlere `laUYf` izni verin; `plan_preview.html` üzerinde paylaşımlı albüm eklemelerini belirgin bir **"Dış Paylaşım Uyarısı (Diğer katılımcılar görecektir)"** rozetiyle işaretleyin.
  - Paylaşımlı albüm hedeflemesinde, yalnız `dedup_key` değil, mevcut albüm öğeleriyle **pHash (Hamming ≤ 4) + `taken_at_ms` (±5 sn)** çapraz kontrolü yaparak başka bir katkıcının zaten eklediği aynı karenin ikinci kez eklenmesini engelleyin.
- **[P2] Kaynak/Katkıcı Atıfı ve Kota Riski Denetimi:** `album_auditor.py` raporuna "Eş Paylaşımından Kaydedilen Öğeler" özet kartı ekleyin: `is_owned = 0` öğelerin sayısını, toplam tahmini boyutunu ve eş paylaşımı kapatılırsa oluşacak depolama kotası etkisini kullanıcıya şeffaf biçimde raporlayın.

---

## 4. Fotoğraf Akışlarından Kişisel Yaşam Evreleri ve Persona Çıkarımı Modellemesi

### 4.1. Literatür ve Teknik Bulgular

Kişisel fotoğraf arşivleri tekil anların toplamı değil, yıllara yayılan nedensel bir **yaşam anlatısı (longitudinal personal narrative)** taşır. Güncel akademik literatür, uzun dönemli görsel arşivlerden kullanıcı modelleme ve yaşam geçişi tespitini üç ana eksende ele alır:

#### A. Uzun Dönemli Çok-Kipli Bellek ve Persona Çıkarımı: *ReaLMem* ve *ChronoProfiler*
- **ReaLMem (arXiv:2609.19167, "To Memories and Beyond: From Remembering to Knowing You across Long-Term Multimodal Personal Archives"):** Sentetik ve yalnızca metin tabanlı bellek kıyaslamalarının ötesine geçerek, 6 yılı aşan gerçek kişisel görsel arşivlerden (2.508 çok-kipli oturum, gerçek uzay-zamansal metadata ve veri sahibinin birinci-tekil öznel etiketleriyle 1.629 QA çifti) oluşturulan ilk uzun dönemli çok-kipli bellek kıyaslamasıdır.
- **Üç Kademeli Bilişsel Hiyerarşi (Bloom Esintili):**
  1. *Factual Memory Recall (Olgusal Bellek Hatırlama):* "Geçen yaz hangi şehirdeydim?" — Mevcut RAG/arama sistemlerinin nispeten çözdüğü katman.
  2. *Persona Inference (Persona Çıkarımı):* Uzun dönemli görsel alışkanlıklardan kalıcı ilgi alanları, sosyal roller, yaşam tarzı ve değerlerin çıkarılması.
  3. *Predictive Personalization (Öngörücü Kişiselleştirme):* Çelişen veya evrilen tercihler arasından kullanıcının güncel kararlarını öngörme (en büyük darboğaz).
- **ChronoProfiler ve "Tercih Düzleştirme" (Preference-Flattening) Sorunu:** Standart vektör belleği veya LLM özetleri, 5 yıl önceki geçici bir hevesle son 2 yıldır süregelen kalıcı bir tutkuyu aynı ağırlıkta görerek profili düzleştirir. *ChronoProfiler*, bellek pekiştirme (memory consolidation) ilkesiyle her kullanıcı niteliğine (attribute) bir **zamansal kararlılık skoru (temporal stability score)** hesaplar ve bunu belirginlik önceliği (salience prior) olarak kullanır. Deneyler, kompakt ve zamansal ağırlıklı bir yerel profilin, tüm ham geçmişi bağlama (full context) vermeye rakip doğruluk sağladığını gösterir.

#### B. Yaşam Günlüğü (Lifelogging) ve Gizlilik-Tasarımlı (Privacy-by-Design) Analitik
- **NTCIR-Lifelog (NTCIR-12 → NTCIR-19, Gurrin et al., 2016–2026) ve LSC (Lifelog Search Challenge):** Çok-kipli yaşam günlüklerinde (giyilebilir kamera + akıllı telefon + konum + biyometri) semantik erişim, etkinlik tanıma ve içgörü analitiğini (LIT — Lifelog Insight Tasks) standartlaştırmıştır. *NTCIR* ve *Know Yourself: Physical and Psychological Self-Awareness With Lifelog* (PMC8521907) çalışmalarının ortak vurgusu şudur: GPS ve kişisel fotoğrafları içeren uzunlamasına kullanıcı modellemesinde **veriyi algoritmaya değil, hafif modelleri yerel cihaza götürmek** (local terminal execution / evaluation-as-a-service) mahremiyeti temelden korumanın tek yoludur.
- **Kişisel Yaşam Olayları (Major vs. Daily Life Events):** *Ten Questions in Lifelog Mining and Information Recall* (arXiv:2005.01535) ve *ConvLogMiner* (IJCAI 2021), yaşam olaylarını nadir ama yapısal kırılma yaratan **büyük yaşam geçişleri** (mezuniyet, taşınma, evlilik, yeni evcil hayvan, ebeveynlik, yeni iş/hobi) ile gündelik tekrarlayan etkinlikler olarak ikiye ayırır.

#### C. Yaşam Geçişlerinin (Life Transitions) Tamamen Yerel İstatistiksel Tespiti
Büyük yaşam geçişleri, fotoğraf akışındaki **çok-değişkenli zaman serilerinde rejim değişikliği (changepoint)** olarak ortaya çıkar ve bulut LLM'e gerek kalmadan yerel SQLite + istatistiksel yöntemlerle tespit edilebilir:
- **BOCPD (Bayesian Online Changepoint Detection — Adams & MacKay, 2007, arXiv:0710.3742):** Akışa yeni fotoğraflar eklendikçe mevcut "yaşam rejiminin" süresini (*run length* $r_t$) özyinelemeli olarak günceller ve her yeni dönem için olasılıksal bir kırılma skoru üretir (ör. yeni bir şehre taşınma veya yeni bir hobinin başlaması).
- **PELT (Pruned Exact Linear Time — Killick et al., JASA 2012):** Tüm arşiv elimizde olduğunda (retrospektif analiz), BIC cezası ($\beta \propto \log n$) ile doğrusal zamanda $O(n)$ kesin yaşam dönemi sınırlarını çıkarır.
- **Sinyal Eşleştirme Tablosu (Yerel Metadata + Taksonomi Üzerinden):**
  - *Taşınma (Relocation):* `geo_city` / `home_base` baskın kümesinde PELT/BOCPD ile ≥ 60 gün kalıcı kayma.
  - *Mezuniyet / İş Değişikliği:* `primary_domain == 'campus_work'` ve `social_context == 'ceremony_crowd'` / kep-cübbe etiketlerinde ani sıçrama, ardından kampüs GPS sıklığının sıfırlanması.
  - *Yeni Evcil Hayvan (New Pet):* `social_context == 'pet'` veya `people_clusters.is_pet == 1` kümesinin ilk görünüm tarihi + aylık frekansında kalıcı artış.
  - *Ebeveynlik (Parenthood):* Yeni bir `people_clusters` yüz kümesinin `home_base` içinde çok yüksek sıklıkla ortaya çıkması ve `social_context == 'family_gathering'` oranının sıçraması.
  - *Yeni Hobi (New Hobby):* `primary_domain == 'hobby_tech'` veya belirli bir `activity_label` kümesinin ChronoProfiler zamansal kararlılık skorunun eşiği aşması.

### 4.2. Mevcut Kod Tabanımızla Bağlantı

Kod tabanımız, tamamen yerel bir yaşam evresi ve persona çıkarım motoru kurmak için gereken zengin yapısal sinyallerin neredeyse tamamını halihazırda SQLite (`data/organizer.db`) içinde topluyor:
- `src/db_schema.py` → `photos` tablosu: `taken_at_ms`, `geo_lat/lon`, `geo_city`, `geo_country_code`, `distance_from_home_km`, `mobility_state` (`home_base`, `domestic_trip`, `international_trip`).
- `src/db_schema.py` → `vision_analyses` tablosu: `primary_domain` (13 nesnel alan: `campus_work`, `pet_wildlife`, `hobby_tech`, `celebration`, `social_family`, `travel` vb.), `social_context` (`pet`, `family_gathering`, `ceremony_crowd`, `couple`, `friends_group` vb.), `activity_label` ve `tags_json`.
- `src/db_schema.py` → `people_clusters` ve `photo_people`: Anonimleştirilmiş `alias_code` ve `is_pet` bayraklarıyla kişi/evcil hayvan grafiği.
- `src/safety.py`: Tarih/yıl tabanlı albüm isimlerini kesin olarak yasaklar (`validate_thematic_album_title`). Bu ilke çok önemlidir: **Yaşam evresi çıkarımı asla "2024 Mezuniyet" gibi tarihli albüm üretmek için değil**, yerel kişisel içgörü, `ChronoProfiler` tarzı zamansal ağırlıklı albüm/tema önceliklendirmesi ve güncel hobilerin/rollerin eski geçici etiketlerden ayrıştırılması için kullanılmalıdır.

### 4.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Tam Yerel `ChronoProfiler` Tema Kararlılık Skoru (`src/life_profiler.py`):**
  - Buluta tek bir bayt veri göndermeden, yalnızca yerel SQLite (`photos` + `vision_analyses` + `photo_people`) üzerinde çalışan bir modül ekleyin.
  - Her `primary_domain`, `activity_label` ve `people_clusters.alias_code` için aylık sıklık zaman serisi çıkarın; *ReaLMem / ChronoProfiler* yaklaşımıyla **zamansal kararlılık (temporal stability)** ve **güncellik (recency decay)** skoru hesaplayın.
  - Bu skoru `src/cluster_planner.py` içinde sınır-vaka albüm eşleştirmelerinde (örneğin kullanıcının aktif hobileri vs. tek seferlik eski etkinlikler) yumuşak öncelik (salience prior) olarak kullanın; `safety.py` tarih-yasak kuralını kesinlikle koruyun.
- **[P1] PELT / BOCPD ile Yerel Yaşam Geçişi (Life Transition) Dedektörü:**
  - `geo_city` (ev üssü kayması → taşınma), `is_pet` yüz kümeleri (yeni evcil hayvan), `campus_work` yoğunluğu (öğrencilik → mezuniyet/iş geçişi) ve `hobby_tech` / `activity_label` serileri üzerinde yerel PELT (BIC cezalı) veya BOCPD kırılma noktası tespiti çalıştırın.
  - Bu geçişleri `scan_state` veya yeni bir yerel `life_profile_snapshots` tablosunda saklayın (asla bulut promptlarına ham kişi adları veya hassas çıkarımlar olarak enjekte etmeyin; `PrivacyConfig.send_person_names_to_llm = False` ilkesini genişleterek `send_life_profile_to_llm = False` kuralını zorunlu kılın).
- **[P2] Yerel "Yaşam Evreleri ve Kişisel Arşiv İçgörüleri" Raporu (Salt-Yerel HTML):**
  - `plan_preview.html` veya ayrı bir `life_insights.html` yerel raporu içinde, tamamen tarayıcıda/yerel makinede üretilen zaman eksenli (ancak albüm adlarına tarih bulaştırmayan) görsel özetler sunun: aktif ilgi alanları, ev üssü geçmişi, sosyal çevre/evcil hayvan dönemleri ve tematik albüm olgunluk önerileri.

---

## Kaynaklar ve Referanslar

| # | Başlık / Kurum | Konu Alanı | URL |
| :--- | :--- | :--- | :--- |
| 1 | **AWQ: Activation-aware Weight Quantization for LLM Compression and Acceleration** (Lin et al., MLSys 2024 Best Paper) | Model Kuantizasyonu (W4A16, VLM) | https://arxiv.org/abs/2306.00978 |
| 2 | **ONNX Runtime Execution Providers Official Documentation** (Microsoft) | ONNX EP (DirectML, OpenVINO, CoreML, QNN/NPU) | https://onnxruntime.ai/docs/execution-providers |
| 3 | **ONNX Runtime vs OpenVINO: Intel Ecosystem Inference** (Inference Systems) | Intel NPU / NNCF INT4 / OpenVINO EP | https://inferensys.com/differences/small-language-models-slms-vs-foundation-models/on-device-inference-runtimes/onnx-runtime-vs-openvino-runtime-intel-ecosystem-inference |
| 4 | **Quantization Explained: Q4_K_M vs AWQ vs FP16 for Local LLMs** (SitePoint) | GGUF / K-Quants / `llama.cpp` / Ollama | https://www.sitepoint.com/quantization-q4km-vs-awq-fp16-local-llms |
| 5 | **Best Vision Models to Run Locally, Every GPU Tier** (InsiderLLM) | Yerel VLM (Gemma 3, Qwen2.5-VL, SmolVLM2) | https://insiderllm.com/guides/vision-models-locally |
| 6 | **Multimodal LLM VRAM: Gemma 3 vs Llama 3.2 vs Qwen2.5-VL** (HighVRAM Hardware Watch) | `mmproj` Boyutu ve Çok-Kipli VRAM Hesabı | https://highvramhardwarewatch.com/multimodal-llm-vram-requirements |
| 7 | **UnsafeBench: Benchmarking Image Safety Classifiers on Real-World and AI-Generated Images** (Qu et al., CCS 2025) | NudeNet, Q16, CLIP Güvenlik Probları ve Gürbüzlük | https://arxiv.org/html/2405.03486 |
| 8 | **Safe-CLIP: Removing NSFW Concepts from Vision-and-Language Models** (Poppi et al.) | CLIP Uzayında NSFW ve Güvenlik Değerlendirmesi | https://arxiv.org/html/2311.16254v2 |
| 9 | **PaddleOCR vs RapidOCR, Tesseract, EasyOCR** (PaddleOCR Docs) | Yerel ONNX OCR (RapidOCR / PaddleOCR) | https://paddleocr.dev/compare |
| 10 | **Microsoft Presidio — Data Protection and De-identification SDK** | Yerel PII & Görsel Metin Maskeleme/Tespiti | https://presidio.dataprivacystack.org |
| 11 | **OCR for Passports, ID Cards and Licenses: ICAO Doc 9303 Formats** (DocsAPI) | Pasaport/Kimlik MRZ (TD1/TD2/TD3) ve 7-3-1 Mod-10 | https://docsapi.co/resources/blogs/ocr-for-passports-id-cards-and-drivers-licenses |
| 12 | **Set up partner sharing — Google Photos Help** (Google Official Support) | Partner Sharing, Auto-Save, Kota ve Kopya Semantiği | https://support.google.com/photos/answer/7378858?hl=en |
| 13 | **Share photos & videos — Google Photos Help** (Google Official Support) | Paylaşımlı Albüm Katkıcı, Sahiplik ve Ayrılma Kuralları | https://support.google.com/photos/answer/6131416?hl=en |
| 14 | **Google Photos Library API — `ShareInfo` Protobuf Reference** (Google) | `is_owned`, `is_joined`, `share_token` Veri Modeli | https://google.github.io/php-photoslibrary/v1.7.0/classes/Google-Photos-Types-ShareInfo.html |
| 15 | **Google Photos Toolkit (GPTK) — `batchexecute` RPC & `isOwned` / `dedupKey`** (xob0t) | Web `batchexecute` Sahiplik ve Albüm RPC Analizi | https://github.com/xob0t/Google-Photos-Toolkit |
| 16 | **To Memories and Beyond: From Remembering to Knowing You across Long-Term Multimodal Personal Archives (ReaLMem & ChronoProfiler)** | Uzun Dönemli Çok-Kipli Bellek ve Persona Çıkarımı | https://arxiv.org/pdf/2609.19167 |
| 17 | **NTCIR Lifelog: The First Test Collection for Lifelog Research** (Gurrin et al., NTCIR) | Lifelogging Kıyaslaması ve Privacy-by-Design | https://doras.dcu.ie/21658/1/p705-gurrin.pdf |
| 18 | **Know Yourself: Physical and Psychological Self-Awareness With Lifelog** (PMC8521907) | Yerel Terminalde Gizlilik-Korumalı Lifelog Analizi | https://pmc.ncbi.nlm.nih.gov/articles/PMC8521907 |
| 19 | **Ten Questions in Lifelog Mining and Information Recall** (arXiv:2005.01535) | Büyük ve Gündelik Yaşam Olayları Taksonomisi | https://arxiv.org/pdf/2005.01535 |
| 20 | **Bayesian Online Changepoint Detection (BOCPD)** (Adams & MacKay, 2007) | Çevrimiçi Yaşam Rejimi Kırılma Tespiti | https://www.alphaxiv.org/abs/0710.3742 |
| 21 | **Optimal Detection of Changepoints With a Linear Computational Cost (PELT)** (Killick et al., JASA 2012) | Retrospektif Doğrusal-Zamanlı Yaşam Evresi Bölümleme | https://marisstella.app/changepoint-detector |
