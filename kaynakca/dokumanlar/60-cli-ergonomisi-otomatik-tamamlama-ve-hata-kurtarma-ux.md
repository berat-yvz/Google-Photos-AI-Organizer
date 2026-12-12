# Domain 60: CLI Ergonomisi, Otomatik Tamamlama ve Hata Kurtarma UX

> **Kapsam:** Command Line Interface Guidelines (CLIG), `NO_COLOR`/`FORCE_COLOR` standartları, Rich `stdout`/`stderr` ayrımı ve `--json` çıktı modu, Typer kabuk otomatik tamamlama (`--install-completion`), `<sysexits.h>` tabanlı semantik çıkış kodları ve Windows/POSIX sinyal yönetimi ile kesintiye dayanıklı SQLite/Rich/Chrome-CDP kurtarma mimarisi.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Command Line Interface Guidelines (CLIG), Renk Standartları ve Yapılandırılmış `--json` Çıktısı

Modern komut satırı arayüzleri (CLI) hem etkileşimli insan kullanıcılarına hem de otomasyon boru hatlarına (`jq`, PowerShell `ConvertFrom-Json`, CI/CD betikleri) aynı anda hizmet etmek zorundadır. **Command Line Interface Guidelines (clig.dev)** bu ikili doğayı şu temel kurallarla tanımlar:

1. **Akım Ayrımı (`stdout` vs `stderr`):**
   - **`stdout` (Standart Çıktı):** Yalnızca komutun birincil, makine tarafından tüketilebilir verisini (ör. `--json` çıktısı, düz liste veya borulanabilir veri) taşımalıdır.
   - **`stderr` (Standart Hata):** İnsan odaklı tanı mesajları, uyarılar, hata açıklamaları, Rich ilerleme çubukları (`Progress`) ve görsel paneller `stderr` akımına yönlendirilmelidir. Aksi takdirde `gphotos status --json | jq .` gibi bir boru hattında ilerleme satırları veya ANSI kaçış dizileri JSON ayrıştırıcısını bozar.
2. **TTY Algılama (`isatty()`):**
   - Çıktının bir insana mı yoksa bir dosyaya/boruya mı gittiğini anlamanın temel sezgisel yolu `sys.stdout.isatty()` ve `sys.stderr.isatty()` kontrolüdür. Bir akım TTY değilse animasyonlar, spinner'lar ve otomatik renk kodları devre dışı bırakılmalıdır.
3. **`NO_COLOR` ve `FORCE_COLOR` Standartları:**
   - **`NO_COLOR` (no-color.org, 2017):** Varsayılan olarak ANSI renk ekleyen tüm CLI araçları, `NO_COLOR` ortam değişkeni tanımlı ve **boş olmayan bir string** olduğunda (değeri `1`, `true` veya `false` olsa bile) renk eklemeyi durdurmalıdır. Ek olarak `TERM=dumb` ve `--no-color` bayrağı da renkleri kapatmalıdır.
   - **`FORCE_COLOR` (force-color.org, 2023):** CI/CD ortamlarında veya çıktısı borulanan durumlarda renklerin korunması istendiğinde, `FORCE_COLOR` tanımlı ve boş değilse ANSI renkleri zorlanmalıdır.
   - **Öncelik Sırası:** Açık CLI bayrağı (`--no-color` / `--color=always`) > `FORCE_COLOR` / `NO_COLOR` ortam değişkenleri > TTY algılama (`isatty()`).
4. **Rich `Console` ile Çift Akım Mimarisi:**
   - Rich kütüphanesinde `Console(stderr=True)` parametresi tüm insan arayüzünü (tablolar, paneller, loglar) `sys.stderr` üzerine yönlendirirken; `no_color` (varsayılan `None` iken `NO_COLOR` ortam değişkenini otomatik okur) ve `force_terminal` parametreleri TTY/renk davranışını yönetir.
   - Makine çıktısı için `--json` bayrağı verildiğinde, `rich.console.Console.print_json()` yerine **saf, renksiz ve indentlenmiş `json.dumps(..., ensure_ascii=False)`** çıktısının doğrudan `sys.stdout.write()` ile basılması önerilir; çünkü `print_json()` varsayılan olarak ANSI sözdizimi renklendirmesi uygular ve `stdout` TTY değilse bile Rich yapılandırmasına bağlı yan etkiler üretebilir.

---

### 1.2. Kabuk Otomatik Tamamlama (Shell Autocompletion) ve Standartlaştırılmış Çıkış Kodları

#### A. Typer Kabuk Tamamlama (`--install-completion` / `--show-completion`)
Typer, altında **Click** tamamlama motorunu ve kabuk algılama için **`shellingham`** kütüphanesini kullanır:

- **Otomatik ve Manuel Kurulum:** `typer[all]` veya `shellingham` kuruluysa `--install-completion` aktif kabuğu (Bash, Zsh, Fish, PowerShell) algılayıp profil dosyasına (`~/.bashrc`, `~/.zshrc`, `$PROFILE`) tamamlama betiğini ekler. Kabuk belirtmek için `--install-completion powershell` veya betiği incelemek için `--show-completion powershell` kullanılır.
- **Windows PowerShell ve `ExecutionPolicy` Engeli:** Windows sistemlerde varsayılan yürütme ilkesi (`Restricted`), `$PROFILE` (`Microsoft.PowerShell_profile.ps1`) dosyasının yüklenmesini *"running scripts is disabled on this system"* hatasıyla engeller. Tamamlamanın çalışması için kullanıcının `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` çalıştırması gerekir.
- **`.cmd` Sarmalayıcı vs `pyproject.toml` `[project.scripts]` Giriş Noktası:** Typer/Click tamamlama mekanizması, kabukta çağrılan komut adını (`_COMPLETE` ortam değişkeni ile) doğrudan Python giriş noktasına bağlar. `gphotos.cmd` gibi bir `.cmd` dosyası PowerShell tamamlama betiğinin beklediği `.exe` / Python shim imzasıyla her zaman temiz eşleşmez ve argüman yönlendirmesinde sorun çıkarabilir. Bunun yerine `pyproject.toml` içinde `[project.scripts]` (`gphotos = "main:app"`) tanımlayıp `pip install -e .` ile `.venv\Scripts\gphotos.exe` üretmek, PowerShell, Bash ve Zsh tamamlamalarının sorunsuz çalışması için standart yoldur.

#### B. `<sysexits.h>` ve Semantik Çıkış Kodları
**CLIG**, çıkış kodlarının CLI'ın dış dünyaya sunduğu bir **API** olduğunu vurgular; her hatada yalnızca `1` döndürmek otomasyon betiklerinin hatanın türünü ayırt etmesini imkânsız kılar. BSD/POSIX kökenli **`<sysexits.h>`** standardı `64`–`78` aralığını özel durumlar için ayırır:

| Kod | Sabit / Semantik | Anlamı | Önerilen CLI Kullanım Senaryosu |
| :---: | :--- | :--- | :--- |
| **0** | `EX_OK` | Başarılı sonlanma | Tüm işlemler hatasız tamamlandı |
| **1** | Genel Hata | Yakalanmayan / genel çalışma hatası | Beklenmeyen istisna veya genel başarısızlık |
| **2** | `EX_PARTIAL` *(özel)* / Click Kullanım | Kısmi başarı veya argüman sözdizimi hatası | Toplu işlemde bazı öğeler işlendi, bazıları atlandı/hata verdi *(Not: Click/Typer argüman hatasında 2 döndürür; kısmi başarı için `10` veya `65`–`78` dışı çakışmasız kod tercih edilebilir)* |
| **64** | `EX_USAGE` | Komut satırı kullanım hatası | Geçersiz bayrak kombinasyonu veya eksik zorunlu argüman |
| **65** | `EX_DATAERR` | Girdi verisi biçim hatası | Bozuk `plan.json` veya geçersiz şema |
| **66** | `EX_NOINPUT` | Girdi dosyası açılamıyor | Verilen plan dosyası veya hedef dizin bulunamadı |
| **69** | `EX_UNAVAILABLE` | Harici servis erişilemiyor | Chrome/CDP portu kapalı, ağ veya RPC erişim hatası |
| **75** | `EX_TEMPFAIL` | Geçici hata (yeniden denenebilir) | **`DailyQuotaExhaustedError`** (API günlük kotası doldu, yarın tekrar denenebilir) |
| **77** | `EX_NOPERM` | İzin / güvenlik ihlali | **`SafetyViolationError`** (`--execute` onayı eksik veya güvenlik kilidi) |
| **78** | `EX_CONFIG` | Yapılandırma hatası | **`MissingApiKeyError`**, eksik `.env` veya geçersiz `config.yaml` |
| **130** | `128 + SIGINT` | Kullanıcı kesintisi (`Ctrl+C`) | POSIX standardı (`128 + 2`); betiklere işlemin kullanıcı tarafından durdurulduğunu bildirir |

---

### 1.3. Windows ve POSIX'te Sinyal Yönetimi ve Kesintiye Dayanıklı Kurtarma

#### A. Windows vs POSIX Sinyal ve `asyncio` Farkları
- **`asyncio.loop.add_signal_handler()` Kısıtı:** Python resmi belgelerine göre `loop.add_signal_handler()` ve `remove_signal_handler()` **Windows üzerinde desteklenmez** ve çağrıldığında `NotImplementedError` fırlatır.
- **Windows Konsol Olayları:** Windows'ta `Ctrl+C` (`signal.SIGINT`) senkron Python'da `KeyboardInterrupt` üretir; `CTRL_C_EVENT` ve `CTRL_BREAK_EVENT` ise `subprocess.Popen.send_signal()` / `os.kill()` ile aynı konsol grubunu paylaşan alt süreçlere sinyal göndermek için kullanılır (`CREATE_NEW_PROCESS_GROUP` bayrağı gerekir). `SIGTERM` ise Windows'ta çoğunlukla `TerminateProcess()` Win32 API'sine eşlenir ve yakalanabilir bir POSIX sinyali gibi davranmaz.
- **Taşınabilir Tasarım:** POSIX'te `loop.add_signal_handler(SIGINT/SIGTERM)`, Windows'ta ise `signal.signal(signal.SIGINT, ...)` ve en dış katmanda `KeyboardInterrupt` yakalama mekanizması birlikte kullanılmalıdır.
- **CLIG "Crash-Only" ve Çift `Ctrl+C` Deseni:** İlk `SIGINT` alındığında kullanıcıya hemen *"Kesinti alındı, güvenli kapatılıyor..."* mesajı verilmeli, temizlik işlemlerine zaman aşımı (timeout) konmalıdır. Kullanıcı temizlik sırasında **ikinci kez `Ctrl+C`** basarsa beklemeden anında çıkılmalıdır.

#### B. SQLite WAL Modunda Kesintiye Dayanıklı İşlem Yönetimi
- **Otomatik Geri Alma (Atomik Rollback):** SQLite WAL (Write-Ahead Logging) modu doğası gereği çökme-dayanıklıdır. Python'da `with conn:` bağlam yöneticisi içinde bir `KeyboardInterrupt` oluşursa Python otomatik olarak `ROLLBACK` tetikler; yarıda kalmış bir işlem ana veritabanını bozmaz.
- **`busy_timeout` ve Checkpoint:** Eşzamanlı okuma/yazma çakışmalarını önlemek için bağlantıda `PRAGMA busy_timeout = 5000;` ayarlanmalı; kontrollü kapanışta `PRAGMA wal_checkpoint(RESTART);` çağrısı `OperationalError` ve `KeyboardInterrupt` koruması altında yapılmalıdır. Kesinti anında yeni veri yazmaya çalışmak yerine yarım kalan son batch'in temiz geri alınması (ve tamamlanmış batch'lerin önceden commit edilmiş olması) en güvenli stratejidir.

#### C. Rich `Progress` / `Live` Teardown ve İmleç Kurtarma
- Rich'in `Progress` ve `Live` bileşenleri akıcı çizim için terminal imlecini `\x1b[?25l` kaçış dizisiyle gizler. Normal çıkışta imleç geri açılır; ancak `KeyboardInterrupt` bağlam yöneticisini yarıda keserse imleç gizli kalabilir ve terminal bozuk görünebilir.
- **Çözüm:** `try...except KeyboardInterrupt:` bloğu içinde `progress.stop()` / `console.show_cursor(True)` çağrılmalı, ayrıca uygulama başlangıcında **`atexit.register(lambda: sys.stderr.write("\x1b[?25h"))`** (veya `console.show_cursor(True)`) küresel güvenlik ağı olarak kaydedilmelidir.

#### D. Yetim Chrome / CDP Alt Süreçlerinin Önlenmesi (Windows)
- **Playwright `handle_sigint` / `handle_sigterm`:** `launch()` / `launch_persistent_context()` çağrılarında bu bayraklar varsayılan olarak `True` gelir; ancak **Windows'ta `connect_over_cdp()` kullanıldığında** `browser.close()` yalnızca CDP bağlantısını keser, harici başlatılan `chrome.exe` sürecini kapatmaz.
- **Windows Süreç Ağacı Sorunu:** `subprocess.Popen.terminate()` Windows'ta yalnızca kök `chrome.exe` sürecini öldürür; renderer, GPU ve ağ alt süreçleri yetim kalarak `--user-data-dir` profil klasörünü kilitleyebilir (*"Browser is already in use"*).
- **Üretim Düzeyi Çözüm:**
  1. `subprocess.Popen` çağrısına Windows'ta `creationflags=subprocess.CREATE_NEW_PROCESS_GROUP` eklemek ve `finally:` bloğunda `taskkill /F /PID <pid> /T` ile tüm alt ağaç süreçlerini sonlandırmak.
  2. Daha da sağlamı, Win32 **Job Object** (`CreateJobObjectW` + `SetInformationJobObject` ile **`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000`** ve `AssignProcessToJobObject`) kullanmaktır. Bu sayede Python süreci `Ctrl+C`, çökme veya görev yöneticisiyle sonlandırılsa bile Windows çekirdeği Chrome ve tüm alt süreçlerini anında ve istisnasız sonlandırır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanında yapılan inceleme şu somut boşlukları ortaya koymaktadır:

1. **Dağınık `Console()` Örnekleri ve Akım Karışımı:**
   - `main.py` (satır 48), `src/album_auditor.py` (satır 23), `src/auth_and_scraper.py` (satır 37), `src/cluster_planner.py` (satır 103), `src/executor.py` (satır 31), `src/maintenance.py` (satır 21), `src/preview_report.py` (satır 468) ve `src/vision_analyzer.py` (satır 42) her biri kendi `Console()` nesnesini `stdout` varsayılanıyla oluşturmaktadır.
   - `src/maintenance.py` içindeki `run_doctor()` ve `run_estimate()` halihazırda yapılandırılmış `dict[str, Any]` döndürmektedir; ancak öncesinde `console.print(tbl)` ile `stdout`'a Rich tablosu bastıkları için `--json` bayrağı eklense bile `stdout` kirlenecektir. `status` ve `audit-albums` komutlarında da benzer şekilde `--json` desteği bulunmamaktadır.
2. **Tek Tip Çıkış Kodu (`typer.Exit(code=1)`):**
   - `main.py` içinde 20 Typer komutu (`init-login`, `scan`, `sync-albums`, `sync-people`, `audit-albums`, `geo-enrich`, `analyze`, `plan`, `preview`, `ui`, `execute`, `status`, `setup`, `compare-plans`, `backfill-metadata`, `backfill-taxonomy`, `cleanup`, `doctor`, `estimate`, `run`) yer almaktadır.
   - Tüm hata yakalamalarında (`MissingApiKeyError`, `DailyQuotaExhaustedError`, `SafetyViolationError`, plan dosyası bulunamaması vb. — `main.py` satır 286, 375, 378, 381, 427, 491, 616, 627, 655, 658, 770, 784, 798) ayrım gözetmeksizin `raise typer.Exit(code=1)` fırlatılmaktadır.
3. **`.cmd` Sarmalayıcısı ve Tamamlama Eksikliği:**
   - `gphotos.cmd` dosyası `".venv\Scripts\python.exe" "%~dp0main.py" %*` şeklinde basit bir batch yönlendirmesi yapmaktadır. `pyproject.toml` üzerinde `[project.scripts]` giriş noktası tanımlı olmadığından `typer --install-completion` PowerShell/Bash/Zsh için doğrudan `gphotos` komutuna bağlanamamaktadır.
4. **Sinyal Yönetimi ve Chrome/CDP Yetim Süreç Riski:**
   - Kod tabanında yalnızca `src/preview_report.py` (satır 484) içinde `except KeyboardInterrupt:` bulunmaktadır. `scan`, `analyze`, `plan`, `execute` ve `run` gibi uzun süren komutlarda küresel bir `SIGINT` / `atexit` imleç kurtarma mekanizması yoktur.
   - `src/auth_and_scraper.py` (satır 324-373) `--cdp` modunda `subprocess.Popen([chrome_exe, ...])` ile Chrome başlatmakta, ancak:
     - `connect_over_cdp` 25 denemede başarısız olursa `attached_cdp` `False` kaldığı için `finally:` bloğundaki `spawned_proc.terminate()` hiç çalışmamakta ve Chrome yetim kalmaktadır.
     - `spawned_proc` Windows Job Object'e veya `CREATE_NEW_PROCESS_GROUP` + `taskkill /T` korumasına bağlı değildir; bu da beklenmedik kesintilerde profil kilidine yol açabilir.

---

## 3. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 — Kritik Güvenilirlik ve Veri/Süreç Bütünlüğü
1. **Chrome/CDP Yetim Süreç Koruması (`src/auth_and_scraper.py`):**
   - `spawned_proc` `finally:` bloğunda `attached_cdp` koşuluna bakılmaksızın (`if spawned_proc is not None and spawned_proc.poll() is None:`) sonlandırılmalıdır.
   - Windows'ta `ctypes` tabanlı hafif bir `WindowsJobCollector` (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) veya en azından `CREATE_NEW_PROCESS_GROUP` + `taskkill /F /PID <pid> /T` yedek temizliği eklenmelidir.
2. **Küresel İmleç Kurtarma ve Kesinti Yönetimi (`main.py`):**
   - Uygulama girişinde `atexit.register(lambda: sys.stderr.write("\x1b[?25h"))` kaydedilerek Rich `Progress` kesintilerinde imlecin gizli kalması önlenmelidir.
   - `run`, `scan`, `analyze`, `plan`, `execute` komutları üst düzeyde `KeyboardInterrupt` yakalayıp kullanıcıya tek satır net bilgi vermeli, ikinci `Ctrl+C`'de beklemeden çıkmalı ve POSIX `130` çıkış koduyla sonlanmalıdır.

### P1 — Otomasyon, Scripting ve Semantik Çıkış Kodları
3. **Merkezi `Console` Fabrikası ve `--json` Çıktı Modu:**
   - `src/cli_ui.py` (veya `src/console.py`) içinde `err_console = Console(stderr=True)` tanımlanıp tüm modüllerdeki `Console()` çağrıları buraya yönlendirilmelidir.
   - `status`, `estimate`, `audit-albums` ve `doctor` komutlarına `--json` bayrağı eklenmeli; `--json` aktifken insan tabloları bastırılmamalı (veya yalnızca `stderr`'e yönlendirilmeli) ve `sys.stdout` üzerine saf `json.dumps(..., ensure_ascii=False)` yazılmalıdır.
   - `FORCE_COLOR` ve `--no-color` desteği merkezi konsol fabrikasında `NO_COLOR` ile tutarlı biçimde ele alınmalıdır.
4. **Semantik Çıkış Kodları (`src/exit_codes.py` & `main.py`):**
   - `<sysexits.h>` uyumlu sabitler tanımlanmalıdır: `EX_OK = 0`, `EX_USAGE = 64`, `EX_DATAERR = 65`, `EX_NOINPUT = 66`, `EX_UNAVAILABLE = 69`, `EX_TEMPFAIL = 75` (`DailyQuotaExhaustedError`), `EX_NOPERM = 77` (`SafetyViolationError`), `EX_CONFIG = 78` (`MissingApiKeyError`), `EX_SIGINT = 130`, `EX_PARTIAL = 10` (kısmi başarı, ör. `execute` sırasında bazı aksiyonlar başarısız olduğunda).

### P2 — Geliştirici Deneyimi ve Kabuk Ergonomisi
5. **Paket Giriş Noktası ve Kabuk Tamamlama (`pyproject.toml`):**
   - `pyproject.toml` içine `[project.scripts]` (`gphotos = "main:app"`) eklenmeli, `gphotos.cmd` geriye dönük uyumluluk için korunurken dokümantasyonda `gphotos --install-completion` ve Windows PowerShell için `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` adımı belgelenmelidir.

---

## 4. Kaynaklar ve Referanslar

| Kaynak / Başlık | Konu | URL |
| :--- | :--- | :--- |
| **Command Line Interface Guidelines (clig.dev)** | `stdout`/`stderr` ayrımı, `--json`, TTY, `NO_COLOR`, sinyaller, crash-only tasarım, çıkış kodları | https://clig.dev/ |
| **NO_COLOR Standard** | `NO_COLOR` ortam değişkeni resmi spesifikasyonu | https://no-color.org/ |
| **FORCE_COLOR Standard** | `FORCE_COLOR` ortam değişkeni spesifikasyonu | https://force-color.org/ |
| **Rich Documentation — Console API** | `Console(stderr=True)`, `no_color`, `force_terminal`, `show_cursor`, `print_json` | https://rich.readthedocs.io/en/stable/console.html |
| **Rich Documentation — Progress Display** | `Progress` ve `Live` bağlam yöneticisi yaşam döngüsü | https://rich.readthedocs.io/en/stable/progress.html |
| **Typer Documentation — Shell Completion** | `--install-completion`, `--show-completion`, `shellingham` ve PowerShell/Bash/Zsh desteği | https://typer.tiangolo.com/tutorial/options/completion/ |
| **FreeBSD / Linux `sysexits.h` Man Page** | Standart çıkış kodları (`EX_USAGE` 64 – `EX_CONFIG` 78) | https://man7.org/linux/man-pages/man3/sysexits.h.3head.html |
| **Python Documentation — `signal` Module** | `SIGINT`, `SIGTERM`, `CTRL_C_EVENT`, `CTRL_BREAK_EVENT` ve Windows kısıtları | https://docs.python.org/3/library/signal.html |
| **Python Documentation — `asyncio` Platform Support** | Windows'ta `loop.add_signal_handler()` `NotImplementedError` kısıtı | https://docs.python.org/3/library/asyncio-platforms.html |
| **SQLite Documentation — Write-Ahead Logging (WAL)** | WAL çökme güvenliği, atomik rollback ve `PRAGMA wal_checkpoint` | https://sqlite.org/wal.html |
| **Playwright Python Documentation — Browser Launch** | `handle_sigint`, `handle_sigterm` ve `connect_over_cdp` davranışları | https://playwright.dev/python/docs/api/class-browsertype |
| **Microsoft Learn — Job Objects (`SetInformationJobObject`)** | `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` ile süreç ağacı temizliği | https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects |
