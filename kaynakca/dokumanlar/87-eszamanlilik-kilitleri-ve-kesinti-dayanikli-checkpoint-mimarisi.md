# Alan 87: Eşzamanlılık Kilitleri ve Kesinti-Dayanıklı Checkpoint Mimarisi

- **Katalog ID:** `K-185`, `K-186`, `K-187`
- **Kategori:** Sistem Güvenilirliği ve Çapraz Platform Dokümantasyonu (`dokumanlar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 87 (Konu 286, 287, 288)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Resmî Sistem ve Dil Dokümantasyonu — SQLite Transactions, SQLite Atomic Commit, Python 3 `os` Modülü)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/executor.py`, `src/job_runner.py`, `src/preview_report.py`, `src/database.py`, `src/cluster_planner.py`

---

## Kısa Özet

Google Photos AI Organizer kullanıcıları hem terminalden (`.\gphotos.cmd ...`) hem de tarayıcıdaki Web Kontrol Paneli'nden (`.\gphotos.cmd ui`) aynı `data/organizer.db` ve `data/plan.json` dosyalarına erişebilir. Mevcut `BackgroundJobManager` (`src/job_runner.py`) yalnızca **tek süreç içindeki** eşzamanlı işleri engeller; iki ayrı terminal veya Web UI + CLI eşzamanlı çalıştığında süreçler arası dosya kilidi yoktur. Ayrıca Windows NTFS üzerinde antivirüs/indeksleyici taramaları sırasında `os.replace` geçici `PermissionError` verebilir ve `fsync` yapılmayan JSON yazımları elektrik kesintisinde 0-bayt bozuk dosyaya dönüşebilir. Bu belge; **SQLite Transactions (`BEGIN IMMEDIATE`)** [1], **SQLite Atomic Commit** [2] ve **Python `os.replace` / `os.fsync`** [3] resmî belirtimleriyle çapraz-platform (Windows/macOS/Linux) kilit ve kesinti-dayanıklı checkpoint mimarisini tanımlar.

---

## 286. Süreçler Arası (Cross-Process) İş Kilidi ve `BEGIN IMMEDIATE` (`K-185`)

### 1. Literatür ve Teknik Bulgular

- **`BEGIN DEFERRED` vs. `BEGIN IMMEDIATE` Kilitlenme Farkı (SQLite Transactions, §2.2) [1]:** SQLite'ın varsayılan işlem modu `DEFERRED`'dir: işlem `SELECT` ile başlarsa okuma kilidi alır, ardından aynı işlem içinde `INSERT`/`UPDATE` gelince yazma kilidine yükseltmeye çalışır. İki eşzamanlı bağlantı aynı anda okuma kilidinden yazma kilidine yükselmeye çalıştığında `busy_timeout` beklemeden anında **`SQLITE_BUSY` (deadlock)** döner. Buna karşılık **`BEGIN IMMEDIATE`** yazma kilidini en başta alır ve diğer yazıcı bitene kadar `busy_timeout` boyunca güvenli biçimde bekler [1].
- **Çekirdek Düzeyi Süreç Kilitleri (SQLite Atomic Commit, §3.2 & §9.1) [2]:** İşletim sistemi çekirdeğindeki dosya kilitleri (Windows `msvcrt.locking` / Win32 `LockFileEx`, POSIX `fcntl.flock`), kilidi tutan süreç çökse veya elektrik kesilse bile çekirdek tarafından otomatik serbest bırakılır ("stale lock" bırakmaz). Ayrıca SQLite §9.1, ağ dosya sistemlerinde (SMB/NFS) yerel kilitlerin bozulabileceği konusunda uyararak veritabanının yerel diskte tutulmasını önerir [2].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/job_runner.py` (`BackgroundJobManager`, `JobBusyError`): Yalnızca bellek içi `threading.Lock` ile Web UI üzerinden aynı anda iki iş başlatılmasını engeller; ayrı bir terminalde çalışan `scan`, `analyze`, `plan` veya `execute` süreçlerini göremez.
- `src/database.py`: `with self.conn:` bağlamı Python `sqlite3` varsayılan `DEFERRED` işlemini kullanır (`isolation_level` varsayılanı); eşzamanlı okuma+yazma yükseltmelerinde `SQLITE_BUSY` riski taşır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-056` (`P0` — Çapraz-Platform Süreçler Arası Yazma Kilidi (`data/.pipeline.lock`)):** `scan`, `analyze`, `plan` ve `execute --execute` komutlarının girişinde işletim sistemi çekirdek kilidi (`msvcrt` / `fcntl` veya `filelock`) ile `data/.pipeline.lock` dosyası al; süreç çökse dahi kilit işletim sistemi tarafından anında bırakılsın. Kilit meşgulse kullanıcıya çalışan faz ve PID bilgisiyle temiz hata mesajı göster.
- **`GO-057` (`P1` — Yazma İşlemlerinde `BEGIN IMMEDIATE` Bağlam Yöneticisi):** `src/database.py` içine `with db.write_transaction():` (`BEGIN IMMEDIATE`) bağlamı ekle; Web UI (`GET /api/status` / `POST /api/save-plan`) ile arka plan CLI yazıcıları arasında kilit yükseltme kaynaklı `SQLITE_BUSY` hatalarını ortadan kaldır.

---

## 287. Windows / POSIX Atomik Dosya Yazımı ve `fsync` Dayanıklılığı (`K-186`)

### 1. Literatür ve Teknik Bulgular

- **Python `os.fsync` ve `os.replace` Garantileri [3]:**
  - `os.fsync(fd)`: Unix'te yerel `fsync()`, Windows'ta Microsoft `_commit()` çağırarak işletim sistemi tamponlarını fiziksel diske boşaltır [3].
  - `os.replace(src, dst)`: Aynı dosya sisteminde POSIX'te atomik yeniden adlandırma sağlar; Windows'ta ise hedef dosya başka bir süreç (ör. Windows Defender veya eşzamanlı okuyucu) tarafından kısa süreliğine açık tutuluyorsa geçici `PermissionError` fırlatabilir.
- **Sıcak Günlük (Hot Journal / WAL) Koruma Kuralı (SQLite Atomic Commit, §9.5) [2]:** Çökme veya güç kesintisi sonrası diskte kalan `-wal` / `-shm` / `-journal` dosyaları asla kullanıcı veya temizlik betiği tarafından silinmemeli/yeniden adlandırılmamalıdır; SQLite sonraki açılışta bu dosyalarla otomatik kurtarma yapar [2].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/preview_report.py` (`save_edited_plan_payload`, satır 290–292): `tmp_path = plan_path.with_suffix(".json.tmp")`, `tmp_path.write_text(...)`, `tmp_path.replace(plan_path)` ile geçici dosya üzerinden yazma yapar — iyi bir başlangıçtır, ancak (a) `f.flush()` + `os.fsync(f.fileno())` çağırmaz, (b) Windows'ta kısa süreli `PermissionError` için yeniden deneme (retry) yapmaz.
- `src/maintenance.py` (`run_cleanup`): Temizlik rutininde `-wal` / `-shm` / `-journal` dosyalarına kesinlikle dokunulmaması garanti altında tutulmalıdır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-058` (`P1` — `atomic_write_text` Yardımcı Fonksiyonu: `flush` + `os.fsync` + Windows Retry):** `plan.json`, `plan_preview.html` ve `config.yaml` (`audit-albums --apply`) yazımlarını tek bir `atomic_write_text(path, content)` yardımcısında topla: aynı dizinde benzersiz `.tmp` dosyasına yaz → `flush()` + `os.fsync()` → Windows `PermissionError` için 3 kısa beklemeli (`25/50/100 ms`) `os.replace()`.

---

## 288. Kesinti-Dayanıklı (Crash-Consistent) Faz 4 Checkpoint Mimarisi (`K-187`)

### 1. Literatür ve Teknik Bulgular

- **İdempotent İki-Fazlı Kayıt (Create-Before-Commit Penceresi):** Faz 4 (`run_execute`) uzak Google Fotoğraflar sunucusuna `OXvT9d` (albüm oluştur) ve `E1Cajb` (albüme ekle) çağrısı yaptıktan sonra yerel SQLite `plan_actions` tablosunu `completed` olarak günceller. Eğer `OXvT9d` başarıyla dönüp albümü oluşturduktan hemen sonra (yerel DB'ye yazılmadan önce) süreç kesilirse, sonraki çalıştırmada aynı başlıkla ikinci bir boş albüm açılma riski doğar.
- **Çözüm:** `execute` yeniden başlatıldığında, `action_type == 'create_and_add'` için yerel DB'de `albums` tablosu yanında **hızlı başlık-tabanlı uzaktan doğrulama (`sync-albums` delta veya mevcut albüm eşleşmesi)** + her parti sonrası tek atomik `BEGIN IMMEDIATE` checkpoint işlemi kesinti penceresini kapatır.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/executor.py` (satır 300–318): Yeni albüm oluşturmadan önce `db.get_album_by_title(...)` ile yerel DB'yi kontrol eder ve `rpc.create_album` hemen ardından `db.register_created_album` çağırır (iyi tasarım). Ayrıca `create_sqlite_backup` (satır 48–75) `--execute` öncesinde `sqlite3.Connection.backup()` ile sıcak yedek alır.
- **Boşluk:** `rpc.create_album` ile `db.register_created_album` arasında veya `apply_with_bisection` ile `mark_plan_actions_completed` arasında süreç öldürülürse (ör. `Ctrl+C` / güç kesintisi), kullanıcı `execute --execute` tekrar çalıştırdığında kısmi durum kurtarması için `doctor` tanı uyarısı ve `SIGBREAK`/`SIGINT` zarif durdurma (graceful drain — mevcut parti biter, checkpoint yazılır, sonra çıkılır) yoktur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-059` (`P1` — Faz 4 Zarif Durdurma (Graceful Shutdown Drain) ve Parti Checkpoint'i):** `src/executor.py` içinde `SIGINT`/`SIGTERM` yakalandığında aktif RPC partisini yarıda kesmek yerine mevcut `apply_with_bisection` partisinin yerel SQLite checkpoint'ini tamamlayıp temiz çıkış yap; böylece yarım kalmış parti sıfırlanır.
- **`GO-060` (`P2` — `doctor` İçinde Hot-WAL / Yarım Kalmış Checkpoint ve Lock Denetimi):** `src/maintenance.py` (`run_doctor`) içine aktif `.pipeline.lock` kontrolü, SQLite `PRAGMA quick_check` ve yarım kalmış `plan_actions` (`pending` + `failed` sayısı) kurtarma rehberi ekle.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Veri Bütünlüğü:** Süreçler arası kilit (`GO-056`), `BEGIN IMMEDIATE` (`GO-057`) ve `fsync`+retry'lı `atomic_write_text` (`GO-058`) ile Windows ve POSIX ortamlarında eşzamanlı kullanım veya ani elektrik kesintisinde sıfır dosya/DB bozulması sağlanır.
2. **Güvenilir Yürütme:** Zarif durdurma (`GO-059`) sayesinde kullanıcı 2.000 fotoğraflık `execute --execute` işlemini ortada `Ctrl+C` ile durdursa dahi hiçbir parti belirsiz durumda kalmaz.
3. **Sıfır Yeni Bağımlılık:** `msvcrt`/`fcntl`, `os.fsync`, `os.replace`, `signal` ve `sqlite3` tamamen Python standart kütüphanesidir; tüm senaryolar çevrimdışı `pytest` ile doğrulanabilir.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-185` | SQLite Consortium — *Transaction* (§2.2 `DEFERRED`, `IMMEDIATE`, and `EXCLUSIVE` Transactions) | Resmî Dokümantasyon | Yüksek | [sqlite.org/lang_transaction](https://www.sqlite.org/lang_transaction.html) |
| [2] | `K-185`, `K-187` | SQLite Consortium — *Atomic Commit In SQLite* (§3.2 Kernel Locks, §9.1–9.2 Locking & Flushes, §9.5 Hot Journals) | Resmî Dokümantasyon | Yüksek | [sqlite.org/atomiccommit](https://www.sqlite.org/atomiccommit.html) |
| [3] | `K-186` | Python Software Foundation — *`os` Module Reference* (`os.replace`, `os.fsync`, Windows `_commit` & POSIX Atomic Rename) | Resmî Dil Dokümantasyonu (Python 3) | Yüksek | [Python os.replace](https://docs.python.org/3/library/os.html#os.replace) |
