# Domain 41: Kavram Kayması (Concept Drift) ve Uzun Dönemli Albüm Evrimi

> **Kapsam:** Yıllar boyunca büyüyen kişisel fotoğraf arşivlerinde "İş", "Hobiler", "Seyahat" gibi yaşayan (ongoing) albümlerin anlamsal kaymasının (concept drift) istatistiksel olarak tespiti, albümün aşırı genişlemesi veya çift modlu (bimodal) hale gelmesi durumunda otomatik bölme (splitting) vs. arşiv dondurma (`is_thematic_eligible=0`) politikaları ve haftalık `plan` çalıştırmaları arasında fotoğrafların iki benzer albüm arasında gidip gelmesini (oscillation) önleyen boylamsal küme kararlılığı (hysteresis & anchor locking) mekanizmaları.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Sürekli Kişisel Koleksiyonlarda Kavram Kayması (Concept Drift) ve Konu Evrimi

Kişisel fotoğraf koleksiyonları durağan (i.i.d.) veri kümeleri değildir; kullanıcının yaşam evreleri, iş değişiklikleri, yeni hobiler veya kamera/stil değişimleri nedeniyle albümlerin gömme (embedding) uzayındaki dağılımı zaman içinde değişir. Gama vd. (2014) tarafından sistematize edilen kavram kayması taksonomisine göre bu değişimler dört ana örüntüde ortaya çıkar:
- **Ani Kayma (Sudden/Abrupt Drift):** Kullanıcının yeni bir şehre taşınması veya iş değiştirmesiyle "İş" albümüne bambaşka ofis/ekip ortamlarının eklenmesi.
- **Kademeli/Artımlı Kayma (Gradual / Incremental Drift):** "Hobiler" albümünün birkaç yıl içinde fotoğrafçılıktan doğa yürüyüşüne veya bisiklete evrilmesi.
- **Tekrarlayan Kavramlar (Recurring Concepts):** Mevsimsel etkinlikler veya yıllık tatiller gibi periyodik olarak geri dönen temalar.

Yüksek boyutlu görsel/çok-kipli gömme akışlarında (ör. 768 veya 1152 boyutlu CLIP/SigLIP vektörleri) klasik tek değişkenli testleri doğrudan her boyuta ayrı ayrı uygulamak hem **boyut laneti (curse of dimensionality)** hem de çoklu hipotez düzeltmesi (Bonferroni) nedeniyle güç kaybına yol açar (Rabanser vd., 2019). Literatürdeki temel yaklaşımlar iki katmanda birleşir:

1. **Tek Boyutlu Skaler İzdüşüm / Hata Akışı Üzerinde Sıralı Dedektörler:**
   - **ADWIN (Adaptive Windowing — Bifet & Gavaldà, 2007):** Değişken uzunlukta bir kayan pencere $W$ tutar ve pencereyi $W_0$ (eski) ile $W_1$ (yeni) alt pencerelerine böler. İki alt pencere ortalaması arasındaki fark Hoeffding sınırından ($\epsilon_{\text{cut}}$) büyükse kayma tespit edilir ve $W_0$ atılır. Albüm bağlamında, yeni eklenen fotoğrafların albüm centroid'ine olan kosinüs uzaklığı veya ABTT+CSLS skoru $x_t$ olarak ADWIN'e beslenebilir; böylece pencere boyutu elle ayarlanmadan ani ve orta hızdaki kaymalar yakalanır.
   - **Page-Hinkley Testi (Sebastião & Gama, 2009; Gama vd., 2013):** CUSUM (Cumulative Sum) tabanlı ardışık bir değişim noktası dedektörüdür. Gözlenen metriğin ($x_t$) o ana kadarki ortalaması $\bar{x}_T$ ile kümülatif sapması $U_T = \sum_{t=1}^T (x_t - \bar{x}_T - \delta)$ izlenir; $PH_T = U_T - \min_{t \le T} U_t > \lambda$ olduğunda alarm verilir. Özellikle yıllara yayılan **yavaş ve kademeli (gradual) konu kaymalarını** tespit etmede gürültüye karşı daha dayanıklıdır.
   - **KSWIN (Kolmogorov-Smirnov Windowing — Raab, Heusinger & Schleif, 2020):** Parametrik olmayan iki örneklemli Kolmogorov-Smirnov testini kayan pencereye uygular. Son $r$ örneklem ile geçmişten rastgele seçilen $w$ referans örneklemin ampirik kümülatif dağılım fonksiyonları (ECDF) karşılaştırılır; $D = \sup_x |F_{\text{ref}}(x) - F_{\text{recent}}(x)| > c(\alpha)\sqrt{\frac{n+m}{nm}}$ koşulunda dağılım dağılımı kayması raporlanır. Dağılım varsayımı (normallik vb.) gerektirmediği için kosinüs benzerliği dağılımlarındaki şekil/varyans bozulmalarını da yakalar.

2. **Doğrudan Yüksek Boyutlu Gömme Uzayında Çekirdek Tabanlı Testler:**
   - **Maximum Mean Discrepancy — MMD (Gretton vd., 2012):** İki olasılık dağılımı $P$ (albümün tarihsel referans penceresi) ve $Q$ (son $N$ fotoğraf) arasındaki farkı bir Reproducing Kernel Hilbert Space (RKHS) içinde ortalama gömme mesafesi olarak ölçer:
     $$\text{MMD}^2(P, Q) = \mathbb{E}_{x,x' \sim P}[k(x,x')] - 2\mathbb{E}_{x \sim P, y \sim Q}[k(x,y)] + \mathbb{E}_{y,y' \sim Q}[k(y,y')]$$
   - **Rabanser vd. (2019) ("Failing Loudly") Bulguları:** Yüksek boyutlu görsel verilerde ham piksel yerine önceden eğitilmiş ağların gömme temsilleri (BBSD / embedding space) üzerinde **MMD permütasyon testi** veya **PCA/SRP sonrası çoklu KS-testi** uygulamak, hem kovaryans kaymasını hem de alt-konu (sub-topic) kaymasını yüksek istatistiksel güçle tespit eder.
   - **Çevrimiçi MMD (Alibi Detect `MMDDriftOnline`):** Sabit bir referans penceresi $X_{\text{ref}}$ ile kayan test penceresi arasında beklenen çalışma süresi (Expected Run-Time, ERT) kalibrasyonlu eşik kullanarak akış halinde gömme kayması tespit eder.

| Yöntem | Girdi Uzayı | Güçlü Yönü | Zayıf Yönü / Albüm Uyumu |
| :--- | :--- | :--- | :--- |
| **ADWIN** | 1B skor akışı (centroid uzaklığı) | Otomatik pencere boyutu, Hoeffding garantisi | Çok modlu/ortogonal yön değişimlerini (aynı yarıçapta açısal kayma) kaçırabilir |
| **Page-Hinkley** | 1B skor akışı | Yavaş/kademeli kaymalarda düşük yanlış pozitif | Parametre ($\delta, \lambda$) duyarlılığı; tek yönlü ortalama kaymasına odaklanır |
| **KSWIN** | 1B skor/projeksiyon akışı | Dağılım varsayımı yok; varyans/çarpıklık değişimini yakalar | Küçük albümlerde ($N < 30$) istatistiksel güç düşer |
| **MMD (RBF/Cosine Kernel)** | Tam $d$-boyutlu gömme vektörleri | Ortogonal/yönsüz alt-konu kaymalarını dahi yakalar | $O(N^2)$ bellek/hesaplama; küçük pencerede permütasyon testi maliyeti |

---

### 1.2 Otomatik Albüm Bölme (Splitting) vs. Arşiv Dondurma (Archival Freezing) Politikaları

Yaşayan bir albüm zamanla büyüdükçe iki farklı patoloji gelişebilir:
1. **Tamamlanmış Olay / Donuk Arşiv (Completed Event / Stale Scope):** Belirli bir döneme ait dar kapsamlı veya artık yeni fotoğraf eklenmeyen albüm (ör. "2023 Yaz Tatili" veya güncelliğini yitirmiş eski bir proje).
2. **Aşırı Genişleme / Çift Modlu Bölünme (Sprawl & Bimodality):** "Hobiler" veya "Doğa" gibi bir albümün içinde zamanla birbirinden kopuk iki ayrı yoğunluk tepesi (ör. "Makro Böcek Fotoğrafları" ve "Dağ Manzaraları") oluşması.

Akan veri kümeleme (data stream clustering) ve artımlı kümeleme literatürü bu iki durumu farklı mekanizmalarla yönetir:

- **Unimodallık Testi ile Otomatik Bölme — Dip-means (Kalogeratos & Likas, 2012):** X-means (Pelleg & Moore, 2000) BIC kriterine, G-means (Hamerly & Elkan, 2003) ise Gaussianlık (Anderson-Darling) varsayımına dayanırken; **Dip-means** çok daha esnek bir ilke benimser: *geçerli bir küme tek modlu (unimodal) olmalıdır.* Küme içindeki her üye bir "gözlemci" (viewer) kabul edilir ve diğer üyelere olan uzaklık dağılımına **Hartigan's Dip Testi** uygulanır. Birden fazla gözlemcide tek modluluk sıfır hipotezi ($p < \alpha$) reddedilirse küme ikiye bölünür (2-means split). Bu yöntem küresel olmayan veya hafif eliptik gömme kümelerinde G-means'e kıyasla aşırı bölmeyi (over-splitting) önler.
- **Yarıçap/Çap Eşiği ve CF-Tree Bölünmesi — BIRCH (Zhang, Ramakrishnan & Livny, 1996):** Her küme bir Clustering Feature ($CF = (N, \vec{LS}, SS)$) özeti olarak tutulur. Küme çapı $D$ veya yarıçapı $R$ belirlenen eşik $T$'yi aştığında düğüm otomatik olarak bölünür.
- **Zamanla Sönümleme (Decay) ve Arşivsel Dondurma — CluStream & DenStream (Aggarwal vd., 2003; Cao vd., 2006):**
  - **CluStream:** Çevrimiçi mikro-kümeleri ve çevrimdışı makro-kümeleri ayırır; geçmiş durumları **piramidal zaman çerçeveleri (pyramidal time frames)** ile arşivleyerek eski dönemlerin anlık görüntüsünü dondurur.
  - **DenStream:** Her mikro-kümeye üstel bir zaman sönümleme fonksiyonu $w(t) = 2^{-\lambda (t - t_0)}$ uygular. Uzun süre yeni nokta almayan kümelerin ağırlığı eşik altına düşer ve aktif kümeden çıkarılarak **arşiv/sönümlenmiş** duruma alınır; yeni gelen ve mevcut kümelere uymayan noktalar ise doğrudan gürültü sayılmak yerine önce bir **aykırı değer tamponuna (outlier buffer)** alınır, yeterli yoğunluğa ulaşınca yeni bir çekirdek kümeye terfi eder.

**Bölme vs. Dondurma Karar Matrisi:**
Literatürdeki bulgular, bir albümde kayma veya genişleme saptandığında tek tip bir eylem yerine yapısal teşhise dayalı ikili politika uygulanmasını önerir:
- **Ne Zaman Dondurmalı (`is_thematic_eligible=0`)?** Albümün son eklenme zamanı üzerinden uzun süre geçmişse (temporal inactivity / decay), iç tutarlılığı yüksek/tek modluysa (yüksek silhouette/unimodallık) ancak artık aktif bir yaşam akışına karşılık gelmiyorsa albüm **arşivlenir/dondurulur** (yeni fotoğrafların eski olaya sızması engellenir).
- **Ne Zaman Bölmeli (Split Proposal)?** Albüm aktif olarak yeni fotoğraf almaya devam ediyor, ancak **Hartigan Dip Testi** çok modluluk ($p < 0.05$) gösteriyor, küme içi varyans/ortalama centroid uzaklığı eşiği aşıyor ve oluşan iki alt kümenin her biri minimum üye sayısını (ör. $\ge 10$–$15$ fotoğraf) sağlıyorsa albüm bölme adayı olarak işaretlenir.

---

### 1.3 Boylamsal Küme Kararlılığı ve Salınım Önleyici Histerezis (Anti-Oscillation Hysteresis)

Haftalık veya artımlı `plan` çalıştırmalarında, iki benzer albümün (ör. "Kedi" ve "Evcil Hayvanlar" veya "Doğa" ve "Seyahat") sınır bölgesinde kalan fotoğraflar, yeni gelen fotoğrafların albüm centroid'lerini milimetrik kaydırması nedeniyle bir hafta A albümüne, sonraki hafta B albümüne atanabilir (**membership oscillation / boundary jitter**).

Bu sorunu çözmek için literatürde iki tamamlayıcı mekanizma kullanılır:

1. **Evrimsel Kümelemede Zamansal Pürüzsüzlük (Temporal Smoothness — Chakrabarti, Kumar & Tomkins, 2006; Chi vd., 2007):**
   Evrimsel kümeleme, her $t$ adımındaki maliyet fonksiyonunu anlık uyum (Snapshot Quality) ve geçmişe sadakat (Temporal Smoothness) toplamı olarak formüle eder:
   $$\text{Cost}_t = (1 - \alpha)\,\text{Quality}(C_t, \mathcal{D}_t) + \alpha\,\text{History}(C_t, C_{t-1})$$
   Chi vd. (2007) tarafından spektral kümelemeye uyarlanan bu yaklaşım (Preserving Cluster Membership — PCM ve Preserving Cluster Quality — PCQ), küçük veri dalgalanmalarının tüm küme sınırlarını yeniden çizmesini engelleyerek **kararlılık–esneklik ikilemini (stability-plasticity dilemma)** dengeler.

2. **Histerezis Eşiği (Schmitt Trigger / Hysteresis Margin) ve Çıpa Kilitleme (Anchor Locking):**
   - **Histerezis Marjı ($\Delta_{\text{hyst}}$):** Bir fotoğraf $t-1$ anında $A$ albümüne atanmış (veya önerilmiş) ise, $t$ anında rakip $B$ albümüne geçebilmesi için yalnızca $\text{sim}(x, B) > \text{sim}(x, A)$ olması yetmez; belirli bir histerezis marjını aşması gerekir:
     $$\text{sim}(x, B) - \text{sim}(x, A) > \Delta_{\text{hyst}} \quad (\text{ör. } \Delta_{\text{hyst}} \in [0.03, 0.06] \text{ kosinüs / CSLS farkı})$$
     Bu ölü bant (dead-band), sınır noktasındaki gürültü kaynaklı gidip gelmeleri tamamen bastırır.
   - **Çıpa Kilitleme (Anchor / Exemplar Locking):** Bir albümün kimliğini tanımlayan erken/yüksek güvenli çekirdek fotoğraflar (ör. başlangıç dönemindeki en yüksek merkeziliğe sahip $K$ temsilci veya kullanıcının manuel onayladığı örnekler) "çıpa" olarak işaretlenir. Çıpa vektörleri albüm centroid güncellemesinde daha yüksek ağırlık taşır veya sabit bir alt-taban (anchor regularization) oluşturur:
     $$\vec{\mu}_t = (1 - \beta)\,\vec{\mu}_{\text{all}, t} + \beta\,\vec{\mu}_{\text{anchor}}$$
     Böylece tek bir haftalık yeni yükleme, albümün yıllar içinde oluşmuş anlamsal eksenini aniden başka bir kavrama sürükleyemez (catastrophic concept drift engellenir).

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızda bu üç alt konuya doğrudan temas eden üç temel bileşen bulunmaktadır:

1. **Uygunluk ve Arşiv Dondurma Altyapısı (`src/database.py` & `src/safety.py`):**
   - `Database.recompute_album_eligibility()` (`src/database.py`) ve `is_existing_album_eligible()` (`src/safety.py`), `albums.is_thematic_eligible` sütununu yönetmektedir.
   - Şu anda `exclude_narrow_event_albums`, `narrow_event_max_span_days=4.0`, `narrow_event_min_age_days=30.0`, `narrow_event_min_items=10` kurallarıyla **yalnızca dar zaman aralıklı eski olay albümleri** dondurulabilmektedir. Zamansal olarak uzun süre yeni fotoğraf almamış (stale) veya anlamsal olarak bölünmüş geniş albümler için henüz dinamik bir dondurma/bölme sinyali yoktur.

2. **Albüm Denetimi ve Çakışma Analizi (`src/album_auditor.py`):**
   - `audit_existing_albums()` fonksiyonu, albümleri `living_albums`, `frozen_albums`, `noise_albums` ve `shared_albums` olarak sınıflandırmakta ve albüm centroid'leri üzerinde ABTT (ortalama merkezleme + üst temel bileşenlerin çıkarılması) uygulayarak örtüşen veya aşırı genişlemiş (sprawling) albümleri tespit etmektedir.
   - Ancak şu an albüm içi dağılımın **tek modlu mu yoksa çift/çok modlu mu (bimodal)** olduğunu ölçen bir istatistik (ör. Dip testi veya alt-küme silüet skoru) ve zaman penceresine dayalı bir **kavram kayması (drift)** metriği hesaplanmamaktadır.

3. **Planlama ve Albüm Eşleştirme (`src/cluster_planner.py`):**
   - `cluster_planner.py` içinde `album_centroids` tüm mevcut üyelerin basit ortalaması (`np.mean`) olarak hesaplanıp `db.update_album_centroid()` ile kaydedilmektedir. Bu yapı, yıllar içinde gelen yeni fotoğrafların ağırlığıyla centroid'in sessizce kaymasına (untracked drift) açıktır.
   - Eşleştirme aşamasında (Stage 2/3) `csls_auto_match_threshold`, `csls_vision_confirm_threshold`, `effective_merge_min_sim`, `effective_existing_min_sim` ve `csls_borderline_threshold` kullanılmakta; ancak bir önceki `plan` çalıştırmasındaki atamaları veya onaylanmamış önerileri dikkate alan bir **histerezis marjı ($\Delta_{\text{hyst}}$)** bulunmamaktadır.

---

## 3. Önceliklendirilmiş Öneriler (P0 / P1 / P2)

### P0 (Kritik / Hemen Uygulanabilir — Düşük Maliyet, Yüksek Kararlılık)
1. **Planlar Arası Histerezis Marjı ($\Delta_{\text{hyst}}$):**
   - `cluster_planner.py` içinde, daha önceki `plan` çalıştırmasında `A` albümüne önerilmiş (veya `rejected_titles_by_media` dışında kalıp bekleyen) bir fotoğraf için, rakip `B` albümünün puanı `score(B) > score(A) + delta_hyst` (ör. CSLS farkında `0.04` veya ham kosinüste `0.025`) olmadığı sürece önceki atamanın korunması. Bu sayede haftalık `plan` çıktılarında sınır fotoğraflarının titremesi (oscillation) sıfırlanır.
2. **Çıpa Ağırlıklı Centroid Regularizasyonu (Anchor-Locked Centroid):**
   - `update_album_centroid` veya planlama öncesi centroid hesabında, albümün tüm fotoğraflarının düz ortalaması yerine **zamansal sönümleme + çekirdek çıpa karışımı** veya en azından albümün "tarihsel ilk/çekirdek" centroid'i ile "güncel" centroid'i arasındaki kosinüs sapmasının (`centroid_drift_sim`) loglanması.

### P1 (Orta Vadeli — Denetim ve Drift Tespiti)
3. **`album_auditor.py` İçine Kavram Kayması (Page-Hinkley / KSWIN / MMD) Modülü:**
   - Her `living` albüm için fotoğraflar `taken_ts_ms` (çekim zamanı) sırasına dizilerek ilk %50 (veya ilk yıl) referans penceresi ile son %25 (veya son 6 ay) penceresi arasında:
     - Gömme vektörleri üzerinde **RBF/Kosinüs çekirdekli MMD** skoru (veya permütasyon p-değeri),
     - Centroid uzaklık serisi üzerinde **KSWIN / Page-Hinkley** değişim noktası skoru hesaplanıp `audit` raporunda "Anlamı Kayan Albümler" uyarısı üretilmesi.
4. **Dip-means / Bimodalite Tespiti ile Bölme vs. Dondurma Önerisi:**
   - `audit_existing_albums()` içinde üye sayısı yüksek (ör. $\ge 30$) albümlerde küme içi kosinüs uzaklıkları üzerinden **Hartigan's Dip Testi** (veya 2-means vs. 1-means BIC / silüet kazancı) hesaplanması:
     - Yüksek bimodalite + aktif büyüme $\rightarrow$ **"Alt albümlere böl (Split)"** önerisi.
     - Tek modlu + uzun süreli hareketsizlik (ör. son fotoğraf $> 365$ gün önce) $\rightarrow$ **`is_thematic_eligible=0` ile arşiv dondurma (Archive/Freeze)** önerisi.

### P2 (İleri Seviye — Otonom Yaşam Döngüsü)
5. **Evrimsel Kümeleme Maliyeti ve Çıpa (Exemplar) Veritabanı Desteği:**
   - SQLite şemasına albüm başına son $k$ dönem centroid anlık görüntüsü (`album_centroid_history`) ve kullanıcının onayladığı çıpa `media_key` listesi eklenerek, hem uzun dönemli evrim grafiğinin izlenmesi hem de `plan` aşamasında zamansal pürüzsüzlük ($\alpha$) parametresinin yapılandırılabilir hale getirilmesi.
6. **Aykırı Değer Tamponu (DenStream Benzeri Outlier Buffer):**
   - Hiçbir mevcut albüme girmeyen ancak zamanla kendi içinde yoğunlaşan fotoğrafların haftalık bazda erken parçalanmasını önlemek için geçici "aday mikro-küme" havuzunda olgunlaştırılması.

---

## 4. Kaynaklar ve Referanslar

| Yazar(lar) & Yıl | Başlık | Ana Konu / Algoritma | Bağlantı (URL) |
| :--- | :--- | :--- | :--- |
| Gama, Žliobaitė, Bifet, Pechenizkiy & Bouchachia (2014) | *A Survey on Concept Drift Adaptation* | Kavram kayması taksonomisi ve adaptasyon yöntemleri | https://doi.org/10.1145/2523813 |
| Bifet & Gavaldà (2007) | *Learning from Time-Changing Data with Adaptive Windowing* | ADWIN algoritması, Hoeffding sınırı | https://doi.org/10.1137/1.9781611972771.42 |
| Sebastião & Gama (2009) | *A Study on Change Detection Methods* | Page-Hinkley testi ve değişim tespiti karşılaştırması | https://doi.org/10.1007/978-3-642-04682-5_2 |
| Gama, Sebastião & Rodrigues (2013) | *On evaluating stream learning algorithms* | Prequential değerlendirme ve Page-Hinkley temeli | https://doi.org/10.1007/s10994-012-5320-9 |
| Raab, Heusinger & Schleif (2020) | *Reactive Soft Prototype Computing for Concept Drift Streams* | KSWIN (Kolmogorov-Smirnov Windowing) | https://arxiv.org/abs/2007.05432 |
| Gretton, Borgwardt, Rasch, Schölkopf & Smola (2012) | *A Kernel Two-Sample Test* | Maximum Mean Discrepancy (MMD) | https://www.jmlr.org/papers/v13/gretton12a.html |
| Rabanser, Günnemann & Lipton (2019) | *Failing Loudly: An Empirical Study of Methods for Detecting Dataset Shift* | Yüksek boyutlu gömme/BBSD uzayında MMD & KS-test | https://arxiv.org/abs/1810.11953 |
| River (online-ml) | *river.drift API Documentation (ADWIN, PageHinkley, KSWIN)* | Python akış içi drift dedektörleri referansı | https://riverml.xyz/latest/api/drift/ |
| SeldonIO | *Alibi Detect (MMDDriftOnline & LearnedKernelDrift)* | Çevrimiçi MMD gömme kayması tespiti | https://github.com/SeldonIO/alibi-detect |
| Pelleg & Moore (2000) | *X-means: Extending K-means with Efficient Estimation of the Number of Clusters* | BIC tabanlı otomatik küme bölme | https://api.semanticscholar.org/CorpusID:11243672 |
| Hamerly & Elkan (2003) | *Learning the k in k-means* | G-means (Gaussianlık testi ile bölme) | https://papers.nips.cc/paper/2003/hash/1141938ab2c7b504142d99dcd7504a79-Abstract.html |
| Zhang, Ramakrishnan & Livny (1996) | *BIRCH: An Efficient Data Clustering Method for Very Large Databases* | CF-Tree ve çap eşiği $T$ ile bölünme | https://doi.org/10.1145/233269.233324 |
| Aggarwal, Han, Wang & Yu (2003) | *A Framework for Clustering Evolving Data Streams* | CluStream, piramidal zaman çerçevesi ile arşivleme | https://api.semanticscholar.org/CorpusID:2354576 |
| Cao, Ester, Qian & Zhou (2006) | *Density-Based Clustering over an Evolving Data Stream with Noise* | DenStream, sönümleme ($\lambda$) ve outlier buffer | https://doi.org/10.1137/1.9781611972764.29 |
| Chi, Song, Zhou, Hino & Tseng (2007) | *Evolutionary Spectral Clustering by Incorporating Temporal Smoothness* | Zamansal pürüzsüzlük ve küme üyeliği kararlılığı | https://doi.org/10.1145/1281192.1281213 |
