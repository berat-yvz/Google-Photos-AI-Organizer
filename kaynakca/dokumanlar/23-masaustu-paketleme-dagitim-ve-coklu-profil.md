# Alan 23: Masaüstü Paketleme, Dağıtım, Arka Plan Servisi ve Çoklu Profil İzolasyonu

Bu doküman, **Google Photos AI Organizer** projesinin geliştirici odaklı bir CLI aracından (`gphotos.cmd` + `.venv`), son kullanıcıların tek tıkla kurup çalıştırabileceği, sistem tepsisinde (System Tray) çalışan, otomatik güncellenebilen ve aynı bilgisayarda birden fazla aile bireyinin Google Fotoğraflar hesabını veri sızıntısı olmadan yönetebilen bir **masaüstü uygulamasına** dönüştürülmesi için teknik mimari kararlarını, araç karşılaştırmalarını ve uygulama yol haritasını özetler.

---

## 1. Tek Tıkla Masaüstü Paketleme ve Dağıtım

Mevcut proje Python 3.11+ tabanlıdır (`pyproject.toml`); `patchright`, `google-genai`, `pydantic`, `pillow`, `imagehash`, `numpy`, `scipy`, `scikit-learn`, `typer`, `rich` ve `pyyaml` bağımlılıklarını kullanır (`requirements.txt`). Kullanıcı arayüzü ise `src/preview_report.py` içinde `ThreadingHTTPServer` ile `127.0.0.1:8765` üzerinden sunulan yerleşik bir web uygulamasıdır.

### 1.1 Paketleme Araçları Karşılaştırması

| Kriter | PyInstaller (`--onedir` / `--onefile`) | Nuitka | BeeWare Briefcase | Tauri v2 + Python Sidecar |
| :--- | :--- | :--- | :--- | :--- |
| **Çalışma Mekanizması** | CPython yorumlayıcısı + `.pyc` bayt kodu paketi | Python → C derlemesi → yerel makine kodu | Gömülü Python runtime + platform şablonları | Rust tabanlı native WebView kabuğu + gömülü Python sidecar |
| **Derleme Süresi** | Çok hızlı (~8–22 sn) | Yavaş (~40–285 sn; PyInstaller'dan ~5–21x yavaş) | Orta (~30–60 sn) | Orta-Yavaş (Rust + PyInstaller birleşik) |
| **Soğuk Başlatma (Cold Start)** | `--onedir`: ~36 ms / `--onefile`: ~150+ ms (geçici dizine açma maliyeti) | ~50–180 ms (yerel ikili, düşük açma maliyeti) | Hızlı (açma maliyeti yok, klasör yapısı) | WebView ~50 ms + sidecar arka planda başlar |
| **İkili Boyut (Taban / Bağımlılıklı)** | ~11–41 MB taban; bilimsel paketlerle ~95 MB+ | ~10–35 MB taban; bağımlılıklarla ~60–78 MB | ~50–90 MB (MSI/DMG içinde) | Tauri kabuğu <10 MB + sidecar (~40–95 MB) |
| **Bilimsel Paket & Pydantic Uyumu** | Çok yüksek (NumPy, SciPy, scikit-learn, Pydantic sorunsuz) | Orta (`--include-package` ve eklenti gerekir; Pydantic v2'de çalışma zamanı kırılmaları görülebilir) | Yüksek (masaüstünde PyPI wheel kullanır) | PyInstaller sidecar kullanıldığı için çok yüksek |
| **Çıktı Formatları** | `.exe` / `.app` (kurulum için Inno Setup / WiX gerekir) | `.exe` / `.app` | Doğrudan `.msi` (Windows), `.dmg` (macOS), AppImage/Flatpak (Linux) | Doğrudan `.msi` / NSIS `.exe`, `.dmg`, `.deb` / AppImage |
| **Otomatik Güncelleme & Tray** | Harici (`pystray` + `tufup`) | Harici (`pystray` + `tufup`) | Sınırlı | Yerleşik (`TrayIconBuilder` + `tauri-plugin-updater`) |
| **IP Koruması** | Zayıf (`.pyc` tersine mühendislik yapılabilir) | Güçlü (C makine kodu) | Zayıf | Sidecar PyInstaller ise zayıf, Nuitka ise güçlü |

**Değerlendirme:**
* **PyInstaller (`--onedir` veya Tauri Sidecar içinde `--onefile`):** Projemizde `numpy`, `scipy`, `scikit-learn`, `pillow` ve `pydantic` yoğun kullanıldığı için en düşük sürtünmeli ve en kararlı seçenektir. Ancak **antivirüs yanlış pozitiflerini (false positive)** ve **başlatma gecikmesini** önlemek için bağımsız dağıtımda `--onedir` tercih edilmeli, UPX sıkıştırmasından kaçınılmalıdır (UPX, Windows Defender tetiklenmesini artırır ve macOS noter onayını bozabilir).
* **Tauri v2 Sidecar Mimarisi:** `src/preview_report.py` halihazırda `http://127.0.0.1:8765` üzerinde tam kapsamlı bir HTML/CSS/JS arayüzü sunduğu için, Tauri v2'nin `bundle.externalBin` özelliği ile PyInstaller çıktısı bir **sidecar** olarak paketlenebilir. Tauri sidecar ikililerini hedef üçlü (target triple) adlandırmasıyla bekler:
  * Windows x64: `src-tauri/binaries/gphotos-server-x86_64-pc-windows-msvc.exe`
  * macOS Apple Silicon: `src-tauri/binaries/gphotos-server-aarch64-apple-darwin`
  * macOS Intel: `src-tauri/binaries/gphotos-server-x86_64-apple-darwin`
  * Linux x64: `src-tauri/binaries/gphotos-server-x86_64-unknown-linux-gnu`
  * **Kritik Kısıt:** Tauri sidecar mekanizması tekil çalıştırılabilir dosya (`pyinstaller --onefile`) gerektirir; `--onedir` klasör yapısını doğrudan sidecar olarak çözemez. Boyutu küçültmek için `--exclude-module tkinter --exclude-module unittest --exclude-module test` bayrakları kullanılmalıdır.

---

### 1.2 Patchright / Playwright ve Chrome Paketleme Tuzakları

Projemiz Google Fotoğraflar oturumu ve RPC katmanı için `patchright>=1.64.0` kullanmaktadır (`src/config.py` içinde `BrowserConfig.channel = "chrome"`). Paketleme sırasında en büyük tuzak tarayıcı ikilisidir:

1. **Tam Chromium Gömme Tuzağı (Boyut Patlaması):**
   * `PLAYWRIGHT_BROWSERS_PATH=0` ayarlanıp `patchright install chromium` çalıştırıldığında, Chromium ikilisi doğrudan paket dizinine (`.local-browsers`) indirilir ve PyInstaller bunu pakete dahil eder.
   * Bu durumda yalnızca Playwright/Patchright sürücüsü (~30–40 MB) değil, tam Chromium motoru da gömülür ve paket boyutu **137 MB – 300+ MB** bandına fırlar.
   * Ayrıca PyInstaller `--onefile` modunda her açılışta 300 MB'lık paketin geçici dizine (`_MEIPASS`) açılması 3–10 saniyelik donmalara ve `/tmp` dizini `noexec` olan Linux sistemlerinde çalışmama hatasına yol açar.
2. **Önerilen Strateji (`channel="chrome"` + Yalnızca Sürücü Paketleme):**
   * Patchright belgelerinin de önerdiği üzere, TLS parmak izi (JA4) uyumluluğu ve düşük paket boyutu için sistemde kurulu gerçek **Google Chrome** (`channel="chrome"`) kullanılmalıdır.
   * Paketleme sırasında `patchright install chromium` **çalıştırılmaz**; yalnızca `patchright` Python paketi ve Node tabanlı sürücü katmanı (~30–40 MB) paketlenir.
   * Uygulama ilk açılışta sistemde Chrome/Edge bulunup bulunmadığını kontrol eder (`shutil.which` / Windows Registry); yoksa kullanıcıyı tek tıkla Chrome kurulumuna yönlendirir veya isteğe bağlı olarak kullanıcı veri dizinine (`%LOCALAPPDATA%`) bir kez `patchright install chromium` indirir.

---

### 1.3 Dağıtım Kanalları ve Kod İmzalama (SmartScreen / Gatekeeper)

| Kanal / Mekanizma | Hedef Kitle | Avantajlar | Dikkat Edilmesi Gerekenler |
| :--- | :--- | :--- | :--- |
| **uv / pipx (`uv tool install`)** | Teknik kullanıcılar, geliştiriciler | Python sürümünü `uv` otomatik yönetir; izole sanal ortam; tek komutla güncelleme (`uv tool upgrade`). | Son kullanıcı terminale aşina olmalıdır. |
| **WinGet (`winget install`)** | Windows masaüstü kullanıcıları | Windows 10/11 ile yerleşik gelir; `winget-pkgs` deposuna YAML manifestosu ile eklenir; SHA256 doğrulamalıdır. | Kurulum paketi (`.msi` veya `.exe`) bir GitHub Release URL'sinde barındırılmalıdır. |
| **Homebrew Cask (`brew install --cask`)** | macOS kullanıcıları | `.dmg` / `.app` paketlerini `/Applications` altına tek komutla kurar ve günceller. | İmzasız `.app` paketleri Gatekeeper engeline takılır. |
| **Windows Kod İmzalama (SmartScreen)** | Tüm Windows son kullanıcıları | Standart Kod İmzalama Sertifikası (~200 USD/yıl) veya EV Sertifika (~400 USD/yıl) ile `signtool /fd SHA256` imzası SmartScreen "Windows bilgisayarınızı korudu" uyarısını kaldırır. | EV sertifikalar SmartScreen itibarını anında kazanır; standart sertifikalarda belirli indirme hacmi gerekir. |
| **macOS Noter Onayı (Gatekeeper)** | Tüm macOS son kullanıcıları | Apple Developer Program (99 USD/yıl) + `codesign` + `notarytool` ile `.app` ve içindeki tüm sidecar/dylib dosyaları imzalanır. | Ad-hoc imzalama (`--adhoc-sign`) Gatekeeper'ın "geliştirici doğrulanamıyor" uyarısını engellemez; sidecar ikilileri ayrıca imzalanmalıdır. |

---

## 2. Sistem Tepsisi (System Tray) Arka Plan Servisi ve Otomatik Güncelleme

### 2.1 Sistem Tepsisi Mimarisi: `pystray` vs `Tauri TrayIconBuilder`

Mevcut `serve_plan_preview()` fonksiyonu (`src/preview_report.py:456`), `ThreadingHTTPServer(("127.0.0.1", 8765), ...)` sunucusunu ön planda bloke edici (`server.serve_forever()`) olarak çalıştırır. Masaüstü deneyiminde kullanıcının açık bir terminal penceresi görmemesi için iki ana mimari vardır:

1. **Saf Python Yaklaşımı (`pystray` + `Pillow`):**
   * `ThreadingHTTPServer` arka planda bir `daemon=True` iş parçacığında (thread) başlatılır.
   * Ana iş parçacığı `pystray.Icon` olay döngüsünü çalıştırır (macOS AppKit/NSStatusBar, ana iş parçacığı gerektirir).
   * Tepsi menüsü öğeleri:
     * **Arayüzü Aç (`http://127.0.0.1:8765`)**: `webbrowser.open(...)` ile varsayılan tarayıcıyı açar.
     * **Aktif Profil**: Alt menüden aile bireyi profili seçimi.
     * **Arka Plan İşi Durumu / İptal**: `BackgroundJobManager` durumunu gösterir.
     * **Çıkış**: `server.shutdown()` ve `icon.stop()` çağrısı ile temiz kapanış sağlar.
   * **Avantajı:** Ekstra Rust/Node derleme zinciri gerektirmez; PyInstaller `--onedir` ile 100% Python kalır.

2. **Tauri v2 Yaklaşımı (`tauri::tray::TrayIconBuilder` + `sidecar`):**
   * Rust çekirdeği uygulama açılışında Python sidecar'ı (ör. `--serve --port 0` ile boş port veya `8765`) başlatır ve `/api/health` uç noktasını yoklar.
   * Pencere kapatıldığında uygulama kapanmak yerine sistem tepsisine küçülür; tepsi menüsünden yerel WebView penceresi veya harici tarayıcı açılır.
   * **Kritik Detay:** Tauri kapatılırken sidecar alt sürecine `SIGTERM` / `kill()` gönderilmezse Python süreci zombi olarak arkada `8765` portunu tutmaya devam eder.

---

### 2.2 Otomatik Güncelleme Mekanizmaları

Masaüstü dağıtımında **PyUpdater** projesi 2021 yılında arşivlenmiştir ve artık bakımı yapılmamaktadır; yeni projelerde kesinlikle kullanılmamalıdır. Güncel alternatifler şunlardır:

| Mekanizma | Güvenlik / İmzalama | Paketleme Uyumu | Çalışma Şekli ve Kısıtlar |
| :--- | :--- | :--- | :--- |
| **`tufup` (The Update Framework)** | `python-tuf` tabanlı kriptografik imza (`root.json` uygulama içine gömülür). | PyInstaller `--onedir` (veya Nuitka klasör çıktısı). | İkili delta yamaları (binary diff) veya tam arşiv indirir; Windows'ta `robocopy` betiği ile uygulama kapandıktan sonra dosyaları değiştirir. **Kısıt:** `--onefile` ikilileri kendini yamalayamaz; yeni kurucuyu indirip çalıştırıp çıkması gerekir. |
| **Tauri v2 Updater (`tauri-plugin-updater`)** | Ed25519 anahtar çifti (`TAURI_SIGNING_PRIVATE_KEY` CI'da, `pubkey` `tauri.conf.json` içinde). | Tauri v2 + Sidecar. | GitHub Releases üzerinde `tauri-action` ile otomatik üretilen `latest.json` dosyasını (`releases/latest/download/latest.json` 302 yönlendirmesi) kontrol eder. İmza uyuşmazlığında işlemi anında iptal eder. Windows'ta `installMode: "passive"` destekler. |
| **Velopack** | SHA256 + paket doğrulama. | Herhangi bir masaüstü klasörü (Python dahil). | `Setup.exe`, delta paketler ve statik feed üretir; kurulum + güncellemeyi tek araçta birleştirir. |
| **Hafif GitHub Releases API Kontrolü** | HTTPS + TLS (GitHub hesabı güven modeli). | Tüm yöntemler (CLI, `pystray`, `uv`). | `GET https://api.github.com/repos/<owner>/<repo>/releases/latest` (veya `/releases/latest` yönlendirmesi) 24 saatte bir önbellekli kontrol edilir; yeni sürüm varsa Web UI'da bildirim bandı ve indirme bağlantısı gösterilir. |

---

## 3. Çoklu Hesap ve Aile Bireyi Profil İzolasyonu

Mevcut kod tabanında (`src/config.py`) tüm yollar tekil ve görecelidir:
* `BrowserConfig.profile_dir = "data/.browser_profile"`
* `PathsConfig.db_path = "data/organizer.db"`
* `PathsConfig.plan_path = "data/plan.json"`
* `PathsConfig.plan_preview_path = "data/plan_preview.html"`
* `PathsConfig.thumbnails_dir = "data/.cache/thumbnails"`

Aynı bilgisayarda birden fazla aile bireyinin (ör. `anne`, `baba`, `kisisel`) Google Fotoğraflar kütüphanesini düzenlemek için **Satır Düzeyinde İzolasyon (Shared DB + `profile_id`)** yerine **Profil Başına Dizin ve Veritabanı İzolasyonu (Database-per-Tenant)** mimarisi seçilmelidir.

### 3.1 Neden Profil Başına SQLite Dosyası?

| Kriter | Paylaşılan SQLite (`profile_id` sütunu) | Profil Başına İzole Dizin (`profiles/<ad>/`) |
| :--- | :--- | :--- |
| **Çapraz Hesap Veri Sızıntısı** | Riskli: Her SQL sorgusunda `WHERE profile_id = ?` unutulması `dedup_key`, `media_key` veya yüz kümesi (`person_clusters`) sızıntısına yol açabilir. | **Yapısal olarak imkansız:** Farklı profillerin veritabanları fiziksel olarak ayrı `.db` dosyalarındadır. |
| **Tarayıcı Oturum İzolasyonu** | Aynı `.browser_profile` kullanılırsa Google hesapları çakışır. | Her profilin kendi `.browser_profile` dizini vardır; Patchright `launch_persistent_context` ile her aile bireyi kendi Google oturumunu kalıcı tutar. |
| **SQLite WAL Kilitlenmesi** | İki profil aynı anda taranırsa yazma kilidi (`SQLITE_BUSY`) rekabeti doğar. | Her profilin kendi `organizer.db` + `-wal` + `-shm` dosyası olduğu için sıfır kilit rekabeti. |
| **Yedekleme ve Silme** | Tek bir kullanıcının verisini silmek karmaşık `DELETE` kaskadları gerektirir. | Profil klasörünü silmek (`rm -rf`) veya kopyalamak tam ve temiz yedekleme/silme sağlar. |
| **Önbellek & Plan Çakışması** | `plan.json` ve küçük resim önbelleği üzerine yazma riski taşır. | `plan.json`, `plan_preview.html` ve `.cache/` tamamen profile özeldir. |

### 3.2 Masaüstü Paketlemede Veri Dizini Tuzağı (Kritik)

PyInstaller veya Tauri ile paketlenmiş bir uygulamada `Path.cwd()` veya göreli `"data/..."` yolları **asla** kullanılmamalıdır:
* Kullanıcı `.exe` dosyasını Masaüstüne taşırsa veya Başlat menüsünden farklı bir çalışma diziniyle başlatırsa, göreli `data/organizer.db` yolu yeni bir boş veritabanı oluşturur ve kullanıcı verisini kaybettiğini sanır.
* Ayrıca `--onefile` modunda geçici `_MEIPASS` dizini her kapanışta silinir.
* **Çözüm:** `platformdirs` kütüphanesi ile geliştirme ortamında proje içi `data/profiles/<profil>/`, paketlenmiş (`getattr(sys, "frozen", False)`) ortamda ise işletim sisteminin standart kullanıcı veri dizini kullanılmalıdır:
  * **Windows:** `%LOCALAPPDATA%\gphotos-organizer\profiles\<profil_adi>\`
  * **macOS:** `~/Library/Application Support/gphotos-organizer/profiles/<profil_adi>/`
  * **Linux:** `~/.local/share/gphotos-organizer/profiles/<profil_adi>/`

### 3.3 Hedef Dizin Yapısı ve Kod Tabanı Eşlemesi

```text
<app_data_dir>/
├── profiles.json                      # Kayıtlı profiller, aktif profil adı, görüntüleme etiketi
└── profiles/
    ├── kisisel/
    │   ├── config.yaml                # Profile özel ayarlar (dil, ev konumu, albüm kuralları)
    │   ├── organizer.db               # Profile özel SQLite WAL veritabanı
    │   ├── .browser_profile/          # Patchright kalıcı Chrome kullanıcı verisi
    │   ├── .cache/
    │   │   ├── thumbnails/
    │   │   ├── album_samples/
    │   │   └── contact_sheets/
    │   ├── plan.json
    │   ├── plan_preview.html
    │   └── logs/
    └── aile_uyesi_2/
        └── ... (tamamen izole)
```

**Kod Tabanına Entegrasyon Noktaları:**
1. **`src/config.py`:** `AppConfig` yükleyicisine `profile: str = "default"` parametresi eklenir. `resolve_path` ve `load_config(profile=...)`, verilen profil dizinini kök (`base_dir`) olarak alır; eski tek-profilli `data/` dizini tespit edilirse ilk çalıştırmada `profiles/default/` altına otomatik taşınır (geriye dönük uyumluluk).
2. **`main.py`:** Typer ana uygulamasında `@app.callback()` üzerinden global `--profile` / `-p` bayrağı ve `GPHOTOS_PROFILE` ortam değişkeni tanımlanır. Ayrıca `gphotos profile list | create | delete | switch` alt komutları eklenir.
3. **`src/preview_report.py`:** Web UI üst çubuğuna profil seçici eklenir; `GET /api/profiles` mevcut profilleri döndürür, `POST /api/profiles/switch` aktif profili değiştirip `Database` ve `PlanDocument` bağlamını yeniden yükler.
4. **Güvenlik Sınırı:** SQLite `ATTACH DATABASE` komutu uygulama kodunda kesinlikle kullanılmaz; `BackgroundJobManager` aynı anda yalnızca tek bir aktif profil üzerinde iş çalıştırır veya profil başına ayrı kilit tutar.

---

## 4. Önceliklendirilmiş Uygulama Yol Haritası (P0 / P1 / P2)

### P0 — Temel İzolasyon ve Veri Güvenliği (Hemen Uygulanabilir)
1. **Profil Dizin Soyutlaması:** `src/config.py` içinde `platformdirs` desteği ve `profiles/<profile_name>/` kök çözümlemesi eklenmeli; `getattr(sys, "frozen", False)` durumunda göreli `data/` kullanımı yasaklanmalıdır.
2. **CLI `--profile` Bayrağı:** `main.py` içine global `--profile` seçeneği ve `profile` yönetim komutları eklenerek `organizer.db`, `.browser_profile` ve `plan.json` tam izole edilmelidir.
3. **Eski Veri Göçü:** Mevcut `data/organizer.db` ve `data/.browser_profile` dosyalarını bozmadan `default` profiline taşıyan veya `default` olarak okuyan güvenli geçiş katmanı yazılmalıdır.

### P1 — Tek Tıkla Masaüstü Deneyimi (Kısa Vade)
1. **Sistem Tepsisi + Arka Plan Sunucusu:** `pystray` + `Pillow` ile `preview_report.py` sunucusunu arka planda çalıştıran, tarayıcıda `http://127.0.0.1:8765` açan ve profil değiştiren `gphotos tray` komutu eklenmelidir.
2. **PyInstaller `--onedir` + `channel="chrome"` Paketi:** Chromium gömmeden (~40–60 MB hedefiyle) Windows ve macOS için tekrarlanabilir `.spec` dosyası ve GitHub Actions derleme hattı kurulmalıdır.
3. **Web UI Profil Seçici & Güncelleme Bildirimi:** `preview_report.py` arayüzüne profil değiştirme menüsü ve GitHub `/releases/latest` üzerinden salt-okunur sürüm kontrol bandı eklenmelidir.

### P2 — Profesyonel Dağıtım ve Otomatik Güncelleme (Orta/Uzun Vade)
1. **Tauri v2 Sidecar Kabuğu:** Harici tarayıcı sekmesi yerine yerel WebView2/WKWebView penceresi, yerleşik Rust sistem tepsisi ve `tauri-plugin-updater` (`latest.json` + Ed25519 imza doğrulaması) entegrasyonu yapılmalıdır.
2. **Kod İmzalama ve Paket Yöneticileri:** Windows EV/Standart kod imzalama (`signtool`), macOS Apple Developer noter onayı (`notarytool`), ardından **WinGet** ve **Homebrew Cask** manifestolarının yayınlanması sağlanmalıdır.

---

## Kaynaklar ve Referanslar

| Başlık | Kapsam | URL |
| :--- | :--- | :--- |
| Playwright Python — PyInstaller & Bundling | `PLAYWRIGHT_BROWSERS_PATH=0` ve PyInstaller paketleme rehberi | https://playwright.dev/python/docs/library |
| Playwright Python — BrowserType & `launch_persistent_context` | `channel="chrome"` ve kalıcı kullanıcı profili kısıtları | https://playwright.dev/python/docs/api/class-browsertype |
| Patchright vs Playwright 2026 (Scrapewise) | Patchright sürücü yamaları ve gerçek Chrome (`channel="chrome"`) gereksinimi | https://sb.scrapewise.ai/blogs/patchright-vs-playwright-2026 |
| PyInstaller vs Nuitka vs cx_Freeze (Pi Stack) | `--onedir` vs `--onefile` başlatma hızı ve boyut kıyaslamaları | https://www.pistack.xyz/posts/2026-09-10-python-executable-packaging-pyinstaller-nuitka-cxfreeze-comparison |
| PyInstaller vs Nuitka (Thought Parameters) | Derleme mekanizması, soğuk başlatma ve bilimsel paket uyumluluğu | https://blog.thoughtparameters.com/post/nuitka_vs_pyinstaller_python_packaging |
| Keycast ADR-001: Desktop App Packaging | PyInstaller vs Nuitka gerçek dünya derleme süresi ve Pydantic kırılma analizi | https://github.com/hasansezertasan/keycast/blob/main/docs/adr/001-desktop-app-packaging.md |
| BeeWare Briefcase Reference (pydevtools) | Briefcase MSI/DMG çıktıları, avantajlar ve kısıtlar | https://pydevtools.com/handbook/reference/briefcase |
| Briefcase Windows Platform Docs | Windows MSI sürüm kısıtları, `--adhoc-sign` ve Embeddable Python notları | https://briefcase.beeware.org/en/v0.3.24/reference/platforms/windows |
| Tauri Sidecar Best Practices | Target-triple adlandırma, `externalBin`, `--onefile` ve macOS imzalama | https://techxcelerate.ntxm.org/docs/tauri/configuration/external-binaries/best-practices |
| Tauri v2 Python Server Sidecar Example | Tauri v2 + PyInstaller Python sunucu sidecar mimarisi ve GitHub Actions | https://github.com/dieharders/example-tauri-v2-python-server-sidecar |
| Tauri v2 Updater Plugin Docs | `latest.json` şeması, Ed25519 imzalama ve `installMode` | https://github.com/tauri-apps/tauri-docs/blob/v2/src/content/docs/plugin/updater.mdx |
| Python Auto-Update Guide (LicenseSeat) | PyUpdater arşivi, `tufup` ve Velopack karşılaştırması | https://licenseseat.com/python-auto-update |
| tufup GitHub Repository | The Update Framework (TUF) tabanlı imzalı Python güncelleme aracı | https://github.com/dennisvang/tufup |
| Multi-Tenant Data Isolation in SQLite (DEV) | Profil başına ayrı SQLite dosyası vs satır düzeyinde izolasyon | https://dev.to/helperx/multi-tenant-data-isolation-in-sqlite-per-user-database-files-vs-row-level-5glm |
| Give Each User Their Own SQLite Database (Turso) | Kullanıcı başına SQLite izolasyonu ve `ATTACH` değerlendirmesi | https://turso.tech/blog/give-each-of-your-users-their-own-sqlite-database-b74445f4 |
| Code Signing for Python Executables (CodeGym) | Windows SmartScreen (`signtool`) ve macOS Gatekeeper maliyet/süreçleri | https://codegym.cc/groups/posts/python-script-to-exe |
| How to Install uv (pydevtools) | `uv`, `WinGet`, `Homebrew` ve `pipx` dağıtım kanalları | https://pydevtools.com/handbook/how-to/how-to-install-uv |
