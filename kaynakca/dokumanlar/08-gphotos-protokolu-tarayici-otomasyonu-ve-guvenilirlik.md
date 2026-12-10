# Domain 8: Google Photos `batchexecute` Protokolü, Tarayıcı Otomasyonu ve Sistem Güvenilirliği

> **Kapsam:** Bu teknik bilgi tabanı dokümanı; Google Photos'un dahili `batchexecute` RPC protokolünün tersine mühendislik temelli yapısını, Patchright/CDP tabanlı tarayıcı otomasyonu ve oturum sürekliliği mimarisini, hız sınırlama (rate limiting), üstel geri çekilme (exponential backoff + full jitter), ikili arama ile hata izolasyonu (bisection / delta debugging) ve idempotent checkpointing stratejilerini, ayrıca delta senkronizasyon ile 20.000 öğelik albüm sınırının deterministik bölümlenmesini akademik ve endüstriyel referanslar ışığında inceler ve `Google-Photos-AI-Organizer` kod tabanıyla doğrudan ilişkilendirir.

---

## Stratejik Bağlam: Resmi API Kısıtlamalarından Dahili RPC Mimarisinin Zorunluluğuna

Google, **31 Mart 2025** itibarıyla **Google Photos Library API** üzerinde köklü bir kapsam (scope) daraltmasına giderek `photoslibrary.readonly`, `photoslibrary.sharing` ve genel `photoslibrary` yetkilerini kaldırmıştır. Bu değişiklikle birlikte üçüncü parti uygulamaların kullanıcının mevcut kütüphanesini veya başka uygulamalarla yüklenen albümlerini resmi API üzerinden okuması `403 PERMISSION_DENIED` hatasıyla engellenmiş; yerine yalnızca kullanıcının manuel seçim yapmasını gerektiren **Google Photos Picker API** getirilmiştir.

Bu kısıtlama, on binlerce fotoğraflık kişisel kütüphanelerin otonom olarak indekslenmesi ve tematik albümlere ayrıştırılması için iki pratik teknik yol bırakmaktadır:
1. **DOM Otomasyonu (`gphotos-cdp` yaklaşımı):** Chrome DevTools Protocol (CDP) üzerinden kullanıcı arayüzü tıklamalarını taklit etmek. Arayüz (Angular/Wiz DOM) güncellemelerine karşı yüksek kırılganlık taşır.
2. **Dahili Web RPC Protokolü (`GPTK` ve `batchexecute` yaklaşımı):** Google Photos web uygulamasının bizzat kendi arka ucuyla konuşmak için kullandığı `/_/PhotosUi/data/batchexecute` uç noktasını, doğrulanmış bir tarayıcı bağlamı içinden (`fetch(..., { credentials: 'include' })`) çağırmak. DOM yapısından bağımsız olduğu için UI yenilemelerine karşı çok daha dayanıklıdır.

---

## 1. Google `batchexecute` RPC Protokolü ve Savunmacı Ayrıştırıcı (Defensive Parser) Tasarımı

### 1.a. Literatür ve Teknik Bulgular

Google'ın Contacts, Play Store, NotebookLM, Gemini ve Photos gibi modern web uygulamalarının tamamı, Google'ın dahili **Wiz** çerçevesi tarafından yönetilen tek bir birleştirilmiş RPC ağ geçidi üzerinden çalışır:

```http
POST https://photos.google.com/_/PhotosUi/data/batchexecute?rpcids=<ID>&source-path=<PATH>&f.sid=<SID>&bl=<BL>&pageId=none&rt=c
Content-Type: application/x-www-form-urlencoded;charset=UTF-8

f.req=[[["<rpcid>","<json_stringified_payload>",null,"generic"]]]&at=<SNlM0e_TOKEN>&
```

Ryan Kovatch (2020/2021), Vladimir Penkov, `pybatchexecute` ve açık kaynak **Google Photos Toolkit (`GPTK`)** analizlerine göre protokolün temel yapı taşları şunlardır:

| Bileşen | Kaynak (`window.WIZ_global_data`) | Konum | Teknik İşlevi |
| :--- | :--- | :--- | :--- |
| **`at`** | `SNlM0e` | Form Body | Oturuma bağlı XSRF / CSRF koruma jetonu (`<hash>:<timestamp_ms>`). Eksik veya süresi dolmuşsa istek reddedilir. |
| **`f.sid`** | `FdrFJe` | Query String | Sunucu tarafı oturum kimliği (Session ID, işaretli 64-bit tam sayı). |
| **`bl`** | `cfb2h` | Query String | İstemci derleme etiketi (Build Label, örn. `boq_photosuiserver_...`). Sunucunun istemci şema sürümünü tanımasını sağlar. |
| **`rpcids`** | Sabit (Obfuscated) | Query & `f.req` | Çağrılacak arka uç fonksiyonunun 5-6 karakterlik gizlenmiş kimliği (örn. `lcxiM`, `Z5xsfc`, `E1Cajb`). Arka uç güncellemelerinde yüksek kararlılık gösterir. |
| **`rapt`** | `Dbw5Ud` (opsiyonel) | Query String | Re-authentication Proof Token; hassas hesap işlemlerinde ek doğrulama sağlar. |
| **`rt=c`** | Sabit | Query String | Yanıtın uzunluk önekli parçalar (chunked framing) halinde dönmesini ister. (`rt` çıkarılırsa tek JSON dizisi, `rt=b` ise Protobuf döner.) |

#### Çift Katmanlı Serileştirme ve `wrb.fr` Zarfı (Envelope)

`batchexecute` yanıtları, XSSI (Cross-Site Script Inclusion) saldırılarını önlemek amacıyla her zaman güvenlik öneki olan `)]}'\n\n` dizisiyle başlar. Ardından `rt=c` modunda her bir bloğun bayt/karakter uzunluğunu belirten bir sayı satırı ve onu izleyen JSON zarfları gelir:

```text
)]}'

2593
[["wrb.fr","Z5xsfc","[[[\"AF1Qip...\", ...]]]",null,null,null,"generic"]]
57
[["di",79],["af.httprm",79,"246063832929204055",128]]
27
[["e",4,null,null,2691]]
```

- **Dış Zarf (`wrb.fr`):** İndeks `0` protokol etiketi (`"wrb.fr"`), indeks `1` ilgili `rpcid`, indeks `2` ise **JSON string olarak ikinci kez serileştirilmiş** asıl iş yüküdür (payload).
- **HTTP 200 İçine Gömülü Hatalar:** Google `batchexecute`, iş mantığı veya yetkilendirme hatalarında dahi çoğunlukla HTTP `200 OK` döner. Bu durumda indeks `2` `null` veya boş string olur; gerçek gRPC/Protobuf hata kodu indeks `5` (`envelope[5]`) içinde (örn. `3` = `INVALID_ARGUMENT`, `7` = `PERMISSION_DENIED`, `16` = `UNAUTHENTICATED`) yer alır.
- **Konumsal Seyrek Diziler (Positional Sparse JSON Arrays):** İç payload, anahtar isimleri (field names) atılmış bir Protobuf-to-JSON projeksiyonudur. Her dizi indeksi bir Protobuf alan numarasına karşılık gelir; doldurulmamış alanlar `null` ile doldurulur. Genişletme (extension) alanları ise genellikle dizinin en son elemanında (`item[-1]`) sayısal Protobuf uzantı kimlikleriyle (örn. `"72930366"`, `"129168200"`, `"163238866"`) anahtarlanmış bir sözlük (map) içinde taşınır.

#### Açık Kaynak Ekosistem Karşılaştırması

- **`perkeep/gphotos-cdp`:** Go ile yazılmış, CDP üzerinden Chrome'u sürerek kullanıcı etkileşimlerini taklit eden öncü araçtır. Orijinal EXIF verisini koruyarak yedekleme yapar ancak yalnızca ana kütüphaneyi destekler; albüm ve arşiv desteği sınırlıdır.
- **`xob0t/Google-Photos-Toolkit` (GPTK):** Tampermonkey kullanıcı betiği olarak doğrudan `photos.google.com` içinde çalışan, `batchexecute` RPC kimliklerini (`lcxiM`, `Z5xsfc`, `snAcKc`, `EWgK9e`, `OXvT9d`, `E1Cajb`, `laUYf`, `XwAOJf` vb.) ve bunların seyrek dizi haritalamalarını sistematik biçimde belgeleyen referans projedir.
- **`pndurette/pybatchexecute`:** Ryan Kovatch ve Boudewijn van Groos'un protokol araştırmalarını Python'da genel amaçlı istek hazırlayıcı ve yanıt çözücü kütüphaneye dönüştürmüştür.

### 1.b. Mevcut Kod Tabanımızla Bağlantı

Projemizdeki `src/gphotos_rpc.py` ve `src/safety.py` modülleri, GPTK v3.3.1'den uyarlanan RPC protokolünü sıkı güvenlik ve savunmacı ayrıştırma ilkeleriyle uygular:

1. **Sıkı RPC İzin Listesi (`src/safety.py`):**
   - `READ_RPC_IDS`: `{"lcxiM", "EzkLib", "EWgK9e", "Z5xsfc", "snAcKc"}`
   - `WRITE_RPC_IDS`: `{"OXvT9d", "E1Cajb"}` (albüm oluşturma ve öğe ekleme)
   - `SHARED_WRITE_RPC_IDS`: `{"laUYf"}` (varsayılan olarak kapalı)
   - `FORBIDDEN_RPC_IDS`: Silme (`XwAOJf`), albümden çıkarma (`ycV3Nd`, `LjmOue`), arşivleme (`w7TP3c`), kilitli klasör (`StLnCe`), metadata/konum/zaman düzenleme (`EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd`) kalıcı olarak yasaklanmıştır. `assert_rpc_allowed()` her `make_api_request()` çağrısının ilk satırında çalışır.
2. **Savunmacı Traversing (`safe_get`):** `src/gphotos_rpc.py` içindeki `safe_get(obj, *keys, default=None)` fonksiyonu, hem negatif indekslemeyi (`-1` ile uzantı haritasına erişim: `safe_get(item_data, -1, "72930366", 1)`) hem de liste sınır taşmalarını ve `dict`/`list` tip uyuşmazlıklarını çökmeden (exception-free) varsayılan değere düşürür.
3. **Zaman Damgası ve Koordinat Normalizasyonu:** `_to_epoch_ms()` fonksiyonu saniye ve milisaniye cinsinden gelen veya `[ts, tz]` ikilisi olarak sarılan zaman damgalarını tek tip epoch milisaniyeye çevirir; `_to_int_or_none()` işaretli saat dilimi farklarını korur.
4. **Zarf ve Hata Ayrıştırması (`parse_wrb_fr_response`):** `response_body.splitlines()` içinde `"wrb.fr"` içeren satırı seçer, `envelope[2]` boşsa `_envelope_error_code(envelope)` ile indeks `5`'teki hata kodunu çıkararak `ApiRequestError(..., retryable=False)` fırlatır. Hata kodu da yoksa geçici anomali kabul edip `MissingPayloadError` fırlatır.
5. **Sessiz Kesilme (Silent Truncation) Koruması:** `assert_continuation_page(items, requested_page_id)` fonksiyonu, sayfalama imleci (`page_id`) gönderildiği halde boş liste dönülmesini yakalayarak kütüphanenin eksik taranmasını önler.

### 1.c. Uygulanabilir Geliştirme Önerileri

- **Çoklu `wrb.fr` Satırı ve `rpcid` Eşleştirme Güvencesi:** Mevcut `parse_wrb_fr_response()` yalnızca `json_lines[0]` satırını ve `parsed_line[0]` zarfını okumaktadır. Google yanıtı birden fazla `wrb.fr` çerçevesi veya farklı sırada yardımcı çerçeve içerirse ilk satır hedef `rpcid` ile eşleşmeyebilir. Tüm `wrb.fr` satırlarını tarayıp `envelope[0] == "wrb.fr" and envelope[1] == rpcid` koşulunu sağlayan zarfı seçen bir döngüye geçilmelidir.
- **gRPC Durum Kodu Tabanlı Yeniden Deneme Sınıflandırması:** Şu an `_envelope_error_code()` sıfırdan farklı herhangi bir kod döndüğünde `retryable=False` kabul edilmektedir. Oysa Protobuf/gRPC kodlarında `4` (`DEADLINE_EXCEEDED`), `8` (`RESOURCE_EXHAUSTED`), `13` (`INTERNAL`) ve `14` (`UNAVAILABLE`) geçici (retryable), `16` (`UNAUTHENTICATED`) ise oturum yenileme gerektiren hatalardır; yalnızca `3` (`INVALID_ARGUMENT`), `5` (`NOT_FOUND`), `7` (`PERMISSION_DENIED`) deterministik kalıcı hata sayılmalıdır.
- **Şema Kayması (Schema Drift) Erken Uyarı Telemetrisi:** `parse_library_item()` veya `parse_album_entry()` içinde bir sayfada gelen ham öğelerin örneğin `%50`'sinden fazlası `None` dönüyorsa (ör. Google indeks kaydırmışsa), sessizce atlamak yerine yapısal bir `SchemaDriftWarning` günlüğü veya hata yükseltilmelidir.
- **Uzantı Haritası Keşfi:** Uzantı sözlüğünün her zaman tam olarak `item_data[-1]` konumunda olacağı varsayımı yerine, `isinstance(el, dict)` olan son elemanı tarayan esnek bir yardımcı fonksiyon (`find_extension_map`) eklenmesi şema değişikliklerine karşı dayanıklılığı artırır.

---

## 2. Tarayıcı Otomasyonu ve Oturum Sürekliliği

### 2.a. Literatür ve Teknik Bulgular

Google hesapları ve `photos.google.com` oturumları; yalnızca HTTP çerezlerini değil, aynı zamanda TLS parmak izini (JA3/JA4), HTTP/2 çerçeve sıralamasını ve tarayıcı otomasyon sinyallerini birlikte değerlendirir. Bu nedenle harici bir HTTP istemcisi (`requests`/`httpx`) ile çerez aktarımı yapmak yerine, komutların gerçek bir tarayıcı bağlamından yürütülmesi gerekir.

#### Standart Playwright vs. Patchright ve `Runtime.enable` Sızıntısı

Standart Playwright ve Puppeteer, bir sayfada `page.evaluate()` çalıştırabilmek ve yürütme bağlamlarını (execution contexts) izleyebilmek için Chrome DevTools Protocol (CDP) üzerinden küresel olarak `Runtime.enable` ve `Console.enable` komutlarını gönderir:

- **`Runtime.enable` Sızıntısı:** CDP `Runtime` alanı etkinleştirildiğinde V8 motoru, `console` metotlarına geçirilen nesneleri hata ayıklayıcı için serileştirir. Anti-bot betikleri, bir nesneye özel bir `getter` yerleştirip bunu `console.debug` veya hata yığını (stack trace) üzerinden tetikleyerek CDP istemcisinin bağlı olup olmadığını doğrudan tespit edebilir.
- **JavaScript Eklentilerinin (`playwright-stealth`) Yetersizliği:** `playwright-stealth` yalnızca sayfa içi JS özelliklerini (`navigator.webdriver` vb.) sonradan yamalar; ancak `Runtime.enable` protokol düzeyinde gerçekleştiği için JS katmanından gizlenemez.
- **Patchright Yaklaşımı (`Kaliiiiiiiiii-Vinyzu/patchright`):** Playwright sürücüsünün (driver) bizzat kendisini yamalar:
  1. `Runtime.enable` çağrısını kaldırır ve betikleri elle yönetilen **izole yürütme bağlamları (isolated execution contexts)** içinde çalıştırır.
  2. `Console.enable` çağrısını devre dışı bırakır.
  3. Başlatma bayraklarını değiştirerek `--enable-automation` bayrağını kaldırır ve `--disable-blink-features=AutomationControlled` bayrağını ekler; böylece `navigator.webdriver` hiç `true` olmaz.
  4. En yüksek gizlilik ve kararlılık için paketlenmiş Chromium yerine gerçek Chrome (`channel="chrome"`), kalıcı profil (`launch_persistent_context`) ve `no_viewport=True` yapılandırmasını önerir.

#### CDP Uzaktan Hata Ayıklama (`connect_over_cdp`) vs. Kalıcı Bağlam (`launch_persistent_context`)

```mermaid
flowchart LR
    A[Python Kontrolcüsü] -->|Mod 1: Varsayılan| B[Patchright launch_persistent_context]
    A -->|Mod 2: CDP Fallback| C[pw.chromium.connect_over_cdp :9222]
    B --> D[Gerçek Chrome + Kalıcı user_data_dir]
    C --> E[Harici/Mevcut Chrome + --remote-debugging-port]
    D --> F[photos.google.com Sayfası]
    E --> F
    F -->|in-page fetch credentials:include| G[/_/PhotosUi/data/batchexecute]
```

- **Kalıcı Profil (`user_data_dir`):** Çerezler, IndexedDB, LocalStorage ve Google oturum yenileme belirteçleri (SID, HSID, SSID, SAPISID) diskte saklanır; kullanıcı yalnızca bir kez etkileşimli giriş (`init-login`) yapar.
- **CDP Bağlantısı (`--remote-debugging-port=9222`):** Google'ın giriş ekranı (`accounts.google.com`) otomasyonla başlatılan tarayıcıyı reddederse, kullanıcı tamamen normal bir Chrome örneğini CDP portu açık başlatıp giriş yapabilir ve Patchright bu açık tarayıcıya bağlanır.

#### Süresi Dolmuş `SNlM0e` / `FdrFJe` Jetonlarının Tespiti ve Sessiz Oturum Yenileme

Uzun süren tarama veya yazma işlemlerinde (ör. 10.000+ fotoğraf) `WIZ_global_data` içindeki `SNlM0e` (XSRF jetonu) veya `FdrFJe` (oturum kimliği) zaman aşımına uğrayabilir. Google bu durumda HTTP `401`/`403` veya `wrb.fr` içinde `16` (`UNAUTHENTICATED`) döner. Tarayıcı çerezleri hâlâ geçerliyse, sayfanın sessizce yenilenmesi (`page.reload()`) yeni `SNlM0e` ve `FdrFJe` değerlerini HTML içindeki `<script data-id="_gd">` bloğundan taze olarak yükler; ancak çerezler de düşmüşse tarayıcı `accounts.google.com` adresine yönlenir ve etkileşimli yeniden giriş gerekir.

### 2.b. Mevcut Kod Tabanımızla Bağlantı

Projemizde `src/auth_and_scraper.py` ve `src/gphotos_rpc.py` bu mimariyi doğrudan hayata geçirir:

1. **Patchright & Çift Modlu Oturum Yöneticisi (`open_browser_session`):**
   - Varsayılan modda `pw.chromium.launch_persistent_context(user_data_dir=profile_dir, headless=headless, no_viewport=True, channel=config.browser.channel)` kullanır.
   - `cdp_url` veya `launch_cdp_chrome=True` verildiğinde `_find_chrome_executable()` ile sistemdeki gerçek Chrome'u bulur, `--remote-debugging-port` ile başlatır ve `pw.chromium.connect_over_cdp()` ile bağlanır.
2. **İzole Bağlam (Isolated Context) Geri Dönüşü (`extract_wiz_global_data`):**
   - Patchright betikleri varsayılan olarak izole dünyada çalıştırdığından `window.WIZ_global_data` doğrudan görünmeyebilir. `src/gphotos_rpc.py` bunu iki katmanlı çözer: önce `window.WIZ_global_data`'ya bakar, yoksa DOM'daki `script[data-id="_gd"]` etiketinin metnini `JSON.parse()` ile okur; yine sonuç boşsa `inspect.signature` ile kontrol edip Patchright'a özgü `isolated_context=False` parametresiyle ana dünyada tekrar dener.
3. **Sayfa İçi `fetch` (`_IN_PAGE_FETCH_JS`):**
   - Tüm RPC'ler `AbortController` zaman aşımı ve `credentials: 'include'` ile doğrudan sayfa içinde çalıştırılır; böylece TLS parmak izi, `User-Agent`, `Sec-CH-UA` ve çerezler %100 gerçek tarayıcıyla örtüşür.
4. **401/403 Anında Sessiz Yenileme:**
   - `make_api_request()` içinde HTTP `401` veya `403` alındığında `reloaded_for_auth` bayrağı işaretlenir, `self._global_data` sıfırlanır, `await self.page.reload(wait_until="domcontentloaded")` çağrılır ve taze `WIZ_global_data` çekilerek istek yeniden denenir.
5. **Küçük Resim İndirme Yedeklemesi (`_download_via_context_or_page`):**
   - Önce `context.request.get(url)` ile hızlı indirme dener; CORS/çerez engeline takılırsa sayfa içi `fetch` + `ArrayBuffer` → Base64 akışına otomatik düşer.

### 2.c. Uygulanabilir Geliştirme Önerileri

- **Proaktif Jeton Tazeliği (TTL Tabanlı Önleyici Yenileme):** `SNlM0e` jetonu `<hash>:<epoch_ms>` biçiminde oluşturulma zaman damgası taşır. Uzun süreli `scan` veya `execute` oturumlarında 401/403 hatasını beklemek yerine, jeton yaşı belirli bir eşiği (ör. 45-60 dakika) aştığında bir sonraki güvenli noktada `page.reload()` ile proaktif yenileme yapılabilir.
- **HTTP 200 + `UNAUTHENTICATED (16)` Durumunda Sessiz Yenileme:** Şu an sessiz yenileme yalnızca HTTP `status in (401, 403)` durumunda tetiklenmektedir. `wrb.fr` zarfı içinde hata kodu `16` döndüğünde de aynı `reloaded_for_auth` akışının tetiklenmesi oturum kopmalarını azaltır.
- **Profil Kilit Dosyası (SingletonLock) Kontrolü:** Önceki bir çalıştırma beklenmedik şekilde sonlandığında Chrome profil dizininde kalan `SingletonLock` / `SingletonSocket` dosyaları yeni oturumun açılmasını engelleyebilir; `open_browser_session()` öncesinde aktif Chrome süreci yoksa uyarı/temizlik mekanizması eklenmesi operasyonel kararlılığı artırır.
- **Oturum Sağlık Kontrolü (Preflight Check):** Yazma aşaması (`run_execute`) başlamadan önce hafif bir salt-okunur `Z5xsfc` (1 öğe) veya `WIZ_global_data` doğrulaması yapılarak, tarayıcı yönlendirmesi (`accounts.google.com`) varsa ilk yazma isteğine gelmeden erken sonlandırma sağlanmalıdır.

---

## 3. Hız Sınırlama, Uyarlanabilir Backoff + Full Jitter, Hata İzolasyonu (Bisection) ve İdempotent Checkpointing

### 3.a. Literatür ve Teknik Bulgular

#### Üstel Geri Çekilme ve Jitter (Marc Brooker / AWS Architecture Blog, 2015)

Dağıtık sistemlerde ve hız sınırlı (rate-limited) API'lerde yalnızca sabit veya saf üstel geri çekilme ($\text{sleep} = \min(\text{cap}, \text{base} \cdot 2^{\text{attempt}})$) kullanmak, istemcilerin yeniden deneme zamanlarını aynı anlarda kümeleyerek **thundering herd** (senkronize yük dalgası) sorununa yol açar. Marc Brooker'ın AWS Architecture Blog (2015) simülasyonları ve Amazon Builders' Library (*"Timeouts, retries, and backoff with jitter"*) rehberine göre üç temel jitter stratejisi bulunur:

| Strateji | Formül | Karakteristik ve Simülasyon Bulgusu |
| :--- | :--- | :--- |
| **Saf Üstel (Jitter Yok)** | $t = \min(\text{cap}, \text{base} \cdot 2^{a})$ | En kötü performans; hem toplam çağrı sayısı hem tamamlanma süresi en yüksek. |
| **Full Jitter (AWS Varsayılanı)** | $t = \text{random}(0, \min(\text{cap}, \text{base} \cdot 2^{a}))$ | Sunucu üzerindeki toplam işi en aza indirir; çağrı hacmini %50'den fazla düşürür. |
| **Equal Jitter** | $v = \min(\text{cap}, \text{base} \cdot 2^{a});\ t = \frac{v}{2} + \text{random}(0, \frac{v}{2})$ | Full Jitter'a kıyasla daha fazla iş yapar ve daha uzun sürer. |
| **Decorrelated Jitter** | $t_k = \min(\text{cap}, \text{random}(\text{base}, 3 \cdot t_{k-1}))$ | Bir önceki bekleme süresinden büyür; tamamlanma süresi Full Jitter'dan biraz hızlıdır ancak biraz daha fazla çağrı üretir. |

Ayrıca HTTP `429 Too Many Requests` veya `503 Service Unavailable` yanıtlarında sunucunun döndüğü `Retry-After` başlığına (RFC 9110) uyulması ve yeniden deneme sayısının (retry budget) üst sınırla kısıtlanması kritik en iyi uygulamalardır.

#### İkili Arama ile Hata İzolasyonu (Delta Debugging / `ddmin`)

Google Photos'un toplu albüme ekleme RPC'leri (`E1Cajb`, `laUYf`) ve resmi `albums.batchAddMediaItems` belgesi aynı atomik davranışı sergiler: **kısmi başarı (partial success) desteklenmez**. 250 öğelik bir pakette tek bir geçersiz, silinmiş veya yetkisiz `media_key` varsa tüm paket deterministik olarak reddedilir.

Bu problem, **Andreas Zeller (1999)** ve **Zeller & Hildebrandt (2002, *IEEE TSE*, *"Simplifying and Isolating Failure-Inducing Input"*)** tarafından tanımlanan **Delta Debugging (`ddmin`)** algoritmasının doğrudan bir uygulamasıdır:
- $N$ öğelik bir pakette tek bir bozuk öğe varsa, paketi her adımda ikiye bölen ikili arama (bisection) bozuk öğeyi $O(\log_2 N)$ RPC çağrısında izole eder ($N = 250$ için yaklaşık $8$ seviye).
- Aynı zamanda temiz yarılar doğrudan başarılı olarak uygulanır; yani algoritma yalnızca hata ayıklamakla kalmaz, geçerli öğelerin tamamını kurtarır.
- **Kötü Durum Koruması (Circuit Breaker):** Eğer tüm paket sistematik bir nedenle (ör. albüm kapasitesi doldu veya hesap yazma kotası bitti) reddediliyorsa, saf özyinelemeli bölme $O(N)$ tekil çağrıya (250 ayrı RPC) patlar. Bunu önlemek için "hiç başarı olmadan ardışık ret" üst sınırı (circuit breaker) gereklidir.

#### İdempotent Checkpointing ve Tutarlı Yedekleme

Büyük toplu yazma işlemlerinde (yüzlerce/binlerce fotoğraf) süreç ağ kopması, elektrik kesintisi veya tarayıcı çökmesiyle yarıda kesilebilir. Güvenilir kurtarma için:
1. **Parça Bazlı Atomik Checkpoint:** Her başarılı 250'lik (veya bölünmüş alt) paket sonrasında durum yerel veritabanına (`SQLite`) anında yazılmalıdır.
2. **İdempotent Tekrar Çalıştırma:** Başlangıçta daha önce `completed` işaretlenmiş `media_key` kayıtları filtrelenerek aynı öğelerin gereksiz yere tekrar gönderilmesi engellenir (Google Photos aynı öğeyi aynı albüme tekrar eklerken çoğunlukla idempotent davransa da gereksiz RPC yükü ve hız sınırı riski doğar).
3. **Çevrimiçi Tutarlı Yedekleme (SQLite Online Backup API):** Yazma mutasyonlarından önce dosya kopyalamak yerine `sqlite3.Connection.backup()` kullanmak, WAL (Write-Ahead Logging) modundaki veritabanlarında dahi bozulma riski olmadan atomik anlık görüntü (snapshot) alır.

### 3.b. Mevcut Kod Tabanımızla Bağlantı

Projemizde bu dört güvenilirlik mekanizmasının tamamı `src/gphotos_rpc.py` ve `src/executor.py` içinde entegre edilmiştir:

1. **Özyinelemeli Hata İzolasyonu (`apply_with_bisection` — `src/gphotos_rpc.py`):**
   - Yalnızca `ApiRequestError` ile `retryable=False` (deterministik ret) döndüğünde bölme yapar; geçici ağ/sunucu hatalarında (`retryable=True`) paketi bölmeden başarısız döndürür.
   - `mid = (len(chunk) + 1) // 2` ile sol ve sağ yarıları özyinelemeli işler ve `BisectionOutcome(applied_items, failed_items, error)` döner.
   - **Devre Kesici (Circuit Breaker):** `max_rejections_without_success: int = 50` parametresi sayesinde, `active_stats.applied == 0` iken 50 tekil ret gerçekleşirse kalan öğeler `not_isolated` olarak işaretlenir ve bölme durdurulur.
2. **Parça Arası Rastgele Gecikme (`jitter_range` — `src/executor.py`):**
   - `run_execute()` içinde varsayılan `batch_size = 250` öğelik her yazma paketi arasında `random.uniform(0.6, 1.8)` saniye rastgele bekleme uygulanır.
3. **İdempotent Checkpointing ve Hot Backup (`src/executor.py`):**
   - Çalışma başında `db.get_completed_plan_media_keys()` ile daha önce tamamlanan öğeler elenir (`already_completed`).
   - Yazma başlamadan önce `create_sqlite_backup()` fonksiyonu `src_conn.backup(dst_conn)` kullanarak son 5 yedeği saklayan sıcak yedek oluşturur.
   - Her paket (`chunk`) tamamlandığında `db.mark_actions_completed()` veya `db.mark_actions_failed()` anında işlenir; böylece kesinti halinde `execute` komutu kaldığı yerden güvenle devam eder.
4. **Mevcut Retry Backoff (`GPhotosRpcClient.make_api_request`):**
   - `MAX_RETRIES = 3`, `RETRY_BASE_DELAY_SEC = 2.0` ile şu an **lineer geri çekilme** (`self.RETRY_BASE_DELAY_SEC * attempt` → 2s, 4s) uygulamaktadır; jitter ve `429`/`Retry-After` farkındalığı henüz eklenmemiştir.

### 3.c. Uygulanabilir Geliştirme Önerileri

- **Lineer Beklemeden Full Jitter + Üstel Geri Çekilmeye Geçiş:** `src/gphotos_rpc.py` içindeki `await asyncio.sleep(self.RETRY_BASE_DELAY_SEC * attempt)` satırı Marc Brooker'ın **Full Jitter** formülüyle değiştirilmelidir:
  ```python
  cap_sec = 30.0
  upper = min(cap_sec, self.RETRY_BASE_DELAY_SEC * (2 ** (attempt - 1)))
  delay = random.uniform(0.5, upper)
  ```
- **HTTP 429 ve Uyarlanabilir Hız Kısma (Adaptive Rate Limiting):** `_IN_PAGE_FETCH_JS` yanıt nesnesine `retryAfter: response.headers.get('retry-after')` alanı eklenmeli; `429` veya `503` alındığında `Retry-After` başlığına uyulmalı ve `executor.py` içindeki `jitter_range` çarpanı (AIMD — Additive Increase, Multiplicative Decrease) geçici olarak büyütülmelidir.
- **Bisection Sırasında Paketler Arası Mikro Gecikme:** `apply_with_bisection()` içinde derin bölme yaşanırken ardışık RPC çağrıları arasında gecikme yoktur. Hızlı bölme sırasında Google'ın rate-limiter'ını tetiklememek için her alt dal çağrısı arasına küçük bir jitter (ör. `0.2–0.5s`) eklenmelidir.
- **İdempotent Albüm Oluşturma Kilidi:** `create_album()` başarılı olduktan hemen sonra `db.register_created_album()` çağrılmadan önce süreç çökerse bir sonraki çalıştırmada aynı isimle ikinci bir albüm oluşabilir. Yeni albüm oluşturmadan önce (yerel DB'de yoksa) hafif bir albüm listesi kontrolü veya oluşturma öncesi "pending_create" kaydı ile çift albüm riski sıfırlanabilir.

---

## 4. Delta Senkronizasyon Stratejileri ve 20.000 Öğelik Albüm Sınırının Deterministik Bölümlenmesi

### 4.a. Literatür ve Teknik Bulgular

#### Delta Senkronizasyon ve Değişiklik Tespiti

Büyük medya kütüphanelerinde (50.000+ fotoğraf, yüzlerce albüm) her çalıştırmada tüm albümlerin içeriğini baştan çekmek hem ağ/zaman maliyeti doğurur hem de hız sınırı riskini artırır. Modern API ve senkronizasyon literatüründe değişiklik tespiti dört temel mekanizmaya dayanır:

1. **HTTP Koşullu İstekler ve ETag (RFC 9110 §8.8.3 & §13):** Kaynak durumunun opak bir doğrulayıcısı (`ETag` veya `Last-Modified`) sunucuya `If-None-Match` ile gönderilir; değişmediyse `304 Not Modified` döner. Google'ın dahili `batchexecute` uç noktası standart HTTP ETag başlıklarını sunmaz; bunun yerine uygulama katmanı parmak izleri kullanılır.
2. **Üstveri Parmak İzi (Metadata Fingerprinting):** Albüm listesi RPC'sinden (`Z5xsfc`) dönen `modified_ts_ms` (son değişiklik zaman damgası) ve `item_count` (öğe sayısı) değerleri yerel veritabanındaki son senkronizasyon kaydıyla karşılaştırılır.
   - *Önemli Kenar Durum (Swap Edge Case):* Bir albümden 1 fotoğraf çıkarılıp yerine 1 fotoğraf eklendiğinde `item_count` sabit kalır; bu nedenle `item_count` tek başına yeterli değildir, `modified_ts_ms` ile birlikte değerlendirilmelidir.
3. **İmleç Tabanlı (Cursor-Based) Devam Edilebilir Tarama:** Google API Tasarım Rehberi (AIP-158) ve büyük veri akışlarında offset tabanlı sayfalama yerine opak `page_token` / `cursor` kullanılır. İmleç yerel duruma kaydedilerek tarama kesildiğinde veya limit dolduğunda kaldığı sayfadan devam edilir.
4. **Silinen Kayıtların Temizlenmesi (Pruning):** Tam albüm listesi (`Z5xsfc`) hafif bir çağrı olduğundan her senkronizasyonda tüm albüm üstverisi çekilir ve artık sunucuda bulunmayan albümler yerelden temizlenir (`prune_missing=True`).

#### Google Photos'un 20.000 Öğe Sınırı ve Deterministik Bölümleme

Google'ın resmi yardım belgeleri ve Google Photos Library API dokümantasyonu (*"Manage albums"*), hem kişisel hem paylaşılan hem de Canlı Albümler (Live Albums) için **albüm başına 20.000 fotoğraf/video** sert sınırı (hard limit) tanımlar. Bu sınırın aşılması durumunda `add_items_to_album` isteği reddedilir. (Mühendislik analizleri, bu sınırın tarihsel olarak Google Spanner'ın işlem başına mutasyon limiti ve paylaşılan albümlerdeki fan-out senkronizasyon maliyetiyle ilişkili olduğunu göstermektedir.)

Bu sınırı güvenli yönetmek için **deterministik taşma bölümlemesi (deterministic overflow partitioning)** kullanılır:
- Bir albümün mevcut öğe sayısı $C$ ve kapasite sınırı $L$ (örn. $20.000$ veya güvenlik payıyla $19.900$) olsun.
- Kalan kapasite $R = \max(0, L - C)$ olarak hesaplanır.
- Eklenecek öğe sayısı $R$'yi aşarsa, ilk $R$ öğe birincil albüme ayrılır; kalan öğeler deterministik bir adlandırma şemasıyla (`"<Başlık> (2)"`, `"<Başlık> (3)"`, ...) oluşturulan veya mevcut taşma albümlerine dilimlenir.
- Bu adlandırmanın **deterministik** olması kritik önem taşır: aynı plan yeniden çalıştırıldığında veya yeni fotoğraflar eklendiğinde sistem her seferinde aynı taşma albümünü (`"<Başlık> (2)"`) bulup oraya devam eder, rastgele yeni albümler üretmez.

### 4.b. Mevcut Kod Tabanımızla Bağlantı

Projemizdeki `src/auth_and_scraper.py` ve `src/executor.py` dosyaları bu stratejileri uçtan uca uygulamaktadır:

1. **Albüm Delta Senkronizasyonu (`_sync_existing_albums` — `src/auth_and_scraper.py`):**
   - `db.get_album_sync_fingerprints()` ile her albümün önceki `item_count`, `modified_ts_ms`, yerel `stored_photo_rows` ve `stored_sample_count` bilgileri okunur.
   - `can_skip` koşulu; `incremental=True`, `item_count` eşleşmesi, `stored_photo_rows >= album.item_count`, `modified_ts_ms` eşleşmesi ve (uygun kişisel albümse) en az 1 örnek görselin önbellekte bulunması şartlarının tamamı sağlandığında `rpc.get_all_album_items()` çağrısını atlar (`albums_delta_skipped`).
   - `Z5xsfc` üstverisi her seferinde çekilip `prune_missing=True` ile silinmiş albümler temizlenir.
2. **İmleçli Kütüphane Taraması (`run_scan` — `src/auth_and_scraper.py`):**
   - `cursor_key = f"library_scan_cursor:{config.scan.library_source}"` anahtarı altında `lcxiM` sayfalama imleci SQLite `scan_state` tablosunda saklanır.
   - `--resume` ile kaldığı sayfadan devam eder; sayfa ortasında `limit` dolarsa (`broke_mid_page=True`) bir sonraki çalıştırmada veri kaybı olmaması için **mevcut sayfanın imlecini** (`next_page_id`) korur.
3. **20.000 Öğe Sınırı ve Deterministik Taşma Bölümlemesi (`run_execute` — `src/executor.py`):**
   - `item_limit = config.albums.album_item_limit` kullanılarak her hedef albüm için `remaining_cap = max(0, item_limit - current_item_count)` hesaplanır.
   - `remaining_keys` bitene kadar `overflow_idx = 2, 3, ...` ile `f"{resolved_title} ({overflow_idx})"` başlığı üretilir, `validate_thematic_album_title()` güvenlik filtresinden geçirilir, mevcutsa yeniden kullanılır (doluysa bir sonraki indekse geçilir), yoksa `rpc.create_album()` ile oluşturulur.

### 4.c. Uygulanabilir Geliştirme Önerileri

- **Güvenlik Paylı Kapasite Tamponu (Safety Headroom):** Google'ın `Z5xsfc` üstverisindeki `item_count` değeri ile gerçek sunucu durumu arasında eşzamanlı mobil yedeklemeler nedeniyle küçük sapmalar olabilir. Varsayılan `album_item_limit` için $20.000$ yerine $19.900$ (veya `item_count` senkronizasyonunun hemen öncesinde hedef albümün güncel sayısının doğrulanması) kullanmak sınır aşımı kaynaklı toplu retleri önler.
- **Taşma Albümleri İçin `modified_ts_ms` ve Eksik Zaman Damgası Politikası:** Mevcut `modified_matches` mantığı, `album.modified_ts_ms is None` veya `fp.get("modified_ts_ms") is None` olduğunda `True` dönerek albümün değişmediğini varsayar. Eğer Google belirli bir albüm için `modified_ts_ms` döndürmüyorsa, `item_count` aynı kalıp içerik değiştiğinde (1 çıkar + 1 ekle) bu değişiklik yakalanamayabilir; bu tür albümler için periyodik (ör. haftada bir veya `last_synced_at` yaşına göre) zorunlu doğrulama eklenmesi önerilir.
- **Yüksek Su İşareti (High-Water Mark) Tabanlı Artımlı Kütüphane Taraması:** `lcxiM` akışı en yeni fotoğraftan eskiye doğru sıralı geldiğinden, tam tarama tamamlandıktan sonraki rutin günlük/haftalık çalıştırmalarda en son görülen `creation_timestamp` / `media_key` yüksek su işaretine ulaşıldığında taramayı erken durduran (`--incremental-head`) bir mod eklemek kütüphane tarama süresini saniyelere indirebilir.
- **Taşma Albüm Adı ve Tarih Yasağı Uyumluluğu:** `f"{resolved_title} ({overflow_idx})"` biçimi `validate_thematic_album_title()` tarafından test edilir; `overflow_idx` değerinin 2000 gibi bir yıla ulaşması pratikte mümkün olmasa da, parantezli sonek deseninin (`\(\d+\)$`) doğrulayıcıda açıkça muaf tutulması savunmacı tasarım açısından temizdir.

---

## Kaynaklar ve Referanslar

| # | Kaynak / Makale / Proje | Yazar / Kurum | URL |
| :--- | :--- | :--- | :--- |
| 1 | **Deciphering Google's mysterious 'batchexecute' system** | Ryan Kovatch (Medium) | https://kovatch.medium.com/deciphering-google-batchexecute-74991e4e446c |
| 2 | **Working with google batchexecute protocol** | Vladimir Penkov (Medium) | https://medium.com/@penkov.vladimir/working-with-google-batchexecute-protocol-156b1c1bb670 |
| 3 | **pybatchexecute: Python package for Google's batchexecute RPC** | Pierre Nicolas Durette (GitHub) | https://github.com/pndurette/pybatchexecute |
| 4 | **Google Photos Toolkit (GPTK)** | xob0t (GitHub) | https://github.com/xob0t/Google-Photos-Toolkit |
| 5 | **gphotos-cdp: Automated Google Photos Downloader via CDP** | Perkeep Team (GitHub) | https://github.com/perkeep/gphotos-cdp |
| 6 | **gphotos-storage-recovery (batchexecute RPC & CDP Reference)** | nbarari (GitHub) | https://github.com/nbarari/gphotos-storage-recovery |
| 7 | **Updates to the Google Photos APIs: Picker API launch and Library API changes** | Google Developers Blog (2025) | https://developers.googleblog.com/en/google-photos-picker-api-launch-and-library-api-updates |
| 8 | **Updates to the Google Photos APIs (Official Documentation)** | Google for Developers | https://developers.google.com/photos/support/updates |
| 9 | **Patchright Python: Undetected Playwright Automation** | Kaliiiiiiiiii-Vinyzu (GitHub) | https://github.com/Kaliiiiiiiiii-Vinyzu/patchright-python/tree/v1.55.0 |
| 10 | **Patchright vs Playwright: What It Actually Patches (`Runtime.enable`)** | ScrapeWise Technical Analysis | https://scrapewise.ai/blogs/patchright-vs-playwright-2026 |
| 11 | **Patchright vs Rebrowser-Patches: CDP `Runtime.enable` Leak Analysis** | DataResearchTools | https://dataresearchtools.com/patchright-vs-rebrowser-patches-stealth-playwright-patches-compared-2026 |
| 12 | **Exponential Backoff And Jitter** | Marc Brooker, AWS Architecture Blog (2015, updated 2023) | https://aws.amazon.com/blogs/architecture/exponential-backoff-and-jitter |
| 13 | **Timeouts, retries, and backoff with jitter** | Marc Brooker, Amazon Builders' Library | https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter |
| 14 | **Simplifying and Isolating Failure-Inducing Input (`ddmin`)** | Andreas Zeller & Ralf Hildebrandt, *IEEE Trans. Softw. Eng.* 28(2), 2002 | http://www.st.cs.uni-sb.de/papers/tse2002 |
| 15 | **Simplifying and Isolating Failure-Inducing Input (PDF)** | Andreas Zeller & Ralf Hildebrandt (Columbia CS Archive) | https://www.cs.columbia.edu/~junfeng/08fa-e6998/sched/readings/delta-debug-input.pdf |
| 16 | **HTTP Semantics (RFC 9110) — ETags & Conditional Requests Guide** | apiguide.dev / IETF RFC 9110 | https://apiguide.dev/specifications/http-semantics |
| 17 | **Manage albums — Google Photos APIs (20,000-Item Limit & Atomic Batch)** | Google for Developers | https://developers.google.com/photos/library/guides/manage-albums |
| 18 | **Create & edit photo albums — Google Photos Help (20,000 Limit)** | Google Support | https://support.google.com/photos/answer/6128849?hl=en&co=GENIE.Platform%3DAndroid |
| 19 | **Google Photos: In Search of the 20,000 Photos per Album Limit** | Joa Ebert (Engineering Analysis) | https://www.joa-ebert.com/posts/2026-06-04-google-photos-20k |
| 20 | **20000 items per album limit handling discussion (GPTK Issue #2)** | xob0t/Google-Photos-Toolkit (GitHub) | https://github.com/xob0t/Google-Photos-Toolkit/issues/2 |
