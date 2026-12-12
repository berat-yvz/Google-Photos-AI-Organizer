# Kaos Mühendisliği, Tanılama ve Kendi Kendini İyileştirme (Domain 34)

> **Kapsam:** Yerel-öncelikli (local-first) Python + SQLite + Tarayıcı-RPC + VLM boru hatlarında (pipeline) hata enjeksiyonu (fault injection), gizlilik korumalı tanı paketleri (`support bundle`) ve deterministik altın set (golden-set) regresyon tekrarı (replay) mimarileri.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 RPC Şema Kayması, SQLite Kilit Çekişmesi ve Kısmi Ağ Kesintileri İçin Kaos ve Hata Enjeksiyonu Testleri

Dağıtık sistemler için geliştirilen **Netflix Kaos Mühendisliği İlkeleri** (*Principles of Chaos Engineering*), sistemin "kararlı durum" (*steady state*) davranışını ölçülebilir çıktılar üzerinden hipoteze bağlamayı ve gerçek dünya arızalarını kontrollü biçimde enjekte ederek sistemin dayanıklılığını doğrulamayı esas alır. Netflix'in **FIT (Failure Injection Testing)** ve **ChAP (Chaos Automation Platform)** mimarileri, hata enjeksiyonunu doğrudan üretim veya test trafiğindeki kritik soyutlama katmanlarına (RPC istemcisi, kalıcılık katmanı, önbellek) yerleştirir; böylece istemci perspektifinden her türlü aşağı akış arızası ya bir **hata yanıtı** ya da **gecikme artışı** olarak modellenir.

Yerel-öncelikli bir Python + Tarayıcı-RPC boru hattında bu ilkeler üç temel arıza eksenine uyarlanır:

1. **RPC Şema Kayması ve Kısmi Yük Kesintileri (Schema Drift & Truncated JSON):**
   * **Filibuster** (SoCC '21) ve **mcp-test-harness** gibi modern servis-düzeyi hata enjeksiyonu yaklaşımları, işlevsel test paketlerini genişleterek `delay_ms`, `503`, `truncate` (kısmi/kesilmiş gövde) ve `schema_drift` (JSON anahtar yeniden adlandırma/eksiltme) arızalarını tek tek test işaretçileriyle enjekte eder.
   * **Microsoft Dev Proxy** dokümantasyonu, gerçek API bağımlılıklarını taklit ederken yalnızca statik mock yazmanın SDK yeniden deneme (retry) politikalarını ve gerçek hata biçimlerini kaçırdığını vurgular; bunun yerine gerçek ağ trafiğini kesip (intercept) `429` (`Retry-After` başlığıyla), `5xx` veya yapay gecikme enjekte etmeyi önerir.
   * Tarayıcı içi `fetch` kullanan sistemlerde **Playwright `page.route()`** API'si, `route.fulfill()` ile kesilmiş/bozuk `batchexecute` JSON gövdeleri veya HTTP `429`/`503` yanıtları döndürmek, `route.abort('connectionreset' | 'internetdisconnected' | 'connectionaborted')` ile ise ağ katmanı kopmalarını simüle etmek için doğrudan kullanılabilir.

2. **SQLite Kilit Çekişmesi (`SQLITE_BUSY` / `SQLITE_BUSY_SNAPSHOT`) ve Transaction Kilit Yükseltmesi:**
   * SQLite resmi hata kodu belgeleri ve güncel deneysel ölçümler, Python `sqlite3` varsayılan `timeout=5.0` (veya `PRAGMA busy_timeout`) ayarının her kilit hatasını çözmediğini ortaya koymaktadır.
   * Özellikle **WAL (Write-Ahead Logging)** modunda `BEGIN DEFERRED` (Python `sqlite3` varsayılanı) ile başlayıp önce `SELECT` (okuma) ardından `UPDATE`/`INSERT` (yazma) yapan bir işlem, başka bir bağlantı arada commit yaparsa **kilit yükseltme** sırasında `SQLITE_BUSY_SNAPSHOT` (genişletilmiş kod `517`) hatası alır ve **`busy_timeout` hiç beklemeden milisaniyeler içinde başarısız olur**.
   * Çözüm: Yazma olasılığı olan tüm işlemlerde `isolation_level=None` (veya Python 3.12+ `autocommit=True`) ile bağlantıyı açıp açıkça `BEGIN IMMEDIATE` başlatmaktır; SQLite garantisiyle `BEGIN IMMEDIATE` başarılı olursa `COMMIT`'e kadar `SQLITE_BUSY` oluşmaz. Ayrıca kısa ömürlü çoklu okuyucu süreçlerde WAL `-shm` yaşam döngüsü nedeniyle `PRAGMA busy_timeout` değeri `0` bırakıldığında salt-okunur sorgular bile `SQLITE_BUSY` alabilmektedir.

3. **Kısmi Ağ Kesintileri ve İdempotent Checkpoint Kurtarma (Idempotent Recovery):**
   * **Ray Core RPC Fault Tolerance** rehberi, her RPC'nin üç ayrı senaryoda test edilmesini zorunlu kılar: (a) istek hiç gitmeden istemci hatası (*request failure*), (b) sunucu işledikten sonra yanıt dönerken kopma (*response failure*), (c) uzun süreli çağrı sunucuda sürerken yeniden deneme (*in-flight failure*).
   * **Baris Kode Python/Go Kaos Testi** deseni, üretim altyapısı kurmadan zamanlayıcıyı (`asyncio.sleep` / `time.sleep`) sahteleyerek (fake sleep) 500+ işi milisaniyeler içinde koşturup yeniden deneme sınırlarını, jitter/backoff eğrisini, idempotency anahtarlarını ve yarım kalmış batch'lerin tekrarlanabilirliğini doğrular.

---

### 1.2 Gizlilik Korumalı Destek ve Çökme Tanılama Paketleri (`doctor --export-support-bundle`)

Bulut-yerel ve yerel araçlarda tanı paketi (*support bundle*) ihracı için endüstri standartları (**Troubleshoot.sh**, **Distr**, **Atlassian Support Zip**, **Uptime-Watcher ADR-032**, **Olivares Support Bundle**, **Honua Python SDK**) üç katmanlı bir **fail-closed (varsayılan olarak reddeden)** gizlilik mimarisi tanımlar:

1. **Üç Sınıflı Veri Taksonomisi (ADR-032 & Olivares):**
   * **Asla İzin Verilmeyen Gizliler (Secrets):** API anahtarları (`GEMINI_API_KEY`), OAuth/oturum çerezleri, Google `auth_key`, `SNlM0e`/`FdrFJe` token'ları, `Authorization` / `Cookie` başlıkları.
   * **Kısıtlı / Kullanıcı İçeriği (Restricted PII):** Dosya adları, yerel dosya yolu kullanıcı adları (`os.path.expanduser` / home dizinleri), GPS enlem/boylam koordinatları, Google `media_key` / `dedup_key` değerleri, albüm başlıkları ve e-posta adresleri.
   * **İzin Verilen Operasyonel Tanı (Allowed Diagnostics):** Uygulama/Python/SQLite sürümü, `PRAGMA user_version`, `PRAGMA quick_check`, tablo satır sayıları ve durum dağılımları (`pending`, `analyzed`, `organized`, `failed`), disk boyutları, varsayılan yapılandırmadan sapma farkları (*config diff*) ve anonimleştirilmiş hata izleri (*tracebacks*).

2. **Yapısal Güvenceler (Structural Guarantees) ve Kararlı Psödonimizasyon:**
   * **Kapalı İzin Listesi (Closed Allowlist):** Olivares ve Honua SDK örneklerinde olduğu gibi, pakete girecek dosyalar ve yapılandırma anahtarları açık bir izin listesiyle sınırlandırılır; izin listesinde olmayan her yapılandırma değeri `[REDACTED]` ile değiştirilir. `honua doctor` yaklaşımı, ham istek/yanıt gövdelerini asla diske yazmaz; yalnızca bayt boyutu ve SHA-256 özeti tutar.
   * **Kararlı Psödonimizasyon (Stable Pseudonymization):** Atlassian Support Zip ve Atlas AVD modellerinde olduğu gibi, aynı `media_key` veya albüm anahtarı birden fazla hata satırında geçiyorsa, paket içinde korelasyonu korumak için **oturuma özel tuzlanmış tek yönlü hash** (ör. `mkey_<8-hex>` veya `album_<8-hex>`) kullanılır.
   * **Fail-Closed Son Muhafız (Final Guard):** Paket `.zip` / `.tar.gz` arşivine yazılmadan hemen önce tüm metin çıktıları bir **sabit nokta taramasından (fixed-point scan)** geçirilir; regex veya entropi tabanlı tarayıcı hâlâ gizli anahtar kalıbı (`AIza...`, `Bearer ...`, `authkey=...`, tam GPS koordinatı) yakalarsa ihracı iptal eder veya maskeler. Troubleshoot.sh dokümantasyonu, örüntü tabanlı maskelemenin tek başına %100 garanti olmadığını, kullanıcının ihracı onaylamadan önce özeti görmesi gerektiğini vurgular (**User-Initiated Export Only**).

---

### 1.3 VLM Prompt Düzenlemeleri ve Kümeleme Eşik Ayarı İçin Otomatik Altın-Set Regresyon Tekrarı

VLM (Vision-Language Model) prompt değişiklikleri ve kümeleme hiperparametre ayarları, geleneksel birim testleriyle yakalanamayan semantik kaymalara yol açar. Literatür ve pratik CI/CD şablonları (**Promptfoo**, **DeepEval**, **pytest-recording / VCR.py**, **Langfuse**, **scikit-learn**) üç katmanlı bir regresyon kapısı (*regression gate*) önerir:

1. **Çok Modlu (Multimodal) Altın Set ve Deterministik Kontrat Testleri (Promptfoo + VCR):**
   * **Promptfoo**, YAML tabanlı test senaryolarında yerel görselleri (`file://images/sample.jpg` -> base64) doğrudan VLM sağlayıcılarına (`google:gemini-*`) besleyebilir; `contains-json`, JSON Schema doğrulama, gecikme (`latency`) ve maliyet (`cost`) eşikleri gibi **deterministik sert kontratları** ucuz ve hızlı biçimde çalıştırır.
   * CI ortamında canlı VLM API maliyetini ve belirsizliğini sıfırlamak için **VCR.py / `pytest-recording`** (`@pytest.mark.vcr`, varsayılan `--record-mode=none` ile ağ erişimini engelleyerek) kaydedilmiş HTTP kasetlerini deterministik olarak tekrar oynatır; Promptfoo'nun `echo` veya önceden hesaplanmış `providerOutput` modu ise kaydedilmiş VLM JSON çıktıları üzerinden yalnızca ayrıştırıcı (parser) ve karar mantığı regresyonlarını sıfır maliyetle test eder.

2. **Bileşen Düzeyi ve Yapısal Değerlendirme (DeepEval):**
   * **DeepEval**, `pytest` ile doğrudan bütünleşir (`deepeval test run`); `@observe()` izleme dekoratörleriyle uçtan uca yerine **bileşen düzeyinde** (ör. yalnızca VLM etiketleme çıktısı veya yalnızca kümeleme planlayıcısı) skorlama yapar ve `Golden` veri setlerini JSON/CSV üzerinden yükler.
   * **Numoru `agent-evals-template`** yaklaşımı, `main` dalındaki özet skoru (`summary.json`) temel çizgi (baseline) olarak saklayıp her PR'da `--threshold 0.05` gibi bir **regresyon delta kapısı** ile birleştirmeyi önerir.

3. **Kümeleme Kalitesi Metrikleri: ARI, NMI ve B-Cubed:**
   * **scikit-learn** (`adjusted_rand_score`, `normalized_mutual_info_score`, `adjusted_mutual_info_score`), etiket permütasyonlarından bağımsız olarak kümeleme uyumunu ölçer:
     * **ARI (Adjusted Rand Index):** Çiftler arası tutarlılığı şansa göre düzeltir; rastgele atama için beklenen değer `0.0`, mükemmel eşleşme `1.0`'dır.
     * **NMI / AMI (Normalized / Adjusted Mutual Information):** Bilgi kuramsal uyumu `[0, 1]` aralığında ölçer; küçük örneklem veya yüksek küme sayısında NMI'nın şans yanlılığını gidermek için AMI tercih edilir.
   * **B-Cubed Precision & Recall** (**Amigó et al., 2009**, *Discover Computing / Information Retrieval*): Yalnızca ARI/NMI ile yakalanamayan dört biçimsel kısıtı — özellikle küçük gürültü kümelerinin büyük kümelere karışmasını cezalandıran **Rag Bag** kısıtını — aynı anda sağlayan tek metrik ailesidir. Her öğe için bireysel kesinlik ($P_i = \frac{|C_i \cap L_i|}{|C_i|}$) ve duyarlılık ($R_i = \frac{|C_i \cap L_i|}{|L_i|}$) hesaplanıp harmonik ortalama ($F_1$) alınır; albüm kümelemesinde "yanlışlıkla birleştirilen alakasız fotoğraflar" ile "gereksiz bölünen tekil etkinlikler" arasındaki dengeyi PR bazında izlemek için idealdir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımız halihazırda güçlü yapı taşlarına sahip olmakla birlikte, Domain 34 kapsamında somut test ve tanılama boşlukları barındırmaktadır:

* **`src/gphotos_rpc.py` (`GPhotosRpcClient`, `parse_wrb_fr_response`, `apply_with_bisection`):**
  * `parse_wrb_fr_response()` şu an yalnızca ilk `wrb.fr` satırını `json.loads` ile ayrıştırıyor; kesilmiş JSON (`JSONDecodeError`), boş zarf (`MissingPayloadError`) veya Google şema indeksi kaymaları (`safe_get(item_data, -1, "72930366", ...)`) için birim/kaos test kancaları olsa da **Playwright `page.route()` tabanlı en-uç hata enjeksiyonu** (HTTP `429`, `503`, kesilmiş gövde, `401/403` sonrası `WIZ_global_data` yenileme döngüsü) otomatik kaos paketinde sistematikleştirilmemiştir.
  * `make_api_request()` içindeki `MAX_RETRIES = 3` ve lineer bekleme (`RETRY_BASE_DELAY_SEC * attempt`), gerçek zamanlı `asyncio.sleep` bağımlılığı nedeniyle hızlı kaos simülasyonları için enjekte edilebilir bir saat/uyku soyutlamasına sahip değildir.
  * `apply_with_bisection()` deterministik reddedilmeleri (`retryable=False`) ikili bölme ile izole ediyor ve `max_rejections_without_success=50` devre kesicisi içeriyor; ancak yarıda kesilmiş bir batch'in (`left` başarılı, `right` ağ kopması) ardından gelen ikinci `run_execute()` koşusunun idempotent kaldığını doğrulayan hata enjeksiyonu testleri güçlendirilebilir.

* **`src/executor.py` (`run_execute`, `create_sqlite_backup`) & `src/database.py` (`Database`):**
  * `Database.__init__()` `sqlite3.connect(..., timeout=30.0)` ve `PRAGMA journal_mode=WAL;` kullanıyor; ancak bağlantı varsayılan `isolation_level` ile açıldığı için eşzamanlı okuma-ardından-yazma işlemlerinde `BEGIN DEFERRED` -> `SQLITE_BUSY_SNAPSHOT` riski taşır.
  * `run_execute()` faz-4 yazma döngüsünde her chunk sonrası `db.mark_actions_completed(...)` ile checkpoint alıyor ve `create_sqlite_backup()` ile sıcak yedek üretiyor; bu mekanizma kaos testlerinde **"chunk ortasında `KeyboardInterrupt` / ağ kopması / `SQLITE_BUSY` sonrası kurtarma"** senaryosu için mükemmel bir hedef oluşturuyor.

* **`src/maintenance.py` (`run_doctor`) & `vision_analyzer.py` / `cluster_planner.py`:**
  * `run_doctor()` halihazırda `PRAGMA quick_check`, kuyruk sayıları (`pending_count`, `unembedded_non_noise`, `missing_taken_at`, `legacy_taxonomy`), disk boyutları ve `.env` / `GEMINI_API_KEY` varlık kontrolünü Rich tablosuyla raporlamaktadır. Ancak dışa aktarılabilir, gizlilik-temizlenmiş bir `--export-support-bundle` (JSON/ZIP) çıktısı henüz yoktur; mevcut durumda `logs/` veya `config.yaml` paylaşımı manuel yapılırsa kişisel albüm adları, dosya adları veya anahtar sızıntısı riski doğar.
  * `vision_analyzer.py` ve `cluster_planner.py` değişikliklerinde prompt veya kümeleme eşiklerinin etkisini ölçen otomatik bir altın-set replay ve ARI/NMI/B-Cubed delta kapısı henüz CI boru hattına entegre edilmemiştir.

---

## 3. Önceliklendirilmiş Eylem Planı (P0 / P1 / P2)

### P0 — Kritik Güvenlik, Gizlilik ve Veri Bütünlüğü
1. **`doctor --export-support-bundle` Komutu ve Fail-Closed Maskeleme Katmanı:**
   * `src/maintenance.py` içine `export_support_bundle(config, out_path)` ekleyin.
   * **İçerik (Allowlist):** `PRAGMA user_version`, `PRAGMA quick_check`, tablo satır sayıları ve `status` dağılımları, varsayılan `AppConfig` ile farklar (*config diff*, gizli alanlar hariç), son yürütme loglarının anonimleştirilmiş özetleri ve normalize edilmiş Python traceback'leri.
   * **Maskeleme (Redactor + Final Guard):** `GEMINI_API_KEY`, `SNlM0e`/`FdrFJe`, `auth_key` ve URL sorgu parametrelerini `[REDACTED]` yapın; `media_key`, `dedup_key`, `album_media_key` değerlerini tek yönlü tuzlanmış kısa hash'e (`mkey_a1b2c3d4`) dönüştürün; dosya adlarını, yerel kullanıcı yollarını (`<HOME>/...`), GPS koordinatlarını ve albüm başlıklarını tamamen çıkarın. Arşivi yazmadan önce sabit-nokta gizli veri tarayıcısından geçirip sızıntı tespitinde ihracı durdurun.
2. **SQLite `BEGIN IMMEDIATE` ve Eşzamanlılık Sertleştirmesi:**
   * `Database` yazma işlemlerinde (özellikle `mark_actions_completed`, `mark_actions_failed`, `sync_plan_actions_for_execution`) `BEGIN IMMEDIATE` kullanımını zorunlu kılın ve `SQLITE_BUSY` / `SQLITE_BUSY_SNAPSHOT` simülasyon testlerini ekleyin.

### P1 — Kaos Testi ve Altın-Set Regresyon Kapısı
3. **RPC ve Ağ Kaos Test Paketi (`tests/chaos/`):**
   * `GPhotosRpcClient` ve `run_execute` için sahte saat/uyku (`sleep_fn`) enjeksiyonu ve Playwright `page.route()` / mock transport katmanı üzerinden:
     * Kesilmiş `batchexecute` JSON yanıtı (`parse_wrb_fr_response`),
     * Şema kayması (beklenmeyen indeks/null alanlar),
     * Batch ortasında HTTP `429` / `503` ve `401` oturum yenileme,
     * `apply_with_bisection` kısmi başarısı + ikinci koşuda idempotent checkpoint devamlılığı
     senaryolarını otomatik testlere bağlayın.
4. **Altın-Set (Golden-Set) VLM + Kümeleme Regresyon Tekrarı:**
   * 30–50 temsili (anonim/sentetik veya izinli) fotoğraftan oluşan sürümlenmiş bir altın set (`evals/golden_photos.yaml`) oluşturun.
   * **VCR / Önceden Kaydedilmiş Çıktı Katmanı:** `pytest-recording` (`--record-mode=none`) veya Promptfoo YAML yapılandırması ile canlı API çağrısı yapmadan `vision_analyzer.py` JSON kontratını doğrulayın; prompt değişikliklerinde Promptfoo/DeepEval ile semantik kaliteyi ölçün.
   * **Kümeleme Regresyon Kapısı:** `cluster_planner.py` için `scikit-learn` `adjusted_rand_score` (ARI), `adjusted_mutual_info_score` (AMI/NMI) ve B-Cubed $F_1$ skorlarını hesaplayan bir pytest değerlendiricisi ekleyin; ana dal temel çizgisine göre $\Delta > 0.03$ düşüşte PR'ı uyarın/durdurun.

### P2 — Gözlemlenebilirlik ve İleri Düzey Dayanıklılık
5. **Sabit Durum (Steady-State) Hipotez Panosu ve İsteğe Bağlı Chaos-Smoke CLI Bayrağı:**
   * Geliştirici ortamında `--dry-run` ile birlikte çalışabilen hafif bir hata enjeksiyonu profili (`--chaos-profile rpc_429,sqlite_busy`) ekleyerek her büyük sürüm öncesi kurtarma süresini (MTTR) ve bisection oranını otomatik raporlayın.
6. **Geri Bildirim Döngüsüyle Altın Set Genişletme:**
   * `doctor --export-support-bundle` ile yakalanan (ve kullanıcı onayıyla anonimleştirilen) gerçek uç durum şema kaymalarını otomatik olarak `tests/chaos/fixtures/` ve `evals/golden_photos.yaml` içine ekleyen standart bir katkı şablonu oluşturun.

---

## 4. Kaynaklar ve Referanslar

| Başlık | Alan / Konu | URL |
|---|---|---|
| Principles of Chaos Engineering | Kaos Mühendisliği Temel İlkeleri | http://principlesofchaos.org/?lang=ENcontent |
| FIT: Failure Injection Testing (Netflix TechBlog) | RPC / İstemci Katmanı Hata Enjeksiyonu | http://techblog.netflix.com/2014/10/fit-failure-injection-testing.html |
| A Platform for Automating Chaos Experiments (ChAP, arXiv:1702.05849) | Otomatik Kaos Deneyleri & Hata/Gecikme Modeli | https://arxiv.org/html/1702.05849v1 |
| Service-Level Fault Injection Testing (Filibuster, ACM SoCC '21) | Geliştirme Aşamasında Servis Düzeyi Hata Enjeksiyonu | https://dl.acm.org/doi/10.1145/3472883.3487005 |
| What Is Chaos Testing? (Microsoft Dev Proxy) | HTTP 429, 5xx ve Gecikme Enjeksiyonu | https://learn.microsoft.com/en-us/microsoft-cloud/dev/dev-proxy/concepts/what-is-chaos-testing |
| RPC Fault Tolerance (Ray Core Docs) | İdempotency & Request/Response/In-flight RPC Testleri | https://docs.ray.io/en/latest/ray-core/internals/rpc-fault-tolerance.html |
| mcp-test-harness: Protocol-aware Chaos Testing | `delay`, `503`, `truncate` ve `schema_drift` Testleri | https://github.com/vaquarkhan/mcp-test-harness/blob/main/examples/example_chaos_testing.md |
| Contract, Regression and Chaos Testing for Python + Go | Fake Sleep & Hata Kontratı ile Kaos Testi | https://blog.bariskode.com/blog/python-golang-contract-testing-for-linux-automation-pipelines |
| Playwright Python Network Interception (`page.route`) | Tarayıcı İçi Ağ Kesintisi ve Yanıt Manipülasyonu | https://playwright.dev/python/docs/network |
| SQLite Result and Error Codes (`SQLITE_BUSY`) | `SQLITE_BUSY` ve `BEGIN IMMEDIATE` Garantisi | https://sqlite.org/rescode.html |
| SQLITE_BUSY in WAL Mode With busy_timeout Set | `SQLITE_BUSY_SNAPSHOT` (517) ve Python `isolation_level` | https://loomloops.com/post/sqlite-busy-wal-begin-immediate |
| SQLite WAL Mode Can Lock Short-Lived Readers (Hynek) | Çoklu Okuyucu Süreçlerde WAL Kilit Çekişmesi | https://hynek.me/til/sqlite-read-only-wal-locked |
| Troubleshoot.sh: Collecting a Support Bundle | Özel Redactor Kuralları ve Destek Paketi Toplama | https://troubleshoot.sh/docs/support-bundle/collecting/ |
| Olivares Support Bundle Runbook | Kapalı İzin Listesi & Fail-Closed Son Muhafız | https://github.com/olivaresai/olivares/blob/main/deploy/runbooks/support-bundle.md |
| Honua Python SDK: Diagnostic Bundles | Hash-tabanlı Gövde Gizleme ve Boyut Sınırları | https://github.com/honua-io/honua-sdk-python/blob/trunk/docs/diagnostic-bundles.md |
| ADR-032: Support and Diagnostics Data Policy | 3 Sınıflı Veri Taksonomisi ve Kullanıcı Onayı | https://nick2bad4u.github.io/Uptime-Watcher/docs/documents/docs/Architecture/ADRs/ADR_032_SUPPORT_AND_DIAGNOSTICS_DATA_POLICY |
| Redacting Data in Support Zip (Atlassian) | Kararlı Psödonimizasyon (Stable Pseudonymization) | https://confluence.atlassian.com/support/redacting-data-in-support-zip-1754464515.html |
| Support Bundles & Redaction (Distr) | API Anahtarı, URL ve Ortam Değişkeni Maskeleme | https://distr.sh/docs/product/support-bundles/ |
| Promptfoo: Test Case Configuration (Multimodal) | Görsel/Multimodal VLM Testleri ve JSON Kontratları | https://www.promptfoo.dev/docs/configuration/test-cases/ |
| Promptfoo: Model-Graded Metrics & Image Rubrics | Görsel Tabanlı Rubric Değerlendirmesi | https://www.promptfoo.dev/docs/configuration/expected-outputs/model-graded |
| DeepEval: Unit Testing in CI/CD | Pytest Tabanlı LLM/Bileşen Regresyon Kapısı | https://deepeval.com/docs/evaluation-unit-testing-in-ci-cd |
| Agent Evals in CI/CD: Promptfoo + DeepEval (Numoru) | Baseline `summary.json` Karşılaştırmalı PR Kapısı | https://numoru.com/en/contributions/evals-agentes-ci-cd-promptfoo |
| pytest-recording (VCR.py Plugin) | Deterministik HTTP Kaset Kayıt ve Tekrar Oynatma | https://github.com/kiwicom/pytest-recording |
| scikit-learn Clustering Performance Evaluation | ARI, NMI ve AMI Kümeleme Metrikleri | https://scikit-learn.org/stable/modules/clustering |
| A Comparison of Extrinsic Clustering Evaluation Metrics (Amigó et al., 2009) | B-Cubed Precision/Recall ve Rag Bag Kısıtı | https://link.springer.com/article/10.1007/s10791-008-9066-8 |
