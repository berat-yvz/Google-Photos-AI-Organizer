# Alan 20: Donanım Gereksinimleri, Çalışma Süresi Modellemesi, Darboğaz Analizi, Termal Kısma ve Hibrit Bulut–Yerel Mimariler

Bu doküman, **Google Photos AI Organizer** projesinin tüketici donanımlarındaki gerçekçi çalışma sınırlarını, kütüphane ölçeğine göre uçtan uca çalışma süresi (wall-clock runtime) ve darboğaz profilini, uzun süreli (gece boyu) yerel çalışmalarda termal/güç yönetimini ve hibrit bulut–yerel bölünmüş boru hattı (split-pipeline) mimarilerini beş ana eksende inceler:

1. **Donanım Katmanları (4–8 GB CPU-Only, 16 GB iGPU/NPU, 8–16 GB VRAM dGPU, Apple Silicon 16–32 GB Unified Memory)**
2. **Kütüphane Boyutuna Göre Uçtan Uca Çalışma Süresi ve Verim Modellemesi (200 / 2.000 / 10.000 / 50.000 / 200.000 Fotoğraf)**
3. **Darboğaz Profilleme (Ağ/RPC Gecikmesi vs. Thumbnail I/O vs. VLM TTFT & Tok/s vs. $O(N^2)$ Kümeleme Belleği)**
4. **Termal Kısma (Thermal Throttling), Pil/Güç Tüketimi ve Kesintiye Dayanıklı Gece Boyu Çalıştırma Stratejileri**
5. **Hibrit Bulut + Yerel Bölünmüş Boru Hattı (Split-Pipeline) Mimarileri ve Maliyet–Gecikme–Gizlilik Ödünleşimleri**

---

## 1. Donanım Katmanları: Gerçekçi Kapasite ve Benchmark Matrisi

Yerel VLM (Vision-Language Model) ve gömme (embedding) çıkarımı temelde **bellek bant genişliği (memory-bandwidth bound)** ve **VRAM/birleşik bellek kapasitesi** ile sınırlıdır. Aşağıdaki matris, yayınlanmış donanım benchmarkları (Ollama, `llama.cpp`, MLX, OpenVINO, ONNX Runtime ve TEI ölçümleri) temel alınarak dört tüketici donanım katmanının projemizdeki gerçekçi yeteneklerini özetler:

| Donanım Katmanı | Temsili Donanım | Bellek Bant Genişliği | Çalıştırılabilir VLM / LLM Profili (Q4_K_M) | Yerel VLM Hızı (tok/s) & TTFT | Yerel Embedding (`BGE-M3`) | Maks. Kümeleme Ölçeği (Mevcut $O(N^2)$ Kod) | Önerilen Çalışma Modu |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Katman 1: Minimum (4–8 GB RAM, CPU-Only)** | Giriş seviyesi laptop, 4–8 çekirdek x86/ARM CPU | ~30–68 GB/s (DDR4/LPDDR4X) | Yalnızca 1B–3B metin (`Llama 3.2 1B` ~0.8 GB, `Gemma 3 1B` ~0.7 GB); 7B+ VLM bellek/hız açısından pratik değil | 2–10 tok/s (CPU); görsel ön-doldurma (prefill) 15–45 sn/kare | ~31–80 ms/sorgu (CPU ONNX), yığınla ~10–27 parça/sn | $N \le 15.000\text{–}20.000$ ($13N^2$ matris $\approx 2.9\text{–}5.2$ GB RAM) | **Saf Bulut API Modu** (`gemini-3.5-flash-lite` + `gemini-embedding-001`) |
| **Katman 2: Orta / iGPU & NPU (16 GB RAM)** | Intel Core Ultra (Arc iGPU + NPU), AMD Ryzen 7/9 (Radeon 780M/890M + XDNA2), Snapdragon X | ~85–120 GB/s (DDR5 / LPDDR5X) | `Qwen2.5-VL 3B` (~4.4 GB), `Gemma 3 4B` (~2.5 GB ağırlık, 3.5 GB+ toplam); 7B–8B sıkışık (`Qwen3-VL 8B` ~6.18 GB, OS yüküyle sınırda) | iGPU (Vulkan/OpenVINO): 15–26 tok/s (7B–8B), ~26–50 tok/s (3B–4B); NPU (FastFlowLM / OpenVINO): 36–42 tok/s (≤4B–8B, kısa bağlam) | ~18–35 ms/sorgu (CPU/iGPU), CPU'yu serbest bırakır | $N \le 25.000\text{–}30.000$ ($13N^2$ matris $\approx 8.1\text{–}11.7$ GB RAM) | **Hibrit Mod:** Yerel ön-filtre + Yerel `BGE-M3` + Bulut VLM (veya mahrem fotoğraflar için 4B yerel VLM) |
| **Katman 3: Tüketici dGPU (8–16 GB VRAM)** | RTX 4060 8 GB, RTX 3060 12 GB, RTX 4070 12 GB, RTX 4060 Ti 16 GB | 272–504 GB/s (GDDR6/6X) | **8 GB:** `Qwen3-VL 8B` (6.18 GB, %100 GPU), `Qwen2.5-VL 7B` (5.4 GB); `Gemma 3 12B` (6.7–7.8 GB + 0.8 GB OS) 8 GB sınırını aşıp PCIe taşmasına yol açar.<br>**12–16 GB:** `Gemma 3 12B` (Q5/Q6/Q8), `Gemma 4 26B A4B` MoE (Q5) | **8 GB (RTX 4060):** 48–55 tok/s (8B Q4), TTFT ~66 ms; 22 tok/s (12B taşmalı)<br>**12 GB (RTX 4070):** 52.1 tok/s (8B Q4), 32.7 tok/s (14B Q4), ~44 tok/s (`26B A4B` MoE) | **3–5 ms/sorgu** (GPU FP16/TEI), yığınla **1.800–3.200+ parça/sn** | $N \le 35.000\text{–}45.000$ (32 GB sistem RAM varsayımıyla) | **Yerel Ağırlıklı / Hibrit:** Yerel 8B–12B VLM + Yerel `BGE-M3` + Sınırda Bulut Hakem (Borderline Judge) |
| **Katman 4: Apple Silicon (16–32 GB+ Unified Memory)** | M1/M2/M3/M4 (16–24 GB), M2/M3/M4 Pro & Max (24–36+ GB) | 100–546 GB/s (M4 Pro 273 GB/s, M2/M3 Max 400 GB/s, M4 Max 546 GB/s) | **16 GB:** `Gemma 3 4B` Q4/Q8, `Gemma 4 E4B` Q4, `Qwen2.5-VL 7B` Q4 (sıkışık)<br>**24–32 GB+:** `Gemma 3 12B` Q4/Q6, `Gemma 4 31B` Q4_K_M (~20 GB), `Qwen3-VL 32B` (36 GB+ ideal) | **MLX (%10–20 daha hızlı):**<br>`Gemma 3 4B`: 80–140 tok/s<br>`Gemma 3 12B`: 30–60 tok/s (M4 24GB / Pro)<br>`Gemma 4 31B`: 15–25 tok/s (24GB), 20–35 tok/s (36GB) | CoreML tekil sorguda NEON'a göre %20–61 hızlı; `batch=32` ile toplu gömme verimli | $N \le 25.000$ (16 GB) / $N \le 45.000$ (32 GB) | **Tam Yerel veya Hibrit:** MLX arka ucuyla 12B–31B yerel VLM + Yerel `BGE-M3` |

### 1.1. Donanım Katmanlarına İlişkin Kritik Mühendislik Bulguları

1. **8 GB VRAM Taşma Duvarı (The 8 GB Overflow Wall):** Windows işletim sistemi ve masaüstü ortamı VRAM'in yaklaşık `~0.8 GB` bölümünü rezerve eder. `ai-content.tech` (2026) canlı Ollama ölçümlerine göre `Qwen3-VL 8B` 8K bağlamda `6.18 GB` VRAM ile %100 GPU içinde kalıp RTX 4060 sınıfında ~48–55 tok/s ve ~66 ms TTFT verirken; `Gemma 3/4 12B` (Q4_K_M ağırlık `6.7–7.3 GB` + KV önbellek = `~7.8–9.8 GB`) 8 GB sınırını aşarak sistem RAM'ine (CPU offload) taşar ve hızı ~22 tok/s seviyesine düşer.
2. **NPU Gerçekliği vs. Pazarlama İddiaları:** `Ollama` ve `LM Studio` şu anda doğrudan NPU arka ucuna sahip değildir (CUDA, ROCm, Metal ve Vulkan kullanır). AMD Ryzen AI (XDNA2) NPU'sunu kullanmak için `FastFlowLM` veya `Lemonade`, Intel Core Ultra NPU'su için `llama.cpp` OpenVINO derlemesi veya `OpenVINO GenAI` gerekir; ancak iGPU (`Radeon 780M` Vulkan: ~18.7–26 tok/s) çoğu zaman NPU ile benzer veya daha yüksek esneklikte çalışıp CPU'yu diğer boru hattı işlerine serbest bırakır.
3. **Apple Silicon'da MLX vs. Ollama (`llama.cpp`):** `nordicsilicon.io` ölçümlerine göre Apple'ın `MLX` çatısı (`mlx-vlm`), birleşik bellek üzerinde `Ollama`'ya kıyasla `Gemma 3` modellerinde **%8–20 daha yüksek token/saniye** verimi sağlar.

---

## 2. Kütüphane Boyutuna Göre Uçtan Uca Çalışma Süresi Modellemesi

Projemizdeki gerçek boru hattı parametreleri (`config.yaml`, `src/auth_and_scraper.py`, `src/clustering.py`) doğrudan modelin girdilerini belirler:
- **Faz 1 (Tarama & Önizleme İndirme — `run_scan`):** `page_size: 500` ile RPC sayfalama; `thumbnail_concurrency: 8` ve `thumbnail_size_param: "w512-h512-no"` (~40–80 KB JPEG) ile paralel indirme; ardından fotoğraf başına `compute_dhash_hex` ve `compute_laplacian_sharpness` (~2–5 ms CPU). Etkin verim ağ RTT'sine bağlı olarak **~40–80 fotoğraf/sn**.
- **Ön-Filtre İndirgeme Oranı ($r_{\text{pass}}$):** `skip_in_albums: true`, `skip_videos: true` ve dosya adı / ekran oranı / bulanıklık ön-filtreleri tipik bir kütüphanede öğelerin **%20–35'ini** VLM aşamasına girmeden eler ($r_{\text{pass}} \approx 0.70$).
- **Faz 2 (VLM Analizi — 3×3 Contact Sheet):** `mode: "contact_sheet"` (`grid_rows: 3`, `grid_cols: 3`) her VLM çağrısında **9 fotoğrafı** tek bir yüksek çözünürlüklü ızgarada gruplar ($S_{\text{grid}} = \lceil N_{\text{pass}} / 9 \rceil$ çağrı).
  - **Bulut Modu (`gemini-3.5-flash-lite` / Gemini 2.5 Flash-Lite profili):** TTFT ~320–393 ms (p50), çıkış hızı ~200–303 tok/s, 9 fotoğraflık bir ızgara için ~180–250 çıkış tokenı $\rightarrow$ tek istek ~1.0–1.5 sn; **eşzamanlı 10–16 asenkron worker** ile efektif **~7–12 ızgara/sn (63–108 fotoğraf/sn)**.
  - **Yerel GPU Modu (RTX 4060/4070 veya M4 Pro MLX, `Qwen3-VL 8B` / `Gemma 3 12B`):** Görsel kodlayıcı (vision encoder) ön-doldurma + ~200 token üretimi = **~4–7 sn/ızgara** (tekil akış, yerel GPU doygunluğu) $\rightarrow$ **~1.3–2.2 fotoğraf/sn**.
- **Faz 3 (Gömme / Embedding):**
  - **Bulut (`gemini-embedding-001`):** Toplu/asenkron API ile ~500–1.500 öğe/sn.
  - **Yerel (`BGE-M3`):** GPU'da ~1.800+ parça/sn; 16 çekirdekli CPU'da yığınlı ~27 parça/sn.
- **Faz 4 (Kümeleme — `build_multiview_similarity_matrix` + `_cluster_unmatched_vectors`):**
  - Mevcut `src/clustering.py` içinde yoğun $N \times N$ `float32` (`sim`), `bool` (`cannot_link`) ve `float64` (`dist`) matrisleri toplam **$13N^2$ bayt** bellek tüketir ve `AgglomerativeClustering(metric="precomputed", linkage="average")` $O(N^2 \log N)$ zaman karmaşıklığına sahiptir.

### 2.1. Ölçeğe Göre Tahmini Uçtan Uca Süreler (3×3 Contact Sheet, %70 VLM Geçiş Oranı)

| Kütüphane Boyutu ($N$) | Tarama + 8× Thumbnail I/O + dHash | Contact Sheet Sayısı ($0.7N / 9$) | VLM Süresi (Bulut: Flash-Lite, 12× Paralel) | VLM Süresi (Yerel GPU: 8B–12B, Tekil Akış) | Embedding Süresi (Bulut / Yerel GPU / CPU) | Kümeleme Süresi & Bellek (Mevcut Yoğun $13N^2$) | Toplam Süre (Bulut Modu) | Toplam Süre (Yerel GPU Modu) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **200** | ~5–8 sn | ~16 ızgara | ~2–3 sn | ~1.1–1.8 dk | <1 sn / <1 sn / ~6 sn | <0.05 sn (**0.52 MB**) | **~10–15 sn** | **~1.5–2 dk** |
| **2.000** | ~35–55 sn | ~156 ızgara | ~15–25 sn | ~11–18 dk | ~2 sn / ~1 sn / ~55 sn | ~0.3–0.6 sn (**52 MB**) | **~1–1.5 dk** | **~12–20 dk** |
| **10.000** | ~2.5–4.5 dk | ~778 ızgara | ~1.2–2.0 dk | ~55–90 dk | ~8 sn / ~4 sn / ~4.5 dk | ~4–12 sn (**1.3 GB**) | **~4–7 dk** | **~1–1.6 saat** |
| **50.000** | ~12–22 dk | ~3.889 ızgara | ~6–10 dk | ~4.5–7.5 saat *(gece boyu)* | ~40 sn / ~20 sn / ~22 dk | **OOM Riski!** (**32.5 GB**; 64 GB+ RAM'de ~15–45 dk) | **~20–35 dk** *(kümeleme bloklanmazsa)* | **~5–8.5 saat** *(OOM çözülürse)* |
| **200.000** | ~48–85 dk | ~15.556 ızgara | ~25–45 dk | ~18–30 saat *(çoklu gece)* | ~2.5 dk / ~1.5 dk / ~90 dk | **İMKANSIZ** (**520 GB** RAM gerekir $\rightarrow$ FINCH $O(N \log N)$ zorunlu) | **~1.5–2.5 saat** *(FINCH ile)* | **~20–32 saat** *(FINCH ile)* |

> [!IMPORTANT]
> **Önbellekli İkinci Çalıştırma (Warm Incremental Run):** `src/auth_and_scraper.py` içindeki `dest.exists() and dest.stat().st_size > 0` kontrolü ve SQLite kalıcılığı sayesinde, aynı kütüphanede sonraki artımlı (incremental) çalıştırmalarda yalnızca yeni eklenen fotoğraflar indirilir ve VLM'den geçirilir; bu da 50.000+ kütüphanede çalışma süresini dakikalar seviyesine indirir.

---

## 3. Darboğaz Profilleme: Zaman Gerçekte Nereye Gidiyor?

Ölçek büyüdükçe baskın darboğaz (bottleneck) kökten değişir:

1. **Küçük Ölçek ($N = 200\text{–}2.000$): Başlatma ve Sabit Ağ Gecikmesi (Latency-Bound)**
   - Patchright/Chromium profil açılışı (~2–4 sn), `photos.google.com` DOM/RPC el sıkışması, TLS bağlantıları ve VLM **Time-to-First-Token (TTFT)** (~320–790 ms bulut, ~66–300 ms yerel) toplam sürenin %60'ından fazlasını oluşturur.
2. **Orta Ölçek ($N = 10.000$): Thumbnail I/O ve VLM Verim Duvarı (Throughput-Bound)**
   - `thumbnail_concurrency: 8` ayarı, Google CDN'den 10.000 adet `w512-h512-no` küçük resmini (~600 MB toplam) indirirken eşzamanlı bağlantı tavanını belirler.
   - Yerel GPU modunda tekil VLM üretimi (~55–90 dk) toplam sürenin %90'ını kaplar; çünkü 3×3 yüksek çözünürlüklü contact sheet görselleri (~1536×1536 px) görsel kodlayıcıda (ViT) yüksek sayıda görüntü tokenı (prefill maliyeti) üretir.
3. **Büyük Ölçek ($N = 50.000\text{–}200.000$): $O(N^2)$ Kümeleme Belleği ve Disk Meta Veri I/O (Memory-Bound & I/O-Bound)**
   - **Kritik Kod Tabanı Bulgusu (`src/clustering.py`):**
     - `build_multiview_similarity_matrix()` (satır 237–238), `float32` $N \times N$ `sim` ($4N^2$ bayt) ve `bool` $N \times N$ `cannot_link` ($N^2$ bayt) ayırır.
     - Ardından `_cluster_unmatched_vectors()` (satır 453 ve 482), `dist = np.clip(1.0 - np.asarray(sim_matrix, dtype=np.float64), 0.0, 2.0)` satırıyla **ikinci bir $N \times N$ matrisi `float64` ($8N^2$ bayt) olarak** tahsis eder!
     - `hdbscan` resmi ölçekleme benchmarkına göre `sklearn` `AgglomerativeClustering` pratikte ~10.000–25.000 nokta üzerinde "kahve/öğle yemeği" süresini aşıp $O(N^2)$ belleğe takılırken; **FINCH** (Sarfraz et al., CVPR 2019) birinci en yakın komşu (PyNNDescent / k-NN) grafiği kullandığında **$O(N \log N)$ zaman ve $O(N)$ bellek** ile 200.000+ fotoğrafa ölçeklenir. Ancak mevcut `src/clustering.py` içindeki `finch_cluster()` (satır 147–150) dahi varsayılan olarak yoğun `vectors @ vectors.T` ($N \times N$) hesaplamaktadır!
   - **Disk I/O:** 200.000 adet ayrı JPEG dosyasının tek bir `data/.cache/thumbnails` klasöründe tutulması (~12 GB), Windows NTFS ve macOS APFS üzerinde dizin tarama/oluşturma gecikmesini artırır.

---

## 4. Termal Kısma (Thermal Throttling), Pil/Güç Tüketimi ve Gece Boyu Çalıştırma Stratejileri

Tüketici dizüstü bilgisayarları kısa süreli patlama (burst) iş yükleri için tasarlanmıştır; saatler süren sürekli VLM veya CPU çıkarımı donanım kısıtlarını doğrudan tetikler:

### 4.1. Burst (PL2) vs. Sustained (PL1) TDP ve Şasi Sınırları

| Şasi Sınıfı | Sürdürülebilir TDP (PL1) | Termal Kısma Davranışı | Gece Boyu Yerel VLM / CPU Etkisi |
| :--- | :--- | :--- | :--- |
| **Fansız Ultrabook** (örn. MacBook Air M4, 12.5 mm) | **10–15 W** | Alüminyum gövde ısı tamponu birkaç dakikada dolar; macOS koruyucu saat hızı düşürmeye geçer | Sürekli GPU/VLM çıkarımında tok/s hızı ilk 5 dakikaya göre %20–35 düşebilir |
| **Tek Fanlı İnce Laptop** (16 mm) | **15–25 W** | 45–65 W PL2 patlaması yalnızca 28–56 saniye (`Tau` penceresi) sürer, ardından 100°C sınırında PL1'e düşer | Aynı işlemciye sahip iyi soğutmalı iş istasyonuna göre %40–80 daha düşük sürekli CPU hızı |
| **Çift Fanlı Creator / İş Laptopu** (17–19 mm) | **28–45 W** | Çoğu CPU/iGPU iş yükünü korur; sürekli tam GPU+CPU yükünde fan sesi yükselir | Gömme (`BGE-M3`) ve orta ölçekli VLM işleri için dengeli |
| **Oyun Laptopu (dGPU)** (20–23 mm) | **45–65 W CPU + 80–150 W GPU** | Prizde sürekli çalışabilir; ancak **pildeyken** OS güç yönetimi TGP'yi ~35 W'a (%45'e) kısar | `arXiv:2603.23640v1` ölçümüne göre RTX 4050 laptop pilde 34 W çekerek 20 çıkarım koşusunda %12 pil tüketir (**~2–3 saatte tam deşarj**); gece boyu çalışma **kesinlikle AC priz** gerektirir |

### 4.2. Kesintiye Dayanıklı ve Güç/Termal Farkındalıklı Gece Boyu Çalıştırma Stratejileri

1. **SQLite WAL Modu ve Atomik Kontrol Noktası (Checkpointing):**
   - `PRAGMA journal_mode = WAL;` ve `PRAGMA synchronous = NORMAL;` ile eşzamanlı okuma/yazma ve SSD üzerinde ardışık (sequential) yazma performansı sağlanır; her fotoğraf veya contact sheet sonrası tek tek `fsync` yapmak yerine **100–500 öğelik yığınlarda** `BEGIN ... COMMIT` yapılması disk I/O darboğazını ortadan kaldırır.
   - `PRAGMA wal_autocheckpoint` kontrolü ve kısa ömürlü okuma işlemleri (checkpoint starvation önleme) ile `-wal` dosyasının gece boyu kontrolsüz büyümesi engellenir.
   - İlerleme durumu (`media_key` bazlı `processed_at`, `vision_json`, `embedding_vector`) aynı SQLite işleminde (transaction) güncellenerek ani elektrik kesintisi veya uyku modunda sıfır veri kaybıyla kaldığı yerden devam (resumability) garantilenir.
2. **Görev Döngüsü (Duty-Cycling) ve Güç Farkındalıklı Yığınlama (Power-Aware Batching):**
   - Fansız veya ince laptoplarda `config.yaml` içindeki `request_delay_sec` (veya her 50 contact sheet arasında 15–30 sn termal soğuma molası) etkinleştirilerek şasi sıcaklığının 95–100°C eşiğinde kilitlenmesi önlenir.
   - **Pil Koruması:** Uygulama başlangıcında işletim sistemi güç kaynağı durumu kontrol edilmeli (`psutil.sensors_battery().power_plugged`); pil modunda yerel 7B+ VLM çıkarımı kullanıcı onayı olmadan başlatılmamalı veya otomatik olarak düşük güçlü bulut/NPU moduna geçmelidir.
   - **Windows/macOS Uyku Önleme:** Gece boyu çalışmalarda `SetThreadExecutionState` (Windows) veya `caffeinate` (macOS) eşdeğeri ile yalnızca ekranın kapanmasına izin verilip sistem uykusu (sleep) engellenmelidir.

---

## 5. Hibrit Bulut + Yerel Bölünmüş Boru Hattı (Split-Pipeline) Mimarileri

Tek bir uçta (tamamen yerel veya tamamen bulut) kalmak yerine görevleri donanım, maliyet, gecikme ve gizlilik eksenlerinde bölmek en yüksek verimi sağlar. Literatürdeki **FrugalGPT** (Chen et al., 2023), **RouteLLM** (Ong et al., 2024) ve **End–Edge–Cloud Split Computing** (2026) yaklaşımları doğrultusunda projemiz için üç temel mimari öne çıkar:

| Mimari Model | İş Akışı Dağılımı | Gecikme & Verim | 50.000 Fotoğraf Tahmini API Maliyeti | Gizlilik Profili | En Uygun Donanım |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Mimari A: Yerel Ön-Filtre + Yerel Embedding + Bulut VLM** | 1. Yerel CPU: dHash, bulanıklık, ekran oranı ön-filtresi<br>2. Bulut VLM (`gemini-3.5-flash-lite`, 3×3 contact sheet)<br>3. Yerel `BGE-M3` (veya `gemini-embedding-001`) | Çok yüksek verim (~60–100 foto/sn); 50k fotoğraf **~20–35 dk** | `2.5 Flash-Lite` ($0.10/1M giriş, $0.40/1M çıkış) ile ~3.889 ızgara $\approx$ **\$0.80–\$1.50** | Küçük resimler buluta gider; kişi adları (`send_person_names_to_llm: false`) ve vektör indeksi yerelde kalır | Katman 1 (4–8 GB RAM) ve Katman 2 (16 GB iGPU/NPU) |
| **Mimari B: Yerel VLM + Bulut Hakem (Borderline Judge)** | 1. Yerel GPU/MLX VLM (`Qwen3-VL 8B` / `Gemma 3 12B`) tüm ızgaraları işler<br>2. Yalnızca `low_confidence_threshold < 0.65` ve `csls_borderline_threshold` öğeleri (%5–15) Bulut Hakeme (`gemma-4-31b-it` / Flash-Lite) gider | Gece boyu (~5–8 saat, 50k); hakem aşaması <2 dk | **\$0.05–\$0.20** (yalnızca sınır vakalar için bulut) | Fotoğrafların %85–95'i cihazdan hiç çıkmaz (maksimum yerel gizlilik) | Katman 3 (8–16 GB VRAM dGPU) ve Katman 4 (Apple Silicon 24–32 GB) |
| **Mimari C: Kademeli Hibrit (Cascading Hybrid — FrugalGPT / RouteLLM)** | 1. Kural/EXIF kapısı (<1 ms: GPS + burst + dosya adı)<br>2. Yerel hafif 3B–4B VLM (`Qwen2.5-VL 3B` / `Gemma 3 4B`)<br>3. Güven düşükse veya çoklu-görünümlü çakışma varsa Bulut Flash-Lite/Pro'ya yükseltme | Ortalama istekte ~1–2 sn; yükseltme (escalation) oranına bağlı olarak %50–98 maliyet tasarrufu | **\$0.15–\$0.40** (kolay kareler yerelde, karmaşık/koyu/belirsiz kareler bulutta) | Hassas/kişisel kümeler (örn. ev içi/aile) yerel aşamada çözülebilir | Katman 2 (16 GB iGPU/NPU) ve Katman 3 (8 GB VRAM) |

---

## 6. Mevcut Kod Tabanıyla Bağlantı ve Önceliklendirilmiş Geliştirme Önerileri (P0 / P1 / P2)

`config.yaml`, `src/auth_and_scraper.py` ve `src/clustering.py` incelemesi sonucunda tespit edilen mimari boşluklar ve uygulanabilir öneriler:

### P0 — Kritik Ölçeklenebilirlik ve Bellek Güvenliği
1. **`src/clustering.py` İçindeki $13N^2$ Yoğun Matris Duvarını Kaldır:**
   - `_cluster_unmatched_vectors()` içinde `sim_matrix`'in `np.float64` kopyasına (`dist = ... dtype=np.float64`) dönüştürülmesi yerine, `float32` korunmalı veya $N > 10.000$ için **seyrek k-NN grafiği (FAISS / PyNNDescent / `NearestNeighbors`) tabanlı gerçek $O(N \log N)$ FINCH** ya da **zaman/şehir bloklu bölümleme (temporal/city blocking)** zorunlu kılınmalıdır. Aksi hâlde 16–32 GB RAM'li makinelerde $N \ge 35.000$ kütüphanelerde uygulama `MemoryError` ile çökecektir.

### P1 — Termal, Güç ve Kesintiye Dayanıklılık İyileştirmeleri
2. **Donanım Profili Otomatik Algılama ve Adaptif Eşzamanlılık:**
   - Başlangıçta kullanılabilir RAM, VRAM (CUDA/Metal) ve güç durumu (AC vs. pil) tespit edilerek; pilde veya fansız şaside yerel VLM çalıştırılıyorsa `duty_cycle_cooldown_sec` uygulanmalı ve kullanıcıya tahmini süre/maliyet özeti sunulmalıdır.
3. **SQLite WAL ve Toplu İşlem (Batch Commit) Güvencesi:**
   - `data/organizer.db` bağlantısında `PRAGMA journal_mode=WAL;`, `PRAGMA synchronous=NORMAL;` ve `PRAGMA busy_timeout=5000;` ayarları standartlaştırılmalı; büyük taramalarda her tekil küçük resim yerine 100–250 öğelik yığınlarda commit yapılarak SSD aşınması ve I/O gecikmesi azaltılmalıdır.
4. **Disk Önbelleği Parçalama (Sharding):**
   - `data/.cache/thumbnails/{media_key}.jpg` yerine ilk 2 karakterle alt klasörleme (`data/.cache/thumbnails/ab/{media_key}.jpg`) yapılarak 50.000–200.000 dosyalık tek dizinlerde NTFS/APFS dosya sistemi yavaşlaması önlenmelidir.

### P2 — Hibrit Yönlendirme ve Platform Optimizasyonu
5. **Apple Silicon İçin `mlx-vlm` / MLX Desteği ve Kademeli Hibrit Yönlendirici:**
   - macOS (Apple Silicon) kullanıcıları için Ollama'ya ek olarak yerel `MLX` sunucu desteği (%10–20 daha yüksek tok/s) eklenmeli; `enable_borderline_judge` mekanizması, yerel hafif VLM (`Gemma 3 4B` / `Qwen3-VL 8B`) + bulut hakem (`gemini-3.5-flash-lite`) şeklinde **Mimari B/C** kademeli hibrit akışıyla birleştirilmelidir.

---

## Kaynaklar ve Referanslar

| # | Başlık / Yazar | Tür / Yayın | URL |
| :--- | :--- | :--- | :--- |
| 1 | *Local LLM Speed Test: Tokens Per Second Across 20 GPU Configurations* | CraftRigs Benchmark (2026) | https://craftrigs.com/comparisons/local-llm-speed-test-gpu-configurations |
| 2 | *Gemma Apple Silicon Benchmarks — Setup & Performance Guide (MLX vs Ollama)* | Nordic Silicon (2026) | https://nordicsilicon.io/blog/gemma-apple-silicon-benchmarks |
| 3 | *Gemma 4 on Apple Silicon: All Four Models Compared, Benchmarked, and Running Locally* | SudoAll (2026) | https://sudoall.com/gemma-4-31b-apple-silicon-local-guide |
| 4 | *Top 5 Local LLMs for 8 GB VRAM in 2026 (RTX 4060 / 3070): Live Ollama Benchmark* | AI-Content.tech (2026) | https://ai-content.tech/en/top-5-local-llm-8gb-vram-2026-guide |
| 5 | *Gemma 3 12B VRAM Requirements - Q4, Q5, Q6, Q8 Hardware Guide* | WillItRunAI (2026) | https://willitrunai.com/blog/gemma-3-12b-vram-requirements |
| 6 | *Qwen2.5 VL 7B Instruct — Hardware Requirements & GPU Compatibility* | llmrun.dev | https://llmrun.dev/model/qwen-qwen2-5-vl-7b-instruct |
| 7 | *Silicon Showdown: Performance, Efficiency, and Ecosystem Barriers in Consumer-Grade LLM Inference* | arXiv:2605.00519v1 (2026) | https://arxiv.org/pdf/2605.00519v1 |
| 8 | *LLM Inference at the Edge: Mobile, NPU, and GPU Performance Efficiency Trade-offs Under Sustained Load* | arXiv:2603.23640v1 (2026) | https://arxiv.org/html/2603.23640v1 |
| 9 | *Run an LLM on Your Laptop's NPU: What Actually Works* | LocalAIMaster (2026) | https://localaimaster.com/blog/run-llm-on-npu |
| 10 | *Intel Arc GPU + Ollama in 2026: Use Vulkan, Not IPEX-LLM (Tested Setup and Speeds)* | Markaicode (2026) | https://markaicode.com/intel-arc-gpu-ollama-openvino-tutorial |
| 11 | *Why Do Thin Laptops Overheat and Throttle? (PL1/PL2 & Tau Window)* | Product.ai (2026) | https://product.ai/guides/laptops/why-thin-models-thermal-throttle |
| 12 | *MacBook Air M4 Thermal Throttling for Local LLMs* | Ayodesk (2026) | https://www.ayodesk.com/blog/macbook-air-m4-thermal-throttling-during-sustained-local-llm |
| 13 | *Gemini 2.5 Flash-Lite: Compare Providers, API Pricing & Performance* | Requesty / Google Developers Blog | https://www.requesty.ai/model/google/gemini-2.5-flash-lite |
| 14 | *Gemini 2.5 Flash-Lite (non-reasoning): API Provider Performance Benchmarking* | Artificial Analysis | https://artificialanalysis.ai/models/gemini-2-5-flash-lite/providers |
| 15 | *Embedding Speed: GPU vs CPU Benchmark (BGE-M3 & BGE-Large)* | GIGAGPU | https://gigagpu.com/embedding-speed-gpu-vs-cpu |
| 16 | *Benchmarking Google Embeddings 2 against Open-Source Models for Multilingual Dense Retrieval* | arXiv:2605.23618v1 (2026) | https://arxiv.org/html/2605.23618v1 |
| 17 | *Benchmarking Performance and Scaling of Python Clustering Algorithms* | HDBSCAN Documentation | https://hdbscan.readthedocs.io/en/latest/performance_and_scalability.html |
| 18 | Sarfraz, M. S., Sharma, V., & Stiefelhagen, R. (2019). *Efficient Parameter-free Clustering Using First Neighbor Relations (FINCH)* | CVPR 2019 / OpenAccess | https://openaccess.thecvf.com/content_CVPR_2019/html/Sarfraz_Efficient_Parameter-Free_Clustering_Using_First_Neighbor_Relations_CVPR_2019_paper.html |
| 19 | *RouteLLM vs FrugalGPT: Predictive Routing vs Cascades in Production* | LLMs Blog | https://www.llms.blog/posts/model-routing-and-cascades-in-production-comparing-routellm-frugalgpt-embedding-classifiers-and-verifier-cascades |
| 20 | *End-Edge-Cloud Split Computing for LLMs, VLMs, VLAs, and Agentic AI: Systems, Orchestration, Challenges* | arXiv:2612.10434v1 (2026) | https://arxiv.org/html/2612.10434v1 |
