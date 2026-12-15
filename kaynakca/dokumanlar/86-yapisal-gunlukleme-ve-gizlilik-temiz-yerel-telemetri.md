# Alan 86: Yapısal Günlükleme ve Gizlilik-Temiz Yerel Telemetri

- **Katalog ID:** `K-182`, `K-183`, `K-184`
- **Kategori:** Gözlemlenebilirlik ve Güvenlik Dokümantasyonu (`dokumanlar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 86 (Konu 283, 284, 285)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Resmî Güvenlik ve Standart Dokümantasyonu — OWASP Logging Cheat Sheet, Python 3 Logging Cookbook, OpenTelemetry Logs Data Model)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/executor.py`, `src/job_runner.py`, `src/maintenance.py`, `src/database.py`, `src/vision_analyzer.py`

---

## Kısa Özet

Google Photos AI Organizer 4 aşamalı uzun soluklu bir yerel boru hattı (`scan` → `analyze` → `plan` → `execute`) çalıştırır. Bir kullanıcı 429 kota hatası, RPC ayrıştırma hatası veya beklenmeyen kümeleme sonucuyla karşılaştığında sorunu teşhis edebilmek için **makine-okunabilir, korelasyon kimlikli (`run_id`) ve gizlilik-temiz** yerel günlüklere ihtiyaç duyar. Mevcut kodda yalnızca Faz 4 (`src/executor.py`) düz metin `execute_*.log` yazar; merkezi PII/token redaksiyon filtresi, CRLF enjeksiyon koruması ve döndürme (rotation) politikası eksiktir. Bu belge; **OWASP Logging Cheat Sheet** [1], **Python 3 Logging Cookbook** [2] ve **OpenTelemetry Logs Data Model** [3] standartlarını mevcut kod tabanına uyarlar.

---

## 283. JSONL Yapısal Günlükleme ve Log Injection (CWE-93/117) Koruması (`K-182`)

### 1. Literatür ve Teknik Bulgular

- **Yapısız Metin Günlüklerinde CRLF Enjeksiyonu (OWASP Logging Cheat Sheet, CWE-93 / CWE-117) [1]:** OWASP, yapısız metin günlüklerinin güvenilmez girdi (ör. fotoğraf `file_name` veya albüm başlığı) içine gizlenmiş satır başı/yeni satır (`\r`, `\n`) karakterleriyle sahte günlük satırı enjeksiyonuna açık olduğunu belirtir. Resmî öneri: **yapısız metin yerine JSON gibi yapısal günlük formatı (JSON Lines / `.jsonl`) kullanmak** ve günlüklenen dize uzunluklarını üst sınırla kısıtlamaktır [1].
- **OpenTelemetry Logs Data Model [3]:** Bağımsız yerel JSONL günlükleri için açık ve taşınabilir alan şeması tanımlar: `Timestamp`, `SeverityText`, `SeverityNumber` (INFO=9, ERROR=17), `TraceId` (projemizde `plan_run_id` / `job_id`), `EventName`, `Body` ve `Attributes` [3]. Harici sunucuya gönderilmeden yalnızca yerel `data/logs/` dosyasında tutulsa dahi bu standart alan adları `jq`, `doctor` veya Python analiz betikleriyle sıfır regex ile sorgulanabilir.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/executor.py` (`_configure_execution_file_logger`, satır 36–45): `logging.FileHandler(logs_dir / f"execute_{ts}.log")` ve düz metin `logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")` kullanır. Albüm başlığında veya API hata metninde yeni satır varsa düz metin formatı bozulur; ayrıca `scan`, `analyze` ve `plan` fazlarının kalıcı JSONL günlüğü yoktur.
- `src/job_runner.py` (`JobRecord.logs`, satır 114): Arka plan CLI çıktılarını bellek içi `deque(maxlen=400)` içinde tutar ve ANSI kaçışlarını `strip_ansi` ile temizler.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-051` (`P1` — Standart Kütüphane Tabanlı Merkezi JSONL Günlükleyici (`src/logging_utils.py`)):** Harici bağımlılık eklemeden Python `logging` + `json.dumps` ile OpenTelemetry alanlarına uyumlu (`ts`, `level`, `event`, `run_id`, `phase`, `msg`, `attrs`) JSONL günlükleyici tasarla; tüm fazlar (`scan`, `analyze`, `plan`, `execute`) tek tip yapısal olay üretsin.

---

## 284. Merkezi PII / Sır Redaksiyon Filtresi ve Gizlilik Kalkanı (`K-183`)

### 1. Literatür ve Teknik Bulgular

- **Günlüklerden Kesinlikle Hariç Tutulacak Veriler (OWASP Logging Cheat Sheet) [1]:** OWASP; erişim belirteçleri (access tokens), oturum kimlikleri (`SNlM0e`, `FdrFJe`, çerezler), API anahtarları (`GEMINI_API_KEY`), hassas URL sorgu parametreleri (`auth_key`, `key=`) ve kişisel verilerin (PII — e-posta, gerçek kişi adları) asla ham biçimde günlüklere yazılmamasını zorunlu kılar [1].
- **Python `logging.Filter` ve `contextvars` Bağlam Enjeksiyonu (Python 3 Logging Cookbook) [2]:** Python resmî kılavuzu, her iş parçacığı/async görev için `contextvars.ContextVar` ile `run_id` / `phase` bağlamını taşıyan ve `logging.Filter` aracılığıyla tüm `LogRecord` mesaj/argümanlarını merkezi olarak süzen mimariyi önerir [2].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py`, `src/gphotos_rpc.py`, `src/auth_and_scraper.py`: Hata istisnaları (`except Exception as exc: logger.warning(...)`) yakalandığında, HTTP kütüphanesi veya RPC yanıtı içindeki `key=AIza...`, `at=...`, `auth_key=...` veya dosya yolundaki kullanıcı ev dizini (`<HOME_DIR>`) kazara günlüğe düşebilir.
- `config.yaml` (`privacy.send_person_names_to_llm: false`): Gizlilik varsayılanı LLM tarafında korunurken, yerel günlüklerde ve `doctor` destek çıktılarında aynı redaksiyon güvencesinin merkezi bir `logging.Filter` ile zorlanması gerekir.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-052` (`P0` — Merkezi `PrivacyRedactionFilter` (`logging.Filter`)):** Tüm handler'lara bağlanan tek bir `PrivacyRedactionFilter` tasarla: API anahtarları (`AIza...`, `sk-...`), Bearer/JWT tokenları (`eyJ...`), Google Fotoğraflar `at=`/`auth_key=` parametreleri, e-posta adresleri ve yerel kullanıcı dizini ön eklerini (`<HOME>`) günlük yazılmadan önce deterministik regex ile `[REDACTED]` olarak maskele. Çevrimdışı `pytest` ile canary testlerini doğrula.
- **`GO-053` (`P2` — `contextvars` Tabanlı `run_id` / `phase` Korelasyon Kimliği):** `scan` → `analyze` → `plan` → `execute` boyunca her olayın aynı `run_id` ile izlenmesini sağla; hata anında tek bir `run_id` ile tüm faz zinciri filtrelenebilsin.

---

## 285. Sınırlı Disk Kullanımı, Döndürme (Rotation) ve Yerel Telemetri (`K-184`)

### 1. Literatür ve Teknik Bulgular

- **Sınırlı Boyutlu Döndürme ve Sıkıştırma (Python 3 Logging Cookbook) [2]:** Python `logging.handlers.RotatingFileHandler(maxBytes=..., backupCount=5)` + özel `gzip` `rotator`/`namer` deseni, günlük klasörünün zamanla yüzlerce MB büyümesini engeller. Ayrıca kılavuz, **aynı günlük dosyasına birden fazla ayrı `Handler` örneğiyle eşzamanlı yazılmaması** (Windows'ta döndürme/silme sessiz hatasına yol açar) konusunda açıkça uyarır [2].
- **Günlükleme Hatalarının Uygulamayı Çökertmemesi (OWASP) [1]:** Disk dolu veya yazma izni yoksa günlükleme hatası ana boru hattını (ör. `execute` checkpoint kaydını) kesintiye uğratmamalıdır [1].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/executor.py` (satır 36–45): Her `run_execute` çağrısında yeni bir `execute_YYYYMMDD_HHMMSS.log` dosyası açılır ve eski günlükler otomatik döndürülmez/temizlenmez; üstelik fonksiyon sonunda handler kaldırılmazsa tekrarlı test/çağrılarda çift yazım riski oluşur.
- `src/database.py` (`api_usage_log`): Faz ve model bazlı yerel istek/fallback sayacı hâlihazırda tamamen yerel SQLite içinde (sıfır dışa gönderim) tutulmaktadır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-054` (`P1` — `RotatingFileHandler` + `gzip` Arşivleme ve `cleanup` Günlük Saklama Politikası):** `data/logs/` altında boyut sınırlı döndürme (`maxBytes=5 MiB`, `backupCount=5`, `.gz` sıkıştırma) ve `run_cleanup` içinde 30 günden eski günlüklerin temizlenmesini ekle; Windows dosya kilidi çakışmasını önlemek için tekil (singleton) handler yaşam döngüsü kullan.
- **`GO-055` (`P2` — Sıfır-Dış-Ağ Yerel Performans Telemetrisi Özeti (`status --verbose`)):** Mevcut yerel `api_usage_log` ve JSONL faz sürelerinden (tarama hızı foto/sn, sıfır-token eleme oranı, medyan API gecikmesi) tamamen yerel bir özet tablo üret; dışarıya hiçbir telemetri gönderilmez.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Güvenlik ve Gizlilik:** `GO-052` (`PrivacyRedactionFilter`) ile kullanıcı bir hata günlüğünü GitHub Issue'da paylaştığında dahi API anahtarı, `auth_key`, e-posta veya yerel kullanıcı adı sızıntısı engellenir.
2. **Teşhis Hızı:** OpenTelemetry uyumlu JSONL (`GO-051`) ve `run_id` korelasyonu (`GO-053`) ile `doctor` komutu son başarısız adımın kök nedenini saniyeler içinde özetleyebilir.
3. **Sıfır Yeni Bağımlılık:** Tüm çözüm Python standart kütüphanesi (`logging`, `logging.handlers`, `contextvars`, `gzip`, `json`) ile uygulanır.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-182`, `K-183` | OWASP Foundation — *Logging Cheat Sheet* (Data to Exclude, CRLF Log Injection CWE-93/117, Structured JSON) | Resmî Güvenlik Rehberi (OWASP) | Yüksek | [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) |
| [2] | `K-183`, `K-184` | Python Software Foundation — *Logging Cookbook* (`Filter`, `contextvars`, `RotatingFileHandler` + gzip, Structured Logging, Multi-handler Pitfalls) | Resmî Dil Dokümantasyonu (Python 3) | Yüksek | [Python Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html) |
| [3] | `K-182` | OpenTelemetry Specification — *Logs Data Model* (`Timestamp`, `SeverityNumber`, `TraceId`, `EventName`, `Attributes`) | Resmî Açık Standart (CNCF / OpenTelemetry) | Yüksek | [OpenTelemetry Logs Spec](https://opentelemetry.io/docs/specs/otel/logs/data-model/) |
