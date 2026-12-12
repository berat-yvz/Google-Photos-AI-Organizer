# Alan 49: Farksal Gizlilik, Sentetik Veri Üretimi ve Gizlilik Korumalı Kıyaslama

> **Kapsam:** Açık CI kıyaslamaları için sentetik kişisel fotoğraf kütüphanesi üreticileri, toplu kütüphane telemetrisi ve hata raporları için Yerel Farksal Gizlilik (LDP) / $k$-anonimlik mekanizmaları ve anonimleştirilmiş gömme vektörleri (`embedding_blob`, `centroid_blob`) ile üstverilerin yeniden kimliklendirme / tersine çevirme (inversion) riskleri.

---

## 1. Yönetici Özeti

Kişisel fotoğraf arşivlerini düzenleyen yerel yapay zekâ sistemlerinde iki temel mühendislik gerilimi bulunur:
1. **Tekrarlanabilir Açık Kıyaslama (Reproducible Open Benchmarking):** Kümeleme, olay bölümleme ve gürültü eleme algoritmalarının doğruluğunu açık kaynaklı CI (Sürekli Entegrasyon) hatlarında ölçmek için gerçek kullanıcı kütüphaneleri asla kullanılamaz. Bunun yerine çok yıllık zaman damgalarını, gerçekçi GPS hareketlilik yörüngelerini, seri çekim (burst) zincirlerini, gürültü oranlarını ve $L_2$-normalize gömme manifoldlarını taklit eden **sentetik fotoğraf kütüphanesi üreticilerine** ihtiyaç vardır.
2. **Gizlilik Korumalı Telemetri ve Sıfır Vektör Paylaşımı:** Hata raporları veya kıyaslama özetleri paylaşılırken ham GPS koordinatları, kesin albüm sayıları veya şehir histogramları doğrudan dışarı aktarılamaz. Ayrıca de Montjoye ve ark. (2013) tarafından gösterildiği üzere yalnızca **4 uzay-zamansal nokta**, bireylerin **%95'ini** benzersiz biçimde tanımlamaya yeterlidir. Benzer şekilde Song & Raghunathan (2020) ve Morris ve ark. (2023, **Vec2Text**) çalışmaları, yoğun metin ve çok modlu gömme vektörlerinin (`embedding_blob`) ham metni veya görsel içeriği yüksek doğrulukla geri üretebildiğini (32 jetonluk metinlerde **%92 tam eşleşme**) kanıtlamıştır. Dolayısıyla gömme vektörleri "anonimleştirilmiş" veri olarak kabul edilemez ve asla paylaşılmamalıdır.

---

## 2. Literatür ve Teknik Bulgular

### 2.1. Açık CI Kıyaslamaları İçin Sentetik Kişisel Fotoğraf Kütüphanesi Üreticileri

Gerçekçi bir sentetik fotoğraf kütüphanesi oluşturmak, dört ayrı istatistiksel sürecin birleşimini gerektirir:

#### A. Çok Yıllı Zaman Damgaları ve Seri Çekim (Burst) Zincirleri
Kişisel fotoğraf çekimleri sabit oranlı (homojen) bir Poisson süreci izlemez; gündüz/gece döngüleri, hafta sonu yoğunlukları ve ani olay kümelenmeleri (burst) gösterir:
- **Homojen Olmayan Poisson Süreci (IPP):** Arka plan çekim oranını $\mu(t)$ zamanın bir fonksiyonu (sirkadiyen ritim + mevsimsel tatil tepeleri) olarak modeller.
- **Hawkes Süreci (Öz-Uyarımlı Nokta Süreci):** Bir fotoğraf çekildiğinde hemen ardından yeni çekimlerin (seri çekim veya aynı etkinlik içi kareler) gelme olasılığını artırır:
  $$\lambda(t) = \mu(t) + \sum_{t_i < t} \alpha \exp(-\beta (t - t_i))$$
  Burada $\alpha$ uyarım şiddetini, $\beta$ ise sönümleme hızını temsil eder. **Ogata'nın Modifiye İnceltme (Thinning) Algoritması** ile CI testlerinde milisaniye çözünürlüğünde gerçekçi `taken_at_ms` ve `burst_group_id` zincirleri deterministik tohumlarla (seed) üretilebilir.

#### B. Sentetik GPS Hareketlilik Yörüngeleri
Gerçekçi `home_base`, `domestic_trip` ve `international_trip` durumları üretmek için **TimeGeo** (Jiang ve ark., 2016, *PNAS*) ve **r-EPR** (Rank-based Exploration and Preferential Return) çerçeveleri referans alınır:
- Kullanıcıların birincil ev üssü etrafındaki günlük rutinleri (Tercihli Dönüş / Preferential Return) ile yeni şehirlere/ülkelere yapılan seyrek keşif sıçramaları (Exploration) ayrı parametrelerle modellenir.
- Bekleme süreleri (dwell time) ve seyahat mesafeleri güç yasası (power-law) veya log-normal dağılımlardan örneklenerek `distance_from_home_km` ve `mobility_state` alanları gerçekçi biçimde doldurulur.

#### C. Hiperküresel Gömme Manifoldları (von Mises-Fisher Dağılımı)
Modern görsel-dil (CLIP, SigLIP) ve metin gömmeleri $L_2$-normalize edilerek birim hiperküre $\mathbb{S}^{d-1}$ üzerinde yaşar. Yüksek boyutlu uzayda Öklidçi Gauss Karışım Modelleri (GMM) norm yoğunlaşması nedeniyle yetersiz kalır.
- **von Mises-Fisher (vMF) Karışım Modeli (Banerjee ve ark., 2005, *JMLR*):** Birim hiperküre üzerindeki yönelim kümelerini ortalama yön vektörü $\mu_k$ ($\|\mu_k\| = 1$) ve yoğunlaşma parametresi $\kappa_k \ge 0$ ile modeller:
  $$p(x; \mu_k, \kappa_k) = C_d(\kappa_k) \exp(\kappa_k \mu_k^\top x)$$
- **Kıyaslama Tasarımı:** Yüksek $\kappa$ (ör. $\kappa = 50$) sıkı olay/konu kümelerini, düşük $\kappa$ (ör. $\kappa = 5$) ise gürültülü ve sınırları belirsiz temaları simüle eder. Farklı coğrafyalarda aynı anlamsal temaya sahip seyahatleri (ör. Viyana ve Tokyo sokak fotoğrafları) aynı $\mu_k$ çevresinde $\cos > 0.99$ benzerlikle örnekleyerek çok-görünümlü (multi-view) kümeleme algoritmalarının zamansal/mekânsal ayrıştırma gücü stres testine tabi tutulabilir.

---

### 2.2. Toplu Kütüphane Telemetrisi ve Hata Raporları İçin Yerel Farksal Gizlilik (LDP) ve $k$-Anonimlik

Kütüphane istatistikleri, kıyaslama özetleri veya hata raporları kullanıcı cihazından dışarı çıkmadan önce matematiksel gizlilik garantileri uygulanmalıdır.

#### A. Yerel Farksal Gizlilik (LDP) Mekanizmaları
Merkezi farksal gizlilikten farklı olarak LDP, veriyi **istemci cihazında** gürültüler; böylece toplayıcı sunucu ham veriyi asla görmez:
- **RAPPOR (Erlingsson ve ark., 2014, *ACM CCS*):** Kategorik dizgeleri Bloom filtrelerine kodlar ve iki aşamalı rastgeleleştirilmiş yanıt (Kalıcı + Anlık Rastgeleleştirilmiş Yanıt) uygulayarak cihazlar arası korelasyonu ve tekrarlı raporlama sızıntısını önler.
- **Apple Count Mean Sketch / CMS (Apple Differential Privacy Team, 2017):** Sık kullanılan etiketler veya kategoriler (ör. baskın `primary_domain` veya `noise_type` dağılımları) için özet matrisleri üzerinde işaret çevirme ve alt örnekleme uygular.
- **Sürekli Sayaç Telemetrisi (Ding ve ark., 2017, *NeurIPS*):** Albüm sayısı, fotoğraf sayısı veya işlem süresi gibi tekrarlı sayısal sayaçlarda gizlilik bütçesinin ($\epsilon$) zamanla tükenmesini önleyen özelleşmiş LDP mekanizmaları kullanır.

#### B. Uzamsal $k$-Anonimlik ve Geo-Indistinguishability
GPS koordinatları, sınır kutuları (bounding box) ve şehir histogramları yüksek yeniden kimliklendirme riski taşır:
- **$k$-Anonimlik ve Uzamsal Genelleştirme (Sweeney, 2002):** Yarı-tanımlayıcıların (quasi-identifier) en az $k-1$ başka kayıtla ayırt edilemez olması sağlanır. Şehir veya bölge histogramlarında eşik değer $k$ altında kalan seyrek şehirler bastırılır (suppression) veya üst idari birime (`geo_admin1` / `geo_country_code` düzeyine) genelleştirilir.
- **Geo-Indistinguishability (Andrés ve ark., 2013, *ACM CCS*):** Konum verileri için metrik tabanlı farksal gizlilik tanımıdır. Bir kullanıcının gerçek konumuna $(lat, lon)$ **Düzlemsel Laplace (Planar Laplace)** dağılımından çekilen rastgele gürültü eklenerek $r$ yarıçapı içinde $(\epsilon \cdot r)$-gizlilik sağlanır. Hata raporlarında kesin koordinatlar yerine yalnızca kabalaştırılmış sınır kutuları veya ızgara/ülke düzeyi özetler paylaşılmalıdır.

---

### 2.3. Anonimleştirilmiş Gömme (Embedding) ve Üstveri Yeniden Kimliklendirme Riskleri

Gömme vektörlerinin (`embedding_blob`, `centroid_blob`) geri döndürülemez "anonim sayısal özetler" olduğu varsayımı son yıllardaki saldırı literatürüyle tamamen çürütülmüştür:

1. **Song & Raghunathan (2020, *ACM CCS* — *Information Leakage in Embedding Models*):**
   - Gömme vektörlerinin üç sınıf saldırıya açık olduğunu göstermiştir: (1) **Gömme Tersine Çevirme (Inversion)** ile girdi kelimelerinin **%50–%70** oranında ($F_1 \approx 0.5\text{--}0.7$) geri kazanılması, (2) **Hassas Öznitelik Çıkarımı** (yazarlık, demografik özellikler) ve (3) **Üyelik Çıkarımı (Membership Inference)**.
2. **Li, Xu & Song (2023, *ACL Findings* — GEIA):**
   - *Generative Embedding Inversion Attack* ile kara-kutu cümle gömmelerinden bütün cümlelerin bağlamsal olarak yüksek tutarlılıkla geri üretilebildiğini kanıtlamıştır.
3. **Morris ve ark. (2023, *EMNLP* — Vec2Text):**
   - Yinelemeli düzeltme (iterative correction) yaklaşımıyla bir başlangıç tahmini üretip yeniden gömme yaparak hedef vektöre yakınsar. Sonuç: **32 jetonluk metin girdilerinin %92'si karakteri karakterine tam olarak** geri kazanılmıştır; klinik notlardan **kişi tam adları** başarıyla çıkarılmıştır.
4. **Wan ve ark. (2024 — Embed Parrot):**
   - Büyük dil modellerinin gizli durumları ve gömmelerinden girdi metni yeniden oluşturma riskini doğrulamıştır.
5. **Kazemi ve ark. (2024 — *What do we learn from inverting CLIP models?*):**
   - Yalnızca metin değil, CLIP gibi ayırt edici görsel-dil modellerinin gömme uzaylarının da optimizasyon tabanlı tersine çevirme ile görsel kavramları, öznitelikleri ve hassas içerikleri sızdırdığını ortaya koymuştur.
6. **Uzay-Zamansal Üstveri Benzersizliği (de Montjoye ve ark., 2013, *Nature Scientific Reports*):**
   - 1,5 milyon kişilik 15 aylık hareketlilik verisinde saatlik ve baz istasyonu çözünürlüğünde bile yalnızca **4 uzay-zamansal nokta**, bireylerin **%95'ini** benzersiz biçimde tanımlamaktadır. Çözünürlük kabalaştırılsa dahi benzersizlik çok yavaş ($1/10$ kuvvetiyle) düşer.

**Kritik Sonuç:** `vision_analyses.embedding_blob` (görsel özet + etiket gömmeleri) ve `albums.centroid_blob` alanları, doğrudan ham fotoğraf veya `visual_summary` metni kadar hassas kişisel veri (PII) taşıyıcısıdır. Hiçbir hata raporu, kıyaslama çıktısı veya teşhis paketi bu ikili (blob) alanları içermemelidir.

---

## 3. Mevcut Kod Tabanımızla Bağlantı

| Bileşen / Dosya | Mevcut Durum | Alan 49 Bulgularıyla İlişkisi |
| :--- | :--- | :--- |
| `tests/test_phase6_benchmark_and_hygiene.py` (`_build_synthetic_library`) | 30 fotoğraflı, 5 kümeli sabit deterministik bir sentetik kütüphane üretir (Viyana ve Tokyo seyahat çiftleri $\cos > 0.99$, ev içi evcil hayvan, kutlama ve yemek kümeleri). Tüm 4 arketipi ve çok-görünümlü FINCH ayrıştırmasını test eder. | Başlangıç için çok temiz bir çekirdek olsa da ölçeği küçüktür (30 fotoğraf). vMF ($\kappa$ parametreli) hiperküre örneklemesi, Hawkes/IPP çok yıllık zaman damgaları, `burst_group_id` zincirleri ve sentetik gürültü oranları (`is_noise=1`) ile **ölçeklenebilir (1.000–10.000+ fotoğraflı) sentetik kıyaslama üretecine** genişletilebilir. |
| `tests/test_phase6_benchmark_and_hygiene.py` (`test_no_pii_secrets_or_absolute_local_paths_in_tracked_code`) | İzlenen kaynak dosyalarda yerel yolları, API anahtarlarını, e-postaları ve `config.yaml` içindeki özel alanları (`allowlist_existing_albums`, `pet_cluster_names`, `send_person_names_to_llm: false`) denetler. | Mevcut hijyen testi güçlü bir temeldir; ancak `tests/` veya `kaynakca/` altında paylaşılabilecek teşhis/kıyaslama JSON/SQLite örneklerinde `embedding_blob`, `centroid_blob` ve ham `geo_lat`/`geo_lon` sızıntısını engelleyen ek şema/çıktı kontrolleriyle güçlendirilmelidir. |
| `src/db_schema.py` (`photos`, `vision_analyses`, `albums`) | `photos` tablosu `taken_at_ms`, `burst_group_id`, `geo_lat`, `geo_lon`, `geo_city`, `geo_admin1`, `geo_country_code`, `distance_from_home_km`, `mobility_state` alanlarını; `vision_analyses` tablosu `visual_summary`, `embedding_blob` alanlarını; `albums` tablosu `centroid_blob` alanını saklar. | `embedding_blob` ve `centroid_blob` Vec2Text / GEIA / CLIP tersine çevirme saldırılarına doğrudan açıktır. `geo_lat`/`geo_lon` + `taken_at_ms` birleşimi ise de Montjoye (2013) 4-nokta kuralı uyarınca yüksek yeniden kimliklendirme riski taşır. |

---

## 4. Önceliklendirilmiş Mühendislik Önerileri (P0 / P1 / P2)

### P0 — Kritik Gizlilik ve Sızıntı Önleme (Hemen Uygulanmalı)
1. **Gömme Vektörleri İçin Kesin Dışa Aktarım Yasağı:** Herhangi bir hata raporu, önizleme özeti veya kıyaslama JSON dışa aktarımında `vision_analyses.embedding_blob` ve `albums.centroid_blob` alanlarının (ayrıca `visual_summary`, `description`, `file_name` alanlarının) otomatik olarak soyulmasını (strip) zorunlu kılın.
2. **Uzamsal-Zamansal Özetlerde Kabalaştırma ve Eşikleme:** Paylaşılabilir teşhis özetlerinde ham `geo_lat`/`geo_lon` veya GPS sınır kutuları yerine yalnızca ülke/bölge (`geo_country_code`) düzeyini kullanın; şehir histogramlarında en az $k \ge 5$ fotoğraf barındırmayan seyrek şehirleri `"other"` kategorisine birleştirin veya bastırın ($k$-anonimlik).

### P1 — Sentetik Kıyaslama Üretecinin Ölçeklendirilmesi (Orta Vade)
3. **Parametrik Sentetik Kütüphane Üreteci (`tests/synthetic_library_gen.py`):** `_build_synthetic_library()` mantığını bozmadan, deterministik `seed` ile çalışan parametrik bir üreteç ekleyin:
   - **Gömme Manifoldları:** `scipy` kullanarak birim hiperküre üzerinde $\mu_k$ ve ayarlanabilir $\kappa_k$ parametreleriyle vMF örnekleri üretin.
   - **Zaman ve Seri Çekim:** IPP + Hawkes benzeri kümeleme ile çok yıllık `taken_at_ms` ve 2–8 karelik `burst_group_id` zincirleri oluşturun.
   - **Hareketlilik ve Gürültü:** TimeGeo/$r$-EPR esinli `home_base` / `domestic_trip` / `international_trip` yörüngeleri ve yapılandırılabilir `is_noise` oranları (ekran görüntüsü, belge, bulanık kare) ekleyin.

### P2 — İleri Düzey Gizlilik Korumalı Telemetri (Uzun Vade / İsteğe Bağlı)
4. **Opt-in Telemetri İçin İstemci Taraflı LDP:** İleride kullanıcı onaylı toplu kıyaslama veya kalite telemetrisi toplanırsa, albüm sayıları ve arketip dağılımları için RAPPOR / CMS veya Laplace gürültüleme ($\epsilon$-LDP) uygulayın; konum tabanlı toplu metrikler için Planar Laplace (Geo-Indistinguishability) mekanizmasını tercih edin.
5. **CI Hijyen Testlerinin Genişletilmesi:** `test_no_pii_secrets_or_absolute_local_paths_in_tracked_code` testine, repoya eklenebilecek örnek veri dosyalarında (`*.json`, `*.db`, `*.sqlite`) `embedding_blob` veya gerçekçi koordinat-zaman çifti sızıntısı kontrolü ekleyin.

---

## 5. Kaynaklar ve Referanslar

| # | Başlık | Yazarlar / Kurum | Yıl / Yayın | Bağlantı |
| :--- | :--- | :--- | :--- | :--- |
| 1 | *Information Leakage in Embedding Models* | C. Song, A. Raghunathan | 2020 (ACM CCS '20) | https://arxiv.org/abs/2004.00053 |
| 2 | *Text Embeddings Reveal (Almost) As Much As Text* (Vec2Text) | J. X. Morris, V. Kuleshov, V. Shmatikov, A. M. Rush | 2023 (EMNLP '23) | https://arxiv.org/abs/2310.06816 |
| 3 | *Sentence Embedding Leaks More Information than You Expect: Generative Embedding Inversion Attack to Recover the Whole Sentence* (GEIA) | H. Li, M. Xu, Y. Song | 2023 (ACL '23 Findings) | https://arxiv.org/abs/2305.03010 |
| 4 | *What do we learn from inverting CLIP models?* | H. Kazemi, A. Chegini, J. Geiping, S. Feizi, T. Goldstein | 2024 (arXiv) | https://arxiv.org/abs/2403.02580 |
| 5 | *Information Leakage from Embedding in Large Language Models* (Embed Parrot) | Z. Wan, A. Cheng, Y. Wang, L. Wang | 2024 (arXiv) | https://arxiv.org/abs/2405.11916 |
| 6 | *Geo-Indistinguishability: Differential Privacy for Location-Based Systems* | M. E. Andrés, N. E. Bordenabe, K. Chatzikokolakis, C. Palamidessi | 2013 (ACM CCS '13) | https://arxiv.org/abs/1212.1984 |
| 7 | *RAPPOR: Randomized Aggregatable Privacy-Preserving Ordinal Response* | Ú. Erlingsson, V. Pihur, A. Korolova | 2014 (ACM CCS '14) | https://arxiv.org/abs/1407.6981 |
| 8 | *Collecting Telemetry Data Privately* | B. Ding, J. Kulkarni, S. Yekhanin (Microsoft Research) | 2017 (NeurIPS '17) | https://papers.nips.cc/paper/2017/hash/253614bbac999b38b5b60cae531c4969-Abstract.html |
| 9 | *Learning with Privacy at Scale* | Apple Differential Privacy Team | 2017 (Apple ML Journal) | https://machinelearning.apple.com/research/learning-with-privacy-at-scale |
| 10 | *k-Anonymity: A Model for Protecting Privacy* | L. Sweeney | 2002 (IJUFKS) | https://epic.org/wp-content/uploads/privacy/reidentification/Sweeney_Article.pdf |
| 11 | *Unique in the Crowd: The Privacy Bounds of Human Mobility* | Y.-A. de Montjoye, C. A. Hidalgo, M. Verleysen, V. D. Blondel | 2013 (Nature Scientific Reports) | https://www.nature.com/articles/srep01376 |
| 12 | *The TimeGeo modeling framework for urban mobility without travel surveys* | S. Jiang, Y. Yang, S. Gupta, D. Veneziano, S. Athavale, M. C. González | 2016 (PNAS) | https://www.pnas.org/doi/10.1073/pnas.1524261113 |
| 13 | *Clustering on the Unit Hypersphere using von Mises-Fisher Distributions* | A. Banerjee, I. S. Dhillon, J. Ghosh, S. Sra | 2005 (JMLR) | https://jmlr.org/papers/v6/banerjee05a.html |
