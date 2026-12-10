# Domain 2: Embedding Anizotropisi, Benzerlik Metrikleri ve Çoklu Temsil Mimarisi

> **Kapsam:** Google Photos AI Organizer projesinde fotoğraf açıklamaları, mevcut albüm profilleri ve görsel içerikler için kullanılan yoğun (dense), seyrek (sparse) ve çok modlu (multimodal) vektör uzaylarının geometrik kalibrasyonu, hubness azaltımı, boyut/bellek optimizasyonu ve çok-prototipli albüm temsili üzerine akademik literatür ve kod tabanı analizi.

---

## Yönetici Özeti

Yüksek boyutlu dil ve görsel-dil (vision-language) modellerinden elde edilen embedding vektörleri, ham kosinüs benzerliği (raw cosine similarity) ile karşılaştırıldığında **dar bir koni (narrow cone)** içerisine sıkışma (**anizotropi**) ve yüksek boyutlu uzaylarda belirli noktaların aşırı sayıda sorgunun en yakın komşusu olması (**hubness**) sorunlarını yaşar. Bu iki geometrik bozulma, kişisel fotoğraf arşivlerinde özellikle geniş temalı mevcut albümlere yanlış pozitif (false positive) atamalar ve yeni kümelemelerde aşırı birleşme (over-merging) üretir.

Bu doküman, projenin vektör işleme omurgasını (`src/embeddings.py`, `src/cluster_planner.py`, `src/clustering.py`, `config.yaml`) altı temel araştırma ekseninde akademik literatürle karşılaştırır ve somut mühendislik geliştirme önerileri sunar:

1. **İzotropi ve Spektral Düzeltme:** ABTT ($D=1,2,3$) vs. BERT-whitening / ZCA whitening.
2. **Hubness Azaltımı ve Ölçek Kalibrasyonu:** 200, 5.000 ve 50.000+ fotoğraf ölçeklerinde CSLS vs. karşılıklı $k$-NN (reciprocal / mutual $k$-NN).
3. **Matryoshka Temsil Öğrenmesi (MRL):** `gemini-embedding-001` ve yerel modellerde 256–3072 boyut aralığında kalite–disk–RAM dengesi.
4. **Görsel + Metin Hibrit Geç Füzyon (Late Fusion):** SigLIP 2, OpenCLIP ve Gemini Embedding 2 ile piksel + açıklama birleşimi.
5. **Sıfır-Kota Yerel Embedding Karşılaştırması:** Türkçe/İngilizce fotoğraf açıklamalarında `local_tfidf` (karakter $n$-gram / BM25 / SVD-LSA) vs. Ollama (`bge-m3`, `nomic-embed-text`, `mxbai-embed-large`).
6. **Albüm Temsili:** Tek merkez (single centroid) yerine çoklu prototip / alt-merkez (sub-centroid) ve $k$-medoid yaklaşımı.

---

## 1. ABTT ($D=1, 2, 3$) vs. BERT-Whitening ve ZCA Whitening

### 1.1 Literatür ve Teknik Bulgular

Önceden eğitilmiş dil modellerinin (PLM) ürettiği temsillerin birim küre üzerinde homojen dağılmadığı, aksine dar bir konide yoğunlaştığı (anizotropi) literatürde kapsamlı biçimde kanıtlanmıştır:

- **Dar Koni ve "Rogue Dimensions" Problemi:** Ethayarajh (2019), BERT, ELMo ve GPT-2 üst katmanlarındaki bağlamsal vektörlerin ortalama çiftler arası kosinüs benzerliğinin $1.0$'a yaklaştığını göstermiştir. Timkey ve van Schijndel (2021), Transformer uzaylarında kosinüs benzerliğinin yalnızca birkaç "aykırı boyut" (rogue dimensions) tarafından domine edildiğini ve bu yüksek varyanslı yönlerin düşük varyanslı gerçek anlamsal farkları maskelediğini ortaya koymuştur.
- **İzotropi Ölçümü:** Arora et al. (2016) ve Mu & Viswanath (2018) tarafından tanımlanan bölüşüm fonksiyonu (partition function) tabanlı izotropi metriği:
  $$I(W) = \frac{\min_{c \in X} Z(c)}{\max_{c \in X} Z(c)}, \quad Z(c) = \sum_{w \in V} \exp(c^\top e(w))$$
  Burada $X$, $W^\top W$ matrisinin özvektörleridir ve $I(W) \in [0, 1]$ aralığında $1$'e yaklaştıkça uzay izotropikleşir.
- **All-but-the-Top (ABTT — Mu & Viswanath, ICLR 2018):** Tüm vektörlerden ortalama vektörün ($\mu$) çıkarılması ve ardından en baskın $D$ temel bileşenin (Principal Components — PC) izdüşümünün elenmesi esasına dayanır:
  $$\tilde{v}_i = (v_i - \mu) - \sum_{j=1}^{D} \left(u_j^\top (v_i - \mu)\right) u_j$$
  Mu & Viswanath (2018), statik kelime vektörlerinde (word2vec, GloVe) $D \approx d/100$ (örneğin 300 boyut için $D \in \{1, 2, 3\}$) değerinin kelime frekans yanlılığını (frequency bias) gidermede en iyi dengeyi sunduğunu göstermiştir. Bağlamsal/cümle embedding'lerinde ise $D=1$ küresel ortalama/konik kaymayı temizlerken, $D=2$ veya $D=3$ ikincil dil/şablon yanlılıklarını (örneğin VLM açıklamalarının hep *"Bu fotoğrafta..."* kalıbıyla başlaması veya Türkçe/İngilizce dil ayrımı ekseni) temizler. Ancak **küçük veya tematik olarak dar arşivlerde $D \ge 3$ seçimi, gerçek en büyük tematik ayrımı** (örneğin *"doğa/manzara vs. iç mekan/insan"*) **silebilir** (Rajaee & Pilehvar, ACL 2021).
- **BERT-Whitening (Su et al., 2021; Huang et al., 2021):** Yalnızca ilk $D$ bileşeni atmak yerine tüm kovaryans matrisini $\Sigma = \frac{1}{N}\tilde{X}^\top \tilde{X} = U \Lambda U^\top$ ayrıştırarak her eksenin varyansını $1$'e eşitler ve eksenler arası korelasyonu sıfırlar:
  - **PCA Whitening:** $W_{\text{PCA}} = \Lambda^{-1/2} U^\top$ — boyut indirgeme ile birleştirildiğinde (Su et al., 2021: 768 → 256 boyut) anlamsal benzerlik performansını neredeyse koruyarak %66'dan fazla depolama ve arama hızlanması sağlar.
  - **ZCA Whitening (Zero-phase Component Analysis):** $W_{\text{ZCA}} = U (\Lambda + \epsilon I)^{-1/2} U^\top$ — PCA whitening sonucunu tekrar orijinal özellik uzayına döndürür (rotasyon korur). Zhuo et al. (WhitenedCSE, ACL 2023) ve WEAT anizotropi kalibrasyon çalışmaları (2026), ZCA whitening'in orijinal vektör geometrisine en yakın izotropik dönüşümü sağladığını göstermiştir.
- **Küçük Örneklemde Whitening Riski ($N \ll d$):** `gemini-embedding-001` (3072 boyut) veya `bge-m3` (1024 boyut) kullanıldığında, $N = 200$–$1.500$ fotoğraflık kişisel kütüphanelerde $N < d$ koşulu oluşur. Bu rejimde ampirik kovaryans matrisi $\Sigma$ **tekil (rank-deficient)** olur; kuyruktaki gürültü özdeğerleri $\lambda_i \approx 0$ olduğu için $\Lambda^{-1/2}$ çarpımı gürültüyü patlatır (variance amplification). Bu nedenle $N < 2d$ iken tam whitening yerine **ABTT** veya **shrinkage-regularized ZCA whitening** ($\Sigma_{\text{reg}} = (1-\alpha)\Sigma + \alpha \cdot \frac{\text{tr}(\Sigma)}{d} I$, Ledoit-Wolf yaklaşımı) zorunludur.

| Yöntem | Dönüşüm | $N < d$ Kararlılığı | Küresel Konik Kayma | Eksen Korelasyonu | Hesaplama Maliyeti |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Mean Centering ($D=0$)** | $v - \mu$ | Çok Yüksek | Kısmen giderir | Kalır | $O(Nd)$ |
| **ABTT ($D=1$)** | $v - \mu - \text{proj}_{u_1}$ | Çok Yüksek | Güçlü giderir | Kısmen kalır | $O(NdD)$ (`randomized_svd`) |
| **ABTT ($D=2, 3$)** | İlk 2–3 PC elenir | Yüksek ($N \ge 50$) | Çok güçlü | Azalır (tema silme riski) | $O(NdD)$ |
| **PCA / ZCA Whitening** | $U(\Lambda+\epsilon I)^{-1/2}U^\top(v-\mu)$ | Düşük ($N < 2d$ iken $\epsilon$/shrinkage şart) | Tamamen giderir | Tamamen sıfırlar | $O(Nd^2 + d^3)$ veya $O(N^2d)$ |

### 1.2 Mevcut Kod Tabanımızla Bağlantı

- `src/embeddings.py` (`apply_abtt`, satır 42–84): Fotoğraf matrisi (`photo_matrix`) ile albüm centroid matrisini (`album_matrix`) dikey olarak birleştirip (`np.vstack`) ortak ortalama $\mu$ çıkarıyor, ardından `n_components` kadar üst temel bileşeni eliyor ve satır bazlı L2 normalizasyonu uyguluyor. `min_dim > 64 and max_remove < (min_dim // 4)` koşulunda `sklearn.utils.extmath.randomized_svd` kullanarak büyük kütüphanelerde hızlı SVD hesaplıyor.
- `config.yaml` (satır 97–99): `enable_abtt_csls: true`, `abtt_top_components: 1`, `abtt_min_samples: 12`.
- `src/cluster_planner.py` (satır 1172–1196): `total_vec_samples >= abtt_min_samples` sağlandığında `apply_abtt` çalışıyor ve hem albüm eşleştirmesi hem de aşama-3 kümeleme ABTT uzayında yürütülüyor.
- **Mevcut Sınırlama:** `abtt_top_components` sabit `1` olarak ayarlıdır. Ayrıca `all_vecs = np.vstack([p_mat, a_mat])` yapılırken 10.000 fotoğraf ile 15 albüm birleştirildiğinde $\mu$ ve $u_1$ neredeyse tamamen fotoğraflarca belirlenir; bu durum normaldir ancak $D$'nin açıklanan varyans oranına (explained variance ratio) göre uyarlanmaması, VLM şablon yanlılığının 2. bileşene sızdığı durumlarda izotropiyi sınırlayabilir.

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **Otomatik Spektral $D$ Seçimi (Explained Variance Gate):** `apply_abtt` içinde sabit `D=1` yerine, $N \ge 100$ için ilk 3 tekil değeri inceleyip yalnızca baskın "anizotropi sıçraması" gösteren bileşenleri (ör. $\sigma_j^2 / \sum \sigma^2 > 0.15$ veya $\sigma_1 / \sigma_2 > 2.5$ ise $D=1$, $\sigma_2 / \sigma_3 > 2.2$ ise $D=2$, üst sınır $D_{\max}=3$) otomatik seçen `abtt_top_components: "auto"` modu eklenebilir.
2. **Büyük Kütüphaneler ($N \ge 2.000$) İçin Opsiyonel Shrinkage-ZCA Whitening:** Özellikle `embedding_output_dim: 768` (MRL) ile birlikte kullanıldığında $N > 2d$ koşulu sağlandığından, `isotropy_method: "abtt" | "zca_shrinkage"` seçeneği eklenerek Ledoit-Wolf düzenlileştirmeli ZCA whitening ($\epsilon = 0.05 \cdot \bar{\lambda}$) A/B testine açılabilir.
3. **Teşhis Loglaması (Isotropy Telemetry):** `apply_abtt` sonrasında ham ve ABTT sonrası ortalama çiftler arası kosinüs benzerliği ($\bar{s}_{\text{raw}}$ vs. $\bar{s}_{\text{abtt}}$) ve ilk 3 PC'nin açıkladığı varyans oranı loglanarak farklı embedding sağlayıcıları (`gemini`, `bge-m3`, `local_tfidf`) için kalibrasyon izlenebilir.

---

## 2. CSLS Hubness Azaltımı, Ölçek Kalibrasyonu ve Karşılıklı $k$-NN

### 2.1 Literatür ve Teknik Bulgular

- **Hubness Olgusu (Radovanović et al., JMLR 2010):** Yüksek boyutlu uzaylarda ($d \ge 64$) en yakın komşu ilişkisi doğası gereği asimetriktir. Bazı vektörler (**hub'lar**) uzayın merkezine yakın olmaları nedeniyle yüzlerce başka noktanın en yakın komşusu olurken, diğerleri (**anti-hub'lar**) hiçbir noktanın komşusu olmaz. Fotoğraf albümü eşleştirmesinde genel/geniş bir albüm (ör. *"Anılar"*, *"Gezi"*) hub davranışına bürünerek alakasız fotoğrafları kendine çeker.
- **CSLS (Cross-domain Similarity Local Scaling — Conneau et al., ICLR 2018):** İki alanlı (bipartite) eşleştirme (fotoğraf $p \in P$ ve albüm $a \in A$) için yerel komşuluk yoğunluğunu çıkaran simetrik bir ölçekleme metriğidir:
  $$\text{CSLS}(p, a) = 2 \cos(p, a) - r_A(p) - r_P(a)$$
  Burada $r_A(p) = \frac{1}{k_A} \sum_{a' \in \mathcal{N}_{k_A}(p)} \cos(p, a')$ ve $r_P(a) = \frac{1}{k_P} \sum_{p' \in \mathcal{N}_{k_P}(a)} \cos(p', a)$ değerleridir. Conneau et al. (2018), MUSE sözlük eşleştirme kıyaslamasında $k=10$ varsayılanı ile ham en yakın komşuya (NN) kıyasla belirgin P@1 artışı ve hub kuyruğunda keskin daralma raporlamıştır.
- **Kapsamlı Hubness Kıyaslaması (Feldbauer & Flexer, KAIS 2019):** 28 veri kümesinde yapılan sistematik karşılaştırmada, yerel ölçekleme (Local Scaling — Zelnik-Manor & Perona, 2004), Mutual Proximity (Schnitzer et al., 2012) ve karşılıklı $k$-NN (Mutual / Reciprocal $k$-NN) yöntemlerinin hubness çarpıklığını ($S_{N_k}$) en tutarlı biçimde düşüren yöntemler olduğu gösterilmiştir.
- **$k$-Reciprocal Encoding ve Karşılıklı $k$-NN (Zhong et al., CVPR 2017):** Görsel yeniden-sıralama (re-ranking) literatüründe bir galeri öğesi $a$, sorgu $p$'nin ilk $k$ komşusu arasındaysa **ve** $p$ de $a$'nın ilk $k$ komşusu arasındaysa ($a \in \mathcal{N}_k(p) \land p \in \mathcal{N}_k(a)$) eşleşme **karşılıklı ($k$-reciprocal)** sayılır. Zhong et al. (2017), $k$-reciprocal komşuluk kümeleri üzerinden Jaccard mesafesi hesaplayarak Market-1501 ve CUHK03'te mAP'yi dramatik biçimde artırmıştır.
- **Ölçek Değişiminin (200 vs. 5.000 vs. 50.000+ Fotoğraf) CSLS Üzerindeki Etkisi:**
  Fotoğraf sayısı $N$ arttıkça, sabit $k_P = 10$ değeri albümün en yakın 10 fotoğrafını seçer.
  - **$N = 200$ fotoğraf:** $k_P = 10$, tüm kütüphanenin **%5'ine** karşılık gelir; $r_P(a)$ görece düşüktür, bu yüzden $\text{CSLS}(p,a) = 2\cos - r_A - r_P$ değerleri **daha yüksek** çıkar.
  - **$N = 5.000$ fotoğraf:** $k_P = 10$, tüm kütüphanenin **%0,2'sidir**; her albümün en yakın 10 fotoğrafı artık neredeyse kopya/çok yakın fotoğraflardan oluşur. $r_P(a)$ yükselir, dolayısıyla aynı kalitedeki bir eşleşmenin CSLS skoru **aşağı kayar**.
  - **$N = 50.000+$ fotoğraf:** $k_P = 10$ yalnızca **%0,02'lik** aşırı dar bir tepe kuyruğunu (burst/yakın-kopya çekimleri) örnekler. $r_P(a) \to \max_p \cos(p, a)$ sınırına yaklaşır ve gerçek pozitif eşleşmeler bile sabit `csls_auto_match_threshold: 0.16` eşiğinin altında kalarak kaçırılır (false negative patlaması). Ayrıca $N \times M$ matrisinin tam sıralanması (`np.sort`) yerine `np.argpartition` / FAISS kullanılmazsa bellek ve CPU süresi büyür.

| Kütüphane Ölçeği ($N$) | Sabit $k_P=10$ Oranı | $r_P(a)$ Davranışı | Önerilen Adaptif $k_P$ | Önerilen Eşik Kalibrasyonu |
| :--- | :---: | :--- | :--- | :--- |
| **Küçük ($N \approx 200$)** | %5,0 | Düşük (geniş dağılım) | $\max(5, \lfloor 0.03 N \rfloor) \approx 6$ | Standart eşik (`0.16`) veya z-score |
| **Orta ($N \approx 5.000$)** | %0,2 | Orta-Yüksek | $\text{clamp}(\lfloor \sqrt{N} \rfloor, 10, 50) \approx 50$ veya $0.01 N$ | Adaptif $k_P$ + ikinci-en-iyi marjı ($\Delta_{\text{top1-top2}}$) |
| **Büyük ($N \ge 50.000$)** | %0,02 | Çok Yüksek (burst/kopya doyumu) | $\text{clamp}(\lfloor \sqrt{N} \rfloor, 15, 100)$ + burst dedup sonrası | Yüzdelik/z-score normalizasyonu + reciprocal $k$-NN filtresi |

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `src/embeddings.py` (`compute_csls`, satır 87–101): `r_a = np.sort(sims, axis=1)[:, -ka:].mean(axis=1, keepdims=True)` ve `r_p = np.sort(sims, axis=0)[-kp:, :].mean(axis=0, keepdims=True)` ile tam CSLS hesaplıyor.
- `config.yaml` (satır 100–104): `csls_k_albums: 5`, `csls_k_photos: 10`, `csls_auto_match_threshold: 0.16`, `csls_vision_confirm_threshold: 0.06`, `csls_borderline_threshold: 0.04`.
- `src/cluster_planner.py` (satır 1197–1335):
  - Mevcut albüm sayısı $\ge 2$ olduğunda `compute_csls` çalışıyor.
  - Çift korumalı (dual-gate) karar mekanizması var: CSLS skoru eşiği geçerken aynı zamanda ham kosinüs benzerliğinin de `effective_merge_min_sim` (`0.86`) üzerinde olması aranıyor. Sınırda kalan adaylar (`csls_borderline_threshold: 0.04`) LLM borderline yargıcına (`borderline_candidates`) gönderiliyor.
- **Mevcut Riskler:**
  1. `csls_k_photos: 10` sabit olduğu için 50.000+ fotoğraflık kütüphanelerde $r_P(a)$ doyuma ulaşır ve CSLS skorları sistematik olarak sıkışır.
  2. `np.sort` tüm matrisi $O(NM \log N)$ sürede sıralar; oysa yalnızca en büyük $k$ eleman gerektiğinden `np.partition` $O(NM)$ sürede aynı sonucu verir.
  3. Mevcut albüm sayısı çok azsa (ör. $M = 2$–$4$ albüm) `ka = min(5, M)` tüm albümlerin ortalamasını alır; bu durumda $r_A(p)$ yerel komşuluk değil küresel ortalama olur ve 2 albümlü durumda $\text{CSLS}(p, a_1) = -\text{CSLS}(p, a_2)$ simetrisine indirgenir.

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **Ölçek-Uyarlamalı (Scale-Adaptive) $k_P$:** `config.yaml` içine `csls_k_photos_mode: "adaptive"` seçeneği eklenerek $k_P = \text{clip}(\lfloor \sqrt{N} \rfloor, 10, 100)$ formülü kullanılabilir (200 fotoğraf → 14, 5.000 fotoğraf → 70, 50.000 fotoğraf → 100). Böylece $r_P(a)$'nın aşırı dar kuyruğa (burst/kopyalara) sıkışması önlenir.
2. **Hızlandırma (`np.partition`):** `compute_csls` içinde `np.sort(...)[:, -ka:]` yerine `np.partition(..., -ka)[:, -ka:]` kullanılarak 50.000+ fotoğrafta sıralama maliyeti $O(N \log N)$'den $O(N)$'e indirilebilir.
3. **Top-1 / Top-2 Marjı ve Karşılıklı $k$-NN Doğrulaması:** Otomatik eşleşme kararında (`csls_auto_match_threshold`) yalnızca mutlak CSLS skoruna değil, aynı zamanda `best_csls - second_best_csls >= 0.04` (karar marjı) ve $p$'nin ilgili albümün üst-$k_{\text{rec}}$ komşusu içinde yer alması (reciprocal rank guard) koşuluna bakılması, sınırda kalan fotoğrafları daha isabetli biçimde borderline yargıcına yönlendirir.

---

## 3. Matryoshka Representation Learning (MRL) ile Boyut, Disk ve RAM Optimizasyonu

### 3.1 Literatür ve Teknik Bulgular

- **Matryoshka Representation Learning (Kusupati et al., NeurIPS 2022):** Geleneksel embedding modelleri bilgiyi tüm boyutlara homojen yaydığı için son boyutlar kesildiğinde (naive truncation) temsil kalitesi çöker. MRL, eğitim sırasında kayıp fonksiyonunu iç içe geçmiş önek boyutlarında ($m \in \mathcal{M}$, ör. $\{64, 128, 256, 512, 768, 1536, 3072\}$) eşzamanlı optimize eder:
  $$\mathcal{L}_{\text{MRL}} = \sum_{m \in \mathcal{M}} c_m \, \mathcal{L}\big(\text{norm}(z_{1:m}), y\big)$$
  Bu sayede en yüksek bilgi yoğunluğuna sahip kaba-taneli (coarse-to-fine) anlamsal özellikler vektörün ilk boyutlarına kodlanır. Kusupati et al. (2022), ImageNet büyük ölçekli geri getirmede (retrieval) eşdeğer doğrulukta **14×'e kadar daha küçük boyut** ve **14× gerçek dünya hızlanması** bildirmiştir.
- **`gemini-embedding-001` MRL Performansı (Lee et al., 2025 — arXiv:2503.07891):** Google'ın Gemini tabanlı embedding modeli 100+ dilde MTEB Multilingual ortalamasında **68.32** puanla (GA çıkışında 1. sıra) öne çıkar ve varsayılan **3072** boyuttan **1536** ve **768** (hatta 128–512) boyutlarına MRL önek kesimi destekler. Resmi Google dokümantasyonu kalite/maliyet dengesi için **768, 1536 ve 3072** boyutlarını önerir; 3072'den 768'e inmek **4× depolama ve RAM tasarrufu** sağlarken genel geri getirme görevlerinde kalite kaybı tipik olarak %1–3 bandında kalır.
- **Kritik Uygulama Kuralı (Kesim Sonrası L2 Normalizasyonu):** MRL ile 3072 boyuttan daha düşük bir `output_dimensionality` istendiğinde veya tam vektör sonradan dilimlendiğinde, kesilmiş önek vektörlerinin birim normu bozulur. Kosinüs benzerliği ve iç çarpım (inner product) tutarlılığı için **kesim sonrası L2 normalizasyonu zorunludur**.
- **Diğer Modellerde MRL Desteği:**
  - `nomic-embed-text-v1.5`: 768 → 512, 256, 128, 64 boyutlarda resmi MRL desteği.
  - `mxbai-embed-large-v1`: 1024 boyuttan MRL kesimi + ikili niceleme (binary quantization) desteği.
  - `bge-m3`: 1024 boyutlu yoğun vektör üretir; orijinal M3-Embedding eğitimi (Chen et al., 2024) standart MRL kaybı kullanmadığından `bge-m3` için agresif önek kesimi yerine tam 1024 boyut veya PCA/whitening indirgemesi tercih edilmelidir.

#### Depolama ve RAM Maliyeti Hesabı (`float32`, 4 bayt/boyut, ham BLOB + bellek matrisi)

| Boyut (`d`) | 1 Vektör (`float32`) | 5.000 Fotoğraf (RAM/Disk) | 50.000 Fotoğraf (RAM/Disk) | 250.000 Fotoğraf (RAM/Disk) | `gemini-embedding-001` Kalite–Verimlilik Profili |
| :---: | :---: | :---: | :---: | :---: | :--- |
| **3072** (varsayılan) | 12,0 KB | 60,0 MB | 600,0 MB | 3,00 GB | Maksimum hassasiyet; $N \ll d$ anizotropi riski en yüksek |
| **1536** | 6,0 KB | 30,0 MB | 300,0 MB | 1,50 GB | 2× tasarruf; kalite farkı pratikte ihmal edilebilir |
| **768** | 3,0 KB | 15,0 MB | 150,0 MB | 750,0 MB | **Önerilen varsayılan (4× tasarruf)**; SVD/ABTT 4× hızlı |
| **512** | 2,0 KB | 10,0 MB | 100,0 MB | 500,0 MB | 6× tasarruf; geniş tematik kümelemede çok güçlü |
| **256** | 1,0 KB | 5,0 MB | 50,0 MB | 250,0 MB | 12× tasarruf; ince ayrımlı (fine-grained) temalarda hafif kayıp |

### 3.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` (satır 53–54): `embedding_model: "gemini-embedding-001"`, `embedding_output_dim: null`. Varsayılan `null` olduğu için API tam **3072** boyutlu vektörler döndürüyor.
- `src/cluster_planner.py` (satır 275–276): `embedding_output_dim` tanımlıysa Gemini API çağrısına `output_dimensionality` parametresi doğrudan geçiriliyor ve `normalize_vector` ile L2 normalize edilerek `pack_vector` (`float32` BLOB) formatında SQLite (`data/organizer.db`) içine yazılıyor.
- `src/embeddings.py` (`resolve_effective_embedding_spec`, satır 104–119): Önbellek uyumluluğu için `(provider, model_tag, expected_output_dim)` üçlüsünü takip ediyor; boyut değiştiğinde `src/cluster_planner.py` (satır 1115–1146) boyut uyuşmazlığını yakalayıp ilgili albüm/fotoğraf vektörlerini yeniden hesaplayabiliyor.
- **Mevcut Maliyet:** 50.000 fotoğraflık bir kütüphanede `embedding_output_dim: null` (3072) kullanmak yalnızca SQLite BLOB'larında ~600 MB, `apply_abtt` sırasında kopyalanan `float32` matrisleriyle birlikte ~1.8 GB RAM tüketir ve `randomized_svd` süresini 4× uzatır.

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **Varsayılan `embedding_output_dim: 768` Geçişi:** `config.yaml` içinde `gemini-embedding-001` için varsayılanı `768` yapmak (veya `5000+` fotoğraf tespit edildiğinde `768` önermek) SQLite boyutunu, RAM kullanımını ve ABTT/kümeleme süresini **4× azaltır**, aynı zamanda $N/d$ oranını 4× iyileştirerek ABTT kararlılığını artırır.
2. **İki Aşamalı (Funnel) MRL Arama (İleri Düzey):** Eğer ileride tam 3072 boyut saklanmak istenirse, SQLite'da tam vektör tutulup yalnızca ilk 256–512 boyutla (yeniden L2 normalize edilmiş) hızlı aday kümesi çıkarılıp, ilk 50 aday üzerinde 3072 boyutla yeniden skorlama yapılabilir.
3. **Float16 Depolama Seçeneği:** `pack_vector` / `unpack_vector` içinde `float16` (2 bayt/boyut) opsiyonu eklenerek 768 boyutta vektör başına 1,5 KB'a (50.000 fotoğrafta **75 MB**) inilebilir; kosinüs benzerliğinde `float16` yuvarlama hatası $< 10^{-3}$ düzeyindedir.

---

## 4. Görsel Embedding + Metin Embedding Hibrit Geç Füzyon (Late Fusion)

### 4.1 Literatür ve Teknik Bulgular

Mevcut mimarimiz fotoğrafları önce VLM (Gemini / Gemma) ile Türkçe metin açıklamalarına dönüştürüp ardından yalnızca bu metinlerin embedding'ini çıkarmaktadır (**caption-only bottleneck**). Bu yaklaşım semantik bağlamı (etkinlik, mekan, kişi bağlamı) çok iyi yakalasa da, VLM'nin atladığı **görsel estetik, renk paleti, kompozisyon, dokular ve ince görsel kimlik** bilgisini kaybeder. Doğrudan piksel tabanlı görsel-dil (vision-language) embedding'leri bu boşluğu kapatır:

- **SigLIP 2 (Tschannen et al., Google DeepMind, 2025 — arXiv:2502.14786):** Orijinal SigLIP'in ikili sigmoid kaybını (softmax kontrastif kayıp yerine çift bazlı lojistik kayıp) koruyup üzerine **decoder tabanlı altyazılama (LocCa)**, **öz-damıtma (self-distillation)** ve **maskeli tahmin (masked prediction)** ekleyerek oluşturulan Apache 2.0 lisanslı çok dilli (109 dil, WebLI 10B görsel, Gemma 256k tokenizer) görsel-dil kodlayıcı ailesidir.
  - Boyutlar: `Base` (86M, 768-d), `Large` (303M, 1024-d), `So400m` (400M, 1152-d), `Giant` (1B, 1536-d).
  - **NaFlex varyantı**, yerel en-boy oranını (aspect ratio) bozmadan değişken çözünürlükte (224–512 px) çalışır; ekran görüntüsü, belge ve panoramik fotoğraf ayrımında standart kare kırpmalı CLIP modellerini geride bırakır. LibrePhotos gibi açık kaynak fotoğraf yöneticileri sıfır-atış (zero-shot) etiketleme için SigLIP 2'ye geçmiştir.
- **OpenCLIP (LAION / OpenAI CLIP):** Geniş ekosistem ve Immich gibi araçlarda varsayılan (`ViT-B-32__openai`, 512-d) olarak kendini kanıtlamıştır. Ancak çok dilli (Türkçe) destek ve ince görsel yerelleştirme (fine-grained localization) açısından SigLIP 2'nin gerisinde kalır.
- **Gemini Embedding 2 (Google, 2026 — GA):** Metin, görsel (istek başına 6 görsele kadar PNG/JPEG), video (120 sn), ses ve PDF'leri **tek bir birleşik 100+ dilli uzaya** gömen ilk yerel çok modlu (natively multimodal) Gemini embedding modelidir. Özellikle **interleaved (iç içe) girdi** desteği sayesinde bir fotoğrafın pikselleri (`Part.from_bytes`) ile VLM açıklaması + konum/tarih metni tek API çağrısında birleştirilerek tek bir hibrit vektör (MRL: 768–3072 boyut) üretilebilir.
- **Geç Füzyon (Late Fusion) Stratejileri:** Görsel vektör $v_{\text{img}}$ (ör. SigLIP 2) ile metin vektörü $v_{\text{txt}}$ (ör. `gemini-embedding-001` veya `bge-m3`) farklı uzaylardaysa iki temel geç füzyon yaklaşımı kullanılır:
  1. **Skor Düzeyinde Ağırlıklı Füzyon (Score-Level Late Fusion):** Her modalite kendi uzayında ayrı ayrı ABTT uygulanarak izotropikleştirilir, ardından benzerlik matrisleri birleştirilir:
     $$S_{\text{hybrid}}(i, j) = \alpha \, S_{\text{txt}}^{\text{ABTT}}(i, j) + (1 - \alpha) \, S_{\text{img}}^{\text{ABTT}}(i, j)$$
     Kişisel fotoğraf organizasyonunda olay/konum/kişi bağlamı metinde daha güçlü olduğundan $\alpha \in [0.60, 0.75]$ dengesi, görsel atmosfer (ör. gün batımı, yemek sunumu, kedi/köpek, belge/ekran görüntüsü) ayrımında ise $(1-\alpha) \in [0.25, 0.40]$ katkısı yüksek isabet verir.
  2. **Birleştirilmiş Vektör + Ağırlıklı L2 (Concatenated Late Fusion):** $v_{\text{fused}} = \left[\sqrt{\alpha}\, \hat{v}_{\text{txt}}^{\text{ABTT}} \; ; \; \sqrt{1-\alpha}\, \hat{v}_{\text{img}}^{\text{ABTT}}\right]$. Bu temsil birim normlu olduğundan doğrudan mevcut `AgglomerativeClustering`, `HDBSCAN` ve `compute_csls` akışıyla uyumludur!

### 4.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` (satır 8, 52–57): Fotoğraflar halihazırda `w512-h512-no` küçük resimler (thumbnails) olarak `data/.cache/thumbnails` klasörüne indiriliyor (`browser.thumbnail_size_param`).
- `src/cluster_planner.py`: Kümeleme ve albüm eşleştirme yalnızca VLM'den üretilen `caption + tags + category + location` metinlerinin embedding'i (`photo_vectors`) üzerinden çalışıyor; indirilen thumbnail'lar `contact_sheet` ve ön-filtreler (blur, aspect ratio) dışında vektör uzayına hiç girmiyor.
- `src/clustering.py`: Çok-görünümlü graf (`enable_multiview_graph: true`) zaten metin benzerliğine zamansal (`multiview_moment_boost: 0.08`), coğrafi gezi (`multiview_trip_boost: 0.12`) ve kişi (`multiview_people_boost: 0.10`) sinyallerini geç füzyonla ekliyor; görsel piksel benzerliği bu mimariye doğal bir 4. görünüm (view) olarak oturabilir.

### 4.3 Uygulanabilir Geliştirme Önerileri

1. **Bulut (API) Yolu — `gemini-embedding-2` Interleaved Seçeneği:** `vision.embedding_model` seçeneklerine `gemini-embedding-2` eklenerek, hem thumbnail byte'ı hem de zenginleştirilmiş Türkçe açıklama + coğrafi bağlam tek çağrıda birleşik multimodal vektöre dönüştürülebilir. Bu yaklaşım, ek yerel GPU/PyTorch bağımlılığı gerektirmez.
2. **Yerel / Sıfır-Kota Yolu — Opsiyonel SigLIP 2 (`google/siglip2-base-patch16-256` veya `so400m`):** Yerel GPU/ONNX kullanan kullanıcılar için `data/.cache/thumbnails` üzerinden piksel vektörü çıkaran opsiyonel bir `visual_embedding_provider: "siglip2" | "none"` modülü eklenebilir.
3. **Ayrı ABTT + Ağırlıklı Birleştirme:** Görsel ve metin vektörleri mutlaka kendi uzaylarında ayrı ayrı `apply_abtt` işleminden geçirildikten sonra `[\sqrt{\alpha} v_txt ; \sqrt{1-\alpha} v_img]` biçiminde birleştirilmeli (varsayılan $\alpha = 0.65$) veya `src/clustering.py` içindeki çok-görünümlü benzerlik matrisine `multiview_visual_weight: 0.30` olarak dahil edilmelidir.

---

## 5. Sıfır-Kota Yerel Embedding Karşılaştırması (Türkçe & İngilizce)

### 5.1 Literatür ve Teknik Bulgular

API kotası harcamadan veya tamamen çevrimdışı (offline) çalışan kullanıcılar için iki ana katman vardır: (i) klasik istatistiksel/sözcüksel yöntemler (`TF-IDF`, `BM25`, `SVD-LSA`), (ii) Ollama üzerinden çalıştırılan yerel sinirsel modeller (`bge-m3`, `nomic-embed-text`, `mxbai-embed-large`).

- **Türkçe'nin Eklemeli (Agglutinative) Morfolojisi ve Kelime-Düzeyi TF-IDF Zafiyeti:** Türkçe'de tek bir kök onlarca çekim ve yapım eki alabilir (*plaj, plajda, plajdan, plajdaki, plajlar*; *dağ, dağlar, dağlarda, dağcılık*). Kelime tabanlı `TfidfVectorizer(ngram_range=(1, 2))` kök bulma (stemming) yapmadığında bu kelimelerin tamamını birbirinden tamamen ortogonal ayrı sütunlar olarak görür. Buna karşılık **karakter $n$-gram (`analyzer="char_wb"`, `ngram_range=(3, 5)`)** kullanımı eklemeli dillerde gövde paylaşımını (subword overlap) yakalayarak geri getirme başarımını anlamlı ölçüde yükseltir.
- **BGE-M3 (Chen et al., 2024 — arXiv:2402.03216):** 567M parametre, 1024 boyut, 8.192 token bağlam penceresi, 100+ dil desteği (XLM-RoBERTa tabanlı). Aynı ileri geçişte (forward pass) yoğun (dense), seyrek (learned lexical sparse) ve çoklu-vektör (ColBERT) sinyalleri üretebilir (**Not:** Ollama `/api/embed` şu an yalnızca 1024-d dense vektör döndürür).
  - **MIRACL Çok Dilli Kıyaslaması (nDCG@10, 18 dil ortalaması):** BM25 (XLM-R): **31.9**, BM25 (Lucene Analyzer): **38.5**, `mE5-large`: **65.4**, `M3-Dense`: **67.8**, `M3-All` (hibrit): **70.0–71.5**.
- **Türkçe RAG / Geri Getirme Kıyaslaması (`turkish-rag-retrieval-benchmark`, 25+ model):** Türkçe belgeler üzerinde yapılan ampirik karşılaştırmada Top-1 / Top-5 / Top-10 doğruluk skorları:
  - **`bge-m3`:** Top-1 **0.762** | Top-5 **0.937** | Top-10 **0.984** (açık ara lider)
  - **`multilingual-e5-large`:** Top-1 **0.651** | Top-5 **0.778** | Top-10 **0.873**
  - **`bm25` (BERT tokenizer):** Top-1 **0.540** | Top-5 **0.762** | Top-10 **0.778**
  - **`tfidf` (BERT tokenizer):** Top-1 **0.413** | Top-5 **0.683** | Top-10 **0.746**
  - **`jaccard` (kelime):** Top-1 **0.127** | Top-5 **0.270** | Top-10 **0.365**
- **`nomic-embed-text` (v1.5) ve `mxbai-embed-large` (v1) Karşılaştırması:**
  - **`nomic-embed-text`:** 137M parametre, ~274 MB, 768 boyut (MRL ile 64'e kadar), 8.192 token yerel bağlam (Ollama'da varsayılan `num_ctx: 2048`). İngilizce MTEB ortalaması **62.28–62.39**. CPU'da çok hızlıdır ancak **ağırlıklı olarak İngilizce odaklıdır** ve görev öneki (`search_document:`, `search_query:`, `clustering:`) ister.
  - **`mxbai-embed-large`:** 335M parametre, ~670 MB, 1024 boyut, MRL + binary quantization destekli. İngilizce MTEB ortalaması **64.68** (OpenAI `text-embedding-3-large` ile başa baş). Ancak **512 token sınırı** vardır ve İngilizce odaklı olduğu için Türkçe fotoğraf açıklamalarında `bge-m3`'ün belirgin biçimde gerisinde kalır.
  - **Yeni Nesil Alternatif (`qwen3-embedding:0.6b`):** ~639 MB disk alanıyla 64.33 MTEB Multilingual skoru ve 32K bağlam penceresi sunarak 1 GB altında `bge-m3`'e (1,2 GB) güçlü bir yerel alternatif oluşturmaktadır.

| Model / Yöntem | Parametre / Disk | Boyut | Bağlam | Türkçe Kalitesi | İngilizce Kalitesi | CPU Hızı | Not / Önek Gereksinimi |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`local_tfidf` (mevcut: word 1-2 + SVD)** | 0 MB (sklearn) | ≤256 | Sınırsız | Düşük-Orta | Orta | Anlık | Eklemeli Türkçe'de kök parçalanması zayıf |
| **`local_tfidf` (word + char_wb 3-5 + BM25/LSA)** | 0 MB (sklearn) | ≤256 | Sınırsız | Orta | Orta-Yüksek | Anlık | Sıfır kurulumda Türkçe için en iyi klasik iyileştirme |
| **Ollama `nomic-embed-text` (v1.5)** | 137M / 274 MB | 768 (MRL) | 8192 (2K def.) | Düşük-Orta | Yüksek (62.3) | Çok Hızlı | `clustering:` / `search_document:` öneki gerekir |
| **Ollama `mxbai-embed-large`** | 335M / 670 MB | 1024 (MRL) | 512 | Düşük-Orta | Çok Yüksek (64.7) | Hızlı | İngilizce kısa metin lideri; Türkçe zayıf |
| **Ollama `bge-m3`** | 567M / 1.2 GB | 1024 | 8192 | **Çok Yüksek (0.762 Top-1)** | Çok Yüksek (64.8) | Orta | **Türkçe/karma arşiv için en doğru yerel varsayılan** |
| **Ollama `qwen3-embedding:0.6b`** | 600M / 639 MB | 1024 (MRL) | 32768 | Çok Yüksek | Çok Yüksek | Hızlı-Orta | 1 GB altında yeni nesil çok dilli aday |

### 5.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` (satır 48, 52, 56): `vision.language: "tr"`, `embedding_provider: "gemini"`, `ollama_embedding_model: "bge-m3"`. Yerel Ollama varsayılanı olarak `bge-m3` seçilmiş olması Türkçe odaklı literatürle **tamamen uyumludur**.
- `src/embeddings.py` (`fit_transform_local_tfidf`, satır 156–181): Yalnızca kelime-düzeyi `TfidfVectorizer(ngram_range=(1, 2), max_features=4096, sublinear_tf=True, lowercase=True)` + `TruncatedSVD(n_components=target_dim)` uyguluyor. Türkçe'deki eklemeli çekimleri yakalayacak karakter $n$-gram özelliği yok ve `lowercase=True` Python'un standart `str.lower()` fonksiyonunu kullandığı için Türkçe `İ → i̇` (combining dot) / `I → ı` dönüşümlerinde küçük uyumsuzluklar üretebilir.
- `src/embeddings.py` (`embed_texts_ollama`, satır 122–153): `/api/embed` ucuna ham metni doğrudan gönderiyor; kullanıcı `ollama_embedding_model` olarak `nomic-embed-text` seçerse gerekli `clustering: ` önekini otomatik eklemiyor.

### 5.3 Uygulanabilir Geliştirme Önerileri

1. **`local_tfidf:v2` — Hibrit Kelime + Karakter $n$-gram (`FeatureUnion`) + Türkçe Normalizasyon:** `fit_transform_local_tfidf` içinde `word` (1–2 gram, ağırlık 0.65) ile `char_wb` (3–5 gram, ağırlık 0.35) matrislerini birleştirip `TruncatedSVD` uygulamak ve öncesinde Türkçe-duyarlı küçük harf dönüşümü (`İ → i`, `I → ı`) yapmak, sıfır-kota çevrimdışı modda Türkçe fotoğraf açıklamalarının kümeleme kalitesini belirgin biçimde artırır (önbellek etiketi `local_tfidf:v2` olarak sürüm yükseltilmelidir).
2. **Model-Farkında Ollama Önek Enjeksiyonu:** `embed_texts_ollama` içinde model adı `nomic-embed` ile başlıyorsa metinlere otomatik `clustering: ` öneki eklenmesi, `nomic-embed-text` seçen İngilizce kullanıcılar için ücretsiz doğruluk artışı sağlar.
3. **Eşik Profillerinin Sağlayıcıya Göre Ayrıştırılması:** `local_tfidf` ve `bge-m3` uzaylarının ham kosinüs dağılımı `gemini-embedding-001`'den farklıdır (`gemini` raw cosine 0.85–0.94 bandında yoğunlaşırken `local_tfidf` 0.20–0.65 bandında dağılır). `cluster_planner.py` içindeki `effective_merge_min_sim` (`0.86`) ve `existing_album_min_similarity` (`0.89`) değerlerinin `local_tfidf` veya `ollama` modunda otomatik ölçeklenmesi (veya yalnızca ABTT+CSLS eşiğine güvenmesi) kritik önem taşır.

---

## 6. Tek Albüm Merkezi (Single Centroid) vs. Çoklu Prototip / Alt-Merkez ve $k$-Medoid

### 6.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf arşivlerindeki mevcut albümlerin çoğu tek bir homojen görsel konseptten oluşmaz. Örneğin *"Yaz Tatili 2024"* albümü **plaj/deniz**, **restoran yemekleri**, **tarihi sokaklar** ve **otel/havuz** gibi 3–5 ayrı alt-mod (multi-modal distribution) içerir; *"Aile"* veya *"Kedilerim"* gibi geniş temalı albümler ise hem iç mekan hem dış mekan hem portre çekimlerini barındırır.

- **Tek Merkez Seyrelmesi (Centroid Dilution):** Tüm örneklerin aritmetik ortalamasını alıp L2 normalize etmek ($c_a = \frac{\sum_i v_i}{\|\sum_i v_i\|}$), çok-modlu bir albümde merkezi gerçek fotoğrafların hiç bulunmadığı "boş orta bölgeye" (blurry average) çeker. Bunun iki yıkıcı sonucu vardır:
  1. Yeni bir *"plaj"* fotoğrafı, ortalama merkezle (*plaj + yemek + sokak*) yalnızca orta düzeyde benzerlik gösterir (**false negative / recall kaybı**).
  2. Boş orta bölgeye yakın genel açıklamalı alakasız fotoğraflar bu ortalama merkeze yapışabilir (**hubness / false positive artışı**).
- **SoftTriple Loss ve Çoklu Alt-Merkez (Qian et al., ICCV 2019):** Sınıf başına tek merkez varsayımının yüksek sınıf-içi varyansı (intra-class variance) modelleyemediğini göstererek her sınıf için $K$ adet alt-merkez (sub-center) tanımlamıştır. Bir örneğin sınıfa benzerliği en yakın alt-merkez veya sıcaklık-ağırlıklı softmax (LogSumExp / smooth-max) ile hesaplanır:
  $$S(x, a) = \sum_{k=1}^{K} p_{a,k} \, (x^\top c_{a,k}), \quad p_{a,k} = \frac{\exp(\gamma \, x^\top c_{a,k})}{\sum_{l=1}^{K} \exp(\gamma \, x^\top c_{a,l})}$$
  Qian et al. (2019), yalnızca tek merkez yerine çoklu prototip kullanmanın ince ayrımlı görsel geri getirmede (fine-grained retrieval) CUB-2011'de **+%2.3 R@1** ve Cars196'da **+%1.8 R@1** kazanç sağladığını kanıtlamıştır.
- **$k$-Medoid (PAM / CLARA) vs. $k$-Means Alt-Merkezleri:**
  - **$k$-Means Alt-Merkezleri (Sub-Centroids):** Sürekli uzayda sentetik ortalama vektörler üretir; aykırı (outlier) bir albüm fotoğrafı (ör. albüme yanlışlıkla karışmış bir ekran görüntüsü veya fatura) alt-merkezi kendine doğru kaydırabilir.
  - **$k$-Medoid (Partitioning Around Medoids):** Merkez olarak mutlaka **gerçek veri noktalarını** (medoid/exemplar) seçer (`scikit-learn-extra`, GMASK — arXiv:2405.13795). Aykırı değerlere karşı $k$-means'ten çok daha dirençlidir, keyfi benzerlik metrikleriyle (ABTT kosinüs, CSLS) doğrudan çalışır ve her prototipin insan tarafından yorumlanabilir gerçek bir örnek fotoğraf olması (UI önizleme ve açıklanabilirlik) avantajını sunar.
- **Albüm Başına Optimal Prototip Sayısı ($K_a$):** Literatür ve pratik kümeleme kılavuzlarına göre $K_a$ sabit olmamalı, albümün örnek sayısına ($n_a$) ve içsel dağılımına (intra-album dispersion $\sigma_a = 1 - \bar{s}_{\text{intra}}$) göre uyarlanmalıdır:
  - Dar / homojen albüm ($\bar{s}_{\text{intra}} \ge 0.85$ veya $n_a \le 4$): $K_a = 1$ (tek merkez yeterli).
  - Geniş / çok-modlu tematik albüm ($\bar{s}_{\text{intra}} < 0.85$ ve $n_a \ge 5$): $K_a = \min(K_{\max}, \lceil n_a / 3 \rceil)$ (ör. $K_{\max} = 3$ veya $4$).

### 6.2 Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` (satır 15): `scan.album_sample_count: 5` — her mevcut albümden en fazla 5 örnek fotoğraf çekilip VLM ile betimleniyor.
- `src/cluster_planner.py` (satır 804–912, 1140–1146): Bir mevcut albümün tüm örnek metinlerinin embedding'leri alınıyor ve `centroid = normalize_vector(np.mean(np.stack(vecs), axis=0))` ile **tek bir vektöre** indirgenip `albums.centroid_blob` sütununa kaydediliyor.
- `src/cluster_planner.py` (satır 529–557): İlginç biçimde küme adlandırma (cluster naming) aşamasında medoid + zamansal/mekansal çeşitlilik seçimi zaten yapılıyor; ancak mevcut albüm eşleştirme aşamasında (Stage 1) albümler tek ortalama centroid ile temsil ediliyor.
- `src/clustering.py` (satır 522–538): Küme kohezyon koruması (`enable_cohesion_guard`) da tek ortalama centroid'e olan benzerliği (`min_member_centroid_sim_abtt: 0.18`) ölçüyor.
- **Mevcut Darboğaz:** `album_sample_count: 5` ile alınan 5 örnek, geniş bir tematik albümde (ör. 400 fotoğraflık *"İstanbul Gezileri"* albümü) 5 farklı alt-temaya dağıldığında, bunların tek ortalaması seyrelmiş bir vektör üretiyor ve gerçek eşleşmelerin ABTT+CSLS skorunu düşürüyor.

### 6.3 Uygulanabilir Geliştirme Önerileri

1. **Çoklu Prototip (Sub-Centroid / $k$-Medoid) Albüm Temsili:**
   - Mevcut albümler için örnek sayısını geniş albümlerde (`item_count >= 50`) `album_sample_count: 8–12` düzeyine çıkarıp, albüm örnek vektörleri üzerinde içsel dağılım $\bar{s}_{\text{intra}} < 0.82$ ise $K_a \in \{2, 3\}$ **medoid** (veya alt-küme merkezi) üretin.
   - Bu prototipler SQLite'da ayrı bir `album_prototypes(album_key, proto_idx, vector_blob, sample_media_key)` tablosunda (veya JSON/packed array BLOB olarak) saklanabilir.
2. **Smooth-Max / Max-Prototype + CSLS Birleşimi:**
   - Fotoğraf $p$ ile albüm $a$ arasındaki ham benzerlik, tek centroid yerine albümün $K_a$ prototipi üzerinden $s_{\text{proto}}(p, a) = \max_{k \in \{1..K_a\}} \cos(p, c_{a,k})$ (veya SoftTriple smooth-max, $\gamma=10$) olarak hesaplanabilir.
   - Ardından `compute_csls` yine albüm düzeyindeki $N \times M$ (`fotoğraf × albüm`) matrisi üzerinde çalıştırıldığında, çoklu prototip sayısı fazla olan bir albümün haksız yere avantaj elde etmesi (multi-prototype hubness) CSLS'in $r_P(a)$ terimi tarafından otomatik dengelenir!
3. **Aykırı Örnek Temizliği (Trimmed Centroid / Medoid Guard):** Tek centroid modunda kalınsa bile, bir albümün 5 örneğinden diğer 4'üne ortalama benzerliği $< 0.50$ olan tekil aykırı örneği dışlayarak (trimmed mean) merkez hesaplamak sıfır ek maliyetle merkez kalitesini yükseltir.

---

## Önceliklendirilmiş Yol Haritası Özeti

| Öncelik | Geliştirme | İlgili Dosyalar | Beklenen Etki |
| :---: | :--- | :--- | :--- |
| **P0** | `embedding_output_dim: 768` varsayılanına geçiş (MRL) | `config.yaml`, `src/embeddings.py` | 4× daha az disk/RAM, 4× hızlı ABTT/SVD, ihmal edilebilir kalite kaybı |
| **P0** | `compute_csls` içinde adaptif $k_P = \text{clip}(\lfloor\sqrt{N}\rfloor, 10, 100)$ ve `np.partition` | `src/embeddings.py`, `src/cluster_planner.py` | 5.000–50.000+ fotoğraf ölçeğinde CSLS eşik kaymasını önler, hız artırır |
| **P1** | Çoklu prototip ($k$-medoid, $K_a \in [1,3]$) albüm temsili + max-prototype CSLS | `src/cluster_planner.py`, `src/db_schema.py` | Geniş tematik albümlerde centroid seyrelmesini giderir (+%2–5 recall) |
| **P1** | `local_tfidf:v2` (kelime + `char_wb` 3–5 gram + Türkçe lower) & sağlayıcı-duyarlı eşikler | `src/embeddings.py`, `src/cluster_planner.py` | Sıfır-kota çevrimdışı Türkçe performansı belirgin artar |
| **P2** | `apply_abtt` için açıklanan varyans tabanlı otomatik $D \in \{1,2,3\}$ + telemetri | `src/embeddings.py`, `config.yaml` | VLM şablon yanlılığını adaptif temizler, dar arşivde tema silmez |
| **P2** | Görsel + metin geç füzyon (`gemini-embedding-2` interleaved veya yerel SigLIP 2) | `src/embeddings.py`, `src/clustering.py` | VLM metninin kaçırdığı görsel estetik ve ince ayrımları yakalar |

---

## Kaynaklar ve Referanslar

| # | Başlık / Yazar | Konu Alanı | Bağlantı |
| :-: | :--- | :--- | :--- |
| 1 | Mu & Viswanath (2018) — *All-but-the-Top: Simple and Effective Postprocessing for Word Representations* (ICLR 2018) | ABTT, İzotropi, Top-PC Elenmesi | https://www.alphaxiv.org/abs/1702.01417 |
| 2 | Su et al. (2021) — *Whitening Sentence Representations for Better Semantics and Faster Retrieval* | BERT-Whitening, Boyut İndirgeme | https://arxiv.org/pdf/2103.15316 |
| 3 | Huang et al. (2021) — *WhiteningBERT: An Easy Unsupervised Sentence Embedding Approach* | WhiteningBERT, Katman Birleştirme | https://arxiv.org/html/2104.01767v3 |
| 4 | Rajaee & Pilehvar (2021) — *A Cluster-based Approach for Improving Isotropy in Contextual Embedding Space* (ACL 2021) | Küme-Tabanlı İzotropi, $D$ Etkisi | https://arxiv.org/pdf/2106.01183 |
| 5 | Zhuo et al. (2023) — *WhitenedCSE: Whitening-based Contrastive Learning of Sentence Embeddings* (ACL 2023) | PCA vs. ZCA Whitening | https://aclanthology.org/2023.acl-long.677.pdf |
| 6 | Calibrating WEAT Against Anisotropy (2026) — *ZCA Whitening as a Geometric Pre-Processing Step* | Anizotropi, ZCA Whitening | https://arxiv.org/pdf/2608.06908 |
| 7 | Conneau et al. (2018) — *Word Translation Without Parallel Data* (ICLR 2018) | CSLS, Hubness Azaltımı | https://arxiv.org/pdf/1710.04087 |
| 8 | Zhong et al. (2017) — *Re-ranking Person Re-identification with k-reciprocal Encoding* (CVPR 2017) | $k$-Reciprocal / Mutual $k$-NN | https://arxiv.org/abs/1701.08398 |
| 9 | Obraczka & Rahm (2021) — *KIEZ: Hubness Reduction Benchmark* (Feldbauer & Flexer 2019 değerlendirmesi) | Hubness, Local Scaling, Mutual Proximity | https://dbs.uni-leipzig.de/files/research/publications/2021-10/pdf/KIEZ_KEOD_2021_Obraczka_Rahm.pdf |
| 10 | GICDM (2026) — *Mitigating Hubness for Reliable Distance-Based Generative Model Evaluation* | Örneklem-İçi Hubness Azaltımı | https://arxiv.org/html/2602.16449v3 |
| 11 | Lee et al. (2025) — *Gemini Embedding: Generalizable Embeddings from Gemini* | `gemini-embedding-001`, MRL (Kusupati 2022) | https://arxiv.org/html/2503.07891v1 |
| 12 | Google Developers Blog — *Gemini Embedding now generally available in the Gemini API* | `gemini-embedding-001` MRL (768/1536/3072) | https://developers.googleblog.com/gemini-embedding-available-gemini-api |
| 13 | Google Blog — *Gemini Embedding 2: Our first natively multimodal embedding model* | Çok Modlu Interleaved Embedding | https://blog.google/innovation-and-ai/technology/developers-tools/gemini-embedding-2 |
| 14 | Google Developers Blog — *Building with Gemini Embedding 2* | Multimodal API & Kod Örnekleri | https://developers.googleblog.com/building-with-gemini-embedding-2 |
| 15 | Tschannen et al. (2025) — *SigLIP 2: Multilingual Vision-Language Encoders with Improved Semantic Understanding, Localization, and Dense Features* | SigLIP 2, NaFlex, 109 Dil Görsel-Dil | https://arxiv.org/pdf/2502.14786 |
| 16 | Chen et al. (2024) — *M3-Embedding: Multi-Linguality, Multi-Functionality, Multi-Granularity Text Embeddings* | BGE-M3, MIRACL, BM25 Kıyaslaması | https://arxiv.org/pdf/2402.03216 |
| 17 | Turkish RAG Retrieval Benchmark — *25+ Retrieval Models on Turkish Text* | Türkçe `bge-m3` vs. BM25 / TF-IDF | https://github.com/ahmet-ozel/turkish-rag-retrieval-benchmark |
| 18 | MorphLLM (2026) — *Best Ollama Embedding Models Benchmarked by MTEB, VRAM, and Dimensions* | Ollama `bge-m3`, `nomic`, `mxbai`, `qwen3` | https://www.morphllm.com/ollama-embedding-models |
| 19 | Qian et al. (2019) — *SoftTriple Loss: Deep Metric Learning Without Triplet Sampling* (ICCV 2019) | Çoklu Alt-Merkez (Multi-Prototype) | https://openaccess.thecvf.com/content_ICCV_2019/papers/Qian_SoftTriple_Loss_Deep_Metric_Learning_Without_Triplet_Sampling_ICCV_2019_paper.pdf |
| 20 | GMASK (2024) — *Using $k$-medoids for Distributed Approximate Similarity Search* | $k$-Medoid vs. $k$-Means Prototipler | https://arxiv.org/html/2405.13795v1 |
| 21 | scikit-learn-extra — *Clustering with KMedoids and CLARA* | $k$-Medoid Aykırı Değer Direnci | https://scikit-learn-extra.readthedocs.io/en/stable/modules/cluster.html |
