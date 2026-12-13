# Alan 79: SQLite 200K+ Sorgu Planı Optimizasyonu, FTS5 Hibrit Sıralama ve Göç Güvenliği

- **Katalog ID:** `K-161`, `K-162`, `K-163`
- **Kategori:** Veritabanı Mimarisi ve Resmî Standart Dokümantasyon (`dokumanlar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 79 (Konu 262, 263, 264)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Resmî Ürün Dokümantasyonu — SQLite Query Planner, FTS5 Extension, PRAGMA, ALTER TABLE)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/database.py`, `src/db_schema.py`, `src/preview_report.py`, `src/maintenance.py`

---

## Kısa Özet

Google Photos AI Organizer tüm tarama, görsel analiz, vektör önbelleği, plan ve geri bildirim durumunu tek bir yerel SQLite WAL dosyasında (`data/organizer.db`) tutar. 200–5.000 fotoğraflık kütüphanelerde fark edilmeyen tam tablo taramaları (full table scans), eksik bileşik/örtücü (covering) indeksler ve her bağlantıda tekrarlanan şema/veri göçleri, **50.000–200.000+ fotoğraf** ölçeğinde saniyeler süren donmalara ve `GET /api/status` gecikmelerine yol açar. Bu belge; resmî SQLite **Query Planner** [1], **FTS5** [2], **PRAGMA** [3] ve **ALTER TABLE 12 Adımlı Göç** [4] belgelerini mevcut `src/database.py` ve `src/db_schema.py` koduyla birebir karşılaştırarak 200K+ ölçekte milisaniye altı sorgu ve sıfır veri kayıplı göç mimarisini tanımlar.

---

## 262. 200K+ Ölçekte Örtücü (Covering) İndeksler ve `PRAGMA optimize` (`K-161`)

### 1. Literatür ve Teknik Bulgular

- **Örtücü İndeksler ve Sıralı Tarama (SQLite Query Planner, §1.7 & §2.3–3.2) [1]:** Bir indeks hem `WHERE` filtre sütunlarını hem de `ORDER BY` ve `SELECT` çıktı sütunlarını içeriyorsa (*covering index*), SQLite ana tabloya geri dönmeden (`rowid` araması yapmadan) yalnızca B-tree indeksi üzerinden ikili arama sayısını yarıya indirerek (~2× hızlanma) ve geçici sıralama tamponu ($K \log K$) ayırmadan $O(N)$ akışla sonuç döndürür [1].
- **`OR` Bağlacı Uyarısı (§1.8) [1]:** Çok sütunlu indeksler yalnızca `AND` ile bağlı kısıtlarda tek aramayla çalışır; `WHERE a = ? OR b = ?` biçimindeki sorgularda her `OR` terimi ayrı indeks taraması ve küme birleşimi gerektirir [1].
- **Resmî `PRAGMA optimize` Politikası (SQLite 3.46.0+) [3]:** SQLite resmî dokümantasyonu, manuel `ANALYZE` yerine `PRAGMA optimize` kullanımını önerir:
  1. Kısa ömürlü bağlantılarda (ör. `with Database(...) as db:`) kapatmadan hemen önce bir kez `PRAGMA optimize;` çalıştırılır.
  2. Uzun ömürlü bağlantılarda açılışta `PRAGMA optimize=0x10002;`, ardından periyodik olarak `PRAGMA optimize;` çalıştırılır.
  3. Her şema/indeks değişikliğinden (`CREATE INDEX`) sonra `PRAGMA optimize;` çalıştırılmalıdır; SQLite 3.46.0+ otomatik analiz sınırı koyduğu için dev veritabanlarında bile hızlı tamamlanır [3].
- **Bellek ve Eşzamanlılık PRAGMA'ları [3]:** `PRAGMA busy_timeout = 30000;` (C API `sqlite3_busy_timeout` karşılığı), `PRAGMA mmap_size` (aktif sorgu yokken bağlantı açılışında ayarlanmalı; derleme zamanı `SQLITE_MAX_MMAP_SIZE` sınırını aşmaz) ve `PRAGMA temp_store = MEMORY;` büyük sıralama/join işlemlerinde disk I/O'yu düşürür [3].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/database.py` (`Database.__init__`, satır 37–48): Bağlantı açılışında `PRAGMA journal_mode=WAL;`, `PRAGMA foreign_keys=ON;` ve `PRAGMA synchronous=NORMAL;` ayarlanır; ancak `PRAGMA busy_timeout`, `PRAGMA temp_store`, `PRAGMA cache_size` ve `Database.close()` içinde `PRAGMA optimize;` bulunmamaktadır.
- `src/db_schema.py` (satır 83–85, 235–237): `photos` tablosunda yalnızca 4 tekil sütun indeksi vardır (`idx_photos_dedup_key`, `idx_photos_status`, `idx_photos_burst_group`, `idx_photos_taken_at`). `vision_analyses`, `plan_actions` ve `api_usage_log` tablolarında ikincil indeks yoktur. Örneğin `status`, `is_video`, `in_existing_album` ve `taken_at_ms` kombinasyonlarıyla çalışan analiz/plan sorguları ile son 24 saatlik `api_usage_log(created_at)` özetleri 200K satırda ek tarama maliyeti üretir.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-016` (`P0` — Bileşik / Örtücü İndeks Seti ve `EXPLAIN QUERY PLAN` Regresyon Testi):** `src/db_schema.py` içine en sık çalışan pipeline sorguları için bileşik indeksler ekle:
  - `idx_photos_pipeline_queue ON photos(status, is_video, in_existing_album, taken_at_ms)`
  - `idx_vision_plan_lookup ON vision_analyses(is_noise, embedding_model, media_key)`
  - `idx_api_usage_created ON api_usage_log(created_at, phase, model_name)`
  - `idx_plan_actions_run_status ON plan_actions(plan_run_id, execution_status)`
  Çevrimdışı `pytest` testinde `EXPLAIN QUERY PLAN` çıktısının `SCAN photos` yerine `SEARCH ... USING INDEX` ürettiğini doğrula.
- **`GO-017` (`P1` — `Database.__init__` / `close` PRAGMA Profili ve `PRAGMA optimize`):** `src/database.py` içinde bağlantı açılışında `PRAGMA busy_timeout=30000;`, `PRAGMA temp_store=MEMORY;`, `PRAGMA cache_size=-32000;` (32 MiB) ve `Database.close()` içinde güvenli `PRAGMA optimize;` çağrısını standartlaştır.

---

## 263. Harici İçerikli (External Content) FTS5 ve Artımlı İndeks Bakımı (`K-162`)

### 1. Literatür ve Teknik Bulgular

- **Harici İçerikli FTS5 Tabloları (SQLite FTS5, §4.4) [2]:** Standart bir FTS5 tablosu hem ters indeksi hem de metnin tam bir kopyasını saklar (disk boyutunu ikiye katlar). `content='vision_analyses', content_rowid='rowid'` ile tanımlanan **external content** FTS5 tablosu yalnızca tam-metin indeks girişlerini saklar ve metni ana tablodan okur; ancak ana tablo ile FTS5 indeksinin senkron kalması için `AFTER INSERT`, `AFTER DELETE` ve `AFTER UPDATE` tetikleyicilerinin tanımlanması zorunludur [2].
- **Artımlı `'merge'` vs. Tam `'optimize'` (§6.8–6.9) [2]:** `INSERT INTO ft(ft) VALUES('optimize');` tüm FTS5 B-tree parçalarını tek bir B-tree'de birleştirerek en düşük disk ve en yüksek sorgu hızını sağlar, ancak büyük arşivlerde uzun sürebilir. Bunun yerine `merge` komutu (`-N` ile başlatılıp `N` ile parça parça çalıştırılarak) bakım işini kullanıcıyı dondurmadan adımlara böler [2].
- **Güvenli Silme ve Unutulma Hakkı (§6.13) [2][3]:** SQLite `PRAGMA secure_delete = 1` sanal tabloların gölge tablolarındaki eski FTS5 izlerini tek başına temizlemez; FTS5 için ayrıca `'secure-delete'` yapılandırma seçeneğinin etkinleştirilmesi gerekir [2][3].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/db_schema.py`: Mevcut şemada henüz bir FTS5 sanal tablosu yoktur; `photos` (`file_name`, `description`, `location_name`, `geo_city`) ve `vision_analyses` (`visual_summary`, `theme`, `tags_json`, `activity_label`) üzerindeki aramalar `LIKE` veya Python içi taramaya bağımlıdır.
- `src/maintenance.py` (`run_cleanup`, `run_doctor`): Bakım komutları şu an thumbnail/contact-sheet temizliği ve sağlık denetimi yapar; ileride eklenecek FTS5 indeksinin artımlı `merge` bakımı için doğal ev sahibidir.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-018` (`P1` — Harici İçerikli `vision_fts` Sanal Tablosu ve Tetikleyici Senkronu):** `src/db_schema.py` içine `vision_analyses` üzerine `content='vision_analyses'` tabanlı FTS5 (`unicode61 remove_diacritics 2`) + `AFTER INSERT/UPDATE/DELETE` tetikleyicileri ekle; böylece 200K fotoğrafta metin kopyalamadan milisaniye altı BM25 arama sağlansın.
- **`GO-019` (`P2` — `cleanup` / `doctor` İçinde Artımlı FTS5 `merge` ve `integrity_check`):** `src/maintenance.py` içinde FTS5 indeksi mevcutsa tam `optimize` yerine artımlı `merge` adımı ve `INSERT INTO vision_fts(vision_fts) VALUES('integrity-check')` doğrulaması ekle.

---

## 264. `PRAGMA user_version` Kapılı Tek-Seferlik Göç ve 12 Adımlı Şema Güvenliği (`K-163`)

### 1. Literatür ve Teknik Bulgular

- **Tekrarlanan Tam Tablo Taraması Anti-Deseni:** Her bağlantı açılışında `UPDATE` çalıştıran idempotent göç betikleri, küçük veritabanlarında zararsız görünse de 200.000 satırlık bir `photos` tablosunda her `GET /api/status` veya CLI çağrısında yüz binlerce satırı okuyup yazma kilidi (WAL write lock) yarışına (contention) neden olur.
- **SQLite 12 Adımlı Güvenli Tablo Değişikliği (ALTER TABLE, §8) [4]:** SQLite'ta sütun tipi/kısıt değişikliği veya sütun kaldırma gerektiren yapısal göçler için resmî 12 adımlı prosedür zorunludur: `PRAGMA foreign_keys=OFF;` → `BEGIN TRANSACTION;` → yeni tablo oluşturma ve veri kopyalama → eski tabloyu silme → `ALTER TABLE new_X RENAME TO X;` → indeks/tetikleyici/görünümleri yeniden kurma → **`PRAGMA foreign_key_check;`** doğrulaması → `COMMIT;` → `PRAGMA foreign_keys=ON;` [4].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/database.py` (`Database.__init__`, satır 45–47) ve `src/db_schema.py` (`apply_schema_migrations`, satır 167–289):
  - **Doğrulanan gerçek darboğaz:** `src/preview_report.py` satır 343'te her `GET /api/status` isteğinde `with Database(...) as db:` yeni bağlantı açar. Her açılışta `apply_schema_migrations` çalışır ve satır 239–268'deki **iki `UPDATE photos ...` sorgusu** hiçbir sürüm kapısı olmadan `photos` tablosunu baştan sona tarar!
  - `PRAGMA user_version` henüz hiç kullanılmamaktadır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-020` (`P0` — `PRAGMA user_version` Sürüm Kapılı Göç Yöneticisi):** `src/db_schema.py` içindeki `apply_schema_migrations` fonksiyonunu `PRAGMA user_version` ile koru (ör. `CURRENT_SCHEMA_VERSION = 1`). Veritabanı zaten güncel sürümdeyse `SCHEMA_SQL` yeniden çalıştırılmasın ve E7/Unix-saniye `UPDATE photos` tam tablo taramaları **sıfır maliyetle atlansın** (`<0,1 ms`). Gelecekteki yapısal göçlerde `create_sqlite_backup` (otomatik ön-yedek) + resmî 12 adımlı `PRAGMA foreign_key_check` prosedürü uygulansın.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Hız (200K+ Ölçek):** `GO-020` (`PRAGMA user_version` kapısı) tek başına `GET /api/status` ve her CLI komutunun açılışındaki gereksiz 2× tam tablo taramasını ortadan kaldırır; `GO-016` bileşik indeksleri ve `GO-017` `PRAGMA optimize` ile 200K satırda sorgular milisaniye düzeyinde kalır.
2. **Disk ve Bellek:** Harici içerikli FTS5 (`GO-018`) metni kopyalamadan tam-metin arama sunar; 4–8 GB RAM hedefini korur.
3. **Güvenilirlik:** Otomatik yedek + `PRAGMA foreign_key_check` + çevrimdışı `pytest` `EXPLAIN QUERY PLAN` testleriyle sıfır veri kayıplı şema evrimi garanti edilir.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-161` | SQLite Consortium — *Query Planning* (§1.7 Covering Indexes, §1.8 OR-Connected Terms, §2.3–3.2 Sorting & Partial Sort) | Resmî Dokümantasyon | Yüksek | [sqlite.org/queryplanner](https://www.sqlite.org/queryplanner.html) |
| [2] | `K-162` | SQLite Consortium — *SQLite FTS5 Extension* (§4.4 External Content Tables, §6.8–6.9 Merge/Optimize, §6.13 Secure-Delete) | Resmî Dokümantasyon | Yüksek | [sqlite.org/fts5](https://www.sqlite.org/fts5.html) |
| [3] | `K-161` | SQLite Consortium — *PRAGMA Statements* (`optimize`, `busy_timeout`, `mmap_size`, `secure_delete`) | Resmî Dokümantasyon | Yüksek | [sqlite.org/pragma](https://www.sqlite.org/pragma.html) |
| [4] | `K-163` | SQLite Consortium — *ALTER TABLE* (§8 Making Other Kinds Of Table Schema Changes — 12-Step Migration & `foreign_key_check`) | Resmî Dokümantasyon | Yüksek | [sqlite.org/lang_altertable](https://www.sqlite.org/lang_altertable.html) |
