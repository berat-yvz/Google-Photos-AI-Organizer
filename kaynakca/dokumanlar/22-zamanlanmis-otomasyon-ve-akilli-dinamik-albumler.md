# Zamanlanmış Otomasyon, Gece Kota Doldurma ve Akıllı Dinamik Albümler

> **Kapsam:** Bu doküman, Google Photos AI Organizer projesinin otonom artımlı senkronizasyon (incremental sync), Gemini API günlük kota (RPD) sıfırlanmasına uyumlu gece arka plan daemon mimarisi, kural tabanlı akıllı dinamik albüm motoru (AST → parametreli SQLite SQL) ve albüm içerik kayması (centroid drift) tespiti ile yerel bildirim/özet raporlama stratejilerini derinlemesine inceler.

---

## 1. Arka Plan Zamanlanmış Artımlı Senkronizasyon ve Gece Kota Doldurma Daemon'ları

### 1.1. Gemini API RPD Kota Sıfırlanması ve Gece Çalıştırma Mantığı

Google Gemini API kota yönetimi üç temel boyutta ölçülür: **RPM** (dakikalık istek), **TPM** (dakikalık girdi token'ı) ve **RPD** (günlük istek). Proje mimarisi açısından kritik gerçekler şunlardır:

- **Proje Bazlı Kota Havuzu:** Limitler API anahtarı bazında değil, Google Cloud projesi bazında uygulanır. Aynı projede birden fazla anahtar üretmek RPD bütçesini artırmaz.
- **Pasifik Saati (Midnight PT) Sıfırlanması:** RPM ve TPM kayan (rolling) 1 dakikalık pencerelerde temizlenirken, **RPD kotası her gün Pasifik Saati gece yarısında (`00:00 America/Los_Angeles`) sıfırlanır**. Bu zaman dilimi yaz saati uygulamasında (PDT) **07:00 UTC**, kış saatinde (PST) **08:00 UTC**'ye (Türkiye saati UTC+3 için sırasıyla **10:00** veya **11:00 TRT**) denk gelir.
- **429 `RESOURCE_EXHAUSTED` Ayrımı:** Eğer `429` hatası 1 dakika bekledikten sonra düzeliyorsa RPM/TPM limiti aşılmıştır; saatlerce sürüyorsa RPD havuzu tükenmiştir ve bir sonraki `00:00 PT` sıfırlanmasına kadar `exponential backoff` ile tekrar denemek anlamsızdır.
- **Mevcut Kod Tabanı Uyumu:** Projedeki `main.py` (`run` komutu) halihazırda `DailyQuotaExhaustedError` yakalandığında `--only-cached-embeddings` bayrağıyla önbellekteki vektörlerle planı tamamlayabilen (`auto_cached_fallback`) güvenli bir yapıya sahiptir. Gece/zamanlanmış daemon ise Pasifik gece yarısı sıfırlanmasından hemen sonra (ör. `00:05 PT`) `scan --resume` → `analyze` → `plan` adımlarını tetikleyerek taze RPD kotasını verimli tüketebilir.

### 1.2. İşletim Sistemi Yerel Zamanlayıcıları vs. Python İçi Zamanlayıcılar

Arka plan otomasyonunda iki temel yaklaşım vardır: İşletim sistemi yerel zamanlayıcıları (**Windows Task Scheduler**, **macOS `launchd`**, **Linux `systemd --user`**) ve uygulama içi zamanlayıcılar (**Python `APScheduler`**).

| Özellik / Kriter | Windows Task Scheduler (`Register-ScheduledTask`) | macOS `launchd` (`LaunchAgents`) | Linux `systemd --user` (`*.timer`) | Python `APScheduler` (`SQLAlchemyJobStore`) |
| :--- | :--- | :--- | :--- | :--- |
| **Çalışma Modeli** | OS servisi, süreç dışı tetikleme | PID 1 gözetiminde `plist` ajanı | Kullanıcı oturumu systemd birimi | Sürekli açık Python süreci (daemon) |
| **Uyku / Kapanma Sonrası Telafi** | `StartWhenAvailable = $true` (Event 114 ile kaçan çalışmayı tek sefer yakalar) | `StartCalendarInterval` uyku sonrası uyanmada kaçanları tek çalıştırmada birleştirir (*coalescing*) | `Persistent=true` (son çalışma zamanını diske yazar, açılışta telafi eder) | `misfire_grace_time` + `coalesce=True` (yalnızca süreç tekrar başlatıldığında) |
| **AC Güç (Priz) Koşulu** | `DisallowStartIfOnBatteries = $true` & `StopIfGoingOnBatteries = $true` (varsayılan aktiftir!) | Doğrudan plist anahtarı yok; script içinde `pmset -g ps` kontrolü gerekir | `[Unit] ConditionACPower=true` (yerleşik AC güç kontrolü) | Yerleşik değil (`psutil.sensors_battery()` ile manuel kontrol gerekir) |
| **Uyuyan Makineyi Uyandırma** | `WakeToRun = $true` | `pmset repeat wakeorpoweron` (cron bunu yapamaz) | `WakeSystem=true` (sistem timer'larında, donanım/RTC destekliyorsa) | Desteklemez (makine uyurken Python süreci donar) |
| **Çift Çalışma Koruması** | `MultipleInstances = IgnoreNew` | Aynı etiketli iş çalışıyorken `StartInterval` yeni kopya başlatmaz | Tekil servis birimi (`Type=oneshot`) + `flock` | `max_instances=1` (süreç içi) |
| **Kritik Tuzaklar** | `schtasks` içinde `WorkingDirectory` ("Start in") yoktur, `System32` içinde başlar; PowerShell `Register-ScheduledTask` tercih edilmelidir. | `KeepAlive=true` ile `StartCalendarInterval` **birlikte kullanılmamalıdır** (sonsuz yeniden başlatma döngüsü yaratır). | `loginctl enable-linger` aktif değilse kullanıcı çıkış yaptığında user timer durur. | `SQLAlchemyJobStore` yalnızca modül düzeyinde import edilebilen fonksiyonları pickle edebilir; yerel closure/lambda desteklemez. |

#### İşletim Sistemi Bazlı Örnek Yapılandırma İlkeleri

1. **Windows (PowerShell `Register-ScheduledTask`):**
   - `schtasks.exe` yerine PowerShell cmdlet'leri kullanılmalıdır; çünkü `schtasks` çalışma dizini (`-WorkingDirectory`) parametresi sunmaz ve görevi `C:\Windows\System32` altında başlatarak göreceli `config.yaml` / `.env` yollarını bozar.
   - **Güç Politikası:** Eğer görev *yalnızca prizdeyken* (gece kota doldurma) çalışacaksa `DisallowStartIfOnBatteries = $true` ve `StopIfGoingOnBatteries = $true` korunur. Eğer pilde de çalışması isteniyorsa açıkça `-AllowStartIfOnBatteries -DontStopIfGoingOnBatteries` verilmelidir.
   - `ExecutionTimeLimit` varsayılan olarak 72 saattir (`PT72H`); uzun taramalarda `New-TimeSpan -Hours 4` gibi makul bir üst sınır ve `StartWhenAvailable` eklenmelidir.
2. **macOS (`launchd` + `caffeinate`):**
   - `cron` macOS'ta uyku sırasındaki işleri sessizce atlar; mutlaka `~/Library/LaunchAgents/` altında `LaunchAgent` kullanılmalıdır (GUI/kullanıcı oturumu ve keychain erişimi için `LaunchDaemon` yerine `LaunchAgent` gerekir).
   - `ProcessType = Background` ile CPU ve disk I/O önceliği düşürülerek masaüstü deneyimi korunur; uzun süren analiz sırasında bilgisayarın tekrar uykuya dalmasını önlemek için komut `caffeinate -i -m --` sarmalayıcısı ile çalıştırılır.
3. **Linux (`systemd --user`):**
   - `.timer` biriminde `OnCalendar=*-*-* 10:15:00` (veya yerel saate uygun RPD sonrası saat), `RandomizedDelaySec=15m` ve `Persistent=true` tanımlanır.
   - `.service` biriminde `[Unit] ConditionACPower=true` ve `[Service] Type=oneshot`, `CPUQuota=40%` kullanılarak arka plan yükü sınırlandırılır.

### 1.3. Tekil Çalışma Kilidi (Single-Instance Mutex) ve DB Eşzamanlılığı

Zamanlanmış bir gece görevi, kullanıcının `python main.py ui` (Preview Control Center) üzerinden başlattığı bir `BackgroundJobManager` (`src/job_runner.py`) işlemiyle çakışabilir. SQLite WAL (`PRAGMA journal_mode=WAL;`, `timeout=30.0` — `src/database.py`) eşzamanlı okumalara izin verse de aynı anda iki yazıcı (`scan` veya `analyze`) çalışması `scan_state` imlecinin ve API kota takibinin tutarlılığını bozar.

Bu nedenle süreçler arası (inter-process) işletim sistemi düzeyinde bir kilit zorunludur:

- **`filelock` (`py-filelock`):** Windows'ta çekirdek düzeyinde `LockFileEx`, Unix/macOS'ta `fcntl.flock` kullanır. Süreç çökse (`SIGKILL` veya ani kapanma) bile işletim sistemi çekirdeği kilidi otomatik serbest bırakır; "bayat kilit dosyası" (stale lockfile) sorunu yaşanmaz.
- **`portalocker.PidFileLock`:** Kilit dosyasının içine geçerli PID'yi yazar; başka bir süreç kilidi tutuyorsa hangi PID'nin çalıştığını raporlayarak kullanıcıya anlamlı hata mesajı (`"Başka bir organize işlemi çalışıyor (PID: ...)"`) dönmeye olanak tanır.
- **Önerilen Mimari:** `main.py` altındaki yazma/pipeline komutları (`scan`, `analyze`, `plan`, `execute`, `run`) ve `src/job_runner.py` ortak bir `~/.gphotos_organizer.lock` (veya `config.paths` altında `pipeline.lock`) dosyasını `timeout=0` ile almaya çalışmalıdır. Kilit alınamazsa zamanlanmış görev sessizce veya uyarı loguyla çıkmalıdır (`exit 0` veya özel `LOCKED` kodu).

---

## 2. Kural Tabanlı Akıllı Dinamik Albümler (Rule-Engine & AST → SQL)

### 2.1. Sektör Referansları: Apple Photos, digiKam ve Immich

Mevcut pipeline (`src/cluster_planner.py`) gömme vektörleri (embeddings) ve kümeleme (HDBSCAN/Agglomerative/FINCH) ile **keşifsel** albümler üretir. Ancak kullanıcılar belirli kesin kurallara dayalı, yeni fotoğraflar geldikçe otomatik güncellenen **Akıllı Dinamik Albümler (Smart Albums)** de bekler.

| Sistem | Kural Modeli & Mantıksal Operatörler | Yapay Zeka / Semantik Entegrasyon | Mimari Dersler (Projemiz İçin) |
| :--- | :--- | :--- | :--- |
| **Apple Photos (macOS)** | `Match All` (AND) veya `Match Any` (OR) seçimi. İç içe (nested) kural grupları desteklenmez. | Kişi (`Person includes`), `Text` alanı üzerinden nesne/sahne arama etiketleri, Live Photo, Favori, Kamera/Lens. | Basit kullanıcılar için "Hepsi / Herhangi Biri" seçimi sezgiseldir; ancak iç içe `NOT` / `OR` gruplarının olmaması karmaşık filtreleri kısıtlar. |
| **digiKam (9.2.0+)** | İç içe kural grupları: `Match All` (AND), `Match Any` (OR), `Match None` (NOR), `Not All` (NAND). | 9.2.0 sürümünde yerel LLM (`llama.cpp`) ile doğal dil sorgusunu ("Paris'te 5 yıldızlı fotolar") Advanced Search AST kuralına çevirme. | İç içe grup yapısı (`AND`/`OR`/`NOT`) tam ifade gücü sağlar; kural JSON/AST şeması hem UI hem doğal dil arayüzü için ortak ara katman olabilir. |
| **Immich & `immich-smart-albums`** | `union` (OR) ve `intersection` (AND) modlarında `include` ve `exclude` kümeleri; JSON konfigürasyon dosyası. | CLIP tabanlı semantik arama (`pgvecto.rs`), kişi yüz kümeleri, OCR metni, EXIF ve yerel JSONPath + regex filtreleri. | Metadata filtreleri ile AI etiketlerini/vektörlerini tek sorguda birleştirmek ve "önizleme modu (`dry-run`)" olmadan albüme yazmamak güvenlik açısından kritiktir. |

### 2.2. AST Tabanlı Kural Motoru ve Parametreli SQLite SQL Üretimi

Google Photos AI Organizer halihazırda zengin bir SQLite şemasına (`src/db_schema.py`) sahiptir:
- **`photos` tablosu:** `taken_at_ms`, `geo_city`, `geo_admin1`, `geo_country_code`, `geo_country_name`, `distance_from_home_km`, `mobility_state`, `is_favorite`, `is_live_photo`, `source_hint`, `sharpness_score`, `server_noise_hint`, `filename`, `mime_type`, `width`, `height`.
- **`vision_analyses` tablosu:** `primary_domain`, `social_context`, `activity_label`, `caption`, `tags_json`, `scene_type`.
- **`photo_people` & `people_clusters`:** Yüz kümesi kimliği (`cluster_id`) ve anonim/isimlendirilmiş kişi takma adları.

Bu veriler üzerinde güvenli, SQL enjeksiyonuna (SQLi) karşı bağışıklı ve yüksek performanslı dinamik albüm değerlendirmesi için **JSON AST → Parametreli SQL Derleyicisi** tasarlanmalıdır:

1. **AST Yapısı (Örnek Şema):**
   - **Grup Düğümü (`GroupNode`):** `{"op": "AND" | "OR" | "NOT", "rules": [Node, ...]}`
   - **Yaprak Düğüm (`RuleNode`):** `{"field": "geo_country_code", "operator": "eq" | "in" | "gte" | "lte" | "contains" | "between" | "has_person" | "has_tag", "value": ...}`
2. **Güvenlik Kuralları (Sıfır SQL Enjeksiyonu):**
   - `field` değeri asla ham SQL string'ine eklenmez; yalnızca önceden tanımlı bir **Field Registry Allowlist** (`FIELD_MAP`) sözlüğünden gerçek tablo/sütun ifadesine eşlenir (ör. `"city" -> "p.geo_city"`).
   - `operator` değeri sabit bir operatör haritasından seçilir (`eq -> = ?`, `gte -> >= ?`, `in -> IN (?, ?, ...)`).
   - Tüm kullanıcı değerleri yalnızca SQLite `?` yer tutucuları (`params: list[Any]`) üzerinden bağlanır (`conn.execute(sql, params)`).
   - `tags_json` veya `photo_people` gibi bire-çok (1:N) ilişkiler `EXISTS (SELECT 1 FROM photo_people pp WHERE pp.dedup_key = p.dedup_key AND pp.cluster_id = ?)` alt sorgularıyla çözülerek `JOIN` kaynaklı satır çoğalması (duplicate rows) engellenir.
3. **Göreceli Tarih Desteği:** `"last_30_days"`, `"this_year"` gibi dinamik zaman pencereleri, sorgu derlenirken anlık epoch milisaniyesine (`taken_at_ms >= ?`) dönüştürülür; böylece albüm her gün yeniden değerlendirildiğinde güncel kalır.

---

## 3. Albüm İçerik Kayması (Drift Detection) ve Yerel Özet Raporlama

### 3.1. Aktif Albümlerde Merkez Vektör Kayması (Centroid Drift) ve Konu Değişimi

`src/db_schema.py` içindeki `albums` tablosu halihazırda `centroid_blob`, `embedding_model` ve `embedding_dim` sütunlarını barındırmaktadır (`src/album_auditor.py` ve `src/cluster_planner.py` tarafından kullanılır). Uzun ömürlü albümlerde iki temel risk ortaya çıkar:
1. **Yeni Organize Edilmemiş Fotoğraf Birikimi:** Taramadan sonra `photos.status = 'analyzed'` veya `'pending'` durumunda bekleyen öğelerin albümsüz kalması.
2. **Albüm İçi Konu Kayması (Topic / Centroid Drift):** Mevcut bir albüme zamanla eklenen yeni fotoğrafların, albümün başlangıçtaki anlamsal merkezinden uzaklaşması veya model güncellemesi (`embedding_model` değişimi) nedeniyle vektör uzayının kayması (**Representation Drift**).

#### Ölçüm Metrikleri ve Eşikler

İki zaman penceresi (ör. albümün referans/çekirdek vektör ortalaması $\mu_{\text{ref}}$ ile yeni eklenen son $N$ fotoğrafın ortalaması $\mu_{\text{now}}$) arasındaki **Kosinüs Mesafesi** (Cosine Distance):

$$d_{\cos}(\mu_{\text{ref}}, \mu_{\text{now}}) = 1 - \frac{\mu_{\text{ref}} \cdot \mu_{\text{now}}}{\|\mu_{\text{ref}}\| \, \|\mu_{\text{now}}\|}$$

Literatürdeki ve pratik MLOps sistemlerindeki tipik izleme sinyalleri ve eşik aralıkları şunlardır:

| Metrik | Uyarı (Warning) Eşiği | Kritik (Critical) Eşiği | Ne Ölçer / Avantaj ve Kısıtlar |
| :--- | :--- | :--- | :--- |
| **Centroid Cosine Similarity / Distance** | $\text{sim} < 0.97$ ($d_{\cos} > 0.03$) | $\text{sim} < 0.95$ ($d_{\cos} > 0.05$) | Albüm merkezinin yön değişimini ölçer. Hızlı ve yorumlanabilir; ancak tek başına nadir alt konuların (tail shift) kaymasına karşı kör olabilir. |
| **İkili Benzerlik Kayması (Pairwise Similarity Shift)** | $|\bar{s}_{\text{now}} - \bar{s}_{\text{ref}}| > 0.03$ | $|\bar{s}_{\text{now}} - \bar{s}_{\text{ref}}| > 0.05$ | Albüm içi tutarlılığın (cohesion) bozulup bozulmadığını, yani albümün "heterojenleşip" iki farklı konuya bölünüp bölünmediğini gösterir. |
| **Üye-Merkez Kuyruk Oranı (Outlier Ratio)** | Yeni üyelerin $> \%15$'i $d_{\cos}(x_i, \mu_{\text{ref}}) > \tau$ | Yeni üyelerin $> \%30$'u $d_{\cos}(x_i, \mu_{\text{ref}}) > \tau$ | Albüm genel merkezi sabit kalsa bile albüme sızan ilgisiz (gürültü) fotoğrafları yakalar. |
| **Model Temsil Kayması (Representation Drift)** | `albums.embedding_model != current_model` | — | `src/maintenance.py` içinde kontrol edildiği gibi, farklı modellerin vektörleri asla karşılaştırılmamalı; önce albüm yeniden indekslenmelidir. |

**Önemli Metodolojik Uyarı (Longitudinal Drift):** Yüksek boyutlu gömme uzaylarında (embedding spaces) yalnızca ham centroid kosinüs mesafesi, büyük hacimli albümlerde frekans ağırlıklı olduğu için yeni başlayan küçük alt-konu kaymalarını maskeleyebilir. Bu nedenle **küme içi ikili benzerlik dağılımı (pairwise cohesion)** ve **yeni eklenen öğelerin referans merkeze uzaklık yüzdeliği (outlier ratio)** ile birlikte kullanılması önerilir. Ayrıca büyük bir albümde kayma tespit edildiğinde "otomatik silme" yapılmamalı, yalnızca **bölme/yeni albüm önerisi (split suggestion)** üretilmelidir.

### 3.2. Dış Telemetri Olmadan Yerel Bildirim ve Özet (Digest) Raporlama

Projenin gizlilik-öncelikli yerel mimarisi gereği, **hiçbir harici telemetri, bulut webhook'u veya kullanıcı onayı dışı e-posta/sunucu iletişimi kurulmamalıdır**. Bunun yerine iki tamamlayıcı yerel kanal kullanılmalıdır:

#### A. Yerel Masaüstü Bildirimleri (Opt-in Desktop Notifications)

| Kütüphane | Platform Desteği | Mimari / Bağımlılık | Etkileşim (Buton / Tıklama) | Öne Çıkan Avantaj & Kısıt |
| :--- | :--- | :--- | :--- | :--- |
| **`winotify`** | Yalnızca Windows 10/11 | Saf Python + PowerShell (harici C/WinRT bağımlılığı yok) | 5 adede kadar aksiyon butonu + Action Center'da kalıcı | Windows için sıfır derleme maliyeti; bildirim tıklanınca yerel HTML önizleme (`http://127.0.0.1:...`) açabilir. |
| **`desktop-notifier`** | Windows (WinRT), macOS (`UNUserNotificationCenter`), Linux (`dbus-next`) | Async (`asyncio`) API; platforma özgü modern arka uçlar | Tıklama callback'i, butonlar, thread gruplama | Çapraz platform en modern çözüm. **macOS kısıtı:** İmzalanmamış Homebrew Python ile bildirimler çalışmayabilir; imzalı `python.org` veya paketlenmiş app gerekir. |
| **`plyer`** | Windows, macOS, Linux, Android | Senkron `notification.notify()` arayüzü | Sınırlı (çoğunlukla salt okunur bildirim) | Çok basit kurulum; ancak Windows 11 Action Center butonları ve gelişmiş aksiyonlar için yetersiz kalabilir. |

#### B. Yerel Markdown / HTML Özet Raporu (Digest Summary)

Bildirimler kullanıcıyı yalnızca bilgilendirir; ayrıntılar yerel dosya sisteminde (ör. `reports/digest-YYYY-MM-DD.md` veya `.html`) saklanır:
- **İçerik:**
  1. Gece çalıştırması özeti (taranan yeni fotoğraf, analiz edilen öğe, kalan RPD tahmini).
  2. Organize edilmemiş bekleyen fotoğraf sayısı (`status IN ('pending', 'analyzed')`).
  3. Akıllı Dinamik Albümlere yeni eşleşen fotoğraf sayıları.
  4. Kayma (drift) uyarısı veren aktif albümler ve önerilen eylemler.
- **Güvenlik:** Tüm yerel bildirimler `config.yaml` içinde `notifications.enabled: false` (opt-in) varsayılanıyla gelmeli, yalnızca özet/sayı içermeli (kişisel fotoğraf isimleri veya konum adları kilit ekranı bildirimine sızdırılmamalıdır).

---

## 4. Mevcut Kod Tabanı ile Eşleştirme (Codebase Mapping)

| Kavram / Bileşen | Mevcut Proje Dosyası ve Sembolü | Mevcut Durum | Önerilen Entegrasyon |
| :--- | :--- | :--- | :--- |
| **Uçtan Uca Dry-Run Orkestratörü** | `main.py` → `run_pipeline_cmd` (`run`) | `scan` → `analyze` → `plan` → `preview` akışını sırayla çalıştırır; `DailyQuotaExhaustedError` için `--auto-cached-fallback` içerir. | `--quiet` / `--digest` ve süreç kilidi (`--lock-timeout 0`) bayrakları eklenerek zamanlayıcı dostu hale getirilmeli. |
| **Artımlı Tarama İmleci** | `main.py` → `scan --resume`, `src/database.py` → `scan_state` | Kaldığı sayfadan devam etmeyi (`library_scan_cursor`) destekler. | Gece daemon'ı varsayılan olarak `--resume` ile çalışıp yeni fotoğrafları artımlı çekmeli. |
| **Durum ve API Kota Özeti** | `main.py` → `status`, `src/db_schema.py` → `api_usage_log` | Son 24 saatlik API kullanımını ve fotoğraf durum dağılımını gösterir. | Pasifik gece yarısı (`America/Los_Angeles`) sınırına göre günlük RPD sayacı ve bir sonraki sıfırlanmaya kalan süre eklenebilir. |
| **Arka Plan İş Yöneticisi** | `src/job_runner.py` → `BackgroundJobManager` | Thread içi `_lock` ile aynı anda tek bir alt süreci (`allowlisted CLI args`) yönetir. | Aynı makinede zamanlanmış görev ile UI işinin çakışmaması için `filelock.FileLock` ile bütünleştirilmeli. |
| **Albüm Merkez Vektörleri** | `src/db_schema.py` → `albums.centroid_blob`, `src/album_auditor.py` | Albümlerin gömme merkezlerini BLOB olarak saklar ve denetler. | `baseline_centroid_blob` veya zaman pencereli kayma skoru hesaplanarak `audit-albums` / digest içine drift raporu eklenmeli. |

---

## 5. Önceliklendirilmiş Yol Haritası (P0 / P1 / P2 Önerileri)

| Öncelik | Görev / Özellik | Teknik Gerekçe | Etkilenen Modüller |
| :--- | :--- | :--- | :--- |
| **P0 (Kritik)** | **Süreçler Arası Tekil Çalışma Kilidi (`filelock`)** | UI (`BackgroundJobManager`) ile zamanlanmış CLI görevinin SQLite üzerinde aynı anda `scan`/`analyze` başlatıp imleci bozmasını önler. | `src/job_runner.py`, `main.py` |
| **P0 (Kritik)** | **OS Zamanlayıcı Şablon Üreticisi (`schedule-init`)** | Kullanıcının `WorkingDirectory`, `DisallowStartIfOnBatteries` (Windows), `StartCalendarInterval` + `caffeinate` (macOS) veya `Persistent=true` + `ConditionACPower=true` (Linux) tuzaklarına düşmeden tek komutla gece görevi kurmasını sağlar. | `main.py`, `src/maintenance.py` |
| **P1 (Yüksek)** | **AST → Parametreli SQL Akıllı Dinamik Albüm Motoru** | `photos` + `vision_analyses` + `photo_people` tablolarını birleştiren `AND`/`OR`/`NOT` kural ağacı ile deterministik dinamik albümler üretir (ilk aşamada önizleme / plan çıktısı olarak). | `src/db_schema.py`, yeni `src/smart_albums.py` |
| **P1 (Yüksek)** | **Yerel Markdown/HTML Digest Raporu + Opt-in Bildirim** | Gece çalışması sonrası `reports/` altına özet üretir; `notifications.enabled: true` ise Windows'ta `winotify` (veya çapraz platform `desktop-notifier`) ile tek özet toast gösterir. | `src/preview_report.py`, yeni `src/notifier.py` |
| **P2 (Orta)** | **Albüm Centroid Drift & Cohesion Denetimi** | `albums.centroid_blob` ve son eklenen öğeler arasında kosinüs mesafesi + ikili benzerlik kayması ölçerek `audit-albums` ve digest raporuna "konu kayması / bölünme önerisi" ekler. | `src/album_auditor.py`, `src/database.py` |

---

## 6. Kaynaklar ve Referanslar

| Konu / Başlık | Kaynak Türü | Bağlantı (URL) |
| :--- | :--- | :--- |
| **Windows Task Scheduler — `DisallowStartIfOnBatteries` Resmi Şema** | Microsoft Docs (GitHub) | https://github.com/MicrosoftDocs/win32/blob/docs/desktop-src/TaskSchd/taskschedulerschema-disallowstartifonbatteries-settingstype-element.md |
| **Windows Task Scheduler Güç Koşulları ve `StartWhenAvailable` Tuzakları** | Teknik Rehber (CronNudge) | https://cronnudge.com/guides/windows-task-scheduler-not-running |
| **macOS `launchd`: Uyku/Uyanma Sonrası Coalescing, `pmset` ve `caffeinate`** | Teknik Rehber (Big Iron) | https://www.bigiron.cc/guides/launchd-scheduled-jobs-that-survive-sleep-and-reboots |
| **Linux `systemd.timer` — `Persistent=true` ve `RandomizedDelaySec=`** | Resmi `systemd` Man Sayfası | https://www.freedesktop.org/software/systemd/man/systemd.timer.html |
| **Linux `systemd.unit` — `ConditionACPower=`** | Resmi `systemd` Man Sayfası | https://www.freedesktop.org/software/systemd/man/systemd.unit.html |
| **`py-filelock` Çapraz Platform Süreç Kilidi Dokümantasyonu** | Resmi Dokümantasyon | https://py-filelock.readthedocs.io/en/stable/index.html |
| **`portalocker.PidFileLock` Daemon Kilit Uygulaması** | Resmi Dokümantasyon | https://portalocker.readthedocs.io/en/latest/_modules/portalocker/utils.html |
| **Python `APScheduler` ve Kalıcı SQLite JobStore** | Teknik Rehber (Better Stack) | https://betterstack.com/community/guides/scaling-python/apscheduler-scheduled-tasks |
| **Gemini API RPD Kotası ve Midnight Pacific Time Sıfırlanması** | API Limit Rehberi (ResetToken) | https://resettoken.com/gemini |
| **Apple Photos (macOS) Akıllı Albüm Kuralları** | Resmi Apple Destek | https://support.apple.com/en-lamr/guide/photos/pht6d60ca71/mac |
| **digiKam 9.2.0 Gelişmiş Arama ve Doğal Dil Kural Grupları** | Resmi Sürüm Duyurusu | https://www.digikam.org/news/2026-11-29-9.2.0_release_announcement |
| **Immich Smart Search Özellikleri ve Filtreler** | Resmi Immich Dokümantasyonu | https://v1.102.0.archive.immich.app/docs/features/smart-search |
| **`immich-smart-albums` (Union/Intersection + Metadata + AI Arama)** | Açık Kaynak Proje (GitHub) | https://github.com/tahnau/immich-smart-albums |
| **Embedding Drift Monitoring: Centroid Distance ve Küme Bazlı İzleme** | Mühendislik Rehberi (DEV) | https://dev.to/nainikmehta/embedding-drift-monitoring-practical-ai-engineering-guide-1h21 |
| **Embedding Drift Over Time: Kosinüs Mesafesi Sınırları ve MMD** | Araştırma Makalesi (TMLS.NYC) | https://www.tmls.nyc/research/embedding-drift-longitudinal |
| **`desktop-notifier` Çapraz Platform Masaüstü Bildirim Kütüphanesi** | Açık Kaynak Proje (GitHub) | https://github.com/samschott/desktop-notifier |
| **`winotify` Windows 10/11 Saf Python Toast Bildirimleri** | Açık Kaynak Proje (GitHub) | https://github.com/versa-syahptr/winotify |
