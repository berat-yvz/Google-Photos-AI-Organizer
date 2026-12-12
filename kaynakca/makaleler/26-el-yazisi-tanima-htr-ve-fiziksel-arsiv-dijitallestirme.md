# Alan 26: El Yazısı Tanıma (HTR) ve Fiziksel Arşiv Dijitalleştirme

> **Kapsam:** Fiziksel fotoğraf albümleri, kartpostallar, günlük sayfaları ve fotoğraf arkası el yazısı notların yerel veya hibrit mimaride yüksek doğrulukla okunması; çekim/tarama kaynaklı bükülme, soluk mürekkep ve arka yüz mürekkep sızıntısı (*bleed-through*) bozulmalarının ön işleme ile giderilmesi; elde edilen çok dilli (Türkçe, Latin, Arapça, Kiril) transkripsiyonların buluta sızdırılmadan yerel SQLite FTS5 üzerinde indekslenmesi.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Transformer Tabanlı El Yazısı Tanıma (HTR): `olmOCR 2`, `TrOCR`, `Qwen2.5-VL` ve `Gemma`

Geleneksel CNN–RNN–CTC tabanlı HTR hatları (ör. PyLaia), satır segmentasyonuna sıkı biçimde bağımlıdır ve karmaşık sayfa düzenlerinde (kartpostal arkası pullar, damgalar, çapraz el yazısı notlar) kırılganlaşır. Son dönem Transformer ve Çok Modlu Büyük Dil Modelleri (VLM/MLLM) bu sınırı iki farklı mimari yaklaşımla aşmaktadır:

1. **Özelleşmiş Satır/Sayfa Transformer Modelleri (`TrOCR`, `olmOCR 2`):**
   - **TrOCR (Li et al., 2023):** ViT tabanlı görsel kodlayıcı ile RoBERTa/Transformer metin çözücüsünü birleştiren otoregresif modeldir; CTC kaybına ve harici dil modeline ihtiyaç duymaz. [Handwritten Text Recognition: A Survey (arXiv:2502.08417)](https://arxiv.org/html/2502.08417v1) derlemesine göre IAM satır düzeyi kıyaslamasında **TrOCR-Large (558M parametre)** **%2,9 CER**, **TrOCR-Base (334M)** **%3,4 CER** ve **TrOCR-Small (62M)** **%4,2 CER** elde etmektedir. 16.–19. yüzyıl tarihî yazışmalarını içeren 20.898 sayfalık **BullingerDB** ([arXiv:2605.30235](https://arxiv.org/html/2605.30235)) üzerinde ise 334M parametreli TrOCR, HTRFlor (%19,2 CER) ve Retsinas et al. (%9,8 CER) gibi modelleri geride bırakarak **%9,1 toplam CER** (%30,6 WER) ile birinci olmuştur. 1600–1900 arası çok yüzyıllı arşivlerde ([HAL-05130154](https://hal.science/hal-05130154/document)) ince ayarlı TrOCR toplam **%2,9 CER** (1800'lerde %2,6; 1900'lerde %3,3) sunmaktadır.
   - **olmOCR 2 (`olmOCR-2-7B-1025`, Poznanski et al., 2025):** `Qwen2.5-VL-7B-Instruct` omurgası üzerine kurulu olan ve **olmOCR-mix-1025** (270.000 sayfa + 20.000 zorlu el yazısı/daktilo sayfası) ile eğitilen model, **RLVR (Verifiable Rewards)** yaklaşımıyla ikili birim testleri ödül sinyali olarak kullanır ([arXiv:2510.19817](https://arxiv.org/html/2510.19817), [Ai2 Blog](https://allenai.org/blog/olmocr-2)). `olmOCR-Bench` üzerinde **82,4 ± 1,1** puanla genel amaçlı VLM'leri (GPT-4o: 68,9; Gemini Flash 2: 57,8; temel Qwen2.5-VL-7B: 65,5) geride bırakır.
   - **Düşük Bütçeli Arşiv Uyarlaması (LoRA):** Avusturya Arkeoloji Enstitüsü ve TU Wien'in **CENTURIA** projesinde ([GitHub: CENTURIA](https://github.com/gissuvalentina/CENTURIA), [Ai2 Historical Archives](https://allenai.org/blog/olmocr-2-historical-archives)), el yazısı arkeolojik seramik kayıtlarında sıfır-atış (*zero-shot*) `olmOCR 2` hatası %15,58 iken, yalnızca **57 etiketli örnek** ile LoRA ince ayarı sonrasında 450 test kaydında hata oranı **%1,11**'e düşmüştür.
   - **Sınırlılıklar ve Halüsinasyon Riski:** [Working Papers in Critical Search (2026)](https://github.com/Working-Papers-in-Critical-Search/paper-004-ocr-benchmark/blob/main/index.qmd) kıyaslamasında 19. yüzyıl el yazısı (HHTR) üzerinde `olmOCR 2` **%5,34 CER** (%4,63 halüsinasyon) verirken, yoğun çok sütunlu eski gazete/belge sayfalarında kapsam oranının %51'e düştüğü ve nadir yer adlarını uydurabildiği (örn. *Gotland* yerine *Goliath*) raporlanmıştır. Ayrıca [Evaluating Vision-Language Models on Historical Postcards (Springer, 2026)](https://link.springer.com/10.1007/978-3-032-36039-7_20) çalışması, 1899–1930 arası 4.293 Fransız kartpostalında tüm VLM'lerin (DeepSeek-OCR, olmOCR 2 vb.) **tam sayfa düzeni** üzerinde zorlandığını, ancak metin bölgeleri önceden kırpıldığında/bölütlendiğinde (YOLOv12x + kırpılmış bölge) çok yüksek doğruluk verdiğini göstermiştir.

2. **Genel Amaçlı Çok Modlu Modeller (`Qwen2.5-VL`, `Gemma-3`, `Gemini`):**
   - [Judge a Book by Its Cover (COLM 2026, arXiv:2502.20295v3)](https://arxiv.org/html/2502.20295v3) çalışması çok sayfalı el yazısı belgelerde iki kritik bulgu sunar:
     - IAM çok sayfalı kümesinde `gemma-3-27b` tek tek görsellerde **%2,31 CER**, tüm sayfalar birlikte verildiğinde **%1,97 CER**, OCR metni + 1. sayfa görseli ile **%1,36 CER** almıştır (karşılaştırma: `gpt-4o` %0,72–%0,92; `gemini-2.5-pro` %0,63–%0,70).
     - Zorlu 18. yüzyıl **Bentham** el yazmalarında `gemma-3-27b` doğrudan görselden **%15,12 CER** alırken, ön-OCR + görsel hibritinde **%9,98 CER**'e iner.
   - [OmniHandwritingOCR (arXiv:2608.18586)](https://arxiv.org/html/2608.18586v1) teşhis kıyaslamasında ise karmaşık el yazısı ve formüllerde `Qwen2.5-VL-72B` İngilizce metinde **%16,01 CER**, Çince metinde **%10,42 CER** elde ederken, `Gemma-3-27B-it` İngilizce'de **%26,12 CER** seviyesinde kalmıştır. Bu fark, yüksek çözünürlüklü dinamik yama (*dynamic resolution*) desteğinin el yazısı okunabilirliğinde belirleyici olduğunu kanıtlar.

| Model / Sistem | Parametre / Tür | Kıyaslama Kümesi | CER ↓ | Öne Çıkan Güç / Zayıflık |
| :--- | :--- | :--- | :--- | :--- |
| **TrOCR-Large** | 558M (ViT + RoBERTa) | IAM (Satır) | %2,9 | Satır düzeyi çok güçlü; sayfa düzeni analizi yok |
| **TrOCR-Base** | 334M (ViT + RoBERTa) | BullingerDB (16. yy) | %9,1 | Kısa satırlarda ve görülmemiş stillerde düşüş |
| **olmOCR 2** | 7B (Qwen2.5-VL + RLVR) | HHTR (19. yy) / CENTURIA | %5,34 / %1,11 (LoRA) | Yerel çalışabilir; çok sütunlu sayfalarda halüsinasyon riski |
| **Gemma-3-27B** | 27B (Açık Ağırlık VLM) | IAM Çok Sayfalı / Bentham | %1,97 / %15,12 | Bağlamla iyileşir; küçük el yazısı çözünürlüğüne duyarlı |
| **Qwen2.5-VL-72B** | 72B (Açık Ağırlık VLM) | OmniHandwritingOCR (en) | %16,01 | Dinamik çözünürlük ile çok dilli/karmaşık yazıda güçlü |
| **Gemini 2.5 Pro** | Bulut Frontier VLM | IAM Çok Sayfalı / Bentham | %0,63 / %8,48 | En düşük hata ve halüsinasyon; ancak bulut/maliyet bağımlı |

---

### 1.2 Belge İkiliştirmesi (Binarization), Bükülme Düzeltme (Dewarping) ve Soluk Mürekkep Restorasyonu

Fiziksel fotoğraf albümlerinin cep telefonu veya tarayıcıyla çekilmiş kopyaları; gölge, eşit olmayan aydınlatma, kıvrılmış sayfa geometrisi, solmuş mürekkep ve ince kâğıtlarda arka yüz mürekkep sızıntısı (*bleed-through*) içerir. Bu bozulmalar doğrudan HTR/OCR hata oranını katlar.

1. **Klasik Uyarlamalı İkiliştirme vs. Derin Öğrenme (DIBCO Kıyaslamaları):**
   - **Otsu (Global)** ve **Sauvola (Yerel Ortalama + Standart Sapma)** yöntemleri temiz veya orta bozulmalı belgelerde hızlı birer temel oluşturur. Ancak [Comprehensive Review on Document Image Binarization (MDPI, 2025)](https://www.mdpi.com/2313-433X/11/5/133) ve [SauvolaNet (arXiv:2105.05521)](https://huggingface.co/buckets/nielsr/arxiv-chandra-ocr-full-markdown-20260406/tree/2105/2105.05521.md) verilerine göre, ağır leke ve *bleed-through* içeren **DIBCO 2018** ve **DIBCO 2019** kümelerinde klasik eşikleme çöker:
     - **DIBCO 2011:** Otsu %82,10 FM (15,70 dB PSNR), Sauvola %82,10 FM (15,60 dB), **SauvolaNet %94,32 FM (20,55 dB PSNR)**.
     - **H-DIBCO 2014:** Otsu %91,70 FM, Sauvola %84,70 FM, **SauvolaNet %97,83 FM (24,13 dB PSNR)**.
     - **DIBCO 2018 (Ağır Bozulma):** Otsu %51,5 FM (9,7 dB), Sauvola %67,8 FM iken, birleşik restorasyon modeli **DocRes (CVPR 2024)** ([CVPR 2024](https://openaccess.thecvf.com/content/CVPR2024/papers/Zhang_DocRes_A_Generalist_Model_Toward_Unifying_Document_Image_Restoration_Tasks_CVPR_2024_paper.pdf)) **%91,09 FM / %94,57 pFM / 19,92 dB PSNR** elde eder.
   - [A Fair Evaluation of Various Deep Learning-based Document Image Binarization (arXiv:2401.11831)](https://arxiv.org/pdf/2401.11831) çalışması; **DE-GAN** (DIBCO 2013), **DP-LinkNet** (DIBCO 2017), **2-StageGAN** (DIBCO 2018) ve **SauvolaNet** (DIBCO 2019) modellerinin farklı bozulma türlerinde öne çıktığını gösterir.

2. **Perspektif Düzeltme ve Geometrik Bükülme Giderme (Dewarping):**
   - **Düzlem/Eğik Kartpostal ve Fotoğraf Arkası Notları:** Sadece perspektif çarpılması içeren düz kartpostallar için **OpenCV** tabanlı 4 köşe tespiti (`cv2.findContours` / kenar algılama + `cv2.getPerspectiveTransform` + `cv2.warpPerspective`) sıfır GPU maliyetiyle yeterlidir.
   - **Kıvrımlı Albüm Yaprakları ve Günlükler:** Sayfa sırtına yakın eğrilikler 2B perspektifle düzelmez; 3B/grid tabanlı *dewarping* gerekir:
     - **DocUNet (Ma et al., CVPR 2018):** Yığılmış (*Stacked*) U-Net ile ileri akış haritası tahmin eder; DocUNet benchmark'ında **0,41 MS-SSIM**, **14,08 LD** (Local Distortion) ve görüntü başına ~4 sn süre verir ([CVPR 2018](https://openaccess.thecvf.com/content_cvpr_2018/papers/Ma_DocUNet_Document_Image_CVPR_2018_paper.pdf)).
     - **DewarpNet (Das et al., ICCV 2019):** Doc3D veri seti üzerinde 3B şekil ve 2B doku regresyonu yapar; MS-SSIM'i **0,4692**'ye (refinement ile **0,4735**), LD'yi **8,98**'e düşürür, 4K görüntüyü **32 ms**'de (DocUNet'e göre 125× hız) işler ve bozuk belge OCR CER değerini **0,6178'den 0,3136'ya** (ortalama **%42 CER azalması**) çeker ([ICCV 2019](https://openaccess.thecvf.com/content_ICCV_2019/papers/Das_DewarpNet_Single-Image_Document_Unwarping_With_Stacked_3D_and_2D_Regression_ICCV_2019_paper.pdf)).
     - **RDGR (Jiang et al., CVPR 2022) & DocReal (Yu et al., WACV 2024) & FDRNet (Xue et al., CVPR 2022):** Metin satırı ve sınır kısıtlı grid düzenlileştirme (RDGR: **0,4922 MS-SSIM**, **0,2068 CER**; [CVPR 2022](https://openaccess.thecvf.com/content/CVPR2022/papers/Jiang_Revisiting_Document_Image_Dewarping_by_Grid_Regularization_CVPR_2022_paper.pdf)) ve dikkat-tabanlı kontrol noktası tahmini (DocReal: **0,50 MS-SSIM**, **7,03 LD**, **0,1441 CER**; [WACV 2024](https://openaccess.thecvf.com/content/WACV2024/papers/Yu_DocReal_Robust_Document_Dewarping_of_Real-Life_Images_via_Attention-Enhanced_Control_WACV_2024_paper.pdf)) okunabilirliği daha da iyileştirir. **FDRNet** ise Fourier uzayında restorasyon yaparak gerçek çekim **WarpDoc** kümesinde CER'i %45,82'den (DewarpNet) **%29,24**'e indirir ([CVPR 2022](https://openaccess.thecvf.com/content/CVPR2022/papers/Xue_Fourier_Document_Restoration_for_Robust_Document_Dewarping_and_Recognition_CVPR_2022_paper.pdf)).

3. **Soluk Mürekkep ve Arka Yüz Geçişi (*Bleed-Through*) Temizliği:**
   - Çift taraflı taranmış kartpostal veya günlük sayfalarında ön/arka yüz eşleştirilebiliyorsa (non-blind), [Rowley-Brooke et al. (CVPR 2013)](https://openaccess.thecvf.com/content_cvpr_2013/papers/Rowley-Brooke_A_Non-parametric_Framework_2013_CVPR_paper.pdf) ortak recto-verso yoğunluk histogramı ve örnek tabanlı *inpainting* ile temizler.
   - Tek yüz (blind) taramalarda [MDPI 2025](https://www.mdpi.com/2313-433X/11/5/136) çalışması, **Non-Local Means (NLM)**, **GMM** ve **biweight** kestirimi ile arka plan boyamayı önerir; ancak soluk mürekkepli belgelerde agresif temizliğin ön yüz harflerini silebileceği, bu yüzden "zayıf NLM" veya **DocRes** gibi birleşik çoklu görev ağlarının (deshadowing + binarization) tercih edilmesi gerektiği vurgulanır.

---

### 1.3 Buluta Açılmadan Çok Dilli ve Karma Alfabeli Arşiv Metni İndeksleme (SQLite FTS5)

Arşiv fotoğraflarından çıkarılan transkripsiyonların (Türkçe, İngilizce/Fransızca Latin, Osmanlıca/Arapça veya Kiril harfli notlar) tamamen yerel SQLite veritabanında indekslenmesi için **SQLite FTS5** doğal adaydır ([SQLite FTS5 Docs](https://sqlite.org/fts5.html)), ancak kritik Unicode ve dil tuzakları barındırır:

1. **`unicode61` Tokenizer ve Türkçe `ı` / `İ` Tuzağı:**
   - `unicode61` varsayılan olarak `remove_diacritics 1` kullanır; ancak çoklu aksanlı tekil Unicode kod noktalarını (ör. `0x1ED9`) katlamaz. Bu nedenle `remove_diacritics 2` önerilir.
   - **Kritik Türkçe Hatası:** [AllIsWell ADR-0013](https://github.com/mahirozdin/alliswell/blob/main/docs/adr/0013-local-first-search.md) ve [Unicode CaseFolding.txt](https://unicode.org/Public/UCD/latest/ucd/CaseFolding.txt) / [SpecialCasing.txt](https://www.unicode.org/Public/UCD/latest/ucd/SpecialCasing.txt) kaynaklarında doğrulandığı üzere, FTS5 `unicode61 remove_diacritics 2` `ç, ğ, ş, ü, ö, â` karakterlerini `c, g, s, u, o, a`'ya ve `İ` (`U+0130`) karakterini `i`'ye katlar; **ancak noktasız küçük `ı` (`U+0131`) ASLA `i`'ye katlanmaz!** Çünkü `ı` tekil bir kod noktasıdır, kanonik ayrışması yoktur ve varsayılan `CaseFolding.txt` tablosunda `i` eşlemesi bulunmaz (yalnızca `T` yani Turkic özel kuralında `I -> ı` vardır). Sonuç olarak kullanıcı `isi` aradığında içinde `"ısı"` geçen arşiv notu bulunamaz.
   - Ayrıca `İ` (`U+0130`) standart küçük harf dönüşümünde (`lower()`) ardında birleştirici nokta (`U+0307`) bırakabilir ([Multigrid Diacritic-Insensitive Search](https://multigrid.ai/learn/diacritic-insensitive-search-implementation)).

2. **`trigram` Tokenizer Kısıtları:**
   - `trigram` tokenizer alt dize (*substring*) ve OCR kaynaklı tek harf bozulmalarına dayanıklı arama sağlar. `remove_diacritics 1` seçeneği yalnızca **SQLite ≥ 3.45.0** sürümünde desteklenir (`case_sensitive 0` ile birlikte kullanılmalıdır; [SQLite Help Docs](https://sqlite.work/fts5-trigram-tokenizer-remove_diacritics-option-causing-runtime-error-in-sqlite-3-44-2)). Ayrıca 3 karakterden kısa sorgular trigram indeksinde eşleşme döndürmez.

3. **Arapça ve Kiril Notlar İçin Uygulama Düzeyi 4 Adımlı Normalizasyon:**
   - `unicode61` Arapça harekeleri (*tashkeel*: `U+064B–U+065F`) otomatik silmez; [Greentech Apps Foundation](https://resources.gtaf.org/Technology/Sqlite-FTS-Aarabic-Tokeniser-e82e2f2d5db04f139e160e1ae4964638) bu amaçla özel bir C tokenizer (`sqlite3-arabic-tokenizer`) geliştirmiştir.
   - Ancak Python tabanlı yerel bir uygulamada C derlemesi gerektirmeden aynı sonucu almak için **4 adımlı uygulama-sahibi katlama (*app-owned fold*)** + FTS5 gölge/harici-içerik sütunu kullanılmalıdır:
     1. **Dil/alfabe istisnalarını önce eşle:** `İ -> i`, `I -> i`, `ı -> i` (veya Türkçe duyarlı modda `I -> ı`, `İ -> i`), ayrıca `ß -> ss`, `ł -> l`, Kiril `ё -> е`.
     2. **NFKD Uyumluluk Ayrıştırması (`unicodedata.normalize("NFKD", text)`):** `ﬁ` gibi ligatürleri, tam genişlikli harfleri ve **Arapça sunum formlarını** (*presentation forms*, `U+FB50–U+FDFF`, `U+FE70–U+FEFF`) temel harflerine açar.
     3. **Birleştirici İşaretleri (`Mn` — Nonspacing Marks) Sil:** `unicodedata.category(ch) != "Mn"` filtresi hem Latin aksanlarını (`U+0300–U+036F`) hem Arapça harekeleri hem İbranice işaretleri temizler.
     4. **En son `casefold()` / `lower()` uygula** ve bu çıktıyı hem indeksleme hem sorgu tarafında birebir aynı fonksiyonla üret.

---

## 2. Mevcut Kod Tabanımızla Bağlantı (`src/` & `config.yaml` & SQLite)

Mevcut proje mimarimiz dijitalleştirilmiş fiziksel arşivler (kartpostallar, günlük sayfaları, fotoğraf arkası el yazısı notlar) açısından iki kritik kör noktaya sahiptir:

1. **Ön Filtrelerin (`src/vision_analyzer.py` & `src/contact_sheet.py`) Fiziksel Arşivi Gürültü Sanma Riski:**
   - `src/vision_analyzer.py` içindeki `classify_prefilter_noise()` fonksiyonu şu anda şu kontrolleri uygular:
     - `server_noise_hint in {"screenshot", "receipt_doc"}` -> doğrudan `is_noise = 1` olarak işaretler. Fiziksel bir albüm taraması veya fotoğraf arkası not Google Fotoğraflar tarafından `receipt_doc` olarak etiketlenmişse, Vision LLM'e bile girmeden gürültü sepetine atılır.
     - `compute_ui_flatness_ratio()` (`src/contact_sheet.py`): Arka planı boş/açık renkli olan bir kartpostal arkası veya mektup sayfası, yüksek düzlük oranı (*flatness*) ve 2.04–2.42 en-boy oranı (ör. dikey tarama) taşıyorsa `aspect_prefilter` tarafından yanlışlıkla `screenshot` sayılabilir (gerçi `geo_lat is None` ve `.png` / mesajlaşma dosya adı koşulu bunu kısmen sınırlar).
     - `compute_laplacian_sharpness()` (`src/contact_sheet.py` & `config.yaml`: `blur_laplacian_threshold: 28.0`): Soluk kurşun kalemle yazılmış, düşük kontrastlı veya düz beyaz zeminli bir fotoğraf arkası notun Laplacian varyansı 28.0'ın altında kalabilir ve `blur_prefilter` tarafından `blurry` olarak elenebilir.
   - Ayrıca `src/vision_analyzer.py` sistem yönergesindeki (`_VISION_SYSTEM_INSTRUCTION`) `receipt_doc` ve `slide_board` kategorileri şu anda kağıt belgeleri ve yazılı notları "gürültü" (`is_noise: true`) olarak sınıflandırmaktadır. Oysa kişisel arşivlerde el yazısı günlükler, kartpostallar ve fotoğraf arkası notlar **değerli bağlamsal anı** niteliğindedir.

2. **`contact_sheet.py` Çözünürlük Darboğazı:**
   - `config.yaml` içinde `thumbnail_size_param: "w512-h512-no"` ve `mode: "contact_sheet"` (`3x3` ızgara) kullanılmaktadır. 512×512 piksellik bir hücrenin içine sığdırılmış tam sayfa el yazısı mektup veya kartpostal arkası not, HTR için okunaksızdır (`olmOCR 2` dahi uzun kenarda **1288px** çözünürlük kullanmaktadır).

3. **SQLite Şeması (`src/db_schema.py`):**
   - `vision_analyses` tablosu şu anda `visual_summary`, `primary_domain`, `social_context`, `activity_label`, `theme`, `tags_json`, `suggested_album`, `is_noise`, `noise_type` sütunlarını tutmaktadır; ancak **ham OCR/HTR transkripsiyonu** (`ocr_text_raw`), **dil/alfabe etiketi** (`ocr_scripts`), **belge yönü/bükülme skoru** veya **FTS5 sanal tablosu** bulunmamaktadır.

---

## 3. Uygulanabilir Geliştirme Önerileri

### P0 — Acil / Sıfır Maliyetli Koruma ve Şema Hazırlığı
1. **Fiziksel Arşiv / El Yazısı Ön Filtre İstisnası (`src/vision_analyzer.py`):**
   - `blur_prefilter` ve `server_index_prefilter` aşamalarında `receipt_doc` veya düşük Laplacian varyanslı açık zeminli taramaları körü körüne `blurry` diye elemek yerine, yüksek parlaklık + düşük kenar yoğunluğu + kağıt dokusu gösteren kareleri `archive_candidate` olarak işaretleyip tekil yüksek çözünürlüklü analize yönlendirmek.
   - `_VISION_SYSTEM_INSTRUCTION` ve `noise_type` taksonomisine `handwritten_note` / `archival_scan` ayrımı ekleyerek aile mektuplarını ve kartpostalları market fişlerinden (`receipt_doc`) ayırmak.
2. **Yerel FTS5 Çok Dilli İndeksleme Altyapısı (`src/db_schema.py`):**
   - `vision_analyses` tablosuna `ocr_text_raw TEXT` sütunu eklemek ve harici içerikli bir FTS5 sanal tablosu (`vision_ocr_fts`) oluşturmak.
   - Python tarafında deterministik `fold_archival_text()` fonksiyonu yazmak: `İ/I/ı -> i` ön eşlemesi + `NFKD` + `\p{Mn}` (Arapça hareke ve Latin aksan temizliği) + `casefold()`. Hem indekslenen `ocr_text_folded` sütununa hem kullanıcı arama sorgusuna aynı fonksiyonu uygulamak; kısmi/bozuk el yazısı aramaları için `tokenize="trigram"` ikincil indeksini değerlendirmek.

### P1 — Kalite ve Okunabilirlik Artışı (Ön İşleme + Tekil Yüksek Çözünürlük)
3. **Adaptif Ön İşleme Hattı (`src/archive_preprocess.py`):**
   - El yazısı/belge adayı tespit edilen görsellerde `w512-h512-no` yerine tam/yüksek boyutlu görsel çekip (`w1536-h1536-no` veya orijinal), OpenCV ile 4-nokta perspektif düzeltme + hafif Sauvola/CLAHE kontrast iyileştirmesi uygulamak.
   - Kıvrımlı albüm sayfaları için opsiyonel `DewarpNet` / `DocRes` ONNX/PyTorch çıkarım köprüsü eklemek.
4. **Hücre İzolasyonlu Tekil HTR Yönlendirmesi (`src/vision_analyzer.py`):**
   - `contact_sheet` modunda `handwritten_note` veya yoğun metin saptanan öğeleri otomatik olarak `single` moda ve `HIGH` çözünürlüğe düşürmek; yerel GPU varsa `olmOCR-2-7B` (veya kartpostal bölgeleri için satır/bölge kırpma + `TrOCR`) ile sıfır bulut sızıntılı transkripsiyon yapmak.

### P2 — İleri Arşiv Zekâsı ve Bağlam Eşleştirme
5. **Ön Yüz – Arka Yüz Eşleştirme (Recto-Verso Linking):**
   - Fiziksel albüm taramalarında ardışık çekilen (zaman damgası farkı < 60 sn) ön yüz fotoğraf ile arka yüz el yazısı notunu `burst_group_id` benzeri bir `verso_pair_key` ile bağlamak; arka yüzdeki yer/isim/tarih bilgisini ön yüz fotoğrafın kümeleme ve albümleme bağlamına aktarmak (ancak albüm başlığında tarih yasağı kuralını korumak).
6. **Kurum/Kişisel El Yazısı İçin Az Örnekli LoRA Adaptasyonu:**
   - Kullanıcının aile arşivindeki tekrarlayan bir el yazısı (ör. belirli bir aile büyüğünün günlükleri) için CENTURIA yaklaşımıyla 50–60 satırlık etiketli örnekle yerel `olmOCR 2` LoRA adaptasyonu pipeline'ı sunmak.

---

## 4. Kaynaklar ve Referanslar

| Başlık | Tür / Kurum | Temel Bulgu / Metrik | URL |
| :--- | :--- | :--- | :--- |
| **olmOCR 2: Unit Test Rewards for Document OCR** | Makale (Ai2, 2025) | Qwen2.5-VL-7B + RLVR, olmOCR-Bench 82,4±1,1 | https://arxiv.org/html/2510.19817 |
| **olmOCR 2: Unit test rewards for document OCR (Blog)** | Teknik Blog (Ai2) | 270k sayfa + 20k el yazısı/daktilo | https://allenai.org/blog/olmocr-2 |
| **How researchers use olmOCR 2 for historical archives** | Vaka Analizi (Ai2 / CENTURIA) | 57 örnekle LoRA: hata %15,58 -> %1,11 | https://allenai.org/blog/olmocr-2-historical-archives |
| **CENTURIA Benchmark Repository** | GitHub (TU Wien / ÖAW) | 507 arkeolojik el yazısı kaydı kıyaslaması | https://github.com/gissuvalentina/CENTURIA |
| **Reading the Archive by Machine: OCR Benchmark 1612–1921** | Çalışma Raporu (2026) | HHTR %5,34 CER; çok sütunlu sayfa halüsinasyon analizi | https://github.com/Working-Papers-in-Critical-Search/paper-004-ocr-benchmark/blob/main/index.qmd |
| **Evaluating Vision-Language Models on Historical Postcards** | Bildiri (Springer, 2026) | 4.293 Fransız kartpostalı; bölge kırpma gerekliliği | https://link.springer.com/10.1007/978-3-032-36039-7_20 |
| **Judge a Book by Its Cover: Multi-Modal LLMs for Multi-Page HTR** | Makale (COLM 2026) | Gemma-3-27B IAM %1,97 CER; Bentham %9,98–%15,12 CER | https://arxiv.org/html/2502.20295v3 |
| **OmniHandwritingOCR: Diagnostic Benchmark** | Makale (2026) | Qwen2.5-VL-72B (%16,01 en) vs Gemma-3-27B (%26,12 en) | https://arxiv.org/html/2608.18586v1 |
| **Handwritten Text Recognition: A Survey** | Derleme (2025) | TrOCR-L %2,9 CER, TrOCR-M %3,4 CER (IAM) | https://arxiv.org/html/2502.08417v1 |
| **BullingerDB: HTR & Writer Retrieval** | Makale (2026) | 20.898 tarihî sayfa; TrOCR %9,1 CER | https://arxiv.org/html/2605.30235 |
| **Multicentury HTR Model (17th–20th c.) Using TrOCR** | Makale (HAL, 2026) | 1600–1900 arası belgelerde %2,9 toplam CER | https://hal.science/hal-05130154/document |
| **A Comprehensive Review on Document Image Binarization** | Derleme (MDPI, 2025) | DIBCO '09–'19 Otsu vs. Sauvola kıyaslaması | https://www.mdpi.com/2313-433X/11/5/133 |
| **A Fair Evaluation of Deep Learning Document Binarization** | Makale (2024) | DE-GAN, DP-LinkNet, 2-StageGAN, SauvolaNet | https://arxiv.org/pdf/2401.11831 |
| **SauvolaNet: Learning Adaptive Sauvola Network** | Makale (2021) | DIBCO 2011 %94,32 FM; H-DIBCO 2014 %97,83 FM | https://huggingface.co/buckets/nielsr/arxiv-chandra-ocr-full-markdown-20260406/tree/2105/2105.05521.md |
| **DocUNet: Document Image Unwarping via Stacked U-Net** | Bildiri (CVPR 2018) | MS-SSIM 0,41; LD 14,08; 4 sn/görüntü | https://openaccess.thecvf.com/content_cvpr_2018/papers/Ma_DocUNet_Document_Image_CVPR_2018_paper.pdf |
| **DewarpNet: Single-Image Document Unwarping** | Bildiri (ICCV 2019) | MS-SSIM 0,4735; 32 ms (4K); CER %42 azalma | https://openaccess.thecvf.com/content_ICCV_2019/papers/Das_DewarpNet_Single-Image_Document_Unwarping_With_Stacked_3D_and_2D_Regression_ICCV_2019_paper.pdf |
| **Revisiting Document Image Dewarping by Grid Regularization** | Bildiri (CVPR 2022) | RDGR: MS-SSIM 0,4922; CER 0,2068 | https://openaccess.thecvf.com/content/CVPR2022/papers/Jiang_Revisiting_Document_Image_Dewarping_by_Grid_Regularization_CVPR_2022_paper.pdf |
| **Fourier Document Restoration (FDRNet)** | Bildiri (CVPR 2022) | WarpDoc kümesi; CER %29,24 (DewarpNet %45,82) | https://openaccess.thecvf.com/content/CVPR2022/papers/Xue_Fourier_Document_Restoration_for_Robust_Document_Dewarping_and_Recognition_CVPR_2022_paper.pdf |
| **DocReal: Robust Document Dewarping** | Bildiri (WACV 2024) | MS-SSIM 0,50; LD 7,03; CER 0,1441 | https://openaccess.thecvf.com/content/WACV2024/papers/Yu_DocReal_Robust_Document_Dewarping_of_Real-Life_Images_via_Attention-Enhanced_Control_WACV_2024_paper.pdf |
| **DocRes: Generalist Document Image Restoration** | Bildiri (CVPR 2024) | DIBCO'18 %91,09 FM; birleşik dewarping/deshadowing | https://openaccess.thecvf.com/content/CVPR2024/papers/Zhang_DocRes_A_Generalist_Model_Toward_Unifying_Document_Image_Restoration_Tasks_CVPR_2024_paper.pdf |
| **Non-parametric Framework for Bleed-Through Removal** | Bildiri (CVPR 2013) | Ortak recto-verso histogram + exemplar inpainting | https://openaccess.thecvf.com/content_cvpr_2013/papers/Rowley-Brooke_A_Non-parametric_Framework_2013_CVPR_paper.pdf |
| **Minimizing Bleed-Through in Medieval Manuscripts** | Makale (MDPI, 2025) | NLM, GMM, biweight; soluk mürekkep dengeleme | https://www.mdpi.com/2313-433X/11/5/136 |
| **SQLite FTS5 Extension Documentation** | Resmi Doküman | `unicode61`, `remove_diacritics 0/1/2`, `trigram` | https://sqlite.org/fts5.html |
| **Unicode SpecialCasing.txt & CaseFolding.txt** | Unicode Konsorsiyumu | Turkic `T` kuralları, `U+0130` (`İ`) ve `U+0131` (`ı`) | https://unicode.org/Public/UCD/latest/ucd/CaseFolding.txt |
| **AllIsWell ADR-0013: Local-First Turkish Search** | Mimari Karar Kaydı | FTS5 `unicode61` Türkçe `ı` kör noktası ve çözümü | https://github.com/mahirozdin/alliswell/blob/main/docs/adr/0013-local-first-search.md |
| **Building Diacritic-Insensitive Search (Multigrid)** | Teknik Rehber (2026) | 4 adımlı NFKD + `\p{Mn}` + istisna + casefold hattı | https://multigrid.ai/learn/diacritic-insensitive-search-implementation |
| **SQLite FTS Arabic Tokenizer (Greentech Apps)** | Teknik Makale | Arapça hareke (*tashkeel*) temizleyen FTS5 yaklaşımı | https://resources.gtaf.org/Technology/Sqlite-FTS-Aarabic-Tokeniser-e82e2f2d5db04f139e160e1ae4964638 |
