# 05 — Coğrafi Zeka ve Hareketlilik Modellemesi (Geo-Intelligence & Mobility Modeling)

> **Alan Kapsamı:** Çoklu ev üssü (multi-home base) ve taşınma tespiti, şehir ötesi semantik POI (Point of Interest) zenginleştirme, eksik GPS'li fotoğraflar için uzay-zamansal köprüleme (bracketing) ve enterpolasyon sınırları, uzamsal indeksleme (`SciPy cKDTree` vs Uber `H3`), Google Photos E7 koordinat normalizasyonu, zaman dilimi (timezone) ve küresel uç durumlar (IDL/kutup/Null Island).

---

## 1. Çoklu Ev Üssü (Multi-Home Base) ve Taşınma Tespiti

### 1.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf arşivleri, pasif akıllı telefon GPS loglarından (1–5 sn örnekleme) temel bir noktada ayrılır: **seyrek (sparse) ve olay-güdümlüdürler**. Kullanıcılar evde sıradan günlerde az fotoğraf çekerken, 4 günlük bir tatilde yüzlerce fotoğraf çekebilir. Bu nedenle ham fotoğraf sayısına göre ev tespiti yapmak tatil şehirlerini yanlışlıkla "ev" olarak sınıflandırır.

Akademik hareketlilik (human mobility) literatüründe bu problem üç katmanlı bir yaklaşımla çözülür:

1. **Durak Noktası (Stay-Point) Tespiti:**
   - **Li vd. (2008)** ve **Zheng, Xie & Ma (2009, 2010 — GeoLife)** tarafından formüle edilen klasik durak noktası algoritması, bir kullanıcının belirli bir mesafe eşiği ($D_{th}$, örn. 200 m) içinde en az belirli bir süre ($T_{th}$, örn. 30 dk) kaldığı ardışık GPS noktalarını tek bir *stay-point* olarak birleştirir.
   - **Zheng vd. (2009)** ayrıca tek seferlik GPS yoğunluğunu kümelemek yerine durak noktalarını hiyerarşik yoğunluk tabanlı kümelemeye (TBHG — Tree-Based Hierarchical Graph) sokarak hem kapalı alan (sinyal kaybı) duraklarını hem de kampüs/park içi gezintileri yakalamayı başarmıştır.
   - Üretim sistemlerinde **maksimum zaman boşluğu koruması (`max_gap_s`)** kritiktir; bu koruma olmadan gece boyu sinyal kesintisi iki ayrı ziyareti tek bir uzun durak gibi şişirebilir.

2. **Yoğunluk Tabanlı Kümeleme (DBSCAN / HDBSCAN) ve Tekil Aktif Gün Ağırlıklandırması:**
   - **Vanhoof vd. (2021, EPJ Data Science)** bireysel *ground-truth* verisiyle yaptıkları kapsamlı karşılaştırmada, toplam kayıt sayısı yerine **hafta içi / gece kayıtlarının (19:00–07:00) ve tekil aktif gün sayısının** ev tespitinde en yüksek doğruluğu verdiğini göstermiştir.
   - **Verma, Mittal, Lei, Chen & Ukkusuri (2024, EPJ Data Science)** 8 farklı akıllı telefon GPS veri seti üzerinde 5 farklı Ev Tespit Algoritmasını (HDA) kıyaslamış; **uzay-zamansal sürekliliğin (temporal & spatial continuity)** toplam veri hacminden çok daha belirleyici olduğunu kanıtlamıştır.
   - **HDBSCAN** (değişken yoğunluklu hiyerarşik DBSCAN), klasik sabit yarıçaplı DBSCAN'ın aksine hem yoğun metropol çekirdeklerini hem de daha dağınık banliyö/kampüs yerleşimlerini tek bir global `eps` parametresine sıkıştırmadan ayırabilir ve gürültü (transit/yolculuk) noktalarını otomatik olarak `-1` (noise) etiketiyle eler.
   - **GHOST (2026)** çalışması ise sabit mesafe eşiklerinin kırsal/banliyö alanlarda ve düzensiz programlı kullanıcılarda başarısız olduğunu göstererek **grid-tabanlı kalış süresi (stay-time)** yönteminin gürültülü verilere karşı daha dayanıklı olduğunu ortaya koymuştur.

3. **Çoklu Ev (Memleket / Üniversite / İş) ve Taşınma (Relocation) Modellemesi:**
   - Kullanıcılar yıllar içinde şehir değiştirebilir (ör. 2020–2023 üniversite şehri, 2024–2026 iş şehri) veya yıl içinde iki şehir arasında düzenli mekik dokuyabilir (memleket + üniversite).
   - **HoWDe (2025, arXiv:2506.20679)** algoritması, sabit tüm-zamanlı (all-time) kümeleme yerine **kayan zaman penceresi (sliding time window)** kullanır. Her pencerede belirli bir minimum aktif gün kapsama oranı aranır; böylece kullanıcının **taşınması (relocation)** anında ev üssü dinamik olarak güncellenir ve eski ev şehri yeni dönemde "ziyaret edilen şehir / seyahat" olarak doğru sınıflandırılabilir.

| Yöntem | Güçlü Yönü | Zayıf Yönü | Fotoğraf Arşivi Uygunluğu |
| :--- | :--- | :--- | :--- |
| **Açgözlü Sıralı Merkez (Greedy Sequential)** | $O(N \cdot K)$, sıfır bağımlılık | Girdi sırasına duyarlı, merkez kayması (*centroid drift*), ±180° boylamda kırılır | Düşük-Orta (mevcut baseline) |
| **DBSCAN (Haversine metriği)** | Sıra-bağımsız, gürültüyü eler | Tek `eps` parametresi (şehir içi vs metropol ölçeği) | Yüksek (tekil aktif gün noktaları üzerinde) |
| **HDBSCAN (Haversine / 3D birim küre)** | Değişken yoğunluk, hiyerarşik, gürültüye dayanıklı | Ek kütüphane (`scikit-learn >= 1.3` içinde yerleşik `HDBSCAN`) | Çok Yüksek |
| **Kayan Pencereli Epoch / HoWDe** | Taşınma (relocation) ve dönemsel ev ayrımı | Seyrek fotoğraf dönemlerinde pencere genişliği ayarı gerekir | Çok Yüksek (çok yıllı arşivler için ideal) |

### 1.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut sistemde ev üssü çıkarımı `src/geo_intelligence.py` içindeki `infer_home_bases()` (satır 472–590) ve hareketlilik sınıflandırması `classify_mobility_state()` (satır 593–633) fonksiyonlarında gerçekleştirilmektedir; ayarlar `config.yaml` (`scan.home_base_radius_km: 50.0`, `scan.day_trip_max_km: 120.0`, `scan.home_base_coords: null`) üzerinden okunur.

Mevcut kodun **doğru yaptığı** kritik tasarım kararları:
- Ham fotoğraf sayısı yerine **tekil yerel takvim günü (`len(c["days"])`)** üzerinden sıralama yapması (`clusters.sort(key=lambda c: (len(c["days"]), c["count"]), reverse=True)`). Bu, tatil patlamalarının ev üssünü bozmasını büyük ölçüde engeller.
- İkincil ev üslerini (`enable_secondary=True`) desteklemesi (`sec_min_days = max(5, int(round(0.25 * max(1, len(top["days"])))))`).

Mevcut kodun **zayıf noktaları ve teknik borçları**:
1. **Sıra-bağımlı açgözlü kümeleme ve merkez kayması:** `infer_home_bases` fotoğrafları tek tek gezip ilk eşleşen kümeye (`haversine_km <= radius_km`) atıyor ve her yeni fotoğrafla aritmetik ortalamayı güncelliyor (`matched["lat"] = matched["lat_sum"] / matched["count"]`). Bu yaklaşım kayıt sırasına bağlıdır; komşu iki il (örn. İstanbul–Kocaeli–Sakarya) arasında zincirleme (*chaining*) veya merkez kayması üretebilir.
2. **Ham fotoğraf ağırlıklı ortalama:** Bir kümenin merkezi `count` (fotoğraf sayısı) ile ağırlıklandırılıyor. Evden 40 km uzaktaki bir düğünde 500 fotoğraf çekildiyse, ev kümesinin merkezi düğün salonuna doğru kayar. Merkez hesabının **tekil gün medoid'i / gün-ağırlıklı 3D vektör ortalaması** olması gerekir.
3. **Zamansal dönem (Relocation / Epoch) körlüğü:** Tüm arşiv tek bir zaman havuzu olarak işlenir. Kullanıcı 2021–2023 arası Eskişehir'de okuyup 2024'te İstanbul'a taşındıysa, 2025'te Eskişehir'e yaptığı 3 günlük nostalji gezisi hâlâ `home_base` olarak etiketlenir ve seyahat albümü adaylığından düşer.
4. **Statik %25 ikincil ev eşiği:** 5 yıllık arşivde birincil evde 400 aktif gün varsa, 80 aktif gün geçirilen memleket/yazlık (%20) ikincil ev eşiğinin altında kalır; buna karşın kısa bir arşivde 20 günün %25'i (5 gün) uzun bir yaz tatilini yanlışlıkla ikincil ev yapabilir.

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **Gün-Bazlı Temsil + HDBSCAN / DBSCAN:** Kümelemeyi ham fotoğraf noktaları üzerinde değil, **her takvim gününün medyan/medoid koordinatı** (veya gece/akşam ağırlıklı günlük durak noktası) üzerinde `sklearn.cluster.HDBSCAN(metric="haversine", min_cluster_size=5)` veya `DBSCAN(eps=25/6371, min_samples=3, metric="haversine")` ile çalıştırmak. Bu hem $N$'i (fotoğraf sayısı $\rightarrow$ gün sayısı) 10–50x küçültür hem de sıra bağımlılığını ve fotoğraf patlaması yanlılığını tamamen ortadan kaldırır.
2. **Dönemsel (Epoch-Aware) Ev Üssü Modeli:** `HomeBase` veri sınıfına `valid_from_ms` ve `valid_to_ms` (veya yıllık/kayan 180–365 günlük pencere aktiflik aralığı) eklemek. Bir küme yalnızca *kendi aktif olduğu dönem* içinde (örn. ilk ve son yoğun aktif günleri arasında, veya en az 2 farklı çeyrekte/ayda görünmüşse) ev üssü sayılmalıdır. Tek bir ardışık 10 günlük tatil bloğu (tek ay/tek kesintisiz aralık), `span_days >= 45` ve `distinct_months >= 2` kuralıyla ikincil ev olmaktan kesin olarak elenir.
3. **3D Birim Vektör (n-vector) Küme Merkezi:** Küme merkezi hesabında `lat_sum / count` yerine 3D birim küre vektörlerinin gün-ağırlıklı toplamının normalize edilerek tekrar `(lat, lon)`'a çevrilmesi (Bölüm 4'te detaylandırıldığı üzere IDL ve kutup güvenliği sağlar).

---

## 2. Şehir Ötesi Semantik POI (Point of Interest) Zenginleştirme

### 2.1 Literatür ve Teknik Bulgular

GeoNames `cities15000` gibi yerleşim veri setleri yalnızca nüfusu $\ge 15.000$ olan şehir merkezlerini (nokta geometrisi) içerir. Oysa fotoğraf albümü anlamlandırmasında (ör. *"Topkapı Sarayı"*, *"ODTÜ Kampüsü"*, *"Göreme Açık Hava Müzesi"*, *"Yedigöller Milli Parkı"*, *"Ali Sami Yen Stadyumu"*) şehir adı yetersizdir; **mekânın semantik kategorisi ve adı (POI)** albüm başlığı ve kümeleme bağlamı için yüksek bilgi kazancı sağlar.

Başlıca üç mimari seçenek literatürde ve endüstride öne çıkar:

1. **OpenStreetMap (OSM) + Nominatim / Overpass API (Çevrimiçi):**
   - **Nominatim (`/reverse`):** Verilen `(lat, lon)` için en yakın tek bir OSM nesnesini ve adres hiyerarşisini döndürür. Ancak genel sunucuda **1 istek/saniye (1 req/s)** katı hız sınırı vardır, toplu (bulk) kullanım yasaktır ve `limit` parametresi desteklenmez (çoğunlukla bina yerine en yakın caddeyi döndürebilir).
   - **Overpass API:** OSM veri tabanı üzerinde tam uzamsal sorgulama (`around:150`, `tourism=museum`, `amenity=university`, `leisure=stadium`, `boundary=national_park`) yapabilir. Genel sunucuda **IP başına 2 eşzamanlı slot** ve günlük kota sınırı vardır; yoğun saatlerde gecikmeler (timeout) yaşanır.
   - **Lisans:** OSM verisi **ODbL 1.0** lisanslıdır (türetilmiş veri tabanı paylaşımında *Share-Alike* yükümlülüğü doğurur; yerel kişisel kullanımda sorun yaratmaz).

2. **Overture Maps Places + DuckDB / GeoParquet (Çevrimdışı / Hibrit):**
   - **Overture Maps Foundation** (Meta, Microsoft, Amazon, TomTom destekli), 60+ milyon küresel POI'yi bulut-yerel **GeoParquet** formatında (S3/Azure üzerinde, STAC indeksiyle) açık veri olarak yayımlar.
   - **Şema 2.0.0 (`theme=places`):** Her kayıt `names.primary`, `basic_category` (örn. `museum`, `national_park`, `university`, `stadium`), `taxonomy.hierarchy` (hiyerarşik kategori yolu), `confidence` (`0.0–1.0` arası varoluş güven skoru) ve `operating_status` alanlarını taşır.
   - **DuckDB `spatial` + `httpfs` + `h3` eklentileri:** Tüm gezegeni indirmeye gerek kalmadan, yalnızca kullanıcının fotoğraf çektiği sınırlayıcı kutular (*bounding box* — `bbox.xmin/xmax/ymin/ymax`) için S3'teki GeoParquet dosyalarından **HTTP Range Request** ile satır grubu budaması (*row-group pruning*) yaparak saniyeler içinde bölgesel yerel bir `.parquet` POI önbelleği indirilebilir. Örneğin bir şehir merkezinin tüm POI ve bina verisi ~14 MB disk alanı tutar ve DuckDB üzerinden milisaniyeler içinde sorgulanır.
   - **Kısıt ve Dikkat Edilmesi Gerekenler:** Overture Places birden fazla kaynağın birleşimi olduğundan yinelenen veya kapanmış işletme gürültüsü içerebilir; bu nedenle `confidence >= 0.7` ve `operating_status != 'permanently_closed'` filtresi önerilir. Ayrıca ulusal parklar ve geniş kampüsler gibi büyük alanlar için nokta (`Point`) yerine poligon (`Polygon` — OSM/Overture `divisions` veya `land_use`) kesişimi (*Point-in-Polygon*) çok daha isabetlidir.

3. **Küme-Bazlı (Stay-Point / Event-Level) Seyrek Sorgulama Stratejisi:**
   - 50.000 fotoğrafın her birini tek tek POI servisine sormak gereksizdir. Fotoğraflar önce **uzay-zamansal oturumlara (session / stay-point)** veya H3 hücrelerine indirgenirse, 50.000 fotoğraf tipik olarak **300–1.500 tekil ziyaret konumuna** düşer. Böylece hem çevrimdışı DuckDB/GeoParquet sorgusu milisaniyelere iner hem de istenirse çevrimiçi Overpass API kota dostu (toplu `around` sorguları veya `bbox` önbellekleme ile) kullanılabilir.

| Özellik | GeoNames `cities15000` (Mevcut) | OSM Overpass / Nominatim | Overture Maps (DuckDB + GeoParquet) |
| :--- | :--- | :--- | :--- |
| **Çözünürlük** | Şehir / ilçe merkezi ($\ge 15\text{k}$ nüfus) | Bina, müze, park, stadyum, poligon | 60M+ POI, hiyerarşik taksonomi |
| **Çevrimdışı Çalışma** | Tam çevrimdışı (~1.5 MB `.tsv.gz`) | Yalnızca PBF/self-host ile (ağır) | Bölgesel `bbox` GeoParquet önbelleği (~5–20 MB) |
| **Hız / Kota** | <1 ms/batch (`cKDTree`) | 1 req/s (Nominatim), 2 slot (Overpass) | Yerel DuckDB ile <10 ms; S3 range query ~2–10 sn |
| **Gürültü / Güven Skoru** | Düşük gürültü (yalnızca şehir) | Gönüllü kalitesi yüksek, tutarsız etiket | Yerleşik `confidence` (0–1) ve `operating_status` |
| **Lisans** | CC-BY-4.0 | ODbL 1.0 | CDLA Permissive 2.0 (Places) |

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `src/geo_intelligence.py` içindeki `OfflineGeoResolver` (satır 306–398), GeoNames `cities15000.zip` dosyasını indirip `PPLX`, `PPLQ`, `PPLW`, `PPLH` kodlarını filtreleyerek `geonames_cities15000_v2.tsv.gz` önbelleğine kaydeder ve `_BUILTIN_SEED_CITIES` ile birleştirir (8 km tekilleştirme yarıçapı).
- `GeoPlace` veri sınıfı yalnızca `city`, `admin1`, `country_code`, `country_name`, `lat`, `lon`, `distance_km` alanlarını taşır; **POI adı (`poi_name`) veya semantik kategori (`poi_category`)** alanı yoktur.
- Sonuç olarak, bir kullanıcı İstanbul'da Topkapı Sarayı'nda, Beşiktaş Stadyumu'nda ve Boğaziçi Üniversitesi'nde çektiği tüm fotoğraflarda yalnızca `geo_city="İstanbul"` bilgisini görür. Bu durum özellikle `home_base` içindeki etkinlik albümlerinin (müze gezisi, konser/stadyum, kampüs mezuniyeti) ayrıştırılmasında önemli bir semantik sinyalin kaybedilmesine yol açar.

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **İki Katmanlı Coğrafi Çözümleme (Coarse City + Fine Semantic POI):**
   - **Katman 1 (Mevcut):** `OfflineGeoResolver` ile tüm GPS'li fotoğraflara anında şehir/ülke ataması (sıfır ağ maliyeti).
   - **Katman 2 (İsteğe Bağlı / Oturum Bazlı POI):** Fotoğraflar önce durak noktalarına veya H3 çözünürlük 9 (~0.1 km²) hücrelerine gruplanır. Yalnızca **kültürel/etkinlik değeri yüksek POI taksonomileri** (`museum`, `historic_site`, `national_park`, `university`, `stadium`, `amusement_park`, `zoo`, `botanical_garden`, `beach`, `ski_resort`, `concert_hall`, `airport`) hedeflenir — rastgele bakkal/eczane gürültüsü filtrelenir.
2. **Yerel Overture Maps GeoParquet Önbelleği (DuckDB):**
   - Kullanıcının ziyaret ettiği şehirlerin `bbox` alanları için tek seferlik DuckDB S3 range-query ile `confidence >= 0.7` ve seçili `basic_category` listesine uyan POI'ler `data/.cache/poi_overture.parquet` (veya SQLite tablosu) içine çekilir.
   - Poligon gerektiren geniş alanlar (milli park, büyük üniversite kampüsü) için Overture `divisions`/`land_use` veya tek seferlik Overpass `bbox` poligon önbelleği kullanılarak *Point-in-Polygon* (PiP) kontrolü yapılır; nokta POI'ler için 150–300 m yarıçaplı `cKDTree` sorgusu yeterlidir.
3. **Veri Şeması Genişletmesi:** `photos` tablosuna `geo_poi_name`, `geo_poi_category` ve `geo_poi_confidence` sütunları eklenerek hem VLM (Vision) prompt'larına bağlam olarak verilmesi hem de kümeleme sonrası albüm başlıklandırmasında (örn. *"Efes Antik Kenti — İzmir, 2025"*) kullanılması sağlanabilir.

---

## 3. Eksik GPS'li Fotoğraflar İçin Uzay-Zamansal Köprüleme (Bracketing) ve Enterpolasyon Sınırları

### 3.1 Literatür ve Teknik Bulgular

Fotoğraf arşivlerindeki GPS eksikliği başlıca üç kaynaktan gelir: (i) **WhatsApp / Telegram / sosyal medya** üzerinden kaydedilen fotoğraflar (EXIF/GPS soyulur, hatta bazen `taken_at` yerine *indirilme/alınma zamanı* yazılır), (ii) **GPS modülsüz DSLR / aynasız kameralar**, (iii) **kapalı alan / uçak modu** çekimleri.

Bu eksik koordinatların komşu GPS'li fotoğraflardan (çapa noktaları — *anchor points*) tahmin edilmesinde klasik zaman coğrafyası (*Time Geography*) ve yörünge madenciliği literatürü kesin matematiksel sınırlar sunar:

1. **Uzay-Zaman Prizması (Space-Time Prism) ve Potansiyel Yol Alanı (PPA):**
   - **Hägerstrand (1970)** tarafından ortaya atılan ve **Miller (2017)** ile **Kuijpers vd. (TIME 2025)** tarafından biçimselleştirilen **Uzay-Zaman Prizması**, iki bilinen çapa noktası $(x_1, t_1)$ ve $(x_2, t_2)$ arasında, maksimum seyahat hızı $v_{\max}$ ile hareket eden bir nesnenin $t \in [t_1, t_2]$ anında bulunabileceği tüm noktaların kümesidir.
   - Prizmanın 2D harita üzerindeki izdüşümü (**Potential Path Area — PPA**), odakları $x_1$ ve $x_2$ olan bir **jeo-elipstir**:
     $$d(x_1, x) + d(x, x_2) \le v_{\max} \cdot (t_2 - t_1)$$
   - Belirsizlik yarıçapı (en kötü durum konum hatası), tam orta noktada ($t = \frac{t_1 + t_2}{2}$) zirveye ulaşır ve $\Delta t = t_2 - t_1$ büyüdükçe doğrusal olarak genişler. Örneğin $v_{\max} = 100\text{ km/s}$ (karayolu) varsayıldığında, $\Delta t = 2\text{ saat}$ boşlukta aynı noktadan çıkıp aynı noktaya dönülse bile kullanıcı teorik olarak 100 km uzağa gidip dönmüş olabilir!
   - **Long (2015, IJGIS)**, düz doğrusal enterpolasyonun hızlanma/yavaşlama ve rota belirsizliğini göz ardı ettiğini göstererek **kinematik enterpolasyon** ve prizma-kısıtlı rastgele yürüyüş modellerini önermiştir.

2. **Hız Kısıtı (Speed Constraint) ve Fiziksel Tutarlılık:**
   - **Chen vd. (2017, ISPRS IJGI)** yörünge sadeleştirme ve tamamlama çalışmalarında ardışık noktalar arası anlık hızın ($v = \Delta d / \Delta t$) hareket modunu (yürüme $\le 7\text{ km/s}$, şehir içi araç $\le 60\text{ km/s}$, otoyol $\le 130\text{ km/s}$, uçak $\le 950\text{ km/s}$) belirlediğini ve ani hız sıçramalarının ya GPS gürültüsüne ya da bağlam değişimine işaret ettiğini vurgular.
   - **ExifTool** gibi endüstri standardı geotagging araçları (`-api GeoMaxIntSecs`, `-api GeoMaxExtSecs`), iki nokta arası **enterpolasyon (bracketing)** ile tek taraflı **ekstrapolasyon** arasında katı bir ayrım yapar; tek taraflı ekstrapolasyon için çok daha dar bir zaman penceresi uygular.

3. **Yanlış Yayılımı (False Propagation) Önleme — WhatsApp / İndirme Tuzağı:**
   - DSLR fotoğrafları kullanıcının *kendi* fiziksel yörüngesine aittir; zaman damgası (saat kayması yoksa) güvenilirdir.
   - Buna karşın **WhatsApp / ekran görüntüsü / indirilen görseller** kullanıcının fiziksel olarak orada bulunduğu anı değil, *mesajın telefona düştüğü anı* taşıyabilir. Kullanıcı Paris'te gezerken annesinin Ankara'dan gönderdiği bir yemek fotoğrafı, saf zamansal köprüleme yapıldığında yanlışlıkla *"Paris"* olarak etiketlenir!
   - Bu nedenle üretim sistemlerinde:
     - **Kaynak / dosya adı / EXIF kamera modeli sinyali** (`IMG-20250501-WA0001.jpg`, `Screenshot_`, eksik `Make/Model` EXIF) ile **propagasyon güven skoru** düşürülmeli veya yalnızca görsel benzerlik / yüz / sahne tutarlılığıyla desteklendiğinde yayılım yapılmalıdır.
     - **Araya giren karşı-çapa (intervening counter-anchor) kontrolü:** İki tatil çapası arasına `home_base` veya başka bir şehre ait herhangi bir GPS/zaman dilimi kaydı giriyorsa köprüleme derhal iptal edilmelidir.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanında GPS'siz fotoğraflara konum yayılımı iki ayrı aşamada yapılmaktadır (`src/database.py` ve `config.yaml`):

1. **Aşama A — Yakın-Zamanlı Tek Taraflı Yayılım (`propagate_temporal_locations`, `src/database.py` satır 850–918):**
   - `config.yaml`: `geo_propagation_max_gap_minutes: 60`, `geo_propagation_max_distance_meters: 2000.0`.
   - **Kritik Bulgu 1 (Tek taraflı ekstrapolasyon):** `for idx in (pos - 1, pos)` döngüsüyle *yalnızca tek tarafta* (öncesinde VEYA sonrasında) 60 dakika içinde `location_name` olan bir fotoğraf bulması yeterlidir; çift taraflı köprüleme (bracketing) şart koşmaz.
   - **Kritik Bulgu 2 (Hız ve mesafe kontrolü eksikliği):** `max_distance_meters` kontrolü yalnızca hedef fotoğrafta *zaten* `r_lat, r_lon` varsa çalışır. Hedef fotoğraf GPS'sizse (`r_lat is None`), önceki ve sonraki GPS'li fotoğraf arası hız/mesafe hiç kontrol edilmeden 60 dakika içindeki en yakın tek kaynaktan doğrudan `geo_lat`, `geo_lon` ve `location_name` kopyalanır! Kullanıcı 55 dakika önce havaalanındayken iniş sonrası 55 dakika sonra başka bir şehre inmiş olabilir.
   - **Kritik Bulgu 3 (Kaynak izi / Provenance kaybı):** Kopyalanan `geo_lat` ve `geo_lon`, gerçek EXIF GPS verisinin üzerine (`COALESCE(geo_lat, ?)`) yazılır; veritabanında bu koordinatın gerçek sensör mü yoksa tahmin mi olduğu ayırt edilemez! Bu durum daha sonraki `enrich_photos_geo_intelligence` adımında tahmin edilen koordinatların *gerçek çapa* gibi davranıp zincirleme hata (cascading propagation) üretmesine yol açabilir.

2. **Aşama B — Seyahat Şehri Köprülemesi (`enrich_photos_geo_intelligence` Step 4, `src/database.py` satır 1013–1053):**
   - `config.yaml`: `trip_geo_bracket_max_hours: 12.0`.
   - `prev_a` ve `next_a` aynı `geo_city` ve `geo_country_code` değerine sahipse ve her iki tarafa mesafe $\le 12$ saat ise (toplam boşluk 24 saate kadar çıkabilir) aradaki GPS'siz fotoğrafa şehir ve `mobility_state` atanır.
   - **Kritik Bulgu 4 (Araya giren ev/başka şehir körlüğü):** `anchors` listesi yalnızca `mobility_state in {"domestic_trip", "international_trip"}` olan kayıtları içerir! Eğer kullanıcı saat 10:00'da A şehrinde (trip), 14:00'te B şehrinde (`day_trip` veya `home_base`) ve 20:00'de tekrar A şehrindeyse, 14:00'teki kayıt `anchors` listesinde olmadığı için 14:05'teki GPS'siz fotoğraf yanlışlıkla A şehrine bağlanır.
   - **Kritik Bulgu 5 (WhatsApp / Zaman Dilimi Çelişkisi):** Hedef fotoğrafın `timezone_offset_ms` değeri çapa fotoğraflarından farklıysa (örn. farklı zaman diliminden gelen/yüklenen fotoğraf) veya dosya adı WhatsApp/Screenshot deseni taşıyorsa hiçbir koruma devreye girmez.

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **Kaynak İzlenebilirliği (`geo_source` ve `geo_confidence`):**
   - `photos` tablosuna `geo_source` (`'exif'`, `'google_inferred'`, `'temporal_near'`, `'trip_bracket'`, `'none'`) ve `geo_confidence` (`0.0–1.0`) sütunları eklenmelidir.
   - Kural: **Çapa (anchor) olarak yalnızca `geo_source = 'exif'` kayıtları kullanılabilir** — tahmin edilmiş koordinatlar asla ikinci nesil yayılım için kaynak olamaz.
2. **İki Taraflı Köprüleme + Hız & Araya Giren Çapa Kontrolü:**
   - Step 4'te `anchors` listesi **tüm gerçek GPS'li fotoğrafları** (`home_base` ve `day_trip` dahil) içermelidir. Köprüleme yalnızca *hemen önceki* gerçek GPS'li fotoğraf (`prev_all`) ve *hemen sonraki* gerçek GPS'li fotoğraf (`next_all`) aynı seyahat şehrindeyse ve aralarındaki mesafe/süre tutarlıysa yapılmalıdır.
   - Yakın-zamanlı yayılımda (Aşama A):
     - **Çift taraflı köprüleme (interpolation):** `prev` ve `next` arası mesafe $d \le 2\text{ km}$ ve toplam boşluk $\le 90\text{ dk}$ ise yüksek güven ($0.85$); aksi halde uzay-zaman prizması belirsizlik yarıçapı $r_{\text{err}} = \frac{1}{2}(v_{\max} \cdot \Delta t - d)$ hesaplanıp eşik aşılıyorsa (örn. $r_{\text{err}} > 5\text{ km}$) koordinat kopyalanmamalı, yalnızca şehir düzeyi etiketlenmelidir.
     - **Tek taraflı ekstrapolasyon:** Maksimum pencere 60 dk yerine **15–20 dk** ile sınırlandırılmalı ve güven skoru zamanla üstel olarak düşürülmelidir ($c = \exp(-\Delta t / \tau)$).
3. **WhatsApp / Ekran Görüntüsü / Zaman Dilimi Koruması:**
   - Dosya adı/metadata sinyaliyle WhatsApp (`WA\d+`), ekran görüntüsü veya kamera EXIF'i olmayan görsellerde, `trip_bracket` yalnızca `timezone_offset_ms` çapa ile uyumluysa ve görsel gömme (embedding) komşu trip fotoğraflarıyla minimum kosinüs benzerliğini sağlıyorsa uygulanmalıdır.

---

## 4. Uzamsal İndeksleme (`cKDTree` vs `H3`), E7 Normalizasyonu, Zaman Dilimi ve Küresel Uç Durumlar

### 4.1 Literatür ve Teknik Bulgular

#### A. Uzamsal İndeksleme: `SciPy cKDTree` (3D Birim Küre) vs Uber `H3`
- **`SciPy cKDTree` / `KDTree`:**
  - SciPy 1.6.0 sürümünden itibaren `cKDTree` ve `KDTree` tamamen aynı C++ uygulamasına (sliding-midpoint k-d ağacı) yönlendirilir.
  - `(lat, lon)` değerlerini doğrudan 2D k-d ağacına koymak **yanlıştır** (kutuplara yaklaştıkça boylam daralır, ±180° antimeridyeninde kopma olur). Bunun yerine koordinatlar **3D birim küre Kartezyen vektörlerine (n-vector / ECEF birim vektör)** dönüştürülür:
    $$\mathbf{n}^E = \begin{bmatrix} \cos\phi \cos\lambda \\ \cos\phi \sin\lambda \\ \sin\phi \end{bmatrix}$$
  - Birim küre üzerindeki Öklid kiriş uzunluğu $c$ ile büyük daire açısı $\theta$ arasında **kesin monotonik ilişki** vardır: $c = 2 \sin(\theta / 2)$. Bu nedenle 3D `cKDTree` üzerinde $k$-en yakın komşu (`query`) ve sabit yarıçap sorgusu (`query_ball_point`, $r_{\text{chord}} = 2 \sin(\frac{r_{\text{km}}}{2 R})$), **sıfır antimeridyen/kutup hatasıyla** kesin küresel en yakın komşuyu $O(\log N)$ zamanda bulur.
  - **Kenneth Gade (2010, *The Journal of Navigation*)**, **n-vector** temsilinin (3D birim normal vektör) kutuplardaki tekillikleri (*singularities*) ve ±180° Uluslararası Tarih Değiştirme Çizgisi (IDL) süreksizliğini tamamen ortadan kaldırdığını göstermiştir (meşhur F-22 Raptor savaş uçaklarının 2007'de IDL'yi geçerken navigasyon yazılımlarının çökmesi, klasik lat/lon süreksizliğinin bilinen endüstri örneğidir).

- **Uber `H3` (Hexagonal Hierarchical Spatial Index):**
  - Dünyayı **Fuller / Dymaxion** yönelimli bir ikosahedron (20 yüzlü) üzerine projekte ederek **16 çözünürlük seviyesinde** (Res 0: ~4.35M km² $\rightarrow$ Res 15: <1 m²) altıgen hücrelere böler.
  - Topolojik olarak bir küre yalnızca altıgenlerle kaplanamadığı için her çözünürlükte tam **12 beşgen (pentagon)** bulunur; ikosahedron köşeleri okyanuslara denk gelecek şekilde konumlandırıldığı için kara verilerinin neredeyse tamamı beşgen bozulmasından uzaktır. Toplam hücre sayısı $2 + 120 \times 7^r$ formülüyle büyür.
  - **Neden Altıgen?** Kare ızgaralarda (Geohash, Google S2) çapraz komşular dik komşulardan $\sqrt{2}$ kat (+%41,4) daha uzaktır. Altıgenlerde 6 komşunun tamamı merkeze eşit uzaklıktadır (*uniform adjacency*); bu da `gridDisk` ($k$-ring) yarıçap yaklaşımlarını ve yoğunluk/ısı haritası agregasyonlarını tutarlı kılar.
  - **Hiyerarşi ve Yaklaşık Kapsama (Approximate Containment):** H3 *aperture 7* (her altıgenin 7 alt hücresi) kullanır; her seviyede ızgara ~19.1° döner (Class II / Class III). Bu yüzden bir alt hücre, üst hücresinin sınırından hafifçe taşabilir (*approximate containment*): Res 9'da indekslenen bir noktanın parent'ı, doğrudan Res 8'de indekslenen hücreden farklı olabilir!
  - **64-bit Tamsayı İndeks:** Her hücre tek bir `uint64` ID'sidir; SQLite/DuckDB `GROUP BY h3_res7` sorgularında $O(1)$ hash/B-tree agregasyonu sağlar.

| Karşılaştırma Boyutu | 3D Birim Küre `SciPy cKDTree` | Uber `H3` (Hexagonal Grid) |
| :--- | :--- | :--- |
| **Kesin En Yakın Komşu (Reverse Geocoding)** | **Mükemmel** (kesin $O(\log N)$ kiriş mesafesi) | Yaklaşık (hücre kenarı sınır etkileri, `gridDisk` + son mesafe filtresi gerekir) |
| **Uzamsal Gruplama / Agregasyon (Stay-point, Isı Haritası)** | Ek kümeleme algoritması gerekir | **Mükemmel** (`GROUP BY h3_id` ile $O(N)$ tek geçişte agregasyon) |
| **Hiyerarşik Çoklu Ölçek (Semt $\rightarrow$ Şehir $\rightarrow$ Bölge)** | Desteklemez (sabit nokta bulutu) | **Yerleşik** (Res 5 ~250 km², Res 7 ~5 km², Res 9 ~0.1 km²; *approximate containment* dikkat) |
| **Antimeridyen / Kutup Dayanıklılığı** | **Kusursuz** (3D n-vector tekilliksiz) | **Kusursuz** (küresel ikosahedron, 12 pentagon okyanuslarda) |
| **SQLite / Disk Kalıcılığı** | Bellekte yeniden inşa edilmeli (30k nokta ~15 ms) | `INTEGER` sütun olarak doğrudan B-Tree indekslenebilir |

#### B. Google Photos E7 Mikro-Derece Koordinat Normalizasyonu ve Uç Durumlar
- Google Location History ve Google Photos iç RPC yanıtları, koordinatları kayan nokta (*float*) yerine **E7 sabit noktalı tamsayı (fixed-point microdegrees $\times 10^7$)** formatında saklayabilir (ör. `410082000` $\rightarrow$ `41.0082000°`).
- **Hassasiyet:** $10^{-7}$ derece ekvatorda yaklaşık **1,11 santimetre** çözünürlüğe karşılık gelir; 32-bit işaretli tamsayı (`int32`) içine sığar ($[-1.8 \times 10^9, +1.8 \times 10^9] \subset [-2^{31}, 2^{31}-1]$).
- **Bilinen Uç Durumlar:**
  1. **32-bit İşaretsiz Taşma (Unsigned Overflow Wrap-around):** Eski Google Takeout / Location History dışa aktarımlarında negatif koordinatların `uint32` olarak serileştirilip `> 900_000_000` (veya `> 1_800_000_000`) değerler ürettiği belgelenmiştir; bu durumda `val - 2**32` düzeltmesi gerekir.
  2. **Null Island `(0.0, 0.0)` Tuzağı:** Bozuk EXIF veya sıfırlanmış kamera GPS etiketleri sıkça `(0.0, 0.0)` (Gine Körfezi) yazar. Bu değer matematiksel olarak geçerli WGS84 aralığındadır (`-90 <= 0 <= 90`), ancak gerçek bir fotoğraf konumu olma olasılığı pratikte sıfırdır ve ev üssü/seyahat hesaplarını zehirler.
  3. **Ekvator / Başlangıç Meridyeni Yakınındaki Küçük E7 Değerleri:** Eğer E7 tamsayısı tesadüfen `|lat_e7| <= 90` ve `|lon_e7| <= 180` aralığına düşerse (ör. `(0.000005°, 0.000010°)` $\rightarrow$ `(50, 100)`), büyüklük tabanlı sezgisel (`abs > 90`) bunu ondalık derece sanabilir. (Pratikte Gine Körfezi okyanusu içinde <10 m'lik bir alan olduğu için Null Island filtresiyle birlikte zararsızlaşır.)

#### C. Zaman Dilimi (`timezone_offset_ms`), DST ve Uluslararası Tarih Değiştirme Çizgisi (IDL)
- **Google Photos Zaman Dilimi Davranışı:** Fotoğrafta GPS varsa Google Photos çekim zaman dilimini GPS konumundan doğru hesaplar; ancak **GPS yoksa** yükleme yapılan cihazın/IP'nin zaman dilimini varsayar. Bu durum yurtdışı seyahatten eve dönüp DSLR fotoğraflarını yükleyen kullanıcılarda saat/gün kaymasına ve tutarsız GMT offset'lerine yol açar.
- **Yaz Saati Uygulaması (DST — Daylight Saving Time):** Sabit bir `dominant_tz_offset_ms` karşılaştırması (`abs(tz - home_tz) >= 3_600_000`), DST uygulayan ülkelerde (Avrupa, ABD, İngiltere) yılın yarısında **kendi evinde çekilen GPS'siz fotoğrafları** yanlışlıkla `away_tz_hint` (seyahatte) olarak işaretler! (Örn. Berlin kışın UTC+1, yazın UTC+2'dir; fark tam 1 saat = `3_600_000` ms'dir).
- **Uluslararası Tarih Değiştirme Çizgisi (±180° IDL) ve Kutuplar:**
  - `lon` değerlerinin aritmetik ortalaması (`+179.5°` ve `-179.5°` $\rightarrow$ `0.0°`) Fiji, Yeni Zelanda veya Pasifik uçuşlarında kümeyi Afrika/Atlantik'e fırlatır.
  - `haversine_km` formülü $\sin^2(\Delta\lambda / 2)$ kullandığı için ±180° geçişinde **doğrudur** ($\sin^2(359^\circ/2) = \sin^2(1^\circ/2)$), ancak yüksek enlemlerdeki yakın kutup noktaları için 3D vektör (`atan2(||n1 × n2||, n1 · n2)`) sayısal olarak daha kararlıdır.

### 4.2 Mevcut Kod Tabanımızla Bağlantı

- **`OfflineGeoResolver` (`src/geo_intelligence.py` satır 293–398):** Koordinatları `_latlon_to_unit_xyz` ile 3D birim küreye projekte edip `scipy.spatial.cKDTree` ile sorgulaması **mimari açıdan çok sağlamdır** — IDL ve kutup tekilliklerini doğal olarak çözer.
- **`normalize_wgs84_coords` (satır 253–273):**
  - E7 dönüşümünü `if abs(lat_f) > 90.0 or abs(lon_f) > 180.0: lat_f /= 1e7; lon_f /= 1e7` ile yapar.
  - **Eksik 1 (Null Island):** `(0.0, 0.0)` (veya `abs(lat) < 1e-4 and abs(lon) < 1e-4`) filtrelenmiyor! Bozuk EXIF `(0, 0)` değerleri geçerli koordinat olarak kabul ediliyor.
  - **Eksik 2 (32-bit overflow):** Google Takeout'tan gelebilecek `uint32` taşmış E7 değerleri (`> 1_800_000_000`) `None` olarak eleniyor, kurtarılmıyor.
- **`infer_home_bases` (satır 539–543):**
  - `matched["lat"] = matched["lat_sum"] / matched["count"]` ve `matched["lon"] = matched["lon_sum"] / matched["count"]` aritmetik ortalama kullandığı için **±180° antimeridyeni geçen bir bölgede merkez tamamen bozulur**.
- **`classify_mobility_state` (satır 626–631):**
  - `abs(int(timezone_offset_ms) - int(primary.dominant_tz_offset_ms)) >= 3_600_000` kuralı **DST (yaz/kış saati)** farkını ayırt edemez. Türkiye (sabit UTC+3) için sorun çıkmasa da Avrupa/ABD'de yaşayan bir kullanıcı için yılın 5–7 ayında GPS'siz ev fotoğraflarına yanlış `away_tz_hint` basar.
- **`local_day` hesabı (satır 517–518):**
  - `local_ms = int(ts) + (int(tz) if tz is not None else 0); local_day = local_ms // 86_400_000`. Python'da `//` negatif sayılarda (1970 öncesi nadir taramalar) aşağı yuvarlama yaptığı için tutarlıdır; ancak `tz is None` olduğunda UTC'ye düşmesi UTC+12 / UTC-12 civarında gün sınırını kaydırabilir.

### 4.3 Uygulanabilir Geliştirme Önerileri

1. **Hibrit Uzamsal Mimari (`cKDTree` + Opsiyonel `H3`):**
   - **Ters Coğrafi Kodlama (Reverse Geocoding) için `cKDTree` (3D birim küre) korunmalıdır:** Kesin mesafe ve minimum bellek/bağımlılık avantajı vardır (`KDTree` adıyla modernize edilebilir).
   - **Durak Noktası, Oturum ve Çoklu Ev Agregasyonu için `H3` (veya H3-benzeri hücreleme):** `h3` Python paketi (Apache 2.0, C tabanlı, milisaniye hızında) eklenerek her fotoğrafa `h3_res7` (~5 km², şehir/semt) ve `h3_res9` (~0.1 km², POI/mekân) tamsayı sütunları yazılabilir. Böylece SQLite üzerinde `GROUP BY h3_res7` ile anında ziyaret yoğunluğu, POI önbellek anahtarı ve uzamsal oturum birleştirme yapılabilir. (Not: *approximate containment* nedeniyle `cell_to_parent` yerine her çözünürlük `latlng_to_cell` ile doğrudan hesaplanmalıdır.)
2. **Güçlendirilmiş `normalize_wgs84_coords`:**
   - **Null Island koruması:** `abs(lat_f) < 1e-4 and abs(lon_f) < 1e-4` durumunda `None` döndürülmeli (Gine Körfezi'nde ~11m kare hariç tüm gerçek konumları korur).
   - **32-bit E7 taşma düzeltmesi:** Eğer ham değer `1_800_000_000 < raw <= 4_294_967_295` aralığındaysa `raw -= 4_294_967_296` uygulandıktan sonra `1e7`'ye bölünmelidir.
3. **DST-Duyarlı `away_tz_hint`:**
   - `HomeBase` veri sınıfı tek bir `dominant_tz_offset_ms` yerine **tüm gözlemlenen ev zaman dilimi ofsetlerini** (`observed_tz_offsets_ms: tuple[int, ...]`, en fazla 2 değer: standart + DST) veya `timezonefinder` ile elde edilen IANA zaman dilimini (ör. `Europe/Berlin`) saklamalıdır.
   - `away_tz_hint` yalnızca `timezone_offset_ms` ev üssünün *hiçbir* mevsimsel ofsetiyle eşleşmiyorsa (veya en yakın ev ofsetinden $\ge 2$ saat — `7_200_000` ms — farklıysa) tetiklenmelidir.
4. **Tekilliksiz (n-vector) Merkez Hesabı:**
   - `infer_home_bases` içindeki küme merkezi, `(lat, lon)` aritmetik ortalaması yerine `_latlon_to_unit_xyz` vektörlerinin ortalamasının normalize edilip `atan2(z, sqrt(x^2 + y^2))` ve `atan2(y, x)` ile geri dönüştürülmesiyle hesaplanmalıdır.

---

## Özet Uygulama Öncelik Matrisi

| Öncelik | Geliştirme | Hedef Dosya(lar) | Etki / Risk Oranı |
| :--- | :--- | :--- | :--- |
| **P0** | Null Island `(0,0)` filtresi + 3D n-vector küme merkezi + `geo_source` provenance sütunu | `src/geo_intelligence.py`, `src/database.py` | Çok yüksek (sessiz veri zehirlenmesini engeller) |
| **P0** | Step 4 `trip_bracket` araya giren `home_base`/`day_trip` çapa koruması + tek taraflı yayılım hız/süre sıkılaştırması | `src/database.py`, `config.yaml` | Çok yüksek (yanlış seyahat etiketi yayılımını keser) |
| **P1** | Gün-bazlı HDBSCAN/DBSCAN + dönemsel (epoch-aware) taşınma destekli `infer_home_bases` | `src/geo_intelligence.py` | Yüksek (taşınan ve çoklu evli kullanıcılarda doğruluk) |
| **P1** | DST-duyarlı `away_tz_hint` (çift ofset / IANA TZ kontrolü) | `src/geo_intelligence.py` | Orta-Yüksek (Avrupa/ABD kullanıcıları için kritik) |
| **P2** | Overture Maps GeoParquet + DuckDB (oturum/H3-res9 bazlı) semantik POI zenginleştirme | Yeni modül (`src/poi_enrichment.py`) + `src/database.py` | Yüksek (müze/kampüs/park albüm adlandırma kalitesi) |

---

## Kaynaklar ve Referanslar

| # | Başlık / Çalışma | Tür | URL |
| :--- | :--- | :--- | :--- |
| 1 | **Zheng, Y., Xie, X., & Ma, W.-Y. (2010).** *GeoLife: A Collaborative Social Networking Service among User, Location and Trajectory.* IEEE Data Engineering Bulletin. | Akademik Makale | https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/GeoLife-A20Collaborative20Social20Networking20Service20among20User2C20Location20and20Trajectory.pdf |
| 2 | **Ye, Y., Zheng, Y., Chen, Y., Feng, J., & Xie, X. (2009).** *Mining Individual Life Pattern Based on Location History.* IEEE MDM. | Akademik Makale | https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/Mining20Individual20Life20Pattern20Based20on20Location20History.pdf |
| 3 | **Vanhoof, M. et al. (2021).** *Evaluation of home detection algorithms on mobile phone data using individual-level ground truth.* EPJ Data Science, 10(1):29. | Akademik Makale | https://link.springer.com/article/10.1140/epjds/s13688-021-00284-9 |
| 4 | **Verma, R., Mittal, S., Lei, Z., Chen, X., & Ukkusuri, S. V. (2024).** *Comparison of home detection algorithms using smartphone GPS data.* EPJ Data Science, 13(1):6. | Akademik Makale | https://epjdatascience.springeropen.com/articles/10.1140/epjds/s13688-023-00447-w |
| 5 | **HoWDe (2025).** *HoWDe: a validated algorithm for Home and Work location Detection.* arXiv:2506.20679v2. | Akademik Makale | https://arxiv.org/html/2506.20679v2 |
| 6 | **GHOST (2026).** *Design and Validation of a Grid-based Home Detection via Stay-Time (GHOST) Software for Mobile Location Data.* arXiv:2605.20429v2. | Akademik Makale | https://arxiv.org/html/2605.20429v2 |
| 7 | **Staypoint Detection from Noisy Trajectory Data (2026).** *Experiment Paper.* arXiv:2607.19312v1. | Akademik Makale | https://arxiv.org/html/2607.19312v1 |
| 8 | **Overture Maps Foundation.** *Places Schema Reference & Overview Guide.* | Resmi Dokümantasyon | https://docs.overturemaps.org/schema/reference/places/place |
| 9 | **Overture Maps Foundation.** *Getting Data with DuckDB (GeoParquet).* | Resmi Dokümantasyon | https://docs.overturemaps.org/getting-data/duckdb |
| 10 | **Overture Maps Labs.** *GeoParquet + DuckDB Workshop (Places & H3).* | Teknik Rehber | https://labs.overturemaps.org/workshop/3-geoparquet-duckdb.html |
| 11 | **Nominatim Documentation.** *Reverse Geocoding API Specification.* | Resmi Dokümantasyon | https://nominatim.org/release-docs/3.6/api/Reverse |
| 12 | **Hyperresearch.** *OpenStreetMap API: Overpass, Nominatim, Keys and Limits.* | Teknik Rehber | https://hyperresearch.ai/guides/openstreetmap-api |
| 13 | **Miller, H. J. (2017).** *Time Geography and Space–Time Prism.* International Encyclopedia of Geography. | Akademik Makale | https://u.osu.edu/miller.81/files/2017/03/Miller-time-geography-and-space-time-prism-1rp3u1q.pdf |
| 14 | **Long, J. A. (2015).** *Kinematic interpolation of movement data.* International Journal of Geographical Information Science (IJGIS). | Akademik Makale | https://research-repository.st-andrews.ac.uk/bitstream/10023/9520/1/Long_2015_IJGIS_InPress.pdf |
| 15 | **Kuijpers, B. et al. (2025).** *Visit Probability in Space-Time Prisms for Moving Object Data.* LIPIcs TIME 2025. | Akademik Makale | https://drops.dagstuhl.de/storage/00lipics/lipics-vol355-time2025/LIPIcs.TIME.2025.17/LIPIcs.TIME.2025.17.pdf |
| 16 | **Chen, Y. et al. (2017).** *Simplifying GPS Trajectory Data with Enhanced Spatial-Temporal Constraints.* ISPRS Int. J. Geo-Inf., 6(11), 329. | Akademik Makale | https://www.mdpi.com/2220-9964/6/11/329 |
| 17 | **Frame & Focal.** *Geotag Photos Without GPS: Precise Manual & Automated Methods (ExifTool Tolerance).* | Teknik Rehber | https://frameandfocal.com/post-processing/geotag-photos-without-gps |
| 18 | **Uber H3 Documentation.** *Overview & Indexing of the H3 Geospatial Indexing System (v4.x).* | Resmi Dokümantasyon | https://h3geo.org/docs/highlights/indexing |
| 19 | **Wherobots.** *What is H3? Uber's H3 Index, Pentagon Orientation & Approximate Containment.* | Teknik Rehber | https://wherobots.com/discover/h3 |
| 20 | **SciPy Manual.** *`scipy.spatial.cKDTree` Reference.* | Resmi Dokümantasyon | https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.cKDTree.html |
| 21 | **Gade, K. (2010).** *A Non-singular Horizontal Position Representation (n-vector).* The Journal of Navigation, 63(3), 395–417. | Akademik Makale | https://www.navlab.net/Publications/A_Nonsingular_Horizontal_Position_Representation.pdf |
| 22 | **Nvector Documentation.** *n-vector Explained (Antimeridian & Polar Singularities).* | Resmi Dokümantasyon | https://nvector.readthedocs.io/en/latest/topics/nvector.html |
| 23 | **Shanske, D. (2019).** *Converting Google Location History (E7 Fixed-Point & 32-bit Overflow) into GeoJSON.* | Teknik Rehber | https://david.shanske.com/2019/11/17/converting-google-location-history-into-geojson-for-compass |
| 24 | **Google Photos Community & Timezone Analysis.** *Inconsistent GMT Offsets and Missing-GPS Upload Timezone Behavior.* | Teknik Referans | https://support.google.com/photos/thread/56967097/inconsistent-and-incorrect-gmt-offsets-on-photos-in-album?hl=en |
