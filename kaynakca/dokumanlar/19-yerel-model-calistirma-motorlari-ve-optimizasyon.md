# 19 — Yerel Model Çalıştırma Motorları (Inference Runtimes) ve Bellek/Hız Optimizasyonu

**Amaç:** Google Photos AI Organizer projesinde bulut API'lerine (`Gemini`) alternatif veya tamamlayıcı olarak yerel VLM (Vision-Language Model) ve yerel metin/görüntü gömme (embedding) modellerini tüketici donanımlarında (8–24 GB VRAM'li GPU'lar, Apple Silicon birleşik bellek, entegre GPU/iGPU ve CPU-only sistemler) en düşük bellek ayak izi ve en yüksek doğruluk/hız dengesiyle çalıştırmak için çıkarım motorlarını, kuantizasyon stratejilerini, donanım arka uçlarını ve bellek optimizasyon tekniklerini teknik ölçütlerle ortaya koymak.

---

## 1. Tüketici Donanımları İçin Yerel Çıkarım Motorları Karşılaştırması

Yerel LLM/VLM çalıştırma ekosisteminde tek bir "en iyi" motor yoktur; seçim **tek akışlı gecikme (single-stream latency)**, **eşzamanlı toplu işleme (continuous batching)**, **kurulum sürtünmesi** ve **donanım ekosistemi** arasındaki dengeye göre yapılır.

### 1.1. Genel Özellik ve API Uyumluluk Matrisi

| Motor | En Uygun Kullanım Senaryosu | VLM (Görsel) Desteği | OpenAI Uyumlu REST API | Platform Desteği | Bellek Ek Yükü & Varsayılanlar |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Ollama** | En düşük kurulum sürtünmesi, masaüstü/CLI | Evet (LLaVA, Qwen2.5-VL, Gemma 3/4, Llama 3.2V, MiniCPM-V) | Evet (`/v1/chat/completions`, `/v1/embeddings`, `/v1/responses`), bazı alanlar eksik (`logprobs`, `logit_bias`) | Windows, macOS, Linux | Varsayılan `num_ctx`: <24 GB VRAM'de 4K, 24–48 GB'da 32K. VLM'lerde `mmproj`'u metin isteklerinde bile GPU'da tutabilir. |
| **llama.cpp (`llama-server`)** | Maksimum kontrol, ham GGUF hızı, gömülü/otomasyon | Evet (`libmtmd` + ayrı `mmproj` GGUF; Gemma 3/4, Qwen2.5-VL, Pixtral, InternVL, SmolVLM) | Evet (`/v1/chat/completions`, `/v1/responses`, `/v1/embeddings`, `/v1/rerank`) | Windows, macOS, Linux | Çok düşük (~8 MB ikili dosya). Varsayılan `-c 0` (modelin tam bağlamı) + `--fit`; `mmproj` yalnızca açıkça verilirse yüklenir. |
| **LM Studio** | Görsel arayüz (GUI) odaklı yerel kullanım ve donanım tarayıcı | Evet (`capabilities.vision` bayrağı, `/v1/chat/completions` + `/api/v1/*`) | Evet + Anthropic `/v1/messages` | Windows, macOS, Linux | GPU offload (0–1 / `max`), `--estimate-only` bellek tahmini ve otomatik TTL boşaltma desteği. |
| **vLLM** | Yüksek eşzamanlılık (batch/serving), sunucu ortamı | Evet (geniş model tablosu: Qwen-VL, Pixtral, Gemma, Phi-4, InternVL) | Evet (`user` parametresi yok sayılır, `image_url.detail` desteklenmez) | Linux (Windows'ta WSL; macOS'ta Docker `vllm-metal`) | `gpu_memory_utilization=0.9` ile boş VRAM'i KV-cache için önceden ayırır; tek kullanıcıda gereksiz bellek tutar. |
| **SGLang** | Paylaşımlı ön ek (prefix-heavy) ve yüksek verimli servis | Evet (video kare örnekleme dahil; Qwen-VL, Gemma 3, MiniCPM-V, Phi-4) | Evet (`/v1/chat/completions`, Anthropic `/v1/messages`, port 30000) | Linux (CUDA); macOS (`SGLANG_USE_MLX=1`) | `--mem-fraction-static` ve `--chunked-prefill-size` ile OOM kontrolü. |
| **MLX / `mlx-vlm`** | Apple Silicon (M1–M4) birleşik bellekte maksimum hız | Evet (`mlx-vlm`: CLI, Gradio, FastAPI sunucu) | Temel düzeyde (`mlx_lm.server` üretim için önerilmez; `mlx-vlm` FastAPI `/chat/completion`, `/unload`) | macOS (Apple Silicon) | 3B–8B 4-bit VLM'ler için 4–10 GB tepe birleşik bellek; içerik tabanlı prefix önbellekleme. |
| **ONNX Runtime GenAI** | Çapraz platform uç cihazlar, Windows DirectML ve Qualcomm NPU | Sınırlı (Phi-3/3.5/4 Vision, Qwen2.5-VL, Gemma-3 Vision) | Resmi sunucu yok (topluluk `GenAI.Server` prototip düzeyinde) | Windows, macOS, Linux, Android, iOS | Hafif C++/Python paketi; `Execution Provider` (EP) başına ayrı paket. |
| **Intel OpenVINO (GenAI / OVMS)** | Intel CPU, Intel Arc iGPU/dGPU ve Intel NPU | Evet (`VLMPipeline`: Qwen2.5-VL, Qwen3-VL, Gemma3/4, Phi3V/4MM, InternVL) | OpenVINO Model Server (OVMS) üzerinden (LLM grafikleri odaklı, bazı OpenAI parametreleri eksik) | Intel donanımları (Windows/Linux) | Runtime <50 MB; NNCF INT4/INT8 ile NPU üzerinde watt-altı (sub-watt) çalışma imkânı. |

### 1.2. Tüketici GPU ve Apple Silicon Performans Özeti

Farklı donanımlarda yayınlanan referans ölçümler, motorlar arasındaki gerçek hız farklarını ortaya koymaktadır (not: modeller, kuantizasyon seviyeleri ve bağlam uzunlukları testten teste değiştiği için değerler yön göstericidir):

| Motor | Model / Konfigürasyon | Donanım | Ölçülen Üretim Hızı (Throughput) | Notlar |
| :--- | :--- | :--- | :--- | :--- |
| **llama.cpp** | Llama 3.1 8B `Q4_K_M` | NVIDIA RTX 4090 (24 GB) | ~135 tok/s | Tek akış (single-stream) |
| **LM Studio** | Llama 3.1 8B `Q4_K_M` | NVIDIA RTX 4090 (24 GB) | ~128 tok/s | Tek akış |
| **Ollama** | Llama 3.1 8B `Q4_K_M` | NVIDIA RTX 4090 (24 GB) | ~125 tok/s | Tek akış (~%3–8 fark) |
| **vLLM / SGLang** | 8B `FP16` | NVIDIA RTX 4090 (24 GB) | 58.6–60.2 tok/s (@1), 1,061–1,078 tok/s (@32) | TTFT 28–90 ms; tek istekte bellek bant genişliği sınırı |
| **vLLM** | Qwen2.5-VL-7B | NVIDIA RTX 4090 (24 GB) | 3,255 çıktı tok/s (toplam) | Çevrimiçi eşzamanlı servis |
| **llama.cpp / LM Studio / Ollama** | Qwen2.5-Coder-7B | NVIDIA RTX 5060 Ti | 77.0 / 76.8 / 69.1 tok/s | Tek akış |
| **OpenVINO vs llama.cpp SYCL** | 7B `INT4` | Intel Arc A770 (16 GB) | ~63 tok/s (OpenVINO) vs ~26 tok/s (SYCL) | Intel GPU'da OpenVINO belirgin biçimde önde |
| **OpenVINO GenAI** | Qwen2.5 7B `INT4` | Intel Arc B580 | ~89 tok/s | Topluluk ölçümü |
| **ONNX Runtime GenAI** | Phi-3 Mini | DirectML (Windows GPU, @1) | 266.65 tok/s (256 çıktı) / 217.5 tok/s (2,048 çıktı) | Küçük modellerde yüksek verim |
| **MLX (`mlx-vlm`)** | Qwen3-VL-4B / LLaVA 1.6-7B 4-bit | Apple M4 Max / M3 Max | 143 tok/s (M4 Max) / ~35 tok/s (M3 Max, ~8 GB) | Tekrarlanan görsellerde prefix cache ile 28x hızlanma |
| **Ollama MLX vs llama.cpp** | Qwen3.5-35B-A3B | Apple Silicon (>32 GB) | 112 tok/s (`NVFP4` MLX) vs 58 tok/s (`Q4_K_M` llama.cpp) | Prefill: 1,810 vs 1,154 tok/s |

**Önemli Gözlem:** Tek kullanıcılı bir masaüstü uygulamasında (Google Photos AI Organizer gibi toplu fotoğraf işleme ardışık düzeni), Ollama veya LM Studio'nun ayarlı `llama.cpp`'ye kıyasla tek akışlı hız kaybı yalnızca **%3–8** bandındadır; buna karşılık `Ollama` GPU katman dağıtımını (`--n-gpu-layers`) otomatik yönettiği için yanlış yapılandırılmış bir `llama.cpp` derlemesinden %30'a kadar daha hızlı çalışabilir. Öte yandan, **aynı donanımda VLM + Embedding geçişi** veya **kesin VRAM bütçesi kontrolü** gerektiğinde `llama-server` doğrudan bayrak kontrolü (`-ngl`, `-c`, `--mmproj`, `-fa`) ile üstünlük sağlar.

---

## 2. Çok Modlu (Multimodal) VLM'ler İçin Ağırlık ve KV-Cache Kuantizasyon Ödünleşimleri

### 2.1. Ağırlık Kuantizasyon Formatları Karşılaştırması

| Format | Konteyner / Motor | Parametre Başına Bit (bpw) | 8B Model VRAM İhtiyacı | Kalite Kaybı ($\Delta\text{PPL}$ / Görev) | CPU / Hibrit Offload | Ne Zaman Seçilmeli? |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FP16 / BF16** | `.safetensors` | 16.0 | ~16.0 GB | Referans (0.00) | Hayır (çok yavaş) | Referans veya bol VRAM |
| **FP8 (E4M3)** | `.safetensors` (vLLM/SGLang) | 8.0 | ~8.5 GB | ~+0.02 (ihmal edilebilir) | Hayır | Ada/Hopper (RTX 40/50 serisi) çoklu kullanıcı servisi |
| **GGUF `Q8_0`** | GGUF (`llama.cpp`/Ollama) | ~8.5 | ~8.5 GB | +0.003 – +0.02 (kayıpsıza yakın) | Evet | 16+ GB VRAM'de maksimum doğruluk |
| **GGUF `Q6_K`** | GGUF (`llama.cpp`/Ollama) | ~6.6 | ~6.6 GB | ~+0.02 | Evet | 12 GB VRAM'de 7B–8B modeller |
| **GGUF `Q5_K_M`** | GGUF (`llama.cpp`/Ollama) | ~5.7 | ~5.8 GB | +0.04 – +0.07 (~%0.5 kayıp) | Evet | Üretim VLM dengesi için önerilen seviye |
| **GGUF `Q4_K_M`** | GGUF (`llama.cpp`/Ollama) | ~4.8 | ~4.8 GB | +0.10 – +0.18 (~%1.5 kayıp) | Evet | **8 GB VRAM varsayılan tatlı nokta** |
| **GGUF `IQ4_XS`** | GGUF (`llama.cpp`, imatrix) | ~4.25 | ~4.3 GB | ~+0.11 | Evet | Sınırda sığan modeller için |
| **AWQ 4-bit** | `.safetensors` (vLLM/SGLang) | ~4.2 | ~5.45 GB (vLLM) | +0.03 – +0.12 (~%1.3 kayıp) | Hayır (yalnızca CUDA) | vLLM/SGLang üzerinde yüksek batch hızı |
| **EXL2 (4.25 bpw)** | EXL2 (ExLlamaV2) | 4.25 (kesirli) | ~5.12 GB | +0.04 | Hayır (yalnızca NVIDIA) | NVIDIA tek akışta en yüksek tok/s (~142.5 tok/s @4090) |
| **GGUF `Q3_K_M` / `Q2_K`** | GGUF | 3.5 / 2.6 | ~3.9 / ~2.8 GB | +0.40 – +1.50 (%5–14 kayıp) | Evet | **Önerilmez:** Halüsinasyon ve JSON şema bozulması artar |

**Temel İlke:** Sınırlı VRAM'de **daha büyük bir modeli `Q4_K_M` ile çalıştırmak**, daha küçük bir modeli `Q8_0` ile çalıştırmaktan neredeyse her zaman daha yüksek anlamsal doğruluk verir. Örneğin RTX 4060 (8 GB) üzerinde Llama 3.1 8B `Q4_K_M` (4.8 GB) **48.6 tok/s** ve `Q5_K_M` (5.8 GB) **41.2 tok/s** hız verirken, `Q8_0` (8.5 GB) VRAM'den taşarak (CPU spill) **5.1 tok/s** hızına düşer.

### 2.2. Kritik Kural: Vision Projector (`mmproj`) Hassasiyeti

Çok modlu VLM'lerde (Qwen2.5-VL, Qwen3-VL, Gemma 3/4, LLaVA) model iki parçadan oluşur: **Dil Dekoderi (LLM)** ve **Görsel Kodlayıcı + Projektör (`mmproj`)**. `llama.cpp/tools/quantize/README.md` ve `ias-vlm-quantization-edge` (Jetson Orin Nano 8 GB üzerinde 71.000 çıkarım çağrısıyla yürütülen sistematik çalışma) şu kritik gerçeği kanıtlamaktadır:

1. **`mmproj` boyutu zaten küçüktür, ancak görsel kalitenin belirleyicisidir:** Görsel yamaları (image patches) dil uzayına eşleyen projektördeki kuantizasyon hatası doğrudan tüm görsel akıl yürütmeye yayılır.
2. **Ampirik Benchmark (`Cosmos-Reason2-2B` / Qwen3-VL mimarisi, dil dekoderi `Q8_0` sabit):**

| `mmproj` Hassasiyeti | Dosya Boyutu | BLINK Depth | BLINK Spatial | CV-Bench | TextVQA (OCR) | ScienceQA | Özet Yorum |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`F16` (Referans)** | 782 MB | 70.16 | 73.43 | 79.09 | 76.41 | 82.94 | Referans doğruluk |
| **`Q8_0`** | 421 MB (-353 MB RAM) | 70.16 | 74.13 | 78.93 | 76.32 | 82.50 | **En iyi denge:** <0.5 puan kayıp, sıfır gecikme cezası |
| **`Q5_K_M`** | 295 MB (-59 MB ek) | 72.58 | 73.43 | 79.25 | 76.48 | 82.35 | TextVQA'da %4 daha yavaş |
| **`Q4_0`** | 229 MB (-120 MB ek) | 67.74 | 72.03 | 77.10 | 75.72 | 81.85 | **0.7 – 2.0 puan keskin düşüş** |
| **`Q3_K_M`** | 202 MB | 69.35 | 71.33 | 77.94 | **73.76** (-2.65) | 82.20 | OCR/küçük metin okuma ciddi bozulur |

* **Sonuç:** Dil modeli `Q4_K_M` veya `Q5_K_M` olsa bile **`mmproj` dosyası mutlaka `BF16`, `F16` veya en düşük `Q8_0` tutulmalıdır.** `Q4_0` ve altı `mmproj` kuantizasyonu yalnızca ~120–190 MB tasarruf karşılığında fotoğraf içi metin okuma (tabelalar, biletler, ekran görüntüleri) ve ince mekânsal ayrıntılarda belirgin bozulmaya yol açar. Ayrıca Ollama bazı VLM'lerde `mmproj`'u metin isteklerinde bile VRAM'de tutabildiği için (örn. Gemma 4'te ~1.2 GB) paralel bütçeleme buna göre yapılmalıdır.

### 2.3. KV-Cache Kuantizasyonu (`f16` vs `q8_0` vs `q4_0`)

Bağlam penceresi büyüdükçe (özellikle 3x3 kontak baskı / contact sheet görselleri çok sayıda görsel token ürettiği için) KV-cache VRAM tüketimi hızla artar. Örneğin 8B bir model (36 katman, 8 KV başlığı, 128 head_dim) `f16` KV-cache ile token başına **147,456 bayt** (~144 KB), yani 32K bağlamda **4.83 GB** ek VRAM harcar.

* **`q8_0` KV-Cache:** Bellek tüketimini **~%50 azaltır** (32K'da ~2.4 GB), çoğu kıyaslamada **<%1 kalite farkı** (pratikte hissedilmez) yaratır. Varsayılan olarak güvenlidir.
* **`q4_0` KV-Cache:** Bellek tüketimini **~%75 azaltır** (1/4 boyut), ancak orta düzeyde kalite kaybı yaratabilir ve bazı Vulkan/ROCm çekirdeklerinde tekrarlı dekuantizasyon nedeniyle decode hızını düşürebilir. Yalnızca 8 GB altı VRAM'de bağlam sığmadığında ve kendi doğrulama setinizle test edildikten sonra kullanılmalıdır.
* **Önemli Kısıt:** `llama.cpp` ve Ollama'da nicelenmiş V-cache (`-ctv q8_0` / `OLLAMA_KV_CACHE_TYPE=q8_0`) **yalnızca Flash Attention aktifken** çalışır.

---

## 3. Tüketici Cihazlarında Donanım Hızlandırma Arka Uçları (Backends)

Tüketici bilgisayarları heterojen donanımlara sahiptir; doğru arka uç seçimi, kurulum süresini ve çıkarım hızını doğrudan belirler.

| Donanım / Platform | Önerilen Birincil Arka Uç | Alternatif / Yedek Arka Uç | Kurulum Zorluğu | Kritik Kısıtlar ve Performans Notları |
| :--- | :--- | :--- | :--- | :--- |
| **NVIDIA GPU (RTX 20/30/40/50)** | **CUDA** (`llama.cpp` CUDA, Ollama, vLLM) | Vulkan | Orta (CUDA Toolkit/sürücü) | En hızlı ve en kararlı yol. RTX 3090/4090/5080'de CUDA, Vulkan'a kıyasla prompt işlemede (prefill) **%10–20+ daha hızlıdır**. |
| **AMD Radeon (Windows veya Linux)** | **Vulkan** (Windows/genel) / **ROCm (HIP)** (Linux resmi destekli kartlar) | CPU (`AVX2`/`AVX-512`) | Vulkan: Düşük / ROCm: Yüksek | Güncel `llama-bench` tablolarında Vulkan, RX 7900 XTX, RX 9070 XT ve Ryzen AI Max+ 395'te ROCm ile başa baş veya daha hızlıdır. Windows'ta AMDVLK/sürücü 2 GiB tekil tahsis sınırına dikkat edilmelidir. |
| **Intel Arc (A/B Serisi) & iGPU (Iris Xe / Arc 140T)** | **OpenVINO** (veya `llama.cpp` **SYCL**) | **Vulkan** | OpenVINO: Orta / Vulkan: Düşük | Arc A770'te OpenVINO (~63 tok/s), `llama.cpp` SYCL'den (~26 tok/s) 2x hızlı olabilmektedir. Arc Pro B70'te SYCL (~21 tok/s) Vulkan'ın (~11 tok/s) ~2x önündedir. Sıfır ayar için Vulkan en pratik yoldur. |
| **Apple Silicon (M1–M4)** | **Metal** (`llama.cpp`) / **MLX** (`mlx-vlm`) | — | Çok Düşük (yerleşik) | Birleşik bellek (Unified Memory) sayesinde büyük modeller CPU/GPU kopyalaması olmadan çalışır. `mlx-vlm` M4 Max'ta Qwen3-VL-4B'de 143 tok/s sunar. |
| **Windows DirectX 12 GPU (Tüm üreticiler)** | **DirectML** (`onnxruntime-genai-directml`) | `llama.cpp` Vulkan | Orta | Her DX12 GPU'da çalışır; ancak GGUF ekosistemi için `llama.cpp` Vulkan genellikle daha güncel model desteğine sahiptir. |
| **Qualcomm Snapdragon (Copilot+ PC) / Intel / AMD NPU** | **Qualcomm QNN EP** / **Intel OpenVINO NPU** (`onnxruntime-genai`) | iGPU (Vulkan / OpenVINO) | Yüksek | **NPU Gerçeklik Kontrolü (2026):** Ollama, LM Studio ve standart `llama.cpp` henüz NPU hızlandırması kullanmaz (CPU'ya düşer). NPU'lar 3B–4B parametreli derlenmiş modellerde düşük güç (sub-watt) için iyidir; 7B–8B VLM'lerde pratik hız iGPU (Vulkan/OpenVINO) ile elde edilir. |
| **Yalnızca CPU (GPU Yok / Yetersiz VRAM)** | **CPU `AVX-512` (`VPDPBUSD`) / `AVX2` / ARM `NEON`** (`llama.cpp`) | OpenVINO CPU | Çok Düşük | `AVX-512` `VPDPBUSD` komutu INT8×UINT8 nokta çarpımını hızlandırır. Model GPU'ya sığmadığında kısmi katman boşaltma çoğu senaryoda saf CPU'dan bile yavaş kalabilir; `Q4_K_M` + bellek bant genişliği belirleyicidir. |

---

## 4. Bellek Ayak İzi (Memory Footprint) Optimizasyon Teknikleri

Google Photos AI Organizer gibi **çok fazlı (multi-phase)** bir boru hattında (Faz 1: VLM ile görsel analiz/etiketleme → Faz 2: Metin gömme / Embedding ile kümeleme), 8 GB VRAM veya 16 GB RAM'li bir makinede iki modeli aynı anda bellekte tutmaya çalışmak OOM (Out-of-Memory) veya CPU'ya taşma (disk/RAM swap) çökmesine yol açar.

### 4.1. Fazlar Arası Dinamik Model Yükleme ve Boşaltma (`Ollama keep_alive=0`)

Varsayılan olarak Ollama, son istekten sonra modeli **5 dakika** boyunca VRAM'de tutar. Faz 1'de VLM çalıştırılıp hemen Faz 2'de `bge-m3` embedding modeline geçildiğinde, 8 GB VRAM'li bir kartta VLM belleği işgal ettiği için embedding modeli RAM'e/CPU'ya düşer (veya tam tersi).

* **Çözüm — İstek Bazlı Anında Boşaltma (`keep_alive: 0`):**
  * `/api/generate`, `/api/chat` veya `/api/embed` gövdesine `"keep_alive": 0` eklendiğinde Ollama yanıtı döndürdüğü anda modeli VRAM'den **hemen** boşaltır.
  * Alternatif olarak faz geçişinde açıkça boşaltma çağrısı yapılabilir:
    ```bash
    curl -s http://127.0.0.1:11434/api/generate -d '{"model": "qwen2.5vl:7b", "keep_alive": 0}'
    ```
  * Sunucu genelinde yalnızca tek modelin bellekte tutulması için ortam değişkenleri:
    * `OLLAMA_MAX_LOADED_MODELS=1` (ikinci model yüklenirken ilkini otomatik tahliye eder)
    * `OLLAMA_NUM_PARALLEL=1` (paralel slot KV-cache çarpanını 1'e indirir)
    * `OLLAMA_KEEP_ALIVE=0` (yalnızca nadir çağrılarda kullanılmalıdır; aksi halde her istekte ~15–20 sn soğuk yükleme maliyeti doğar).
* **`mlx-vlm` eşdeğeri:** FastAPI sunucusundaki `/unload` uç noktası faz geçişlerinde birleşik belleği temizler.

### 4.2. `num_ctx` Ayarı ve KV-Cache Şişmesini Önleme

Bellek taşmalarının en yaygın nedeni model ağırlıkları değil, gereğinden büyük tutulan bağlam penceresidir (`num_ctx` / `--ctx-size`).
* KV-cache belleği **bağlam uzunluğu × paralel slot sayısı** ile doğrusal büyür (`context × OLLAMA_NUM_PARALLEL`).
* Fotoğraf sınıflandırma ve kontak baskı (3×3 ızgara) analizinde tek bir istek tipik olarak 1.500–4.000 token (görsel yamalar + JSON şema istemi + çıktı) gerektirir. 32K veya 128K bağlam açmak, 7B–14B modellerde 4–8 GB VRAM'i boşa rezerve eder.
* **Öneri:** Ollama API isteklerinde `options.num_ctx` değerini **4096** veya **8192** ile sabitlemek (gerekiyorsa `OLLAMA_CONTEXT_LENGTH=8192`), `llama-server` tarafında ise `-c 4096 -np 1` kullanmak 8 GB VRAM'li sistemlerde modeli tamamen GPU'da tutar.

### 4.3. Flash Attention (`-fa`)

* **Ne Yapar?** Standart dikkat mekanizmasının $N \times N$ ara skor matrisini HBM/VRAM'e yazıp okumasını engelleyerek sorgu-anahtar-değer çarpımlarını tek bir döşenmiş (tiled) çekirdekte birleştirir. Matematiksel olarak **birebir aynı sonucu** verir (kalite kaybı yoktur).
* **Bellek ve Hız Kazanımı:** `llama.cpp` üzerinde Flash Attention kapalıyken 32K bağlamda 32B bir model için ~2.7 GB ek F32 geçici (scratch) bellek ayrılır. Ayrıca `q8_0`/`q4_0` KV-cache kuantizasyonu yalnızca Flash Attention açıkken çalışır.
* **Etkinleştirme:**
  * `llama.cpp`: Ağustos 2025 (PR #15434) sonrası `-fa auto` varsayılandır; ancak eski sürümlerde veya Turing (GTX 16xx) gibi kartlarda `-fa on` açıkça verilmelidir.
  * Ollama: `OLLAMA_FLASH_ATTENTION=1` (ve `OLLAMA_KV_CACHE_TYPE=q8_0` ile birlikte).

### 4.4. Spekülatif Kod Çözme (Speculative Decoding)

Küçük bir taslak (draft) modelin veya n-gram önbelleğinin birkaç token tahmin edip büyük hedef modelin bunları tek adımda doğrulaması yöntemidir.
* **Güncel `llama-server` Bayrakları (2026):** Eski `--draft-max` / `--draft-min` kaldırılmıştır; yerine `--spec-type` ve `--spec-draft-n-max` kullanılır:
  * Taslak model ile: `--spec-type draft-simple -md draft.gguf -ngld 99 --spec-draft-n-max 8` (aynı tokenizer ailesinden olmalı; L40 üzerinde 31B + E4B taslak ile `draft_max=8, draft_p_min=0.7` ayarında **1.49x** hızlanma ölçülmüştür).
  * Multi-Token Prediction (MTP) başlığı olan modeller (örn. Qwen3.5/3.6): `--spec-type draft-mtp` (ek VRAM olmadan RTX 3090'da **1.70x–1.79x** hızlanma bildirilmiştir).
  * Taslaksız n-gram modu: `--spec-type ngram-map-k` (sıfır ek VRAM, RAG/tekrarlı metinlerde ~1.13x).
* **VLM ve Kısa JSON Çıktısı İçin Uyarı:** Kısa yapılandırılmış JSON etiket çıktılarında (ör. albüm adı, kategori, güven skoru) ve bazı MoE modellerde taslak reddi veya doğrulama ek yükü nedeniyle spekülatif kod çözme **net negatif (-%3 ile -%60 arası)** performans verebilir. Uzun açıklamalı/çoklu nesneli çıktı üretilmiyorsa VLM fazında varsayılan olarak kapalı tutulmalı, etkinleştirilecekse mutlaka hedef donanımda ölçülmelidir.

### 4.5. `mmap` ile Sıfır Kopyalı Ağırlık Paylaşımı vs `mlock`

* **`--mmap` (Varsayılan):** GGUF dosyasını doğrudan sanal bellek adres alanına eşler (`MAP_SHARED`). İşletim sistemi sayfa önbelleğini (page cache) kullanır; böylece aynı model dosyasını açan iki ayrı işlem (ör. arka plan indeksleyici + CLI doğrulayıcı) fiziksel RAM'de **tek bir kopyayı** paylaşır ve başlangıç yüklemesi anlık görünür.
* **Sınırlamalar:** Tüm katmanlar GPU VRAM'e aktarıldığında (`-ngl 99`), ağırlıklar VRAM'e kopyalandığı için süreçler arası VRAM paylaşımı gerçekleşmez. Ayrıca yavaş/ağ disklerinde (HDD/NFS) ilk token gecikmesi (page fault) sıçrama yapabilir.
* **`--mlock`:** Eşlenen sayfaları fiziksel RAM'e kilitler (`mlock` / `VirtualLock`), işletim sisteminin bellek baskısı altında ağırlıkları diske takas (swap) etmesini engeller. Yalnızca yeterli fiziksel RAM varsa kullanılmalıdır.

---

## 5. Mevcut Kod Tabanıyla Eşleştirme (Google Photos AI Organizer)

Projemizin mevcut kaynak kodunda yerel model desteği yalnızca **embedding (metin vektörleştirme)** fazında bulunmaktadır; görsel analiz (VLM) fazı henüz tamamen bulut odaklıdır:

| Dosya / Bileşen | Mevcut Durum | Tespit Edilen Eksik / Optimizasyon Fırsatı |
| :--- | :--- | :--- |
| `src/config.py` & `config.yaml` | `vision.embedding_provider` değeri `"gemini"`, `"ollama"` veya `"local_tfidf"` alabiliyor (`ollama_base_url: "http://127.0.0.1:11434"`, `ollama_embedding_model: "bge-m3"`). Ancak `vision.model` (`gemini-3.5-flash-lite`) ve `fallback_model` (`gemma-4-31b-it`) için yerel sağlayıcı seçimi yok. | Yerel VLM için `vision_provider: Literal["gemini", "ollama", "openai_compat"]` (ve `local_vlm_base_url`, `local_vlm_model`, `ollama_keep_alive`, `ollama_num_ctx`) yapılandırma alanları eklenebilir. |
| `src/embeddings.py` (`embed_texts_ollama`) | `http://127.0.0.1:11434/api/embed` uç noktasına `{"model": model, "input": chunk}` gönderiyor. | İstek gövdesinde `keep_alive` ve `options.num_ctx` parametreleri gönderilmiyor. Yerel VLM + Ollama embedding ardışık çalıştırıldığında VLM belleği boşaltılmazsa OOM/CPU-spill riski oluşur. |
| `src/cluster_planner.py` & `src/maintenance.py` | `resolve_effective_embedding_spec` ile önbellek (SQLite BLOB) sağlayıcı etiketini (`ollama:bge-m3`) saklıyor; fazlar arası bellek boşaltma kancası yok. | Faz 1 (görsel etiketleme) bitip Faz 2 (`embed_texts_ollama`) başlamadan önce VLM sunucusuna `keep_alive: 0` (veya `mlx-vlm` için `/unload`) gönderen bir bellek temizleme adımı eklenmelidir. |
| `src/job_runner.py` | `_ALLOWED_EMBED_PROVIDERS = {"gemini", "ollama", "local_tfidf"}` doğrulaması yapıyor. | Yerel VLM modu eklendiğinde iş başlatma öncesi `/api/ps` veya `/v1/models` sağlık kontrolü eklenebilir. |

---

## 6. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 — Kritik ve Hemen Uygulanabilir (Sıfır Riskli Kazançlar)
1. **`src/embeddings.py` İçinde `keep_alive` ve `num_ctx` Desteği:**
   * `embed_texts_ollama` fonksiyonuna opsiyonel `keep_alive: str | int | None = None` ve `num_ctx: int | None = None` parametreleri ekleyin. Son batch tamamlandığında `keep_alive: 0` göndererek `bge-m3` modelinin VRAM'i serbest bırakmasını sağlayın.
2. **Yerel VLM Varsayılan Kuantizasyon Politikası:**
   * 8 GB VRAM hedefleyen kurulum rehberinde ve gelecek yerel VLM adaptöründe dil ağırlıkları için **`Q4_K_M`** (12–16 GB için `Q5_K_M`), **`mmproj` için ise zorunlu olarak `F16`/`BF16` veya `Q8_0`** önerin; `Q4_0` `mmproj` kullanımını yasaklayın (OCR/ince detay kaybı nedeniyle).
3. **Kontekst Bütçesi Sabitleme:**
   * 3×3 kontak baskı (contact sheet) ve tekil fotoğraf JSON çıkarımı için bağlam penceresini **`num_ctx: 4096`** (en fazla `8192`) ve **`OLLAMA_NUM_PARALLEL=1`** olarak sabitleyin; `OLLAMA_FLASH_ATTENTION=1` ve `OLLAMA_KV_CACHE_TYPE=q8_0` ortam değişkenlerini belgeleyin.

### P1 — Kısa Vadeli Geliştirmeler (Yerel VLM Altyapısı)
1. **OpenAI Uyumlu Birleşik Yerel VLM İstemcisi (`openai_compat` / `ollama`):**
   * `src/vision/` altında `base_url` + `api_key` (yerelde boş/dummy) ile `/v1/chat/completions` (base64 görsel + `response_format: json_object`) konuşabilen tek bir adaptör yazın. Bu tek adaptör **Ollama**, **llama-server**, **LM Studio**, **vLLM**, **SGLang** ve **`mlx-vlm`**'in tamamıyla uyumlu çalışacaktır.
2. **Faz Geçişi Bellek Orkestrasyonu:**
   * VLM fazı → Embedding fazı geçişinde, iki faz da aynı yerel GPU'yu kullanıyorsa önceki modele `keep_alive: 0` (Ollama) veya `/unload` (`mlx-vlm`) çağrısı yaparak 8 GB VRAM'li cihazlarda sorunsuz ardışık yürütme sağlayın.
3. **Donanım Arka Ucu Seçim Rehberi:**
   * Kullanıcılara NVIDIA'da **CUDA**, AMD/Intel iGPU Windows ortamında **Vulkan** (veya Intel Arc'ta **OpenVINO**), Apple Silicon'da **MLX (`mlx-vlm`) / Metal** önerin; NPU hızlandırmasına bel bağlamayın.

### P2 — Orta/Uzun Vadeli İyileştirmeler
1. **Apple Silicon İçin İçerik Tabanlı Prefix Önbellekleme (`mlx-vlm`):**
   * Sabit sistem istemi ve tekrarlanan albüm örnek görselleri için `mlx-vlm` prefix caching özelliğinden yararlanarak macOS üzerinde ön işleme (prefill) gecikmesini düşürün.
2. **Otomatik VRAM Tahmini ve Uyarı:**
   * `ollama ps` veya `llama-server` `/slots` / `--estimate-only` çıktısını okuyarak modelin CPU'ya taşıp taşmadığını (`processor: CPU/GPU` oranı) kullanıcıya CLI üzerinden bildirin.

---

## 7. Kaynaklar ve Referanslar

| Başlık | Kapsam / Katkı | URL |
| :--- | :--- | :--- |
| **llama.cpp Multimodal (`docs/multimodal.md`)** | `libmtmd`, `mmproj` mimarisi ve desteklenen VLM aileleri | [github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md](https://github.com/ggml-org/llama.cpp/blob/master/docs/multimodal.md) |
| **llama.cpp Quantize README (`mmproj` FP16/Q8 önerisi)** | `mmproj` bileşeninin `bf16`/`q8_0` tutulmasının nedenleri | [github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md](https://github.com/ggml-org/llama.cpp/blob/master/tools/quantize/README.md) |
| **Vision Encoder Quantization Sensitivity (`ias-vlm-quantization-edge`)** | `mmproj` F16/Q8_0/Q5_K_M/Q4_0/Q3_K_M ampirik TextVQA/ScienceQA/RAM benchmarkı | [github.com/Chiaki-Shen/ias-vlm-quantization-edge](https://github.com/Chiaki-Shen/ias-vlm-quantization-edge) |
| **Ollama OpenAI Compatibility Docs** | `/v1/chat/completions`, `/v1/responses`, `/v1/embeddings` desteklenen alanlar | [docs.ollama.com/api/openai-compatibility](https://docs.ollama.com/api/openai-compatibility) |
| **Ollama Vision Capabilities Docs** | Görsel girdi biçimleri ve desteklenen modeller | [docs.ollama.com/capabilities/vision](https://docs.ollama.com/capabilities/vision) |
| **Ollama `keep_alive` & VRAM Yönetimi** | `keep_alive=0`, `-1`, `OLLAMA_KEEP_ALIVE` ve bellek bütçeleme | [llmhardware.io/guides/ollama-keep-alive](https://llmhardware.io/guides/ollama-keep-alive) |
| **Ollama KV Cache & Flash Attention Rehberi** | `OLLAMA_KV_CACHE_TYPE=q8_0/q4_0` ve `OLLAMA_FLASH_ATTENTION=1` | [freakyjolly.com/ollama-kv-cache-flash-attention](https://freakyjolly.com/ollama-kv-cache-flash-attention) |
| **Ollama vs llama.cpp vs LM Studio Hız Testi** | RTX 4090 / RTX 5060 Ti / M3 Max tok/s kıyaslamaları | [aibytes.blog/benchmarks/local-llm-speed-test-ollama-vs-lm-studio-vs-llamacpp](https://aibytes.blog/benchmarks/local-llm-speed-test-ollama-vs-lm-studio-vs-llamacpp) |
| **Ollama vs llama.cpp VRAM Kullanımı** | `num_ctx` varsayılanları ve `mmproj` GPU yükleme farkları | [artificialignorance.net/ollama-vs-llama-cpp-vram](https://www.artificialignorance.net/ollama-vs-llama-cpp-vram) |
| **vLLM vs SGLang RTX 4090 Benchmark** | Eşzamanlılık 1–32 arası tok/s ve TTFT ölçümleri | [kushaldabbe.github.io/posts/vllm-vs-sglang-benchmark](https://kushaldabbe.github.io/posts/vllm-vs-sglang-benchmark) |
| **MLX-VLM (GitHub)** | Apple Silicon VLM çıkarım paketi ve FastAPI sunucu uç noktaları | [github.com/Blaizzy/mlx-vlm/tree/v0.3.8](https://github.com/Blaizzy/mlx-vlm/tree/v0.3.8) |
| **Native LLM & MLLM Inference on Apple Silicon (arXiv:2601.19139)** | M4 Max MLX VLM hız ve prefix cache 28x hızlanma bulguları | [arxiv.org/html/2601.19139](https://arxiv.org/html/2601.19139) |
| **ONNX Runtime GenAI Hardware Acceleration** | CUDA, DirectML, OpenVINO, QNN, WebGPU EP matrisi | [microsoft-onnxruntime-genai-88.mintlify.app/acceleration/overview](https://microsoft-onnxruntime-genai-88.mintlify.app/acceleration/overview) |
| **OpenVINO GenAI Visual Processing** | `VLMPipeline` ve desteklenen çok modlu mimariler | [openvinotoolkit.github.io/openvino.genai/docs/use-cases/visual-processing](https://openvinotoolkit.github.io/openvino.genai/docs/use-cases/visual-processing) |
| **OpenVINO vs llama.cpp Intel Arc B580 Benchmarks** | Intel Arc GPU'larda OpenVINO vs SYCL hız karşılaştırması | [localhosted.com/videos/openvino-vs-llama-cpp-intel-arc-b580-benchmarks](https://localhosted.com/videos/openvino-vs-llama-cpp-intel-arc-b580-benchmarks) |
| **llama.cpp Vulkan vs CUDA ve ROCm** | AMD/Intel/NVIDIA üzerinde `llama-bench` Vulkan kıyaslaması | [refusalrate.com/llama-cpp-vulkan](https://refusalrate.com/llama-cpp-vulkan) |
| **NPU Local AI Reality Check (2026)** | Ollama/llama.cpp/LM Studio NPU durumu ve QNN/OpenVINO sınırları | [buildmvpfast.com/blog/npu-local-ai-development-reality-check-2026](https://www.buildmvpfast.com/blog/npu-local-ai-development-reality-check-2026) |
| **Quantization Formats Compared (GGUF, AWQ, EXL2, FP8)** | Formatların bpw, VRAM, $\Delta\text{PPL}$ ve donanım uyumu | [vram-calc.com/guides/quantization-formats-explained](https://www.vram-calc.com/guides/quantization-formats-explained) |
| **Flash Attention in llama.cpp (`-fa` ve KV-Cache)** | `-fa auto` (PR #15434) ve `-ctv` ilişkisi | [refusalrate.com/flash-attention-llama-cpp](https://refusalrate.com/flash-attention-llama-cpp) |
| **Speculative Decoding in llama.cpp** | `--spec-type`, `--spec-draft-n-max`, MTP ve net-negatif uyarıları | [refusalrate.com/speculative-decoding-llama-cpp](https://refusalrate.com/speculative-decoding-llama-cpp) |
| **llama.cpp `mmap` ve `mlock` Açıklaması** | Sıfır kopyalı sayfa paylaşımı ve GPU offload etkileşimi | [dev.to/multigrid/llamacpps-mmap-and-mlock-flags-explained-43fp](https://dev.to/multigrid/llamacpps-mmap-and-mlock-flags-explained-43fp) |
