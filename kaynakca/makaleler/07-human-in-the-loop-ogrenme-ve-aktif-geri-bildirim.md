# Alan 7: Human-in-the-Loop Öğrenme, Aktif Geri Bildirim ve Kişiselleştirilmiş Albüm İsimlendirme

> **Kapsam:** Bu bilgi bankası belgesi, **Google Photos AI Organizer** projesinin insan-döngüde (*Human-in-the-Loop — HITL*) öğrenme katmanını üç temel eksende akademik literatür ve sistem mühendisliği perspektifiyle inceler:
> 1. **Rocchio İlgililik Geri Bildirimi, Pozitif/Negatif Centroid Kaydırma ve Çevrimiçi Prototip Güncelleme** (`user_feedback` tablosundan genelleme),
> 2. **Aktif Öğrenme ve Belirsizlik Örneklemesi ile Minimum Kullanıcı Eforu** (`unassigned_review` havuzunda 5–10 yüksek bilgi değerli soruyla tüm kümenin çözülmesi),
> 3. **Az Örnekli (*Few-Shot*) Kişiselleştirilmiş Albüm İsimlendirme Stili Öğrenimi** (mevcut albüm başlıkları ve manuel yeniden adlandırmalardan bağlam içi stil çıkarımı).

---

## Sistem Mimarisi Özeti: Kapalı Döngü HITL Akışı

Mevcut mimaride kullanıcı önizleme ekranında (`src/preview_report.py`) yaptığı düzeltmeler SQLite `user_feedback` tablosuna kaydedilmekte, ancak bir sonraki `plan` çalıştırmasında yalnızca **birebir `media_key` eşleşmesi** ile tekrar oynatılmaktadır. Aşağıdaki şema, tekil fotoğraf ezberinden **genelleştirilebilir kapalı döngü HITL öğrenmeye** geçiş mimarisini özetler:

```mermaid
flowchart LR
    A["HTML Önizleme & Düzeltme<br/>(src/preview_report.py)"] -->|"prefer_album / reject_album / exclude / rename"| B[("SQLite user_feedback<br/>(src/db_schema.py)")]
    B -->|"1. Rocchio + Tip-Adapter<br/>Prototip & Centroid Güncelleme"| C["ABTT + CSLS Eşleştirme<br/>(src/cluster_planner.py)"]
    C -->|"Eşik Altı / Düşük Tutarlılık"| D["unassigned_review Havuzu"]
    D -->|"2. Cluster-Margin + Core-Set<br/>5-10 Temsili Sınır Sorgusu"| A
    B -->|"3. Stil Profili + Few-Shot<br/>Yeniden Adlandırma Örnekleri"| E["name_umbrella_clusters()<br/>(Gemini Structured LLM)"]
    E --> A
```

---

## 1. Rocchio İlgililik Geri Bildirimi, Pozitif/Negatif Centroid Kaydırma ve Çevrimiçi Prototip Güncelleme

### (a) Literatür & Teknik Bulgular

Klasik bilgi erişiminden modern yoğun vektör (*dense embedding*) ve görsel-dil (*Vision-Language Model — VLM*) sistemlerine kadar kullanıcı geri bildirimini vektör uzayında genelleştirmenin temel taşı **Rocchio Algoritması**dır (Manning, Raghavan & Schütze, 2008). Kosinüs benzerliği altında ilgili (*relevant*, $D_r$) ve ilgisiz (*non-relevant*, $D_{nr}$) örnekleri birbirinden en iyi ayıran optimal sorgu/prototip vektörü, pozitif ve negatif merkezlerin ağırlıklı farkı ile güncellenir:

$$\vec{\mu}_a^{\text{yeni}} = \operatorname{norm}\!\left(\alpha\,\vec{\mu}_a^{\text{eski}} + \frac{\beta}{|P_a|}\sum_{v \in P_a} v - \frac{\gamma}{|N_a|}\sum_{u \in N_a} u\right)$$

Burada $\vec{\mu}_a^{\text{eski}}$ albüm $a$'nın mevcut L2-normalize edilmiş centroid vektörü, $P_a$ kullanıcının bu albüme taşıdığı/onayladığı pozitif fotoğraf vektörleri (`prefer_album`), $N_a$ ise bu albümden reddettiği negatif fotoğraf vektörleridir (`reject_album`).

Literatürdeki kritik bulgular şunlardır:

- **Pozitif ve Negatif Ağırlık Asimetrisi ($\beta > \gamma$):** Manning vd. (2008), gerçek sistemlerde pozitif geri bildirimin negatif geri bildirimden daha güvenilir ve dar odaklı olduğunu, bu nedenle tipik olarak $\alpha = 1.0$, $\beta \in [0.5, 0.75]$, $\gamma \in [0.15, 0.25]$ oranlarının tercih edildiğini vurgular. Yüksek $\gamma$ değeri, heterojen negatif örneklerin ortalamasını alarak centroid'i istenmeyen yönlere savurabilir (*centroid drift*).
- **Yoğun Vektör ve VLM Uzaylarında Rocchio Genişletmeleri:** Wang & Macdonald (SIGIR 2021), çoklu temsilli yoğun erişim uzaylarında Rocchio güncellemesinin yalnızca tek vektörlü değil, alt-küme (*sub-cluster* / *multi-prototype*) düzeyinde de yüksek kazanç sağladığını göstermiştir. **Khaertdinov vd. (WACV 2026 — *A Little More Like This*)**, Rocchio mekanizmasını modern VLM (CLIP/SigLIP) gömme uzaylarına uyarlayarak iki kritik iyileştirme sunmuştur: (1) negatif geri bildirimde tek bir ortalama çıkarmak yerine **kademeli / benzerlik ağırlıklı negatif itme** kullanmak ve (2) çapraz modalite boşluğunu (*modality gap*) korumak için güncellenen vektörü yeniden birim küreye (*unit hypersphere*) L2-normalize etmek.
- **Eğitimsiz Anahtar-Değer Önbellek Adaptasyonu (*Tip-Adapter*):** Zhang vd. (ECCV 2022), geri yayılım (*backpropagation*) veya yeniden eğitim gerektirmeden az örnekli (*few-shot*) kullanıcı etiketlerini dondurulmuş gömme uzayına entegre etmek için **Tip-Adapter** mimarisini önermiştir. Bu yaklaşımda etiketli kullanıcı örnekleri bir anahtar-değer (*key-value*) belleğinde ($F_{\text{cache}}, L_{\text{cache}}$) tutulur ve yeni bir fotoğraf vektörü $x$ için albüm skoru, mevcut sıfır-atış (*zero-shot*) centroid skoru ile önbellek benzerliğinin artık (*residual*) toplamı olarak hesaplanır:

$$s(x, a) = \underbrace{\operatorname{sim}(x, \vec{\mu}_a)}_{\text{Mevcut ABTT+CSLS / Centroid}} + \lambda \sum_{k \in P_a} \exp\!\big(-\tau (1 - x^\top v_k)\big) - \eta \sum_{j \in N_a} \exp\!\big(-\tau (1 - x^\top u_j)\big)$$

Bu formülasyonun Rocchio'ya göre büyük bir üstünlüğü vardır: bir albüm **çok modlu** (*multi-modal*) ise (örneğin bir "Doğa Yürüyüşü" albümünde hem orman hem de dağ zirvesi kareleri varsa), tek bir ortalama centroid iki tema arasında boşluğa düşebilir; Tip-Adapter tabanlı yerel çekirdek (*local kernel*) ise kullanıcı tarafından taşınan pozitif örneğin yakın komşuluğunu nokta atışı çekerken, reddedilen örneğin yalnızca lokal çevresini iter.
- **Çevrimiçi Metrik Öğrenme (*Online Metric Learning — OASIS*):** Chechik, Sharma, Shalit & Bengio (JMLR 2010), kullanıcı tercihlerinden elde edilen üçlülerden $(x, a^+, a^-)$ — yani "$x$ fotoğrafı $a^+$ albümüne $a^-$ albümünden daha yakındır" kısıtından — **Passive-Aggressive (PA)** büyük marjlı (*large-margin hinge loss*) çevrimiçi güncelleme ile bir çift doğrusal benzerlik matrisi $W$ (veya düşük ranklı $W = I + UV^\top$) öğrenen **OASIS** algoritmasını sunmuştur. Her geri bildirim üçlüsünde kayıp $\ell_W(x, a^+, a^-) = \max(0, 1 - x^\top W \mu_{a^+} + x^\top W \mu_{a^-}) > 0$ ise kapalı formda minimum normlu adım $\tau_t = \min(C, \ell_W / \|V_t\|_F^2)$ atılır. Bu sayede sınırlı sayıda kullanıcı düzeltmesiyle bile (aşırı uyum yapmadan) kullanıcının öznel benzerlik eksenleri (örneğin mekanı mı yoksa kişileri mi önemsediği) öğrenilebilir.

### (b) Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanında kullanıcı geri bildirimi altyapısı veri toplama açısından hazır, ancak **öğrenme/genelleme açısından henüz pasif** durumdadır:

1. **Veri Şeması (`src/db_schema.py`, satır 145–152):** `user_feedback` tablosu `(media_key, feedback_type, target_album_key, target_album_title, created_at)` sütunlarını tutmaktadır. Desteklenen `feedback_type` değerleri `"prefer_album"`, `"reject_album"` ve `"exclude"` şeklindedir.
2. **Otomatik Fark Yakalama (`src/preview_report.py`, satır 228–296):** `save_edited_plan_payload()` fonksiyonu, yeni kaydedilen `PlanDocument` ile diskteki önceki `plan.json` dosyasını (`prev_actions_by_key`) karşılaştırır:
   - Kullanıcı bir fotoğrafı önizlemede çıkarırsa (`skip`), hem `("exclude", None, "")` hem de eski albüme karşı `("reject_album", old_key, old_title)` kaydı üretir.
   - Kullanıcı bir fotoğrafı başka bir albüme taşırsa veya hedef albümü değiştirirse, yeni albüm için `("prefer_album", new_key, new_title)` ve eski albüm için `("reject_album", old_key, old_title)` üretir — yani **doğrudan OASIS/Rocchio için hazır `(x, a+, a-)` üçlüleri zaten SQLite'ta birikmektedir!**
3. **Mevcut Kullanımın Kısıtı (`src/database.py` satır 1819–1846 & `src/cluster_planner.py` satır 1207–1266):** `db.get_user_feedback_maps()` çıktıları olan `preferred_by_media`, `rejected_titles_by_media` ve `excluded_media_keys` yapıları, `src/cluster_planner.py` içinde yalnızca **tam `media_key` eşleşmesi** için kullanılmaktadır:
   - Aynı fotoğraf tekrar planlanırsa hard-override (`similarity_score=1.0`) uygulanır veya `_is_rejected_album()` ile o albüm maskelenir.
   - Ancak aynı gün, aynı mekanda çekilmiş veya görsel/anlamsal vektörü %95 benzer olan **yeni bir fotoğraf** geldiğinde `album_matrix`, `a_abtt_mat` ve `csls_matrix` hiçbir geri bildirim sinyali içermediği için aynı hata tekrarlanmaktadır.

### (c) Uygulanabilir Geliştirme Önerileri

1. **Rocchio + ABTT Uyumlu Centroid Kaydırma Katmanı (`src/cluster_planner.py`):**
   - `a_abtt_mat` ve `csls_matrix` hesaplanmadan hemen önce, `user_feedback` tablosundaki her mevcut albüm $a$ için `photos.embedding_blob` üzerinden pozitif ($P_a$) ve negatif ($N_a$) fotoğraf vektörleri çekilmelidir.
   - **Damping (Sönümleme) Kuralı:** Tek bir kullanıcı hareketinin tüm albüm centroid'ini bozmaması için efektif ağırlıklar örnek sayısına göre doyuma ulaşmalıdır:
     $$\beta_{\text{eff}} = \beta_{\max} \cdot \frac{|P_a|}{|P_a| + k_0}, \quad \gamma_{\text{eff}} = \gamma_{\max} \cdot \frac{|N_a|}{|N_a| + k_0}$$
     Önerilen başlangıç hiperparametreleri: $\alpha = 1.0$, $\beta_{\max} = 0.35$, $\gamma_{\max} = 0.15$, $k_0 = 3$.
   - Güncellenen centroid L2-normalize edilip mevcut ABTT projeksiyonundan geçirildiğinde (`apply_abtt`), `compute_csls()` otomatik olarak kaydırılmış albüm sınırlarını yansıtacaktır.
2. **Tip-Adapter Benzeri Eğitimsiz Yerel Geri Bildirim Önbelleği (*Feedback Affinity Residual*):**
   - Özellikle çok modlu albümler ve negatif reddetmeler (`reject_album`) için tek bir global negatif ortalama yerine, her fotoğraf $x$'in `user_feedback` vektörleriyle kosinüs benzerliğini ölçen bir **lokal artık skor** eklenmelidir:
     $$\Delta s_{\text{fb}}(x, a) = \lambda_+ \max_{v \in P_a} \exp\!\big(-\tau (1 - x^\top v)\big) - \lambda_- \max_{u \in N_a} \exp\!\big(-\tau (1 - x^\top u)\big)$$
   - `max` (veya top-$k$ ortalaması) ve keskin sıcaklık ($\tau \in [12, 20]$) kullanmak, yalnızca reddedilen fotoğrafa gerçekten çok benzeyen ($x^\top u > 0.85$) komşuların o albümden uzaklaştırılmasını sağlar; albümün ilgisiz bölgelerine zarar vermez.
3. **Zaman Aşımı (*Recency Decay*) ve Çelişki Çözümü:**
   - `user_feedback.created_at` sütunu kullanılarak eski geri bildirimlere üstel ağırlık azaltımı ($w_t = \exp(-\Delta t / \tau_{\text{days}})$) uygulanabilir; aynı `(media_key, target_album_title)` için daha yeni bir `prefer_album` geldiğinde eski `reject_album` kaydının otomatik geçersiz kılınması (`database.py` içinde) tutarsız vektör çekişmesini önler.
4. **Düşük Maliyetli Doğrulama Metriği:**
   - `user_feedback` içindeki kayıtların %20'si geçici olarak gizlenerek (*leave-feedback-out validation*), Rocchio + Tip-Adapter aktifken ve kapalıyken **Top-1 Albüm Doğruluğu** ve **MRR (Mean Reciprocal Rank)** ölçülmeli; yalnızca doğrulama skoru iyileştiğinde ağırlıklar etkinleştirilmelidir.

---

## 2. Aktif Öğrenme ve Belirsizlik Örneklemesi ile Minimum Kullanıcı Eforu (`unassigned_review`)

### (a) Literatür & Teknik Bulgular

Kullanıcının yüzlerce eşik altı fotoğrafı tek tek incelemesi (*review fatigue*), kişisel fotoğraf organizasyon araçlarında benimsenmenin önündeki en büyük engeldir. **Aktif Öğrenme (*Active Learning*)**, öğrenme algoritmasının etiketlenecek en bilgilendirici az sayıdaki örneği kendisinin seçerek çok daha az insan girdisiyle yüksek doğruluk elde etmesini hedefler (Settles, 2009).

`unassigned_review` benzeri havuz tabanlı (*pool-based*) ve kümeleme temelli senaryolarda literatürde öne çıkan stratejiler şunlardır:

- **Belirsizlik Örneklemesi (*Uncertainty Sampling* — Settles, 2009):**
  - *En Düşük Güven (Least Confidence):* $x^* = \arg\min_x P(\hat{y}_1 \mid x)$. Yalnızca en iyi adaya bakar, ikinci en iyi adayla rekabeti kaçırır.
  - *Marj Örneklemesi (Margin Sampling):* En olası iki albüm adayı arasındaki olasılık veya benzerlik farkı en küçük olan örneği seçer:
    $$x_{\text{margin}}^* = \arg\min_{x \in \mathcal{U}} \big(P(\hat{y}_1 \mid x) - P(\hat{y}_2 \mid x)\big)$$
    Çok sınıflı karar sınırlarını belirlemede *least confidence* ve *entropy* yöntemlerine kıyasla pratikte en kararlı performansı verir.
  - *Entropi Örneklemesi (Shannon Entropy):* $H(Y \mid x) = -\sum_{a} P(a \mid x)\log P(a \mid x)$. Tüm aday albümlere eşit dağılmış, "hiçbir mevcut albüme net oturmuyor, muhtemelen yeni bir albüm olmalı" sinyali taşıyan örnekleri yakalar.
- **Kalibrasyonun Önemi (*Calibrated Uncertainty Sampling*, 2025):** Son dönem aktif öğrenme çalışmaları (arXiv:2510.03162), ham kosinüs benzerliği veya kalibre edilmemiş softmax olasılıklarının aşırı güvenli (*overconfident*) ya da sıkışık olabildiğini; sıcaklık ölçeklemesi (*temperature scaling*) uygulanmadan yapılan entropi/marj sıralamasının aykırı değerlere (*outliers*) takılabildiğini göstermektedir.
- **Temsiliyet ve Çeşitlilik — Core-Set ve BADGE:**
  - *Core-Set / k-Center Greedy* (Sener & Savarese, ICLR 2018): Toplu (*batch*) aktif öğrenmede yalnızca belirsizliğe bakmak, birbirine çok benzeyen 5–10 kareyi art arda sorma hatasına (*redundant queries*) yol açar. Core-Set yaklaşımı, gömme uzayında etiketli küme ve seçilmiş sorgulara olan maksimum uzaklığı minimize eden (*furthest-first traversal*) bir alt küme seçerek tüm havuzun geometrisini kapsar.
  - *BADGE* (Ash vd., ICLR 2020): Belirsizliği (halüsinasyon gradyan normu) ve çeşitliliği ($k$-means++ başlatma) tek bir hiperparametresiz adımda birleştirir.
- **Kümeleme ile Marj Örneklemesinin Birleşimi — *Cluster-Margin* (Citovsky vd., NeurIPS 2021):**
  - Google Research tarafından geliştirilen **Cluster-Margin**, büyük ölçekli toplu aktif öğrenme için önce havuzu hiyerarşik aglomeratif kümeleme (*HAC*) ile kümelere ayırır, her kümenin ortalama/minimum marj skorunu hesaplar ve **en belirsiz kümelerden yuvarlak-robin (*round-robin*) biçimde en fazla birer temsili örnek** seçer. Sonuç: hem Core-Set hem BADGE'den daha yüksek verimlilik ve sıfır gereksiz tekrarlı soru!
- **Etkileşimli Kümeleme ve Kısıt Yayılımı (*Interactive Clustering* — Yadav & McCallum, 2022):**
  - Etkileşimli korelasyon kümelemesinde (*Interactive Correlation Clustering*), insan kâhinden (*oracle*) alınan tek bir küme-düzeyi karar ("bu iki kare aynı albümde olmalı" — *must-link*, "olmamalı" — *cannot-link*, veya "bu temsilci kare X albümüne ait") graf/küme yapısına yayılarak tek bir kullanıcı tıklamasıyla **tüm alt-kümenin otomatik çözülmesini** sağlar.
- **Yoğunluk Ağırlıklı Belirsizlik (*Information Density* — Settles, 2009):** Aykırı (*outlier*) tekil bir fotoğraf yerine, `unassigned_review` içinde çok sayıda komşusu olan yoğun bir bölgenin merkezindeki (*medoid*) belirsiz fotoğrafı sormak bilgi kazancını katlar:
  $$\phi_{\text{ID}}(x) = \phi_{\text{unc}}(x) \times \left(\frac{1}{|C(x)|}\sum_{x' \in C(x)} \operatorname{sim}(x, x')\right)^\beta$$

### (b) Mevcut Kod Tabanımızla Bağlantı

`src/cluster_planner.py` (satır 1659–1744) incelendiğinde `unassigned_review` havuzuna düşen iki farklı kaynak görülmektedir:

1. **Eşik Altı Mikro Kümeler (satır 1659–1703):** `best_sim < stage3_merge_threshold` koşuluyla mevcut albümlere veya büyük kümelere zorla birleştirilmeyen mikro kümeler. Her biri için `UnassignedClusterSummary` üretilir (`cluster_id`, `suggested_title`, `photo_count`, `best_candidate_album`, `best_similarity`, `archetype`, `media_keys`).
2. **Tutarlılık Korumasından (*Cohesion Guard*) Dönen Kümeler (satır 1705–1744):** `apply_cohesion_guard()` tarafından küme içi ortalama kosinüs benzerliği düşük bulunduğu için bölünen veya reddedilen heterojen kümeler (`best_candidate_album=None`, `best_similarity=cohesion_val`).

Mevcut durumda `src/preview_report.py` (satır 124, 171) bu `unassigned_review` listesini olduğu gibi HTML arayüzüne (`__UNASSIGNED_REVIEW_JSON__`) aktarır. Ancak şu eksiklikler mevcuttur:
- Hangi 5–10 fotoğrafın/kümenin kullanıcıya sorulması halinde **en fazla sayıda belirsiz fotoğrafı tek seferde çözeceği** hesaplanmamaktadır.
- Her `UnassignedClusterSummary` içinde kullanıcıya gösterilecek **en temsili kareler (*medoid*)** veya **karar sınırı kareleri (*boundary photos*)** seçilmemektedir.
- Kullanıcı bir `unassigned_review` sorusunu yanıtladığında (ör. "Bu 3 örnek kareyi `Kapadokya Keşifleri` albümüne ekle" veya "Yeni albüm oluştur"), bu karar tüm kümeye veya yüksek benzerlikli komşulara **otomatik etiket yayılımı (*label propagation*)** ile uygulanmamaktadır.

### (c) Uygulanabilir Geliştirme Önerileri

1. **İki Katmanlı *Cluster-Margin + Medoid* Triyaj Seçicisi (`src/active_triage.py`):**
   - `unassigned_review` havuzu için kullanıcıya yalnızca **5–10 yüksek kaldıraçlı soru kartı** (bütçe $B \in [5, 10]$) üreten bir aktif öğrenme modülü tasarlanmalıdır.
   - Her `unassigned_review` kümesi $C_k$ için **Beklenen Çözüm Etkisi (*Expected Resolution Impact*)** skoru tanımlanmalıdır:
     $$\text{Priority}(C_k) = \log(1 + |C_k|) \cdot \big(1 - \text{Margin}(C_k)\big) \cdot \text{Cohesion}(C_k)$$
     Burada $\text{Margin}(C_k) = s_{(1)}(\mu_{C_k}) - s_{(2)}(\mu_{C_k})$, küme centroid'inin en yakın 1. ve 2. aday albümlere olan kalibre edilmiş CSLS benzerlik farkıdır.
   - **Soru Tipi Ayrımı:**
     - *Yüksek tutarlılık + düşük marj (Eşik Altı Mikro Küme):* Kümenin **medoid** fotoğrafı (küme centroid'ine en yakın kare) + 2 uç (*boundary*) karesi birlikte gösterilerek tek soru sorulur: *"Bu {N} fotoğraflık grup `[Aday Albüm 1]` mi, `[Aday Albüm 2]` mi, yoksa `[Önerilen Yeni Albüm]` mü?"*
     - *Düşük tutarlılık (Cohesion-Rejected Küme):* Küme içi *Core-Set / k-Center Greedy* (veya 2-means) ile seçilen **2 zıt temsilci kare** gösterilerek *"Aynı albümde mi olmalılar, ayrılmalılar mı?"* (pairwise must-link / cannot-link) sorusu sorulur.
2. **Tek Yanıtla Küme Çözümleme ve Etiket Yayılımı (*Label Propagation*):**
   - Kullanıcı önizleme arayüzündeki "Hızlı Triyaj (5–10 Soru)" sihirbazında bir kartı onayladığında:
     - Medoid fotoğraf için `prefer_album` kaydı `user_feedback` tablosuna yazılır.
     - Kümedeki diğer fotoğraflar $x \in C_k$, onaylanan medoid ile yüksek benzerliğe sahipse ($\operatorname{sim}(x, x_{\text{medoid}}) \ge \theta_{\text{prop}}$, örn. $0.78$) otomatik olarak aynı hedef albüme atanır ve `reason` alanına `"Aktif triyaj yayılımı (medoid onayı)"` işlenir.
     - Kalan düşük benzerlikli uç kareler ise güncellenen Rocchio/Tip-Adapter skorlarıyla yeniden değerlendirilir.
3. **Etkileşimli Önizleme UI Entegrasyonu (`src/preview_report.py` & `src/templates/preview.js`):**
   - `PlanDocument` veya `UnassignedClusterSummary` modeline `triage_priority_score: float`, `representative_media_keys: list[str]` (1 medoid + 2 sınır karesi) ve `top_candidates: list[tuple[str, float]]` (en yakın 2–3 albüm ve kalibre olasılıkları) alanları eklenebilir.
   - HTML önizlemede üst banner'da **"Hızlı Triyaj: 7 soruyu yanıtlayarak 64 belirsiz fotoğrafı otomatik yerleştir"** biçiminde bir eylem çubuğu sunulması, kullanıcı bilişsel yükünü dramatik biçimde düşürür.

---

## 3. Az Örnekli (*Few-Shot*) Kişiselleştirilmiş Albüm İsimlendirme Stili Öğrenimi

### (a) Literatür & Teknik Bulgular

Büyük Dil Modelleri (LLM) varsayılan olarak "kolektif ortalama" bir üslupla metin üretir; bu durum kişisel fotoğraf albümlerinde kullanıcının kendi adlandırma alışkanlıklarıyla (ör. kısa tek/iki kelimelik minimalist başlıklar vs. emojili samimi başlıklar, Türkçe/İngilizce karışık kullanım, yer-önce vs. tema-önce dizilimi, büyük/küçük harf kuralı) çelişen yapay başlıklar doğurur.

Son dönem LLM kişiselleştirme literatürü, model ağırlıklarını ince ayar (*fine-tuning*) yapmadan — yani Gemini gibi kapalı API modelleriyle tam uyumlu şekilde — kullanıcı stilini az örnekten (*few-shot*) öğrenmek için güçlü yöntemler ortaya koymuştur:

- **LaMP: Retrieval-Augmented Personalization (Salemi, Mysore, Bendersky & Zamani, ACL 2024):**
  - LaMP (*Language Model Personalization*) kıyaslaması, **kişiselleştirilmiş başlık üretimi** (*Personalized Scholarly/News Title Generation*) dahil 7 farklı kişiselleştirme görevini tanımlar.
  - Yazarlar, kullanıcının geçmiş üretimlerinden hedef görevle en ilişkili $k$ örneği BM25 veya yoğun vektör (*dense retrieval*) ile çekip bağlam içi (*in-context few-shot*) olarak isteme ekleyen **ROP (Retrieval-Augmented Personalization)** yaklaşımının, sıfır-atış (*zero-shot*) üretime göre ortalama **%23,5 göreceli iyileşme** sağladığını göstermiştir.
- **Özetleme + Erişim Birleşimi (*Summary-Augmented Personalization* — Richardson vd., 2023):**
  - Sadece $k$ örnek çekmek (*pure retrieval*), kullanıcının genel stil kurallarını (ör. "hiç emoji kullanmaz, daima 2–3 kelime yazar, şehir adlarını başa koyar") bütünsel olarak yakalamakta zorlanır ve soğuk başlangıçta (*cold-start*) zayıf kalır.
  - Richardson vd. (2023), kullanıcının geçmiş başlıklarından **çevrimdışı (*offline*) bir LLM özeti (Stil Profili)** üretip saklamayı, çalışma zamanında (*runtime*) ise bu kısa stil profilini yalnızca birkaç seçilmiş örnek ile birleştirmeyi önermiştir. Deneyler, bu hibrit yaklaşımın **%75 daha az geçmiş veri** kullanarak saf erişimle eşdeğer veya daha üstün sonuç verdiğini göstermiştir.
- **Düzeltmelerden İnce Ayarsız Öğrenme (*Trial-Error-Explain ICL*, 2025):**
  - *Tuning-Free Personalized Alignment via Trial-Error-Explain In-Context Learning* (arXiv:2502.08972), kullanıcının modelin önerdiği bir çıktıyı manuel olarak nasıl değiştirdiğini (*edit pair*: `model_önerisi → kullanıcı_düzeltmesi`) bağlam içine alıp modelin bu değişiklikten açık stil ilkeleri (*explicit preference rules*) çıkarmasını sağlar. Bu yöntem, tek başına pozitif örnek vermekten çok daha yüksek stil uyumu üretir çünkü **kontrastif (*contrastive*)** sinyal taşır ("model bunu önerdi, kullanıcı şunu tercih etti").
- **Kapalı Kutu LLM'ler İçin Hafif Yeniden Sıralama (*HYDRA*, NeurIPS 2024 & *PRISP*, 2026):**
  - HYDRA (NeurIPS 2024), kara kutu API LLM'lerinden $N$ aday başlık üretip (örn. `top-3` aday), kullanıcının stil profiline göre hafif bir yerel skorlayıcıyla en uygun adayı seçmeyi (*best-of-N reranking*) önerir.
  - PRISP (2026), az örnekli (*few-shot*) ve gizlilik korumalı kişiselleştirmede, kullanıcının ham verilerini dışa aktarmadan yerel olarak çıkarılan yapısal stil özelliklerinin (kelime sayısı dağılımı, noktalama, büyük/küçük harf, dil oranı) yüksek doğruluklu stil uyumu sağladığını ortaya koyar.

### (b) Mevcut Kod Tabanımızla Bağlantı

Mevcut albüm isimlendirme hattı (`src/cluster_planner.py`, satır 131–147, 412–440 ve 1747–1765) incelendiğinde şu yapı görülür:

1. **Mevcut `name_umbrella_clusters()` Çağrısı:**
   - Sabit bir sistem yönergesi (`_NAMING_SYSTEM_INSTRUCTION` / `_NAMING_SYSTEM_INSTRUCTION_EN`) kullanır: tarih yasağı, 2–5 kelime kuralı, `travel_destination` için şehir adı zorunluluğu.
   - `existing_titles` listesini prompt'a gönderir, ancak **yalnızca negatif kısıt olarak**: `"Mevcut Albüm Başlıkları (Bunlarla çakışma): [...]"`.
   - Modelin bu başlıkların **üslubunu taklit etmesi** istenmez; aksine mevcut albümlerin stil özellikleri (emoji kullanımı, uzunluk, büyük/küçük harf, ton, bağlaç seçimi) analiz edilmez.
2. **Kullanıcı Yeniden Adlandırmalarının Kaybı:**
   - Kullanıcı HTML önizlemede `create_and_add` kümesinin adını değiştirdiğinde `src/preview_report.py` (satır 284–287) `("prefer_album", None, yeni_başlık)` ve `("reject_album", None, eski_başlık)` kayıtlarını `user_feedback` tablosuna yazar.
   - Bu çiftler aslında mükemmel birer **Trial-Error-Explain** kontrastif stil örneğidir (`eski_llm_başlığı → kullanıcı_tercihi`), ancak `name_umbrella_clusters()` şu anda `user_feedback` tablosunu hiç okumamaktadır!
3. **Güvenlik Korumaları ile Etkileşim (`src/safety.py`):**
   - `validate_thematic_album_title()` ve `strip_date_tokens()` tarih yasağını ve torba başlık (*catch-all*) yasağını zorunlu kılar. Kişiselleştirilmiş stil öğrenimi bu güvenlik sınırlarını delmemeli; yalnızca güvenlik kuralları içinde kalan stil eksenlerini (ton, uzunluk, emoji, harf düzeni, bağlaç/ayraç, dil karışımı) uyarlamalıdır.

### (c) Uygulanabilir Geliştirme Önerileri

1. **Deterministik + Yerel Stil Profili Çıkarıcı (`extract_user_naming_style()`):**
   - Hiç ekstra LLM çağrısı gerektirmeden, `albums` tablosundaki kullanıcıya ait (`is_shared = 0`, `is_thematic_eligible = 1`, `source = 'existing'`) albüm başlıklarından yerel Python analiziyle yapısal bir **Stil Kartı** çıkarılabilir:
     - **Ortalama kelime sayısı** ve aralık (örn. `1–2 kelime: minimalist` vs. `3–5 kelime: betimleyici`),
     - **Emoji oranı** (başlıkların % kaçı emoji içeriyor, başa mı sona mı konuyor),
     - **Büyük/küçük harf kuralı** (*Title Case*, *Sentence case*, *all lowercase*),
     - **Ayraç ve bağlaç alışkanlığı** (`&`, `ve`, `—`, `/`, `-`),
     - **Dil tercihi / kod-değiştirme** (saf Türkçe, saf İngilizce, veya karma TR/EN),
     - **Ton ve yapı** (ör. yalnızca yer/konu adı `"Kapadokya"` vs. anlatısal `"Kapadokya Vadilerinde Gün Batımı"`).
2. **Kontrastif *Few-Shot* Örnek Seçimi (LaMP + Trial-Error-Explain):**
   - `user_feedback` tablosundan aynı `media_key` ve aynı zaman diliminde oluşmuş `(reject_album: eski_başlık → prefer_album: yeni_başlık)` çiftleri (özellikle `target_album_key IS NULL` olan yeni albüm yeniden adlandırmaları) çekilerek **en fazla 5 kontrastif yeniden adlandırma örneği** oluşturulmalıdır:
     ```json
     {"rejected_ai_title": "Kapadokya Vadi Yürüyüşleri", "user_renamed_to": "Kapadokya 🎈"}
     ```
   - Ayrıca her yeni kümenin `archetype` değerine (`travel_destination`, `social_gathering`, `hobby_project` vb.) en benzer 3–5 mevcut kullanıcı albümü gömme benzerliği (*embedding retrieval* — LaMP ROP) ile seçilip **"Stil Referansı (Kopyalama, Üslubunu Örnek Al)"** bloğu olarak `name_umbrella_clusters()` istemine eklenmelidir.
3. **Özet-Destekli Çevrimdışı Stil Özeti (Richardson vd., 2023):**
   - Kullanıcının mevcut albüm sayısı 15'i aştığında, tüm başlık listesini her seferinde stil analizi için göndermek yerine, SQLite'ta küçük bir `user_style_profile` (veya `metadata` anahtarı) içinde 3–4 maddelik önbelleklenmiş stil özeti tutulabilir; yalnızca yeni albüm veya yeni manuel yeniden adlandırma geldiğinde güncellenir.
4. **Hafif *Best-of-3* Stil Tutarlılığı Seçimi (HYDRA Yaklaşımı):**
   - `ClusterNamingResponse` şemasına her küme için `alternatives: list[str]` (2–3 aday başlık) eklenebilir; yerel bir deterministik skorlayıcı (kelime uzunluğu sapması, emoji uyumu, harf düzeni uyumu, `validate_thematic_album_title()` geçişi) en stil-tutarlı başlığı seçip önizlemede 1. seçenek olarak sunarken diğer 2 adayı tek-tıkla değiştirilebilir hızlı öneri (*quick-pick chip*) olarak gösterebilir.

---

## Uygulama Yol Haritası ve Önceliklendirme

| Faz | Özellik | Etkilenen Dosyalar | Beklenen Etki | Karmaşıklık |
| :--- | :--- | :--- | :--- | :--- |
| **Faz 1** | Rocchio (sönümlemeli) + Tip-Adapter lokal artık skor ile `user_feedback` genellemesi | `src/database.py`, `src/cluster_planner.py`, `src/config.py` | Tekrarlanan yanlış albüm atamalarında hızlı düşüş; sıfır ek LLM maliyeti | Düşük–Orta |
| **Faz 2** | Yerel stil profili + LaMP/Trial-Error-Explain *few-shot* albüm isimlendirme | `src/cluster_planner.py`, `src/models.py`, `src/database.py` | Kullanıcının manuel yeniden adlandırma ihtiyacında belirgin azalma | Düşük |
| **Faz 3** | *Cluster-Margin + Medoid* aktif triyaj seçicisi ve tek-tıkla etiket yayılımı (`unassigned_review`) | `src/active_triage.py` (yeni), `src/cluster_planner.py`, `src/preview_report.py`, `src/templates/preview.js` | 5–10 soruyla onlarca eşik altı fotoğrafın otomatik çözülmesi | Orta |
| **Faz 4** | *Best-of-3* aday başlık çipleri ve *leave-feedback-out* çevrimdışı değerlendirme testi | `src/preview_report.py`, `tests/` | Ölçülebilir kişiselleştirme kalitesi ve regresyon güvencesi | Düşük |

---

## Kaynaklar ve Referanslar

| # | Yazar / Kaynak | Başlık | Yayın / Platform | URL |
| :-: | :--- | :--- | :--- | :--- |
| 1 | Manning, C. D., Raghavan, P., & Schütze, H. (2008) | *Introduction to Information Retrieval — Ch. 9: The Rocchio Algorithm for Relevance Feedback* | Cambridge University Press (Stanford NLP) | https://nlp.stanford.edu/IR-book/html/htmledition/the-rocchio-algorithm-for-relevance-feedback-1.html |
| 2 | Khaertdinov, B. vd. (2025/2026) | *A Little More Like This: Text-to-Image Retrieval with Vision-Language Models Using Relevance Feedback* | WACV 2026 / arXiv:2511.17255 | https://arxiv.org/html/2511.17255 |
| 3 | Zhang, R. vd. (2022) | *Tip-Adapter: Training-free Adaption of CLIP for Few-shot Classification* | ECCV 2022 / arXiv:2207.09519 | https://arxiv.org/html/2207.09519v1 |
| 4 | Chechik, G., Sharma, V., Shalit, U., & Bengio, S. (2010) | *Large Scale Online Learning of Image Similarity Through Ranking (OASIS)* | JMLR, Vol. 11, pp. 1109–1135 | https://www.jmlr.org/papers/volume11/chechik10a/chechik10a.pdf |
| 5 | Wang, X., & Macdonald, C. (2021) | *Pseudo-Relevance Feedback for Multiple Representation Dense Retrieval* | SIGIR / arXiv:2106.11251 | https://arxiv.org/pdf/2106.11251 |
| 6 | Settles, B. (2009) | *Active Learning Literature Survey* | UW–Madison CS Technical Report 1648 | https://burrsettles.com/pub/settles.activelearning.pdf |
| 7 | Sener, O., & Savarese, S. (2018) | *Active Learning for Convolutional Neural Networks: A Core-Set Approach* | ICLR 2018 / arXiv:1708.00489 | https://arxiv.org/html/1708.00489 |
| 8 | Ash, J. T., Zhang, C., Krishnamurthy, A., Langford, J., & Agarwal, A. (2020) | *Deep Batch Active Learning by Diverse, Uncertain Gradient Lower Bounds (BADGE)* | ICLR 2020 / arXiv:1906.03671 | https://arxiv.org/html/1906.03671v2 |
| 9 | Citovsky, G. vd. (2021) | *Batch Active Learning at Scale (Cluster-Margin)* | NeurIPS 2021 / arXiv:2107.14263 | https://ar5iv.labs.arxiv.org/html/2107.14263 |
| 10 | Yadav, N., & McCallum, A. (2022) | *Interactive Correlation Clustering with Existential Cluster Constraints* | NSF PAR / Interactive Clustering | https://par.nsf.gov/servlets/purl/10356090 |
| 11 | Calibrated Uncertainty Sampling Authors (2025) | *Calibrated Uncertainty Sampling for Active Learning* | arXiv:2510.03162 | https://arxiv.org/html/2510.03162v1 |
| 12 | Salemi, A., Mysore, S., Bendersky, M., & Zamani, H. (2024) | *LaMP: When Large Language Models Meet Personalization* | ACL 2024 (Long Papers, 399) | https://aclanthology.org/2024.acl-long.399 |
| 13 | Richardson, C., Zhang, Y. vd. (2023) | *Integrating Summarization and Retrieval for Enhanced Personalization via Large Language Models* | arXiv:2310.20081 | https://arxiv.org/abs/2310.20081 |
| 14 | Trial-Error-Explain ICL Authors (2025) | *Tuning-Free Personalized Alignment via Trial-Error-Explain In-Context Learning* | arXiv:2502.08972 | https://arxiv.org/html/2502.08972v1 |
| 15 | Zhuang, Y. vd. (2024) | *HYDRA: Model Factorization Framework for Black-Box LLM Personalization* | NeurIPS 2024 | https://proceedings.neurips.cc/paper_files/paper/2024/file/b6b4906c1334656e97cc9968ccfca073-Paper-Conference.pdf |
| 16 | PRISP Authors (2026) | *PRISP: Privacy-Safe Few-Shot Personalization via Lightweight Adaptation* | arXiv:2601.06471 | https://ar5iv.labs.arxiv.org/html/2601.06471 |
