# Domain 54: Çapraz Platform Dosya Sistemi İzleme, Güç/Termal Farkındalıklı Arka Plan İndeksleme ve Atomik Yazma

**Kapsam:** Yerel fotoğraf klasörlerinin çapraz platform izlenmesi (`watchdog`, `watchfiles`), pil/termal/kullanıcı boşta kalma (CPU-idle) durumuna duyarlı arka plan VLM/embedding zamanlaması ve `plan.json`, SQLite yedekleri ile thumbnail önbellekleri için çökme-güvenli (crash-safe) atomik dosya yazımı.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Çapraz Platform Dosya Sistemi İzleyicileri (`watchdog` ve `watchfiles`)

Masaüstü ve yerel sunucu ortamlarında yeni eklenen veya değişen fotoğraf dosyalarını düşük CPU maliyetiyle yakalamak için işletim sistemi çekirdeğinin sunduğu yerel olay (event) arayüzleri kullanılır:

| Platform | Çekirdek / Sistem API'si | Çalışma Modeli ve Kısıtları | `watchdog` Sınıfı | `watchfiles` (Rust `notify`) |
| :--- | :--- | :--- | :--- | :--- |
| **Linux** | `inotify` (`man 7 inotify`) | İzlenen her alt dizin için ayrı bir *watch descriptor* (WD) ayırır. Çok derin dizin ağaçlarında çekirdek limitine takılabilir. | `InotifyObserver` | `notify::INotifyWatcher` |
| **Windows** | `ReadDirectoryChangesW` | Dizin tanıtıcısı üzerinden çekirdek tamponuna (varsayılan 64 KB) olay yazar; taşma durumunda `ERROR_NOTIFY_ENUM_DIR` (1022) döner. | `WindowsApiObserver` | `notify::ReadDirectoryChangesWatcher` |
| **macOS** | `FSEvents` | Tüm dizin hiyerarşisi için özyinelemeli (recursive) olay akışı sağlar; dizin başına ayrı FD gerektirmez. | `FSEventsObserver` | `notify::FsEventWatcher` |
| **Ağ / NAS (SMB, NFS)** | Çekirdek olayı yok / güvenilmez | Uzak dosya sistemlerinde yerel olay akışı ya hiç iletilmez ya da bağlantı kopmalarında sessizce düşer. | `PollingObserver` | `force_polling=True` |

#### Kritik Sınırlar ve Mühendislik Önlemleri

1. **Linux `inotify` İzleme Limitleri:**
   * Linux çekirdeği kullanıcı başına `fs.inotify.max_user_watches`, `fs.inotify.max_user_instances` ve `fs.inotify.max_queued_events` limitleri uygular. Büyük fotoğraf arşivlerinde veya `.git` / `node_modules` / `.cache` içeren dizinlerde limit aşıldığında `OSError: [Errno 28] inotify watch limit reached` hatası oluşur.
   * **Çözüm:** Uygulama seviyesinde gürültülü dizinleri (`DefaultFilter` veya özel yol filtresiyle `.cache`, `.tmp`, `.git` vb.) izleme dışında bırakmak ve dokümantasyonda gerekirse `sysctl fs.inotify.max_user_watches=524288` ayarını önermek gerekir.
2. **Windows `ReadDirectoryChangesW` Tampon Taşması ve NAS/SMB Geri Dönüşü (Polling Fallback):**
   * Toplu dosya kopyalama (ör. SD karttan binlerce RAW/JPEG aktarımı) sırasında 64 KB'lık çekirdek tamponu dolarsa `ReadDirectoryChangesW` kısmi liste döndürmez; `ERROR_NOTIFY_ENUM_DIR` (Win32 hata kodu 1022) üretir ve izlenen dizinin yeniden taranmasını (full rescan) zorunlu kılar.
   * SMB/NAS ağ paylaşımlarında (`\\nas\photos` veya ağ sürücüleri) `RDBSS` yönlendiricisi üzerinden gelen bildirimler ağ gecikmesi veya uyku/kopma (`ERROR_NETNAME_DELETED`) nedeniyle kaybolabilir. Bu nedenle UNC yolları veya ağ dosya sistemleri tespit edildiğinde otomatik olarak **`PollingObserver` / `watchfiles(..., force_polling=True)`** moduna düşülmelidir.
3. **Kısmi Kopya (In-Progress Transfer) Kararlılaştırma ve Debouncing:**
   * İşletim sistemi olayları (`Created` / `IN_MODIFY`) dosya kopyalaması **başladığında** tetiklenir, bittiğinde değil. Dosya yazımı bitmeden perceptual hash (`dHash`) veya VLM analizi başlatılırsa bozuk/eksik dosya okunur.
   * **Üç Aşamalı Güvenli Hazır-Olma Hattı:**
     1. **Debouncing:** Aynı dosya yolu için gelen ardışık olaylarda izleyen zamanlayıcıyı (ör. 500–1000 ms; `watchfiles`'ta `debounce` / `step` parametreleri) sıfırlamak.
     2. **Boyut ve `mtime` Kararlılık Penceresi:** Kısa bir aralıkla (ör. 200–300 ms) iki kez `os.stat()` çağırıp `(st_size, st_mtime)` değerlerinin değişmediğini doğrulamak. Ayrıca `.tmp`, `.part`, `.crdownload`, `.download` gibi geçici uzantıları filtrelemek.
     3. **Özel Kilit Kontrolü ve Hash Öncesi/Sonrası Doğrulama:** Dosyayı okumaya çalışarak (Windows'ta yazma kilidi varsa `PermissionError`/`OSError` yakalanır) kilidin kalktığını doğrulamak; hash/analiz öncesi `(st_size, st_mtime)` anlık görüntüsü alıp işlem bitiminde tekrar `os.stat()` ile dosya mutasyonu olmadığını (race condition guard) teyit etmek.

---

### 1.2 Pil, Termal Durum ve CPU-Boşta (Idle) Farkındalıklı Arka Plan İndeksleme

Yerel VLM çıkarımı, embedding üretimi veya toplu thumbnail işleme gibi yoğun iş yükleri, dizüstü bilgisayarlarda pili hızla tüketebilir, termal kısılmaya (thermal throttling) yol açabilir ve ön plandaki kullanıcı deneyimini kilitleyebilir.

| Boyut | Çapraz Platform (`psutil`) | Windows Yerel API (`ctypes` / Win32) | macOS Yerel API | Linux Yerel Arayüzü |
| :--- | :--- | :--- | :--- | :--- |
| **Pil / Güç Kaynağı** | `psutil.sensors_battery()` (`power_plugged`, `percent`, `secsleft`) | `GetSystemPowerStatus` (`SYSTEM_POWER_STATUS`: `ACLineStatus`, `BatteryFlag`, `BatteryLifePercent`) | `IOPSCopyPowerSourcesInfo` + `IOPSGetPowerSourceDescription` veya `pmset -g batt` | `/sys/class/power_supply/BAT*/status` ve `online` (AC adaptör) |
| **Uyku Engelleme** | Yok | `SetThreadExecutionState(ES_CONTINUOUS \| ES_SYSTEM_REQUIRED)` (iş bitince `ES_CONTINUOUS` ile sıfırlanır) | `IOPMAssertionCreateWithName` veya `caffeinate` | `systemd-inhibit` (D-Bus / CLI) |
| **Termal Durum** | `psutil.sensors_temperatures()` (yalnızca Linux/FreeBSD; **Windows'ta desteklenmez**) | WMI/ACPI üreticiye bağlı ve kırılgandır; pratikte CPU yükü + adaptif bekleme tercih edilir | `NSProcessInfo.processInfo().thermalState()` (`0`: Nominal, `1`: Fair, `2`: Serious, `3`: Critical) | `/sys/class/thermal/thermal_zone*` (`psutil.sensors_temperatures()` üzerinden `coretemp` / `k10temp`) |
| **Kullanıcı Boşta (Idle) Süresi** | Dolaylı (`psutil.cpu_percent()`) | `GetLastInputInfo` + `GetTickCount()` ile son klavye/fare girişinden beri geçen ms | `IOHIDSystem` altındaki `HIDIdleTime` (`ioreg -c IOHIDSystem` veya IOKit) | X11/Wayland/D-Bus idle veya `psutil.cpu_percent()` |
| **Süreç / G/Ç Önceliği** | `psutil.Process.nice()` / `ionice()` | `SetPriorityClass(..., PROCESS_MODE_BACKGROUND_BEGIN)` (CPU + disk I/O + bellek önceliğini birlikte düşürür) | `os.nice(10)` / `setpriority` (`PRIO_DARWIN_BG`) | `os.nice(10..19)` ve `ionice` (`IOPRIO_CLASS_IDLE` / `BE`) |

#### Politika Tasarımı (Polite Background Indexing)
* **Pil Koruması:** `psutil.sensors_battery()` `None` değilse ve `power_plugged is False` ise (özellikle `percent < 30` durumunda), ağır yerel VLM ve embedding görevleri otomatik olarak duraklatılmalı (`paused_on_battery`), yalnızca hafif dosya izleme veya kullanıcı açıkça zorlarsa (`--ignore-battery`) çalıştırılmalıdır.
* **Termal Geri Çekilme (Backoff):** macOS'ta `thermalState >= 2` (Serious/Critical), Linux'ta CPU sıcaklığı `> 85.0 °C`, Windows dahil tüm platformlarda genel sistem CPU kullanımı `> 90%` olduğunda işçiler (workers) `10–30 s` soğuma beklemesine geçmelidir.
* **Ön Plan Nezaket Modu:** Arka plan indeksleme alt süreçleri Windows'ta `PROCESS_MODE_BACKGROUND_BEGIN` (veya `BELOW_NORMAL_PRIORITY_CLASS`), POSIX sistemlerde `os.nice(10)` ile başlatılmalıdır; böylece disk G/Ç kuyruğu kullanıcının aktif uygulamalarını engellemez.

---

### 1.3 Atomik Dosya Yazımı, Çökme-Güvenli Staging ve Kısmi Aktarım Koruması

JSON durum/plan dosyaları (`plan.json`), HTML önizleme raporları ve thumbnail önbellekleri doğrudan `Path.write_text()` veya `Path.write_bytes()` ile üzerine yazıldığında, yazma ortasında yaşanacak bir güç kesintisi, OOM veya süreç sonlandırması (`SIGKILL`/`TerminateProcess`) dosyayı **0 bayt** veya **yarım kalmış (bozuk JSON/JPEG)** durumda bırakır.

#### Çökme-Güvenli Atomik Yazma Protokolü
1. **Aynı Dizin İçinde Geçici Dosya (`.tmp` Staging):** `tempfile.mkstemp(dir=target_path.parent, prefix=f".{target_path.name}.", suffix=".tmp")` ile geçici dosya mutlaka hedefle **aynı dosya sistemi/bölüm (volume)** üzerinde oluşturulmalıdır. Farklı bölümde oluşturulursa `os.replace()` atomik olmaz ve `EXDEV` (cross-device link) hatası verir.
2. **Tampon Boşaltma ve Disk Senkronizasyonu (`flush` + `fsync`):**
   * Python kullanıcı alanı tamponunu boşaltmak için `f.flush()`, işletim sistemi sayfa önbelleğini kalıcı depolamaya zorlamak için `os.fsync(f.fileno())` çağrılmalıdır.
   * Windows'ta `os.fsync()`, Win32 `FlushFileBuffers` API'sine karşılık gelir.
3. **Atomik Değiştirme (`os.replace` vs `os.rename`):**
   * `os.replace(tmp_path, target_path)` POSIX'te atomik `rename(2)` sistem çağrısını, Windows'ta ise `MoveFileExW(..., MOVEFILE_REPLACE_EXISTING)` çağrısını kullanır. `os.rename()` Windows'ta hedef dosya zaten varsa `FileExistsError` fırlattığı için çapraz platform kodda daima `os.replace()` kullanılmalıdır.
   * **Windows Antivirüs / İndeksleyici Kilidi:** Windows Defender veya arama indeksleyicisi `.tmp` dosyasını kapatıldığı anda taramaya alırsa `os.replace()` geçici olarak `PermissionError` (Access Denied) fırlatabilir. Üretim kodunda `os.replace()` çevresinde kısa üssel geri çekilmeli (ör. 3–5 deneme, 20–100 ms) bir yeniden deneme döngüsü (retry loop) bulunmalıdır.
4. **Üst Dizin `fsync` Farkı (POSIX vs Windows):**
   * POSIX dosya sistemlerinde (`ext4`, `XFS`, `APFS`) `os.fsync(fd)` yalnızca dosya verisini ve inode'u diske yazar; yeni ad-inode eşleşmesini kalıcı kılmak için üst dizinin de `os.open(dir_path, os.O_RDONLY)` + `os.fsync(dir_fd)` ile senkronize edilmesi gerekir.
   * Windows'ta dizin tanıtıcıları üzerinde `FlushFileBuffers` çağrısı tutarsızdır ve hata verebilir; NTFS günlükleme (journaling) dizin meta verisini yerel olarak yönettiğinden `os.name == "posix"` kontrolü ile yalnızca POSIX'te uygulanmalıdır.
5. **Kısmi Aktarım Koruması (Thumbnail ve Yedekler):**
   * İndirilen veya üretilen thumbnail dosyaları doğrudan `media_key.jpg` olarak yazılmak yerine önce `media_key.jpg.tmp` dosyasına yazılmalı, `flush()` + `os.fsync()` sonrası (tercihen temel başlık/boyut doğrulamasıyla) `os.replace()` ile nihai adına taşınmalıdır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızda yapılan incelemede aşağıdaki doğrudan iyileştirme noktaları tespit edilmiştir:

1. **`plan.json` Atomik Olmayan Yazımı (`src/cluster_planner.py` & `src/executor.py`):**
   * `src/cluster_planner.py` içinde hem boş plan durumunda (satır 787–788) hem de ana plan çıktısında (satır 1871–1872) `target_plan_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")` doğrudan çağrılmaktadır.
   * Yazma sırasında süreç sonlandırılırsa `data/plan.json` bozulur ve `src/executor.py` satır 124'teki `PlanDocument.model_validate_json(target_plan_path.read_text(encoding="utf-8"))` çağrısı `ValidationError` / `JSONDecodeError` ile çöker.
2. **Thumbnail Önbelleğinde Kısmi Dosya Riski (`src/auth_and_scraper.py`):**
   * `_download_via_context_or_page()` fonksiyonu (satır 259 ve 282) indirilen baytları doğrudan `dest_path.write_bytes(...)` ile `data/.cache/thumbnails/{media_key}.jpg` konumuna yazmaktadır.
   * Ardından `_process_thumb()` (satır 825) önbellek isabetini `if dest.exists() and dest.stat().st_size > 0:` koşuluyla kontrol etmektedir. Yarım kalmış veya bozuk bir dosya `st_size > 0` koşulunu sağlayarak geçerli sanılabilir ve `compute_dhash_hex(dest)` aşamasında hata üretebilir.
3. **SQLite Sıcak Yedeklemesinde Staging Eksikliği (`src/executor.py`):**
   * `create_sqlite_backup()` (satır 48–75) `src_conn.backup(dst_conn)` çıktısını doğrudan `organizer_{ts}.db` dosyasına yazmaktadır. Yedekleme ortasında kesinti olursa `backup_dir` içinde bozuk bir `.db` anlık görüntüsü kalabilir; önce `.tmp` dosyasına yedekleyip tamamlanınca `os.replace()` yapmak daha güvenlidir.
4. **Arka Plan Alt Süreçlerinde Güç/Öncelik Farkındalığı Yok (`src/job_runner.py`):**
   * `BackgroundJobManager.start_job()` (satır 151–194) `subprocess.Popen` ile `main.py` alt sürecini varsayılan öncelikle başlatmaktadır; `analyze` veya `plan` gibi uzun süren yerel embedding/VLM işlerinde pil durumu (`psutil.sensors_battery()`), termal baskı veya OS arka plan önceliği (`PROCESS_MODE_BACKGROUND_BEGIN` / `os.nice`) henüz uygulanmamaktadır.

---

## 3. Önceliklendirilmiş Öneriler (P0 / P1 / P2)

### P0 — Acil / Doğrudan Güvenilirlik
* **Ortak `atomic_write_bytes` / `atomic_write_text` Yardımcısı:** `src/utils/atomic_io.py` (veya mevcut yardımcı modül) içinde aynı dizinde `.tmp` oluşturan, `flush()` + `os.fsync()` yapan, Windows `PermissionError` için kısa retry içeren `os.replace()` kullanan ve POSIX'te üst dizini `fsync` eden bir yardımcı yazmak.
* **`plan.json`, Thumbnail ve SQLite Yedeklerini Atomik Hale Getirmek:** `src/cluster_planner.py` (satır 788, 1872), `src/auth_and_scraper.py` (`_download_via_context_or_page` satır 259, 282) ve `src/executor.py` (`create_sqlite_backup` satır 59–66) noktalarını `.tmp` + `os.replace()` modeline geçirmek.

### P1 — Güç ve Kaynak Farkındalığı
* **Arka Plan İş Önceliği Düşürme (`src/job_runner.py`):** `BackgroundJobManager.start_job()` tarafından başlatılan `analyze` / `plan` alt süreçlerine Windows'ta `BELOW_NORMAL_PRIORITY_CLASS` (veya `PROCESS_MODE_BACKGROUND_BEGIN`), Linux/macOS'ta `os.nice(10)` uygulamak.
* **Pil ve Termal Duraklatma Koruması:** `psutil` (opsiyonel bağımlılık veya güvenli fallback ile) üzerinden `sensors_battery()` kontrolü ekleyerek cihaz pildeyken (`power_plugged is False`) ağır yerel embedding/VLM döngülerini duraklatmak veya kullanıcıya uyarı göstermek; macOS'ta `NSProcessInfo.thermalState`, Linux'ta `sensors_temperatures()` ve tüm platformlarda `cpu_percent()` ile adaptif bekleme (backoff) uygulamak.

### P2 — Yerel Klasör İzleme (Gelecek Özelliği)
* **Yerel Arşiv İzleyicisi (`watchfiles` + Polling Fallback):** Kullanıcı yerel bir fotoğraf klasörünü (ör. Google Takeout veya kamera aktarım klasörü) izlemek isterse Rust tabanlı `watchfiles` kullanmak; ağ/NAS yollarında `force_polling=True` etkinleştirmek ve yeni dosyaları işlemeden önce 500–1000 ms debounce + `(st_size, st_mtime)` kararlılık penceresi + hash öncesi/sonrası `stat` doğrulamasından geçirmek.

---

## 4. Kaynaklar ve Referanslar

| Başlık / Konu | Kurum / Proje | URL |
| :--- | :--- | :--- |
| Python `os.replace` Resmi Dokümantasyonu | Python Software Foundation | https://docs.python.org/3/library/os.html#os.replace |
| `watchdog` Dokümantasyonu | Python Watchdog | https://watchdog.readthedocs.io/ |
| `watchfiles` Resmi Dokümantasyonu | Watchfiles (Rust `notify` + Python) | https://watchfiles.helpmanual.io/ |
| `psutil.sensors_battery` API Referansı | psutil | https://psutil.readthedocs.io/en/latest/#psutil.sensors_battery |
| `ReadDirectoryChangesW` Win32 API | Microsoft Learn | https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-readdirectorychangesw |
| `FlushFileBuffers` Win32 API | Microsoft Learn | https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-flushfilebuffers |
| `GetSystemPowerStatus` Win32 API | Microsoft Learn | https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-getsystempowerstatus |
| `SetThreadExecutionState` Win32 API | Microsoft Learn | https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setthreadexecutionstate |
| `SetPriorityClass` (`PROCESS_MODE_BACKGROUND_BEGIN`) | Microsoft Learn | https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-setpriorityclass |
| `NSProcessInfo.thermalState` Dokümantasyonu | Apple Developer | https://developer.apple.com/documentation/foundation/processinfo/thermalstate |
| `inotify(7)` Linux Kılavuz Sayfası | Linux man-pages | https://man7.org/linux/man-pages/man7/inotify.7.html |
