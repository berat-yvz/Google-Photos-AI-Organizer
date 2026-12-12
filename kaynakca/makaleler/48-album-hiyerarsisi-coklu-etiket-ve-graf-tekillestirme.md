# 48. Albüm Hiyerarşisi Projeksiyonu, Kontrollü Çoklu Etiketleme ve Çapraz Albüm Graf Tekilleştirme

## Özet

Google Fotoğraflar yalnızca **düz (flat) albüm** modelini destekler; iç içe klasör hiyerarşisi sunmaz ancak tek bir fotoğrafın birden fazla albümde yer almasına (M:N üyelik, albüm başına azami 20.000 öğe sınırı) izin verir. Bu mimari kısıt, kişisel fotoğraf arşivlerinde üç temel tasarım problemini doğurur:

1. **Hiyerarşiden Düz Yapıya Projeksiyon (Flat-to-Hierarchical Taxonomy Projection):** Kullanıcının zihinsel modeli (`Seyahat / Avrupa / Viyana` gibi) hiyerarşik veya çok boyutlu (faceted) olmasına rağmen, Google Fotoğraflar'da parçalanmış mikro-albümler üretmeden bu yapının temiz düz albüm başlıklarına ve yerel sanal taksonomiye nasıl yansıtılacağı.
2. **Kontrollü Çoklu Albüm Üyeliği ve Çok Anlamlı (Polysemous) Yönlendirme:** Hem bir geziye (`Viyana Keşifleri`) hem de bir konu/özne albümüne (`Köpeğimiz` veya `Sokak Mimarisi`) meşru biçimde ait olan fotoğrafların, mevcut katı 1:1 (tek albüm) atama yerine kontrollü çoklu üyelikle (`max_albums_per_photo`) nasıl yönlendirileceği.
3. **Çapraz Albüm Örtüşme ve Yedeklilik Grafı Çözümlemesi:** Mevcut albümler arasındaki yakın kopya (near-duplicate), alt küme (subset) ve yayılma (sprawl) sorunlarının yalnızca başlık/centroid benzerliğiyle değil; Jaccard indeksi, Szymkiewicz–Simpson örtüşme katsayısı ve zincirleme etkisine (chaining effect) dayanıklı graf kümeleme algoritmalarıyla nasıl çözüleceği.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Düz Albümlere Hiyerarşik Taksonomi Projeksiyonu ve Fasetli Sınıflandırma

Kişisel Bilgi Yönetimi (PIM) ve İnsan-Bilgisayar Etkileşimi (HCI) literatürü, insanların fotoğraf ve dosya düzenlemede **hiyerarşik yapılar** ile **düz etiketler** arasındaki bilişsel gerilimi kapsamlı biçimde incelemiştir:

* **Klasör vs. Etiket Tercihi (Bergman vd., 2010, 2013):** Ofer Bergman ve Steve Whittaker'ın ampirik çalışmaları, kullanıcıların hem arşivleme hem de geri çağırma (re-finding) aşamalarında düz etiketler yerine hiyerarşik klasörleri ezici çoğunlukla tercih ettiğini göstermektedir. Dahası, çoklu etiketleme imkânı sunulduğunda dahi kullanıcılar çoğunlukla öğe başına tek bir etiket uygulamakta ve çoklu etiket kombinasyonlarını aramada verimli kullanamamaktadır.
* **Fasetli Meta Veri ile Görsel Tarama (Yee vd., CHI 2003):** Ka-Ping Yee, Kirsten Swearingen, Kevin Li ve Marti A. Hearst, *Faceted Metadata for Image Search and Browsing* çalışmasında 35.000 görsellik bir koleksiyon üzerinde ortogonal fasetlerin (*Kim, Ne, Nerede, Ne Zaman*) ve dinamik sorgu önizlemelerinin (query previews) düz anahtar kelime aramasına kıyasla %90 kullanıcı tercihi sağladığını kanıtlamıştır. Fasetli yaklaşım, hatırlama (recall) yerine tanımayı (recognition) öne çıkararak bilişsel yükü düşürür.
* **Akıllı Telefon Fotoğrafları İçin Hiyerarşik Yaklaşım (Lonn, Radeva & Dimiccoli, CVIU 2019):** *Smartphone picture organization: A hierarchical approach* çalışması, kamera rulosu gibi düz ve yapılandırılmamış mobil fotoğraf akışlarında otomatik iki katmanlı bir organizasyon önerir: önce pLSA (probabilistic Latent Semantic Analysis) ve sözlüksel veritabanı ile gizli üst konular (latent topics) çıkarılır, ardından konuya özgü CNN'ler ile alt kategoriler ayrıştırılır.
* **Google Fotoğraflar API Gerçeği:** Google Photos Library API dokümantasyonuna göre albümler düz kapsayıcılardır (nested/alt albüm desteği yoktur) ve her albüm katı biçimde **en fazla 20.000 medya öğesi** barındırabilir (`batchAddMediaItems` bu sınırı aşan istekleri kısmi başarı olmadan tamamen reddeder).

**Mimari Çıkarım:** Google Fotoğraflar tarafında 3 seviyeli derin klasör ağacını doğrudan düz albümlere bölmek (`Seyahat - Avrupa - Viyana - Müzeler` gibi) hem mikro-albüm parçalanmasına hem de `min_album_size` eşiklerinin altında kalan verimsiz kümelere yol açar. Bunun yerine **ikili (dual-layer) projeksiyon** gerekir:
* **Uzak (Google Fotoğraflar) Katmanı:** Çatı (umbrella) düzeyinde, 2–5 kelimelik doğal ve kapsayıcı düz albümler (ör. `Viyana ve Saray Meydanları`, `Sokak Mimarisi`).
* **Yerel (SQLite + HTML Önizleme) Katmanı:** Her albüme ve kümeye ortogonal faset etiketleri (`facet: travel`, `region: europe`, `city: vienna`) atanarak yerel arayüzde sanal hiyerarşik/fasetli ağaç görünümü sunulması.

---

### 1.2. Kontrollü Çoklu Albüm Üyeliği ve Çok Anlamlı (Polysemous) Yönlendirme

Tek bir fotoğrafın birden fazla temaya veya bağlama ait olması (örneğin Viyana gezisinde çekilen bir evcil hayvan fotoğrafı veya sokak yemeği karesi), ağ bilimindeki **örtüşen topluluk tespiti (overlapping community detection)** ve makine öğrenmesindeki **çok etiketli sınıflandırma (multi-label classification)** problemlerinin kesişiminde yer alır.

* **BigCLAM — Ölçeklenebilir Örtüşen Topluluk Tespiti (Yang & Leskovec, WSDM 2013):** *Overlapping Community Detection at Scale: A Nonnegative Matrix Factorization Approach* makalesinde Jaewon Yang ve Jure Leskovec, gerçek dünya ağlarında topluluklar arası kesişimlerin seyrek değil **yoğun bağlantılı** olduğunu göstermiştir. BigCLAM, her düğüm $u$ için negatif olmayan bir üyelik vektörü $F_u \ge 0$ öğrenir ve iki düğüm arasındaki bağlantı olasılığını $P(u, v) = 1 - \exp(-F_u F_v^T)$ olarak modeller. Bu yaklaşım, bir öğenin birden fazla kümeye farklı ağırlıklarla ($F_{uv} > 0$) katılmasının doğal ve yapısal olduğunu ortaya koyar.
* **SLPA — Konuşmacı-Dinleyici Etiket Yayılımı (Xie, Szymanski & Liu, 2011/2012):** *Speaker-Listener Label Propagation Algorithm*, düğümlere tek bir etiket atayan klasik LPA'nın aksine her düğümde bir **etiket belleği (label memory)** tutar. $T$ iterasyon sonunda düğüm belleğindeki etiketlerin göreli frekansı bir eşik değer ($r \in [0, 1]$) ile filtrelenir. $r$ parametresi doğrudan **üyelik kardinalitesini (kaç kümeye atanabileceğini)** kontrol eden bir vana işlevi görür.
* **Çok Etiketli Eşikleme, Top-K ve Çok Anlamlılık (Polysemy):** *Deep Convolutional Ranking for Multilabel Image Annotation* (Gong vd., 2013) ve *Top-K Pairwise Ranking* (arXiv:2407.06709) literatürü, sabit küresel eşik ($\tau$) ile sabit top-$k$ seçimi arasındaki temel ödünleşimi tartışır:
  * Yalnızca sabit top-$k$ (ör. her fotoğrafa zorla 2 albüm) kullanmak, tek temalı fotoğrafları alakasız ikinci albümlere iter (false positive artışı).
  * Yalnızca kalibre edilmemiş ham kosinüs eşiği kullanmak ise yüksek normlu/çok anlamlı (polysemous) görüntülerde albüm patlamasına yol açar.
  * **Çözüm:** Kalibre edilmiş puan (ABTT + CSLS) üzerinde **çift kapılı kontrollü çoklu atama**: (1) Birincil atama her zaman en yüksek güvenli hedefe yapılır; (2) İkincil atama yalnızca skor yüksek güven eşiğini aştığında, `max_albums_per_photo` (varsayılan `1`, kontrollü modda `2`) sınırı içinde kalındığında ve **iki albüm farklı ortogonal fasetlere/arketip eksenlerine** ait olduğunda (ör. `travel_destination` + `people_pet`) etkinleştirilir.

---

### 1.3. Çapraz Albüm Örtüşme ve Yedeklilik Grafı Çözümlemesi

Mevcut albümler arasında yakın kopyaların, birbirini kapsayan alt küme albümlerinin ve zamanla şişmiş/bölünmüş albüm gruplarının tespiti, veri temizleme ve **Varlık Çözümleme (Entity Resolution)** literatüründeki benzerlik grafı kümeleme problemine karşılık gelir.

* **Benzerlik Grafında Bağlı Bileşenler ve Zincirleme Etkisi (Hassanzadeh vd., PVLDB 2009):** Oktie Hassanzadeh, Fei Chiang, Hyun Chul Lee ve Renée J. Miller, *Framework for Evaluating Clustering Algorithms in Duplicate Detection* çalışmasında, benzerlik eşiği üzerindeki çiftleri birleştirerek **bağlı bileşenler (connected components / transitive closure)** çıkarmanın ciddi bir **zincirleme etkisi (chaining effect)** yarattığını kanıtlamıştır: $A \sim B$ ve $B \sim C$ ise, $A$ ve $C$ hiç benzemese bile aynı gruba düşer. Yazarlar bunun yerine şu algoritmaları önerir:
  * **Center Clustering:** Küme merkezi (en yüksek dereceli/büyük öğe) etrafında yıldız benzeri kümeler kurar; merkeze doğrudan benzemeyen öğeleri zincirleme yoluyla içeri almaz.
  * **Merge-Center Clustering:** Merkezler arası ek doğrulama ile yalnızca gerçek örtüşen kümeleri birleştirir.
  * **Correlation Clustering:** Kenar tutarsızlıklarını (pozitif ve negatif benzerlik kararlarını) en aza indirerek optimal bölme üretir.
* **Jaccard İndeksi vs. Szymkiewicz–Simpson Örtüşme Katsayısı:** İki albümün içerik (fotoğraf kümesi) örtüşmesini ölçerken iki farklı metriğin birlikte kullanılması kritik önem taşır:
  * **Jaccard Benzerliği:**
    $$\text{Jaccard}(A, B) = \frac{|A \cap B|}{|A \cup B|}$$
    İki albümün **yaklaşık eşit boyutta yakın kopya** olup olmadığını ölçer. Ancak $|A| = 15$ ve $|B| = 500$ iken $A \subset B$ durumunda $\text{Jaccard}(A, B) = 15 / 500 = 0.03$ çıkar; yani Jaccard **alt küme albümleri tamamen gözden kaçırır**.
  * **Szymkiewicz–Simpson Örtüşme Katsayısı (Overlap Coefficient):**
    $$\text{Overlap}(A, B) = \frac{|A \cap B|}{\min(|A|, |B|)}$$
    $A \subseteq B$ durumunda $\text{Overlap}(A, B) = 1.0$ değerini verir. Bu sayede küçük bir albümün büyük bir çatı albümünün neredeyse tamamının alt kümesi olduğu durumlar (ör. `Viyana Müze Günü` $\subset$ `Viyana Keşifleri`) kesin olarak yakalanır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızdaki ilgili modüller incelendiğinde aşağıdaki somut mimari yapı ve boşluklar görülmektedir:

1. **Tekil (1:1) Atama Modeli (`src/cluster_planner.py`, `src/config.py`):**
   * `src/cluster_planner.py` (özellikle 1276–1405 arası mevcut albüm eşleştirme ve 1630–1750 arası mikro-küme yönlendirme akışı) her fotoğraf için **tek bir birincil hedef** (`matched_key`) seçmekte ve tek bir `PlanActionItem` üretmektedir.
   * `src/config.py` içinde `AlbumsConfig` (`canonical_album_map`, `blocklist_existing_albums`, `allowlist_existing_albums`, `album_item_limit = 20000`) yer almakta; ancak çoklu üyeliği sınırlayan `max_albums_per_photo` veya faset/arketip ortogonallik denetimi henüz bulunmamaktadır.
   * Bu durum, bir gezi sırasında çekilen evcil hayvan veya mimari fotoğraflarının yalnızca gezi albümüne gidip tematik hobi/evcil hayvan albümlerinden mahrum kalmasına yol açmaktadır.

2. **Çevrimdışı Albüm Denetimi (`src/album_auditor.py`):**
   * `audit_existing_albums()` fonksiyonu (satır 156–323), mevcut tematik albümler arasında örtüşme tespitini şu an iki sinyalle yapmaktadır:
     1. `_titles_overlap(title_a, title_b)` (Türkçe ASCII katlama + stopword temizliği + SequenceMatcher `>= 0.82`),
     2. `abtt_centroids` üzerinden ham nokta çarpımı (`sim >= vector_similarity_threshold`, varsayılan `0.65`).
   * **Kritik Eksik 1 (Üyelik Örtüşmesi Yok):** Veritabanındaki albüm-fotoğraf üyelik kesişimi (`album_items` / fotoğraf ID kümeleri) üzerinden **Jaccard** ve **Szymkiewicz–Simpson Overlap** hesaplanmamaktadır. İki albüm aynı 40 fotoğrafı paylaşsa bile başlıkları farklı ve örneklem centroid'leri farklıysa denetimden kaçabilir; ya da biri diğerinin tam alt kümesiyse tespit edilemez.
   * **Kritik Eksik 2 (Transitive Closure Zincirleme Riski):** Satır 235–265 arasında saf **Union-Find (`_find`, `_union`)** kullanılmaktadır. Hassanzadeh vd. (2009) bulgularına göre bu yapı, $A \sim B$ ve $B \sim C$ kenarları üzerinden birbiriyle ilgisiz $A$ ve $C$ albümlerini tek `overlap_groups` bileşeninde birleştirme (chaining) riski taşır.
   * **Güçlü Yan:** `apply_audit_suggestions_to_config()` ile otomatik `.bak` yedeği alarak `canonical_album_map` ve `blocklist_existing_albums` önerilerini `config.yaml` dosyasına güvenli biçimde birleştirmesi çok sağlam bir temeldir.

3. **Düz Albüm İsimlendirme ve Boyut Koruması (`src/cluster_planner.py`, `src/config.py`):**
   * `_NAMING_SYSTEM_INSTRUCTION` ve `validate_thematic_album_title` halihazırda tarih/etkinlik token'larını yasaklayıp 2–5 kelimelik çatı başlıklar üreterek mikro-albüm parçalanmasını önlemektedir.
   * `min_album_size` (35), `min_trip_album_size` (12) ve `album_item_limit` (20.000) sınırları mevcuttur; ancak yerel önizleme raporunda (`src/preview_report.html`) kullanıcıya fasetli/hiyerarşik sanal klasör görünümü (ör. `Seyahat > Avrupa > Viyana`) henüz sunulmamaktadır.

---

## 3. Önceliklendirilmiş İyileştirme Önerileri (P0 / P1 / P2)

### P0 — Hemen Uygulanabilir, Yüksek Etkili İyileştirmeler

* **P0.1: `audit_existing_albums` İçine Jaccard + Szymkiewicz–Simpson Örtüşme Metrikleri Eklenmesi**
  * `src/album_auditor.py` içinde SQLite'tan her albümün `media_key` (veya `dedup_key`) kümesi çekilerek çiftler arası:
    * $\text{Jaccard}(A, B) \ge 0.45 \implies$ **Yakın Kopya (Near-Duplicate)** adayı,
    * $\text{Overlap}(A, B) = \frac{|A \cap B|}{\min(|A|, |B|)} \ge 0.80 \implies$ **Alt Küme (Subset)** adayı
    olarak işaretlenmelidir.
  * Alt küme tespitinde küçük albüm otomatik olarak `suggested_blocklist` ve `suggested_canonical_map[küçük] = büyük` önerisine dönüştürülmelidir.

* **P0.2: Union-Find Yerine Center / Merge-Center Graf Çözümlemesi**
  * `src/album_auditor.py` satır 235–265'teki saf transitive closure (Union-Find) yerine **Center Clustering** (Hassanzadeh vd., 2009) uygulanmalıdır:
    * Düğümler `(not eligible, -item_count)` sırasıyla gezilir; her atanmamış büyük/uygun albüm bir `canonical` merkez olur.
    * Yalnızca bu merkeze doğrudan kenarı olan (veya merkezle ortalama benzerliği eşiği aşan) albümler gruba alınır. Böylece $A \sim B \sim C$ zincirleme hatası engellenir.

### P1 — Kontrollü Çoklu Etiketleme ve Sığ Hiyerarşi Projeksiyonu

* **P1.1: `max_albums_per_photo` ile Ortogonal Faset Destekli Çoklu Albüm Yönlendirmesi**
  * `AlbumsConfig` içine `max_albums_per_photo: int = Field(default=1, ge=1, le=3)` ve `multi_album_min_csls` / `multi_album_require_orthogonal_archetype: bool = True` eklenmelidir.
  * `src/cluster_planner.py` içinde `max_albums_per_photo > 1` olduğunda:
    1. Birincil eşleşme normal biçimde seçilir.
    2. İkincil adaylar yalnızca (a) `canonical_album_map` sonrası farklı bir `album_media_key`'e sahipse, (b) hem `csls >= csls_auto_match_threshold` hem de `raw_sim >= existing_album_min_similarity` koşulunu sağlıyorsa, (c) birincil hedefle **farklı faset/arketip** grubundaysa (ör. `travel_destination` + `people_pet`/`hobby`) ikinci `PlanActionItem` olarak eklenir.
    3. `album_item_limit` (20.000) taşma kontrolü her hedef albüm için sayaçla takip edilir.

* **P1.2: Yerel Sanal Taksonomi ve Fasetli Önizleme (`preview_report.py`)**
  * Google Fotoğraflar'a gönderilen albüm başlıkları düz ve temiz (2–5 kelime) tutulmaya devam ederken, `PlanDocument` ve `preview_report.html` içinde her albüme/kümeye `facet_path` (ör. `Seyahat / Avrupa / Viyana` veya `Yaşam / Evcil Hayvanlar`) atanmalıdır.
  * Kullanıcı yerel önizleme ekranında flat albüm listesi yerine fasetli ağaç/filtre görünümüyle albümleri inceleyebilmelidir (Yee vd., 2003; Bergman vd., 2013 bulgularıyla uyumlu hibrit çözüm).

### P2 — Uzun Vadeli Gelişmiş Graf ve Topluluk Modelleri

* **P2.1: SLPA / BigCLAM Tarzı Çoklu Üyelik Kümeleme (Phase 3 İyileştirmesi)**
  * Yeni oluşturulan kümelerde (unmatched cluster discovery), yalnızca ayrık (disjoint) FINCH kümeleri üretmek yerine, yüksek kohezyonlu köprü fotoğraflar için SLPA benzeri çoklu etiket belleği ($r$ eşiği ile filtrelenen) veya BigCLAM tarzı yumuşak üyelik matrisi $F$ değerlendirilebilir.
* **P2.2: Otomatik Albüm Birleştirme Öneri Skoru (Merge-Score)**
  * `audit-albums` çıktısında yalnızca ikili "örtüşüyor" etiketi yerine, `Jaccard`, `Overlap`, `ABTT_Cosine` ve `Title_Overlap` sinyallerinin ağırlıklı birleşiminden oluşan `[0, 1]` aralığında bir `redundancy_score` üretilerek kullanıcıya yüksek güvenli (auto-merge) ve sınırda (review) ayrımı sunulabilir.

---

## Kaynaklar ve Referanslar

| Başlık | Yazar(lar) / Kurum | Yıl / Yayın | Bağlantı (URL) |
| :--- | :--- | :--- | :--- |
| *The Effect of Folder Structure on Personal File Navigation* | O. Bergman, S. Whittaker, M. Sanderson, R. Nachmias, A. Ramamoorthy | 2010 / JASIST | https://doi.org/10.1002/asi.21415 |
| *Folder Versus Tag Preference in Personal Information Management* | O. Bergman, N. Gradovitch, J. Bar-Ilan, R. Beyth-Marom | 2013 / JASIST | https://doi.org/10.1002/asi.22906 |
| *Faceted Metadata for Image Search and Browsing* | K.-P. Yee, K. Swearingen, K. Li, M. A. Hearst | 2003 / ACM CHI | https://doi.org/10.1145/642611.642681 |
| *Smartphone picture organization: A hierarchical approach* | S. Lonn, P. Radeva, M. Dimiccoli | 2019 / CVIU (arXiv) | https://arxiv.org/abs/1803.05940 |
| *Smartphone picture organization: A hierarchical approach (DOI)* | S. Lonn, P. Radeva, M. Dimiccoli | 2019 / Elsevier CVIU | https://doi.org/10.1016/j.cviu.2019.07.009 |
| *Overlapping Community Detection at Scale: A Nonnegative Matrix Factorization Approach (BigCLAM)* | J. Yang, J. Leskovec | 2013 / ACM WSDM | https://doi.org/10.1145/2433396.2433471 |
| *SLPA: Uncovering Overlapping Communities in Social Networks via a Speaker-listener Interaction Dynamic Process* | J. Xie, B. K. Szymanski, X. Liu | 2011 / arXiv | https://arxiv.org/abs/1109.5720 |
| *Deep Convolutional Ranking for Multilabel Image Annotation* | Y. Gong, Y. Jia, T. Leung, A. Toshev, S. Ioffe | 2013 / arXiv | https://arxiv.org/abs/1312.4894 |
| *Top-K Pairwise Ranking: Bridging the Gap Among Ranking-Based Measures* | arXiv Preprint | 2024 / arXiv | https://arxiv.org/abs/2407.06709 |
| *Framework for Evaluating Clustering Algorithms in Duplicate Detection* | O. Hassanzadeh, F. Chiang, H. C. Lee, R. J. Miller | 2009 / PVLDB | https://www.vldb.org/pvldb/vol2/vldb09-1025.pdf |
| *Framework for Evaluating Clustering Algorithms in Duplicate Detection (DOI)* | O. Hassanzadeh, F. Chiang, H. C. Lee, R. J. Miller | 2009 / VLDB Endowment | https://doi.org/10.14778/1687627.1687771 |
| *Overlap coefficient (Szymkiewicz–Simpson)* | Wikipedia | Sürekli | https://en.wikipedia.org/wiki/Overlap_coefficient |
| *Google Photos Library API — Albums & Item Limits* | Google Developers | Sürekli | https://developers.google.com/photos/library/guides/manage-albums |
