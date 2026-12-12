# 46 — Kompozisyon Skoru, Estetik Değerlendirme ve Akıllı Kırpma (Saliency, Contact-Sheet ve Odak Noktası Metadata)

> **Domain:** 46 · **Odak:** Belirginlik güdümlü akıllı kırpma (*saliency-guided smart cropping*), VLM contact-sheet ön-işleme stratejileri (*letterboxing* vs. *center-crop* vs. *saliency-crop*) ve web galerilerinde CSS `object-position` odak noktası (`focal_x`, `focal_y`) entegrasyonu.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Belirginlik Güdümlü Akıllı Kırpma ve En-Boy Oranı Yeniden Hedefleme (*Aspect-Ratio Retargeting*)

Fotoğraf galerilerinde farklı en-boy oranlarına sahip görselleri (ör. `16:9` yatay manzara, `9:16` dikey portre, `4:3` standart çekim) tek tip `1:1` kare kartlara veya albüm kapaklarına sığdırırken körü körüne merkezden kırpmak (*center-crop*), kadraj kenarındaki yüzleri, başları veya ana özneyi kesme riski taşır. Literatür ve endüstri çözümleri bu problemi üç ana katmanda çözer:

1. **Klasik Sezgisel ve Frekans Tabanlı Yöntemler (CPU Dostu, Sıfır DL Bağımlılığı):**
   - **Spectral Residual Saliency (Hou & Zhang, CVPR 2007):** Görüntüyü Fourier dönüşümüyle frekans uzayına taşır; log-spektrum ile düzleştirilmiş (*smoothed*) log-spektrum arasındaki farkı (*spectral residual*) hesaplayarak uzamsal belirginlik (*saliency*) haritası çıkarır. Ağır sinir ağları olmadan "proto-nesneleri" ve yüksek kontrastlı ilgi bölgelerini milisaniyeler içinde işaretler.
   - **`smartcrop.js` (Jonas Wagner) ve `smartcrop.py`:** Aday kırpma pencerelerini kayan pencere (*sliding window*) ile tarar ve her pencereyi üç temel görsel sinyale göre puanlar: (a) **Laplace kenar tespiti** (detay yoğunluğu), (b) **ten rengi tespiti** (yüz/insan önceliği) ve (c) **yüksek doygunluk (*saturation*)** bölgeleri. Buna ek olarak **Üçler Kuralı (*Rule of Thirds*)** ağırlık maskesi uygular. `smartcrop.py` bu yaklaşımın Python portudur; ancak semantik bağlamı anlamadığı için düşük seviyeli renk/kenar gürültüsüne kanabilir.

2. **Derin Öğrenme Tabanlı Belirginlik ve Segmentasyon Modelleri:**
   - **U²-Net (Qin et al., *Pattern Recognition* 2020, arXiv:2005.09007):** İki seviyeli iç içe geçmiş U-yapısı (*Residual U-blocks — RSU*) kullanan, ağır ImageNet sınıflandırma omurgalarına ihtiyaç duymayan bir **Salient Object Detection (SOD)** mimarisidir. Piksel hassasiyetinde belirgin nesne maskesi üreterek arka planı ana özneden ayırır; arka plan kaldırma (`rembg`) ve akıllı kırpma hatlarında standart referanslardan biridir.
   - **FastSAM (Zhao et al., arXiv:2306.12156, 2023):** Meta'nın Segment Anything Model (SAM) yaklaşımını standart bir CNN tabanlı örnek segmentasyon (*instance segmentation*) problemine dönüştürerek SAM ile kıyaslanabilir maske kalitesini çok daha yüksek hızda (gerçek zamanlıya yakın) sunar. Büyük veri setlerinde ön-filtreleme ve özne sınırlayıcı kutu (*bounding box*) çıkarımı için uygundur.

3. **Estetik Puanlama ve Kompozisyon Farkındalıklı Kırpma (*Aesthetic & Composition-Aware Cropping*):**
   - **NIMA — Neural Image Assessment (Talebi & Milanfar, Google Research, IEEE TIP 2018, arXiv:1709.05424):** Tek bir ortalama puan yerine, AVA veri seti üzerinde eğitilmiş bir CNN aracılığıyla insan estetik puanlarının **olasılık dağılımını** tahmin eder. Burst gruplarında teknik keskinliğin yanında estetik tercih sıralaması yapmak için kullanılır.
   - **GAIC — Grid Anchor based Image Cropping (Zeng et al., CVPR 2019 / TPAMI 2020, arXiv:1904.04441):** Kısıtsız kırpma arama uzayını önceden tanımlı bir ızgara çapa (*grid anchor*) uzayına indirgeyerek içerik koruma ve kompozisyon kalitesini verimli şekilde puanlar.
   - **CACNet — Composing Photos Like a Photographer (Hong et al., CVPR 2021, arXiv:2103.09509):** Basit belirginlik kırpmalarının aksine fotoğrafçılık kompozisyon kurallarını (üçler kuralı, denge, yapısal yerleşim) doğrudan modelleyerek estetik açıdan en güçlü kırpma penceresini tahmin eder.

4. **Platform Düzeyi Akıllı Kırpma (Apple & Google):**
   - **Apple Vision (`VNGenerateAttentionBasedSaliencyImageRequest`):** İnsan göz izleme (*eye-tracking*) verileriyle eğitilmiş dikkat tabanlı belirginlik haritası (`heatMap`) ve normalize koordinatlı (`[0.0, 1.0]`, sol-alt orijinli) `salientObjects` sınırlayıcı kutuları döndürür.
   - **Google Photos / `lh3.googleusercontent.com` Dinamik Parametreleri:** Google medya CDN'i URL sonuna eklenen parametrelerle sunucu tarafında akıllı kırpma destekler:
     - `=w512-h512-no`: Oranı koruyarak en-boy sınırına sığdırır, büyütme (*upscale*) yapmaz.
     - `=w512-h512-c`: Sabit merkezden kırpma (*center-crop*) uygular.
     - `=w512-h512-p` (veya `-pf` / `-pp` / `-n`): Yüz tespiti ve odak bölgesi tabanlı akıllı kırpma (*smart/focal crop*) uygular.

---

### 1.2. Contact-Sheet Ön-İşleme: *Letterboxing* vs. *Center-Crop* vs. *Saliency-Crop* ve VLM Başarımı

Vision-Language Model (VLM) sistemlerinde görsellerin modele nasıl beslendiği — özellikle `3×3` gibi birleşik **contact-sheet** ızgaralarında — tanıma doğruluğunu, OCR performansını ve belirteç (*token*) verimliliğini doğrudan etkiler:

| Ön-İşleme Yöntemi | Görüş Alanı (FOV) | Uzamsal Bütünlük / Nesne Kaybı | Token Verimliliği ve Dağılım Kayması | En Uygun Kullanım Alanı |
| :--- | :--- | :--- | :--- | :--- |
| **Letterboxing (Padding)** | **%100 Korunur** | Kenardaki nesneler, metinler ve sahne bağlamı kesilmez. | Düşük-Orta: Dolgu pikselleri (siyah/gri/beyaz) sabit yama (*patch*) ızgarasında "ölü piksel" olarak attention ağırlıklarını seyreltebilir ve çözünürlüğü küçültür. | **VLM Contact-Sheet (`3×3`)**, OCR, belge/ekran görüntüsü ayrımı, sahne sınıflandırma. |
| **Center-Crop** | **Kayıplı** | Çevresel (*peripheral*) nesneler, grup fotoğraflarındaki yan kişiler ve kenar yazıları silinir. | Yüksek: Tüm pikseller gerçek görüntü verisidir (ViT/CLIP ön-eğitim dağılımıyla uyumlu). | Tekil, merkezlenmiş nesne sınıflandırma (ImageNet tarzı). |
| **Saliency / Smart-Crop** | **Kısmi (Özne Odaklı)** | Ana özneyi/yüzü korur ancak arka plan bağlamını (ör. plaj mı, ofis mi) kısmen kesebilir. | Yüksek: Ölü dolgu pikseli olmadan ana özneye maksimum piksel bütçesi ayırır. | **UI Galeri Kartları (`1:1`)**, albüm kapakları, kişi/portre önizlemeleri. |
| **Esnetme (*Squishing*)** | %100 | **Yüksek Bozulma:** Daireler elipse, yüzler ve metinler bozuk geometriye döner; OCR ve ince algıyı bozar. | Yüksek ancak geometrik hata üretir. | Kullanılmamalıdır. |

**Modern VLM ve Gemini Vision Bulguları:**
- **IG-VLM (arXiv:2403.18406):** Birden fazla kareyi tek bir birleşik görüntü ızgarasına (*contact sheet*) yerleştirmenin VLM'lerde sıfır-atışlı (*zero-shot*) çoklu-kare muhakemesini mümkün kıldığını, ancak ızgara yoğunluğu arttıkça **hücre yerelleştirme hatası (*cell localization error*)** ve **çözünürlük darboğazı** oluştuğunu gösterir.
- **LLaVA-NeXT AnyRes & Qwen2-VL Dinamik Çözünürlük:** Sabit kare ViT encoders (`336×336`, `448×448`) kaynaklı dolgu/kırpma ödünleşimini aşmak için LLaVA-NeXT adaptif alt-kırpma (*AnyRes*) kullanırken, Qwen2-VL **M-RoPE** (*Multimodal Rotary Position Embedding*) ile doğal en-boy oranını değişken token sayısına eşler.
- **Gemini API Görsel Döşeme (*Image Tiling*) ve `media_resolution`:** Gemini modelleri görselleri **$768×768$ piksel karolara (*tiles*)** bölerek her karo için yaklaşık **258 token** tüketir (tek boyutu ≤384 px olan küçük görseller tek temel birim olarak işlenir). Contact-sheet üzerinde aşırı agresif *letterboxing* yapmak, hücre içi gerçek fotoğraf alanını daraltarak ince detayların (ör. fiş/fatura metni, uzaktaki yüz ifadesi) okunmasını zorlaştırır; öte yandan *center-crop* yapmak da kenardaki kişiyi veya UI öğesini tamamen yok ederek VLM'in yanlış albüm veya yanlış kategori atamasına yol açar.

> **Kritik Sonuç:** VLM contact-sheet (`3×3`) sınıflandırmasında **letterboxing (`ImageOps.pad`)** tercih edilmelidir çünkü sahne bağlamını ve kenar nesnelerini %100 korur; ancak `lh3` kaynak görseli indirirken zaten `1:1` zorlanmış kırpma (`-c`) yerine orantılı (`-no`) URL kullanmak çift kırpma kaybını önler. Web UI galeri kartlarında ise dolgu çubukları estetiği bozduğu için **saliency-guided `object-position`** destekli `object-fit: cover` kullanılmalıdır.

---

### 1.3. Duyarlı (*Responsive*) Web Fotoğraf Izgaralarında CSS `object-position` ve Odak Noktası Metadata'sı

Kare (`aspect-ratio: 1 / 1`) veya *masonry* fotoğraf kartlarında `object-fit: cover` kullanıldığında tarayıcı varsayılan olarak `object-position: 50% 50%` uygular. Bu durum dikey portrelerde kişinin başının üstünü veya yatay grup fotoğraflarında kenardaki özneyi kesebilir.

1. **MDN CSS `object-position` Yüzde Matematiği:**
   `object-position: X% Y%` değeri, görselin kendi genişliğinin `%X` noktasını kapsayıcı kutunun `%X` noktasıyla hizalar. Piksel cinsinden kaydırma (*offset*) $O$ şu formülle hesaplanır:
   $$O = (\text{Container\_Size} - \text{Content\_Size}) \times \left(\frac{P}{100}\right)$$
   - `cover` modunda taşan eksende $\text{Content\_Size} > \text{Container\_Size}$ olduğundan fark negatiftir: `0%` sol/üst kenarı, `50%` tam ortayı, `100%` sağ/alt kenarı sabitler.

2. **Standart Odak Noktası Metadata Şemaları:**
   - **XMP / MWG Regions (`mwg-rs`):** Adobe ve Metadata Working Group standardı, odak noktalarını veya yüz kutularını normalize `[0.0, 1.0]` koordinat uzayında (`stArea:x`, `stArea:y`, `stArea:w`, `stArea:h`, `stArea:unit="normalized"`, `mwg-rs:Type="Focus" | "Face"`) saklar.
   - **CDN Eşlemeleri (Imgix & Cloudinary):** Imgix `fit=crop&crop=focalpoint&fp-x=0.35&fp-y=0.20` parametreleri veya Cloudinary `g_auto:subject` / bölge koordinatları doğrudan CSS `object-position: 35% 20%` karşılığına sahiptir.

3. **CSS Custom Properties ile Sıfır Ek İstekli Dinamik Hizalama:**
   Veritabanında saklanan normalize `(focal_x, focal_y)` ∈ `[0.0, 1.0]` değerleri HTML/JS render aşamasında CSS değişkenlerine bağlanır:
   ```css
   .photo-frame img {
     width: 100%;
     height: 100%;
     object-fit: cover;
     object-position: var(--fx, 50%) var(--fy, 50%);
   }
   ```
   Bu sayede ek bir kırpılmış thumbnail dosyası üretmeden aynı `img_src` hem kare kartta odak noktasına göre hizalanır, hem de lightbox içinde `object-fit: contain` ile tam kadraj görüntülenir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Projede bu alanla doğrudan ilişkili üç kritik nokta tespit edilmiştir:

1. **`src/contact_sheet.py` — `build_sized_thumbnail_url` (Satır 18–24):**
   - Varsayılan `size_param: str = "w512-h512-no"` kullanılıyor. `-no` parametresi en-boy oranını koruyarak büyütme yapmadan en fazla 512 px boyutunda thumbnail indiriyor; bu VLM için kenar kaybını önlemesi açısından doğrudur. Ancak UI albüm kapağı veya avatar/kişi kartı için `-p` (Google Photos akıllı/yüz kırpması) seçeneği henüz değerlendirilmiyor.

2. **`src/contact_sheet.py` — `build_contact_sheet` (Satır 250–326) ve `build_album_sample_sheet` (Satır 329–385):**
   - `build_contact_sheet` varsayılan olarak `3×3` ızgara, `cell_size: int = 384`, `header_height: int = 34`, `gutter: int = 8` kullanıyor. Toplam tuval boyutu $1184 \times 1286$ px oluyor; bu da Gemini Vision'ın $768×768$ karo sisteminde $2 \times 2 = 4$ karoya karşılık geliyor (~1032 token bütçesiyle 9 fotoğrafı tek istekte işleyerek yüksek maliyet verimliliği sağlıyor).
   - Hücre içi yerleştirmede `ImageOps.pad(img.convert("RGB"), (cell_size, cell_size), color=(38, 42, 52))` ile **koyu nötr dolgu (*letterboxing*)** uygulanıyor. Dolgu rengi `(38, 42, 52)` tuval arka planı `(20, 24, 33)` ile uyumlu olduğu için kenar artefaktını azaltıyor; ancak aşırı panoramik (`21:9` veya uzun ekran görüntüsü) görsellerde hücre yüksekliğinin yarısından fazlası dolguya gidiyor.
   - `build_album_sample_sheet` içinde ise `thumb_size: int = 224` ile yine `ImageOps.pad(..., color=(38, 42, 52))` kullanılıyor.

3. **`src/templates/preview.css` (Satır 610–649) ve `src/templates/preview.js` (Satır 978–989):**
   - `.photo-grid` duyarlı ızgarası `.photo-frame { aspect-ratio: 1 / 1; }` ile tüm kartları kareye zorluyor.
   - `.photo-frame img` kuralı `object-fit: cover;` kullanıyor ancak **`object-position` tanımlı değil** (tarayıcı varsayılanı `50% 50%` uygulanıyor). `preview.js` içinde `img.src = it.img_src;` ataması yapılırken herhangi bir `focal_x` / `focal_y` veya `style.objectPosition` bilgisi bağlanmıyor. Bu nedenle dikey portrelerde veya öznesi kenarda olan yatay fotoğraflarda galeri kartı yüz/baş kesmesi yaşayabiliyor.

---

## 3. P0 / P1 / P2 Önerileri

| Öncelik | Aksiyon | Teknik Gerekçe ve Beklenen Etki | İlgili Dosyalar |
| :--- | :--- | :--- | :--- |
| **P0** | **Galeri Kartlarında `focal_x` / `focal_y` CSS `object-position` Desteği** | Thumbnail indirme/tarama sırasında hafif belirginlik merkezi (veya yüz merkezi / Spectral Residual ağırlık merkezi) hesaplanıp DB'de `[0.0, 1.0]` normalize `(focal_x, focal_y)` olarak saklanmalı; `preview.js` içinde `--fx` / `--fy` olarak bağlanıp `preview.css` tarafında `object-position: var(--fx, 50%) var(--fy, 50%);` uygulanmalıdır. Ek disk alanı gerektirmez, dikey portrelerde baş kesilmesini engeller. | `src/templates/preview.css`, `src/templates/preview.js`, veritabanı şeması |
| **P1** | **Contact-Sheet İçin Adaptif Dolgu vs. Hafif Akıllı Kırpma Eşiği** | Aşırı en-boy oranına (`aspect > 2.2` veya `< 0.45`) sahip görsellerde `ImageOps.pad` hücre alanının >%55'ini ölü dolguya dönüştürür. Belirli bir eşikten sonra (ör. `aspect > 2.5`) `letterbox` yerine belirginlik merkezli `1.5:1` / `2:1` sınırlandırılmış akıllı kırpma (*constrained smart crop*) veya belge/ekran görüntüsü tespiti (`compute_ui_flatness_ratio` yüksekse `pad` zorunlu) uygulanarak VLM hücre içi efektif çözünürlüğü artırılabilir. | `src/contact_sheet.py` |
| **P1** | **Albüm Kapağı ve Temsilci Seçiminde Kompozisyon / Estetik Puanı** | Mevcut burst temsilcisi seçimi (`assign_burst_groups`) favori bayrağı ve `compute_blockwise_sharpness` skorunu kullanıyor. İkincil eşitlik bozucu (*tie-breaker*) olarak hafif bir estetik/kompozisyon skoru (ör. üçler kuralı + renk kontrastı veya NIMA-lite / ONNX modeli) eklenmesi, albüm kapaklarında teknik olarak net ama kötü kadrajlı karelerin öne çıkmasını önler. | `src/contact_sheet.py`, kalite skorlama modülü |
| **P2** | **Google Photos `=w...-h...-p` Parametresinin UI Kapaklarında Opsiyonel Kullanımı** | VLM contact-sheet hattı için `-no` (kırpmasız) korunmalı; ancak yalnızca web önizleme veya albüm kapak kartlarında Google CDN sunucu tarafı yüz/odak kırpmasından (`-p`) yararlanmak için ikincil URL şablonu seçeneği değerlendirilebilir. | `src/contact_sheet.py`, UI thumbnail sunucusu |

---

## 4. Kaynaklar ve Referanslar

| Kaynak / Başlık | Tür / Yazar / Yıl | Odak Konu | URL |
| :--- | :--- | :--- | :--- |
| **Saliency Detection: A Spectral Residual Approach** | Makale — Hou & Zhang (CVPR 2007) | Frekans uzayında hızlı, model-bağımsız belirginlik haritası | https://www.researchgate.net/publication/4283116_Saliency_Detection_A_Spectral_Residual_Approach |
| **U²-Net: Going Deeper with Nested U-Structure for Salient Object Detection** | Makale — Qin et al. (*Pattern Recognition*, 2020) | Piksel hassasiyetinde belirgin nesne segmentasyonu | https://arxiv.org/abs/2005.09007 |
| **Fast Segment Anything (FastSAM)** | Makale — Zhao et al. (2023) | Gerçek zamanlıya yakın CNN tabanlı örnek segmentasyonu | https://arxiv.org/abs/2306.12156 |
| **Reliable and Fast: Grid Anchor based Image Cropping (GAIC)** | Makale — Zeng et al. (CVPR 2019 / TPAMI 2020) | Izgara çapa tabanlı otomatik estetik kırpma çerçevesi | https://arxiv.org/abs/1904.04441 |
| **NIMA: Neural Image Assessment** | Makale — Talebi & Milanfar (IEEE TIP, 2018) | İnsan estetik puan dağılımı tahmini | https://arxiv.org/abs/1709.05424 |
| **Composing Photos Like a Photographer (CACNet)** | Makale — Hong et al. (CVPR 2021) | Fotoğrafçılık kompozisyon kuralları güdümlü kırpma | https://arxiv.org/abs/2103.09509 |
| **smartcrop.js / smartcrop.py** | Açık Kaynak Kütüphane — Jonas Wagner | Kenar, ten rengi ve üçler kuralı tabanlı akıllı kırpma | https://github.com/jwagner/smartcrop.js |
| **VNGenerateAttentionBasedSaliencyImageRequest** | Apple Developer Documentation | Dikkat tabanlı belirginlik haritası ve `salientObjects` API | https://developer.apple.com/documentation/vision/vngenerateattentionbasedsaliencyimagerequest |
| **An Image Grid Can Be Worth a Video (IG-VLM)** | Makale — Kim et al. (2024) | Çoklu kare contact-sheet ızgaralarında VLM başarımı ve hücre yerelleştirme | https://arxiv.org/abs/2403.18406 |
| **LLaVA-NeXT: Improved Reasoning, OCR, and World Knowledge (AnyRes)** | Teknik Rapor / Makale (2024) | Sabit ViT kare kırpma/dolgu yerine dinamik alt-kırpma | https://llava-vl.github.io/blog/2024-01-30-llava-next/ |
| **Qwen2-VL: Enhancing Vision-Language Model's Perception** | Makale — Wang et al. (2024) | Doğal dinamik çözünürlük ve M-RoPE ile en-boy oranı koruma | https://arxiv.org/abs/2409.12191 |
| **Gemini API — Image Understanding & `media_resolution`** | Google AI for Developers Dokümantasyonu | $768×768$ karo bölme, 258 token maliyeti ve çözünürlük kademeleri | https://ai.google.dev/gemini-api/docs/image-understanding |
| **MDN Web Docs — CSS `object-position`** | Web Standardı Dokümantasyonu | `object-fit: cover` ile yüzde tabanlı odak noktası kaydırma matematiği | https://developer.mozilla.org/en-US/docs/Web/CSS/object-position |
| **Metadata Working Group (MWG) Regions (`mwg-rs`)** | Exiv2 / XMP Standart Referansı | Normalize `[0.0, 1.0]` odak noktası ve yüz bölgesi metadata şeması | https://exiv2.org/tags-xmp-mwg-rs.html |
| **Imgix Focal Point Crop (`fp-x`, `fp-y`)** | Imgix Rendering API Dokümantasyonu | Normalize odak noktası parametreleriyle dinamik kırpma | https://docs.imgix.com/apis/rendering/focal-point-crop |
