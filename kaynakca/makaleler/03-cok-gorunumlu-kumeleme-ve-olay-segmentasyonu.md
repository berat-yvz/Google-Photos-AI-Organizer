# Çok Görünümlü Kümeleme, Olay Segmentasyonu ve Kısıtlı Albüm Planlama

> **Araştırma Alanı:** Alan 3 — Çok Görünümlü (Multi-View) Kümeleme, Zamansal-Mekânsal Olay Segmentasyonu, Kısıtlı Graf Bölümleme ve LLM Tabanlı Küme Temsili  
> **İlgili Modüller:** `src/event_segmenter.py`, `src/clustering.py`, `src/cluster_planner.py`, `src/config.py`  
> **Amaç:** Kişisel fotoğraf arşivlerinde anlamsal (embedding), zamansal (EXIF/PhotoTOC), coğrafi (GPS/seyahat) ve sosyal (kişi/evcil hayvan birlikte görülme) sinyalleri birleştiren mevcut kümeleme hattını akademik literatür ışığında değerlendirmek ve üretim kalitesinde geliştirme yol haritası sunmak.

---

## Yönetici Özeti

Kişisel fotoğraf kütüphanelerinin otomatik albümlenmesi, klasik metin veya görüntü kümeleme problemlerinden üç temel noktada ayrılır: (1) veriler **çok görünümlüdür** (görsel anlamsallık, zaman damgası, GPS koordinatı, yüz/kişi kümeleri), (2) küme sayısı $K$ önceden bilinmez ve **çok ölçekli yoğunluk** gösterir (12 karelik hafta sonu gezisi ile 300 karelik süregelen doğa yürüyüşü koleksiyonu aynı uzayda bulunur), (3) yanlış birleştirme (ör. iki farklı şehrin tatil fotoğraflarının tek albüme karışması) kullanıcı deneyimi açısından eksik atamadan (`unassigned_review`) çok daha maliyetlidir.

Bu araştırma raporu, projenin Faz 3 planlama hattındaki (`src/event_segmenter.py`, `src/clustering.py`, `src/cluster_planner.py`) yedi kritik bileşeni güncel literatürle karşılaştırır ve somut mimari iyileştirmeler önerir.

```mermaid
flowchart LR
    A["EXIF Zaman + GPS"] --> B["Olay & Gezi Segmentasyonu<br/>(PhotoTOC + Trip Stitching)"]
    C["ABTT Vektörleri + Kişiler"] --> D["Çok Görünümlü Benzerlik Grafı<br/>(Semantic + Moment + Trip + People)"]
    B --> D
    D --> E["Kısıtlı Kümeleme<br/>(Agglomerative / HDBSCAN / FINCH / Leiden)"]
    E --> F["Cohesion Guard &<br/>GLOSH / DBCV Aykırı Filtresi"]
    F --> G["Medoid + MMR / MaxMin<br/>Örnekleme ve LLM İsimlendirme"]
    F --> H["unassigned_review<br/>+ Mikro-Oturum Yumuşatma"]
```

---

## 1. PhotoTOC Adaptif Log-Boşluk Eşikleri ve Çok Günlü Seyahat / Festival Segmentasyonu

### 1.1 Literatür & Teknik Bulgular

Kişisel fotoğraf akışlarını zamansal olaylara bölme (temporal event segmentation) literatürü, sabit zaman eşiklerinin (ör. 1 saat) yetersiz kaldığını erken dönemde ortaya koymuştur. **Platt, Czerwinski ve Field (2003)** tarafından önerilen **PhotoTOC** algoritması, fotoğraf çekim aralıklarının geniş dinamik aralığını yönetmek için ardışık çekimler arasındaki zaman farklarını ($g_i = t_{i+1} - t_i$) logaritmik ölçekte değerlendirir ve yerel geometrik ortalamayla karşılaştırır:

$$\log(g_N) \ge \log(K) + \frac{1}{2d + 1} \sum_{i=-d}^{d} \log(g_{N+i})$$

Orijinal çalışmada ampirik olarak $K = 17$ ve yarı-pencere genişliği $d = 10$ seçilmiştir. Bu formül, yoğun çekim yapılan bir etkinlikte (ör. 2 dakikalık aralıklar) 35 dakikalık bir molayı yeni olay sınırı olarak yakalarken, seyrek çekim yapılan bir haftada birkaç saatlik aralıkları gereksiz yere bölmez.

Ancak sonraki ampirik kıyaslamalar önemli zayıflıklar göstermiştir:
- **Aşırı Bölünme (Over-segmentation) Eğilimi:** **Cooper et al. (2005)** (*Temporal Event Clustering for Digital Photo Collections*), PhotoTOC'un (AT1) yüksek duyarlılık/geri çağırma (Recall = `1.00`) sağlarken düşük kesinlikte (Precision = `0.39`, F1 = `0.56`) kaldığını; çok ölçekli zamansal benzerlik (Scale-Space / Temporal Similarity) yaklaşımlarının F1 skorunu `0.83–0.84` bandına çıkardığını göstermiştir.
- **Çok Modlu Birleşimin Etkisi:** **Tian et al. (2016)** (*Multi-modal and Multi-scale Photo Collection Summarization*) çalışmasında yalnızca zamansal PhotoTOC `0.59` F1 skoru üretirken; zaman + GPS (`0.78`), zaman + derin görsel özellikler (`0.79`) ve zaman + GPS + derin özellikler birleşimi (`0.79` F1, `0.93` Precision) aşırı bölünmeyi dramatik biçimde azaltmıştır.
- **Çok Günlü Geziler ve Festivaller:** **Multiple Trips Pattern Mining (IJACSA, 2018)** ve **Zheng et al. (2012)** çalışmaları, yalnızca zaman boşluğuna bakıldığında çok günlü tatillerin gece uykusu veya dinlenme günleri nedeniyle parçalandığını; yalnızca mesafe sıçramasına bakıldığında ise farklı zamanlarda aynı şehre yapılan gezilerin tek olaya karıştığını kanıtlamıştır. Çok günlü tatiller ve çok günlük müzik/kültür festivalleri için **iki katmanlı hiyerarşik segmentasyon** (mikro-anlar + makro-episodlar) standart mimaridir: mikro katman tekil sahneleri/oturumları yakalarken, makro katman ev üssünden (home base) uzak kalma durumunu veya belirli bir coğrafi bölge/etkinlik çemberinde kalma sürekliliğini birleştirir.

### 1.2 Mevcut Kod Tabanımızla Bağlantı

Projemizde bu iki katmanlı mimari `src/event_segmenter.py` içinde halihazırda güçlü bir temel olarak kurulmuştur:
- **Mikro-An Katmanı (`segment_photo_moments`):** Platt'ın orijinal `k_factor = 17.0` ve `half_window = 10` parametrelerini uygular. Aşırı bölünmeyi frenlemek için `min_split_seconds = 900.0` (15 dk altı asla bölünmez) alt sınırı, uzun boşluklar için `max_keep_seconds = 21600.0` (6 saat üstü zorunlu bölünür) üst sınırı, GPS sıçramaları için `max_spatial_jump_km = 2.0` ve WhatsApp toplu aktarım sürekliliği (`extract_whatsapp_batch_info`, `gap <= 300.0`) denetimi içerir.
- **Makro-Gezi Katmanı (`segment_trip_episodes`):** `mobility_state` değeri `domestic_trip` veya `international_trip` olan kareleri kronolojik sırayla tarar; `max_gap_hours = 36.0` ve aynı şehir/ülke veya `max_city_jump_km = 150.0` koşuluyla çok günlü `TRIP_XXXX` episodlarına birleştirir.
- **Arketip Sınıflandırma (`infer_cluster_archetype`):** Kümeleri `travel_destination`, `people_pets`, `event_celebration` (≤ 3 gün ve top-2 moment kapsamı ≥ `%60`) ve `ongoing_theme` olarak dört arketipe ayırır.

**Mevcut Sınırlamalar:**
1. **Ev Üssündeki Çok Günlü Festivaller / Konferanslar:** `segment_trip_episodes` yalnızca ev üssünden uzak (`domestic_trip` / `international_trip`) kareleri birleştirir. Kullanıcının kendi şehrinde katıldığı 3–4 günlük bir festival, fuar veya düğün haftası `home_base` olarak etiketlendiği için gece aralarında `max_keep_seconds = 21600.0` (6 saat) duvarına çarpıp ayrı momentlere bölünür ve birleştirici bir makro-episod ID'si almaz.
2. **Uzun Tatillerde "Dinlenme Günü" veya Fotoğrafsız 48 Saat:** `max_gap_hours = 36.0` eşiği, 10 günlük bir tatilde kullanıcının 2 gün boyunca hiç fotoğraf çekmediği (veya sadece kamera/telefon değiştirdiği) durumlarda tek bir tatili iki ayrı `TRIP` episoduna böler.
3. **PhotoTOC Penceresinde Kendi Kendini Dahil Etme (Self-Inclusion Bias):** `segment_photo_moments` içinde `local_mean = sum(log_gaps[lo:hi]) / max(1, hi - lo)` hesabı, aday boşluk `log_gaps[i]` değerinin kendisini de ortalamaya dahil eder; çok büyük bir boşluk kendi pencere ortalamasını yukarı çekerek eşiği hafifçe maskeleyebilir (özellikle küçük `half_window` veya koleksiyon uçlarında).

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **Leave-One-Out (LOO) Yerel Medyan / Trimmed Mean PhotoTOC:** `segment_photo_moments` fonksiyonunda `log_gaps[i]` terimini yerel pencere ortalamasından hariç tutmak (LOO) ve tekil aşırı aykırı boşlukların pencereyi bozmasını engellemek için `%10` kırpılmış ortalama (trimmed mean) veya medyan tabanlı log-gap kullanmak sınır tespit kesinliğini artırır.
2. **Ev Üssü Çok Günlü Etkinlik / Festival Episodları (`segment_local_events`):** `home_base` durumundaki fotoğraflar için, ardışık günler boyunca aynı coğrafi çemberde (ör. ≤ `1.5 km` mekan/POI yarıçapı) ve yüksek görsel/anlamsal benzerlikte (veya aynı `primary_domain == "celebration"` / yüksek kişi örtüşmesi) çekilen momentleri `EVENT_XXXX` episodları altında birleştiren ikinci bir makro-segmenter eklenmelidir.
3. **Seyahat Süresine Adaptif `max_gap_hours`:** `segment_trip_episodes` içinde aynı ülke/şehirde kalınmaya devam ediliyorsa (arada `home_base` fotoğrafı görülmediği sürece) boşluk toleransı sabit 36 saat yerine `72–96 saate` kadar esnetilebilir; ancak arada `home_base` karesi tespit edildiğinde episod anında sonlandırılmalıdır (**ev dönüşü tabanlı kesin sınır**).
4. **Görsel Süreklilik Destekli Sınır Doğrulaması (Multimodal Boundary Refinement):** `log_gaps[i]` sınırda kaldığında (ör. `0.85 * log_k` ile `1.15 * log_k` arası) iki ardışık karenin ABTT kosinüs benzerliği kontrol edilerek aynı mekândaki çekimlerin yanlış bölünmesi önlenebilir.

---

## 2. Adaptif / Öz-Ayarlı Çok Görünümlü Benzerlik Grafı Ağırlıklandırması

### 2.1 Literatür & Teknik Bulgular

Çok görünümlü kümeleme (Multi-View Clustering — MVC) literatürü, farklı modalitelerden (ör. anlamsal metin/görüntü vektörü, zaman, GPS, sosyal graf) elde edilen benzerlik matrislerinin **sabit ve elle ayarlanmış (hand-crafted) ağırlıklarla** toplanmasının iki temel sorun doğurduğunu gösterir: (1) bir görünüm gürültülü veya eksik olduğunda (ör. GPS'i olmayan ekran görüntüleri veya yüz etiketi eksik kareler) sabit ağırlık diğer görünümleri bastırır; (2) küme tipine göre en bilgilendirici görünüm değişir (seyahatte GPS baskındır, portre albümünde kişi grafı baskındır, yemek/doğa temasında anlamsal embedding baskındır).

Literatürdeki başlıca öz-ayarlı (self-tuning / parameter-free) graf birleştirme yaklaşımları şunlardır:

1. **AMGL — Auto-weighted Multiple Graph Learning (Nie, Li & Li, IJCAI 2016):** Her görünüm $v \in \{1,\dots,V\}$ için normalize graf Laplasyeni $L_s^{(v)}$ oluşturulur ve ortak spektral gömme $F$ ile birlikte görünüm ağırlıkları hiperparametre gerektirmeden iteratif olarak öğrenilir:
   $$\min_{F^T F = I} \sum_{v=1}^{V} \sqrt{\operatorname{Tr}(F^T L_s^{(v)} F)}, \qquad \alpha^{(v)} = \frac{1}{2\sqrt{\operatorname{Tr}(F^T L_s^{(v)} F)}}$$
   Düşük graf kesim maliyetine (yani küme yapısıyla daha uyumlu sinyale) sahip görünümler otomatik olarak daha yüksek ağırlık $\alpha^{(v)}$ alır.
2. **SwMC — Self-weighted Multi-view Clustering (Nie et al., IJCAI 2017):** Her görünümün benzerlik matrisi $S^{(v)}$'den doğrudan ortak bir konsensüs grafı $S$ öğrenir; ağırlıklar $w_v = \frac{1}{2 \| S - S^{(v)} \|_F}$ biçiminde ters Frobenius mesafesiyle güncellenir ve ek düzenlileştirme hiperparametresi ($\gamma$) gerektirmez.
3. **MVGL — Multi-View Graph Learning (Zhan et al., 2018) & DSMC — Double Self-weighted Multi-view Clustering (arXiv:2011.10396):** Hem özellik/düğüm düzeyinde yerel komşuluk (adaptive neighbors) ağırlıklandırması hem de görünüm düzeyinde graf ağırlıklandırması yaparak gürültülü görünümleri bastırır.
4. **SNF — Similarity Network Fusion (Wang et al., *Nature Methods* 2014):** Farklı veri tiplerinden oluşturulan benzerlik ağlarını ($P^{(v)}$ tam çekirdek ve $S^{(v)}$ yerel $k$-NN çekirdeği) doğrusal olmayan mesaj geçişi (cross-diffusion) ile iteratif olarak birleştirir:
   $$P_{t+1}^{(v)} = S^{(v)} \times \left(\frac{\sum_{k \neq v} P_t^{(k)}}{V - 1}\right) \times \left(S^{(v)}\right)^T$$
   SNF'nin en güçlü özelliği, zayıf/gürültülü kenarları iterasyonlar boyunca sönümlerken, birden fazla görünümde desteklenen güçlü yerel yapıları pekiştirmesidir.

### 2.2 Mevcut Kod Tabanımızla Bağlantı

`src/clustering.py` içindeki `build_multiview_similarity_matrix` fonksiyonu, 4 görünümü doğrusal eklemeli (additive boost) bir modelle birleştirir:
- Temel matris: ABTT uygulanmış birim vektörlerin kosinüs benzerliği $S_{\text{sem}} = V V^T$.
- Sabit blok artışları (`src/config.py`): `multiview_moment_boost = 0.08`, `multiview_trip_boost = 0.12`, `multiview_people_boost = 0.10` (kişi Jaccard benzerliğiyle çarpılarak eklenir).
- Sonuç `[-1.0, 1.0]` aralığına kırpılır (`np.clip`) ve farklı uzak şehirler arasında `cannot_link` (`-1.0`) uygulanır.

**Mevcut Sınırlamalar:**
1. **Eksik Görünüm Asimetrisi (Missing-View Bias):** GPS veya kişi etiketi olmayan fotoğraflarda `trip_boost` ve `people_boost` sıfır kalır; bu fotoğraflar yalnızca $S_{\text{sem}}$ üzerinden eşiğe ulaşmak zorundadır. Oysa GPS+kişi+moment sinyaline sahip bir çift toplam `+0.30` artış alarak anlamsal olarak zayıf olsa bile kolayca eşiği geçebilir.
2. **Küresel Sabit Ağırlıklar:** Ev içi portre ağırlıklı bir arşivde kişi grafı çok yüksek bilgi taşırken, manzara ağırlıklı bir arşivde kişi görünümü neredeyse boştur; yine de her iki arşivde sabit `0.08 / 0.12 / 0.10` ağırlıkları kullanılır.
3. **Doğrusal Toplama vs. İki Yönlü Yayılım:** Yalnızca doğrudan aynı `moment_id` veya `trip_id` içindeki çiftler artırılır; SNF'deki gibi çoklu görünüm çapraz doğrulaması (ör. iki fotoğrafın hem ortak kişisi hem ortak anlamsal komşuları varsa kenarın güçlenmesi) gerçekleşmez.

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **Eksik-Görünüm Farkındalıklı (Availability-Normalized) Ağırlıklandırma:** Her $(i, j)$ çifti için yalnızca **her iki fotoğrafta da tanımlı olan** görünümler üzerinden ağırlıklı ortalama alınmalıdır:
   $$S_{ij} = \frac{\sum_{v \in \mathcal{V}_{ij}} w_v S_{ij}^{(v)}}{\sum_{v \in \mathcal{V}_{ij}} w_v}$$
   Böylece GPS'i olmayan bir fotoğraf, GPS'li fotoğraflara kıyasla yapısal dezavantaj yaşamaz.
2. **Küme/Arşiv Düzeyinde Öz-Ayarlı Ağırlık (SwMC / Entropi-Tabanlı Güven):** Her görünümün $k$-NN grafının anlamsal graf ile olan yerel uyumuna (veya görünüm doluluk oranına ve ters Frobenius farkına) göre $w_v$ katsayıları otomatik ölçeklenebilir. Örneğin SwMC ilkesiyle $w_v \propto 1 / (2 \| S_{\text{cons}} - S^{(v)} \|_F + \epsilon)$ formülü 2–3 iterasyonda yakınsar ve sıfır ek hiperparametre gerektirir.
3. **Hafifletilmiş Çapraz Yayılım (Sparse SNF / 2-Adım Difüzyon):** Kütüphane boyutu $N \le 10\,000$ iken $k$-NN seyrek matrisleri üzerinde 2–3 iterasyonluk SNF difüzyonu uygulamak, tek başına anlamsal eşiği geçemeyen ama zaman + kişi + komşuluk desteği yüksek kareleri doğal biçimde birleştirir; gürültülü kenarları ise bastırır.

---

## 3. Kişisel Fotoğraf Kütüphaneleri İçin Kümeleme Algoritmaları Karşılaştırması

### 3.1 Literatür & Teknik Bulgular

Gömme (embedding) uzayında küme sayısı $K$'nin bilinmediği ve yoğunlukların değişken olduğu fotoğraf kütüphanelerinde beş ana algoritma ailesi öne çıkar:

1. **Hiyerarşik Aglomeratif Kümeleme (HAC — Average Linkage):** İkili mesafe matrisi üzerinde en yakın küme çiftlerini birleştirir ve `distance_threshold` ile düz kesim alır. Deterministiktir ve küçük/orta ölçekte yorumlanabilir; ancak $O(N^2)$ bellek ve $O(N^2 \log N)$ zaman maliyeti nedeniyle $N > 15\,000$ kütüphanelerde ölçeklenme darboğazı yaşar. Ayrıca tek bir küresel mesafe eşiği, yoğun (ör. portreler) ve seyrek (ör. gezi manzaraları) kümeleri aynı anda dengeli bölemez.
2. **HDBSCAN (Campello, Moulavi & Sander 2013/2015; McInnes et al. 2017):** Karşılıklı erişilebilirlik mesafesi (mutual reachability distance) üzerinde minimum yayılan ağaç (MST) kurar ve **kütle fazlası (Excess of Mass — EoM)** kararlılığına göre değişken yoğunluklu kümeleri otomatik çıkarır. Gürültü noktalarını doğal olarak `-1` olarak ayırır. Ancak yüksek boyutlu (ör. 768–3072 boy) kosinüs uzaylarında yoğunluk kestirimi "boyut laneti"nden etkilenir ve `min_cluster_size` / `min_samples` parametrelerine duyarlıdır. **Malzer & Baum (2020)** (*arXiv:1911.02282*), HDBSCAN'e bir `cluster_selection_epsilon` hibrit eşiği ekleyerek yüksek yoğunluklu bölgelerdeki aşırı mikro-küme parçalanmasını engellemeyi önermiştir.
3. **FINCH — First Integer Neighbor Clustering Hierarchy (Sarfraz, Sharma & Stiefelhagen, CVPR 2019, arXiv:1902.11266):** Her düğümü yalnızca **1. en yakın komşusuna (1-NN)** ve aynı 1-NN'yi paylaşan düğümlere bağlayarak bağlı bileşenler çıkarır, ardından küme ortalamaları üzerinde aynı işlemi özyinelemeli uygular. Tamamen parametresizdir; yaklaşık en yakın komşu (ANN / PyNNDescent) ile $O(N \log N)$ zamanda ve $O(N)$ bellekte çalışır (MNIST-8M'de 8.1M örneği kümeleyebilir). Zayıf yanı: çok farklı yoğunluktaki kümelerde 1-NN zincirleme etkisi (chaining) yaratabilir ve gürültü ayırma mekanizması yoktur.
4. **Louvain (Blondel et al. 2008) ve Leiden (Traag, Waltman & van Eck, *Scientific Reports* 2019, arXiv:1810.08473):** Seyrek $k$-NN benzerlik grafı üzerinde modülarite ($Q$) veya Constant Potts Model (CPM) optimizasyonu yapar. Traag et al. (2019), Louvain'in **içsel olarak bağlantısız (disconnected)** topluluklar üretebildiğini kanıtlamış; Leiden algoritmasına eklenen **iyileştirme (refinement) fazı** ile tüm toplulukların iyi bağlantılı olmasını garanti altına almış ve Louvain'den `2–20×` daha hızlı, daha yüksek kaliteli bölümlemeler elde etmiştir. Çözünürlük parametresi $\gamma$ (özellikle CPM ile) küme granülaritesini çözünürlük sınırı (resolution limit) olmadan kontrol etmeye izin verir.
5. **Spektral Kümeleme (Ng-Jordan-Weiss / Normalized Cut):** Graf Laplasyeninin en küçük $K$ özvektörünü çıkarıp $K$-means uygular. Dışbükey olmayan manifoldlarda güçlüdür; ancak $K$ sayısının önceden bilinmesini (veya eigengap kestirimini) gerektirir ve tam özayrışım $O(N^3)$ (seyrek Lanczos ile $O(N K^2)$) maliyetlidir.

| Algoritma | Zaman / Bellek | $K$ Gerekli mi? | Gürültü Ayırma | Değişken Yoğunluk | `cannot-link` Uyumu | Kişisel Fotoğraf Arşivi Uygunluğu |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Agglomerative (Average)** | $O(N^2 \log N)$ / $O(N^2)$ | Hayır (eşik ile) | Yok (sonradan) | Düşük (tek eşik) | Yüksek (birleştirme engeli) | $N < 5\,000$ için güvenli temel; büyük arşivde RAM darboğazı |
| **HDBSCAN** | $O(N \log N)$–$O(N^2)$ / $O(N)$–$O(N^2)$ | Hayır | Doğal (`-1`) + GLOSH | Çok Yüksek | Orta (sonradan bölme / ceza) | Yoğunluk farkı yüksek arşivlerde güçlü; yüksek boyutta UMAP/PCA veya ABTT ister |
| **FINCH** | $O(N \log N)$ / $O(N)$ | Hayır (hiyerarşi) | Yok | Orta-Yüksek | Orta (1-NN maskeleme) | Hızlı, parametresiz; `min_cohesion` kesimi ile dengelenmeli |
| **Leiden (k-NN + CPM)** | $O(N k)$ / $O(N k)$ | Hayır ($\gamma$ ile) | Zayıf (küçük bileşenler) | Çok Yüksek (CPM) | Çok Yüksek (negatif kenar / signed CPM) | **Çok görünümlü seyrek graf için en güçlü aday** ($N = 100\text{K}+$ ölçeklenebilir) |
| **Spectral Clustering** | $O(N^3)$ / $O(N^2)$ | Evet ($K$) | Yok | Yüksek | Yüksek (CSP, Wang & Davidson) | $K$ bilinmediği ve $N$ büyüdüğü için doğrudan üretim hattına uygun değil |

### 3.2 Mevcut Kod Tabanımızla Bağlantı

`src/clustering.py` (`_cluster_unmatched_vectors`) ve `src/config.py` (`ClusteringConfig.algorithm`) halihazırda üç algoritmayı destekler:
- `agglomerative` (varsayılan): `metric="precomputed"`, `linkage="average"`, `distance_threshold = 1.0 - stage3_merge_threshold` (`abtt_cluster_min_similarity = 0.25` iken mesafe eşiği `0.75`).
- `hdbscan`: `sklearn.cluster.HDBSCAN(metric="precomputed", allow_single_cluster=True)` ile çalışır; gürültü (`-1`) noktalarını izole tekil etiketlere dönüştürür.
- `finch`: `finch_cluster` fonksiyonu, orijinal FINCH'i `cannot_link` (`sim <= -0.99`) farkındalığı ve `min_cohesion` erken durdurma eşiği ile uyarlamıştır.

**Mevcut Sınırlamalar:**
1. **Yoğun $N \times N$ Matris Darboğazı:** `build_multiview_similarity_matrix` ve `_cluster_unmatched_vectors` tüm algoritmalar için yoğun `float32`/`float64` $N \times N$ matris üretir. $N = 20\,000$ fotoğrafta `float64` mesafe matrisi tek başına `~3.2 GB` RAM tüketir.
2. **Leiden Topluluk Tespiti Eksikliği:** Çok görünümlü bir benzerlik grafımız olmasına rağmen graf-doğal (graph-native) bir topluluk tespit algoritması (Leiden) henüz seçenekler arasında yoktur.
3. **FINCH Üst Seviye Çoklu Görünüm Kaybı:** `finch_cluster` içinde `k < n` olduğunda (2. seviyeden itibaren) `c_sim = centroids @ centroids.T` yalnızca anlamsal vektör ortalamalarını kullanır; ilk seviyedeki `moment_boost`, `trip_boost` ve `people_boost` sinyalleri üst seviyelerde kaybolur (yalnızca `cannot_link` taşınır).

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **4. Algoritma Olarak Signed / CPM Leiden (`leidenalg` / `igraph`):** Seyrek karşılıklı $k$-NN (mutual $k$-NN, ör. $k=15$) çok görünümlü grafı üzerinde **Constant Potts Model (CPM)** amaç fonksiyonlu Leiden eklenmelidir. CPM, modülaritenin çözünürlük sınırından (küçük 12 karelik gezi albümlerinin büyük tematik albümlere yutulması) tamamen muaftır ve negatif ağırlıklı `cannot-link` kenarlarını doğrudan destekler.
2. **FINCH Üst Seviyelerinde Blok-Ortalama Çok Görünümlü Benzerlik:** `finch_cluster` içinde 2. seviyeden itibaren yalnızca `centroids @ centroids.T` yerine, `base_sim` matrisinin küme çiftleri arasındaki ortalama benzerliğini (veya anlamsal centroid + ortalama trip/people örtüşmesini) kullanmak çok görünümlü bilgiyi tüm hiyerarşi boyunca korur.
3. **HDBSCAN İçin Hibrit `cluster_selection_epsilon` (Malzer & Baum 2020):** `sklearn.cluster.HDBSCAN` çağrısına `cluster_selection_epsilon` parametresi eklenerek yüksek yoğunluklu fotoğraf serilerinin (ör. aynı parkta 40 seri çekim) gereksiz mikro kümelere bölünmesi önlenebilir.

---

## 4. Yarı-Denetimli Kısıtlı Kümeleme (`must-link` ve `cannot-link`)

### 4.1 Literatür & Teknik Bulgular

Kısıtlı kümeleme (Constrained / Semi-Supervised Clustering), alan bilgisini veya kullanıcı geri bildirimlerini örnek çiftleri düzeyinde **must-link (ML)** (aynı kümede olmalı) ve **cannot-link (CL)** (farklı kümelerde olmalı) kısıtları olarak algoritmaya enjekte eder (**Davidson & Basu 2007**; **arXiv:2303.00522**).

- **COP-KMeans (Wagstaff et al., ICML 2001):** $K$-means atama adımında her noktayı ML/CL kısıtlarını ihlal etmeyen en yakın merkeze atar. Ancak $K$'nin önceden bilinmesini gerektirir ve ardışık açgözlü atama sırası nedeniyle uygun çözüm (feasibility) bulamayabilir (CL kısıtlarıyla fizibilite problemi NP-tamdır).
- **Kısıtlı Aglomeratif Kümeleme (Davidson & Ravi, PKDD 2005 / DMKD 2009):** Hiyerarşik birleştirmede ML kısıtları başlangıçta düğümleri tek bileşende birleştirerek (transitive closure) uygulanır; CL kısıtları ise iki küme arasında herhangi bir CL çifti varsa birleştirme mesafesini $+\infty$ yaparak (veya o birleştirmeyi yasaklayarak) uygulanır. Kritik teorik bulgu: tek bağlantı (single linkage) altında bile CL kısıtları **dead-end (çıkmaz)** durumları yaratabilir; bu nedenle ortalama/tam bağlantıda kısıt ihlali denetiminin birleştirme öncesinde yapılması şarttır.
- **Esnek Kısıtlı Spektral / Graf Kesimi (Wang & Davidson, KDD 2010 — CSP):** İkili katı kısıtlar yerine gerçek değerli **inanç derecesi (degree-of-belief)** kısıtları $Q \in [-1, 1]^{N \times N}$ tanımlar ve kısıt memnuniyeti için alt sınır koyarak polinom zamanda deterministik genelleştirilmiş özdeğer çözümü üretir. Bu yaklaşım, gürültülü veya çelişkili kullanıcı/sezgisel kısıtların tüm kümeyi bozmasını engeller.
- **Kısıtlı Topluluk Tespiti (Constrained Leiden / Signed Graph Cut; PMC4201489):** Graf tabanlı topluluk tespitinde ML çiftleri süper-düğüm daraltması (node contraction) veya yüksek pozitif kenar ağırlığı ile, CL çiftleri ise negatif kenar ağırlığı (signed modularity / signed CPM) ile kodlanır. Böylece Leiden algoritmasının yerel düğüm taşıma ve iyileştirme fazları, CL ihlallerini amaç fonksiyonu cezası olarak doğrudan minimize eder.
- **Güncel Yönelim (arXiv:2212.14437 & arXiv:2312.04209):** Güven tabanlı (confidence-based) ML/CL kısıtları ve graf kabalaştırma (graph coarsening) ile hem yatay (ML/CL) hem dikey (hiyerarşi) kısıtları büyük veri tabanlarında çözmek mümkündür.

### 4.2 Mevcut Kod Tabanımızla Bağlantı

Projemizde kısıtlı kümeleme halihazırda **iki farklı kaynak** üzerinden kısmen uygulanmaktadır:
1. **Otomatik Coğrafi `cannot-link` (`src/clustering.py`):** `build_multiview_similarity_matrix` içinde farklı ülkelerdeki veya > `150 km` uzaklıktaki iki gezi şehri arasında `cannot_link[i, j] = True` ve `sim[i, j] = -1.0` atanır. Kümeleme sonrası `_split_clusters_on_cannot_link` fonksiyonu, bir küme içinde CL ihlali varsa üyeleri `geo_city` alanına göre zorla böler. Mikro-küme birleştirme aşamasında da `_has_trip_cannot_link_conflict` denetimi çalışır.
2. **Kullanıcı Geri Bildirimi Tabanlı Kısıtlar (`src/cluster_planner.py`):** `rejected_titles_by_media` ve `rejected_album_by_media` yapıları, kullanıcının veya Hakem LLM'in reddettiği `fotoğraf ↔ mevcut albüm` eşleşmelerini engeller (bir tür **instance-to-cluster cannot-link**).

**Mevcut Sınırlamalar:**
1. **Sonradan Bölme (Post-Hoc Splitting) Zafiyeti:** `AgglomerativeClustering` ve `HDBSCAN` içinde `sim = -1.0` yalnızca mesafeyi `2.0` yapar; ortalama bağlantı (average linkage) iki büyük küme arasında az sayıda CL çifti varsa ortalaması hâlâ `distance_threshold` altında kalabileceği için kümeleri **birleştirebilir**, sonra `_split_clusters_on_cannot_link` bunu yalnızca `geo_city` dizesine göre kaba biçimde böler (GPS'i olmayan veya farklı metin yazımına sahip kareler yanlış grupta kalabilir).
2. **`must-link` Eksikliği:** Aynı WhatsApp toplu aktarımındaki (`is_wa_batch`), aynı 60 saniyelik seri çekimdeki (burst) veya kullanıcının daha önce "bu iki kare aynı albümde" diye onayladığı çiftler için henüz açık bir `must-link` mekanizması yoktur.
3. **Kullanıcı Kısıtlarının Kümeleme Grafına Akıtılmaması:** Kullanıcının önceki dry-run/review kararlarında aynı yeni albüme koyduğu (ML) veya birbirinden ayırdığı (CL) fotoğraf çiftleri, Stage 3 çok görünümlü grafına çift yönlü kısıt olarak henüz enjekte edilmemektedir.

### 4.3 Uygulanabilir Geliştirme Önerileri

1. **Gerçek Kısıtlı Aglomeratif & Graf Daraltma (ML Contraction):**
   - **ML (Must-Link):** Aynı seri çekim (ör. `< 30 sn` ve yüksek görsel benzerlik `> 0.85`) veya kullanıcı onaylı ML çiftleri, kümeleme öncesinde **süper-düğüm (super-node)** olarak daraltılabilir (vektör ortalaması + birleşik meta veri). Bu hem $N$'i küçültür (hız + RAM kazancı) hem de ML ihlalini imkânsız kılar.
   - **CL (Cannot-Link):** Aglomeratif kümelemede `sim = -1.0` (`dist = 2.0`) yerine, CL çiftlerinin mesafesini `1e6` gibi büyük bir ceza değerine (veya özel birleştirme döngüsünde `np.inf`) çekmek ortalama bağlantının CL ihlali yapmasını **baştan engeller**.
2. **Esnek / Güven-Tabanlı Kısıtlar (Wang & Davidson 2010):** Coğrafi CL katı (hard) kalırken, sezgisel sinyaller (ör. farklı yıllardaki benzer etkinlikler) yumuşak (soft) negatif ağırlıkla kodlanarak çelişkili kısıtların çıkmaz (infeasibility) yaratması önlenmelidir.
3. **Signed Leiden ile Doğal CL Entegrasyonu:** Leiden algoritması eklendiğinde, CL çiftleri grafa negatif ağırlıklı kenarlar ($w_{ij} = -\lambda_{\text{CL}}$) olarak eklendiğinde, post-hoc bölme yamasına gerek kalmadan kümeleme sırasında ayrışma sağlanır.

---

## 5. Cohesion Guard ve Aykırı Değer Tespiti (`unassigned_review` Yönlendirmesi)

### 5.1 Literatür & Teknik Bulgular

Bir kümeleme algoritmasının ürettiği her küme, kullanıcıya yeni bir albüm olarak sunulacak kadar homojen değildir. İçsel küme doğrulama (internal cluster validation) ve aykırı değer (outlier) tespiti literatürü dört tamamlayıcı ölçüt sunar:

1. **Küme İçi Tutarlılık (Internal Cohesion) ve Merkez Uzaklığı:** Bir kümedeki üyelerin birim centroid'e olan ortalama kosinüs benzerliği ($\bar{s}_C = \frac{1}{|C|} \sum_{x \in C} x^T \mu_C$), küresel (globular) kümelerde hızlı ve $O(|C| \cdot d)$ maliyetlidir. Ancak **iki alt-temanın birleştiği çift modlu (bimodal) kümelerde** centroid iki modun ortasında boşluğa düşebilir veya yüksek boyutlu anizotropik uzaylarda eşik seçimi veri setine bağımlı kalır.
2. **Silhouette Katsayısı (Rousseeuw, 1987):** Her nokta $i$ için kendi kümesine ortalama uzaklığı $a(i)$ ile en yakın komşu kümeye ortalama uzaklığı $b(i)$'yi karşılaştırır:
   $$s(i) = \frac{b(i) - a(i)}{\max(a(i), b(i))} \in [-1, 1]$$
   Hem iç tutarlılığı ($a$) hem de kümeler arası ayrışmayı ($b$) birlikte ölçer. Negatif $s(i)$ değerleri, fotoğrafın yanlış kümeye düştüğünün veya sınırda bir aykırı kare olduğunun doğrudan göstergesidir. Zayıf yönü: dışbükey (convex) küme varsayımı yapar ve tam matris gerektirir.
3. **DBCV — Density-Based Clustering Validation (Moulavi et al., SIAM SDM 2014):** Silhouette'in dışbükeylik sınırını aşmak için yoğunluk bağlantılı (density-connected) yollar ve karşılıklı erişilebilirlik MST'si üzerinden küme içi seyrekliği (DSC) ile kümeler arası ayrışmayı (DSPC) karşılaştırır. 2025 tarihli karşılaştırmalı değerlendirme (PMC12453699), DBCV'nin içbükey ve değişken yoğunluklu kümelerde Silhouette, Davies-Bouldin ve Calinski-Harabasz metriklerinden belirgin biçimde daha bilgilendirici olduğunu doğrulamıştır.
4. **GLOSH — Global-Local Outlier Score from Hierarchies (Campello et al., *ACM TKDD* 2015):** HDBSCAN'in yoğunluk hiyerarşisinden her nokta $x_i$ için $[0, 1]$ aralığında yerel ve küresel bağlamlı aykırı skoru üretir:
   $$\operatorname{GLOSH}(x_i) = 1 - \frac{\lambda_{\max}(x_i)}{\lambda(x_i)} = 1 - \frac{\varepsilon_{\max}(x_i)}{\varepsilon(x_i)}$$
   Burada $\varepsilon(x_i)$ noktanın gürültüye dönüştüğü en küçük yarıçap, $\varepsilon_{\max}(x_i)$ ise noktanın son bağlı olduğu kümenin (veya alt kümelerinin) varlığını sürdürdüğü en küçük yarıçaptır. GLOSH, seyrek bir gezi kümesinin kenarındaki gerçek bir fotoğrafı haksızca cezalandırmadan, yoğun bir kümenin dışına taşan gerçek aykırı kareleri (`score -> 1.0`) hassas biçimde yakalar.
5. **$k$-NN Yerel Yoğunluk / LOF (Breunig et al., SIGMOD 2000):** Bir noktanın $k$-en yakın komşu mesafesini komşularının yerel yoğunluğuyla kıyaslar; HDBSCAN dışındaki algoritmalarla (Agglomerative, FINCH, Leiden) birlikte model-bağımsız aykırı skoru üretmek için idealdir.

### 5.2 Mevcut Kod Tabanımızla Bağlantı

`src/clustering.py` içindeki `apply_cohesion_guard` ve `src/cluster_planner.py` (satır 1540–1744) iki aşamalı bir güvenlik ağı uygular:
- **Üye Budama:** Aday şemsiye kümede centroid benzerliği `min_member_sim` (`min_member_centroid_sim_abtt = 0.18` veya `raw = 0.72`) altında kalan kareler atılır; atılan kareler tekil mikro-küme (`M*`) olarak `evicted_from_by_cid` kaydıyla (kendi atıldığı kümeye geri dönemeyecek şekilde) yeniden değerlendirmeye girer.
- **Küme Reddi:** Budama sonrası kalan üye sayısı `cluster_min_size` altında kalırsa veya yeniden hesaplanan ortalama centroid benzerliği `min_cohesion` (`min_cluster_cohesion_abtt = 0.32` veya `raw = 0.78`) eşiğinin altına düşerse tüm küme `cohesion_rejected_clusters` listesine alınarak `unassigned_review` olarak işaretlenir.

**Mevcut Sınırlamalar:**
1. **Tek Merkez (Single-Centroid) Körlüğü:** Çok günlü ve görsel olarak çeşitli bir gezi albümü (ör. "Kapadokya": balonlar + yeraltı şehri + akşam yemeği) yüksek çeşitliliğe sahiptir. Tek bir centroid'e göre kosinüs benzerliği düşük çıkabilir ve bu geçerli gezi albümü `apply_cohesion_guard` tarafından haksızca `unassigned_review` içine atılabilir.
2. **Ayrışma (Separation) Eksikliği:** `apply_cohesion_guard` yalnızca iç tutarlılığa (`a(i)` benzeri) bakar; kümenin komşu kümeden gerçekten ayrışıp ayrışmadığını (`b(i)` / Silhouette) ölçmez. İki zayıf ayrışmış alt-küme ayrı ayrı albüm önerisi üretebilir.
3. **Arketip-Bağımsız Sabit Eşik:** `ongoing_theme` (yüksek görsel homojenlik beklenir) ile `travel_destination` (daha düşük görsel homojenlik, yüksek coğrafi/zamansal tutarlılık beklenir) aynı `min_cohesion` ve `min_member_sim` eşikleriyle denetlenir.

### 5.3 Uygulanabilir Geliştirme Önerileri

1. **Çoklu-Görünüm & Arketip-Duyarlı Cohesion Guard:** `travel_destination` ve `event_celebration` arketiplerinde tutarlılık yalnızca anlamsal centroid ile değil, `sim_matrix` (çok görünümlü benzerlik) üzerindeki ortalama iç kenar ağırlığı veya $k$-NN iç yoğunluğu ile ölçülmelidir. Böylece bir tatildeki farklı sahneler (müze + sokak + yemek) coğrafi/zamansal bütünlükleri sayesinde korunur.
2. **Algoritma-Uygun Aykırı Skoru Entegrasyonu:**
   - HDBSCAN seçiliyse `outlier_scores_` (GLOSH) üzerinden yüksek kuantil (ör. `GLOSH > 0.75` veya üst `%10` + düşük üyelik olasılığı `probabilities_ < 0.3`) doğrudan `unassigned_review` veya yeniden değerlendirme kuyruğuna yönlendirilmelidir.
   - Agglomerative / FINCH / Leiden seçiliyse küme içi **$k$-NN ortalama benzerliği** (ör. $k=5$) + **örnek-bazlı Silhouette skoru** (`s(i) < 0.0` olan sınır karelerin budanması) eklenmelidir.
3. **Çift-Modlu Küme Bölme (Split-Before-Reject):** `apply_cohesion_guard` bir kümeyi tamamen `unassigned_review` olarak reddetmeden önce, küme boyutu `>= 2 * min_album_size` ise 2'li alt-bölümleme (ör. 2-medoid veya 2-bileşenli spektral kesim) deneyip alt kümelerin yüksek tutarlılığa ulaşıp ulaşmadığını kontrol edebilir. Bu, yanlışlıkla tek büyük torba kümede birleşmiş iki temiz albümü kurtarır.
4. **Kütüphane Düzeyinde Kalite Telemetrisi (DBCV / Silhouette):** Dry-run `plan.json` raporuna küme bazlı ortalama Silhouette ve (HDBSCAN için) DBCV skoru eklenerek eşik kalibrasyonu ölçülebilir hale getirilmelidir.

---

## 6. Artımlı / Çevrimiçi Kümeleme (Haftalık Yeni Fotoğraflar, Kararlılık ve Küme Kayması)

### 6.1 Literatür & Teknik Bulgular

Gerçek bir kullanıcı Google Fotoğraflar arşivine her hafta 50–300 yeni fotoğraf ekler. Her hafta tüm kütüphaneyi baştan kümelemek (batch re-clustering) yalnızca $O(N^2)$ hesaplama maliyeti yaratmakla kalmaz, daha kritik bir UX sorununa yol açar: **küme kararsızlığı (cluster instability / label flip)**. Küçük bir yeni veri eklentisi, önceki hafta önerilen veya oluşturulan albüm sınırlarını kaydırabilir.

Literatürde bu problem üç ana yaklaşımla çözülür:

1. **Evrimsel Kümeleme (Evolutionary Clustering — Chakrabarti, Kumar & Tomkins, KDD 2006; Chi et al., *ACM TKDD* 2009; Xu et al., arXiv:1104.1990):** Her $t$ zaman adımında kümeleme amaç fonksiyonu iki terimin dengesi olarak tanımlanır:
   $$\mathcal{J}_t = \operatorname{SnapshotQuality}(C_t, M_t) - c_p \cdot \operatorname{HistoryCost}(C_t, C_{t-1})$$
   **Chi et al. (2009)** iki somut çerçeve tanımlamıştır: **PCQ (Preserving Cluster Quality)** mevcut kümelerin geçmiş verideki kalitesini korurken, **PCM (Preserving Cluster Membership)** düğümlerin önceki zaman adımındaki küme üyeliklerinden sapmasını cezalandırır.
2. **HDBSCAN `approximate_predict` ve Üyelik Projeksiyonu (McInnes et al., JOSS 2017):** Mevcut yoğunluk hiyerarşisini (condensed tree) dondurarak yeni gelen noktaları $O(\log N)$ zamanda en yakın kararlı kümeye atar veya gürültü (`-1`) olarak işaretler. Ancak **arXiv:2601.20680** (*Online Density-Based Clustering for Real-Time Narrative Evolution Monitoring*, 2026) çalışmasının gösterdiği gibi, HDBSCAN gerçek anlamda artımlı güncelleme yapamaz; yeni ortaya çıkan temalar (ör. yeni bir hobi veya yeni bir seyahat) yalnızca `approximate_predict` ile gürültüye düşer ve ancak periyodik yeniden kümeleme veya akış tabanlı mikro-kümeleme ile keşfedilir.
3. **Çevrimiçi Mikro-Küme + Periyodik Makro-Küme Mimarisi (DenStream — Cao et al. 2006; DBSTREAM — Hahsler & Bolaños 2016; BIRCH — Zhang et al. 1996):** İki fazlı (online-offline) akış kümeleme paradigmasıdır:
   - **Online Faz:** Yeni gelen her örnek ya mevcut onaylı bir albüme/çekirdek mikro-kümeye (p-micro-cluster) yüksek güvenle atanır ya da bir "aday tampon havuzuna" (outlier/o-micro-cluster buffer) alınır.
   - **Offline / Periyodik Faz:** Yalnızca tampon havuz belirli bir hacme ulaştığında (ör. yeni bir 15 karelik seyahat veya 35 karelik yeni hobi biriktiğinde) tampon üzerinde lokal kümeleme çalıştırılır. Bu sayede **eski onaylı albümler hiç kıpırdamaz** (sıfır drift), yalnızca yeni doğan temalar keşfedilir.

### 6.2 Mevcut Kod Tabanımızla Bağlantı

Projemizin mimarisi aslında doğal olarak artımlı bir akışa oldukça yakındır, ancak henüz tam anlamıyla "durum-farkındalıklı (stateful) artımlı kümeleme" değildir:
- `src/cluster_planner.py` içinde `skip_in_albums = True` ayarı, halihazırda Google Fotoğraflar'da bir albümde olan fotoğrafları planlama dışında bırakır.
- Stage 2 (Mevcut Albüm Eşleştirme), yeni fotoğrafları önce `target_album_rows` (mevcut albüm centroid'leri + ABTT+CSLS + Hakem LLM) ile eşleştirir.
- Ancak eşleşmeyen tüm fotoğraflar (`unmatched_rows`) her `plan` çalıştırmasında **sıfırdan toplu olarak** kümelenir; ayrıca ABTT ana bileşenleri (`apply_abtt`) her çalıştırmada güncel `non_noise_rows` dağılımı üzerinden yeniden hesaplanır.

**Mevcut Sınırlamalar:**
1. **ABTT Uzay Kayması (Subspace Drift):** Haftalık yeni fotoğraflar eklendikçe `apply_abtt` ile çıkarılan üst ana bileşenler (`abtt_top_components = 1`) hafifçe döner; bu da mevcut albüm eşleştirme skorlarını ve CSLS eşiklerini çalışma arasında oynatabilir.
2. **Önceki Planın Unutulması:** Kullanıcı henüz `execute` etmediği veya bir kısmını onayladığı `unassigned_review` havuzunu sonraki hafta tekrar planladığında, yeni gelen 100 kare önceki haftanın henüz atanmamış kareleriyle farklı kümelere ayrılabilir ve albüm başlıkları değişebilir.
3. **Centroid Kayması (Album Centroid Drift):** Bir mevcut albüme zamanla çok sayıda yeni fotoğraf eklendiğinde, albümün başlangıçtaki örnek centroid'i güncellenmezse (veya üstel hareketli ortalama / sabit çapa kullanılmazsa) albümün tematik odağı zamanla kayabilir.

### 6.3 Uygulanabilir Geliştirme Önerileri

1. **İki Katmanlı Online-Offline Planlama Mimarisi (DenStream İlkesi):**
   - **Katman 1 (Sabit Çapalı Online Atama):** Mevcut Google Photos albümleri + kullanıcının onayladığı plan albümleri "sabit çekirdek" kabul edilir. Haftalık yeni gelen fotoğraflar önce bu çekirdeklere ABTT+CSLS + Hakem LLM ile atanır.
   - **Katman 2 (Tampon Havuzu — Unassigned Pool):** Yalnızca mevcut albümlere eşleşmeyen yeni kareler + önceki haftadan kalan `unassigned_review` kareleri üzerinde lokal kümeleme çalıştırılır. Böylece tüm kütüphane ($N$) yerine yalnızca küçük tampon ($N_{\text{buf}} \ll N$) kümelenir.
2. **Dondurulmuş / Versiyonlanmış ABTT Projeksiyonu:** ABTT ortalama vektörü ($\mu$) ve üst ana bileşen matrisi ($U_k$) SQLite içinde versiyonlanarak saklanmalı; yalnızca kütüphane hacmi belirgin biçimde büyüdüğünde (ör. `%20+` yeni fotoğraf veya kullanıcı isteğiyle `--refit-abtt`) yeniden fit edilmelidir. Bu, haftalık çalışmalarda skor kararlılığını garanti eder.
3. **Evrimsel Kümeleme Çapası (PCM History Cost):** Önceki planda henüz uygulanmamış ama kullanıcının incelediği taslak kümeler varsa, yeni planlamada önceki küme üyelikleri zayıf bir `must-link` ön-bilgisi (ör. `+0.05` benzerlik bonusu) olarak enjekte edilerek gereksiz etiket/başlık salınımı (label flip) önlenebilir.
4. **Centroid Drift Koruması:** Mevcut albümlerin centroid'leri güncellenirken tüm yeni eklemeler yerine **çapa-ağırlıklı ortalama** (ör. `%70` orijinal/temsili örnekler + `%30` yeni onaylı üyeler) kullanılmalı; böylece bir albüm zamanla bambaşka bir temaya sürüklenmez.

---

## 7. LLM Tabanlı Küme İsimlendirme İçin Medoid + MMR / MaxMin Çeşitlilik Örneklemesi

### 7.1 Literatür & Teknik Bulgular

Bir fotoğraf kümesine LLM ile doğal, özgül ve kapsayıcı bir çatı albüm başlığı ürettirirken tüm üyelerin (ör. 150 fotoğrafın) özetlerini prompt'a koymak hem token maliyetini artırır hem de "bağlam içi tekrar" nedeniyle LLM'in baskın bir alt-sahneye aşırı odaklanmasına yol açar. Literatürde temsilci (representative) seçimi için üç temel mekanizma öne çıkar:

1. **Medoid / Centroid-En-Yakın Seçimi:** Kümenin ağırlık merkezine ($\mu_C$) en yakın $m$ örneği seçmek kümenin **ana temasını** (prototipini) yüksek kesinlikle yakalar. Ancak yalnızca en yakın örnekler seçildiğinde, özellikle seri çekimlerin (burst) yoğun olduğu fotoğraf kümelerinde ilk 3–6 medoid neredeyse **aynı sahnenin kopyaları** olur ve kümenin diğer alt-yönlerini (ör. bir gezinin hem mimari hem doğa yönünü) gizler.
2. **MMR — Maximal Marginal Relevance (Carbonell & Goldstein, ACM SIGIR 1998):** Bilgi erişim ve çoklu-belge özetleme literatürünün temel taşı olan MMR, her adımda seçilmiş küme $S$'e eklenecek adayı hem merkez/sorgu ilgisi hem de mevcut seçilenlerden yenilik (diversity) dengesiyle açgözlü (greedy) olarak seçer:
   $$d^* = \arg\max_{d_i \in C \setminus S} \left[ \lambda \cdot \operatorname{sim}(d_i, \mu_C) - (1 - \lambda) \cdot \max_{d_j \in S} \operatorname{sim}(d_i, d_j) \right]$$
   - $\lambda = 1$: saf merkez yakınlığı (medoid).
   - $\lambda = 0$: saf çeşitlilik (MaxMin).
   - $\lambda \in [0.5, 0.7]$: literatürde (Carbonell & Goldstein 1998; BERTopic — Grootendorst 2022) konu temsilini bozmadan tekrarı kıran en verimli aralıktır.
3. **Farthest Point Sampling / MaxMin Traversal (Gonzalez, *Theoretical Computer Science* 1985):** İlk noktadan (ör. medoid'den) başlayarak her adımda daha önce seçilmiş noktalara en uzak (minimum mesafesi maksimum) noktayı seçer:
   $$d^* = \arg\max_{d_i \in C \setminus S} \min_{d_j \in S} \operatorname{dist}(d_i, d_j)$$
   Metrik $k$-center problemi için kanıtlanmış **2-yaklaşım (2-approximation)** garantisine sahiptir ve $O(k \cdot |C|)$ zamanda çalışır. Ancak saf MaxMin, küme kenarındaki gürültülü/uç kareleri seçme riski taşır; bu yüzden pratikte **çekirdek alt-küme (ör. centroid benzerliği medyanın üstünde olan kareler) üzerinde MaxMin** veya doğrudan **Medoid + MMR** tercih edilir.
4. **BERTopic + LLM Otomatik Konu Etiketleme (Grootendorst 2022; arXiv:2408.07003; arXiv:2502.18469):** Güncel LLM tabanlı küme isimlendirme çalışmaları, yalnızca anahtar kelimelerin (c-TF-IDF) değil, **MMR ile çeşitlendirilmiş 5–8 temsili belgenin** ve **küme-ayırt-edici terimlerin (c-TF-IDF)** birlikte prompt'a verilmesinin aşırı genel ("torba") başlıkları azalttığını ve özgüllüğü ciddi biçimde artırdığını göstermektedir.

### 7.2 Mevcut Kod Tabanımızla Bağlantı

`src/cluster_planner.py` içindeki `_select_representative_summaries` (satır 523–582) ve `_build_cluster_brief` (satır 585–659) fonksiyonları LLM'e gönderilecek küme özetini hazırlar:
- İlk 3 örnek olarak centroid'e en yakın 3 medoid (`medoid_order[:3]`) alınır.
- Ardından kronolojik sıradaki ilk, ortanca ve son kare (`0, n//2, n-1`) eklenerek zamansal çeşitlilik sağlanır; toplam `max_samples = 6` özet döndürülür.
- Ayrıca `top_themes`, `top_suggested_albums`, `top_tags`, `top_locations`, `dominant_domains`, `dominant_activities`, `archetype`, `dominant_trip_city` ve `people_aliases` istatistikleri `Counter.most_common` ile eklenir.

**Mevcut Sınırlamalar:**
1. **Top-3 Medoid Tekrarı:** `medoid_order[:3]` yalnızca birebir aynı metni (`seen_summaries`) eler; ancak anlamca neredeyse özdeş 3 farklı cümle (ör. *"Güneşli havada sahilde yürüyen insanlar"*, *"Sahil kenarında güneşli bir günde yürüyüş"*, *"Kumsalda yürüyen kişiler"*) 6 slotun 3'ünü israf eder.
2. **Anlamsal Çeşitlilik Yerine Yalnızca Zamansal Uç Seçimi:** `0, n//2, n-1` kronolojik seçimi zaman çeşitliliği sağlasa da, `ongoing_theme` gibi çok farklı alt-ortamlar içeren bir kümede anlamsal olarak en çeşitli alt-temaları (ör. yemek + sokak + müze) kapsama garantisi vermez.
3. **c-TF-IDF Eksikliği (Küme Ayırt Ediciliği):** `top_tags` ve `top_themes` yalnızca ham frekans (`Counter`) kullanır. Tüm kütüphanede çok sık geçen genel etiketler (ör. `"dış mekan"`, `"gündüz"`, `"insanlar"`) her kümenin `top_tags` listesinde üst sırayı işgal ederek LLM'in kümeler arası farkı görmesini zorlaştırır.

### 7.3 Uygulanabilir Geliştirme Önerileri

1. **Medoid-Çapalı MMR Örneklemesi (`_select_representative_summaries`):**
   - 1. slot: Kesin **Medoid** ($\arg\max_i x_i^T \mu_C$) — kümenin çekirdek temsilcisi.
   - 2..$k$. slotlar (`max_samples = 6..8`): $\lambda = 0.65$ ile **vektörleştirilmiş MMR** (ABTT birim vektörleri üzerinde kosinüs benzerliği + isteğe bağlı olarak farklı `moment_id` veya `location_name` bonuslu çeşitlilik). Bu işlem $|C| \le 500$ için milisaniyenin altında ($O(k \cdot |C| \cdot d)$) çalışır ve anlamsal tekrarları tamamen ortadan kaldırır.
2. **Güvenli MaxMin (Core-FPS) Alternatifi:** Çok geniş `travel_destination` kümelerinde, centroid benzerliği küme medyanının üzerinde olan "çekirdek üyeler" filtrelenip üzerinde Medoid başlangıçlı Farthest Point Sampling (MaxMin) uygulanarak gezinin tüm farklı duraklarının (ör. müze, plaj, akşam yemeği, sokak) LLM özetinde temsil edilmesi sağlanabilir.
3. **Class-Based TF-IDF (c-TF-IDF) ile Ayırt Edici Etiket Seçimi:** `_build_cluster_brief` içinde `top_tags` ve `top_locations` ham frekans yerine tüm aday kümeler boyunca hesaplanan **c-TF-IDF** skoruyla sıralanmalıdır:
   $$\operatorname{c-TF-IDF}(t, c) = \operatorname{tf}_{t,c} \cdot \log\left(1 + \frac{A}{\operatorname{tf}_t}\right)$$
   Böylece her kümenin brifinginde sadece o kümeyi diğerlerinden ayıran en karakteristik etiketler ve mekanlar yer alır; LLM başlık çakışmaları ve jenerik başlık üretimi azalır.

---

## Önceliklendirilmiş Uygulama Yol Haritası

| Öncelik | İyileştirme | Hedef Dosya | Beklenen Etki | Uygulama Karmaşıklığı |
| :---: | :--- | :--- | :--- | :---: |
| **P0** | Medoid + MMR ($\lambda=0.65$) örnekleme + c-TF-IDF etiket sıralaması | `src/cluster_planner.py` | Daha özgül, çakışmasız LLM albüm başlıkları; sıfır ek API maliyeti | Düşük |
| **P0** | PhotoTOC LOO kırpılmış ortalama + ev dönüşü tabanlı `segment_trip_episodes` esnetmesi | `src/event_segmenter.py` | Uzun tatillerde ve festivallerde aşırı bölünmenin giderilmesi | Düşük |
| **P1** | Availability-normalized çok görünümlü benzerlik + FINCH üst seviye çok görünümlü benzerlik | `src/clustering.py` | GPS/kişi eksik fotoğraflarda adil eşleştirme ve daha dengeli kümeler | Orta |
| **P1** | Arketip-duyarlı Cohesion Guard + Split-Before-Reject + GLOSH/Silhouette telemetrisi | `src/clustering.py`, `src/cluster_planner.py` | Geçerli gezi kümelerinin haksız `unassigned_review` reddinin önlenmesi | Orta |
| **P1** | ML süper-düğüm daraltma + CL mesafe cezası (`1e6`) | `src/clustering.py` | Gerçek kısıtlı aglomeratif kümeleme ve hız/bellek kazancı | Orta |
| **P2** | Signed CPM Leiden (`leidenalg`/`igraph`) 4. algoritma desteği | `src/clustering.py`, `src/config.py` | $N > 15\,000$ arşivlerde ölçeklenebilirlik ve çözünürlük-sınırsız topluluk tespiti | Orta-Yüksek |
| **P2** | Versiyonlanmış ABTT projeksiyonu + DenStream tarzı tampon havuzlu artımlı planlama | `src/cluster_planner.py`, `src/database.py` | Haftalık eklemelerde sıfır küme kayması (cluster drift) ve yüksek kararlılık | Yüksek |

---

## Kaynaklar ve Referanslar

| # | Konu | Yazar(lar) & Yıl | Başlık / Yayın | Bağlantı (URL) |
| :---: | :--- | :--- | :--- | :--- |
| 1 | Olay Segmentasyonu | Platt, Czerwinski & Field (2003) | *PhotoTOC: Automatic Clustering for Browsing Personal Photographs* (ICICS-PCM 2003) | https://www.microsoft.com/en-us/research/wp-content/uploads/2003/12/phototoc-pacrim.pdf |
| 2 | Olay Segmentasyonu | Platt, Czerwinski & Field (2002) | *PhotoTOC Technical Report (MSR-TR-2002-17)* | https://www.microsoft.com/en-us/research/wp-content/uploads/2002/02/tr-2002-17.pdf |
| 3 | Olay Segmentasyonu | Cooper, Foote, Girgensohn & Wilcox (2005) | *Temporal Event Clustering for Digital Photo Collections* (ACM TOMM / FXPAL) | http://rotormind.com/projects/portfolio/Beat_Spectrum/source/FXPAL-PR-05-316.pdf |
| 4 | Çok Modlu Segmentasyon | Tian et al. (2016) | *Multi-modal and Multi-scale Photo Collection Summarization* (Multimedia Tools & Applications) | http://staff.ustc.edu.cn/~xinmei/publications_pdf/2016/Multi-modal%20and%20multi-scale%20photo%20collection%20summarization.pdf |
| 5 | Gezi Segmentasyonu | IJACSA (2018) | *Multiple Trips Pattern Mining from Geo-Tagged Photographs* | https://thesai.org/Downloads/Volume9No5/Paper_30-Multiple_Trips_Pattern_Mining.pdf |
| 6 | Çok Görünümlü Graf | Wang et al. (2014) | *Similarity Network Fusion for Aggregating Data Types on a Genomic Scale* (Nature Methods) | https://pubmed.ncbi.nlm.nih.gov/24464287 |
| 7 | Çok Görünümlü Graf | Nie et al. / Survey (2023/2025) | *High-Dimensional Multi-View Clustering Methods (AMGL, SwMC İncelemesi)* | https://arxiv.org/pdf/2303.08582 |
| 8 | Çok Görünümlü Graf | DSMC (2020) | *Double Self-weighted Multi-view Clustering via Adaptive View Fusion* | https://arxiv.org/html/2011.10396v1 |
| 9 | Çok Görünümlü Graf | FGL-MSC / MVGL (2022) | *Fine-grained Graph Learning for Multi-view Subspace Clustering* | https://arxiv.org/pdf/2201.04604v3 |
| 10 | Çok Görünümlü Graf | Liu (2021/2023) | *Adaptive Weighted Multi-View Clustering* | https://arxiv.org/abs/2110.13240 |
| 11 | Kümeleme (FINCH) | Sarfraz, Sharma & Stiefelhagen (2019) | *Efficient Parameter-free Clustering Using First Neighbor Relations* (CVPR 2019) | https://arxiv.org/pdf/1902.11266 |
| 12 | Kümeleme (Leiden) | Traag, Waltman & van Eck (2019) | *From Louvain to Leiden: Guaranteeing Well-Connected Communities* (Scientific Reports) | https://arxiv.org/pdf/1810.08473.pdf |
| 13 | Kümeleme (HDBSCAN) | McInnes, Healy & Astels (2017) | *hdbscan: Hierarchical Density Based Clustering* (JOSS) | https://www.theoj.org/joss-papers/joss.00205/10.21105.joss.00205.pdf |
| 14 | Kümeleme (HDBSCAN) | McInnes & Healy (2017) | *Accelerated Hierarchical Density Clustering* | https://arxiv.org/html/1705.07321v2 |
| 15 | Hibrit HDBSCAN | Malzer & Baum (2019/2020) | *A Hybrid Approach To Hierarchical Density-based Cluster Selection* | https://arxiv.org/abs/1911.02282 |
| 16 | Kısıtlı Kümeleme | Gançarski et al. (2023) | *Semi-Supervised Constrained Clustering: An In-Depth Overview, Ranked Taxonomy and Future Research Directions* | https://arxiv.org/abs/2303.00522 |
| 17 | Kısıtlı Spektral | Wang & Davidson (2010) | *Flexible Constrained Spectral Clustering* (ACM SIGKDD 2010) | https://www.cs.ucdavis.edu/~davidson/Publications/rp058d-wang.pdf |
| 18 | Kısıtlı Hiyerarşik | Clues (2023) | *Constrained Hierarchical Clustering via Graph Coarsening and Optimal Cuts* | https://arxiv.org/html/2312.04209v1 |
| 19 | Kısıtlı Güven-Tabanlı | PCCC (2022) | *An Algorithm for Clustering with Confidence-Based Must-Link and Cannot-Link Constraints* | https://arxiv.org/html/2212.14437v3 |
| 20 | Kısıtlı Topluluk Tespiti | Zhang et al. (2014) | *Active Semi-Supervised Community Detection Based on Must-Link and Cannot-Link Constraints* (PLoS ONE / PMC) | https://pmc.ncbi.nlm.nih.gov/articles/PMC4201489 |
| 21 | Aykırı Değer (GLOSH) | Campello, Moulavi, Zimek & Sander (2015) | *Hierarchical Density Estimates for Data Clustering, Visualization, and Outlier Detection* (dbscan/GLOSH referansı) | https://rdrr.io/cran/dbscan/man/glosh.html |
| 22 | Küme Doğrulama (DBCV) | Moulavi et al. (2014) / Değerlendirme (2025) | *The DBCV Index is More Informative Than DCSI, CDbw, and VIASCKDE Indices* (PMC) | https://pmc.ncbi.nlm.nih.gov/articles/PMC12453699 |
| 23 | Evrimsel Kümeleme | Chakrabarti, Kumar & Tomkins (2006) | *Evolutionary Clustering* (ACM SIGKDD 2006) | https://bibbase.org/network/publication/chakrabarti-kumar-tomkins-evolutionaryclustering-2006 |
| 24 | Evrimsel Spektral | Chi, Song, Zhou, Hino & Tseng (2009) | *On Evolutionary Spectral Clustering* (ACM TKDD) | https://www.microsoft.com/en-us/research/wp-content/uploads/2017/01/09tkdd_evolutionary-1.pdf |
| 25 | Adaptif Evrimsel | Xu, Kliger & Hero (2011/2014) | *Adaptive Evolutionary Clustering* | https://arxiv.org/html/1104.1990v3 |
| 26 | Çevrimiçi Kümeleme | Online Density Clustering (2026) | *Online Density-Based Clustering for Real-Time Narrative Evolution Monitoring* | https://arxiv.org/html/2601.20680 |
| 27 | Çeşitlilik (MaxMin/FPS) | Gonzalez (1985) | *Clustering to Minimize the Maximum Intercluster Distance* (Theoretical Computer Science) | http://www.cs.columbia.edu/~verma/classes/uml/ref/clustering_minimize_intercluster_distance_gonzalez.pdf |
| 28 | Çeşitlilik (MMR) | Carbonell & Goldstein (1998) | *Maximal Marginal Relevance (MMR) Reranking & Summarization* (Özet ve Formülasyon) | https://www.engineerscodex.com/maximal-marginal-relevance-reranking |
| 29 | LLM Konu İsimlendirme | Generative AI Topic Labelling (2024) | *Generative AI for Automatic Topic Labelling* | https://arxiv.org/pdf/2408.07003 |
| 30 | LLM Konu İsimlendirme | Automated Topic Labeling (2025) | *Using LLM-Based Approaches to Enhance and Automate Topic Labeling* | https://arxiv.org/html/2502.18469v1 |
