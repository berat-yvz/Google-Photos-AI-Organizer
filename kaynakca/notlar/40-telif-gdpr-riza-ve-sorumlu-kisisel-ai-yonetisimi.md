# Alan 40: Telif, GDPR, Rıza ve Sorumlu Kişisel AI Yönetişimi

Bu bilgi tabanı belgesi, kişisel fotoğraf kütüphanesi düzenleme sistemlerinde (özel olarak **Google Photos AI Organizer** mimarisinde) üç temel hukuki, etik ve teknik yönetişim eksenini inceler:

1. **GDPR Ev İçi Muafiyeti (Madde 2(2)(c)) ve Biyometrik Rıza Sınırları (Madde 9)** — yerel yüz kümeleme (`sync-people`) ile paylaşılan albümler / bulut LLM API'leri arasındaki hukuki geçiş noktaları.
2. **Yapay Zekâ Üretimi ve Kamera Çekimi Görsel Kökeni (Provenance)** — C2PA (*Coalition for Content Provenance and Authenticity*) / Content Credentials, JUMBF meta verisi, IPTC `DigitalSourceType` ve `c2pa-python` ile sentetik görsellerin gerçek anılardan ayrıştırılması.
3. **Sorumlu Kişisel Tarayıcı Oturumu Otomasyonu ve Hizmet Şartları (ToS) Etiği** — hız sınırlama (*rate-limiting*), `robots.txt` (RFC 9309), kullanıcı tarafından başlatılan tempo, tahribatsız (*non-destructive*) güvenlik garantileri ve kötüye kullanım kalıplarından kaçınma.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 GDPR Ev İçi Muafiyeti (Madde 2(2)(c)) ve Biyometrik Veri Sınırları (Madde 9)

#### Ev İçi Muafiyetinin Kapsamı ve CJEU İçtihatları
Genel Veri Koruma Tüzüğü (**GDPR**) **Madde 2(2)(c)** uyarınca Tüzük, *"gerçek bir kişi tarafından tamamen kişisel veya ev içi bir faaliyet kapsamında"* gerçekleştirilen kişisel veri işleme süreçlerine uygulanmaz. **Gerekçe 18 (Recital 18)** bu muafiyeti *"mesleki veya ticari bir faaliyetle bağlantısı olmayan"* faaliyetlerle sınırlar ve yazışma, adres defteri tutma veya bu kapsamda yürütülen sosyal ağ ve çevrimiçi etkinlikleri örnek gösterir.

Buna karşın Avrupa Birliği Adalet Divanı (**CJEU**), ev içi muafiyetini son derece **dar** yorumlamıştır:

* **C-101/01 (*Bodil Lindqvist*, 2003):** Kişisel bir internet sayfasında başkalarına ait kişisel verilerin yayımlanması, verileri *"belirsiz sayıda kişinin erişimine açtığı"* için tamamen kişisel/ev içi faaliyet kapsamı dışında bırakılmıştır.
* **C-212/13 (*Ryneš*, 2014):** Evin güvenliği için kurulan bir kamera sisteminin *kısmen dahi olsa kamusal alanı* (sokak/kaldırım) kaydetmesi hâlinde ev içi muafiyetin ortadan kalktığına hükmedilmiştir ("mekânsal mantık").
* **C-25/17 (*Jehovan todistajat*, 2018):** Muafiyetin uygulanmasını engelleyen iki temel ölçüt özetlenmiştir: (a) sınırsız sayıda kişiye erişim ve (b) kişinin özel alanının dışına, kamusal/topluluk alanına taşma. Ayrıca muafiyet yalnızca **gerçek kişiyi** korur; bu araçları sağlayan hizmet sağlayıcıları veya platformları kapsamaz.
* **C-345/17 (*Buivids*, 2019):** Çekilen bir videonun erişim kısıtlaması olmaksızın video paylaşım sitesinde yayımlanması ev içi muafiyet kapsamına girmez.

#### Fotoğraf vs. Biyometrik Veri Ayrımı (Madde 4(14) ve Madde 9)
Avrupa Veri Koruma Kurulu (**EDPB**) ve Birleşik Krallık **ICO** rehberlerine göre bir dijital fotoğrafın kendisi tek başına otomatik olarak özel nitelikli biyometrik veri sayılmaz:

* **GDPR Madde 4(14):** Biyometrik veri, *"bir gerçek kişinin benzersiz şekilde teşhis edilmesine imkân veren veya bunu doğrulayan, fiziksel, fizyolojik veya davranışsal özelliklerine ilişkin spesifik teknik işlemden kaynaklanan kişisel veriler"* olarak tanımlanır (ör. yüz görüntüleri).
* **EDPB Rehberi 3/2019 (Video Cihazları) & Görüş 11/2024:** Bir fotoğraftan yalnızca insan yüzü görünmesi Madde 9 kapsamına girmez; ancak fotoğrafa **spesifik teknik işlem** uygulanarak yüz özniteliklerinden dijital bir **biyometrik şablon (template)** çıkarılması ve bu şablonun **kişiyi benzersiz biçimde teşhis etme (1'e çok tanımlama / 1'e 1 doğrulama)** amacıyla kullanılması durumunda **Madde 9(1)** devreye girer.
* **EDPB Rehberi 05/2022 (Yüz Tanıma):** Bir fotoğrafın veri sahibi tarafından alenileştirilmiş olması, o fotoğraftan teknik yöntemlerle çıkarılan **biyometrik şablonun** da alenileştirildiği anlamına gelmez.
* **Açık Rıza Şartı (Madde 9(2)(a)):** Hollanda Veri Koruma Otoritesi (*Autoriteit Persoonsgegevens*) ve EDPB'ye göre biyometrik verilerin Madde 9(2)(a) kapsamında işlenebilmesi için özgürce verilmiş, belirli, bilgilendirilmiş ve **açık rıza** gerekir; rıza geri çekilebilmeli ve veri işleyen kimliği, saklama süresi ve alıcılar açıkça bildirilmelidir.

#### Kişisel Fotoğraf Düzenleyiciler İçin Hukuki Geçiş Sınırları

| İşlem Senaryosu | Hukuki Durum | Kritik Sınır |
| :--- | :--- | :--- |
| Kullanıcının kendi yerel cihazında salt-okunur yüz kümeleme ve albümleme yapması | **Madde 2(2)(c) Ev İçi Muafiyet** kapsamında kalır | Veriler yerel SQLite/cihaz içinde kalır, üçüncü taraflara veya kamuya açılmaz |
| Kişi adlarının (`display_name`) üçüncü taraf bulut LLM/Vision API'lerine gönderilmesi | **Muafiyet sınırı aşılabilir / Veri minimizasyonu riski** | Hizmet sağlayıcı (veri işleyen/kontrolör) devreye girer; gerçek kişi adlarının maskelenmesi veya gönderilmemesi gerekir |
| Paylaşılan albümlere (*Shared Albums*) otomatik yazma veya üçüncü kişilerle paylaşım | **Ev içi sınır dışına taşma riski** | Üçüncü kişilerin erişimine açılan albümlerde değişiklik yapmak diğer katılımcıların veri alanına müdahale eder |

---

### 1.2 Yapay Zekâ Üretimi ve Kamera Çekimi Görsel Kökeni (C2PA / Content Credentials)

#### C2PA Standardı, JUMBF Mimarisi ve Kriptografik Bağlama
**Coalition for Content Provenance and Authenticity (C2PA)** tarafından geliştirilen **Content Credentials** (güncel teknik spesifikasyon v2.5), dijital medya dosyalarının kökenini ve düzenleme geçmişini kurcalamaya karşı kanıtlanabilir (*tamper-evident*) biçimde kaydetmek için açık bir standart sunar:

* **JUMBF Serileştirme (ISO 19566-5:2023):** C2PA *Manifest Store* ve tekil *Manifest* yapıları, JPEG ve PNG dosyalarında **JUMBF (*JPEG Universal Metadata Box Format*)** blokları içine gömülür (JUMBF desteklemeyen formatlarda XMP veya harici URI olarak saklanabilir).
* **Bileşenler:**
  * **Assertion (Beyan):** Medyanın nasıl üretildiğine dair tekil iddia (ör. `c2pa.actions.v2`, `c2pa.ai-disclosure`, `c2pa.metadata`).
  * **Claim (İddia Paketi):** Beyanları özetleyen ve yayıncının güvenilir X.509 sertifikasıyla dijital olarak imzalanan kayıt.
  * **Hard Binding:** Piksel verisinin kriptografik özeti (ör. SHA-256); manifestin başka bir görsele taşınmasını veya sessizce değiştirilmesini engeller.
  * **Soft Binding:** Dosya kapsayıcısı veya meta verisi silinse bile (ör. sosyal medya yeniden kodlaması) görseli özgün kimlik bilgilerine bağlayan görünmez filigran (ör. Google **SynthID**).

> **Önemli Ayrım:** C2PA tek başına bir görseli "gerçek" veya "sahte" olarak sınıflandırmaz; **kaynağı doğrular** ve içerikte sonradan yetkisiz değişiklik yapılmadığını kanıtlar. Örneğin yapay zekâ ile üretilmiş bir görsel de geçerli bir C2PA imzası taşıyorsa "doğrulanmış kökenli sentetik içerik" olarak işaretlenir.

#### IPTC `DigitalSourceType` Değerleri ve AI vs. Kamera Ayrımı
C2PA manifestleri içinde **IPTC** (*International Press Telecommunications Council*) `DigitalSourceType` sözlüğü, gerçek kamera çekimleri ile yapay zekâ üretimlerini makine tarafından okunabilir biçimde ayırır:

* **Kamera Çekimi (Gerçek Anılar):**
  * `http://cv.iptc.org/newscodes/digitalsourcetype/digitalCapture` — Doğrudan dijital kamera/sensör yakalaması.
  * `http://cv.iptc.org/newscodes/digitalsourcetype/computationalCapture` — Akıllı telefonlarda çoklu kare birleştirme / HDR gibi üretken olmayan hesaplamalı fotoğrafçılık.
* **Yapay Zekâ Üretimi / Müdahalesi:**
  * `http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia` — Tamamen üretken AI (*Generative AI*) ile üretilmiş görsel.
  * `http://cv.iptc.org/newscodes/digitalsourcetype/compositeWithTrainedAlgorithmicMedia` — Gerçek fotoğrafın Generative Fill / Generative Expand gibi AI araçlarıyla birleştirilmiş veya değiştirilmiş hâli.

#### Ekosistem Durumu: Kameralar vs. AI Üreticileri
* **C2PA Destekli Kameralar ve Telefonlar:**
  * **Leica M11-P / M11-D / SL3-S:** Çekim anında donanım yongasıyla C2PA imzalama.
  * **Sony Alpha (A1, A9 III, A7S III, A7 IV):** *Camera Authenticity Solution* (ayrı lisans + donanım yazılımı güncellemesi ile).
  * **Canon EOS R1 & EOS R5 Mark II:** *Authenticity Imaging System* (haber ajansları için aktivasyonlu C2PA).
  * **Nikon Z6 III:** *Nikon Authenticity Service* (Nikon Imaging Cloud + güncel firmware).
  * **Google Pixel 10 Serisi:** Titan M2 donanım anahtarlarıyla varsayılan JPEG C2PA imzalama (C2PA Conformance *Assurance Level 2*) ve Google Photos'ta Content Credentials görüntüleme.
  * **Samsung Galaxy S25 Serisi:** Yalnızca Galaxy AI ile üretilen/düzenlenen görsellere C2PA ekler; standart kamera çekimlerine eklemez.
* **AI Görsel Üreticileri:**
  * **C2PA Gömülü:** OpenAI (ChatGPT Images / DALL·E 3), Google Gemini / Imagen (`Google Media Processing Services` imzasıyla), Adobe Firefly / Photoshop Generative Fill, Black Forest Labs **FLUX API** (resmi API çıktılarında JUMBF C2PA + `c2pa.actions`).
  * **C2PA Gömülü Değil / Sınırlı:** Midjourney (2026 itibarıyla standart çıktılarda C2PA manifesti yok), yerel/üçüncü parti barındırılan Stable Diffusion veya Flux türevleri. Ayrıca ekran görüntüsü (*screenshot*) alma veya çoğu sosyal medya platformuna yükleme JUMBF/EXIF bloğunu siler.

#### `c2pa-python` ile Programatik Doğrulama
Resmi `c2pa-python` paketi (`c2pa-rs` Rust çekirdeğinin Python bağlayıcısı, `pip install c2pa-python`), yerel ortamda ağ bağlantısı olmadan C2PA manifestlerini okuyup doğrulayabilir:

```python
from c2pa import Context, Reader, Settings

settings = Settings.from_dict({"verify": {"verify_cert_anchors": True}})
with Context(settings) as ctx:
    with Reader("ornek_gorsel.jpg", context=ctx) as reader:
        manifest_json = reader.json()
```

Çıktıdaki `validation_status` alanı imzanın bütünlüğünü, `assertions` dizisi ise `c2pa.actions` / `DigitalSourceType` değerlerini verir. Böylece AI üretimi bir görsel, kamera anısı albümlerinden ayrıştırılarak ayrı bir *"Yapay Zekâ ve Sentetik Görseller"* kategorisine yönlendirilebilir.

---

### 1.3 Sorumlu Kişisel Tarayıcı Oturumu Otomasyonu ve Hizmet Şartları (ToS) Etiği

#### Teknik Standartlar ve Hukuki Çerçeve
* **RFC 9309 (*Robots Exclusion Protocol*, 2022):** `robots.txt` dosyasının sözdizimini ve botların `User-agent`, `Allow`, `Disallow` kurallarına uyma biçimini tanımlar. RFC 9309 açıkça belirtir ki `robots.txt` **bir erişim yetkilendirme mekanizması değildir**; sunucu yükünü yönetmek ve indekslemeyi düzenlemek için gönüllü bir protokoldür. Akademik ampirik çalışmalar (ör. 130 bot üzerinde yapılan 40 günlük ölçüm), kısıtlayıcı kurallara uyumun seçici olduğunu ancak `Crawl-delay` gibi hız sınırlarına daha yüksek uyum gösterildiğini ortaya koymaktadır.
* **EDPB Rehberi 03/2026 (Üretken AI Bağlamında Web Kazıma):** Veri toplama araçlarının gereksiz hassas/konum/finansal verileri filtrelemesini ve `robots.txt`, `ai.txt`, kimlik doğrulama duvarları veya **CAPTCHA** gibi teknik koruma önlemleriyle erişimi açıkça yasaklayan kaynaklara saygı göstermesini öngörür.
* **ABD İçtihatları (*hiQ Labs v. LinkedIn*, 9th Cir. 2022 ve *Van Buren v. United States*, 2021):** CFAA (*Computer Fraud and Abuse Act*) kapsamındaki "yetkisiz erişim" (*without authorization*) kavramının şifre/yetkilendirme bariyeri olmayan kamusal sayfalara uygulanamayacağı, ancak **kimlik doğrulama gerektiren hesap alanlarında** veya başkasının kimlik bilgilerinin izinsiz kullanılmasında (*Nosal II*) geçerli olduğu vurgulanmıştır. Hizmet Şartları (ToS) ihlali tek başına cezai CFAA suçu oluşturmasa bile sözleşmesel yaptırım (hesap askıya alma / erişim kısıtlama) riski taşır.
* **GDPR Madde 20 (Veri Taşınabilirliği Hakkı):** Veri sahibinin kendi sağladığı kişisel verileri yapılandırılmış, yaygın kullanılan ve makine tarafından okunabilir bir biçimde alma ve kişisel cihazında saklama hakkını tanır. Kullanıcının **kendi kimliği doğrulanmış hesabındaki kendi fotoğraflarını** düzenlemek için yerel, kullanıcı tarafından başlatılan (*user-initiated*) bir oturumu kullanması, üçüncü taraflara ait verilerin ticari amaçla toplu kazınmasından (*bulk scraping*) temel olarak ayrılır.

#### Sorumlu Kişisel Otomasyon İlkeleri
AWS Prescriptive Guidance, IETF `draft-illyes-webbotauth-cbcp` ve etik kazıma rehberlerinden damıtılan temel ilkeler:

1. **Kullanıcı Tarafından Başlatılan ve Şeffaf Oturum:** Arka planda gizli/sürekli tarama yerine, kullanıcının kendi tarayıcı profiliyle açıkça başlattığı ve izlediği oturumlar; CAPTCHA veya güvenlik duvarlarını aşmaya yönelik hiçbir girişimde bulunmamak.
2. **Konservatif Hız Sınırlama ve Geri Çekilme (*Backoff*):** Paralel istek patlamaları yerine sınırlı eşzamanlılık, istekler arası yapay gecikme (*pacing*), HTTP `429 Too Many Requests` / `403 Forbidden` yanıtlarında üstel geri çekilme (*exponential backoff*) ve tekrarlayan hatalarda otomatik durma.
3. **Artımlı (Delta) ve Önbellekli Senkronizasyon:** Her çalıştırmada tüm kütüphaneyi baştan indirmek yerine yerel veritabanı durumu ve cursor/timestamp ile yalnızca değişen öğeleri çekmek.
4. **Tahribatsız (*Non-Destructive*) Güvenlik Garantisi:** Kalıcı silme, çöp kutusuna taşıma, arşivleme, meta veri (tarih/konum/açıklama) değiştirme veya paylaşılan alanlara izinsiz yazma işlemlerinin mimari düzeyde yasaklanması.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Projemizin mevcut mimarisi, yukarıdaki literatür ve standartların önemli bir bölümünü halihazırda kod düzeyinde uygulamaktadır:

| Yönetişim Alanı | Mevcut Kod / Yapılandırma | Teknik İşlev ve Sınır |
| :--- | :--- | :--- |
| **Gizlilik & Biyometrik Sınır** | `config.yaml` (`privacy.send_person_names_to_llm: false`, `scan.enable_people_sync: false`) & `src/vision_analyzer.py` | `enable_people_sync` varsayılan olarak kapalıdır. Açıldığında dahi `discover_people_clusters()` yalnızca salt-okunur küme bağlantıları toplar; `send_person_names_to_llm: false` sayesinde gerçek kişi adları (`display_name`) bulut Vision/LLM istemcilerine **gönderilmez** (yalnızca yerel SQLite'ta kalır). |
| **Ev İçi Muafiyet / Paylaşım Koruması** | `config.yaml` (`albums.allow_shared_album_writes: false`) & `src/safety.py` (`SHARED_WRITE_RPC_IDS = {"laUYf"}`) | Paylaşılan albümlere yazma (`laUYf`) varsayılan olarak kilitlidir. `assert_rpc_allowed()` fonksiyonu, `allow_shared_album_writes=false` iken paylaşılan albüm yazma denemelerinde `SafetyViolationError` fırlatır. |
| **Tahribatsız Otomasyon (RPC Allowlist)** | `src/safety.py` (`READ_RPC_IDS`, `WRITE_RPC_IDS`, `FORBIDDEN_RPC_IDS`) | Silme (`XwAOJf`), albümden çıkarma (`ycV3Nd`, `LjmOue`), arşivleme (`w7TP3c`), kilitli klasöre taşıma (`StLnCe`), konum/tarih/açıklama düzenleme (`EtUHOe`, `DaSgWe`, `AQNOFd`) kalıcı olarak yasaklıdır. |
| **Tarayıcı Oturumu & Hız Sınırlama** | `src/auth_and_scraper.py` & `src/gphotos_rpc.py` | `browser.headless: false` ile kullanıcının gözlemleyebildiği yerel kalıcı profil (`data/.browser_profile`) kullanılır. Küçük resim indirmede `asyncio.Semaphore(config.browser.thumbnail_concurrency)` (varsayılan `8`), RPC çağrılarında `RETRY_BASE_DELAY_SEC = 2.0` ile artımlı bekleme ve `vision.request_delay_sec` gecikme desteği mevcuttur. |
| **Veri Minimizasyonu & Ön Filtre** | `config.yaml` (`vision.enable_filename_prefilter`, `enable_screen_aspect_prefilter`, `enable_blur_prefilter`) | Ekran görüntüleri, belgeler ve bulanık çekimler yerel olarak elenerek harici Vision API'ye gereksiz kişisel görüntü gönderimi azaltılır. |
| **Eksik Alan: C2PA / AI Provenance** | *Henüz uygulanmamış* | Mevcut `src/vision_analyzer.py` ve ön filtreleme hattı EXIF/dosya adı/görsel analize odaklanır; JUMBF / C2PA Content Credentials veya IPTC `DigitalSourceType` ayrıştırması henüz yoktur. |

---

## 3. Önceliklendirilmiş Mimari ve Politika Önerileri (P0 / P1 / P2)

### P0 (Kritik Güvenlik ve Uyumluluk)
1. **Varsayılan Gizlilik Korumalarının Korunması ve CLI Uyarıları:**
   * `privacy.send_person_names_to_llm: false` ve `albums.allow_shared_album_writes: false` ayarları değişmez güvenli varsayılan (*secure-by-default*) olarak kalmalıdır.
   * Kullanıcı `send_person_names_to_llm: true` veya `enable_people_sync: true` yaptığında, CLI ve `plan_preview.html` çıktısında üçüncü taraf LLM sağlayıcısına biyometrik/kişisel bağlam aktarımına ilişkin açık bir bilgilendirme banner'ı gösterilmelidir.
2. **HTTP 429 / Rate-Limit ve Circuit Breaker Sertleştirmesi:**
   * `src/gphotos_rpc.py` ve `src/auth_and_scraper.py` içinde küçük resim indirme (`thumbnail_concurrency`) ve RPC sayfalamasında HTTP `429` / `503` yanıtları için *jitter*'lı üstel geri çekilme (*exponential backoff with jitter*) ve ardışık `403`/`429` hatalarında oturumu güvenli durduran bir devre kesici (*circuit breaker*) eklenmelidir.

### P1 (C2PA Köken Ayrıştırma ve Gelişmiş Veri Minimizasyonu)
3. **Opsiyonel C2PA / IPTC `DigitalSourceType` Ön Filtresi (`c2pa-python`):**
   * İndirilen veya yerel taranan yüksek çözünürlüklü görsellerde (özellikle AI üretimi şüpheli klasör/dosyalarda) `c2pa-python` (`Reader`) veya hafif JUMBF/XMP başlık kontrolü ile `trainedAlgorithmicMedia` / `compositeWithTrainedAlgorithmicMedia` etiketleri tespit edilmelidir.
   * Bu görseller kamera anılarıyla karışmadan otomatik olarak *"Yapay Zekâ Üretimi ve Dijital Sanat"* gibi ayrı bir tematik albüm adayına yönlendirilmelidir. (Not: Google Photos web arayüzünden çekilen `w512-h512-no` küçük resimleri yeniden boyutlandırıldığı için JUMBF bloğunu kaybeder; bu kontrol orijinal dosya indirme veya Takeout/yerel arşiv entegrasyonu durumunda tam etkilidir.)
4. **Yerel Biyometrik Veri Yaşam Döngüsü ve İmha Komutu:**
   * `enable_people_sync` ile yerel SQLite veritabanına alınan kişi kümesi verilerinin tek komutla temizlenebilmesi (`--purge-people-cache`) ve hiçbir yüz embedding vektörünün harici sunucuya gönderilmediğinin belgelenmesi sağlanmalıdır.

### P2 (Uzun Vadeli Yönetişim ve Taşınabilirlik)
5. **Google Takeout / GDPR Madde 20 Hibrit Modu:**
   * Kullanıcının kendi verilerini tarayıcı oturumu yerine doğrudan resmi **Google Takeout** dışa aktarımı (GDPR Madde 20 veri taşınabilirliği) üzerinden okuyup yerel C2PA/EXIF analizini sıfır ağ yüküyle gerçekleştiren tamamlayıcı bir `library_source: "takeout"` modu tasarlanabilir.
6. **Kapsamlı Denetim Günlüğü (*Audit Log*):**
   * Yazma aşamasında (`executor.py`) oluşturulan tüm albüm ve eklenen öğe işlemlerinin, zaman damgası ve hedef albümün `is_shared` durumu ile birlikte `data/logs/` altında değiştirilemez bir yerel denetim günlüğüne kaydedilmesi sürdürülmelidir.

---

## 4. Kaynaklar ve Referanslar

| Konu Alanı | Başlık | URL |
| :--- | :--- | :--- |
| **GDPR & Ev İçi Muafiyet** | What is the household exemption? — Data Protection Commission (Ireland) | https://www.dataprotection.ie/en/faqs/general/what-household-exemption |
| **GDPR & Ev İçi Muafiyet** | CJEU Judgment C-212/13 (*Ryneš*) — InfoCuria | https://infocuria.curia.europa.eu/tabs/redirect/juris/document/document.jsf?docid=160561&doclang=EN |
| **GDPR & Ev İçi Muafiyet** | CJEU Judgment C-345/17 (*Buivids*) — EUR-Lex | https://eur-lex.europa.eu/legal-content/EN/TXT?uri=CELEX%3A62017CJ0345 |
| **GDPR & Ev İçi Muafiyet** | CJEU Data Protection Case Law (*Lindqvist*, *Ryneš*, *Jehovan todistajat*, *Buivids*) — DPcuria | https://www.dpcuria.eu/browse.php?id_category=85 |
| **GDPR & Ev İçi Muafiyet** | Who is responsible for data processing in smart homes? Reconsidering joint controllership and the household exemption — Oxford Academic (IDPL) | https://academic.oup.com/idpl/article/10/4/279/5900395 |
| **GDPR & Biyometri** | Guidelines 3/2019 on processing of personal data through video devices (v2.0) — EDPB | https://www.edpb.europa.eu/system/files/documents/files/file1/edpb_guidelines_201903_video_devices_en_0.pdf |
| **GDPR & Biyometri** | Guidelines 05/2022 on the use of facial recognition technology in the area of law enforcement — EDPB | https://www.edpb.europa.eu/system/files/2023-05/edpb_guidelines_202304_frtlawenforcement_v2_en.pdf |
| **GDPR & Biyometri** | Opinion 11/2024 on the use of facial recognition to streamline airport passengers' flow — EDPB | https://www.edpb.europa.eu/system/files/documents/2024-05/edpb_opinion_202411_facialrecognitionairports_en.pdf |
| **GDPR & Biyometri** | Biometric recognition — UK ICO Guidance | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/biometric-data-guidance-biometric-recognition/biometric-recognition |
| **GDPR & Biyometri** | What is special category data? — UK ICO Guidance | https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/lawful-basis/special-category-data/what-is-special-category-data |
| **GDPR & Biyometri** | Rules for the use of biometrics — Autoriteit Persoonsgegevens | http://www.autoriteitpersoonsgegevens.nl/en/themes/identification/biometrics/rules-for-the-use-of-biometrics |
| **GDPR Taşınabilirlik** | Art. 20 GDPR: Right to data portability — GDPR.eu / GDPRhub | https://gdpr.eu/article-20-right-to-data-portability |
| **C2PA & Köken** | Content Credentials: C2PA Technical Specification (v2.5) | https://spec.c2pa.org/specifications/specifications/2.5/specs/C2PA_Specification.html |
| **C2PA & Köken** | Use of Content Credentials to Identify Synthetic and Non-Synthetic Content — C2PA | https://c2pa.org/wp-content/uploads/sites/33/2026/07/Use-of-Content-Credentials-to-Identify-Synthetic-and-Non-Synthetic-Content.pdf |
| **C2PA & Köken** | C2PA Python Library (`c2pa-python`) — GitHub / Content Authenticity Initiative | https://github.com/contentauth/c2pa-python |
| **C2PA & Köken** | Using the Python library (`c2pa-python` docs) — CAI Open Source SDK | https://opensource.contentauthenticity.org/docs/sdk-repos/c2pa-python/docs/usage |
| **C2PA & Köken** | Reader reference (`DigitalSourceType` & manifest schema) — CAI Open Source SDK | https://opensource.contentauthenticity.org/docs/manifest/json-ref/reader-schema |
| **C2PA & Köken** | Content Credentials in Vertex AI / Gemini — Google Cloud Documentation | https://cloud.google.com/vertex-ai/generative-ai/docs/content-credentials |
| **C2PA & Köken** | C2PA and Content Credentials in FLUX outputs — Black Forest Labs | https://help.bfl.ai/articles/3705384267-c2pa-in-flux-generated-images |
| **C2PA & Köken** | Detecting AI Images: Which Generators Embed C2PA — Viovenia | https://www.viovenia.com/en/blog/detect-ai-images-c2pa-metadata |
| **C2PA & Köken** | IPTC Frequently Asked Questions on C2PA Content Credentials — IPTC | https://iptc.org/std/guidelines/media-provenance/C2PA-FAQs/IPTC-C2PA-FAQs-v1.0-2027-07-08.pdf |
| **C2PA & Kameralar** | Supported Devices & Services for C2PA Content Credentials — C2PA Data | https://c2padata.com/supported-devices |
| **C2PA & Kameralar** | Leica Content Credentials — Leica Camera | https://leica-camera.com/en-US/photography/content-credentials |
| **C2PA & Kameralar** | Nikon Authenticity Service — Nikon USA | https://www.nikonusa.com/content/nikon-authenticity-service |
| **Sorumlu Otomasyon** | RFC 9309: Robots Exclusion Protocol — IETF | https://www.ietf.org/rfc/rfc9309.html |
| **Sorumlu Otomasyon** | Guidelines 03/2026 on web scraping in the context of generative AI — EDPB | https://www.edpb.europa.eu/system/files/2026-07/edpb_guidelines_2020603_webscraping_v1_en_0.pdf |
| **Sorumlu Otomasyon** | Best practices for ethical web crawlers — AWS Prescriptive Guidance | https://docs.aws.amazon.com/prescriptive-guidance/latest/web-crawling-system-esg-data/best-practices.html |
| **Sorumlu Otomasyon** | Scrapers Selectively Respect robots.txt Directives: Evidence From a Large-Scale Empirical Study — arXiv | https://arxiv.org/html/2505.21733v2 |
| **Sorumlu Otomasyon** | Legal & Ethical Web Scraping: A Practical Guide — ANAWAZ | https://anawaz.com/data/ethical-legal-web-scraping |
| **Sorumlu Otomasyon** | Ethics & Legality of Webscraping — UCSB Library Carpentry | https://carpentry.library.ucsb.edu/2022-05-12-ucsb-webscraping/06-Ethics-Legality-Webscraping/ |
| **Sorumlu Otomasyon** | *hiQ Labs, Inc. v. LinkedIn Corp.*, No. 17-16783 (9th Cir. 2022) — US Courts | https://cdn.ca9.uscourts.gov/datastore/opinions/2022/04/18/17-16783.pdf |
