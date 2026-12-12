# Domain 33: Takvim Bağlamı Çapraz Referanslama ve Yaşam Tarzı Taksonomisi

> **Kapsam:** Bu bilgi tabanı notu, kişisel fotoğraf arşivlerinde üç tamamlayıcı sinyalin birleştirilmesini inceler: (1) yerel takvim (`.ics` / RFC 5545) ve e-posta seyahat/etkinlik onaylarının (Schema.org Reservation / KItinerary) gizlilik-öncelikli (PII maskeli) çapraz referanslanması ile kesin etkinlik ve konferans albümü adlandırma; (2) Food-101, Food2K ve Nutrition5k görsel mutfak/tabak taksonomilerinin OpenStreetMap ve Overture Maps Places POI'larıyla eşleştirilerek yemek fotoğrafçılığı ile seyahat yeme-içme anılarının ayrıştırılması; (3) grup duygusu (EMOTIC, AffectNet, DFEW, GroupEmoW), duygu yörüngesi (mood trajectory) ve doğal-vs-pozlu (candid vs. posed) sınıflandırması ile duygusal doruk noktasına dayalı öne çıkan kare seçimi.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Takvim (iCalendar RFC 5545 / `.ics`) ve E-posta / Seyahat Planı Çapraz Referanslama ile Kesin Etkinlik Adlandırma

Görsel içerik ve EXIF GPS verisi tek başına bir fotoğrafın "hangi konferans, seminer, konser veya özel toplantı" sırasında çekildiğini çoğu zaman söyleyemez. Örneğin bir konferans salonu fotoğrafı görsel olarak yalnızca `campus_work` veya `slide_board` olarak görünürken, kullanıcının yerel takvimindeki `VEVENT` kaydı bu anın tam adını (ör. *"FOSDEM"* veya *"Annual Architecture Summit"*) taşır.

* **iCalendar (RFC 5545) Veri Modeli ve Zaman Sınırları:**
  RFC 5545 standardı, takvim etkinliklerini `VEVENT` bileşenleri içinde tanımlar. Temel özellikler arasında kapsayıcı başlangıç zamanı `DTSTART`, kapsayıcı olmayan bitiş zamanı `DTEND` (veya `DURATION`), etkinlik başlığı `SUMMARY`, mekan metni `LOCATION`, coğrafi koordinat `GEO` (`lat;lon`), yineleme kuralı `RRULE` ve katılımcı/organizatör alanları (`ATTENDEE`, `ORGANIZER`) yer alır.
  - **Tam Gün (All-Day) ve Saatlik Etkinlik Farkı:** `DTSTART;VALUE=DATE` formatındaki tam gün etkinliklerde `DTEND` yoksa süre 1 gün kabul edilir; `DATE-TIME` formatında ise saat dilimi (`TZID` veya UTC `Z` soneki) fotoğraftaki `taken_at_ms` (UTC milisaniye) ile hizalanmadan önce mutlaka normalize edilmelidir.
  - **Python Ekosistemi:** `icalendar` paketi `.ics` dosyalarını `Calendar.from_ical()` ile ayrıştırır ve `component.decoded("dtstart")` üzerinden Python `datetime`/`date` nesneleri üretir. Tekrarlayan etkinliklerin (`RRULE`, `RDATE`, `EXDATE`) belirli bir tarih aralığına açılması için `recurring-ical-events` gibi genişleticiler kullanılır.

* **E-posta ve Seyahat Planı (Itinerary) Yapısal Çıkarımı:**
  Takvimde bulunmayan uçuş, otel, tren ve biletli etkinlik bilgileri genellikle onay e-postalarında gömülüdür:
  - **Schema.org İşaretlemeleri:** Gmail ve modern e-posta istemcileri, HTML e-postalar içindeki JSON-LD veya Microdata formatındaki `FlightReservation`, `LodgingReservation` (otel), `EventReservation` (konser/konferans) ve `FoodEstablishmentReservation` (restoran) şemalarını kullanır.
  - **Açık Kaynak Çok Katmanlı Çıkarım (KItinerary Yaklaşımı):** Volker Krause tarafından geliştirilen KDE Itinerary (`KItinerary`) mimarisi, e-posta/bilet verisini üç katmanda çıkarır: (1) yapılandırılmış Schema.org JSON-LD/Microdata, (2) IATA uçuş/tren biniş kartı barkodları (Aztec/QR/PDF417), (3) sağlayıcıya özel şablon/regex çıkarıcıları ve ardından Wikidata/OSM ile havalimanı/istasyon kodu zenginleştirmesi. Literatürde, şablonlu rezervasyon e-postalarından seyahat varlıklarının çıkarımı için HMM tabanlı Adlandırılmış Varlık Tanıma (NER) yaklaşımları da önerilmiştir (ACL RANLP 2017).

* **Zamansal-Mekansal Eşleştirme (`taken_at_ms` & `geo_city`):**
  Fotoğraf kümeleri ile takvim/seyahat kayıtları eşleştirilirken katı bir aralık yerine **tamponlu zaman penceresi** (ör. `DTSTART - 30 dk` ile `DTEND + 45 dk`, konferans/seyahat günleri için tam gün kapsama) ve **mekansal tutarlılık** kullanılmalıdır:
  - `VEVENT.GEO` mevcutsa Haversine mesafesi (`<= 2.0 km`), yoksa `VEVENT.LOCATION` ile fotoğrafın `geo_city` / `geo_country_name` alanları arasında bulanık metin veya token örtüşmesi aranır.
  - Aynı zaman diliminde çakışan etkinliklerde `TRANSP:TRANSPARENT` (hatırlatıcı/engellemez) kayıtlar `OPAQUE` (gerçek meşguliyet) kayıtlara göre daha düşük öncelik alır.

* **LLM Öncesi PII Maskeleme (Attendee & Organizer Redaction):**
  Takvim `SUMMARY`, `DESCRIPTION` ve `ATTENDEE` alanları üçüncü taraf e-posta adresleri (`MAILTO:user@example.com`), tam kişi adları (`CN`), telefon numaraları ve gizli video konferans katılım bağlantıları (`hangoutLink`, `conferenceData`, Zoom/Meet/Teams URL'leri) içerir. Bulut tabanlı bir LLM'e albüm adlandırma bağlamı gönderilmeden önce şu katmanlı gizlilik koruması uygulanmalıdır:
  1. **Şema Düzeyinde Alan Düşürme (Allowlist):** `ATTENDEE`, `ORGANIZER`, `UID`, `conferenceData` ve `hangoutLink` alanları LLM payload'una hiç alınmaz; yalnızca temizlenmiş `SUMMARY`, genel `LOCATION` (oda/bina/şehir) ve tarih aralığı geçirilir.
  2. **Serbest Metin Temizleme ve Pseudonymization:** `SUMMARY` veya `DESCRIPTION` içinde geçebilecek `"1:1 with Jane Roe"` gibi kişi adları, e-postalar, telefon numaraları ve toplantı URL'leri Microsoft Presidio (regex + checksum + spaCy NER) veya yerel gizlilik filtreleri (örn. OpenAI Privacy Filter, GLiNER) ile `<PERSON_1>`, `<EMAIL_1>` gibi tip-koruyucu yer tutucularla değiştirilir. Eşleştirmeden önce Unicode NFKC normalizasyonu yapılarak görünmez karakter atlatmaları engellenir.

---

### 1.2 Mutfak, Tabak ve Kafe/Restoran Tanıma ile Seyahat Yeme-İçme Alt Koleksiyonları

Kişisel fotoğraf kütüphanelerinde yemek fotoğrafları iki farklı kullanıcı niyetini temsil eder: (a) evde veya günlük rutinde çekilen **yemek/tarif/beslenme fotoğrafçılığı** (`home_daily` / `food_cafe`) ve (b) bir gezi sırasında gidilen özel bir mekanı temsil eden **seyahat yeme-içme anıları** (`travel_destination` + `food_cafe`).

* **Görsel Mutfak ve Tabak Tanıma Veri Setleri ve Modelleri:**
  - **Food-101 (Bossard vd., ECCV 2014):** 101 yemek kategorisinde 101.000 görüntü sunar; eğitim setindeki gürültüye rağmen süperpiksel tabanlı bileşen madenciliği ve CNN/ViT tabanlı yemek sınıflandırması için temel kıyaslama (benchmark) standardıdır.
  - **Food2K (Min vd., IEEE TPAMI 2023):** 2.000 kategori ve 1 milyondan fazla görselle ince taneli (fine-grained) yemek tanımayı bir üst ölçeğe taşır; *Progressive Region Enhancement Network (PRENet)* ve Vision Transformer (ViT) mimarileriyle yerel bileşen özelliklerini çok ölçekli bağlamla birleştirir.
  - **Nutrition5k (Thames vd., CVPR 2021) & FoodSeg103/154 (Wu vd., ACM MM 2021):** Nutrition5k, 5.000 tabak için RGB-D derinlik, kütle ve makro besin etiketleri sunarken; FoodSeg103/154, 154 malzeme sınıfı için piksel düzeyinde segmentasyon ve ReLeM çok kipli ön-eğitim sağlar.
  - **VLM Yemek/Kafe Taksonomisi:** Tekil tabak sınıflandırması (ör. *ramen*, *croissant*) ötesinde, Vision-Language Modeller (VLM) sahnenin **mekan/sunum bağlamını** da ayırt edebilir: *espresso/latte art + kafe masası*, *sokak yemeği tezgahı*, *fine-dining tabak sunumu*, *ev yapımı mutfak tezgahı* veya *kahvaltı sofrası*.

* **Eş Zamanlı Tabak + Restoran Tanıma ve POI Eşleştirme (OSM & Overture Maps):**
  Akademik literatürde *"Where and What to Eat"* (PCM 2016) yaklaşımı, tabak görseli ile restoran kimliğinin çok görevli (multi-task) öğrenmede birbirini güçlendirdiğini göstermiştir. Kişisel fotoğraf arşivlerinde ise GPS koordinatı ile açık harita POI veritabanları birleştirilebilir:
  - **OpenStreetMap (OSM):** `amenity=restaurant`, `amenity=cafe`, `amenity=bar`, `amenity=fast_food` etiketleri ve bunları tamamlayan `cuisine=*` (örn. `italian`, `japanese`, `turkish`) ile `diet:*` anahtarları, fotoğrafın çekildiği noktadaki mekan türünü belirler.
  - **Overture Maps Places (Schema v2.0.0):** 64 milyondan fazla POI içeren Overture Places şeması, 2.300'den fazla kategoriyi 6 seviyeye kadar `taxonomy.hierarchy` içinde sunar ve LLM/harita uygulamaları için bilişsel olarak temel düzeyde ~280-300 etiketlik `basic_category` (`restaurant`, `cafe`, `casual_eatery`, `bar`) sağlar. Ayrıca `confidence` (0–1 arası varlık güven skoru) ve `operating_status` alanları sayesinde kapalı/hayalet mekan gürültüsü filtrelenir.

* **Yemek Fotoğrafçılığı vs. Seyahat Yeme-İçme Anısı Ayrımı:**
  İki koleksiyon türünü ayırmak için çok sinyalli bir karar kuralı kullanılır:
  1. `mobility_state` ∈ `{domestic_trip, international_trip}` VE yakın çevrede (`<= 100 m`, `confidence >= 0.7`) doğrulanmış bir restoran/kafe POI'si varsa → **Seyahat Yeme-İçme Alt Koleksiyonu** (ör. *"Kyoto Cafe & Ramen Stops"*, *"Rome Trattorias"*).
  2. `mobility_state == home_city` VEYA ev içi koordinat/POI yokluğu VEYA arka planda insan/masa sosyalliği yoksa (`social_context == none`) → **Günlük Mutfak / Yemek Fotoğrafçılığı** (ör. *"Home Cooking & Baking"* veya tekil tarif/ürün referansı).
  3. Masa başında `couple` / `friends_group` / `family_gathering` varsa ve POI `cafe`/`restaurant` ise, sahne yalnızca yemek fotoğrafı değil **sosyal buluşma** anısıdır.

---

### 1.3 Grup Duygusu, Duygu Yörüngesi (Mood Trajectory) ve Doğal-vs-Pozlu (Candid vs. Posed) Sınıflandırma

Gezi ve kutlama albümlerinde yüzlerce kare arasından hem albümün duygusal tonunu anlamak hem de en anlamlı kapak/özet karelerini seçmek için hesaplamalı duygulanım (affective computing) teknikleri kullanılır.

* **Bireysel ve Bağlam Tabanlı Duygu Veri Setleri:**
  - **AffectNet (Mollahosseini vd., IEEE TAFFC 2017/2019):** 1 milyondan fazla doğal ("in-the-wild") yüz görseli içerir; hem 7 ayrık duygu kategorisini hem de sürekli **Valence** (olumlu–olumsuz) ve **Arousal** (uyarılma/enerji) boyutlarını modeller.
  - **EMOTIC (Kosti vd., IEEE TPAMI 2020):** Yüz ifadesi tek başına yeterli olmadığında **sahne bağlamını ve vücut duruşunu** birleştirir; 18.316 görselde 26 ayrık duygu kategorisi ve sürekli **Valence–Arousal–Dominance (VAD)** değerleri sunar.
  - **DFEW (Jiang vd., ACM MM 2020):** 16.372 video klibiyle doğal ortamdaki dinamik yüz ifadelerini (*Dynamic Facial Expression in the Wild*) ve EC-STFL uzay-zamansal özellik öğrenimini tanımlar; kısa video klipleri veya seri (burst) çekimler için referanstır.

* **Grup Duygusu (Group Emotion Recognition - GER) ve Alt Grup Analizi:**
  - **Temel Veri Setleri:** **HAPPEI** (3.134 görsel, 6 mutluluk yoğunluğu seviyesi), **Group Affect Database / GAFF 2.0–3.0** (17.172 görsele kadar pozitif/nötr/negatif grup duygusu, EmotiW GReco yarışmaları) ve **GroupEmoW** (15.894 sosyal etkinlik görseli).
  - **Çok Akışlı Füzyon (Scene + Faces + Objects):** Khan vd. (WACV 2021, *CARAN*) ve EmotiW çalışmaları, grup duygusunu yalnızca yüzlerin ortalamasıyla değil; **yüz ifadeleri (bottom-up)** + **sahne bağlamı (top-down)** + **nesne ipuçları** (ör. doğum günü pastası, sahne ışıkları, pankart) füzyonu ile modelleyerek GroupEmoW üzerinde %90,18 doğruluk elde etmiştir.
  - **Duygusal Alt Gruplar (Veltmeijer vd., IJCAI 2022):** Kalabalık veya geniş kutlama karelerinde tüm grup tek bir duyguya indirgenemez. Yüz konumu, bakış yönü (gaze direction), yüz boyutu ve bireysel duygu özelliklerinin hiyerarşik kümelemesi ile aynı kare içindeki farklı duygusal alt gruplar (ör. arka planda nötr kalabalık, ön planda neşeli arkadaş grubu) ayrıştırılabilir.

* **Doğal (Candid) vs. Pozlu (Posed) İfade ve Çekim İpuçları:**
  - **FACS / Duchenne Gülüşü Ayrımı:** Pfister vd. (ICCVW 2011) ve Bogodistov & Dost tabanlı FACS analizleri, **doğal (spontaneous) gülümsemenin** ağız köşesini çeken `AU12` (zygomaticus major) ile birlikte göz çevresini kırıştıran `AU6` (orbicularis oculi) içerdiğini, **pozlu (posed) gülümsemenin** ise çoğunlukla `AU6` olmadan `AU12 + AU25` ile sınırlı kaldığını ve yüz asimetrisi/zamanlama farkları gösterdiğini ortaya koyar.
  - **Pozlama ve Bakış İpuçları:** Doğal anlarda bakış yönü (gaze) kameraya değil etkileşimdeki kişiye veya nesneye dönüktür; baş pozu (yaw/pitch) çeşitlilik gösterir ve kişiler arası uzamsal yerleşim simetrik "kamera dizilimi" yerine organik bir aksiyon içindedir. Literatürdeki son denetimler (2025), AffectNet (%46,5) ve RAF-DB (%35,3) gibi "in-the-wild" veri setlerinde bile pozlu kare oranının yüksek olduğunu, bu nedenle doğal/pozlu ayrımının açıkça modellenmesi gerektiğini göstermektedir.

* **Duygu Yörüngesi (Mood Trajectory) ve Duygusal Doruk Noktasına Göre Öne Çıkan Kare Seçimi:**
  Bir gezi (`TRIP_xxxx`) veya kutlama (`event_celebration`) boyunca kronolojik `taken_at_ms` sırasıyla hesaplanan Valence/Arousal ve grup mutluluk yoğunluğu eğrisi bir **duygu yörüngesi** oluşturur. Patent ve akademik albüm özetleme literatürü (ör. *Learning Prototypical Event Structure from Photo Albums*, ACL 2016; US20180137392A1), kapak ve özet kare seçiminde üç kriteri birleştirir:
  1. **Duygusal Doruk (Emotional Peak):** Yüksek pozitif Valence + yüksek Arousal (ör. pasta kesimi, zirveye ulaşma, kahkaha anı) ve doğal (`candid`) ifade bonusu.
  2. **Kişi Yakınlığı (Affinity Score):** Albümde sık görünen çekirdek kişi/aile kümelerinin karede yer alması.
  3. **Olay Kapsamı (Event Coverage):** PhotoTOC mikro-anları (`MOM_xxxx`) arasında her alt olaydan en yüksek skorlu tekil temsilcinin seçilerek tekrarın önlenmesi.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut Google Photos AI Organizer boru hattı (`src/vision_analyzer.py`, `src/event_segmenter.py`, `src/cluster_planner.py`) bu üç araştırma alanını doğrudan besleyebilecek yapısal temellere sahiptir:

1. **Taksonomi ve Sosyal Bağlam (`src/vision_analyzer.py`):**
   - `_VISION_SYSTEM_INSTRUCTION` ve `_VISION_SYSTEM_INSTRUCTION_EN` halihazırda her kare için `primary_domain` (`travel`, `campus_work`, `celebration`, `food_cafe`, `social_family`, `utility_noise` vb.) ve `social_context` (`none`, `selfie`, `solo_portrait`, `couple`, `friends_group`, `family_gathering`, `ceremony_crowd`, `pet`) alanlarını çıkarır.
   - Bu alanlar, takvimdeki iş/konferans etkinliklerini (`campus_work` + takvim `SUMMARY`) gerçek gezi/kutlamalardan (`travel`, `celebration`) ayırmak ve yeme-içme karelerinde (`food_cafe`) sosyal masa buluşmalarını (`friends_group`, `family_gathering`) tekil tabak çekimlerinden (`none`) ayırmak için doğrudan hazırdır.

2. **Olay Segmentasyonu ve 4 Albüm Arketipi (`src/event_segmenter.py`):**
   - `segment_photo_moments` (PhotoTOC uyarlamalı log-gap + `max_spatial_jump_km=2.0` + WhatsApp seri kontrolü) fotoğrafları `MOM_0001`..`MOM_xxxx` mikro-anlarına böler. Bu mikro-anlar, duygu yörüngesi ve olay kapsamı bazlı öne çıkan kare seçiminde doğal birimlerdir.
   - `segment_trip_episodes` `domestic_trip` ve `international_trip` karelerini `TRIP_0001`..`TRIP_xxxx` bölümlerine birleştirir; `dominant_city`, `country_name`, `span_days` üretir.
   - `infer_cluster_archetype` aday kümeleri 4 arketipe ayırır: `travel_destination`, `people_pets`, `event_celebration` ve `ongoing_theme`. Takvim çapraz referansı özellikle `event_celebration` ve konferans/iş gezisi (`travel_destination` + `campus_work`) kümelerinin adlandırılmasını keskinleştirir.

3. **Küme Planlama ve Tarihsiz Adlandırma Kuralı (`src/cluster_planner.py`):**
   - `src/cluster_planner.py` küme özetlerini (`archetype`, `primary_domain`, `social_context`, `dominant_trip_city`, `visual_summary`) toplayarak Gemini ile tarihsiz çatı albüm başlıkları üretir ve `src/safety.py` üzerinden tarih/yıl tokenlarını (`strip_date_tokens`) temizler.
   - **Kritik Uyum Notu:** Takvimden gelen `SUMMARY` metinleri sıklıkla yıl veya tarih içerir (ör. *"PyCon 2025"* veya *"Summit - Oct 14"*). Bu metinler adlandırma ipucuna dönüştürülürken tarih tokenlarından arındırılmalı ve `ATTENDEE` PII maskelemesinden geçirilmelidir.

---

## 3. P0 / P1 / P2 Uygulama Önerileri

| Öncelik | Modül / Alan | Önerilen Geliştirme | Beklenen Etki |
| :--- | :--- | :--- | :--- |
| **P0** | `src/calendar_context.py` (Yeni) + `src/cluster_planner.py` | Yerel `.ics` dosyalarını `icalendar` (+ `recurring-ical-events`) ile ayrıştıran hafif bir eşleştirici ekle. `taken_at_ms` ile `DTSTART`/`DTEND` (+/- 30 dk tampon, TZ normalize) ve `LOCATION`/`GEO` ile `geo_city` eşleşmesi kur. LLM'e göndermeden önce `ATTENDEE`/`ORGANIZER`/URL alanlarını düşür ve `SUMMARY` içindeki kişi adları/e-postalar için regex + NER tabanlı PII maskeleme (`<PERSON>`) ile tarih temizleme (`strip_date_tokens`) uygula. | Konferans, konser, düğün ve iş etkinliklerinin genel başlıklar yerine gerçek etkinlik adıyla adlandırılması; sıfır PII sızıntısı. |
| **P1** | `src/geo_intelligence.py` + `src/event_segmenter.py` | `food_cafe` domainine sahip kümelerde Overture Maps `basic_category` (`restaurant`, `cafe`, `casual_eatery`, `bar`) veya OSM `amenity=restaurant\|cafe` + `cuisine=*` POI eşleşmesi ekle. `mobility_state` (`trip` vs `home_city`) ve `social_context` sinyalleriyle **Seyahat Yeme-İçme Alt Koleksiyonu** vs **Günlük Mutfak/Yemek** ayrımını otomatikleştir. | Seyahat albümlerinde şehir/mutfak odaklı yeme-içme alt albümleri oluşturma; evdeki yemek/tarif karelerinin gezi albümlerine karışmasını önleme. |
| **P1** | `src/vision_analyzer.py` + `src/models.py` | `GridCellAnalysis` şemasına isteğe bağlı, düşük maliyetli iki öznitelik ekle: `mood_valence` (`positive \| neutral \| tense`) ve `pose_style` (`candid \| posed \| mixed \| na`). Çok yüzlü karelerde bakış yönü ve Duchenne gülüşü ipuçlarını VLM prompt'una dahil et. | Kutlama ve gezi albümlerinde doğal anıların pozlu grup çekimlerinden ayrılması. |
| **P2** | `src/preview_report.py` + `src/cluster_planner.py` | Her `TRIP_xxxx` ve `event_celebration` kümesi için `MOM_xxxx` mikro-anları üzerinden duygu yörüngesi (mood trajectory) çıkar. Kapak ve özet kare seçiminde **duygusal doruk (`positive` + `candid`) + çekirdek kişi yakınlığı + mikro-an çeşitliliği** skorunu kullan. | Önizleme raporunda ve albüm kapaklarında en yüksek anı değerine sahip karelerin otomatik öne çıkarılması. |
| **P2** | `src/itinerary_parser.py` (Yeni) | Kullanıcının yerel olarak dışa aktardığı `.eml`/`.mbox` e-postalarından yalnızca `application/ld+json` (`FlightReservation`, `LodgingReservation`, `EventReservation`) bloklarını yerel olarak ayrıştırıp gezi aralıklarını (`segment_trip_episodes`) ve uçuş/otel şehirlerini doğrula. | GPS eksikliği olan eski veya kamera-içi fotoğrafların doğru gezi bölümüne bağlanması. |

---

## 4. Kaynaklar ve Referanslar

| Kategori | Başlık / Standart / Veri Seti | URL |
| :--- | :--- | :--- |
| **Takvim / iCalendar** | RFC 5545: Internet Calendaring and Scheduling Core Object Specification (iCalendar) | https://www.ietf.org/rfc/rfc5545.html |
| **Takvim / iCalendar** | iCalendar.org — 3.6.1. Event Component (VEVENT) & 3.8.1.7 Location | https://icalendar.org/iCalendar-RFC-5545/3-6-1-event-component.html |
| **Takvim / Python** | `icalendar` Python Library Documentation (`icalendar.cal.event`) | https://icalendar.readthedocs.io/en/stable/reference/api/icalendar.cal.event.html |
| **E-posta / Seyahat Planı** | Google Developers — Gmail Schema.org Markup Overview (Flight, Hotel, Event, Restaurant) | https://developers.google.com/workspace/gmail/markup/overview |
| **E-posta / Seyahat Planı** | Google Developers — FlightReservation & EventReservation Schema Reference | https://developers.google.com/gmail/markup/reference/flight-reservation |
| **E-posta / Seyahat Planı** | Volker Krause — KDE Itinerary Data Extraction & FOSDEM 2024 Semantic Data Extraction | https://www.volkerkrause.eu/2018/09/01/kde-itinerary-data-extraction.html |
| **E-posta / NER** | Making Travel Smarter: Extracting Travel Information From Email Itineraries Using NER (ACL RANLP 2017) | https://aclanthology.org/R17-1047 |
| **PII Maskeleme** | Microsoft Presidio — Text Anonymization & PII Detection Documentation | https://microsoft.github.io/presidio/text_anonymization/ |
| **PII Maskeleme** | LBNL CBorg — Handling PII and Sensitive Data with LLMs (Presidio, OpenAI Privacy Filter) | http://cborg.lbl.gov/security_pii |
| **PII Maskeleme** | Policy Store — Redact Attendee PII and Meeting Links in Calendar Reads | https://github.com/dtwoai/policy-store/blob/main/apps/google-calendar/redact-attendee-pii/policy.md |
| **Mutfak / Yemek Tanıma** | Bossard et al. (ECCV 2014) — Food-101: Mining Discriminative Components with Random Forests | https://link.springer.com/chapter/10.1007/978-3-319-10599-4_29 |
| **Mutfak / Yemek Tanıma** | Min et al. (IEEE TPAMI 2023) — Large Scale Visual Food Recognition (Food2K) | https://www.computer.org/csdl/journal/tp/2023/08/10019590/1K2iu7pK60E |
| **Mutfak / Beslenme & Segmentasyon** | Thames et al. (CVPR 2021) — Nutrition5k: Towards Automatic Nutritional Understanding of Generic Food | https://openaccess.thecvf.com/content/CVPR2021/html/Thames_Nutrition5k_Towards_Automatic_Nutritional_Understanding_of_Generic_Food_CVPR_2021_paper.html |
| **Mutfak / Segmentasyon** | Wu et al. (ACM MM 2021) — A Large-Scale Benchmark for Food Image Segmentation (FoodSeg103/154) | https://dl.acm.org/doi/10.1145/3474085.3475201 |
| **Yemek + Restoran** | Where and What to Eat: Simultaneous Restaurant and Dish Recognition from Food Image (PCM 2016) | http://vipl.ict.ac.cn/publications/2016/conf/202212/P020221231316839741489.pdf |
| **Harita / POI Taksonomisi** | Overture Maps Foundation — Places Theme Guide & Basic Category / Taxonomy v2.0.0 | https://docs.overturemaps.org/guides/places |
| **Harita / POI Taksonomisi** | OpenStreetMap Wiki — Key:amenity (`restaurant`, `cafe`, `fast_food`, `cuisine`) | https://wiki.openstreetmap.org/wiki/Key:amenity?uselang=en |
| **Duygu Tanıma (Yüz & Bağlam)** | Mollahosseini et al. (IEEE TAFFC 2019) — AffectNet: A Database for Facial Expression, Valence, and Arousal | https://ieeexplore.ieee.org/document/8013713 |
| **Duygu Tanıma (Yüz & Bağlam)** | Kosti et al. (IEEE TPAMI 2020) — Context Based Emotion Recognition Using EMOTIC Dataset | https://www.computer.org/csdl/journal/tp/2020/11/08713881/1a31a5XvGCc |
| **Dinamik Duygu Tanıma** | Jiang et al. (ACM MM 2020) — DFEW: A Large-Scale Database for Recognizing Dynamic Facial Expressions in the Wild | https://dl.acm.org/doi/10.1145/3394171.3413620 |
| **Grup Duygusu** | Veltmeijer et al. (IEEE TAFFC 2023) — Automatic Emotion Recognition for Groups: A Review | https://ieeexplore.ieee.org/document/9376944 |
| **Grup Duygusu** | Khan et al. (WACV 2021) — Regional Attention Networks With Context-Aware Fusion for Group Emotion Recognition (GroupEmoW / GAFF 2.0) | https://openaccess.thecvf.com/content/WACV2021/papers/Khan_Regional_Attention_Networks_With_Context-Aware_Fusion_for_Group_Emotion_Recognition_WACV_2021_paper.pdf |
| **Grup Duygusu** | Veltmeijer et al. (IJCAI 2022) — Automatic Recognition of Emotional Subgroups in Images | https://ijcai.org/proceedings/2022/0190.pdf |
| **Doğal vs. Pozlu (SVP)** | Pfister et al. (ICCVW 2011) — Differentiating spontaneous from posed facial expressions within a generic FER framework | http://ieeexplore.ieee.org/document/6130343 |
| **Doğal vs. Pozlu (SVP)** | Frontiers in Psychology (2021) — Detection of Genuine and Posed Facial Expressions of Emotion: Databases and Methods | https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2020.580287/full |
| **Doğal vs. Pozlu Denetimi** | Auditing Facial Emotion Recognition Datasets for Posed Expressions and Racial Bias (arXiv 2025) | https://arxiv.org/html/2507.10755v1 |
| **Albüm Özetleme / Öne Çıkanlar** | ACL 2016 — Learning Prototypical Event Structure from Photo Albums | https://aclanthology.org/P16-1167.pdf |
| **Albüm Özetleme / Öne Çıkanlar** | USPTO US20180137392A1 — Visual Representations of Photo Albums (Cover & Highlight Photoset Selection) | https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/20180137392 |
