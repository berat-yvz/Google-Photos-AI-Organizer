# Alan 12: Akıllı Tekrar Temizliği, Kopya Eşleştirme ve Albüm Kürasyonu

> **Güvenlik ve Yıkıcı Olmayan Tasarım İlkesi (Non-Destructive Guarantee):** Bu projede `src/safety.py` içindeki `FORBIDDEN_RPC_IDS` kuralı gereği çöp kutusuna taşıma (`XwAOJf`), albümden çıkarma (`ycV3Nd`, `LjmOue`), arşivleme (`w7TP3c`), kilitli klasöre taşıma (`StLnCe`) ve metadata/zaman damgası düzenleme (`DaSgWe`, `EtUHOe`, `AQNOFd`) işlemleri **kalıcı olarak engellenmiştir**. Dolayısıyla bu belgedeki tüm tekrar temizliği, kopya tespiti ve depolama tasarrufu mekanizmaları **asla otomatik silme yapmaz**; yalnızca **danışmanlık (advisory), raporlama, etiketleme/gruplama ve dışa aktarım (HTML/CSV/JSON)** odaklı tasarlanır.

---

## Yönetici Özeti

Kişisel fotoğraf arşivlerinin on binlerce kareye ulaşmasıyla birlikte yalnızca tematik albümleme yeterli olmamakta; **seri çekim (burst) yığılması**, **WhatsApp/sosyal medya üzerinden yeniden sıkıştırılmış ve EXIF verisi silinmiş kopyalar**, **temsili kapak/öne çıkan kare (highlight) eksikliği** ve **albüm içi görsel anlatı (storytelling) akışının dağınıklığı** kullanıcı deneyimini doğrudan belirlemektedir.

Bu araştırma raporu, dört temel teknik alt alanda güncel akademik literatür ve endüstri kıyaslamalarını mevcut kod tabanımızla (`src/contact_sheet.py`, `src/cluster_planner.py`, `src/safety.py`, `src/event_segmenter.py`, `src/embeddings.py`) eşleştirerek **P0 / P1 / P2** öncelikli geliştirme yol haritasını sunar:

1. **Tam ve Yakın Tekrar Tespiti, En İyi Kare Seçimi ve Depolama Tasarrufu UX'i**
2. **Otomatik Albüm Kapak Fotoğrafı ve Öne Çıkan (Highlight) Seçimi**
3. **Kırpılmış, Yeniden Boyutlandırılmış veya WhatsApp ile İletilmiş Kopyaların Orijinallerle Eşleştirilmesi**
4. **Albüm İçi Semantik Hikâyeleştirme (Visual Storytelling) ve Görsel/Kronolojik Sıralama**

---

## 1. Tam ve Yakın Tekrar (Near-Duplicate) Tespiti, En İyi Kare (Best-Shot) Seçimi ve Depolama Tasarrufu Önerileri

### (a) Literatür ve Teknik Bulgular

#### Algısal Hash (Perceptual Hashing) vs. Derin Gömme (Deep Embedding) Kıyaslaması
Yakın tekrar tespiti literatüründe iki ana paradigma — **algısal hash (aHash, dHash, pHash, wHash)** ve **derin görsel gömmeler (CNN/ViT/CLIP)** — arasında keskin bir **hız–dayanıklılık ödünleşimi** bulunur:

- **MDPI Electronics (2026) — UKBench (UKB) ve Amazon Berkeley Objects (ABO) Kıyaslaması:** Algısal hash yöntemleri ile CNN tabanlı gömmeleri aynı veri kümelerinde karşılaştıran çalışmada, **Near-Duplicate** ve **Transformed-Duplicate** alt kümelerinde tüm algısal hash yöntemlerinin (aHash, dHash, pHash, wHash) görsel değişkenlik ve geometrik dönüşümler (döndürme, en-boy oranı değişimi) altında düşük F1 skorları ürettiği, buna karşılık **CNN tabanlı yöntemin yaklaşık `0.88` F1 skoru** ile belirgin biçimde üstün kesinlik–duyarlılık dengesi sağladığı gösterilmiştir.
- **Hesaplama Maliyeti Farkı:** Aynı çalışmada Near-Duplicate alt kümesinde toplam çalışma süresi (kodlama + arama) dHash için **49.98 sn** (kodlama: 8.23 sn, arama: 41.75 sn), pHash için **49.72 sn**, aHash için **39.81 sn** iken, CNN tabanlı yöntem için **239.85 sn** (kodlama: 98.71 sn, arama: 141.14 sn) ölçülmüştür. Exact Duplicate alt kümesinde dHash **14.88 sn**, CNN **82.08 sn** sürmektedir.
- **100.000+ Fotoğraf Ölçeğinde Çok Aşamalı (Cascade) Mimari:** Büyük arşivlerde (ör. Immich / Czkawka 100k deneyimleri) tek bir yöntemin tüm tekrar türlerini çözemediği görülmektedir. Eşik sıkılaştırıldığında yeniden sıkıştırılmış gerçek kopyalar kaçırılmakta, gevşetildiğinde ise farklı anlara ait seri çekimler hatalı biçimde "tekrar" olarak işaretlenmektedir. Bu nedenle endüstride en güvenilir desen **üç kademeli eleme**dir:
  1. **Kademe 1 — Kriptografik Özet (SHA-256 / MD5):** Sıfır yanlış pozitif (false positive) ile bayt düzeyinde birebir kopyalar.
  2. **Kademe 2 — Algısal Hash (dHash / pHash):** Milisaniye mertebesinde hızlı, yakın zamanlı seri çekim ve hafif yeniden kodlama adayları.
  3. **Kademe 3 — Derin Gömme (CNN / SSCD / CLIP) + İnsan İnceleme Kuyruğu:** Kırpma, ölçekleme ve bakış açısı değişimlerini yakalayan yüksek doğruluklu aşama.

#### Seri Çekimlerde (Burst) En İyi Kare Seçimi (Best-Shot Selection)
Yalnızca netlik (blur/Laplacian) metriğine bakmak insan tercihlerini yansıtmada yetersiz kalmaktadır. Literatürdeki temel çalışmalar:

- **Photo Triage — Chang et al. (SIGGRAPH 2016):** Kişisel fotoğraf albümlerinden derlenen **5.953 seri içinde 15.545 düzenlenmemiş fotoğraf** ve Amazon Mechanical Turk üzerinden toplanan **98.780 ikili (pairwise) insan tercihi** ile standart kıyaslama veri kümesini oluşturmuştur. İkili tercihler **Bradley-Terry modeli** ile küresel sıralamaya dönüştürülmüş; insan kararlarında yalnızca keskinliğin değil, **yüz ifadesi (açık göz, gülümseme), kompozisyon/kadraj kesilmemesi ve poz kalitesinin** belirleyici olduğu ve göreli (pairwise) CNN sıralamasının elle tasarlanmış (hand-crafted) özellikleri açık ara geride bıraktığı kanıtlanmıştır.
- **Light-Head Adversarial Network — Real-time Burst Photo Selection (arXiv:1803.07212):** Photo Triage kıyaslamasında **VGG-16 taban modeli 514.2 MB / 15.5 GFLOPs ile %73.2 ikili doğruluk** elde ederken, hafifletilmiş **SqNet-4+C modeli yalnızca 0.51 MB (~1000× daha küçük) ve 0.17 GFLOPs ile %72.9 ikili doğruluk** yakalamıştır. Bu bulgu, cihaz içi (on-device) gerçek zamanlı en iyi kare sıralamasının son derece hafif modellerle mümkün olduğunu gösterir.
- **Burst Image Quality Assessment (BI-SQA, arXiv:2511.07958, 2025):** Photo Triage (4.175 seri, 11.314 kare) ve SPAQ (934 seri, 3.970 kare) verilerini birleştirerek **5.109 seri / 15.284 görüntülük** birleşik bir seri çekim kalite değerlendirme (BuIQA) kıyaslaması sunmuş; görev odaklı kalite değerlendirmesinin Photo Triage ve SPAQ üzerinde sırasıyla en az `+0.026` ve `+0.016` ikili doğruluk artışı sağladığını göstermiştir.

#### Güvenli ve Yıkıcı Olmayan İnceleme UX Desenleri
Kullanıcı güveni, otomatik temizlik araçlarının en kritik darboğazıdır:
- **Apple Photos "Duplicates" (Yıkıcı Olmayan Birleştirme):** Tekrarları doğrudan silmek yerine özel bir inceleme albümünde gruplar; "Merge" eylemi en yüksek çözünürlüklü/kaliteli kopyayı koruyup diğerlerinin albüm üyeliklerini ve üst verilerini (caption, favori, anahtar kelime) tek kayıtta birleştirir, elenen kopyayı kalıcı silmek yerine 30 günlük "Recently Deleted" kurtarma alanına alır.
- **Google Photos "Photo Stacks":** Yakın zamanlı benzer çekimleri görsel yığınlar halinde toplar, tek bir "Top Pick" (en iyi kare) önerir; kullanıcıya "Keep this, delete rest" yerine varsayılan olarak **yığın içinde saklama** seçeneği sunar ve depolama yönetimini ayrı bir danışmanlık ekranında gösterir.

### (b) Mevcut Kod Tabanımızla Bağlantı

- **`src/contact_sheet.py`:**
  - `compute_dhash_hex(image_path, hash_size=8)` ile 64-bit dHash üretilmektedir.
  - `compute_laplacian_sharpness(image_path)` görüntünün iç %80'lik alanında 3×3 ayrık Laplacian varyansı hesaplayarak bulanıklık/keskinlik skoru üretmektedir.
  - `compute_ui_flatness_ratio(image_path)` düz arka plan oranıyla ekran görüntüsü/sohbet tespiti yapmaktadır.
  - `assign_burst_groups(items, max_distance=5, max_time_gap_seconds=180.0)` 64-bit dHash Hamming mesafesi (`<= 5`) ve 180 saniyelik zaman penceresi ile seri çekim grupları oluşturmakta; her grupta temsilciyi (`is_burst_rep`) `(is_favorite, sharpness_score, -orig_idx)` önceliğiyle seçmektedir.
- **`src/safety.py`:** `FORBIDDEN_RPC_IDS` listesi çöp kutusu (`XwAOJf`), albümden çıkarma (`ycV3Nd`) ve arşivleme (`w7TP3c`) çağrılarını çalışma zamanında `SafetyViolationError` ile engeller. Bu, projemizin **salt-danışmanlık (advisory-only)** kimliğini garanti altına alır.
- **`src/cluster_planner.py` ve `src/preview_report.py`:** Faz 3 Dry-Run planı ve HTML önizleme raporu, kullanıcıya etkileşimli inceleme arayüzü sunmak için halihazırda ideal bir yüzeydir; ancak şu an tekrar grupları, elenen seri çekimler ve tahmini depolama tasarrufu metrikleri bu rapora ayrı bir "Temizlik & Tasarruf Önerileri" sekmesi olarak yansıtılmamaktadır.

### (c) Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Yıkıcı Olmayan "Tekrar ve Depolama Tasarrufu Danışman Raporu" (HTML + CSV/JSON):**
  - `assign_burst_groups` çıktılarını ve varsa bayt/boyut üst verilerini kullanarak `src/preview_report.py` içine salt-okunur bir **"Tekrar ve Seri Çekim İnceleme"** bölümü ekleyin.
  - Her grup için: (1) Önerilen En İyi Kare ("Keeper"), (2) Yedek/Tekrar Adayları (yan yana küçük önizleme + keskinlik + çözünürlük + dosya boyutu), (3) **Tahmini Kazanılabilir Depolama (MB/GB)** ve (4) Google Fotoğraflar'da manuel inceleme için doğrudan link/ID dışa aktarımı (`duplicate_advisory.csv` / `.json`) sunun. Hiçbir silme RPC'si eklenmez.
- **[P1] Çok Sinyalli En İyi Kare (Best-Shot) Skorlama ve "Yalnızca Temsilciyi Albümle" Seçeneği:**
  - `assign_burst_groups` içindeki temsilci seçim kriterini salt `(is_favorite, sharpness_score)` yerine bileşik bir puana yükseltin:
    $$\text{Score}_{\text{best}} = w_1 \cdot \text{Sharpness}_{\text{norm}} + w_2 \cdot \text{Resolution}_{\text{norm}} + w_3 \cdot \text{FaceQuality/OpenEye} + w_4 \cdot \mathbb{I}[\text{is\_favorite}] - w_5 \cdot \text{UI\_Flatness}$$
  - Kullanıcıya yapılandırılabilir bir `album_include_burst_non_reps: bool = True` (veya yalnızca temsilci modu) bayrağı sunarak tematik albümlerin 10 adet neredeyse aynı seri çekimle şişmesini önleyin (orijinaller kütüphanede dokunulmadan kalır).
- **[P2] Hafif İkili Sıralayıcı (Light-Head Pairwise Ranker) ve Kademeli Tekrar Tarama:**
  - `SqNet-4+C` / BI-SQA yaklaşımından esinlenen hafif bir ONNX göreceli kalite sıralayıcısı ile yüz ifadesi + kadraj dengesini puanlayın; 2+ karelik seri çekimlerde yalnızca Laplacian varyansının kaçırdığı "gözü kapalı ama net" kareleri eleyin.

---

## 2. Otomatik Albüm Kapak Fotoğrafı ve Öne Çıkan (Highlight) Seçimi

### (a) Literatür ve Teknik Bulgular

İyi bir albüm kapağı veya öne çıkan (highlight) özeti seçmek, yalnızca en yüksek estetik puanlı $K$ fotoğrafı seçmekle çözülemez; çünkü yüksek puanlı kareler genellikle aynı sahnenin tekrarlarıdır. Akademik literatür bu problemi **kalite (quality/importance) + temsiliyet (representativeness) + çeşitlilik (diversity)** üçgeninde modeller:

#### Altmodüler Özetleme (Submodular Image Collection Summarization)
- **Tschiatschek et al. (NeurIPS 2014) — "Learning Mixtures of Submodular Functions for Image Collection Summarization":** Kişisel fotoğraf koleksiyonlarının özetlenmesini **monoton altmodüler (submodular) fonksiyonların dışbükey karışımı** olarak formüle etmiştir.
  - Altmodülerlik, **azalan marjinal getiri (diminishing returns)** özelliğini matematiksel olarak garanti eder: bir sahne veya kişi özet kümesine eklendikten sonra aynı sahneden ikinci bir karenin marjinal katkısı sert biçimde düşer.
  - Çalışmada **594 bileşenli altmodüler fonksiyon** ailesi büyük marjlı yapısal öğrenme (large-margin structured prediction) ile öğrenilmiş, 14 kişisel koleksiyon üzerinde **V-ROUGE** (metin özetlemedeki ROUGE'un görsel karşılığı) metriği tanımlanmıştır. Açgözlü (greedy) maksimizasyon algoritması, NP-zor altküme seçimi problemine teorik olarak $(1 - 1/e) \approx \%63.2$ yaklaşıklık garantisi verir.

#### Belirleyici Nokta Süreçleri (Determinantal Point Processes — DPP)
- **Kulesza & Taskar / L-Ensemble DPP Formülasyonu:** Bir fotoğraf koleksiyonu $V$ üzerindeki pozitif yarı-belirli çekirdek matrisi $L \in \mathbb{R}^{n \times n}$ için herhangi bir altküme $S \subseteq V$ seçilme olasılığı:
  $$P_L(S) = \frac{\det(L_S)}{\det(I + L)}, \quad L_{ij} = q_i \cdot \phi_i^\top \phi_j \cdot q_j$$
  şeklinde tanımlanır. Burada $q_i > 0$ karenin **içsel kalitesini** (estetik, keskinlik, yüz kalitesi, olay önemi), $\phi_i \in \mathbb{R}^d$ ise birim-normlu **semantik/görsel gömme vektörünü** temsil eder.
  - Geometrik yorum: $\det(L_S)$, seçilen vektörlerin oluşturduğu paralelkenarın hacminin karesidir. Birbirine çok benzeyen iki fotoğraf ($\phi_i^\top \phi_j \approx 1$) seçilirse determinant sıfıra yaklaşır; böylece DPP **yüksek kaliteli ve birbirini tekrar etmeyen** özet kareleri doğal olarak dengeler.

#### Olaya Özgü Görüntü Önemi (Event-Specific Image Importance — CUFED & PEC)
- **Wang et al. (CVPR 2016 — CUFED & BMVC 2017 — PEC / ML-CUFED):** Genel görsel estetik veya ilginçlikten farklı olarak **olaya özgü önem (event-specific image importance)** kavramını ortaya koymuştur. Örneğin bir "doğum günü" albümünde pasta kesimi veya mum üfleme karesi teknik olarak daha karanlık olsa bile sokak manzarasından çok daha önemlidir; bir "gezi" albümünde ise ikonik mimari ve geniş manzara öne çıkar.
  - BMVC 2017 çalışmasında **CNN-LSTM-Iterative** mimarisi, albüm olay tanıma ve kare bazlı önem tahmini görevlerini birlikte çözerek **ML-CUFED** veri kümesinde **%84.5 Ortalama Doğruluk / `0.786` F1**, **PEC** veri kümesinde ise **%87.9 Ortalama Doğruluk** elde etmiştir (tekil CNN-recognition tabanları sırasıyla %82.9 ve %84.5).
- **Hierarchically-Attentive RNN — Yu et al. (EMNLP 2017):** Albüm özetleme ve hikâyeleştirme için hiyerarşik dikkat (attention) mekanizmalı Photo Selector modülü ile albüm içeriğini en iyi temsil eden kareleri uçtan uca seçmiştir.
- **Albüm Öne Çıkan Önerisi (Album Highlight Recommendation — ECCV 2026):** PEC (500 albüm) ve CUFED (410 albüm) veri kümelerinden çok-olaylı/çok-sahnelli albümleri 5 bağımsız işaretleyiciyle ikili highlight olarak yeniden etiketleyen bu güncel kıyaslamada çarpıcı bir bulgu rapor edilmiştir: **Dondurulmuş omurgalar üzerinde doğrusal yoklama (linear probing) yapıldığında CLIP tabanlı modeller, DINOv2 serisini geride bırakmıştır.** Bu durum, albüm öne çıkan seçiminde **semantik anlamın salt uzamsal/doku detaylarından daha belirleyici** olduğunu ve çok-kipli büyük dil modellerinin (MLLM) 0–5 olasılık ağırlıklı beklenen skor ($\hat{S} = \sum_{i=0}^{5} i \cdot \hat{p}_i$) yaklaşımının yüksek başarı sağladığını kanıtlamaktadır.

### (b) Mevcut Kod Tabanımızla Bağlantı

- **`src/contact_sheet.py` (`build_album_sample_sheet`):** Mevcut albümleri Gemini'ye tanıtmak için her albümden en fazla 5 örnek küçük resim seçer (`max_samples=5`), ancak bu örnekler şu an kalite/çeşitlilik/temsiliyet optimizasyonu (DPP veya altmodüler kaplama) ile seçilmemektedir.
- **`src/cluster_planner.py` ve `src/event_segmenter.py`:**
  - Kümeleme aşamasında her fotoğraf için L2-normalize semantik gömme vektörleri, `visual_summary`, `activity_label`, `primary_domain`, `social_context`, `people_labels`, `geo_city` ve küme düzeyinde `infer_cluster_archetype` (ör. `travel_destination`, `social_gathering` vb.) halihazırda üretilmektedir.
  - Bu zengin semantik ve arketip sinyalleri, **olaya özgü önem (PEC/CUFED)** ve **DPP çeşitlilik çekirdeği** için neredeyse hazır girdi niteliğindedir; ancak `PlanDocument` veya `src/preview_report.py` çıktısında henüz "Önerilen Kapak Fotoğrafı" (`recommended_cover_key`) ve "Öne Çıkanlar Şeridi" (`highlight_keys`) alanları bulunmamaktadır.

### (c) Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Deterministik Albüm Kapak Fotoğrafı Seçicisi (`select_album_cover`):**
  - Her önerilen veya mevcut albüm kümesi için `PlanDocument` üretiminde tek bir kapak fotoğrafı önerin. Kapak skoru şu sinyallerin ağırlıklı birleşimi olmalıdır:
    1. **Semantik Merkeziyet (Representativeness):** Fotoğrafın gömme vektörünün küme merkezine (centroid) kosinüs benzerliği.
    2. **Teknik Kalite:** `compute_laplacian_sharpness` normalleştirilmiş skoru + yüksek çözünürlük + düşük `ui_flatness_ratio` (ekran görüntüsü/belge kapak olmasın).
    3. **Seri Çekim ve Favori Önceliği:** Yalnızca `is_burst_rep == True` kareler aday olur; `is_favorite` bonus alır.
    4. **Yatay/Dikey Kompozisyon Uyumu:** Google Fotoğraflar albüm kapakları 16:9 / 4:3 yatay çerçevede kırpıldığı için yatay (landscape) ve yeterli çözünürlüklü karelere bonus verin.
- **[P1] Hızlı Açgözlü DPP (Fast Greedy MAP-DPP) ile Top-$K$ Öne Çıkan (Highlight) Seçimi:**
  - Küme gömme vektörleri $\phi_i$ ve yukarıdaki kalite skoru $q_i$ üzerinden $L_{ij} = q_i (\phi_i^\top \phi_j) q_j$ çekirdeğiyle $O(K^2 N)$ karmaşıklığında **Fast Greedy MAP-DPP** (Cholesky güncellemeli) çalıştırın.
  - Seçilen Top-5 / Top-8 öne çıkan kareyi hem **`build_album_sample_sheet`** (Phase 3 mevcut albüm eşleştirme doğruluğunu doğrudan artırır) hem de **`src/preview_report.py`** HTML önizlemesindeki albüm kartı önizleme şeridi için kullanın.
- **[P2] Arketip Koşullu (PEC-Tarzı) Önem Ağırlıkları ve MLLM Olasılık Skorlaması:**
  - `infer_cluster_archetype` çıktısına göre kalite ağırlıklarını uyarlayın: `travel_destination` kümelerinde mekan/manzara ve belirgin `location_name` sinyaline, `social_gathering` / aile kümelerinde ise yüz/kişi (`people_labels`) ve keskin portrelere daha yüksek ağırlık verin.
  - Sınırda kalan kapak adayları (Top-3) için mevcut Gemini Vision altyapısı üzerinden 0–5 beklenen skor (ECCV 2026 HDA paradigması) ile son kapak seçimini rafine edin.

---

## 3. Kırpılmış, Yeniden Boyutlandırılmış veya WhatsApp ile İletilmiş Kopyaların Orijinallerle Eşleştirilmesi

### (a) Literatür ve Teknik Bulgular

#### Mesajlaşma Uygulamalarının Görüntü Üzerindeki Yıkıcı Etkisi
WhatsApp, Telegram veya sosyal medya üzerinden indirilen/iletilen bir fotoğraf, orijinal kamera çekimiyle aynı sahneyi paylaşmasına rağmen piksel ve üst veri düzeyinde ağır dönüşüme uğrar:

- **Phasm 15 Platform Ampirik Karşılaştırması:** WhatsApp'ın standart fotoğraf gönderim akışı görüntüleri **tahmini JPEG Kalite Faktörü (QF) 50–60** aralığında yeniden kodlar, maksimum çözünürlüğü **960–1600 piksel** bandına indirir (ağır downscaling), **4:2:0 renk alt örneklemesi (chroma subsampling)** ve Baseline JPEG kullanır ve **tüm EXIF verilerini (GPS, kamera modeli, orijinal çekim zamanı `DateTimeOriginal`) tamamen siler**. (Yalnızca "Belge olarak gönder" akışında orijinal dosya ve EXIF korunur.)
- **JPEG Yeniden Sıkıştırma Bilgi Kaybı:** Orijinal niceleme adımı $q_1$ ve yeni niceleme adımı $q_2$ olmak üzere her DCT katsayısı yeniden nicelemeye uğrar:
  $$c' = \left\lfloor \frac{\lfloor c \cdot q_1 + 0.5 \rfloor}{q_2} + 0.5 \right\rfloor$$
  Üstelik platformlar katsayı düzeyinde değil **tam piksel alanında yeniden kodlama (full pixel-domain re-encoding)** yaptığından yuvarlama hataları katlanır; QF 85'ten QF 50'ye düşüşte piksel alanı yeniden kodlamada bit hata oranı (BER) %15–25 düzeyine fırlar.
- **Neden dHash ve Semantik Gömmeler Tek Başına Yetersizdir?**
  - **64-bit dHash:** 9×8 gri ölçekli yatay gradyanlara dayandığı için basit bir **%15–20 kırpma (crop)**, **en-boy oranı değişimi** veya **ekran görüntüsü çerçevesi** tüm gradyan hizasını bozar ve Hamming mesafesini hızla eşik dışına taşır.
  - **Genel Semantik Gömmeler (CLIP / metin gömmeleri):** "Aynı sahne/konsept" sorusunu yanıtlar; iki farklı günde çekilmiş Eyfel Kulesi fotoğrafını yüksek benzerlikle eşleştirirken, ağır kırpılmış bir kopyayı kaçırabilir.

#### ISC21 (DISC21) Kıyaslaması ve Meta AI SSCD (CVPR 2022)
Kopya tespiti (image copy detection) literatürü, **NeurIPS 2021 Image Similarity Challenge (ISC21)** ve Meta AI'ın **SSCD** modeli ile köklü bir dönüşüm geçirmiştir:

- **DISC21 Veri Kümesi ve Değerlendirme (Douze et al., NeurIPS 2021; Papakipos et al., PMLR 2022):** Gerçek üretim sistemlerindeki "samanlıkta iğne" (needle-in-haystack) senaryosunu modellemek üzere **1 milyon referans görüntüsü** (çoğunluğu eşleşmeyen dikkat dağıtıcılar) ve güçlü dönüşümlere (kırpma, döndürme, renk/kontrast değişimi, metin/emoji bindirme, yeniden sıkıştırma, ekran görüntüsü) uğramış sorgulardan oluşur.
  - **Kritik Bulgu — Skor Normalizasyonu (Score Normalization):** DISC21 sonuçları, sorgu bazlı ortalama kesinlik (`mAP`) ile küresel eşik altındaki mikro ortalama kesinlik (`μAP`) arasında büyük fark oluşabildiğini göstermiştir. Sorgu gömmesini arka plan (eğitim/referans dağılımı) en yakın komşularına göre normalize etmek (ör. $s'(q, r) = s(q, r) - \beta \cdot \frac{1}{k}\sum_{i=1}^k s(q, n_i)$) tüm yarışmacılarda `μAP` skorunu dramatik biçimde yükseltmiştir.
- **Meta AI SSCD — Self-Supervised Descriptor for Image Copy Detection (Pizzi et al., CVPR 2022):**
  - SimCLR tabanlı öz-denetimli karşıtlık (contrastive) öğrenmesini kopya tespitine uyarlar.
  - **Kozinüs / Kolektif Entropi Düzenlileştirmesi (Differential Entropy Loss):** Gömmeleri birim hiperküre üzerinde tekdüze yayarak tek başına **`+10%` mutlak doğruluk artışı** sağlar; güçlü kopya artırımları (blur, crop, JPEG, overlay) **`+6.2%`**, alan kaymasının (domain shift) azaltılması **`+4.7%`** ek katkı sunar.
  - **Copydays (CD10K) Kıyaslama Sonuçları (mAP):**

| Model | Omurga (Trunk) | Boyut (Dims) | Giriş Boyutu | CD10K Strong (mAP) | CD10K Full (mAP) |
| :--- | :--- | :---: | :--- | :---: | :---: |
| Multigrain (Berman et al.) | ResNet50 | 1500 | long 800 | 82.3% | 77.3% |
| DINO (Caron et al.) | ViT-B/16 | 1536 | — | 82.8% | 92.3% |
| DINO (Caron et al.) | ViT-B/8 | 1536 | — | 86.1% | 88.4% |
| **SSCD** | **ResNet50** | **512** | **short 288** | **86.6%** | **98.1%** |
| **SSCD** | **ResNet50** | **512** | **long 800** | **90.0%** | **93.9%** |
| **SSCDlarge** | **ResNeXt101** | **1024** | **short 288** | **91.8%** | **98.7%** |
| **SSCDlarge** | **ResNeXt101** | **1024** | **long 800** | **93.6%** | **97.1%** |

- **Endüstri Standardı Olarak SSCD ve DINOv2 İlişkisi:** SSCD, yalnızca içerik moderasyonunda değil, temel modellerin (foundation models) eğitim verisi tekrar temizliğinde de fiili standart hâline gelmiştir. **DINOv2**, **DINOv3**, **Llama 3** ve **Stable Diffusion 3** eğitim veri kümelerini kopyalardan arındırmak için doğrudan **SSCD** parmak izlerini kullanmaktadır. DINOv2 kendisi güçlü bir genel amaçlı görsel temsil sunsa da, **kopya tespiti (copy detection)** ile **semantik sınıflandırma** arasında doğal bir ödünleşim vardır: SSCD özellikle kırpma/yeniden sıkıştırma altında yüksek kesinlikli (düşük yanlış pozitif) kopya eşleştirme için optimize edilmiştir.

### (b) Mevcut Kod Tabanımızla Bağlantı

- **`src/contact_sheet.py` (`assign_burst_groups`):**
  - Mevcut gruplama **iki nedenle** WhatsApp/sosyal medya kopyalarını orijinallerle eşleştiremez:
    1. **Zaman Penceresi Engeli (`max_time_gap_seconds=180.0`):** WhatsApp EXIF çekim tarihini sildiği için indirilen kopyanın zaman damgası (`taken_at_ms`) sohbetten indirildiği an (günler/aylar sonra) veya `None` olur; 180 saniyelik pencere bu kopyayı orijinalden tamamen koparır.
    2. **dHash Kırpma/Yeniden Boyutlandırma Hassasiyeti:** Kırpılmış, WhatsApp'ta yeniden sıkıştırılmış veya Instagram/Snapchat ekran görüntüsü alınmış kopyalarda 64-bit dHash Hamming mesafesi `max_distance=5` sınırını kolayca aşar.
- **`src/embeddings.py` (`compute_csls`):** Kod tabanımızda halihazırda hubness etkisini bastıran **CSLS (Cross-Domain Similarity Local Scaling)** uygulanmıştır. Bu matematiksel yapı, DISC21'deki **skor normalizasyonu** fikriyle doğrudan örtüşür ve kopya tespiti vektörleri için de kolayca yeniden kullanılabilir.
- **`src/cluster_planner.py`:** Mevcut vektör kümeleme, metin tabanlı semantik gömmeler (`gemini-embedding-001` / yerel TF-IDF / Ollama) üzerinden çalışır. Bu gömmeler tematik albümleme için doğru araçtır ancak "bu WhatsApp dosyası şu orijinal fotoğrafın kırpılmış kopyasıdır" sorusunu çözmek için ayrı bir **kopya parmak izi (copy-fingerprint) katmanı** gerekir.

### (c) Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Zaman Penceresinden Bağımsız SSCD-ResNet50 (512-d) Kopya Parmak İzi Modülü:**
  - Küçük resimler (512px veya 288px) üzerinde yerel olarak çalışabilen önceden eğitilmiş **SSCD-ResNet50 (512-d, TorchScript/ONNX)** çıkarıcısını opsiyonel bir yan modül (`src/copy_detector.py`) olarak ekleyin.
  - Tüm kütüphane üzerinde zaman damgası filtresi olmaksızın (`max_time_gap=None`) kosinüs benzerliği + mevcut `compute_csls` (veya DISC21 tarzı arka plan normalizasyonu) ile yüksek güvenli kopya çiftlerini (`score_norm >= τ`) tespit edin.
- **[P1] Orijinal–Kopya Soy Ağacı (Lineage) ve WhatsApp Sezgisel Sınıflandırıcısı:**
  - Eşleşen her kopya çiftinde hangisinin **Orijinal (Master)**, hangisinin **İndirilmiş/İletilmiş Kopya (Derivative)** olduğunu belirleyen deterministik bir skorlayıcı ekleyin:
    - Çözünürlük (`width × height`) ve dosya boyutu üstünlüğü,
    - EXIF kamera/GPS bilgisinin varlığı,
    - Dosya adı kalıpları (`IMG-YYYYMMDD-WA\d+`, `Screenshot_`, `received_`, `-edited`),
    - Daha erken güvenilir `taken_at_ms` damgası.
  - **Yıkıcı Olmayan Aksiyon:** Kopyayı silmek yerine (1) danışman raporunda "WhatsApp/Kırpılmış Kopya → Orijinali Mevcut" olarak işaretleyin, (2) WhatsApp kopyası EXIF'siz olduğu için yanlış tarihli/sahipsiz kalmışsa **orijinalinin albüm atamasını miras almasını veya albüme mükerrer eklenmemesini** önerin.
- **[P2] Aşırı Kırpma ve Ekran Görüntüsü İçin Çoklu-Kırpma / Yerel Doğrulama:**
  - SSCD skoru sınırda kalan (`0.55–0.75`) aday çiftlerde 2×2 alt-kırpma (multi-crop) veya hafif yerel anahtar nokta (SIFT/ORB RANSAC geometrik doğrulama) uygulayarak bir fotoğrafın telefon ekran görüntüsü içine gömülü kopyalarını sıfır yanlış pozitif hedefiyle doğrulayın.

---

## 4. Albüm İçi Semantik Hikâyeleştirme (Visual Storytelling) ve Görsel/Kronolojik Sıralama

### (a) Literatür ve Teknik Bulgular

Bir albümün yalnızca *hangi* fotoğrafları içerdiği değil, *hangi sırayla* sunulduğu da izleyicinin algıladığı kaliteyi doğrudan değiştirir:

- **VIST / SIND v.1 — Visual Storytelling (Huang et al., NAACL 2016):** Tekil görüntü altyazılamasından (image captioning) farklı olarak sıralı görsel anlatı görevini tanımlayan ilk büyük ölçekli veri kümesidir (**81.743 benzersiz fotoğraf, 20.211 dizi**; tam albüm sürümünde ~10.000 albüm ve ~200.000 fotoğraf, her albüm için 5 sıralı kareden oluşan tutarlı öyküler).
- **Hierarchical Photo-Scene Encoder (AAAI 2019, arXiv:1902.00669):** Albüm içindeki fotoğrafları önce sahne/alt-olay düzeyinde hiyerarşik olarak kodlayıp ardından tutarlı anlatı dizileri üreten ve bir yeniden yapılandırıcı (reconstructor) ile albüm anlamını koruyan mimariyi sunmuştur.
- **Learning to Select and Order Vacation Photographs (Sadeghi et al., WACV 2015):**
  - İnsan kullanıcı çalışmalarıyla **hem fotoğraf seçiminin hem de albüm içi sıralamanın** insan tercihleri üzerinde istatistiksel olarak anlamlı bir etkiye sahip olduğunu göstermiştir.
  - Problem, **Yapısal SVM (Structured SVM)** çerçevesinde iki grup potansiyelle modellenmiştir:
    1. **Tekil (Unary) Terimler:** Belirli bir fotoğraf türünün albümün belirli konumlarında (ör. açılışta geniş mekan/tabela, ortada ana aktivite, kapanışta gün batımı/grup portresi) yer alma tercihi.
    2. **İkili (Pairwise) Terimler:** (i) *Dışlama (exclusion)* — birbirine çok benzeyen karelerin ardışık seçilmemesi, (ii) *Yerel sıralama tutarlılığı* — komşu karelerin anlatı akışı, (iii) *Uzun erimli tutarlılık* — albümün başlangıcı ile bitişi arasındaki görsel/tematik bütünlük.
- **Framing the Sequence: Genre-Aligned Photo Curation via Shot-Scale Embedding (MDPI Electronics 2025):**
  - Çoğu otomatik kürasyon sisteminin tekil kare estetiğine odaklanıp **çekim ölçeği ritmini (shot-scale rhythm: geniş/establishing → orta/medium → yakın/close-up)** göz ardı ettiğini vurgular.
  - 3.000 elle etiketlenmiş test karesi üzerinde çekim ölçeği sınıflandırıcısı **%69.9 Top-1 doğruluk (`F1 = 0.646`)** elde etmiş; türe uyarlanmış sıralama, rastgele karıştırılmış tabanlara göre gizli uzay (latent-space) mesafesini **%22.7 azaltmıştır**.
  - `n = 24` katılımlı Likert ölçekli kullanıcı çalışması, bu yaklaşımın özellikle görsel ritim algısını (film/medya uzmanları arasında belirgin biçimde) iyileştirdiğini ve cihaz içi çalışmaya uygun düşük gecikmeli olduğunu göstermiştir.
- **Renk, Kompozisyon ve Görsel Akış İlkeleri:** Fotoğraf kitabı ve görsel hikâyeleştirme literatürü, aynı odak uzaklığındaki veya tamamen aynı kompozisyondaki iki karenin arka arkaya dizilmemesini; buna karşın komşu karelerin **renk sıcaklığı/palet uyumu (CIELAB/HSV)** ve **kontrast dengesi** bakımından yumuşak geçişler yapmasını önerir.

### (b) Mevcut Kod Tabanımızla Bağlantı

- **`src/event_segmenter.py` ve `src/cluster_planner.py`:**
  - `segment_photo_moments` ve `segment_trip_episodes` fonksiyonları fotoğrafları halihazırda makro zaman/gezi epizotlarına ayırmaktadır.
  - Ayrıca her kare için `visual_summary`, `activity_label`, `primary_domain`, `geo_city` ve `mobility_state` bilgileri veritabanında tutulmaktadır.
- **Google Fotoğraflar Platform Kısıtı ve Güvenlik Sınırı:**
  - `src/safety.py`, Google Fotoğraflar'daki zaman damgalarını değiştiren `DaSgWe` RPC'sini yasaklar. Google Fotoğraflar albüm içi sıralamayı varsayılan olarak kronolojik (veya eklenme sırasına göre) yapar.
  - Bu nedenle **albüm içi hikâyeleştirme ve görsel sıralama**, öncelikle (1) **HTML Önizleme Raporu (`src/preview_report.py`)** içindeki "Hikâye Akışı / Öne Çıkanlar" görünümünde, (2) albüme ekleme sırasının kontrol edilebildiği salt-eklemeli yeni albüm oluşturma akışında ve (3) yerel dışa aktarım / fotoğraf kitabı / slayt gösterisi çıktılarında yüksek değer üretir.

### (c) Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Hibrit Kronolojik-Epizot + Görsel Tutarlılık Sıralayıcısı (HTML Önizleme & Dışa Aktarım):**
  - Albüm içi sıralamada **makro düzeyde kronolojik/epizot akışını (`segment_trip_episodes` / `segment_photo_moments`) koruyun**, ancak her epizot içinde (1) seri çekim tekrarlarını gizleyip yalnızca `is_burst_rep` karelerini öne çıkarın, (2) zaman damgası eksik (ör. WhatsApp) kareleri en yakın semantik/görsel komşusunun yanına yerleştirin.
- **[P1] Renk Paleti (CIELAB) ve Çekim Ölçeği (Shot-Scale) Ritim Optimizasyonu:**
  - Her kare için baskın 3 renk (CIELAB uzayı) ve kabaca çekim ölçeği (geniş manzara / orta plan / yakın yüz portresi — yüz kutusu alanı oranı veya VLM etiketiyle) çıkarın.
  - "Kürasyonlu Hikâye Görünümü" (Curated Story Mode) için bir epizot veya tarih-bağımsız tematik albüm (ör. *Kahve & Kafe Anları*, *Mimari Detaylar*) içinde komşu kareler arası **renk geçiş yumuşaklığı + yakın tekrar dışlama + açılışta geniş plan (establishing shot)** kısıtlarını çözen hafif bir açgözlü/2-opt sıralayıcı (TSP-benzeri) uygulayın.
- **[P2] VIST Tarzı Çok-Kipli Bölüm Başlıkları ve Anlatı Özetleri:**
  - Seçilen Top-5/Top-8 DPP öne çıkan karesini mevcut Gemini text/vision hattına vererek HTML önizleme raporunda her albüm ve alt-epizot için kısa, doğal Türkçe/İngilizce **bölüm anlatısı (chapter narrative)** üretin (Google Fotoğraflar açıklamalarını değiştirmeden, tamamen yerel önizleme/dışa aktarım katmanında).

---

## Özet Öncelik Matrisi (P0 / P1 / P2)

| Öncelik | Alt Alan | Özellik / Modül | Hedef Dosyalar | Güvenlik / Etki |
| :---: | :--- | :--- | :--- | :--- |
| **P0** | 1. Tekrar & Tasarruf | Yıkıcı Olmayan Tekrar & Depolama Tasarrufu Danışman Raporu (HTML + CSV/JSON) | `src/preview_report.py`, `src/contact_sheet.py` | Salt-okunur / Danışmanlık; sıfır silme riski |
| **P0** | 2. Kapak & Öne Çıkan | Deterministik Albüm Kapak Fotoğrafı Seçicisi (merkeziyet + keskinlik + yatay kadraj + anti-gürültü) | `src/cluster_planner.py`, `src/models.py` | Albüm kartı ve önizleme kalitesinde anında artış |
| **P0** | 3. Kopya Eşleştirme | Zaman penceresiz SSCD-ResNet50 (512-d) + CSLS skor normalizasyonlu kopya tespiti | `src/copy_detector.py` (yeni), `src/embeddings.py` | WhatsApp/kırpılmış kopyaları yakalar |
| **P0** | 4. Hikâye Sıralama | Hibrit Kronolojik-Epizot + EXIF'siz kare yerleştirme + seri çekim daraltma | `src/preview_report.py`, `src/event_segmenter.py` | Dağınık/EXIF'siz albüm akışını düzeltir |
| **P1** | 1. Tekrar & Tasarruf | Çok sinyalli Best-Shot skoru + `album_include_burst_non_reps` yapılandırma seçeneği | `src/contact_sheet.py`, `src/config.py` | Albümlerde seri çekim şişmesini önler |
| **P1** | 2. Kapak & Öne Çıkan | Fast Greedy MAP-DPP Top-$K$ Öne Çıkan seçici (`build_album_sample_sheet` + HTML şerit) | `src/contact_sheet.py`, `src/cluster_planner.py` | Mevcut albüm eşleştirme doğruluğunu artırır |
| **P1** | 3. Kopya Eşleştirme | Orijinal–Kopya Soy Ağacı (Master vs. WhatsApp/Derivative) sınıflandırıcısı | `src/copy_detector.py`, `src/preview_report.py` | Doğru kopyayı koruma tavsiyesi verir |
| **P1** | 4. Hikâye Sıralama | CIELAB renk geçişi + çekim ölçeği (shot-scale) ritim sıralayıcısı (tematik albümler için) | `src/preview_report.py`, `src/cluster_planner.py` | Görsel akış ve estetik tutarlılık |
| **P2** | 1. Tekrar & Tasarruf | Hafif ONNX ikili seri çekim kalite sıralayıcısı (`SqNet-4+C` / BI-SQA tarzı) | `src/quality_ranker.py` (yeni) | Gözü kapalı / zayıf ifade elemesi |
| **P2** | 2. Kapak & Öne Çıkan | Arketip koşullu (PEC) önem ağırlıkları + Top-3 MLLM olasılık ağırlıklı kapak seçimi | `src/cluster_planner.py`, `src/vision_analyzer.py` | Olaya özgü en anlamlı kapak |
| **P2** | 3. Kopya Eşleştirme | Sınırda adaylar için multi-crop + yerel geometrik doğrulama (SIFT/ORB RANSAC) | `src/copy_detector.py` | Ekran görüntüsü içi aşırı kırpmaları çözer |
| **P2** | 4. Hikâye Sıralama | VIST tarzı çok-kipli bölüm anlatısı ve yerel hikâye kartı üretimi | `src/preview_report.py`, `src/cluster_planner.py` | Zengin anlatımlı yerel arşiv deneyimi |

---

## Kaynaklar ve Referanslar

| # | Başlık / Çalışma | Yazar / Kurum / Yayın | Alt Alan | URL |
| :---: | :--- | :--- | :---: | :--- |
| 1 | Comparative Evaluation of Perceptual Hashing and Deep Embedding Methods for Robust and Efficient Image Deduplication | MDPI Electronics (2026) | 1 | https://www.mdpi.com/2079-9292/15/7/1493/htm |
| 2 | Automatic Triage for a Photo Series (Photo Triage) | Chang, Yu, Wang, Ashley, Finkelstein (ACM TOG / SIGGRAPH 2016) | 1 | https://pixl.cs.princeton.edu/pubs/Chang_2016_ATF/chang2016-triage-preprint.pdf |
| 3 | Real-time Burst Photo Selection Using a Light-Head Adversarial Network | arXiv:1803.07212 | 1 | https://arxiv.org/html/1803.07212v1 |
| 4 | Burst Image Quality Assessment: A New Benchmark and Unified Framework for Multiple Downstream Tasks (BI-SQA) | arXiv:2511.07958 (2025) | 1 | https://arxiv.org/html/2511.07958v1 |
| 5 | Immich Duplicate Handling at 100k Photos: What Actually Works | Big Iron Engineering Guide | 1 | https://www.bigiron.cc/guides/immich-duplicate-handling-at-100k-photos-what-actually-works |
| 6 | How to Remove Duplicate Photos in Google Photos (Photo Stacks & Built-In Tools) | Digital Declutterer | 1 | https://digitaldeclutterer.com/how-find-delete-duplicate-photos-google-photos |
| 7 | Learning Mixtures of Submodular Functions for Image Collection Summarization | Tschiatschek, Iyer, Wei, Bilmes (NeurIPS 2014) | 2 | https://people.ece.uw.edu/bilmes/p/mypubs/sebastian2014-submod-image-sum.pdf |
| 8 | Recognizing and Curating Photo Albums via Event-Specific Image Importance (PEC & ML-CUFED) | Wang, Lin, Shen, Mech, Miller, Cottrell (BMVC 2017 / arXiv:1707.05911) | 2 | https://ar5iv.labs.arxiv.org/html/1707.05911 |
| 9 | Event-Specific Image Importance (CUFED) | Wang, Lin, Shen, Mech, Miller, Cottrell (CVPR 2016) | 2 | https://openaccess.thecvf.com/content_cvpr_2016/papers/Wang_Event-Specific_Image_Importance_CVPR_2016_paper.pdf |
| 10 | Finding Highlight Images In Your Albums: From Benchmark To... (Album Highlight Recommendation) | ECCV 2026 | 2 | https://media.eventhosts.cc/Conferences/ECCV2026/pdfs/8495.pdf |
| 11 | Hierarchically-Attentive RNN for Album Summarization and Storytelling | Yu, Bansal, Berg (EMNLP 2017) | 2, 4 | https://aclanthology.org/D17-1101.pdf |
| 12 | A Self-Supervised Descriptor for Image Copy Detection (SSCD) | Pizzi, Roy, Ravindra, Goyal, Douze — Meta AI (CVPR 2022 / arXiv:2202.10261) | 3 | https://ar5iv.labs.arxiv.org/html/2202.10261 |
| 13 | The 2021 Image Similarity Dataset and Challenge (ISC21 / DISC21) | Douze et al. — Meta AI (NeurIPS 2021 / arXiv:2106.09672) | 3 | https://ar5iv.labs.arxiv.org/html/2106.09672 |
| 14 | Results and Findings of the 2021 Image Similarity Challenge | Papakipos et al. (PMLR 2022 / arXiv:2202.04007) | 3 | https://ar5iv.labs.arxiv.org/html/2202.04007 |
| 15 | Copy Detection Research Overview (SSCD in DINOv2, DINOv3, Llama 3, SD3) | Ed Pizzi | 3 | https://edpizzi.com/research/copy-detection |
| 16 | Does WhatsApp Compress Photos? 15 Platforms Tested | Phasm Engineering Benchmark | 3 | https://phasm.app/blog/how-15-platforms-process-your-photos |
| 17 | Visual Storytelling (VIST / SIND v.1) | Huang et al. (NAACL 2016 / arXiv:1604.03968) | 4 | https://www.alphaxiv.org/abs/1604.03968 |
| 18 | Hierarchical Photo-Scene Encoder for Album Storytelling | AAAI 2019 (arXiv:1902.00669) | 4 | https://arxiv.org/html/1902.00669v1 |
| 19 | Learning to Select and Order Vacation Photographs | Sadeghi, Tena, Baumberg, Sigal (WACV 2015) | 4 | https://www.cs.ubc.ca/~lsigal/Publications/wacv2015sadeghi.pdf |
| 20 | Framing the Sequence: Genre-Aligned Photo Curation via Shot-Scale Embedding | MDPI Electronics (2025) | 4 | https://www.mdpi.com/2079-9292/14/17/3434 |
