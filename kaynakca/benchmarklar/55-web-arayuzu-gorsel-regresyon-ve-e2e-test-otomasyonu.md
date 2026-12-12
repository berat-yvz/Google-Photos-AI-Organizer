# 55. Web Arayüzü Görsel Regresyon, Erişilebilirlik ve E2E Test Otomasyonu

Bu doküman, yerel (`127.0.0.1`) kontrol merkezi arayüzünün (`src/templates/preview.html`, `src/templates/preview.css`, `src/templates/preview.js`) uçtan uca (E2E) tarayıcı testleri, WCAG 2.2 AA erişilebilirlik denetimleri ve görsel regresyon (snapshot) testleriyle GitHub Actions CI ortamında tamamen çevrimdışı (offline) ve deterministik biçimde doğrulanmasına yönelik literatür bulgularını, teknik mimariyi ve kod tabanımıza özgü eylem planını içerir.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Yerel Kontrol Merkezleri İçin Otomatik Tarayıcı E2E Testleri (`playwright` / `patchright` + `pytest`)

Yerel HTTP sunucuları üzerinden sunulan tek sayfa / kontrol merkezi arayüzlerinin test edilmesinde `pytest` + `playwright` (veya sıfır-değişiklik uyumlu `patchright.sync_api`) ikilisi endüstri standardı kabul edilir. Python tarafında `pytest-playwright` eklentisi `browser`, `context` ve `page` fixture'larını sağlarken, sunucu yaşam döngüsünün `port=0` (OS tarafından atanan geçici boş port) ile izole edilmesi paralel test koşumlarında port çakışmalarını önler.

- **Ağ İzolasyonu ve Çevrimdışı (Offline) Doğrulama:** CI ortamında harici CDN, Google Fonts veya Google Photos URL'lerine kazara ağ isteği gitmesini engellemek ve ağ kesintisi/hata senaryolarını deterministik simüle etmek için `page.route()` kullanılır. `127.0.0.1` dışındaki tüm istekler `route.abort()` ile kesilebilir; belirli API uçları (`/api/save-plan`, `/api/jobs`) için ise `route.fulfill()` ile hata veya gecikme senaryoları üretilebilir.
- **`Shift+Click` Aralık Seçimi ve Çoklu Etkileşim:** Playwright'ın `locator.click(modifiers=["Shift"])` parametresi, tarayıcıda gerçek `MouseEvent.shiftKey = true` olayını tetikler. Web-first otomatik yeniden denemeli doğrulamalar (`expect(locator).to_be_checked()`, `expect(locator).to_have_text()`) sabit `time.sleep()` çağrılarına kıyasla kırılganlığı (flakiness) ortadan kaldırır.
- **Asenkron Polling ve İptal Akışları:** Arka plan iş kuyrukları (`setInterval` tabanlı polling) test edilirken `expect(locator).to_contain_text(..., timeout=5000)` veya `page.expect_response("**/api/jobs")` kalıpları kullanılarak istemcinin sunucu durum değişikliklerini gerçekten yakaladığı doğrulanır.
- **Patchright vs. Playwright:** `patchright.sync_api`, `playwright.sync_api` ile birebir uyumlu API sunar (`Page`, `expect`, `sync_playwright`). Ancak `pytest-playwright` eklentisi varsayılan olarak stok Playwright'ı kullandığından, `conftest.py` içinde `patchright.sync_api.sync_playwright` ile özel `browser`/`page` fixture'ı tanımlamak veya `pytest` oturumunda `patchright` Chromium ikilisini bağlamak gerekir.

---

### 1.2. CI Ortamında Otomatik Erişilebilirlik Testleri (`axe-core` / `axe-playwright-python`)

`axe-core` motorunun Python Playwright köprüsü olan `axe-playwright-python`, DOM üzerinde canlı hesaplanan CSS stillerini ve ARIA ağacını tarayarak WCAG 2.0, 2.1 ve 2.2 (Seviye A ve AA) ihlallerini otomatik yakalar.

- **WCAG 2.2 AA Etiket Hedeflemesi:** `axe.run(page, options={"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]}})` yapılandırması ile hem klasik kurallar hem de WCAG 2.2 ile gelen *Target Size (Minimum)* (`2.5.8`) ve odak görünürlüğü/engellenmemesi (`2.4.11`) kontrolleri devreye alınır.
- **Kontrast Oranı (`color-contrast`):** `axe-core`, hesaplanmış ön plan/arka plan parlaklık (luminance) oranını ölçer; normal metinler için en az **4.5:1**, büyük metin ve UI bileşenleri için en az **3:1** kontrast şartı arar.
- **Açık ve Koyu Tema (`light` / `dark`) Matrisi:** İki farklı mekanizma test edilmelidir:
  1. Tarayıcı medya tercihi emülasyonu: `page.emulate_media(color_scheme="dark")` ve `color_scheme="light"`.
  2. Uygulama içi tema anahtarı (`#theme-toggle` / `data-theme` veya CSS sınıfı değişimi) sonrası `axe.run()` tekrarı.
- **ARIA Live Bölgeleri ve Klavye Gezintisi:**
  - `aria-live="polite"` veya `assertive` taşıyan dinamik bildirim alanlarının (toast mesajları, çoklu seçim çubuğu) geçerli ARIA özniteliklerine sahip olduğu ve iç içe çakışan roller barındırmadığı `axe-core` ile denetlenir.
  - Klavye odağı (`Tab` sırası, pozitif `tabindex > 0` anti-deseni, modal açıldığında odak tuzağı / `Escape` ile kapanış) `page.keyboard.press("Tab")` ve `expect(locator).to_be_focused()` ile doğrulanır.
- **CI Kapısı (Gate) Stratejisi:** Mevcut kod tabanına kademeli geçişte önce `impact in ("critical", "serious")` ihlalleri için sıfır tolerans (hard fail) uygulanıp `moderate`/`minor` bulgular raporlanabilir; ardından tüm seviyeler zorunlu kılınabilir.

---

### 1.3. Görsel Snapshot Regresyon Testleri (`pixelmatch`, Pillow/SSIM, `to_have_screenshot`)

Görsel regresyon testleri, CSS kırılmalarını, taşmaları, z-index çakışmalarını ve tema bozulmalarını işlevsel E2E testlerinin kaçırabileceği düzeyde yakalar.

| Yöntem / Kütüphane | Yaklaşım | Avantajlar | Dezavantajlar | Kullanım Senaryosu |
| :--- | :--- | :--- | :--- | :--- |
| **Playwright `expect(page).to_have_screenshot()`** | Yerleşik `pixelmatch` motoru + web-first yeniden deneme | Sıfır ek kurulum; animasyon/font kararlılığı; `mask` ve `max_diff_pixels` desteği | Altın (golden) görseller OS'e duyarlıdır (`-linux.png` vs `-win32.png`) | Ana sayfa, modal ve tema bileşeni regresyonları |
| **`pixelmatch-py` + `Pillow`** | Algısal piksel farkı + Anti-Aliasing (AA) filtresi | `includeAA=True` ile alt-piksel font yumuşatma gürültüsünü yok sayar; diff PNG üretir | Boyutların birebir aynı olmasını gerektirir | Özel kırpılmış bileşenler veya dışa aktarılan görseller |
| **`scikit-image` (`structural_similarity` / SSIM)** | Parlaklık, kontrast ve yapısal desen benzerliği (`[-1, 1]`) | Küçük kaymalara/anti-aliasing'e toleranslı; yapısal bozulmayı yakalar | Saf renk değişimlerinde parlaklık benzerse kaçırabilir; ek bağımlılık | Yüksek çözünürlüklü tam sayfa düzen (layout) kontrolleri |
| **`Pillow` (`ImageChops.difference`)** | Ham piksel çıkarma | Ek bağımlılık gerektirmez | Alt-piksel/font farklarında çok yüksek yanlış pozitif (false positive) üretir | Yalnızca hata ayıklama (debug); CI için önerilmez |

- **Dinamik Alanların Maskelenmesi (`mask`):** Zaman damgaları, rastgele `run_id` / `job_id` değerleri, yanıp sönen canlı durum noktaları (`live-dot`) her test koşusunda piksel farkı üretir. `expect(page).to_have_screenshot(..., mask=[page.locator("#meta-run-id"), page.locator(".live-dot")])` veya `animations="disabled"` seçeneği ile bu alanlar pembe/düz blokla kapatılarak determinizm sağlanır.
- **GitHub Actions CI'da Platform Parity:** Windows/macOS üzerinde üretilen ekran görüntüleri, Linux font motoru (FreeType/Fontconfig) ve alt-piksel yumuşatma farklılıkları nedeniyle `ubuntu-latest` CI runner'ında başarısız olur. Bu nedenle referans (baseline) görsellerin **aynı Linux runner veya resmi Playwright Docker imajı** (`mcr.microsoft.com/playwright/python`) içinde üretilmesi zorunludur. Hata durumunda üretilen diff görselleri `actions/upload-artifact@v4` ile CI çıktısına eklenmelidir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut mimarimiz, harici sunucu veya gerçek Google Photos bağlantısı gerektirmeden tarayıcı E2E, erişilebilirlik ve görsel regresyon testlerini doğrudan çalıştırmaya son derece elverişlidir:

1. **Test Edilebilir Yerel Sunucu (`src/preview_report.py`):**
   - `create_preview_http_server(config, port=0, config_path=...)` fonksiyonu `ThreadingHTTPServer(("127.0.0.1", int(port)), PreviewRequestHandler)` döndürür. `tests/test_job_runner.py` içinde zaten `urllib.request` ile bu kalıp kullanılmaktadır; aynı `port=0` + `threading.Thread(..., daemon=True)` fixture'ı Playwright/Patchright tarayıcı testlerine doğrudan temel oluşturur.
   - Sunucu `/api/status` (GET), `/api/jobs` (GET), `/api/jobs/run` (POST), `/api/jobs/cancel` (POST) ve `/api/save-plan` (POST) uçlarını barındırır. Ayrıca `/` isteğinde `serve_mode=True` ile `preview.html`, `preview.css` ve `preview.js` dosyalarını satır içi (inline) gömerek tek HTML yanıtı olarak sunar.
2. **Kritik Etkileşim Yüzeyleri (`src/templates/preview.html`, `src/templates/preview.js`):**
   - **Aralık Seçimi (`Shift+Click`):** `preview.js` içinde `selCb.onclick` (`e.shiftKey && lastSelectedIdx !== null`) mantığı `renderedCardOrder` üzerinden çoklu kart seçimi yapar ve `#multi-select-bar` (`aria-live="polite"`) bileşenini günceller.
   - **Albüm Atama ve Geri Alma (Undo):** `assignItemToAlbum()`, `pushUndoSnapshot()` (40 adımlık yığın), `#undo-btn` (`Ctrl+Z`) ve `undoLastAction()` fonksiyonları mevcuttur.
   - **Plan Kaydetme (`/api/save-plan`):** `#save-server-btn` tıklandığında `/api/save-plan` ucuna POST isteği atılır; `plan.json` ve SQLite güncellemesi yapılır.
   - **İşlemler Sekmesi Polling:** `#jobs-btn` tıklandığında İşlemler görünümü açılır ve `window.setInterval(refreshJobs, 1500)` ile `/api/jobs` her 1.5 saniyede bir sorgulanır. `tests/test_job_runner.py` içindeki `subprocess.Popen` monkeypatch deseni, tarayıcı testlerinde de gerçek CLI komutu çalıştırmadan sahte bir alt süreçle job polling ve iptal (`cancel`) akışını test etmek için birebir kullanılabilir.
3. **Tema ve Erişilebilirlik Yüzeyleri (`src/templates/preview.css`, `src/templates/preview.html`):**
   - `preview.css` açık tema (`--bg: #f6f7f9`, `--text: #111827`, `--text-secondary: #4b5563`) ve koyu tema (`--bg: #0f1115`, `--text: #f3f4f6`, `--text-secondary: #cbd5e1`) değişkenlerini tanımlar; `#theme-toggle` düğmesi ile tema değiştirilir.
   - `preview.html` içinde `#multi-select-bar` ve `#toast-container` için `aria-live="polite"`, `#lightbox` için `role="dialog" aria-modal="true"`, `#main-tabs` ve `#filter-buttons` için `role="tablist"` / `role="tab"` tanımlıdır. Ancak görsel regresyon testlerinde `#meta-run-id`, `#jobs-live-dot` ve dinamik zaman damgaları maskelenmelidir.
4. **Bağımlılık ve CI Durumu (`requirements.txt`, `.github/workflows/ci.yml`):**
   - `requirements.txt` halihazırda `patchright>=1.64.0`, `pillow>=10.4.0` ve `pytest>=8.3.0` içermektedir.
   - `.github/workflows/ci.yml` şu an `ubuntu-latest` üzerinde Python `3.11` ve `3.13` matrisinde `ruff check` ve `pytest -v` çalıştırmaktadır; henüz tarayıcı ikilisi (`playwright/patchright install chromium`) veya `axe-playwright-python` kurulumu yoktur.

---

## 3. P0 / P1 / P2 Önerileri

### P0 — Çekirdek Çevrimdışı E2E Kontrol Merkezi Testleri (Hemen Uygulanmalı)
- **`tests/test_preview_e2e.py` Oluşturulması:** `create_preview_http_server(cfg, port=0)` ile çalışan bir `pytest` fixture'ı (`live_preview_server`) kurulmalıdır. `page.route()` ile `http://127.0.0.1:*` dışındaki tüm istekler `route.abort()` ile engellenerek %100 çevrimdışı çalışma garanti altına alınmalıdır.
- **Zorunlu E2E Senaryoları:**
  1. `Shift+Click` ile ilk ve N'inci fotoğraf kartı arasında aralık seçimi (`modifiers=["Shift"]`) ve `#multi-select-bar` sayacının doğrulanması.
  2. Kart veya çoklu seçim üzerinden albüm yeniden atama (`assignItemToAlbum`), `#undo-btn` (`Ctrl+Z`) ile geri alma ve durumun eski haline dönmesi.
  3. `#save-server-btn` tıklamasıyla `/api/save-plan` POST gidiş-dönüşünün (`200 OK`) ve sayfa yenileme (`page.reload()`) sonrası değişikliğin kalıcılığının doğrulanması.
  4. `monkeypatch` edilmiş sahte `subprocess.Popen` ile `#jobs-btn` (İşlemler) sekmesinde job başlatma, `1500ms` polling ile log çıktısının DOM'a yansıması ve iptal akışı.

### P1 — Otomatik Erişilebilirlik (WCAG 2.2 AA) Kapısı
- **`axe-playwright-python` Entegrasyonu (`tests/test_preview_a11y.py`):** Hem varsayılan açık temada hem de `#theme-toggle` / `emulate_media(color_scheme="dark")` sonrası koyu temada `wcag2a`, `wcag2aa`, `wcag21aa`, `wcag22aa` etiketleriyle `axe.run()` çalıştırılmalıdır.
- **Klavye ve Odak Doğrulaması:** `#lightbox` açıldığında odak yönetimi (`Escape` ile kapanış), `Tab` sırası ve `#multi-select-bar` / `#toast-container` `aria-live="polite"` bildirimlerinin geçerliliği test edilmelidir.
- **CI Entegrasyonu:** `.github/workflows/ci.yml` içine isteğe bağlı ayrı bir `ui-tests` job'ı eklenerek `critical` ve `serious` ihlaller PR kapısı haline getirilmelidir.

### P2 — Görsel Snapshot Regresyonu ve Diff Artefaktları
- **Maskeli Görsel Snapshotlar (`tests/test_preview_visual.py`):** Masaüstü (`1280x800`) ve dar/mobil (`390x844`) görünümlerde hem açık hem koyu tema için `expect(page).to_have_screenshot(..., animations="disabled", mask=[...])` (veya `pixelmatch-py` + `Pillow` ile `includeAA=True`) uygulanmalıdır. `#meta-run-id`, `#jobs-live-dot` ve zaman damgaları maskelenmelidir.
- **Linux Baseline Standardizasyonu:** Altın görseller yalnızca CI ile aynı ortamda (`ubuntu-latest` veya resmi Playwright Python Docker imajı) üretilip güncellenmelidir. Başarısız CI koşularında diff görselleri `actions/upload-artifact@v4` ile 7 gün saklanmalıdır.

---

## Kaynaklar ve Referanslar

| Kaynak / Başlık | Konu Alanı | URL |
| :--- | :--- | :--- |
| Playwright Python — Test Runners & Pytest Plugin | `pytest-playwright` fixture yaşam döngüsü ve koşucu | https://playwright.dev/python/docs/pytest-plugin |
| Playwright Python — Running Tests | Test çalıştırma, hata ayıklama ve CI parametreleri | https://playwright.dev/python/docs/running-tests |
| Playwright Python — Network & Mock APIs | `page.route()`, `route.abort()`, `route.fulfill()` ile çevrimdışı test | https://playwright.dev/python/docs/network |
| Playwright Python — Mock APIs Guide | İstek yakalama ve deterministik API yanıtları | https://playwright.dev/python/docs/mock-apis |
| Playwright Python — Emulation | `emulate_media(color_scheme="dark")` ve görünüm emülasyonu | https://playwright.dev/python/docs/emulation |
| Playwright Python — Screenshots | `mask`, `animations="disabled"` ve ekran görüntüsü alma | https://playwright.dev/python/docs/screenshots |
| Playwright Python — Snapshot Testing | `to_have_screenshot()`, `max_diff_pixels` ve `--update-snapshots` | https://playwright.dev/python/docs/snapshot-testing |
| Playwright Python — API Testing | HTTP uç noktalarının APIRequestContext ile doğrulanması | https://playwright.dev/python/docs/api-testing |
| W3C — Web Content Accessibility Guidelines (WCAG) 2.2 | WCAG 2.2 AA kontrast, hedef boyutu (2.5.8) ve odak kuralları | https://www.w3.org/WAI/WCAG22/ |
| Deque University — Axe Rules Reference | `color-contrast`, `aria-live`, `tabindex` ve WCAG 2.2 kural referansı | https://dequeuniversity.com/rules/axe/ |
| GitHub — `pamelafox/axe-playwright-python` | Playwright Python için `axe-core` entegrasyon kütüphanesi | https://github.com/pamelafox/axe-playwright-python |
| PyPI — `pixelmatch` (`pixelmatch-py`) | Pillow uyumlu algısal piksel farkı ve anti-aliasing filtresi | https://pypi.org/project/pixelmatch/ |
| scikit-image — `structural_similarity` (SSIM) | Yapısal benzerlik indeksi (SSIM) API dokümantasyonu | https://scikit-image.org/docs/stable/api/skimage.metrics.html#skimage.metrics.structural_similarity |
