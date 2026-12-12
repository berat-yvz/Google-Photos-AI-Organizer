# Domain 52: Çoklu Kamera Saat Kayması, Saat Dilimi Normalizasyonu ve Güneş Konumu Tabanlı Zaman Damgası Onarımı

> **Araştırma Odağı:** Kişisel fotoğraf arşivlerinde (DSLR/aynasız kameralar, arkadaş telefonları, kullanıcının kendi telefonu ve WhatsApp/Telegram gibi mesajlaşma uygulamaları) oluşan saat kayması (*clock skew/offset*), eksik saat dilimi (*missing timezone*) ve 12 saatlik AM/PM veya DST hatalarının tespiti ve otomatik onarımı.

---

## 1. Yönetici Özeti

Kişisel fotoğraf koleksiyonlarında kronolojik sıralama, anlık olay bölümleme (*event segmentation*) ve seyahat/oturum gruplama algoritmaları, zaman damgalarının (`taken_at_ms`) fiziksel gerçeklikle tutarlı olmasına dayanır. Ancak gerçek dünya arşivlerinde üç temel zaman bozulması görülür:

1. **Çoklu Cihaz Saat Kayması (*Multi-Camera Clock Skew & Offset*):** Aynı gezi veya etkinlikte kullanılan DSLR kameraların, arkadaş telefonlarının ve kullanıcının birincil telefonunun saatleri arasında sabit kaymalar ($\Delta t$, örn. +1 saat DST unutulması veya +3 saat ev saat diliminde kalma) ve uzun gezilerde kristal osilatör kaynaklı doğrusal sürüklenmeler (*clock drift/skew*, $t' = a \cdot t + b$) oluşur.
2. **Eksik Saat Dilimi ve UTC/Yerel Saat Karışıklığı (*Missing-TZ & Wall-Clock Confusion*):** EXIF 2.31 öncesi kameralar `DateTimeOriginal` (`0x9003`) etiketini saat dilimi bilgisi olmadan yerel duvar saati (*wall-clock*) olarak yazar. WhatsApp gibi mesajlaşma uygulamaları ise EXIF'i tamamen soyarak yalnızca `IMG-YYYYMMDD-WAxxxx` formatında yerel tarih bırakır. Bu veriler UTC varsayıldığında zaman çizelgesinde saatlerce veya günlerce kayma meydana gelir.
3. **Büyük Saat Hataları (*Gross Clock Errors*):** 12 saatlik AM/PM ters dönmeleri, yanlış kıta saat dilimi veya manuel saat ayarı hataları, GPS koordinatları `(geo_lat, geo_lon)` üzerinden hesaplanan güneş yüksekliği (*solar elevation*) ve görüntünün aydınlık/gece profili ile çelişir.

Bu rapor, bu üç problemin literatürdeki ve açık kaynak ekosistemindeki (`VisualSync`, `PhotoTOC`, `ExifTool`, `Immich`, `timezonefinder`, NREL `SPA`, `astral`, `pysolar`) çözüm yöntemlerini sentezlemekte ve mevcut kod tabanımıza (`src/metadata_utils.py`, `src/database.py`, `src/geo_intelligence.py`, `src/event_segmenter.py`, `src/clustering.py`) yönelik P0/P1/P2 mimari önerilerini sunmaktadır.

---

## 2. Literatür ve Teknik Bulgular

### 2.1. Alt Konu 1: Çoklu Kamera Saat Kayması Senkronizasyonu (*Multi-Camera Clock Skew Synchronization*)

Farklı cihazlardan (DSLR, aksiyon kamerası, arkadaş telefonları) gelen senkronize edilmemiş medya akışlarını hizalamak, bilgisayarlı görü ve çoklu ortam (*multimedia*) literatüründe iki bileşenli bir zaman dönüşümü olarak modellenir:

$$t' = a \cdot t + b$$

Burada:
- **$b$ (Clock Offset / Phase Shift):** İki cihaz saati arasındaki sabit başlangıç farkıdır (örn. DSLR saatinin telefon saatinden 3 saat 2 dakika 14 saniye geride olması).
- **$a$ (Clock Skew / Drift Rate):** Tüketici sınıfı cihazlardaki düşük maliyetli kuvars kristal osilatörlerin sıcaklık ve donanım toleransları nedeniyle gerçek zamandan sapma oranıdır ($a \approx 1 \pm \epsilon$). Kısa bir etkinlikte ihmal edilebilir olsa da çok haftalık seyahatlerde tek bir sabit ofset düzeltmesi zamanla yeniden kaymaya yol açar.

#### Literatürdeki Temel Hizalama Yöntemleri

1. **Çapraz Görünüm Nesne Hareketi ve Epipolar Geometri (*VisualSync*, NeurIPS 2025):**
   - Liu ve arkadaşları (2025) tarafından geliştirilen **VisualSync** (*Visual Sync: Multi-Camera Synchronization via Cross-View Object Motion*, `arXiv:2512.02017`), donanım tetikleyicisi veya ses senkronizasyonu olmadan "vahşi doğada" (*in-the-wild*) çekilmiş senkronize olmayan kameraları milisaniye hassasiyetinde hizalar.
   - Temel içgörü: Aynı 3B sahnedeki hareketli bir nesne veya kişi (*tracklet*), kameralar doğru senkronize edildiğinde çoklu görünüm **epipolar geometri** kısıtlarına uyar; zaman kayması varsa eşleşen noktalar epipolar doğrulardan sapar. Çapraz görünüm epipolar hatasını minimize ederek her kameranın göreli zaman ofseti çözülür (50 ms altı medyan hata).
2. **Görsel Benzerlik Çapaları (*Visual Similarity Anchors*) ve Ortak Konumlanmış Seri Çekimler (*Co-Located Bursts*):**
   - Kişisel fotoğraf arşivlerinde video yerine ayrık kareler bulunduğundan, epipolar takip yerine **görsel gömme (*visual embedding*) + algısal hash (`phash`) + coğrafi yakınlık** çapaları kullanılır:
     - Aynı mekânda (örn. Haversine mesafesi $\le 200\text{ m}$ veya aynı `geo_city`/mekân) ve yakın gün penceresinde ($\pm 24\text{ saat}$) iki farklı cihazdan çekilmiş, yüksek görsel benzerliğe sahip (CLIP/SigLIP kosinüs benzerliği $\ge 0.85$ veya `phash` Hamming mesafesi düşük) fotoğraf çiftleri aday eşleşme $(t_{\text{ref}, i}, t_{\text{dev}, i})$ üretir.
     - **Seri Çekim (*Burst*) Parmak İzi:** Bir cihazın seri çekim (*burst*) dizisi, kendi içinde sıfıra yakın sürüklenmeye sahip yüksek frekanslı bir mikro zaman çizelgesi oluşturur. Başka bir cihazdaki tekil veya seri karelerle eşleştiğinde güçlü bir çapa noktası sağlar.
3. **RANSAC ile Dayanıklı Ofset ve Sürüklenme Kestirimi:**
   - Görsel benzerlik adayları yanlış pozitifler (*outliers* — örn. aynı turistik anıtın ertesi gün tekrar çekilmesi) içerir. Basit ortalama veya en küçük kareler (*OLS*) bu aykırı değerlerden ciddi biçimde bozulur.
   - **RANSAC (*Random Sample Consensus*)** veya M-kestirimciler kullanılarak aday $(t_{\text{ref}, i}, t_{\text{dev}, i})$ çiftlerinden rastgele alt kümeler seçilir; belirli bir tolerans bandı (örn. $|\Delta t_i - \hat{b}| \le 120\text{ sn}$) içinde en fazla *inlier* toplayan sabit ofset $\hat{b}$ (veya yeterli zaman açıklığına yayılmış çapa varsa afin model $\hat{a} t + \hat{b}$) seçilir.
   - Özellikle saat dilimi ve DST hataları tam saat katlarına ($\pm 3600\text{ sn}$ katları) yakınsama eğilimindedir; bu nedenle RANSAC sonrası ofsetin 15/30/60 dakikalık standart saat dilimi ızgarasına yakınlığı ek güven sinyali olarak kullanılabilir.

---

### 2.2. Alt Konu 2: EXIF `OffsetTimeOriginal` / `DateTimeOriginal` vs. Google Photos `timezone_offset_ms` ve Eksik Saat Dilimi Normalizasyonu

#### EXIF Standardı ve Saat Dilimi Etiketleri

`ExifTool` teknik dokümantasyonuna (`TagNames/EXIF.html` ve `Shift.html`) göre fotoğraflardaki zaman damgası üç kritik alana dağılır:

| Etiket / Alan | EXIF Tag ID / Kaynak | Format / Tip | Anlam ve Kritik Sınırlar |
| :--- | :--- | :--- | :--- |
| `DateTimeOriginal` | `0x9003` (`ExifIFD`) | String (`YYYY:MM:DD HH:MM:SS`) | Çekim anındaki yerel duvar saatini (*wall-clock*) tutar. **Tek başına saat dilimi bilgisi içermez.** |
| `OffsetTimeOriginal` | `0x9011` (`ExifIFD`, EXIF 2.31+) | String (`+HH:MM` / `-HH:MM`) | `DateTimeOriginal` için UTC'ye göre saat dilimi ofsetini belirtir. Eski DSLR/aynasız kameraların çoğunda eksiktir. |
| `TimeZoneOffset` | `0x882a` (`ExifIFD`, eski) | Signed int (`int16s`) | Saat cinsinden eski GMT ofset etiketi; modern yazılımlarca tutarsız desteklenir. |
| Google Photos `timezone_offset` | Google Photos RPC / Takeout | Milisaniye (işaretli tamsayı) | Google Photos'un çıkarsadığı veya EXIF'ten okuduğu UTC ofseti (örn. `+10800000` = `+03:00`). Eksikse `None` veya `0` gelebilir. |

#### Eksik Saat Dilimi Durumunda Platform Davranışları (Immich, ExifTool, Google Photos)

1. **UTC Varsayımı Tuzakları:** Modern fotoğraf yönetim sistemleri (ör. **Immich**) `OffsetTimeOriginal` bulunmadığında iki varsayılan yoldan birine sapar: ya zaman damgasını doğrudan **UTC** kabul eder ya da sunucu ortam değişkenine (`TZ` Docker ortam değişkeni) düşer (`immich.app/docs/install/environment-variables`). Bu durum, `+03:00` bölgesinde çekilmiş bir DSLR fotoğrafının zaman çizelgesinde 3 saat erken görünmesine ve telefon fotoğraflarıyla ayrışmasına neden olur.
2. **Etiket Uyumsuzluğu (*Tag Mismatch*):** Bazı düzenleme yazılımları `ModifyDate` ve `OffsetTime` etiketlerini güncellerken `DateTimeOriginal` ve `OffsetTimeOriginal` etiketlerini eski değerde bırakır. Immich topluluğunda bu durumun DST geçişlerinde sıralama bozulmasına yol açtığı belgelenmiştir.
3. **ExifTool `Shift.pl` Ayrımı:** `ExifTool` dokümantasyonunda (`Shift.html`) yerel duvar saatini değiştirmeden yalnızca saat dilimi eklemek (`-OffsetTimeOriginal="+03:00"`) ile saat değerini kaydırmak (`-AllDates+=3`) keskin biçimde ayrılır. Eğer kamera saati UTC'ye ayarlı kalmışsa hem `DateTimeOriginal` kaydırılmalı hem de `OffsetTimeOriginal` yazılmalıdır; kamera saati zaten yerel saati gösteriyorsa yalnızca `OffsetTimeOriginal` eklenmelidir.
4. **GPS Koordinatlarından Çevrimdışı Saat Dilimi Çözümleme (`timezonefinder`):**
   - `timezonefinder` kütüphanesi, yüksek hassasiyetli çokgen sınırları ve uzamsal ızgara indekslemesi kullanarak `(geo_lat, geo_lon)` çiftini tamamen **çevrimdışı** olarak IANA saat dilimi kimliğine (örn. `Europe/Istanbul`, `America/New_York`) dönüştürür.
   - IANA saat dilimi + Python standart `zoneinfo.ZoneInfo` birleşimi, yalnızca statik boylam/15° tahmininin aksine **tarihsel DST (Yaz Saati Uygulaması)** kurallarını da doğru uygular.
5. **WhatsApp / Telegram Soyulmuş EXIF ve Dosya Adı Tuzakları:**
   - WhatsApp, standart medya gönderiminde sıkıştırma uygulayarak tüm EXIF etiketlerini (GPS, kamera modeli, `DateTimeOriginal`, `OffsetTimeOriginal`) **siler**.
   - Dosyayı `IMG-YYYYMMDD-WAxxxx.jpg` olarak yeniden adlandırır; burada `YYYYMMDD` alıcı cihazın yerel tarihidir ve **saat/dakika/saniye ile saat dilimi bilgisi içermez**.
   - Benzer şekilde, `PXL_YYYYMMDD_HHMMSSmmm.jpg` (Google Pixel) dosya adları **UTC** zamanını kodlarken, `20250514_183000.jpg` (Samsung/Xiaomi/OnePlus/iOS dışa aktarım) ve `WhatsApp Image YYYY-MM-DD at HH.MM.SS` dosya adları **yerel duvar saatini** kodlar. Dosya adından çıkarılan zaman damgasını doğrudan `tzinfo=UTC` kabul etmek, yerel saatli dosya adlarında `timezone_offset_ms` kadar sistematik kayma üretir.

---

### 2.3. Alt Konu 3: Büyük Saat Hataları İçin Güneş Konumu / Gün Işığı Tutarlılık Kontrolleri (*Solar-Position / Daylight Sanity Checks*)

Cihazlar arası görsel eşleşme bulunamadığında bile (ör. tek kameralı bir gezide kameranın AM/PM ayarının ters kalması veya ev saat diliminde unutulması), fiziksel astronomi kuralları GPS koordinatı bulunan her fotoğraf için bağımsız bir **gerçeklik testi (*sanity check*)** sunar.

#### Matematiksel Temel: Güneş Konumu Algoritmaları

1. **NREL SPA (*Solar Position Algorithm*):** Reda ve Andreas (2003/2008, *Solar Energy* & NREL/TP-560-34302, DOI: `10.1016/j.solener.2003.12.003` / `10.2172/15003974`) tarafından geliştirilen SPA algoritması, verilen `(lat, lon)` ve UTC zaman damgası için güneş yüksekliği (*solar elevation / altitude*, $\alpha_\odot$) ve azimut (*solar azimuth*) açılarını $\pm 0.0003^\circ$ hassasiyetle hesaplar.
2. **Python Uygulamaları (`astral` ve `pysolar`):**
   - `astral` (`sffjunkie/astral`): Gün doğumu, gün batımı, güneş öğleni, alacakaranlık (*civil/nautical/astronomical twilight*) ve güneş yüksekliği/azimutunu hızlı biçimde hesaplar.
   - `pysolar` (`pingswept/pysolar`): Doğrudan UTC `datetime` nesneleri üzerinden güneş yüksekliği (`get_altitude`) ve teorik güneş ışınımı hesaplar.
   - **Kritik Uygulama Kuralı:** `pysolar` ve `astral` fonksiyonlarına verilen `datetime` mutlaka zaman dilimi farkında (*timezone-aware*, UTC'ye dönüştürülmüş) olmalıdır; *naive* `datetime` kullanımı sessizce yanlış güneş açısı üretir.

#### Güneş Yüksekliği ve Görüntü Aydınlık Profilinin Karşılaştırılması

Astronomik güneş yüksekliği $\alpha_\odot$ dört temel rejime ayrılır:
- **Gündüz ($\alpha_\odot > 0^\circ$):** Güneş ufuk çizgisinin üzerindedir; dış mekân sahnelerinde doğal gün ışığı beklenir.
- **Sivil Alacakaranlık ($-6^\circ \le \alpha_\odot \le 0^\circ$):** Gün doğumu hemen öncesi / gün batımı hemen sonrası; gökyüzü hâlâ aydınlıktır.
- **Denizcilik / Astronomik Alacakaranlık ($-18^\circ \le \alpha_\odot < -6^\circ$):** Hızlı kararma geçişi.
- **Gece ($\alpha_\odot < -18^\circ$):** Doğal güneş ışığı sıfırdır; dış mekân fotoğrafları karanlık/gece pozlaması gösterir.

**Hata Tespit Mantığı (Büyük Saat Hatası Sınıflandırması):**
- **Sinyal 1 — Görüntü Parlaklık / Gece Skoru:** Küçük resim (*thumbnail*) üzerinden ortalama parlaklık (*luminance* $Y = 0.299R + 0.587G + 0.114B$), koyu piksel oranı ve mavi-saat/gece histogramı çıkarılır; varsa EXIF `BrightnessValue` / `ExposureTime` / `ISO` (APEX Exposure Value, EV) ile birleştirilir. (Not: İç mekân/flaşlı çekimler parlak olabileceği için, gece zaman damgası + parlak fotoğraf tek başına kesin hata sayılmaz; ancak **dış mekân gündüz sahnesi** — örn. mavi gökyüzü, yüksek EV veya VLM/domain etiketi `nature_landscape`/`outdoor` — ile $\alpha_\odot < -12^\circ$ çakışması kesin bir **12 saatlik AM/PM veya büyük saat dilimi hatası** göstergesidir.)
- **Sinyal 2 — Karanlık Fotoğraf + Yüksek Güneş ($\alpha_\odot > +15^\circ$):** Açıkça gece gökyüzü/sokak lambası içeren bir dış mekân karesinin öğle güneşinde görünmesi, ters yönlü 12 saatlik kaymaya işaret eder.
- **Kutup / Yüksek Enlem İstisnası:** Yaz aylarında yüksek enlemlerde ($|\text{lat}| > 60^\circ$) "geceyarısı güneşi" nedeniyle 23:00'te $\alpha_\odot > 0^\circ$ olabilir. Doğrudan saat-of-day kuralı yerine `(lat, lon, utc_ts)` üzerinden gerçek $\alpha_\odot$ hesaplamak bu yanlış pozitifleri tamamen eler.
- **Aday Kayma Arama Uzayı:** Bir fotoğraf veya cihaz grubu güneş tutarlılığı testinde başarısız olduğunda, $\Delta t \in \{\pm 12\text{h}\}$ (AM/PM) ve geçerli IANA/tam saat dilimi kaymaları ($\Delta t \in [-12\text{h}, +14\text{h}]$) taranarak tüm grubun $(\alpha_\odot, \text{gündüz/gece})$ tutarlılığını maksimize eden kayma aday olarak işaretlenir.

---

## 3. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızın zaman damgası ve bölümleme hattı incelendiğinde aşağıdaki somut bulgular ve boşluklar tespit edilmiştir:

1. **`src/db_schema.py` ve `src/gphotos_rpc.py` (Veri Modeli):**
   - `photos` tablosu `taken_at_ms INTEGER`, `timezone_offset_ms INTEGER`, `uploaded_at_ms INTEGER`, `filename_parsed_ts_ms INTEGER` ve `burst_group_id TEXT`, `phash TEXT`, `geo_lat`, `geo_lon`, `source_hint`, `thumb_path` alanlarını tutar.
   - `src/gphotos_rpc.py` (`parse_album_item`, `parse_library_item`, satır 180–181, 231, 291) Google Photos RPC yanıtından `timestamp` (`taken_at_ms`) ve `timezone_offset` (`timezone_offset_ms`) alanlarını çeker.
   - **Boşluk:** Şemada cihaz kimliği (`camera_make`, `camera_model` veya kaynak cihaz grubu), EXIF `OffsetTimeOriginal` varlığı veya düzeltilmiş/onarım görmüş zaman damgasını ham veriden ayıran `taken_at_source` / `clock_offset_ms` / `tz_inferred` sütunları bulunmamaktadır.

2. **`src/metadata_utils.py` ve `src/database.py` (Dosya Adından Kurtarma ve Backfill):**
   - `parse_date_from_filename()` (`src/metadata_utils.py`, satır 41–152) tüm eşleşen tarih/saatleri `_valid_datetime_ms(..., tzinfo=UTC)` ile doğrudan **UTC** epoch milisaniyesine çevirir.
   - **Kritik Hata Riski:** `PXL_20250514_143022123.jpg` (Pixel) UTC kullanırken, `20250514_183000.mp4` veya `Screenshot_2025-05-14-18-20-10.png` yerel duvar saati kullanır. `backfill_photo_metadata()` (`src/database.py`, satır 519–579) `taken_at_ms = COALESCE(taken_at_ms, ?)` ile bu değeri `timezone_offset_ms` düzeltmesi yapmadan yazar. Ayrıca WhatsApp dosyalarında (`IMG-20250514-WA0012.jpg`) saat olmadığı için tüm fotoğraflar `00:00:00 UTC` anına yığılır.

3. **`src/geo_intelligence.py` (Ev Üssü ve Hareketlilik Durumu):**
   - `infer_home_bases()` (satır 513–518): `local_ms = int(ts) + (int(tz) if tz is not None else 0)` hesabıyla yerel günü bulur. `timezone_offset_ms` eksik (`None`) olduğunda sessizce `0` (UTC) varsayar; bu da gece yarısına yakın çekimlerde `distinct_days` sayımını kaydırabilir.
   - `classify_mobility_state()` (satır 626–631): GPS olmayan fotoğraflarda `timezone_offset_ms` ile ev üssünün `dominant_tz_offset_ms` değeri arasında $\ge 1\text{ saat}$ (`3_600_000` ms) fark varsa `away_tz_hint` üretir. Ancak saat dilimi eksik veya yanlış olan bir fotoğraf bu sinyali hiç üretemez ya da yanlış üretir.

4. **`src/database.py` (`geo_temporal_propagate`, satır 1005–1045):**
   - GPS'siz fotoğraflara zamansal komşuluk (*temporal bracketing*) ile konum taşırken `taken_at_ms` sıralamasına güvenir. Bir cihazın saati 3 saat veya 12 saat kayıksa, o cihazın fotoğrafları yanlış zaman aralığına düşer ve yanlış şehrin GPS koordinatlarını devralabilir.

5. **`src/event_segmenter.py` (`segment_photo_moments`, `segment_trip_episodes`):**
   - `segment_photo_moments()` (satır 20–98) fotoğrafları `(taken_at_ms, media_key)` ile sıralar; PhotoTOC uyarlamalı log-boşluk eşiği (`k_factor=17.0`, `min_split_seconds=900.0`, `max_keep_seconds=21600.0`) ve `max_spatial_jump_km=2.0` ile anları (`MOM_xxxx`) böler.
   - **Kritik Kırılganlık:** Aynı gezideki bir DSLR veya arkadaş telefonu +2 saat kayık olduğunda, iki cihazın kareleri zaman çizelgesinde birbirine karışır (*interleaving*). Konumlar farklı noktalara sıçradığı için `haversine_km > 2.0` koşulu sürekli tetiklenir ve tek bir gezi anı onlarca sahte `MOM_xxxx` parçasına bölünür.

6. **`src/clustering.py` (`apply_session_smoothing`, satır 35–95):**
   - `apply_session_smoothing()` `max_gap_minutes=45` ve `max_distance_meters=500.0` pencereleriyle `unassigned_review` karelerini oturumun baskın albümüne yumuşatır. Saat kayması olan kareler 45 dakikalık pencerenin dışına düşer ve oturum yumuşatmasından yararlanamaz.

---

## 4. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 — Acil / Yüksek Etki, Düşük Risk (Temel Normalizasyon)

1. **Dosya Adı Zaman Damgası Ayrıştırmada UTC vs. Yerel Saat Ayrımı (`src/metadata_utils.py`, `src/database.py`):**
   - `parse_date_from_filename()` fonksiyonuna dosya adı öneki sınıflandırması eklenmelidir:
     - `PXL_` (Pixel) $\rightarrow$ **UTC** olarak parse et.
     - `20\d{6}_HHMMSS`, `IMG_YYYYMMDD_HHMMSS`, `Screenshot_`, `signal-`, `WhatsApp Image` $\rightarrow$ **yerel duvar saati** olarak işaretle ve fotoğrafın `timezone_offset_ms` değeri (veya GPS'ten `timezonefinder` ile çözülen ofset, o da yoksa `home_base.dominant_tz_offset_ms`) çıkarılarak UTC `taken_at_ms` değerine dönüştür.
     - `IMG-YYYYMMDD-WAxxxx` (saatsiz WhatsApp) $\rightarrow$ `00:00:00 UTC` yerine aynı günkü `WA` sıra numarasını (`seq`) koruyan bir belirsizlik bayrağı (`ts_precision = 'date_only'`) ile işaretle; böylece `segment_photo_moments` içinde sahte gece yarısı sıçramaları önlenir.
2. **GPS Tabanlı Çevrimdışı Eksik `timezone_offset_ms` Doldurma (`src/geo_intelligence.py` + `timezonefinder`):**
   - `timezone_offset_ms IS NULL` olan ancak `(geo_lat, geo_lon)` ve `taken_at_ms` değerine sahip fotoğraflar için `timezonefinder` + `zoneinfo.ZoneInfo` ile tarihsel DST dahil gerçek UTC ofsetini hesaplayıp doldur (`tz_inferred = 1`).
   - Bu adım `infer_home_bases()` ve `classify_mobility_state()` doğruluğunu doğrudan artırır.

### P1 — Orta Vadeli / Yüksek Değer (Çoklu Cihaz Hizalama ve Güneş Doğrulaması)

3. **Güneş Yüksekliği (*Solar Elevation*) Tabanlı Büyük Saat Hatası Dedektörü (Yeni Modül: `src/temporal_repair.py`):**
   - `(geo_lat, geo_lon)` ve `taken_at_ms` bulunan her fotoğraf için `astral` (veya hafif NREL/NOAA SPA formülü) ile güneş yüksekliği $\alpha_\odot$ hesapla.
   - `thumb_path` üzerinden ortalama parlaklık ($Y$) ve `vision_analyses` tablosundaki bağlam (`primary_domain` / `visual_summary`) ile çapraz kontrol yap:
     - Dış mekân parlak/gündüz görüntüsü + $\alpha_\odot < -12^\circ$ (veya gece görüntüsü + $\alpha_\odot > +15^\circ$) tespit edildiğinde **gross clock error** adayı olarak işaretle.
     - $\Delta t \in \{\pm 12\text{h}\}$ (AM/PM tersliği) ve $\pm 1\text{h} \dots \pm 12\text{h}$ saat dilimi kaymalarını test ederek en tutarlı ofseti öner ve `clock_repair_audit` günlüğüne kaydet (otomatik uygulamadan önce güven eşiği $\ge 3$ tutarlı fotoğraf).
4. **Görsel Benzerlik + RANSAC Tabanlı Çoklu Kamera Ofset Hizalama (`src/temporal_repair.py`):**
   - Aynı seyahat epizodunda (`TRIP_xxxx`) veya aynı şehirde (`geo_city`) farklı kaynak/cihazlardan gelen fotoğraflar arasında:
     - `vision_analyses.embedding_blob` kosinüs benzerliği ($\ge 0.85$) veya `phash` yakınlığı ile çapraz cihaz eşleşmeleri (*visual anchors*) üret.
     - Referans akış (genellikle GPS + `timezone_offset_ms` sahibi birincil telefon) ile ikincil akış (DSLR/arkadaş/WhatsApp) arasındaki $\Delta t$ farkları üzerinde **1D RANSAC** çalıştır.
     - En az $N \ge 3$ tutarlı *inlier* bulan ve saat dilimi/saat kayması hipotezini doğrulayan $\hat{b}$ ofsetini `clock_offset_ms` olarak uygula; ham `taken_at_ms` değerini koruyarak `effective_taken_at_ms` üzerinden `segment_photo_moments()` ve `apply_session_smoothing()` çalıştır.

### P2 — İleri Düzey / Tam Hassasiyet

5. **Uzun Gezilerde Afin Sürüklenme (*Clock Skew*) Modeli ($t' = a \cdot t + b$):**
   - 7 günden uzun çoklu kamera gezilerinde, gezi başı ve sonundaki görsel çapalar arasında $> 60\text{ sn}$ fark gözlenirse yalnızca sabit ofset $b$ yerine doğrusal sürüklenme katsayısı $a$ kestirimi uygula.
6. **EXIF `BrightnessValue` / `ExposureTime` / `ISO` Zenginleştirmesi:**
   - Yerel dosya veya tam EXIF erişimi olan senaryolarda `ExposureTime`, `ISO`, `FNumber` ve `BrightnessValue` alanlarından APEX Exposure Value (EV) hesaplayarak iç mekân flaşlı çekimleri dış mekân gün ışığından ayır ve güneş yüksekliği doğrulamasının yanlış pozitif oranını sıfıra yaklaştır.

---

## 5. Kaynaklar ve Referanslar

| Başlık / Kaynak | Tür | Odak Konusu | URL |
| :--- | :--- | :--- | :--- |
| **Visual Sync: Multi-Camera Synchronization via Cross-View Object Motion** (Liu et al., NeurIPS 2025) | Akademik Makale (`arXiv`) | Çoklu kamera zaman ofseti ve epipolar geometri tabanlı senkronizasyon | https://arxiv.org/abs/2512.02017 |
| **PhotoTOC: Automatic Clustering for Browsing Personal Photographs** (Platt, Czerwinski, Field, MSR-TR-2002-17) | Akademik Rapor (Microsoft Research) | Zaman boşluğu uyarlamalı olay bölümleme ve görsel kümeleme | https://www.microsoft.com/en-us/research/publication/phototoc-automatic-clustering-for-browsing-personal-photographs/ |
| **Solar Position Algorithm for Solar Radiation Applications** (Reda & Andreas, *Solar Energy* 2004 / NREL) | Akademik Makale / Teknik Rapor | Yüksek hassasiyetli güneş yüksekliği ve azimut hesabı (NREL SPA) | https://doi.org/10.1016/j.solener.2003.12.003 |
| **NREL SPA OSTI Bibliographic Record** (Reda & Andreas, NREL/TP-560-34302) | Teknik Rapor (DOI) | SPA referans uygulaması ve doğrulama | https://doi.org/10.2172/15003974 |
| **ExifTool EXIF Tag Names (`DateTimeOriginal`, `OffsetTimeOriginal`, `TimeZoneOffset`)** | Teknik Dokümantasyon | EXIF 2.31 saat dilimi etiketleri ve uyumluluk | https://exiftool.org/TagNames/EXIF.html |
| **ExifTool Date/Time Shift Module (`Shift.html`)** | Teknik Dokümantasyon | Yerel saat vs. saat dilimi kaydırma semantiği | https://exiftool.org/Shift.html |
| **Immich Documentation — Environment Variables (`TZ`)** | Açık Kaynak Dokümantasyon | Eksik `OffsetTimeOriginal` durumunda sunucu `TZ` geri dönüş davranışı | https://immich.app/docs/install/environment-variables |
| **timezonefinder (PyPI / GitHub)** | Python Kütüphanesi | GPS `(lat, lon)` koordinatlarından çevrimdışı IANA saat dilimi bulma | https://github.com/jannikmi/timezonefinder |
| **astral (sffjunkie/astral)** | Python Kütüphanesi | Gün doğumu, gün batımı, alacakaranlık ve güneş yüksekliği hesabı | https://github.com/sffjunkie/astral |
| **pysolar (pingswept/pysolar)** | Python Kütüphanesi | UTC zaman damgası ile güneş yüksekliği ve ışınım hesabı | https://github.com/pingswept/pysolar |
| **osint-ai / Photo Verification Module** | Açık Kaynak Rehber | Güneş açısı, gölge ve aydınlık tutarlılığı ile zaman damgası doğrulama | https://github.com/osint-ai/docs/blob/main/modules/photo-verification.md |
| **solarpositioning (klausbrunner/solarpositioning)** | Açık Kaynak Kütüphane | NREL SPA ve Grena3 güneş konumu algoritmaları | https://github.com/klausbrunner/solarpositioning |
