# 42 — Açık Kelime Dağarcıklı Nesne Tespiti, Kişisel Örnek Tanıma ve Mikro-Taksonomi Yönlendirme

> **Kapsam:** Google Photos AI Organizer hattında (pipeline) bulut tabanlı VLM çağrılarını sıfır-token yerel algılamayla desteklemek; kullanıcının tanımladığı özel nesneleri (araba, gitar, bisiklet, kamera ekipmanı, dizüstü bilgisayar) açık kelime dağarcıklı nesne tespiti (OVD) ile yakalamak; evcil hayvan veya kişisel eşyaları örnek düzeyinde (instance-level) yıllar boyunca tanımak ve `3×3` contact sheet'lerde kaybolan küçük/arka plan nesnelerini ROI kırpma + ince taneli mikro-taksonomi yönlendirmesiyle kurtarmak için akademik literatür ve üretim mimarisi referans dokümanı.

---

## Yönetici Özeti ve Mimari Bağlam

Kişisel fotoğraf arşivlerinde kullanıcılar çoğu zaman yalnızca genel sahne temalarına ("Doğa", "Yemek", "Seyahat") göre değil, **belirli nesne sınıflarına** ("Elektro Gitar", "Yol Bisikleti", "Kamera Ekipmanı") ve hatta **kendilerine ait tekil örneklere** ("Benim Köpeğim", "Benim Arabam", "Sırt Çantam") göre albümleme veya arama yapmak ister. Mevcut sistemimiz (`src/vision_analyzer.py`, `src/contact_sheet.py`, `config.yaml`) Faz 2 aşamasında fotoğrafları `w512-h512-no` küçük resimleri üzerinden `3×3` (`cell_size=384`) contact sheet'lere yerleştirip Gemini Vision'a (`contact_sheet_resolution: "HIGH"`) göndermektedir. Düşük güven (`confidence < 0.65`) durumunda `analyze_single_photo()` ile tekil doğrulama yapılmakta; `config.yaml` içinde ise evcil hayvan kümeleri için `privacy.pet_cluster_names: []` alanı tanımlı bulunmaktadır.

Bu mimari genel sahne sınıflandırmasında yüksek maliyet etkinliği sağlasa da üç yapısal boşluk barındırır:

1. **Genel VLM token maliyeti ve özel ilgi alanları:** Kullanıcıya özgü nesne etiketleri (ör. kamp ekipmanı, kahve makinesi, gitar) için her fotoğrafı bulut VLM'e sormak yerine, yerel CPU/GPU üzerinde sıfır API token maliyetiyle çalışan **Açık Kelime Dağarcıklı Nesne Tespiti (Open-Vocabulary Object Detection — OVD)** modelleri ön etiketleme ve ön yönlendirme yapabilir.
2. **Sınıf düzeyinden örnek düzeyine (Instance-Level) geçiş eksikliği:** Standart bir VLM fotoğrafta "bir köpek" veya "bir araba" olduğunu söyleyebilir; ancak o köpeğin `privacy.pet_cluster_names` içindeki belirli evcil hayvan olup olmadığını veya aynı arabanın 2021 ile 2026 fotoğraflarında aynı araç olduğunu ayırt edemez.
3. **Contact sheet çözünürlük darboğazı:** `512×512` küçük resmin `384×384` hücreye sığdırılıp 9 karelik bir ızgarada VLM'e sunulması, geniş açılı çekimlerdeki küçük nesneleri (uzaktaki bir kuş, masadaki bir kamera lensi, raftaki bir nesne) algısal olarak silikleştirir. Literatürde bu olgu MLLM'lerin küçük görsel detay körlüğü olarak belgelenmiştir ve **ROI kırpma (zoom-in)** + **yerel mikro-taksonomi sınıflandırıcıları** ile çözülmektedir.

---

## 1. Açık Kelime Dağarcıklı Nesne Tespiti ve Topraklama (OVD & Grounding)

### 1.1 Literatür ve Teknik Bulgular

Geleneksel kapalı küme (closed-set) nesne tespit ediciler (ör. klasik COCO 80 sınıfı YOLO modelleri) yalnızca eğitim sırasında gördükleri sabit kategorileri tanır. **Açık Kelime Dağarcıklı Nesne Tespiti (OVD)** ve **ifade topraklama (phrase grounding)** modelleri ise metin istemleriyle (prompt) tanımlanan keyfi nesneleri sıfır-atış (zero-shot) olarak konumlandırır. Dört ana mimari aile üretim ortamları için öne çıkar:

1. **Grounding DINO (Liu vd., ECCV 2024 — arXiv:2303.05499) ve Grounding DINO 1.5 (Ren vd., 2024 — arXiv:2405.10300):**
   - **Mimari:** Transformer tabanlı DINO tespit edicisini dil-görü ön eğitimiyle birleştirir; özellik artırıcı (feature enhancer), dil güdümlü sorgu seçimi ve çapraz modaliteli çözücü (cross-modality decoder) olmak üzere üç aşamalı derin füzyon uygular.
   - **Güçlü yanları:** Serbest metin ifadelerini (yalnızca tekil isimleri değil, "siyah sırt çantası", "masa üzerindeki dizüstü bilgisayar" gibi tanımlayıcı ifadeleri) yüksek kutu hassasiyetiyle yerelleştirir. Sıfır-atış COCO aktarımında ~%52,5–55,4 AP bandına ulaşır; LVIS `minival` üzerinde temel varyant ~25,6 AP verirken 1.5/1.6 Pro ölçeklemeleri çok daha yukarı taşır.
   - **Zayıf yanları:** Ağır Transformer yapısı nedeniyle çıkarım gecikmesi yüksektir; GPU olmadan binlerce fotoğrafta tarama yapmak yavaştır.

2. **YOLO-World (Cheng vd., CVPR 2024 — arXiv:2401.17270):**
   - **Mimari:** Gerçek zamanlı YOLOv8 omurgasını **RepVL-PAN (Re-parameterizable Vision-Language Path Aggregation Network)** ve bölge-metin karşılaştırmalı (region-text contrastive) öğrenme ile genişletir.
   - **Prompt-then-Detect Avantajı:** Kullanıcının tanımladığı nesne listesi ("car, guitar, bicycle, camera, laptop") bir kez metin kodlayıcıdan geçirilir ve ağırlıklara yeniden parametrelenir. Çıkarım sırasında metin kodlayıcı devreden çıkarıldığı için ONNX/CPU veya giriş seviyesi GPU'da çok yüksek hız sunar.
   - **Kıyaslama:** LVIS `minival` üzerinde **35,4 AP** sıfır-atış başarımına NVIDIA V100 üzerinde **52,0 FPS** hızında ulaşarak ağır Transformer tespit edicilerden hem daha hızlı hem de pratik doğrulukta rekabetçi bir denge kurar.

3. **OWLv2 / OWL-ViT v2 (Minderer vd., NeurIPS 2023 — arXiv:2306.09683):**
   - **Mimari:** Vision Transformer (ViT) tabanlı çift kodlayıcılı (dual-encoder) açık kelime tespit edicisini, web ölçeğinde öz-eğitim (**OWL-ST**) ile milyarlarca sözde kutu etiketi (pseudo-box) üreterek ölçekler.
   - **Güçlü yanları:** Nadir ve uzun kuyruklu (long-tail) sınıflarda olağanüstü genelleme yapar. LVIS nadir kategorilerinde (**$AP_r$**) büyük ViT + OWL-ST omurgalarıyla **39,0–44,6+ AP** düzeyine çıkar. Kısa sınıf adı listeleriyle çalışırken verimlidir.
   - **Zayıf yanları:** Karmaşık sözdizimli uzun cümlelerde Grounding DINO kadar esnek değildir; ViT-Large varyantları bellek açısından ağırdır.

4. **Florence-2 (Xiao vd., CVPR 2024 — arXiv:2311.06242):**
   - **Mimari:** 126 milyon görüntü ve 5,4 milyar görsel açıklama içeren **FLD-5B** veri kümesi üzerinde dizi-dizi (sequence-to-sequence) yapısıyla eğitilmiş birleşik çok görevli (multi-task) temel modeldir.
   - **Parametre Verimliliği:** Yalnızca **0,23B (`base`)** ve **0,77B (`large`)** parametre boyutlarıyla açık kelime tespiti, ifade topraklama (`<CAPTION_TO_PHRASE_GROUNDING>`), yoğun bölge betimleme (`<DENSE_REGION_CAPTION>`) ve OCR görevlerini tek modelde birleştirir.
   - **Rolü:** Yerel GPU'da hem nesne kutusu çıkarmak hem de OCR / yoğun bölge betimlemesi yapmak isteyen tek-model hatları için en düşük operasyonel karmaşıklığı sunar.

#### Açık Kelime Dağarcıklı Tespit Modelleri Karşılaştırma Tablosu

| Model | Mimari Temeli | Parametre / Ağırlık Profili | Sıfır-Atış Kıyaslama Bulgusu | Yerel Çalıştırma Uygunluğu | En Uygun Kullanım Senaryosu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **YOLO-World** (`2401.17270`) | YOLOv8 + RepVL-PAN | Hafif–Orta (S/M/L/X) | LVIS `minival` **35,4 AP** @ **52,0 FPS** (V100) | Çok Yüksek (ONNX / Ultralytics, CPU & GPU) | Binlerce fotoğrafta sabit kullanıcı nesne listesi ön taraması |
| **Grounding DINO** (`2303.05499` / `2405.10300`) | DINO Transformer + Çapraz Füzyon | Orta–Ağır (Swin-T / Swin-B) | COCO sıfır-atış **~%52,5–55,4 AP**; LVIS `minival` ~25,6 AP (Base) | Orta (GPU önerilir) | Karmaşık metin sorguları ve yüksek kutu hassasiyeti |
| **OWLv2** (`2306.09683`) | ViT + OWL-ST Öz-Eğitim | Orta–Ağır (ViT-B/16, ViT-L/14) | LVIS nadir ($AP_r$) **39,0–44,6+ AP** | Orta (HuggingFace / ONNX) | Nadir, niş ve uzun kuyruklu hobi/ekipman sınıfları |
| **Florence-2** (`2311.06242`) | DaViT + Seq2Seq | Kompakt (**0,23B** / **0,77B**) | Çok görevli SOTA sıfır-atış aktarım (FLD-5B) | Yüksek (tek modelle OVD + OCR + caption) | Hem kutu tespiti hem metin/bölge betimlemesi gerektiren yerel hat |

### 1.2 Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py` içindeki Faz 2 hattı şu anda her geçerli fotoğrafı doğrudan Gemini Vision contact sheet'ine göndermektedir. `_VISION_SYSTEM_INSTRUCTION` içinde `primary_domain` (`hobby_tech`, `pet_wildlife`, `travel` vb.) ve `tags` üretilse de, kullanıcının `config.yaml` dosyasında tanımlayabileceği özel nesne izleme listeleri (ör. `watch_objects: ["guitar", "road bike", "mirrorless camera", "espresso machine"]`) bulunmamaktadır.
- `src/contact_sheet.py` içindeki yerel ön filtreleme (`compute_laplacian_sharpness`, `compute_ui_flatness_ratio`) halihazırda sıfır-token CPU katmanı olarak çalışmaktadır. `YOLO-World` (ONNX veya PyTorch/Ultralytics) bu yerel katmanın doğal devamı olarak konumlandırılabilir.

### 1.3 Uygulanabilir Geliştirme Önerileri

- **Kullanıcı Tanımlı Nesne Sözlüğü (Zero-Token Pre-Tagger):** `config.yaml` altına `local_detection.target_objects` listesi eklenerek `YOLO-World` ile tek geçişli ön tarama yapılabilir. Metin gömmeleri (text embeddings) başlangıçta bir kez derlenip önbelleğe alındığında, fotoğraf başına ek VLM token maliyeti olmadan `detected_objects` (sınıf, güven skoru, normalize `[x1, y1, x2, y2]` kutu) SQLite veritabanına yazılabilir.
- **İpucu Zenginleştirme (Prompt Hint Injection):** Yerel tespit sonuçları `_hint_for_row()` aracılığıyla `analyze_contact_sheet()` istemine enjekte edilerek Gemini Vision'ın küçük veya belirsiz nesneleri gözden kaçırması engellenebilir.

---

## 2. Örnek Düzeyinde Kişisel Nesne ve Evcil Hayvan Tanıma (Instance-Level Recognition)

### 2.1 Literatür ve Teknik Bulgular

Sınıf düzeyinde tespit ("köpek", "araba", "sırt çantası") ile **örnek düzeyinde tanıma ("benim köpeğim", "benim arabam", "benim sırt çantam")** arasında temel bir temsil farkı vardır. Kişisel fotoğraf arşivlerinde aynı nesne yıllar içinde farklı ışık, açı, mevsim ve arka planlarda görünür. Akademik literatür bu problemi iki ana eksende çözer:

1. **Kişiselleştirilmiş Çok Modelli Dil Modelleri (Personalized VLMs):**
   - **MyVLM (Alaluf vd., ECCV 2024 — arXiv:2403.14599):** Önceden eğitilmiş VLM'leri kullanıcıya özel kavramlarla donatmak için dışsal kavram doğrulama başlıkları (concept heads) ve ara özellik uzayında öğrenilebilir kavram gömmeleri (concept embeddings) ekler. Model önce hedefin görüntüde olup olmadığını doğrular, ardından metin üretimini o özel kavrama koşullandırır.
   - **Yo'LLaVA (Nguyen vd., 2024 — arXiv:2406.09400):** LLaVA mimarisi üzerinde az sayıda örnek görüntüden (few-shot) kişiselleştirilmiş özneyi öğrenilebilir gizli belirteçlere (latent soft prompts, ör. `<sks>`) sıkıştırır. Böylece VLM, belirli bir evcil hayvan, kişi veya kişisel eşya hakkında doğal dilde akıl yürütebilir.
   - **PerVA ve R2P (Das vd., 2025 — arXiv:2503.18623):** *Personal Concepts with Visual Ambiguity* (**PerVA**) kıyaslaması, görsel olarak birbirine çok benzeyen kişisel nesneleri (ör. farklı durumlardaki kıyafetler, şişeler, aksesuarlar; katlanmış vs. asılı tişörtler, değişen aydınlatma) test etmek üzere tasarlanmıştır. Aynı çalışmada sunulan **R2P (Retrieval and Reasoning for Personalization)** çerçevesi ise model ağırlıklarını hiç güncellemeden (training-free) her örnek için ayırt edici metinsel/görsel **"kavram parmak izleri" (concept fingerprints)** çıkarır ve geri getirme + zincirleme akıl yürütme ile örnek eşleştirme yapar.

2. **Hafif DINOv2 / Re-ID Kırpma Gömme Uzayı (Training-Free Exemplar Matching):**
   - **DINOv2 (Oquab vd., TMLR 2024 — arXiv:2304.07193):** Öz-denetimli (self-supervised) ViT özellikleri, metin denetimli CLIP/SigLIP özelliklerinin aksine **ince taneli doku, geometrik yapı ve örnek düzeyinde görsel kimlik** bilgisini çok daha güçlü korur. OVD ile kırpılmış bir ROI (ör. yalnızca köpeğin veya arabanın kırpılmış kutusu) `DINOv2` ile vektörleştirildiğinde, arka plan gürültüsü elenir ve kosinüs benzerliği üzerinden yıllar arası örnek geri getirme (instance retrieval) yapılabilir.
   - **MegaDescriptor / WildlifeDatasets (Čermák vd., WACV 2024 — arXiv:2311.09118):** Özellikle bireysel hayvan yeniden tanıma (individual animal Re-ID) için geliştirilmiş `DINOv2`/Swin tabanlı temel modellerdir. Tür veya ırk sınıflandırmasının ötesine geçip kürk deseni, yüz yapısı ve lekeler üzerinden bireysel hayvan kimliğini genel amaçlı CLIP ve DINOv2'den daha yüksek doğrulukla eşleştirir.

#### Örnek Düzeyinde Kişisel Tanıma Yaklaşımları Karşılaştırması

| Yaklaşım | Eğitim / İnce Ayar Gereksinimi | Arka Plan Dayanımı | Yıllar Arası Ölçeklenebilirlik | Mevcut Mimariye Entegrasyon Maliyeti |
| :--- | :--- | :--- | :--- | :--- |
| **MyVLM** (`2403.14599`) | Kavram başına hafif optimizasyon + sınıflandırıcı başlık | Orta (harici kafa ile) | Orta | Yüksek (yerel VLM ağırlık/kafa yönetimi gerekir) |
| **Yo'LLaVA** (`2406.09400`) | Kavram başına soft-prompt eğitimi | Orta | Orta | Yüksek (yerel LLaVA çıkarımı gerekir) |
| **R2P / PerVA** (`2503.18623`) | **Eğitimsiz (Training-free)** — kavram parmak izi | Yüksek (akıl yürütme ile) | Yüksek | Düşük–Orta (Gemini / VLM metin-görsel parmak izi ile uyumlu) |
| **OVD Kırpma + DINOv2 / MegaDescriptor** (`2304.07193`, `2311.09118`) | **Eğitimsiz (Zero-shot embedding)** | **Çok Yüksek** (arka plan kırpılarak atılır) | **Çok Yüksek** (vektör veritabanı / kosinüs benzerliği) | **Çok Düşük** (sıfır API token, tam yerel) |

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` dosyasında `privacy.pet_cluster_names: []` alanı halihazırda mevcuttur ve `src/auth_and_scraper.py` içinde `db.upsert_people_clusters(clusters, pet_names=config.privacy.pet_cluster_names)` çağrısına bağlanmaktadır. Ancak Google Fotoğraflar'ın sunucu tarafı yüz/evcil hayvan kümelemesi (`enable_people_sync: false` varsayılan olduğunda veya belirli nesneler/arabalar/ekipmanlar söz konusu olduğunda) kişisel eşyaları kapsamaz ve evcil hayvanları yandan/arkadan çekilmiş karelerde kaçırabilir.
- Mevcut embedding altyapımız (`gemini-embedding-001` veya Ollama `bge-m3`) sahne ve metin benzerliği içindir; örnek düzeyinde görsel kimlik (Re-ID) için kırpılmış nesne vektörleri saklanmamaktadır.

### 2.3 Uygulanabilir Geliştirme Önerileri

- **Kişisel Örnek Referans Bankası (Exemplar Crop Bank):** Kullanıcının belirlediği 3–5 referans fotoğraf üzerinden OVD (`YOLO-World` veya `Grounding DINO`) ile ilgili özne (ör. `pet_cluster_names` içindeki köpek veya kullanıcının arabası/sırt çantası) kırpılır, `DINOv2` (veya evcil hayvanlar için `MegaDescriptor`) ile normalize edilmiş vektör çıkarılır ve ortalama prototip vektörü (centroid) kaydedilir.
- **R2P Tarzı Ayırt Edici Parmak İzi Doğrulaması:** Görsel benzerlik sınırda kaldığında (ör. PerVA benzeri görsel belirsizlik durumları: aynı renkte başka bir araba veya benzer ırkta başka bir köpek), referans kırpma ile aday kırpma yan yana getirilip ayırt edici özellikler (plaka/jant detayı, tasma, kürk lekesi) üzerinden Gemini'ye yalnızca tekil doğrulama sorulabilir.

---

## 3. İnce Taneli Mikro-Taksonomi Yönlendirme ve İlgi Alanı (ROI) Kırpma

### 3.1 Literatür ve Teknik Bulgular

Çok modelli büyük dil modellerinin (MLLM) yüksek çözünürlüklü veya kalabalık sahnelerdeki küçük nesnelerde neden başarısız olduğu son iki yılda kapsamlı biçimde ölçülmüştür:

1. **Küçük Nesne Körlüğü ve Otomatik ROI Kırpma (Zoom-In):**
   - **ViCrop (Zhang vd., 2023 — arXiv:2310.16033; ICLR 2025 devamı — arXiv:2502.17422):** Standart VLM'lerde girdi görseli sabit düşük çözünürlüğe ölçeklendiğinde, küçük nesneler ve ince metinler üzerindeki doğrulukta **%46'ya varan düşüşler** gözlemlenmiştir. Yazarlar, hedef bölgeyi (ROI) otomatik tespit edip kırparak modele geri beslemenin (eğitimsiz / training-free) bu kaybı büyük ölçüde telafi ettiğini göstermiştir.
   - **V\* ve SEAL (Wu & Xie, CVPR 2024 — arXiv:2312.14135):** Tüm görüntünün çözünürlüğünü artırmanın getirdiği karesel token maliyetini önlemek için LLM güdümlü görsel arama (**V\***) mekanizmasını ve **SEAL (Show, Search, and Tell)** meta-mimarisini önerir. Model, yüksek çözünürlüklü görüntüde bağlamsal ipuçlarını izleyerek ilgili ROI'ye odaklanır (zoom-in).
   - **ZoomEye (2024 — arXiv:2411.16044):** Yüksek çözünürlüklü görüntüleri hiyerarşik bir ağaç yapısı olarak ele alır ve eğitimsiz (training-free) ağaç aramasıyla kökten (genel sahne) yapraklara (yakınlaştırılmış ROI kırpmaları) inerek küçük görsel ayrıntıları yakalar.
   - **SAHI — Slicing Aided Hyper Inference (Akyon vd., ICIP 2022 — arXiv:2202.06934):** Yüksek çözünürlüklü geniş açılı görüntülerde (ör. manzara veya grup fotoğrafları) küçük nesneleri kaçırmamak için görüntüyü örtüşen parçalara (overlapping slices) bölüp yerel tespit ediciyi her dilimde çalıştıran ve kutuları NMS ile birleştiren standart üretim yöntemidir.

2. **Yerel Mikro-Taksonomi Yönlendirme (FGVC Routing):**
   - Bir ROI kırpıldıktan sonra, her ince taneli ayrım için bulut VLM'e gitmek gerekmez. Kontrastif ve hiyerarşik görme temel modelleri sıfır-token yerel mikro-taksonomi yönlendiricisi olarak çalışabilir:
   - **SigLIP (Zhai vd., ICCV 2023 — arXiv:2303.15343):** Softmax yerine ikili sigmoid kaybıyla eğitilen görüntü-metin modeli, kırpılmış ROI üzerinde hızlı ve kalibre edilebilir sıfır-atış alt-kategori puanlaması sağlar (ör. `elektronik cihaz` → `akustik gitar` vs. `elektro gitar` vs. `bas gitar`).
   - **BioCLIP (Stevens vd., CVPR 2024 — arXiv:2311.18803):** *TreeOfLife-10M* veri kümesi üzerinde eğitilmiş olup özellikle bitki, hayvan, kuş ve böcek fotoğraflarında tür/cins düzeyinde hiyerarşik biyolojik taksonomi sınıflandırmasını yerel olarak çözer.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

- `src/contact_sheet.py` içindeki `build_contact_sheet()` fonksiyonu her fotoğrafı `cell_size: int = 384` piksel kare hücrelere `ImageOps.pad` ile yerleştirir. Varsayılan `3×3` ızgara (`grid_rows: 3`, `grid_cols: 3`) tek bir JPEG içinde 9 fotoğrafı paketler.
- `config.yaml` içinde indirilen kaynak küçük resimler `thumbnail_size_param: "w512-h512-no"` boyutundadır. Geniş açılı bir fotoğrafta görüntünün yalnızca %5'ini kaplayan bir nesne, `384×384` hücre içinde yaklaşık `~85×85` piksellik bir alana sıkışır; bu da **ViCrop** çalışmasında belgelenen küçük nesne algı kaybının doğrudan karşılığıdır.
- `src/vision_analyzer.py` satır `1041–1056` arasında halihazırda bir **tekil yeniden doğrulama kancası** (`needs_reverify = cell_res is None or cell_res.confidence < config.vision.low_confidence_threshold`) ve `analyze_single_photo()` mevcuttur. Ancak bu kanca yalnızca tam küçük resmi `single_image_resolution: "LOW"` ile tekrar gönderir; yani arka plandaki küçük bir nesneyi büyütüp kırpan bir ROI aşaması yoktur.

### 3.3 Uygulanabilir Geliştirme Önerileri

- **ROI Kırpma Destekli Çift Görünümlü Doğrulama (Global + Crop Re-verify):** `needs_reverify` tetiklendiğinde veya yerel OVD küçük ama yüksek güvenilirlikli bir nesne kutusu (`kutu alanı / görüntü alanı < 0.08`) bulduğunda, `analyze_single_photo()` çağrısına tam karenin yanında **kırpılmış + büyütülmüş ROI** görüntüsü de eklenmelidir. Gerekirse `thumbnail_size_param` yalnızca bu seçili kareler için `w1024-h1024-no` veya `w1600-h1600-no` olarak yeniden çekilip ROI kesilmelidir.
- **Kademeli Mikro-Taksonomi Yönlendiricisi:** `primary_domain` değeri `pet_wildlife` veya `nature` olan karelerde kırpılmış özne `BioCLIP`'e; `hobby_tech` veya `food_cafe` gibi alanlarda ince alt-etiketleme gerektiğinde `SigLIP`'e yönlendirilerek sıfır API tokenıyla alt-albüm etiketleri (`tags` / `activity_label`) zenginleştirilebilir.

---

## 4. Önceliklendirilmiş Geliştirme Yol Haritası (P0 / P1 / P2)

| Öncelik | Bileşen | Teknik Kapsam | Kod Tabanı Hedefi | Beklenen Etki |
| :--- | :--- | :--- | :--- | :--- |
| **P0** | **ROI Kırpmalı Tekil Yeniden Doğrulama** | Düşük güvenli (`< 0.65`) veya küçük nesne adayı karelerde yüksek çözünürlüklü kırpma (ViCrop / V\* ilkesi) ekleyip `analyze_single_photo()` kalitesini artırma; `single_image_resolution` ayarını bu karelerde esnetme. | `src/vision_analyzer.py`, `src/contact_sheet.py`, `config.yaml` | Geniş açılı çekimlerde küçük nesne ve detay kaçırma oranında belirgin düşüş; sıfır ek model bağımlılığı. |
| **P1** | **Yerel Sıfır-Token OVD Ön Tarama (`YOLO-World`)** | `config.yaml` içindeki kullanıcı tanımlı nesne listesini (`target_objects`) ONNX/Ultralytics `YOLO-World` ile yerel olarak tarama, kutuları SQLite'a kaydetme ve `_hint_for_row()` içine ipucu olarak verme. | `src/config.py`, `src/database.py`, `src/vision_analyzer.py` | Özel nesne albümlerinde (araba, gitar, bisiklet, kamera) yüksek yakalama oranı ve düşük VLM maliyeti. |
| **P1** | **DINOv2 / MegaDescriptor ile Örnek Düzeyi (Instance) Tanıma** | `privacy.pet_cluster_names` ve kullanıcı eşyaları için OVD kırpmaları üzerinden `DINOv2` / `MegaDescriptor` prototip vektörleri çıkararak yıllar arası örnek eşleştirme (Re-ID) + sınırda kalanlarda R2P parmak izi doğrulaması. | `src/auth_and_scraper.py`, `src/database.py`, `config.yaml` | "Benim köpeğim" / "Benim arabam" gibi tekil varlıkların yıllar boyunca tutarlı kümelenmesi. |
| **P2** | **Mikro-Taksonomi Yönlendirme (`SigLIP` / `BioCLIP`) + `SAHI` Dilimleme** | `pet_wildlife` / `nature` kırpmalarını `BioCLIP` ile tür düzeyinde etiketleme; çok yüksek çözünürlüklü manzara/kalabalık karelerde opsiyonel `SAHI` dilimli tarama veya `Florence-2` birleşik yerel OCR+OVD hattı. | `src/vision_analyzer.py`, yeni yerel sınıflandırıcı modülü | Sıfır bulut tokenıyla ince taneli alt-albüm taksonomisi ve nadir nesne geri kazanımı. |

---

## Kaynaklar ve Referanslar

| Başlık / Çalışma | Yazarlar / Kurum & Yıl | Temel Katkı | Bağlantı |
| :--- | :--- | :--- | :--- |
| *Grounding DINO: Marrying DINO with Grounded Pre-Training for Open-Set Object Detection* | Liu vd., ECCV 2024 | Üç aşamalı çapraz modaliteli füzyon ile açık küme nesne tespiti ve ifade topraklama | https://arxiv.org/abs/2303.05499 |
| *Grounding DINO 1.5: Advance the Edge of Open-Set Object Detection* | Ren vd., 2024 | Yüksek kapasiteli açık küme tespit ve ölçekleme | https://arxiv.org/abs/2405.10300 |
| *YOLO-World: Real-Time Open-Vocabulary Object Detection* | Cheng vd., CVPR 2024 | RepVL-PAN ile gerçek zamanlı (52 FPS, 35,4 AP LVIS `minival`) açık kelime tespiti | https://arxiv.org/abs/2401.17270 |
| *Scaling Open-Vocabulary Object Detection (OWLv2)* | Minderer vd., NeurIPS 2023 | OWL-ST öz-eğitimi ile LVIS nadir sınıflarında (39,0–44,6+ AP) güçlü genelleme | https://arxiv.org/abs/2306.09683 |
| *Florence-2: Advancing a Unified Representation for a Variety of Vision Tasks* | Xiao vd., CVPR 2024 | FLD-5B üzerinde 0,23B/0,77B tek modelle OVD, grounding, OCR ve betimleme | https://arxiv.org/abs/2311.06242 |
| *MyVLM: Personalizing VLMs for User-Specific Queries* | Alaluf vd., ECCV 2024 | Kavram doğrulama başlıkları ve kavram gömmeleriyle VLM kişiselleştirme | https://arxiv.org/abs/2403.14599 |
| *Yo'LLaVA: Your Personalized Language and Vision Assistant* | Nguyen vd., 2024 | Az örnekli öğrenilebilir gizli belirteçlerle (soft prompts) kişisel nesne tanıma | https://arxiv.org/abs/2406.09400 |
| *Training-Free Personalization via Retrieval and Reasoning on Fingerprints (R2P & PerVA)* | Das vd., 2025 | Görsel belirsizlik içeren PerVA veri kümesi ve eğitimsiz kavram parmak izi eşleştirme | https://arxiv.org/abs/2503.18623 |
| *DINOv2: Learning Robust Visual Features without Supervision* | Oquab vd., TMLR 2024 | İnce taneli örnek geri getirme ve görsel kimlik için öz-denetimli ViT özellikleri | https://arxiv.org/abs/2304.07193 |
| *WildlifeDatasets: An Open-Source Toolkit for Animal Re-Identification (MegaDescriptor)* | Čermák vd., WACV 2024 | Bireysel hayvan/evcil hayvan Re-ID için özelleşmiş temel gömme modeli | https://arxiv.org/abs/2311.09118 |
| *V\*: Guided Visual Search as a Core Mechanism in Multimodal LLMs (SEAL)* | Wu & Xie, CVPR 2024 | Yüksek çözünürlüklü görüntülerde LLM güdümlü görsel arama ve dinamik ROI yakınlaştırma | https://arxiv.org/abs/2312.14135 |
| *Towards Perceiving Small Visual Details in Zero-shot VQA with Multimodal LLMs (ViCrop)* | Zhang vd., 2023 (ICLR 2025 devamı) | Küçük nesne algı kaybının (%46'ya varan düşüş) eğitimsiz ROI kırpmayla giderilmesi | https://arxiv.org/abs/2310.16033 |
| *MLLMs Know Where to Look: Training-free Perception of Small Visual Details* | Zhang vd., ICLR 2025 | MLLM içsel dikkat/gradyan haritalarıyla eğitimsiz küçük detay kırpma | https://arxiv.org/abs/2502.17422 |
| *ZoomEye: Enhancing Multimodal LLMs with Human-Like Zooming Capabilities* | 2024 | Ağaç tabanlı hiyerarşik görüntü keşfi ile eğitimsiz zoom-in ROI çıkarımı | https://arxiv.org/abs/2411.16044 |
| *Slicing Aided Hyper Inference and Fine-tuning for Small Object Detection (SAHI)* | Akyon vd., ICIP 2022 | Yüksek çözünürlüklü kareleri örtüşen dilimlere bölerek küçük nesne tespiti | https://arxiv.org/abs/2202.06934 |
| *Sigmoid Loss for Language Image Pre-Training (SigLIP)* | Zhai vd., ICCV 2023 | İkili sigmoid kaybıyla kalibre edilmiş sıfır-atış görüntü-metin sınıflandırması | https://arxiv.org/abs/2303.15343 |
| *BioCLIP: A Vision Foundation Model for the Tree of Life* | Stevens vd., CVPR 2024 | TreeOfLife-10M üzerinde eğitilmiş hiyerarşik biyolojik mikro-taksonomi modeli | https://arxiv.org/abs/2311.18803 |
