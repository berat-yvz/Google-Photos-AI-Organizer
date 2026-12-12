# Domain 58: Olay Sınırı Belirsizliği, Transit Bastırma ve Çok Günlü Gezi Birleştirme (Event-Boundary Uncertainty & Multi-City Trip Stitching)

## Yönetici Özeti

Kişisel fotoğraf arşivlerinin otomatik olarak "anlamlı olaylara" (micro-moments) ve "seyahat bölümlerine" (trip episodes) ayrılması, klasik GPS yörünge madenciliği (trajectory data mining) ile zamansal fotoğraf kümeleme (temporal photo clustering) literatürünün kesişiminde yer alır. Ancak fotoğraf akışları, 1 Hz örnekleme hızına sahip sürekli GPS izlerinden farklı olarak **seyrek (sparse) ve olay-güdümlüdür** (kullanıcı yalnızca ilginç anlarda deklanşöre basar). Bu seyreklik üç kritik sınır hatasına yol açar:

1. **Sahte Gezi / Transit Durakları (Spurious Layover Episodes):** 3 saatlik bir havalimanı aktarması (layover) veya otoyol dinlenme tesisinde çekilen birkaç fotoğraf, mevcut mesafe/ülke tabanlı sınıflandırıcılar tarafından bağımsız bir "uluslararası gezi" veya şehir albümü gibi ele alınabilir.
2. **Çok Şehirli Gezi Parçalanması (Multi-City Road-Trip / Cruise Fragmentation):** `home_base` dışına çıkılıp geri dönülmeden önce birden fazla şehri veya ülkeyi kapsayan bir karayolu turu (road-trip) ya da gemi seyahati (cruise), katı `max_city_jump_km` veya ülke değişimi kuralları nedeniyle parçalanabilir.
3. **Sert Zamansal Sınırlar ve Gece Yarısı Bölünmeleri (Hard Midnight Splits & Boundary Uncertainty):** Yılbaşı gecesi (New Year's Eve), gece kulübü/konser etkinlikleri veya çok günlü konferanslar, takvim günü (00:00) veya sabit zaman boşluğu eşikleri yüzünden yapay olarak bölünebilir.

Bu araştırma raporu, her üç alt problem için akademik literatürdeki temel algoritmaları (Stay-Point Detection, CB-SMoT, HMM/Viterbi Smoothing, Trackintel Tour Modeli, PhotoTOC, Bayesian Online Changepoint Detection ve 4:00 AM Operasyonel Gün Sınırı) sentezler ve doğrudan `src/event_segmenter.py` ile `src/geo_intelligence.py` modüllerimiz için uygulanabilir **P0 / P1 / P2** iyileştirme yol haritasını sunar.

---

## 1. Literatür & Teknik Bulgular

### 1.1 Havalimanı Aktarması ve Transit Duraklarının Bastırılması (Airport Layover / Transit Suppression)

İnsan mobilitesi literatüründe ham konum dizileri iki temel anlamsal duruma ayrılır: **Stay (Kalma / Durak)** ve **Move / Transit (Hareket / Geçiş)**.

- **Klasik Stay-Point Tespiti (Hariharan & Toyama, 2004; Zheng et al., 2009):**
  - *Project Lachesis* (Hariharan & Toyama, 2004) ve Zheng et al. (2009), bir konum kümesinin anlamlı bir "stay point" sayılabilmesi için hem **mekânsal yarıçap ($\theta_d$, örn. 200 m)** hem de **minimum kalış süresi / dwell time ($\theta_t$, örn. 20–30 dk)** koşullarını aynı anda sağlaması gerektiğini ortaya koymuştur.
  - Ancak fotoğraf koleksiyonlarında bir havalimanı aktarmasında 2–4 saat geçiren kullanıcı, $\theta_t = 30$ dk eşiğini aşsa bile bu duraklama bir **varış noktası (destination activity)** değil, **zorunlu bir transfer sürtünmesi (transfer friction / non-activity stay)** niteliğindedir.
- **Hız ve Yoğunluk Tabanlı Durak/Hareket Ayrımı — CB-SMoT (Palma et al., 2008):**
  - *CB-SMoT* (Clustering-Based Stops and Moves of Trajectories), yalnızca koordinat mesafesine değil, ardışık noktalar arasındaki **anlık/ortalama hıza ($v = \Delta d / \Delta t$)** ve zamansal sürekliliğe bakar. Bir otoyol molası veya kısa süreli aktarma, öncesi ve sonrasında yüksek hızlı (>60–80 km/h karayolu veya >300 km/h havayolu) yer değiştirmelerle çevriliyse ve durak süresi toplam seyahat yayılımına oranla kısa kalıyorsa "transit stop" olarak sınıflandırılır.
- **Aktivite vs. Transit Durakları (Martin et al., 2023 — Trackintel; Pappalardo et al., 2022 — scikit-mobility):**
  - *Trackintel* hiyerarşisinde `staypoints`, **activity staypoints** (gerçek varış noktaları) ve **non-activity staypoints** (aktarma, bekleme, trafik) olarak ikiye ayrılır. Bir durağın `activity` sayılabilmesi için yalnızca kalış süresi değil, **geceleme / çok saatlik odaklanma**, **POI/havalimanı bağlamı** veya **fotoğraf üretim yoğunluğu** gibi sinyaller kullanılır.
  - *scikit-mobility* (`skmob.preprocessing.filtering` ve `compression`), fiziksel olarak gerçekçi olmayan sıçramaları (örn. GPS gürültüsü veya uçak içi koordinat sapmaları) hız filtresiyle eler.
- **Seyrek Yörüngeler ve Zayıf Denetimli Yaklaşımlar (Shi et al., 2020; Löwens et al., 2023 — DeepStay; Kennedy et al., 2026):**
  - Fotoğraf akışları gibi **uzun kuyruklu seyrek yörüngelerde (long-tailed sparse trajectories)** (Shi et al., 2020), iki fotoğraf arasında saatlerce veri olmayabilir; bu nedenle yalnızca ilk ve son fotoğrafın zaman farkı gerçek `dwell_time`'ı vermez (örneğin 3 saatlik aktarmanın sadece son 10 dakikasında 2 fotoğraf çekilmiş olabilir).
  - *DeepStay* (Löwens et al., 2023), sabit eşikler yerine dönüştürücü (transformer) tabanlı zayıf denetimli öğrenme ile kalış bölgelerini çıkarır; *Kennedy et al. (2026)* ise gürültülü veride global emisyon öğrenimli 2 durumlu HMM ile durak/hareket ayrımının sabit eşiklere göre belirgin biçimde daha dayanıklı olduğunu gösterir.

**Çıkarım:** Bir havalimanı aktarmasını veya otoyol molasını bastırmak için tek başına `mobility_state in {"domestic_trip", "international_trip"}` yeterli değildir. **Kalış süresi (dwell time) + geliş/gidiş hız vektörü + aktarma hub'ı / kısa süreli transit sezgisi** (ör. toplam trip fotoğraf sayısının küçük bir yüzdesi, izole tekil şehir/ülke sıçraması ve < 6–8 saatlik kalış penceresi) birlikte değerlendirilmelidir.

---

### 1.2 Çok Şehirli Gezilerin HMM / Viterbi Yumuşatma ile Birleştirilmesi (Multi-City Road-Trip & Cruise Stitching)

Bir kullanıcı evinden (`home_base`) çıkıp sırasıyla A, B ve C şehirlerini (hatta bir Akdeniz gemi turunda olduğu gibi farklı ülkeleri) ziyaret edip eve döndüğünde, bu deneyim anlamsal olarak **tek bir çok-duraklı gezi (multi-city tour)** oluşturur.

- **Ulaştırma Planlaması "Tour" (Tur) Kavramı (Trackintel — Martin et al., 2023):**
  - Trackintel veri modelinde `positionfixes -> staypoints -> triplegs -> trips -> tours` hiyerarşisi bulunur. Burada **Trip** iki aktivite durağı arasındaki hareketi ifade ederken, **Tour** (veya *trip chain*) `home_base`'ten ayrılıp tekrar `home_base`'e dönene kadar geçen tüm ardışık `trip` ve `staypoint` zincirini tek bir üst varlıkta birleştirir.
- **HMM ve Viterbi Yolu ile Durum Yumuşatma (Newson & Krumm, 2009; arXiv:1802.09139; Kennedy et al., 2026):**
  - Ham konum gözlemleri gürültülüdür ve fotoğraf çekilmeyen ara günlerde `unknown` boşlukları oluşur. Bir **Gizli Markov Modeli (HMM)**, gizli durumları `S = {HOME, TRANSIT, TRIP_STAY}` (veya `{HOME, DOMESTIC_TRIP, INTL_TRIP, TRANSIT}`) olarak modeller:
    - **Geçiş Olasılıkları (Transition Probabilities):** `TRIP_STAY -> HOME` geçişi ancak coğrafi olarak `home_base` yarıçapına dönüş gözlemlendiğinde yüksek olasılık alır. Aradaki `unknown` (EXIF GPS'siz) fotoğraflar veya kısa süreli sinyal boşlukları, Viterbi algoritması tarafından komşu durumlara göre **globally optimal (MAP)** şekilde yumuşatılır.
    - **Viterbi Smoothing Etkisi:** A şehrinden B şehrine 200 km'lik bir sürüş (veya gece feribotu/cruise seyri) sırasında arada hiç `home_base` gözlemi yoksa, Viterbi yolu `TRIP_STAY` durumunu kesintiye uğratmaz; böylece `max_city_jump_km` gibi katı bir lokal eşik yüzünden gezinin ikiye bölünmesini engeller.
- **Etemad et al. (2020) — Wise Sliding Window Segmentation (WSWS):**
  - Yörünge segmentasyonunda tekil çiftler (pair-wise `prev` vs `cur`) yerine kayan pencere (sliding window) üzerinde sınıflandırma destekli karar vermek, yerel gürültü ve geçici şehir değişimlerinden kaynaklanan aşırı bölünmeyi (over-segmentation) azaltır.

---

### 1.3 Olay Sınırı Belirsizliği ve Yumuşak Zamansal Geçişler (Event-Boundary Uncertainty & Soft Temporal Transitions)

Fotoğraf akışlarında bir olayın nerede bitip diğerinin nerede başladığı doğası gereği belirsizdir (boundary uncertainty).

- **Yerel Uyarlamalı Log-Boşluk Eşiği — PhotoTOC (Platt, Czerwinski & Field, 2003):**
  - Sabit zaman eşikleri (örn. "2 saatten fazla boşluk varsa böl") farklı çekim ritimlerine uyum sağlayamaz. PhotoTOC, ardışık fotoğraflar arasındaki zaman farklarının logaritmasını ($\log \Delta t$) alır ve her boşluğu çevresindeki yerel kayan pencerenin ortalamasıyla karşılaştırır:
    $$\log(\Delta t_i) \ge \log(K) + \frac{1}{W} \sum_{j \in \text{window}(i)} \log(\Delta t_j)$$
  - Bu yaklaşım gece yarısı (00:00) gibi yapay takvim sınırlarına bağlı kalmadığı için gece devam eden bir partiyi bölmez; ancak **lokal ortalama çok küçükse** (örn. Yılbaşı partisinde saniyeler içinde 50 fotoğraf çekilip ardından 30 dakika yemek/sohbet molası verilirse) `min_split_seconds` sınırı aşılıp yapay bölünme yaşanabilir.
- **Çok Ölçekli Zamansal Kümeleme (Cooper et al., 2003/2005; Loui & Savakis, 2003):**
  - *Cooper et al. (2005)*, tek bir ölçek yerine **çok ölçekli zamansal benzerlik matrisi (multi-scale temporal similarity)** ve görsel içerik (renk/sahne) benzerliğini birleştirerek hiyerarşik olay sınırları üretir. Böylece çok günlü bir konferans veya festival, gün içi yoğun çekimler ve gece boşlukları arasında tek bir üst olay altında toplanabilir.
- **4:00 AM Operasyonel Gün Sınırı (NHTS / FHWA Standartları & Munizaga et al., 2014):**
  - Ulaştırma ve hareketlilik anketlerinde (U.S. NHTS vb.) ve akıllı kart/yaşam günlüğü (lifelogging) çalışmalarında takvim günü sınırı **00:00 yerine 04:00 (4:00 AM)** olarak alınır. İnsan aktivitesinin günlük en düşük noktası (nadir) 04:00 civarındadır; bu kural, gece yarısını aşan Yılbaşı kutlamalarının, konserlerin veya gece uçuşlarının iki farklı güne bölünmesini doğrudan önler.
- **Olasılıksal Değişim Noktası ve Görsel Bağlam (Adams & MacKay, 2007; Cartas et al., 2018/2021):**
  - *Bayesian Online Changepoint Detection* (Adams & MacKay, 2007), sert ikili (binary `split = True/False`) kararlar yerine bir sınır noktasında "yeni olay başlama olasılığını" ($P(r_t = 0 \mid x_{1:t})$) hesaplar.
  - *Cartas et al. (2018/2021)* ise egosantrik fotoğraf akışlarında olay sınırlarının yalnızca zamana değil, **görsel ve anlamsal sürekliliğe** (aynı sahne, aynı kişi grubu, aynı iç/dış mekan bağlamı) dayandığını gösterir. Zaman boşluğu sınırda (belirsiz bölgede) olduğunda, görsel/sosyal bağlam sürekliliği yumuşak geçiş (soft merge) kararı verilmesini sağlar.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut segmentasyon mantığımız `src/geo_intelligence.py` ve `src/event_segmenter.py` dosyalarında tanımlıdır. Literatür bulguları ışığında mevcut kodumuzdaki güçlü yanlar ve boşluklar aşağıdadır:

### 2.1 `src/geo_intelligence.py` — `classify_mobility_state`
- **Mevcut Durum:** `classify_mobility_state` her fotoğrafı tekil (stateless / point-wise) olarak değerlendirir ve `home_bases` mesafesine göre `home_base` (<= 50 km), `day_trip` (<= 120 km), `domestic_trip` (> 120 km), `international_trip` (`cc != primary_cc`), `away_tz_hint` veya `unknown` döndürür.
- **Boşluk 1 (Transit Körlüğü):** Hız (`speed_kmh`), kalış süresi (`dwell_time`) veya ardışık fotoğraflar arasındaki zaman-mekân bağlamı hiç kullanılmamaktadır. Bu nedenle Frankfurt Havalimanı'nda 3 saat aktarma beklerken çekilen 4 fotoğraf, `cc != primary_cc` olduğu için doğrudan `international_trip` etiketi alır.
- **Boşluk 2 (Gürültüye Hassasiyet):** Tekil bir EXIF GPS sapması veya GPS'siz (`unknown`) bir iç mekan fotoğrafı, ardışık gezi akışında durum kopukluğuna yol açabilir.

### 2.2 `src/event_segmenter.py` — `segment_trip_episodes`
- **Mevcut Durum:** `segment_trip_episodes`, yalnızca `mstate in {"domestic_trip", "international_trip"}` ve `city` veya `cc` alanı dolu olan fotoğrafları alır. Ardından `max_gap_hours = 36.0` ve `max_city_jump_km = 150.0` parametreleriyle ardışık iki fotoğrafı karşılaştırır:
  - `(c1 == c2) or (cc1 == cc2) or haversine_km(...) <= 150.0` koşulu sağlanırsa aynı `TRIP_XXXX` bölümüne ekler; aksi halde yeni bir `TRIP` başlatır.
- **Boşluk 1 (Layover Sahte Gezisi):** Bir havalimanı aktarmasında çekilen fotoğraflar `international_trip` olarak geldiğinde, `segment_trip_episodes` içinde minimum kalış süresi / minimum fotoğraf / transit bastırma kontrolü olmadığı için bağımsız bir `TRIP_XXXX` bölümü ve ardından `infer_cluster_archetype` içinde `travel_destination` albümü oluşturabilir.
- **Boşluk 2 (Çok Şehirli / Çok Ülkeli Road-Trip & Cruise Parçalanması):** İki farklı ülkede (ör. `cc1 = "IT"`, `cc2 = "GR"`) veya > 150 km mesafedeki iki şehirde (ör. Roma -> Floransa -> Venedik veya bir gemi rotası) çekilen fotoğraflar, arada `home_base` dönüşü olmadığı halde `cc1 != cc2` ve `dist > 150 km` durumunda **ayrı `TRIP` bölümlerine bölünür**. Oysa `home_base` dönüşü gerçekleşmediği sürece bunlar tek bir `tour` (çok şehirli gezi) parçasıdır.
- **Boşluk 3 (36 Saatlik Sabit Boşluk ve GPS'siz Ara Günler):** Uzun bir gezide 36 saatten uzun süre yalnızca GPS'siz (`unknown`) veya iç mekan fotoğrafı çekilirse (veya 2 gün fotoğraf çekilmezse), gezi yapay olarak ikiye bölünür.

### 2.3 `src/event_segmenter.py` — `segment_photo_moments` & `infer_cluster_archetype`
- **Mevcut Durum:** `segment_photo_moments` PhotoTOC'un log-gap formülünü (`k_factor = 17.0`, `half_window = 10`, `min_split_seconds = 900.0`, `max_keep_seconds = 21600.0`, `max_spatial_jump_km = 2.0`) başarıyla uygular. Bu sayede takvim günü (00:00) üzerinden sert bölme yapmaz.
- **Boşluk (Yumuşak Geçiş ve Çok Günlü Konferans / Yılbaşı Sınırları):**
  - `max_keep_seconds = 21600.0` (6 saat) üzerindeki her boşluk koşulsuz bölünür; çok günlü bir konferansta gece uykusu (7–8 saat) sonrası ertesi sabah aynı mekânda ve aynı kişilerle devam eden oturumlar tamamen kopuk `MOM_XXXX` anlarına ayrılır.
  - Ayrıca `max_spatial_jump_km = 2.0` sert eşiği, 2.5 km'lik bir yürüyüş veya sahil gezisinde aynı olayın bölünmesine neden olabilir; `infer_cluster_archetype` ise `top2_moment_cov >= 0.60` ve `span_days <= 3.0` koşuluna dayandığından, 3 günü aşan (ör. 4 günlük konferans) veya >2 momente bölünmüş etkinliklerde `event_celebration` arketipini kaçırabilir.

---

## 3. P0 / P1 / P2 Mühendislik Önerileri

### P0 — Hızlı ve Yüksek Etkili Düzeltmeler (Mevcut Pipeline İçinde)
1. **Transit / Layover Bastırma Filtresi (`segment_trip_episodes` ön/son aşaması):**
   - Bir `TRIP` adayının gerçek bir gezi bölümü sayılabilmesi için minimum anlamlılık eşiği eklenmelidir: örneğin `span_hours >= 6.0` (veya `photo_count >= 5` ve farklı saat dilimi/aktivite yayılımı).
   - Eğer izole bir `TRIP` bölümü kısa süreliyse (< 6 saat), öncesi ve sonrasında farklı ülke/şehirlerden yüksek hızlı (> 250 km/h) yer değiştirmeler varsa veya `geo_poi` / dosya bağlamında havalimanı/terminal sinyali taşıyorsa `transit_suppressed` olarak işaretlenip ayrı albüm üretmesi engellenmelidir.
2. **Home-Base Dönüşü Olmayan Ardışık Gezi Birleştirme (Tour-Level Stitching):**
   - `segment_trip_episodes` içine tam zaman çizelgesi (tüm fotoğraflar, `home_base` dahil) verilerek iki uzak şehir/ülke arasında **`home_base` ziyareti olup olmadığı** kontrol edilmelidir.
   - Eğer `prev_ep` ile `cur_ep` arasında `home_base` gözlemi yoksa ve zaman boşluğu makul bir seyahat penceresi içindeyse (örn. `<= 72` saat veya uçuş/gemi transit boşluğu), `cc1 != cc2` veya `dist > 150 km` olsa dahi iki bölüm **tek bir `multi_city_trip` (tour)** olarak birleştirilmelidir.

### P1 — Olasılıksal Durum Yumuşatma ve Yumuşak Sınırlar
3. **HMM + Viterbi Durum Yumuşatma Katmanı (`geo_intelligence.py` / `event_segmenter.py`):**
   - `classify_mobility_state` çıktıları (`home_base`, `day_trip`, `domestic_trip`, `international_trip`, `unknown`) doğrudan sert karar olarak kullanılmak yerine, zaman sıralı dizi üzerinde 4 durumlu hafif bir **Viterbi dekoderinden** (`HOME`, `TRANSIT`, `TRIP_STAY`, `DAY_OUTING`) geçirilmelidir.
   - Emisyon olasılıkları mesafe, hız (`haversine_km / dt_hours`) ve fotoğraf yoğunluğunu; geçiş matrisi ise `TRIP_STAY -> HOME` dönüş maliyetini ve `TRANSIT` durumunun kısa ömürlü doğasını modellemelidir. Bu sayede aradaki `unknown` (GPS'siz) fotoğraflar da otomatik olarak içinde bulundukları geziye bağlanır.
4. **Sınır Belirsizliği İçin "Soft Merge" ve 04:00 AM Etkin Günü (`segment_photo_moments`):**
   - `segment_photo_moments` içinde `gap` değeri belirsiz aralıkta (`min_split_seconds` ile `max_keep_seconds` arasında) veya gece uykusu aralığında (6–10 saat) kaldığında, **mekânsal yakınlık (`dist <= 0.5 km`) + kişi/konu sürekliliği (`people_map` / `primary_domain` örtüşmesi)** varsa sert bölme yerine üst düzey bir `event_group_id` altında birleştirme (soft transition) uygulanmalıdır.
   - Günlük özet ve aktivite gruplamalarında takvim günü (`00:00`) yerine **04:00 AM operasyonel gün sınırı** benimsenerek Yılbaşı gecesi ve gece yarısı sonrası etkinliklerin bölünmesi önlenmelidir.

### P2 — Gelişmiş Modeller ve Çok Günlü Etkinlik Zekâsı
5. **Bayesian Changepoint & Çok Ölçekli Olay Hiyerarşisi:**
   - Sabit `k_factor = 17.0` ve `max_keep_seconds = 21600.0` yerine, Adams & MacKay (2007) tarzı olasılıksal değişim noktası skoru (`boundary_confidence`) üretilerek kullanıcı arayüzünde "birleştir/ayır" önerilerine güven skoru sağlanabilir.
   - `infer_cluster_archetype` içindeki `event_celebration` kuralı, çok günlü konferanslar ve festivaller için `span_days <= 5.0` ve benzer mekân/kişi sürekliliği sinyalleriyle genişletilmelidir.
6. **Zayıf Denetimli Stay-Region Çıkarımı:**
   - Gelecekte kullanıcının geçmiş onaylı albümleri üzerinden *DeepStay* (Löwens et al., 2023) benzeri hafif bir kişiselleştirilmiş kalış-bölgesi / eşik kalibrasyonu uygulanabilir.

---

## Kaynaklar ve Referanslar

| # | Kaynak / Makale / Araç | Yazar(lar) & Yıl | Temel Katkı / Algoritma | Bağlantı (URL) |
| :--- | :--- | :--- | :--- | :--- |
| 1 | *Project Lachesis: Parsing and Modeling Location Histories* | Hariharan & Toyama (2004) | Mesafe + kalış süresi (`dwell time`) tabanlı stay-point tanımı | https://doi.org/10.1007/978-3-540-30231-5_8 |
| 2 | *Mining interesting locations and travel sequences from GPS trajectories* | Zheng, Zhang, Xie & Ma (2009) | Klasik 200 m / 20 dk stay-point çıkarımı ve seyahat dizisi madenciliği | https://dl.acm.org/doi/10.1145/1526709.1526816 |
| 3 | *A clustering-based approach for discovering interesting places in trajectories (CB-SMoT)* | Palma, Bogorny, Kuijpers & Alvares (2008) | Hız ve mekân-zaman yoğunluğu tabanlı Durak/Hareket (Stop/Move) ayrımı | https://dl.acm.org/doi/10.1145/1363686.1363886 |
| 4 | *Trackintel: An open-source Python library for human mobility analysis* | Martin, Hong, Wiedemann, Bucher & Raubal (2023) | `staypoints` (activity vs non-activity), `triplegs`, `trips` ve `tours` hiyerarşisi | https://doi.org/10.1016/j.compenvurbsys.2023.101938 |
| 5 | *Trackintel GitHub Repository* | MIE Lab (ETH Zurich) | Referans `generate_staypoints` ve `tours` implementasyonu | https://github.com/mie-lab/trackintel |
| 6 | *scikit-mobility: A Python Library for the Analysis, Generation, and Risk Assessment of Mobility Data* | Pappalardo et al. (2022) | Hız filtreleme (`filtering`) ve mekânsal sıkıştırma (`compression`) | https://doi.org/10.18637/jss.v103.i04 |
| 7 | *DeepStay: Stay Region Extraction from Location Trajectories using Weak Supervision* | Löwens, Thyssens, Andersson, Jenkins & Schmidt-Thieme (2023) | Sabit eşikler yerine zayıf denetimli transformer ile stay-region çıkarımı | https://arxiv.org/abs/2306.06068 |
| 8 | *Mobility Inference on Long-Tailed Sparse Trajectory* | Shi, Luo, Ma, Tong, Li, Zhang & Shan (2020) | Seyrek yörüngelerde kalış (stay) ve seyahat (travel) ayrımı | https://arxiv.org/abs/2001.07548 |
| 9 | *Wise Sliding Window Segmentation: A Classification-Aided Approach for Trajectory Segmentation* | Etemad, Etemad, Soares, Bogorny, Matwin & Torgo (2020) | Kayan pencere ve sınıflandırma destekli yörünge segmentasyonu | https://arxiv.org/abs/2003.11543 |
| 10 | *Staypoint Detection from Noisy Trajectory Data* | Kennedy et al. (2026) | Gürültülü yörüngelerde 2-durumlu HMM ile durak/hareket segmentasyonu | https://arxiv.org/abs/2607.19312 |
| 11 | *Hidden Markov Map Matching Through Noise and Sparseness* | Newson & Krumm (2009) | Gürültülü ve seyrek konum verisinde HMM + Viterbi yoluyla durum yumuşatma | https://dl.acm.org/doi/10.1145/1653771.1653818 |
| 12 | *Semantic segmentation of trajectories with agent models* | — (2018) | HMM ve etmen modelleriyle anlamsal yörünge segmentasyonu | https://arxiv.org/abs/1802.09139 |
| 13 | *PhotoTOC: Automatic Clustering for Browsing Personal Photographs* | Platt, Czerwinski & Field (2003) | Yerel uyarlamalı log-boşluk (adaptive log-gap) olay segmentasyonu | https://doi.org/10.1109/ICICS.2003.1292402 |
| 14 | *Temporal Event Clustering for Digital Photo Collections* | Cooper, Foote, Girgensohn & Wilcox (2005) | Çok ölçekli zamansal benzerlik ve içerik tabanlı olay kümeleme | https://doi.org/10.1145/1083314.1083317 |
| 15 | *Automated Event Clustering and Quality Screening of Consumer Pictures for Digital Albuming* | Loui & Savakis (2003) | Kişisel fotoğraf albümlerinde zamansal ve görsel olay sınırı tespiti | https://doi.org/10.1109/TMM.2003.814723 |
| 16 | *Bayesian Online Changepoint Detection* | Adams & MacKay (2007) | Sert eşikler yerine olasılıksal olay değişim noktası (changepoint) tespiti | https://arxiv.org/abs/0710.3742 |
| 17 | *On the Role of Event Boundaries in Egocentric Activity Recognition from Photostreams* | Cartas, Talavera, Radeva & Dimiccoli (2018/2021) | Fotoğraf akışlarında olay sınırı belirsizliği ve görsel-anlamsal süreklilik | https://arxiv.org/abs/1809.00402 |
