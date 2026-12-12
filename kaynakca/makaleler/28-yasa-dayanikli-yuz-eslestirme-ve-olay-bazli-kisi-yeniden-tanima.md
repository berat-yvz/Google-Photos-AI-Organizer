# Yaşa Dayanıklı Yüz Eşleştirme, Kalite Filtreleme ve Olay Bazlı Kişi Yeniden Tanıma

> **Araştırma Alanı:** Alan 28 — Boylamsal (Yaşa Dayanıklı) Yüz Tanıma (AIFR), Kıyafet/Görünüm Tabanlı Kişi Yeniden Tanıma (Person Re-ID) ve Yerel Yüz Kalite Değerlendirmesi (FIQA)  
> **İlgili Modüller:** `src/auth_and_scraper.py` (`run_sync_people`, `discover_people_clusters`), `src/db_schema.py` (`people_clusters`, `photo_people`), `src/database.py` (`upsert_people_clusters`, `replace_person_cluster_photos`), `src/clustering.py` (`apply_session_smoothing`, `compute_people_jaccard`), `src/event_segmenter.py` (`segment_photo_moments`)  
> **Amaç:** Anonim `PERSON_XX` kişi kümeleme hattında (1) bebeklikten yetişkinliğe uzanan çok onyıllı arşivlerde yaşanan kimlik bölünmesini, (2) yüzün görünmediği veya arkadan çekilen etkinlik karelerinde kişi sürekliliğinin kaybolmasını ve (3) düşük kaliteli/aşırı pozlu yüzlerin küme merkezlerini bozmasını akademik literatür ışığında çözmek için mimari yol haritası sunmak.

---

## Yönetici Özeti

Mevcut sistemimizde kişi sinyali, Google Photos'un `photos.google.com/people` arayüzünden salt okunur olarak çekilen küme kimliklerine (`cluster_id`) ve yerel veritabanında (`people_clusters`, `photo_people`) atanan anonim `PERSON_XX` / `PET_XX` kodlarına dayanmaktadır (`src/auth_and_scraper.py`, `src/database.py`). Bu tasarım gizlilik açısından güçlüdür (`send_person_names_to_llm: bool = False`), ancak yalnızca bulut tarafındaki yüz kümeleme çıktısına bağımlı kalmanın üç yapısal kör noktası vardır:

1. **Boylamsal Kimlik Bölünmesi (Longitudinal Split):** Kraniyofasiyal büyüme (özellikle 0–5 yaş arası) ve çok onyıllı yaşlanma nedeniyle Google Photos'un muhafazakâr kümeleme eşikleri aynı kişinin bebeklik, çocukluk ve yetişkinlik fotoğraflarını farklı `cluster_id` değerlerine (`PERSON_01` ve `PERSON_09` gibi) bölebilmektedir.
2. **Yüzü Görünmeyen Etkinlik Kareleri:** Düğün, gezi veya konser gibi etkinliklerde kişilerin arkadan, profilden veya kısmen örtülü (occluded) göründüğü karelerde yüz dedektörleri boş döner; `photo_people` tablosu bu kareleri yakalayamaz ve olay içi kişi ortak-görülme (co-occurrence) grafı eksik kalır.
3. **Düşük Kaliteli Yüzlerin Küme Merkezini Kirletmesi:** İleride yerel yüz gömmesi (local face embedding) veya küme birleştirme eklendiğinde, aşırı kafa pozu (yaw/pitch), hareket bulanıklığı veya yarı örtülme içeren kareler kalite kapısından (FIQA) geçirilmezse küme prototiplerinde (centroid drift) yanlış birleşmelere yol açar.

```mermaid
flowchart TD
    A["Ham Fotoğraf / Yerel Önizleme"] --> B["Yüz Tespiti & 5/478 Landmark<br/>(RetinaFace / MediaPipe)"]
    B --> C{"FIQA Kalite Kapısı<br/>(Poz, Çözünürlük, SER-FIQ/CR-FIQA)"}
    C -- "Yüksek Kalite Yüz" --> D["Yaşa Dayanıklı Yüz Gömmesi<br/>(AdaFace / MagFace / MTLFace)"]
    C -- "Yüz Yok / Düşük Kalite" --> E["Üst-Beden & Kıyafet Kırpımı<br/>(Person Re-ID: OSNet / CLIP-ReID)"]
    D --> F["Boylamsal Kimlik Köprüleme<br/>(Yaş/Zaman Penceresi + Ara Düğüm Grafı)"]
    E --> G["Olay/Oturum İçi Görünüm Kümeleme<br/>(45 dk / 500 m–2 km Pencere + Cannot-Link)"]
    F --> H["Birleşik Anonim Kişi Grafı<br/>(PERSON_XX + Güven Skoru)"]
    G --> H
```

---

## 1. Yaşa Dayanıklı Yüz Tanıma (AIFR) ve Çocukluktan Yetişkinliğe Boylamsal Kimlik Bağlama

### 1.1 Literatür & Teknik Bulgular

Geleneksel yüz tanıma modelleri LFW gibi kısa zaman aralıklı ve yüksek kaliteli kıyaslama setlerinde %99,8+ doğruluk elde etse de, **yaş farkı (age gap)** büyüdüğünde ve özellikle **çocukluk → yetişkinlik** geçişinde ciddi performans düşüşü yaşar:

- **Yetişkinlerde Zaman Aşımı Sınırı:** Deb et al. (*Face Recognition Performance Under Aging*, CVPRW 2017) tarafından yapılan çok düzeyli istatistiksel boylamsal analiz, ticari ve modern yüz eşleştiricilerin yetişkinlerde `FAR = %0,01` düzeyinde `%99` doğrulama başarısını yalnızca **8,5–10,5 yıl** aralığında koruyabildiğini; bu süreden sonra doğrulukta keskin bir düşüş başladığını göstermiştir.
- **Çocuk Yüzü Tanımada Yapısal Zorluk:** *Young Face Aging (YFA)* çalışması (`arXiv:2204.01760`, 2022) ve adli yüz karşılaştırma araştırmaları (PLOS ONE, 2019; Kemelmacher-Shlizerman et al., CVPR 2014), 0–5 yaş grubunda yüz kemik yapısı ve yumuşak doku oranlarının hızla değiştiğini kanıtlamıştır. İnsan gözlemciler dahi 0–7 yaş arası çocukları 20 yıl sonra yalnızca şans düzeyinde (`%52`) tanıyabilmektedir. YFA kıyaslamasında **6 aylık** kısa bir yaş farkında bile eşleşme skorlarında istatistiksel olarak anlamlı bozulma gözlenmiştir.
- **Kalite-Duyarlı Marjin Kayıpları (ArcFace → MagFace → AdaFace):**
  - **ArcFace (Deng et al., CVPR 2019):** Hiperküre üzerinde eklemeli açısal marjin (additive angular margin) kullanır. Kısa yaş farklarında (MORPH-II: `%96,8` TAR@0.01% FAR) güçlüdür, ancak büyük yaş farklarında (AgeDB, 90 yıla kadar boşluk) ve düşük kaliteli çocuk fotoğraflarında TAR değeri dramatik biçimde düşer (`arXiv:2204.01760` deneylerinde ArcFace %58,9 puan kaybı yaşamıştır).
  - **MagFace (Meng et al., CVPR 2021):** Özellik vektörünün büyüklüğünü (feature norm) görüntü kalitesiyle orantılayan uyarlanabilir marjin uygular. YFA veri setinde `FAR = %0,1` noktasında **6 ayda `%98,3`**, **36 ayda `%94,9`** TAR elde ederek çocuklarda kısa/orta vadeli eşleştirmede yalnızca `%3,5` düşüşle ArcFace (`%19,6` düşüş) ve FaceNet-V1 (`%26,2` düşüş) modellerini açık ara geride bırakmıştır.
  - **AdaFace (Kim et al., CVPR 2022):** Özellik normunu görüntü kalitesi vekili (proxy) olarak kullanarak, yüksek kaliteli zor örnekleri vurgularken tanınamayacak kadar bozuk/düşük kaliteli örneklerin gradyan etkisini azaltır; ek bir kalite modülü gerektirmeden düşük çözünürlüklü ve yaş/poza bağlı zorlu veri setlerinde (IJB-B, IJB-C, TinyFace) SOTA sonuçlar verir.
- **Çok Görevli Ayrıştırma (Disentanglement) Yaklaşımları:**
  - **MTLFace (Huang et al., CVPR 2021):** Yaşa dayanıklı yüz tanıma (AIFR) ile yüz yaş sentezini (Face Age Synthesis) ortak çok görevli öğrenme (MTL) çatısında birleştirir. Dikkat tabanlı özellik ayrıştırma (AFD) modülü sayesinde kimlik özelliklerini yaşla değişen bileşenlerden ayırır; **AgeDB-30'da `%96,23`**, **CALFW'de `%95,62`**, **CACD-VS'de `%99,55`** ve **FG-NET (leave-one-out)'te `%94,78`** Rank-1 başarısına ulaşmıştır.
  - **MT-MIM (Hou et al., ICCV 2021):** Karşılıklı bilgi minimizasyonu (Mutual Information Minimization) kullanarak kimlik temsili $x_{\text{id}}$ ile yaş temsili $x_{\text{age}}$ arasındaki istatistiksel bağımlılığı en aza indirir (**AgeDB-30: `%96,10`**, **FG-NET: `%94,21`**).

#### Başlıca AIFR Kıyaslama Veri Setleri ve Model Performansları

| Veri Seti / Protokol | Görüntü / Kişi Sayısı | Yaş Aralığı & Kapsam | Öne Çıkan Yöntemler ve Skorlar |
| :--- | :--- | :--- | :--- |
| **FG-NET** (2002) | 1.002 / 82 | 0–69 yaş (%51,2'si 0–13 yaş; maks. 45 yıl fark) | MTLFace: **%94,78** Rank-1 · MT-MIM: **%94,21** · IResNet+TAL: **%95,43** |
| **CACD / CACD-VS** (2014) | 163.446 / 2.000 | 16–62 yaş (çocuk temsili sınırlı; VS: 4.000 çift) | MTLFace: **%99,55** (CACD-VS) · IResNet+ArcFace: **%99,54–99,88** (yıl alt kümeleri) |
| **AgeDB / AgeDB-30** (2017) | 16.516 / 570 | Doğal ortam (in-the-wild), gürültüsüz yıllık etiket; 30 yıl fark protokolü | MTLFace: **%96,23** · MT-MIM: **%96,10** · ArcFace (R100/MS1MV2): **%98,20** · AdaFace: **%98,05** |
| **CALFW** (Cross-Age LFW) | 12.174 / 5.749 | Büyük yaş farkı içeren zorlu LFW çiftleri | MTLFace: **%95,62** · MagFace (R100): **%96,15** · AdaFace+IIC: **%96,18** |
| **YFA** (Young Face Aging, 2022) | Çocuk boylamsal set | 6–36 ay yaş farkı (çocuklar) | MagFace: **%98,3** (6 ay) / **%94,9** (36 ay) TAR @ %0,1 FAR |

### 1.2 Google Photos `sync-people` Neden Bebek ve Yetişkin Kümelerini Böler?

Tüketici fotoğraf uygulamalarında (Google Photos, Apple Photos, PhotoPrism) yüz kümeleme, yanlış birleştirme (false merge — örn. iki kardeşi veya ebeveyn-çocuğu tek kimliğe birleştirme) riskini en aza indirmek için iki temel mekanizmaya dayanır ve her ikisi de çok onyıllı boşluklarda kırılır:

1. **Ara Düğüm (Bridge-Node) Graf Bağlantısızlığı:** Büyük fotoğraf kütüphanelerinde yaşa bağlı gömme kayması (facial drift), doğrudan 8 yaş ile 40 yaş arasındaki mesafeyi ölçmek yerine aradaki 12, 18, 25, 35 yaş fotoğraflarının oluşturduğu **graf bağlantılılığı (graph connectivity)** üzerinden çözülür. Kişinin dijital arşivi son 5–10 yılı kapsıyor ve çocukluk/bebeklik fotoğrafları sonradan taranıp yüklendiyse aradaki köprü düğümler eksiktir; graf iki ayrı bileşene bölünür.
2. **Tek Sabit Eşik Çıkmazı:** Çocuklukta aynı çocuğun 12 aylık farktaki kosinüs mesafesi (örn. `0.20`), farklı iki kardeşin aynı yaştaki mesafesinden (örn. `0.15`) daha büyük olabilir. Bu nedenle kümeleme eşiği sıkı tutulduğunda tek çocuk birden fazla `cluster_id` üretir.

### 1.3 Mevcut Kod Tabanımızla Bağlantı

- `src/auth_and_scraper.py` içindeki `discover_people_clusters` ve `run_sync_people` işlevleri, Google Photos'tan gelen her `cluster_id` için `db.upsert_people_clusters(...)` çağrısı yapar.
- `src/database.py` (`upsert_people_clusters`, satır 1390–1442) her benzersiz `cluster_id` için kalıcı bir `PERSON_XX` takma adı üretir. Google Photos aynı kişinin bebeklik ve yetişkinlik fotoğraflarını iki ayrı `cluster_id` altında tutuyorsa, yerel SQLite veritabanımızda bunlar `PERSON_03` ve `PERSON_14` gibi iki bağımsız düğüm olarak kalır.
- `src/clustering.py` içindeki `compute_people_jaccard` ve `src/event_segmenter.py` içindeki kişi sayımları (`person_cluster_counts`), bu bölünmüş kimlikleri ayrı kişiler sandığı için aynı aile albümündeki tarihsel sürekliliği yakalayamaz.

**Mevcut Sınırlamalar:**
- `people_clusters` tablosunda kümeler arası "aynı kişi birleştirme" (alias merge / canonical identity mapping) veya küme zaman aralığı (`min_taken_at_ms`, `max_taken_at_ms`) alanı bulunmamaktadır.
- `run_sync_people` yalnızca Google Photos küme listesini çeker; zaman boşluğu analizi veya yerel AIFR gömmesi ile çapraz-yaş aday birleştirme önerisi üretmez.

---

## 2. Kıyafet, Yürüyüş ve Görünüm Tabanlı Kişi Yeniden Tanıma (Person Re-ID)

### 2.1 Literatür & Teknik Bulgular

Kişisel fotoğraf albümlerinde (ör. **PIPA — People in Photo Albums** veri seti) yüzlerin önemli bir kısmı arkadan çekim, aşırı yan profil, güneş gözlüğü veya nesne örtülmesi (occlusion) nedeniyle yüz tanıma için kullanılamaz. Bu durumda **olay içi (session-scoped)** görünüm tabanlı yeniden tanıma devreye girer:

- **Olay Kapsamlı Kıyafet Varsayımı:** Fotoğraf albümü literatürü (Anguelov et al., CVPR 2007; O'Hare & Smeaton, IEEE TMM 2009; Li et al., CVPR 2016; Apple Machine Learning Research, 2021) aynı an/etkinlik penceresindeki fotoğraflarda kişilerin **aynı kıyafeti giydiği** varsayımına dayanır. Apple'ın cihaz içi kişi tanıma mimarisi iki aşamalıdır:
  1. **1. Aşama (Aynı An/Olay İçi):** Yüz ($F_{ij}$) ve üst-beden/kıyafet ($T_{ij}$) gömmeleri ayrı ağlardan çıkarılır; yalnızca aynı *moment* (zaman + konum penceresi) içindeki gözlemlerde birleşik mesafe $D_{ij} = \min(F_{ij}, \alpha F_{ij} + \beta T_{ij})$ kullanılır. Yüz yoksa yalnızca $T_{ij}$ üzerinden kümeleme yapılır.
  2. **2. Aşama (Olaylar Arası):** Kıyafetler günler arasında değiştiği için üst-beden gömmeleri devre dışı bırakılır ve yalnızca yüz gömmeleriyle Hiyerarşik Yığılmalı Kümeleme (HAC) çalıştırılır.
- **Başlıca Person Re-ID Mimarileri:**
  - **OSNet (Zhou et al., ICCV 2019, `arXiv:1905.00953`):** Çok ölçekli özellikleri birleştiren Unified Aggregation Gate (UAG) ve noktasal/derinlemesine (pointwise/depthwise) evrişimler kullanan ultra hafif bir CNN mimarisidir (~2,2M parametre). Standart ResNet-50 tabanlı modellerden bir büyüklük sırası daha küçük olmasına rağmen Market-1501'de `%93,6–94,8` Rank-1 / `%81,0–84,9` mAP, MSMT17'de `%71,0–78,7` Rank-1 / `%43,3–52,9` mAP elde eder. Yerel CPU/düşük VRAM ortamları için en pratik Re-ID gömme çıkarıcısıdır.
  - **TransReID (He et al., ICCV 2021):** Saf Vision Transformer (ViT / DeiT-B/16) tabanlı ilk güçlü Re-ID çerçevesidir. **Jigsaw Patches Module (JPM)** (yama kaydırma ve karıştırma) ile kısmi örtülmelere karşı dayanıklı yerel özellikler öğrenir ve **Side Information Embeddings (SIE)** ile kamera/bakış açısı yanlılığını giderir. Harici poz/iskelet modeline ihtiyaç duymadan **Occluded-Duke** setinde `%55,6–58,1` mAP skoruna ulaşır.
  - **CLIP-ReID (Li et al., AAAI 2023, `arXiv:2211.13977`) & DPL-ReID (`arXiv:2605.19527`):** CLIP görüntü ve metin kodlayıcılarını iki aşamalı öğrenilebilir metin istemleriyle (ID-specific prompt tokens) hizalar; **çıkarım (inference) aşamasında metin kodlayıcısı tamamen atılır**, yalnızca tek bir ViT-B/16 veya ResNet-50 görüntü kodlayıcısı çalıştırılır. MSMT17'de ViT-B/16+SIE+OLP ile `%75,8` mAP / `%89,7` Rank-1'e ulaşarak TransReID'i geçer. Önemli bir literatür bulgusu (CCAF, `arXiv:2406.09198`; CCAN, CVPRW 2018): CLIP-ReID kıyafet rengi ve desenlerine güçlü biçimde odaklanır; bu durum *günler arası* kıyafet değişen senaryolarda (CC-ReID) dezavantaj iken, **aynı 45 dakika / 2 km'lik etkinlik penceresi içinde** arkadan/yandan çekilen kişileri eşleştirmede büyük bir avantaja dönüşür.
- **Yürüyüş (Gait) Sinyalinin Sınırları:** Yürüyüş tanıma (GaitSet, GaitGL vb.) silüet/iskelet dizileri gerektirdiğinden yalnızca video kliplerde (örn. Live Photos veya MP4) uygulanabilir; tekil durağan JPEG karelerde uygulanamaz. Durağan fotoğraf arşivlerinde fiziksel süreklilik **üst-beden kıyafet Re-ID + boy/vücut oranı + aynı karede cannot-link kısıtı** ile sağlanır.

| Model / Yöntem | Mimari / Temel Mekanizma | MSMT17 (mAP / R1) | Occluded-Duke (mAP / R1) | Yerel Fotoğraf Albümü Uygunluğu |
| :--- | :--- | :---: | :---: | :--- |
| **OSNet** (ICCV 2019) | Hafif Omni-Scale CNN + UAG (~2,2M param.) | 52,9 / 78,7 | — | **Çok Yüksek:** Düşük bellek, hızlı CPU/GPU çıkarımı; oturum içi kıyafet eşleştirme için ideal |
| **TransReID** (ICCV 2021) | ViT-B/16 + Jigsaw Patches (JPM) + SIE | 67,4 / 85,3 | 55,6–58,1 / — | **Yüksek:** Poz modeli gerektirmeden kalabalık/örtülü etkinlik karelerinde güçlü |
| **CLIP-ReID** (AAAI 2023) | 2-Aşamalı CLIP İstem Öğrenme (çıkarımda yalnız ViT/R50) | 75,8 / 89,7 | +1,1 mAP (TransReID üstü) | **Yüksek:** Kıyafet/renk/doku semantiğine yüksek duyarlılık; 45 dk pencere için çok güçlü |
| **CCAN** (CVPRW 2018) | Kıyafet Değişimi Farkında Ağ (Clothing-Change Aware) | — (PIPA SOTA) | — | **Kavramsal:** Kıyafet değiştiğinde yüzü, aynıysa gövdeyi ağırlıklandırma ilkesi |

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `src/clustering.py` içindeki `apply_session_smoothing` işlevi halihazırda `max_gap_minutes = 45` ve `max_distance_meters = 500.0` parametreleriyle mikro-oturum sınırlarını çizmektedir; `src/event_segmenter.py` ise `segment_photo_moments` içinde `max_spatial_jump_km = 2.0` ile anlık mekân/olay pencerelerini ayırmaktadır.
- Bu 45 dakikalık / 500 m–2 km'lik pencereler, Re-ID literatüründeki **"aynı kıyafet varsayımı"nın (cloth-consistent moment)** birebir karşılığıdır!
- **Sınırlama:** Şu anda `photo_people` tablosu yalnızca yüz kümesi bulunan fotoğrafları içerir. Aynı etkinlik penceresindeki arkadan çekilmiş bir fotoğrafta yüz yoksa `photo_people` boş kalır ve `compute_people_jaccard` (`src/clustering.py`) bu kareyi diğer etkinlik kareleriyle kişi bazlı bağlayamaz. Ayrıca aynı fotoğrafta tespit edilen farklı beden kutuları için yerel bir `cannot-link` kısıtı henüz tanımlı değildir.

---

## 3. Yerel Yüz İşaret Noktası Kalite Filtreleme (Poz, Oklüzyon, Aydınlatma)

### 3.1 Literatür & Teknik Bulgular

Biyometrik kalite değerlendirmesi (Face Image Quality Assessment — FIQA), genel görüntü kalitesinden (BRISQUE, NIQE) farklı olarak bir yüz kırpımının **tanıma modelindeki ayrıştırılabilirlik faydasını (biometric utility)** ölçer:

- **SER-FIQ (Terhörst et al., CVPR 2020):** Etiketli kalite verisi gerektirmeyen **denetimsiz (unsupervised)** bir yöntemdir. Hizalama yapılmış yüz görüntüsü, konuşlandırılmış yüz tanıma ağının (örn. ArcFace) rastgele dropout alt ağlarından geçirilir. Çıkan gömme vektörleri arasındaki varyans/dağılım ne kadar düşükse (temsil ne kadar kararlıysa) kalite skoru o kadar yüksektir. Yüz tanıma ağıyla aynı model üzerinde çalıştırıldığında (`SER-FIQ on ArcFace`) en yüksek FNMR düşüşünü sağlar; örneğin aydınlatma yönü farkı altında FNMR'yi `%58,89` oranında azaltabildiği raporlanmıştır.
- **CR-FIQA (Boutros et al., CVPR 2023):** Eğitim sırasında örneğin açısal uzayda kendi sınıf merkezine ve en yakın negatif sınıf merkezine olan göreceli konumunu (**Sample Relative Classifiability**) tahmin etmeyi öğrenen denetimli/model tabanlı SOTA yöntemidir. ArcFace, ElasticFace, MagFace ve CurricularFace dahil 4 farklı tanıma modeli ve 8 kıyaslama setinde SER-FIQ ve FaceQNet'i tutarlı biçimde geride bırakmıştır.
- **RetinaFace & InsightFace Üretim Eşikleri (Deng et al., CVPR 2020):**
  - **RetinaFace:** Tek aşamalı (single-shot) çok düzeyli mimariyle yüz kutusu, 5 yüz işaret noktası (gözler, burun, ağız köşeleri) ve 3B tepe noktası regresyonunu birleştirir. WIDER FACE Hard alt kümesinde `%91,7` AP ve 5-nokta hizalamada `%9,82` hata oranı (ResNet-50; MTCNN'de `%26,31`) sunar.
  - **InsightFace Resmi Kalite Politikaları (`RegistrationQualityPolicy` ve `recognition_candidate_quality`):** Üretim sistemlerinde küme prototipi (enrollment/anchor) kabulü için önerilen somut alt/üst sınırlar şunlardır:
    - **Minimum Yüz Boyutu:** `min_face_size >= 32–40 px` (kısa kenar).
    - **Tespit Güveni:** `detection_score >= 0.50–0.55`.
    - **Kafa Pozu (Yaw / Pitch / Roll):** Kümeleme/kayıt için `max_abs_pose <= 45.0°` (yüksek güvenli kimlik çapası için `±15°–30°` önerilir; 5-nokta burun-göz ekseni sapması `nose_offset > 0.35` ise `side_face` olarak işaretlenir).
    - **Netlik (Blur / Sharpness):** Laplacian varyansı `>= 20.0` (InsightFace GUI kalite modülünde `< 45` `blurry` olarak bayraklanır).
    - **Aydınlatma (Brightness & Contrast):** Normalize parlaklık `[0.06, 0.94]` (8-bit gri tonlamada `45–220`), `contrast >= 12.0`.
    - **Hizalama & Kapsama:** `112x112` afin hizalama artığı (residual) `<= 10.0`, kırpım kapsama oranı `coverage >= 0.55`.
    - **Eşleştirme Eşiği:** L2-normalize gömmelerde `FMR = 1e-4` ila `1e-5` için tipik 1:1 kosinüs benzerlik eşiği `0.30–0.45` aralığındadır.
- **MediaPipe Face Landmarker:** Hafif istemci/CPU ortamlarında 478 adet 3B yüz yüzey noktası, 52 ifade katsayısı (blendshape) ve `4x4` `facialTransformationMatrixes` çıktısı üretir. Dönüşüm matrisinden doğrudan Euler açıları (yaw, pitch, roll) ve göz/ağız bölgesi görünürlüğü çıkarılarak ağır tanıma ağına geçmeden önce milisaniyeler içinde ön-eleme yapılabilir.

| Yöntem / Araç | Yaklaşım Türü | Çıktı / Metrik | Hesaplama Maliyeti | İdeal Kullanım Rolü |
| :--- | :--- | :--- | :--- | :--- |
| **RetinaFace / SCRFD** | Tek aşamalı tespit + 5-nokta | Kutu + güven + 5 landmark | Düşük–Orta | İlk tespit, `112x112` afin hizalama, hızlı boyut/poz elemesi |
| **MediaPipe Face Landmarker** | 3B Mesh + Dönüşüm Matrisi | 478 3B nokta + 4x4 matris + 52 blendshape | Çok Düşük (CPU) | Hızlı yaw/pitch/roll açısı ve göz/ağız oklüzyon ön-filtresi |
| **SER-FIQ** (CVPR 2020) | Denetimsiz (Dropout alt ağları) | Gömme kararlılık skoru | Orta (N ileri geçiş) | Eğitim gerektirmeden ArcFace/AdaFace gömme güvenilirliği ölçümü |
| **CR-FIQA** (CVPR 2023) | Denetimli (Açısal sınıflanabilirlik) | SOTA biyometrik kalite skoru | Düşük (Tek ileri geçiş) | Küme merkezi (prototype) seçimi ve düşük kaliteli kare reddi |
| **MagFace / AdaFace Normu** | Gömme normu tabanlı | $\|f\|_2$ vektör büyüklüğü | Sıfır ek maliyet | Tanıma gömmesi çıkarılırken eşzamanlı kalite ağırlıklandırması |

---

## 4. Önceliklendirilmiş Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

### P0 — Sıfır Ek Model Maliyetiyle Anında Uygulanabilir Mimari İyileştirmeler

1. **Zaman/Yaş Farkında Kişi Birleştirme Tablosu (`people_cluster_aliases` / `canonical_person_id`):**
   - **Hedef Modül:** `src/db_schema.py`, `src/database.py`
   - **Aksiyon:** `people_clusters` tablosuna `canonical_cluster_id` (veya ayrı bir `people_merges` eşleme tablosu) ile `min_taken_at_ms` / `max_taken_at_ms` özet sütunları eklenmelidir. Kullanıcı arayüzünden veya CLI üzerinden iki anonim küme (`PERSON_03` çocukluk + `PERSON_14` yetişkinlik) aynı kanonik kimliğe bağlandığında `photo_people` sorguları otomatik olarak birleşik kimliği döndürmelidir.
   - **Gerekçe:** Google Photos'un çocuk-yetişkin bölünmesi yerel katmanda veri kaybı olmadan ve yeniden tarama gerektirmeden çözülmüş olur.

2. **Oturum İçi (45 dk / 500 m) Kişi Yayılımı ve Same-Frame `Cannot-Link` Kısıtı:**
   - **Hedef Modül:** `src/clustering.py`, `src/event_segmenter.py`
   - **Aksiyon:** `apply_session_smoothing` mantığına paralel olarak, aynı mikro-oturum (`<= 45 dk`, `<= 500 m`) içinde yalnızca 2–3 ana kişinin görüldüğü ve tüm karelerin aynı çekim serisine ait olduğu durumlarda, yüz etiketi eksik karelerin (`photo_people` boş) albüm planlamasında oturum tutarlılığıyla korunması sağlanmalıdır. Ayrıca aynı `dedup_key` üzerinde birden fazla `cluster_id` varsa bunlar arasında kesin `cannot-link` kısıtı uygulanmalıdır.

### P1 — Yerel Kalite Kapısı (FIQA) ve Olay İçi Kıyafet Re-ID Entegrasyonu

3. **Yerel İki Aşamalı Yüz Kalite Kapısı (RetinaFace/MediaPipe + CR-FIQA/AdaFace Normu):**
   - **Hedef Modül:** Yeni yerel yardımcı modül (ör. `src/face_quality.py`) + `src/vision_analyzer.py` / `src/clustering.py` entegrasyonu
   - **Aksiyon:** İleride yerel yüz gömmesi (ArcFace / AdaFace) çıkarıldığında, her yüz kırpımı önce geometrik filtreden (`min_face_size >= 40 px`, `detection_score >= 0.50`, `|yaw|, |pitch| <= 35°`, `laplacian_variance >= 20.0`, `brightness ∈ [0.06, 0.94]`), ardından **CR-FIQA** (veya **SER-FIQ** / **AdaFace özellik normu**) kapısından geçirilmelidir. Düşük kaliteli yüzler küme centroid hesabına katılmamalı (sadece yüksek güvenli atama adayı olarak tutulmalıdır).

4. **Oturum İçi Hafif Üst-Beden Re-ID (`OSNet` / `CLIP-ReID`):**
   - **Hedef Modül:** `src/event_segmenter.py`, `src/clustering.py`
   - **Aksiyon:** Yüz tespiti başarısız olan (arkadan/yandan çekim) ancak kişi bounding box'ı içeren etkinlik karelerinde, `osnet_x1_0` (veya mevcut CLIP görsel kodlayıcısı üzerine Re-ID ince ayarı) ile üst-beden gömmesi çıkarılmalıdır. Bu gömmeler **yalnızca aynı moment/oturum penceresi (`<= 45 dk`, `<= 2 km`) içinde** karşılaştırılarak yüzü görünmeyen kareler `PERSON_XX` kümelerine geçici/olay-bazlı bağlanmalıdır (Apple Photos 1. Aşama modeli).

### P2 — Boylamsal Köprüleme ve Kişi Yaşı Odaklı İleri Özellikler

5. **Yaşa Dayanıklı (AIFR) ve Zaman Pencereli Boylamsal Küme Bağlama:**
   - **Hedef Modül:** `src/database.py`, `src/cluster_planner.py`
   - **Aksiyon:** Farklı `people_clusters` düğümlerinin `min_taken_at_ms` – `max_taken_at_ms` aralıkları kesişmiyor ve aralarında 5+ yıl boşluk varsa, yüksek kaliteli (CR-FIQA üst %20) temsili yüzlerden **AdaFace / MTLFace** gömmeleri çıkarılıp yaş farkına göre ölçeklenmiş benzerlik eşiğiyle kullanıcıya *"Olası aynı kişi (çocukluk–yetişkinlik birleştirme önerisi)"* sunulmalıdır.
   - **Çocukluk Çağı Kademeli Pencere:** Bilinen veya tahmin edilen yaş `< 5` ise doğrudan küme birleştirmesi yerine kademeli zaman pencereleri (ör. 0–1 yaşta 45–90 gün, okul çağında 1 yıl, yetişkinlikte 5 yıl) üzerinden ara düğüm (bridge-node) zinciriyle birleştirme yapılmalıdır.

---

## Kaynaklar ve Referanslar

| # | Başlık / Çalışma | Yazarlar / Kurum & Yıl | URL |
| :---: | :--- | :--- | :--- |
| 1 | **ArcFace: Additive Angular Margin Loss for Deep Face Recognition** | Deng et al. (CVPR 2019) | https://openaccess.thecvf.com/content_CVPR_2019/html/Deng_ArcFace_Additive_Angular_Margin_Loss_for_Deep_Face_Recognition_CVPR_2019_paper.html |
| 2 | **AdaFace: Quality Adaptive Margin for Face Recognition** | Kim, Jain & Liu (CVPR 2022) | https://openaccess.thecvf.com/content/CVPR2022/papers/Kim_AdaFace_Quality_Adaptive_Margin_for_Face_Recognition_CVPR_2022_paper.pdf |
| 3 | **When Age-Invariant Face Recognition Meets Face Age Synthesis: A Multi-Task Learning Framework (MTLFace)** | Huang et al. (CVPR 2021) | https://openaccess.thecvf.com/content/CVPR2021/papers/Huang_When_Age-Invariant_Face_Recognition_Meets_Face_Age_Synthesis_A_Multi-Task_CVPR_2021_paper.pdf |
| 4 | **Disentangled Representation for Age-Invariant Face Recognition: A Mutual Information Minimization Perspective (MT-MIM)** | Hou et al. (ICCV 2021) | https://openaccess.thecvf.com/content/ICCV2021/papers/Hou_Disentangled_Representation_for_Age-Invariant_Face_Recognition_A_Mutual_Information_Minimization_ICCV_2021_paper.pdf |
| 5 | **AgeDB: The First Manually Collected, In-The-Wild Age Database** | Moschoglou et al. (CVPRW 2017) | https://openaccess.thecvf.com/content_cvpr_2017_workshops/w33/papers/Moschoglou_AgeDB_The_First_CVPR_2017_paper.pdf |
| 6 | **Face Recognition In Children: A Longitudinal Study (YFA & MagFace)** | Bahmani et al. (arXiv 2022) | https://arxiv.org/html/2204.01760v1 |
| 7 | **Face Recognition Performance Under Aging** | Deb et al. (CVPRW 2017) | https://openaccess.thecvf.com/content_cvpr_2017_workshops/w6/papers/Deb_Face_Recognition_Performance_CVPR_2017_paper.pdf |
| 8 | **Face Recognition and Retrieval Using Cross-Age Reference Coding (CACD / CACD-VS)** | Chen et al. (IEEE TMM / ECCV 2014–2015) | https://ieeexplore.ieee.org/document/7080893 |
| 9 | **The performance of practitioners conducting facial comparisons on images of children across age** | Michalski et al. (PLOS ONE 2019) | https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0225298 |
| 10 | **Omni-Scale Feature Learning for Person Re-Identification (OSNet)** | Zhou et al. (ICCV 2019) | https://openaccess.thecvf.com/content_ICCV_2019/papers/Zhou_Omni-Scale_Feature_Learning_for_Person_Re-Identification_ICCV_2019_paper.pdf |
| 11 | **TransReID: Transformer-Based Object Re-Identification** | He et al. (ICCV 2021) | https://openaccess.thecvf.com/content/ICCV2021/papers/He_TransReID_Transformer-Based_Object_Re-Identification_ICCV_2021_paper.pdf |
| 12 | **CLIP-ReID: Exploiting Vision-Language Model for Image Re-Identification without Concrete Text Labels** | Li, Sun & Li (AAAI 2023) | https://arxiv.org/abs/2211.13977 |
| 13 | **CLIP-Driven Cloth-Agnostic Feature Learning for Cloth-Changing Person Re-Identification** | arXiv (2024) | https://arxiv.org/html/2406.09198v1 |
| 14 | **Recognizing People in Photos Through Private On-Device Machine Learning** | Apple Machine Learning Research (2021) | http://machinelearning.apple.com/research/recognizing-people-photos |
| 15 | **A Multi-Level Contextual Model For Person Recognition in Photo Albums** | Li et al. (CVPR 2016) | https://openaccess.thecvf.com/content_cvpr_2016/papers/Li_A_Multi-Level_Contextual_CVPR_2016_paper.pdf |
| 16 | **Clothing Change Aware Person Identification (CCAN / PIPA)** | Xue et al. (CVPRW 2018) | https://openaccess.thecvf.com/content_cvpr_2018_workshops/papers/w41/Xue_Clothing_Change_Aware_CVPR_2018_paper.pdf |
| 17 | **SER-FIQ: Unsupervised Estimation of Face Image Quality Based on Stochastic Embedding Robustness** | Terhörst et al. (CVPR 2020) | https://openaccess.thecvf.com/content_CVPR_2020/html/Terhorst_SER-FIQ_Unsupervised_Estimation_of_Face_Image_Quality_Based_on_Stochastic_CVPR_2020_paper.html |
| 18 | **CR-FIQA: Face Image Quality Assessment by Learning Sample Relative Classifiability** | Boutros et al. (CVPR 2023) | https://openaccess.thecvf.com/content/CVPR2023/papers/Boutros_CR-FIQA_Face_Image_Quality_Assessment_by_Learning_Sample_Relative_Classifiability_CVPR_2023_paper.pdf |
| 19 | **RetinaFace: Single-Shot Multi-Level Face Localisation in the Wild** | Deng et al. (CVPR 2020) | https://openaccess.thecvf.com/content_CVPR_2020/papers/Deng_RetinaFace_Single-Shot_Multi-Level_Face_Localisation_in_the_Wild_CVPR_2020_paper.pdf |
| 20 | **InsightFace: Choosing a Face Recognition Model & Quality Policy** | DeepInsight / InsightFace | https://www.insightface.ai/guides/choose-face-recognition-model-and-evaluate |
| 21 | **MediaPipe Face Landmarker Guide (478 3D Landmarks & Transformation Matrices)** | Google AI Edge | https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker |
