# Alan 50: Eklenti Mimarisi, Kanca (Hook) Sistemi ve Kullanıcı Betikleri

> **Kapsam:** Python eklenti ve kanca mimarileri (`pluggy`, `importlib.metadata` entry points, `stevedore`), güvenli sanal alan (sandbox) içi kullanıcı tanımlı kurallar ve bildirimsel DSL'ler (YAML/JSON-Logic, CEL, `simpleeval`, `RestrictedPython` ve AST beyaz listeleme karşılaştırması) ile eklenti izolasyonu, sürümleme ve `src/safety.py` güvenlik kalkanlarının korunması.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Python Eklenti ve Kanca (Hook) Mimarileri

Modern Python uygulamalarında genişletilebilirlik (extensibility), çekirdek iş hattını (pipeline) değiştirmeden üçüncü taraf veya kullanıcı modüllerinin yaşam döngüsüne katılmasını gerektirir. Python ekosisteminde bu amaçla üç temel yapı taşı öne çıkar: **`importlib.metadata` (Entry Points)**, **`pluggy`** ve **`stevedore`**.

#### 1.1.1. Keşif Katmanı: `importlib.metadata` ve Entry Points
Python Packaging User Guide tarafından standartlaştırılan **Entry Points** mekanizması, kurulu paketlerin `pyproject.toml` üzerinden belirli bir grup adı altında bileşen yayımlamasını sağlar:

```toml
[project.entry-points."gphotos_organizer.plugins"]
travel_tagger = "my_gphotos_plugin:TravelTaggerPlugin"
```

Python 3.8+ standart kütüphanesinde yer alan `importlib.metadata.entry_points(group=...)` API'si (eski `pkg_resources` API'sinin yerini almıştır), çalışma zamanında kurulu tüm paketlerin meta verilerini tarayarak yalnızca istenen gruptaki eklentileri tembel (lazy) biçimde keşfeder ve `ep.load()` çağrısı yapılana kadar modülleri içe aktarmaz. Bu sayede başlangıç süresi (startup latency) düşük tutulur.

#### 1.1.2. Kanca Orkestrasyonu: `pluggy` vs. `stevedore`
* **`stevedore`** (OpenStack ekosistemi): `importlib.metadata` üzerine kurulu yüksek seviyeli sürücü/uzantı yöneticileri sunar:
  * `DriverManager`: Tek bir isimli sürücüyü yüklemek için (örn. tek bir depolama veya embedding arka ucu seçimi).
  * `ExtensionManager` / `NamedExtensionManager`: Bir ad alanındaki tüm (veya seçili) uzantıları yüklemek için.
  * `HookManager`: Aynı ada sahip birden çok geri çağrıyı (callback) tetiklemek için.
* **`pluggy`** (`pytest` tarafından geliştirilen kanca çerçevesi): Çoklu eklentilerin aynı yaşam döngüsü noktasına sırayla müdahale etmesi, çıktı üretmesi veya mevcut davranışı sarmalaması gereken iş hattı mimarilerinde endüstri standardıdır. Temel bileşenleri:
  * **`@hookspec` (Kanca Şartnamesi):** Çekirdek uygulamanın sunduğu sözleşmeyi (imza, parametre adları, davranış bayrakları) tanımlar.
  * **`@hookimpl` (Kanca Uygulaması):** Eklentilerin bu sözleşmeyi uygulayan metotlarını işaretler.
  * **`firstresult=True`:** Varsayılan olarak tüm eklentiler çalıştırılıp sonuçlar liste olarak dönerken, bu bayrak `None` dışındaki ilk geçerli sonucu döndüren eklentide zinciri durdurur (karar verici/strateji kancaları için idealdir).
  * **`tryfirst=True` / `trylast=True`:** Normal kanca uygulamalarının çalışma sırasını göreli olarak öne veya arkaya alır.
  * **`hookwrapper=True` (`yield` tabanlı sarmalayıcılar):** Kanca çağrısının öncesini ve sonrasını sarmalar; `outcome = yield` satırıyla alt eklentilerin ürettiği `Result` nesnesini inceleyebilir, metrik toplayabilir veya hata günlüğü tutabilir.
  * **`historic=True`:** Geçmişte tetiklenmiş bir kancaya sonradan kayıt olan eklentilerin, kaydedilmiş argümanlarla geriye dönük çağrılmasını sağlar.
  * **`specname="..."`:** Eklenti içindeki farklı adlı bir fonksiyonun (örn. `custom_prefilter_v2`) standart bir kanca adına bağlanmasını sağlar.
  * **`pm.check_pending()`:** Başlangıçta tüm `@hookimpl` metotlarının geçerli bir `@hookspec` ile eşleştiğini doğrular; eşleşmeyen (yazım hatalı veya eski API'ye ait) kancalar için `PluginValidationError` fırlatarak sessiz hataları önler (`optionalhook=True` hariç).

#### 1.1.3. İş Hattı Yaşam Döngüsü Kancaları (`Hookspec` Tasarımı)
Fotoğraf düzenleme gibi çok aşamalı bir iş hattında (Tarama → Görsel Analiz → Kümeleme/Planlama → Yürütme), dört temel yaşam döngüsü kancası ayrıştırılabilir:

1. **`on_prefilter(photo_view)`**: Görsel analiz (VLM/embedding) maliyeti ödenmeden önce çalışır; `firstresult=True` veya birikimli karar ile teknik gürültü, EXIF/dosya adı örüntüsü veya özel kullanıcı eşiklerine göre fotoğrafı erken eler ya da etiketler.
2. **`on_post_analyze(photo_view, analysis_result)`**: VLM/embedding analizi tamamlandıktan sonra çalışır; ham analiz etiketlerini zenginleştirir veya alana özgü ek sinyaller üretir (ancak çekirdek PII ve tarih temizleme kurallarını aşamaz).
3. **`on_post_plan(plan_view)`**: Kümeleme ve albüm önerileri oluşturulduktan, `plan.json` diske yazılmadan hemen önce çalışır; albüm birleştirme/bölme önerileri veya özel filtreleme uygulayabilir (her çıktı çekirdek tarafından yeniden `validate_thematic_album_title()` doğrulamasından geçirilir).
4. **`on_pre_execute(execution_batch_view)`**: Google Fotoğraflar RPC yazma çağrılarından hemen önce son doğrulama/denetim kapısı olarak çalışır; eklentiye salt okunur özet sunar, doğrudan RPC soketine erişim vermez.

---

### 1.2. Güvenli Sanal Alan (Sandbox) İçi Kullanıcı Kuralları ve Bildirimsel DSL'ler vs. Python `eval`

Kullanıcıların kendi albüm kurallarını (örn. *"kamera modeli X ve etiket 'doğa' ise 'Doğa Yürüyüşleri' albümüne öner"*) tanımlaması istendiğinde, doğrudan Python `eval()` / `exec()` kullanmak **Uzaktan Kod Çalıştırma (RCE)** ve güvenlik kalkanlarını atlama riski doğurur. Python ekosistemindeki yaklaşımların güvenlik karşılaştırması aşağıdadır:

| Yaklaşım | Temel Mekanizma | Bilinen Güvenlik Açıkları / Kaçış Vektörleri | DoS / Kaynak Tüketimi Riski | Önerilen Kullanım Alanı |
| :--- | :--- | :--- | :--- | :--- |
| **`RestrictedPython`** | Python AST'sini yeniden yazarak (`compile_restricted`) `_` özniteliklerini ve tehlikeli yerleşikleri kısıtlar. | **Yüksek Risk:** Python'un dinamik nesne modeli nedeniyle sıkça sanal alan kaçışları (sandbox escape) yaşanmıştır. Örn. üreteç yığın çerçevesi gezintisi (**CVE-2023-37271**, `gi_frame` üzerinden global kapsama erişim) ve `string.Formatter` / yardımcı modül sızıntıları (**CVE-2026-76825**, `sys.modules` erişimi). | Orta-Yüksek (döngü ve karmaşık ifade desteği nedeniyle). | Yalnızca tam güvenilen iç şablonlarda; **güvenilmeyen kullanıcı kuralları için önerilmez**. |
| **`simpleeval`** | `ast.parse(..., mode='eval')` ile ifadeyi ayrıştırıp izin verilen AST düğümlerini yorumlar; `import`, `while`, `def` yasaktır. | **Orta/Yüksek Risk (Bağlama Bağlı):** Basit aritmetik ve sözlük aramaları için tasarlanmıştır; ancak bağlama (context) metotları veya üreteçleri olan zengin Python nesneleri geçirilirse öznitelik zincirleme kaçışları (**CVE-2026-32640**, `gi_frame.f_globals`) oluşabilir. | Orta (büyük üs alma `9**9**9` veya derin iç içe ifadeler süreci dondurabilir; ek sınır gerekir). | Yalnızca düz ilkel tipler (`str`, `int`, `float`, `bool`, `dict`) ile sınırlandırılmış basit formüller. |
| **Özel Python AST Beyaz Listesi (`ast.NodeVisitor`)** | Yalnızca `Expression`, `BoolOp`, `Compare`, `Constant`, `Name`, `Load` gibi katı AST düğümlerine izin verir; `ast.Attribute` ve `ast.Call` engellenir. | **Düşük Risk (Katı Tutulursa):** `ast.Attribute` ve `ast.Call` tamamen kapatılırsa kaçış yüzeyi çok küçüktür; ancak en ufak bir esneklik (metot çağrısı vb.) yeni açıklar doğurabilir. | Düşük (döngü ve çağrı yoksa), ancak ifade derinliği sınırlandırılmalıdır. | Kullanıcının mutlaka Python benzeri mantıksal ifade (`and`/`or`/`==`) yazması gereken dar alanlar. |
| **JSON-Logic (`json-logic` / `python-jsonlogic`)** | Kurallar kod olarak değil, doğrudan JSON/YAML sözlük ağacı (`{"and": [{"==": [{"var": "camera"}, "X"]}, ...]}`) olarak temsil edilir. | **Çok Düşük Risk:** `eval()` hiç kullanılmaz; kayıtlı operatör beyaz listesi (`OperatorRegistry`) dışındaki hiçbir işlem çalışmaz; yığın çerçevesi veya içe aktarma kavramı yoktur. | Çok Düşük (Turing-tam değil, döngü yok; derinlik sınırı kolayca uygulanır). | UI/YAML tabanlı kural oluşturucular, taşınabilir ve denetlenebilir kullanıcı kuralları. |
| **CEL (Common Expression Language)** (`cel-python` / `cel-expr-python`) | Google tarafından tasarlanmış, **Turing-tam olmayan** (non-Turing complete), yan etkisiz, güçlü tipli ifade dili (Kubernetes Admission Control ve IAM'de kullanılır). | **İhmal Edilebilir Risk:** Dil dilbilgisinde döngüler (`for`/`while`), fonksiyon tanımlama, `__builtins__`, `os`/`sys` veya yığın gezintisi kavramları **hiç yoktur**. | Çok Düşük (mikrosaniye mertebesinde deterministik yürütme; `.all()`, `.map()` makroları sınırlı koleksiyonlar üzerinde çalışır). | Karmaşık ama güvenli politika ve albüm eşleştirme kuralları (tek satırlık okunabilir ifadeler). |

#### Mimari Sonuç
Python'un kendi sözdizimini ve çalışma zamanını kara liste veya AST yamalarıyla "kısırlaştırmaya" çalışmak tarihsel olarak sürekli başarısız olan bir köşe kapmaca oyunudur. Kullanıcı tanımlı albüm kuralları için **Turing-tam olmayan bildirimsel bir DSL** (YAML/JSON-Logic veya **CEL**) kullanmak, `src/safety.py` sınırlarının kural ifadeleri üzerinden aşılmasını tasarım aşamasında (by construction) imkânsız kılar.

---

### 1.3. Eklenti İzolasyonu, Sürümleme ve Güvenlik Kalkanı (Safety-Guard) Zorunluluğu

Üçüncü taraf Python eklentileri (gerçek Python kodu çalıştıran `pluggy` paketleri) ile bildirimsel kullanıcı kuralları farklı tehdit modellerine sahiptir:

#### 1.3.1. Yetenek Tabanlı Güvenlik (Capability-Based Security) ve Salt Okunur DTO'lar
Eklentilere ham veritabanı bağlantısı (`Database`), yapılandırma nesnesi, `gphotos_rpc` istemcisi veya ham fotoğraf/kişi sözlükleri **doğrudan verilmemelidir**:
* **Değişmez Veri Aktarım Nesneleri (Immutable DTOs):** Eklenti kancalarına yalnızca `@dataclass(frozen=True)` veya Pydantic `model_copy` / `frozen=True` ile oluşturulmuş, `types.MappingProxyType` ile sarılmış salt okunur görünümler (`PhotoView`, `PlanView`) aktarılmalıdır.
* **PII ve Kişi Adı Sızdırmama:** `PrivacyConfig.send_person_names_to_llm` politikası gereği kişi adları ve hassas konum/hesap bilgileri eklenti bağlamına ya hiç konmamalı ya da yalnızca anonimleştirilmiş küme kimlikleri olarak sunulmalıdır.
* **RPC Sınırının Merkezileştirilmesi:** Eklentiler asla doğrudan ağ/RPC çağrısı yapmamalı, yalnızca yapılandırılmış **niyet/öneri nesneleri** (örn. `TagSuggestion`, `FilterDecision`) döndürmelidir. Gerçek RPC çağrıları yalnızca çekirdek yürütücüde (`src/executor.py` -> `src/gphotos_rpc.py`) ve `assert_rpc_allowed()` denetiminden geçerek çalışmalıdır.

#### 1.3.2. Çalışma Zamanı İzolasyon Katmanları
Güvenilmeyen üçüncü taraf eklentiler çalıştırılacaksa, Python süreç içi (in-process) koruma tek başına yeterli değildir:
1. **PEP 578 (`sys.addaudithook`) — Gözlemlenebilirlik ve İhlal Tespiti:**
   * Python 3.8+ ile gelen `sys.addaudithook(hook_fn)`, `subprocess.Popen`, `open`, `socket.connect`, `ctypes` gibi kritik olayları yakalar ve bir kez eklendikten sonra **kaldırılamaz**.
   * *Sınırları:* PEP 578 resmi olarak tam bir sanal alan değildir; C uzantıları veya bellek manipülasyonuyla atlatılabilir ve senkron çalıştığı için performans maliyeti vardır. Ancak ağ/dosya erişimini engellemek ve SIEM/denetim günlüğü üretmek için güçlü bir ikinci savunma hattıdır.
2. **Alt Süreç (Subprocess) + OS Kısıtlamaları:**
   * Eklentiyi ayrı bir süreçte JSON-RPC/stdin-stdout üzerinden çalıştırmak bellek izolasyonu sağlar; ancak Linux `seccomp`/`cgroups` veya Windows Job Objects olmadan dosya/ağ erişimi ve CPU/RAM kotaları zordur, süreç başlatma maliyeti yüksektir.
3. **WebAssembly (`Wasmtime` + `Pyodide`) — Yetenek Tabanlı Katı Sanal Alan:**
   * **Wasmtime**, doğrusal bellek izolasyonu (linear memory sandbox), yakıt/komut sayacı (fuel metering ile sonsuz döngü koruması) ve **WASI (WebAssembly System Interfaces)** üzerinden sıfır-güven yetenek modeli sunar: açıkça izin verilmeyen hiçbir dosya veya ağ soketine erişilemez.
   * **Pyodide** (Wasm'a derlenmiş CPython) tek başına tarayıcı/JS ortamında nesne modeli kaçışlarına maruz kalabilse de, **Wasmtime içinde WASI kısıtlamalarıyla** çalıştırıldığında hem Python ekosistemini hem de donanım/VM düzeyinde bellek ve ağ izolasyonunu birlikte sağlar.

#### 1.3.3. Eklenti Sürümleme ve API Uyumluluğu
* **SemVer (Semantic Versioning) Sözleşmesi:** `MAJOR.MINOR.PATCH` şeması yalnızca çekirdek uygulama için değil, eklenti kanca sözleşmesi (`PLUGIN_API_VERSION = "1.0.0"`) için de uygulanmalıdır.
* **Geriye Dönük Uyumlu Evrim:**
  * `@hookspec` imzalarına yeni parametreler yalnızca varsayılan değerlerle eklenmeli (`MINOR` artışı) veya isteğe bağlı alanlar içeren versiyonlu DTO'lar kullanılmalıdır.
  * Zorunlu parametre kaldırma veya imza değişikliği `MAJOR` sürüm kırılması sayılmalıdır.
  * Eklenti manifestosunda (`pyproject.toml` veya `plugin.yaml`) `min_api_version` / `max_api_version` belirtilmeli; yükleyici uyumsuz eklentileri başlatmadan reddetmeli ve `pm.check_pending()` ile geçersiz kanca adlarını erken yakalamalıdır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımız incelendiğinde, eklenti ve kullanıcı kuralı katmanının doğrudan entegre olacağı ve **asla zayıflatılmaması gereken** üç kritik güvenlik ve mimari dayanak noktası görülmektedir:

1. **Sıkı RPC Beyaz Listesi ve Yıkıcı İşlem Yasağı (`src/safety.py` ve `src/gphotos_rpc.py`):**
   * `src/safety.py` içinde `READ_RPC_IDS` (`lcxiM`, `EzkLib`, `EWgK9e`, `Z5xsfc`, `snAcKc`), `WRITE_RPC_IDS` (`OXvT9d`, `E1Cajb`), `SHARED_WRITE_RPC_IDS` (`laUYf`) ve kalıcı olarak engellenmiş `FORBIDDEN_RPC_IDS` (`XwAOJf`, `ycV3Nd`, `LjmOue`, `w7TP3c`, `StLnCe`, `Pp2Xxe`, `EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd`) tanımlıdır.
   * `src/gphotos_rpc.py` (satır 495) her RPC çağrısından önce `assert_rpc_allowed(...)` kontrolünü zorunlu kılar. Herhangi bir eklentiye `gphotos_rpc` nesnesi verilmemeli; eklentiler yalnızca salt okunur meta veri/plan çıktısı üretebilmelidir.

2. **Tarihsiz Tematik Albüm Başlığı Kuralı (`validate_thematic_album_title`):**
   * `src/safety.py` (satır 204) içinde tanımlı `validate_thematic_album_title(title)` ve `strip_date_tokens(text)` (satır 241), tarih, ay, yıl, çeyrek, mevsimsel zaman etiketi ve tekil etkinlik başlıklarını reddeder.
   * Bu koruma halihazırda dört katmanda uygulanmaktadır: `src/vision_analyzer.py` (satır 294, 300, 307), `src/cluster_planner.py` (satır 507, 516, 1251, 1790), `src/executor.py` (satır 225, 295, 333) ve `src/preview_report.py` (satır 260).
   * Kullanıcı tanımlı kural DSL'i veya `on_post_plan` eklentisi bir hedef albüm başlığı önerdiğinde veya değiştirdiğinde, çekirdek `run_plan()` / `run_execute()` hattı bu başlığı **zorunlu olarak** `validate_thematic_album_title()` ve `is_existing_album_eligible()` süzgecinden yeniden geçirmelidir.

3. **Yapılandırma ve Gizlilik Sınırları (`src/config.py` ve `main.py`):**
   * `src/config.py` Pydantic v2 `BaseModel` hiyerarşisini (`AppConfig`, `ScanConfig`, `AlbumsConfig`, `VisionConfig`, `ClusteringConfig`, `PrivacyConfig`, `PathsConfig`) `yaml.safe_load` + `AppConfig.model_validate(raw)` ile yükler. Kullanıcı tanımlı bildirimsel kurallar (`rules` veya `plugins` bölümü) aynı Pydantic şema doğrulamasına kolayca eklenebilir.
   * `PrivacyConfig.send_person_names_to_llm` (`False` varsayılanı) `src/vision_analyzer.py` (satır 963, 969) ve `src/cluster_planner.py` (satır 983) tarafından korunmaktadır. Eklenti DTO'ları da varsayılan olarak kişi adlarını içermemelidir.
   * `main.py` içindeki CLI komutları (`scan`, `analyze` -> `run_analyze`, `plan` -> `run_plan`, `execute` -> `run_execute`), `pluggy` `PluginManager` başlatma ve `check_pending()` doğrulaması için doğal giriş noktasıdır.

---

## 3. P0 / P1 / P2 Önerileri

### P0 — Zorunlu Güvenlik ve Sözleşme Temeli
1. **Bildirimsel Kural Motoru (Python `eval` / `RestrictedPython` Yasağı):**
   * `config.yaml` içinde kullanıcı tanımlı albüm eşleştirme/ön-filtreleme kuralları için `eval()`, `exec()`, `RestrictedPython` ve `simpleeval` kullanmayın. Bunun yerine **CEL (`cel-python`)** veya **JSON-Logic** tabanlı, Turing-tam olmayan ve Pydantic ile şema doğrulaması yapılan bir kural motoru kurun.
   * Kural çıktılarının ürettiği tüm hedef albüm adlarını `src/safety.py` içindeki `validate_thematic_album_title()` ve `explain_existing_album_eligibility()` kapılarından zorunlu olarak geçirin.
2. **Salt Okunur DTO ve Çekirdek Kalkanı:**
   * Eklenti veya kural motoru bağlamına `Database`, `AppConfig` (ham) veya `gphotos_rpc` nesnelerini asla vermeyin. Yalnızca `frozen=True` Pydantic/dataclass görünümleri (`PhotoContext`, `PlanProposalView`) ve `MappingProxyType` aktarın; `PrivacyConfig.send_person_names_to_llm=False` iken kişi adlarını maskeleyin/çıkarın.

### P1 — Eklenti Çerçevesi ve Yaşam Döngüsü Entegrasyonu
1. **`pluggy` + `importlib.metadata` Tabanlı Kanca Sistemi:**
   * `gphotos_organizer.plugins` entry point grubuyla `pluggy.PluginManager` kurun; `@hookspec` sözleşmesinde `on_prefilter`, `on_post_analyze`, `on_post_plan` ve `on_pre_execute` kancalarını tanımlayın.
   * Başlangıçta `pm.check_pending()` çalıştırarak uyumsuz veya hatalı `@hookimpl` tanımlarını erkenden reddedin.
2. **API Sürümleme Sözleşmesi:**
   * Kanca sözleşmesini SemVer (`PLUGIN_API_VERSION = "1.0.0"`) ile sürümleyin; yeni parametreleri yalnızca geriye dönük uyumlu varsayılan değerlerle veya versiyonlu DTO'larla ekleyin.
3. **PEP 578 Denetim Kancası (Audit Hook) Politikası:**
   * Üçüncü taraf eklentiler etkinleştirildiğinde `sys.addaudithook` ile beklenmedik `subprocess.Popen` veya yetkisiz ağ/dosya erişimlerini denetim günlüğüne yazın (güvenli modda engelleyin).

### P2 — Gelişmiş İzolasyon ve Ekosistem
1. **Wasmtime / Pyodide İzolasyonu:**
   * İleride topluluk eklentileri (untrusted third-party plugins) desteklenecekse, bunları süreç içi `pluggy` yerine **Wasmtime + Pyodide** veya kısıtlı alt süreç (subprocess + JSON-RPC) içinde, WASI ağ/dosya yetenekleri kapalı ve yakıt/zaman aşımı sınırlarıyla çalıştırın.
2. **Kural Test ve Önizleme Komutu:**
   * `main.py` altına kullanıcı kurallarını ve eklentileri Google Fotoğraflar'a yazmadan kuru çalıştıran (`dry-run`) bir `test-rules` / `doctor` denetim adımı ekleyin.

---

## 4. Kaynaklar ve Referanslar

| Başlık / Konu | Tür | URL |
| :--- | :--- | :--- |
| Pluggy Official Documentation (`hookspec`, `hookimpl`, `PluginManager`, `check_pending`) | Resmi Dokümantasyon | https://pluggy.readthedocs.io/en/stable/ |
| Python Packaging User Guide — Entry Points Specification | Resmi Standart | https://packaging.python.org/en/latest/specifications/entry-points/ |
| Python Standard Library — `importlib.metadata` | Resmi Dokümantasyon | https://docs.python.org/3/library/importlib.metadata.html |
| OpenStack Stevedore Documentation (`DriverManager`, `HookManager`, `ExtensionManager`) | Resmi Dokümantasyon | https://docs.openstack.org/stevedore/latest/ |
| Common Expression Language (CEL) Official Specification & Site | Resmi Dokümantasyon | https://cel.dev/ |
| `cel-python` Package on PyPI | Paket / Kütüphane | https://pypi.org/project/cel-python/ |
| JSON-Logic Official Specification | Resmi Dokümantasyon | https://jsonlogic.com/ |
| `simpleeval` Package on PyPI | Paket / Kütüphane | https://pypi.org/project/simpleeval/ |
| RestrictedPython Official Documentation | Resmi Dokümantasyon | https://restrictedpython.readthedocs.io/ |
| RestrictedPython Security Advisory (CVE-2023-37271 — Generator Frame Escape) | Güvenlik Bülteni (GitHub) | https://github.com/zopefoundation/RestrictedPython/security/advisories |
| PEP 578 — Python Runtime Audit Hooks (`sys.addaudithook`) | Python Enhancement Proposal | https://peps.python.org/pep-0578/ |
| Wasmtime — Fast and Secure Runtime for WebAssembly & WASI | Resmi Dokümantasyon | https://wasmtime.dev/ |
| Pyodide — Python Distribution for WebAssembly | Resmi Dokümantasyon | https://pyodide.org/ |
| Semantic Versioning 2.0.0 | Standart Şartnamesi | https://semver.org/ |
