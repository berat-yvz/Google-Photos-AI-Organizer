# Domain 30: Ortak Kürasyon (Co-Curation), Erişilebilirlik (WCAG 2.2 AA) ve Plan Versiyonlama

Bu doküman; **Google Photos AI Organizer** projesinin yerel öncelikli (local-first) Web Önizleme arayüzü (`src/preview_report.py`, `src/templates/preview.html`, `src/templates/preview.js`, `src/templates/preview.css`), `plan.json` iş akışı, `compare-plans` CLI komutu (`src/maintenance.py`) ve SQLite `plan_actions` şeması (`src/db_schema.py`) için üç kritik mühendislik eksenini kapsamlı biçimde inceler:

1. **Kimlik Bilgisi Paylaşmayan (Zero-Credential) Aile İçi Ortak Kürasyon İş Akışları:** Tek dosyalık taşınabilir HTML/JSON inceleme paketleri, RFC 6902 JSON Patch tabanlı inceleme yamaları ve deterministik üç yollu (three-way) çakışma çözümü.
2. **WCAG 2.2 AA Ekran Okuyucu Ergonomisi, Yüksek Kontrast Modları ve Odak Yönetimi:** Fotoğraf triyaj ızgaralarında W3C APG Grid + Roving `tabindex`, klavye-yalnız çoklu seçim (`Shift+Space`, `Shift+Arrow*`), `aria-live` (`polite`/`assertive`) arka plan iş bildirimleri, `forced-colors` / `prefers-contrast` ve WCAG 2.2 SC 2.4.11 (`Focus Not Obscured`).
3. **Zaman Yolculuğu (Time-Travel) Anlık Görüntüleri ve Çok Dallı (Multi-Branch) Plan Versiyonlama:** RFC 8785 (JCS) + SHA-256 içerik adreslemeli (content-addressed) anlık görüntüler, `compare_plan_files` uzantısı ile öğe bazlı yapısal fark (structural diff) ve seçici birleştirme (`cherry-pick`).

---

## 1. Sıfır Kimlik Bilgili (Zero-Credential) Ortak Kürasyon ve İnceleme Paketleri

### 1.1 Mevcut Durum ve Mimari Boşluklar
- `src/preview_report.py` içindeki `generate_plan_preview_html(..., serve_mode=False)` fonksiyonu, `preview.html`, `preview.css` ve `preview.js` dosyalarını tek bir çevrimdışı HTML dosyası içine gömmektedir (`PLAN_META`, `UNASSIGNED_REVIEW`, `AVAILABLE_ALBUMS`, `ITEMS`).
- Çıktı dosyası Google çerezleri (`cookies`), OAuth belirteçleri veya API anahtarları içermez; yalnızca `media_key`, `dedup_key`, `url` (`https://photos.google.com/photo/{media_key}`), göreceli `thumb_path` (`_to_preview_img_src`), `visual_summary`, `theme` ve `target_album_title` taşır.
- Ancak mevcut `buildExportDoc()` (`src/templates/preview.js`) dışa aktarım sırasında **tüm** `PlanDocument` nesnesini (`plan.json`) sıfırdan üretir. İki aile üyesi aynı `plan.json` önizlemesini kendi bilgisayarında düzenleyip geri gönderdiğinde, hangi alanların kimin tarafından değiştirildiğini ayırt eden bir yama (patch) veya temel sürüm (base) kimliği yoktur.
- Ayrıca taşınabilir tek dosyalık HTML paylaşımında göreceli yerel küçük resim yolları (`_to_preview_img_src`) başka bir cihaza kopyalandığında kırılır; güvenli bir **Paylaşılabilir İnceleme Paketi (Shareable Review Bundle)** için küçük resimlerin paket içine gömülmesi (örn. düşük çözünürlüklü WebP/JPEG data URI veya zip paketi) ve katı bir Content Security Policy (CSP) uygulanması gerekir.

### 1.2 RFC 6902 (JSON Patch) vs. RFC 7396 (JSON Merge Patch)
Harici inceleyicilerin (ör. aile üyelerinin) albüm atama, dışlama (`skip`) ve oy/yorum (`annotation`) değişikliklerini ana `plan.json` belgesine geri birleştirmek için iki IETF standardı öne çıkar:

| Özellik | RFC 6902 (JSON Patch) | RFC 7396 (JSON Merge Patch) | Proje İçin Uygunluk |
| :--- | :--- | :--- | :--- |
| **Medya Tipi** | `application/json-patch+json` | `application/merge-patch+json` | RFC 6902 daha açık ve denetlenebilirdir |
| **Biçim** | Sıralı işlem nesneleri dizisi (`add`, `remove`, `replace`, `move`, `copy`, `test`) | Hedef belgeyi taklit eden kısmi JSON nesnesi | RFC 6902 işlem bazlı (audit-ready) |
| **Dizi (Array) Düzenleme** | İndeks bazlı ekleme/silme/taşıma veya JSON Pointer (`RFC 6901`) | Diziyi yalnızca **bütünüyle** değiştirir | `actions` bir dizi olduğu için RFC 7396 uygun değildir |
| **`null` Değer Semantiği** | `replace` ile açıkça `null` atanabilir (`target_album_key: null`) | `null` değeri anahtarı **siler** | `PlanAction` şemasında `null` alanlar kritiktir |
| **Eşzamanlılık Kontrolü (CAS)** | `test` işlemi ile iyimser kilitleme (optimistic concurrency) | Yerleşik önkoşul kontrolü yok | `test` ile çakışma anında yakalanır |
| **Atomiklik** | Herhangi bir işlem başarısız olursa tüm yama geri alınır (all-or-nothing) | En iyi çaba (best-effort) özyinelemeli birleştirme | Güvenli plan güncellemesi için RFC 6902 şarttır |

> **Mühendislik Çıkarımı:** `plan.json` içindeki `actions` alanı bir JSON dizisi olduğu ve `target_album_title: null` / `target_album_key: null` gibi gerçek `null` değerler anlam taşıdığı için **RFC 7396 kullanılmamalıdır**. Bunun yerine **RFC 6902 (JSON Patch)** veya **`media_key` anahtarlı id-addressed patch** (indeks kaymasına karşı dayanıklı anahtar-adresli yama) kullanılmalıdır.

### 1.3 İndeks Kayması Sorunu ve Anahtar-Adresli (ID-Addressed) Üç Yollu Birleştirme
Ham RFC 6902 JSON Pointer yolları (`/actions/42/target_album_title`), dizi sırası değiştiğinde veya bir öğe filtrelendiğinde kırılganlaşır. Bunu önlemek için:
1. **Taban Kimlik Doğrulaması (Base Fingerprint):** İnceleme paketine taban planın **RFC 8785 (JCS)** ile kanonikleştirilmiş SHA-256 özeti (`base_plan_hash`) ve `plan_run_id` eklenir.
2. **Anahtar-Adresli İşlem Zarfı (Review Annotation Envelope):** İnceleyici arayüzünden dışa aktarılan dosya yalnızca tüm `plan.json` değil, `{ base_plan_hash, reviewer_id, created_at, operations: [...] }` yapısında bir inceleme yamasıdır. Her işlem `media_key` üzerinden hedeflenir; içe aktarımda `media_key` -> dizi indeksi çözünürlüğü yapılarak standart RFC 6902 yamasına (`test` önkoşullu) derlenir.
3. **Deterministik Üç Yollu Birleştirme (Three-Way Merge) ve Çakışma Politikası:**
   - Ortak ata (`base`, $A$) ile yerel kullanıcı ($B$) ve harici inceleyici ($C$) yamaları alan bazında (`action_type`, `target_album_title`, `included`, `reviewer_notes`) karşılaştırılır.
   - Yalnızca $B$ veya yalnızca $C$ değiştiyse otomatik birleştirilir; $B$ ve $C$ aynı alanı aynı değere çektiyse otomatik birleştirilir.
   - Çakışmalar **asla sessizce ezilmez** (`openpresentation` / `opf merge` modeli): `modify-modify` veya `modify-delete` durumunda `{ kind, media_key, field, base, ours, theirs, resolution }` nesnesi üretilir. Varsayılan politika `ours` (ana hesap sahibi) olarak işaretlenirken, kullanıcıya CLI/UI üzerinden `theirs` seçme (cherry-pick) hakkı verilir.

### 1.4 Tek Dosyalık HTML İnceleme Paketinde Güvenlik (CSP & Sıfır Sızıntı)
- **Veri İzolasyonu:** Paylaşılabilir inceleme paketinde `SERVE_MODE = false` zorunlu olmalı; yerel sunucu uç noktaları, dosya sistemi yolları (`thumb_path` mutlak yolları) ve `plan_actions.error_log` gibi dahili teşhis alanları paketten çıkarılmalıdır.
- **CSP Meta Etiketi:** Çevrimdışı HTML paketlerinde HTTP başlığı gönderilemediği için `<meta http-equiv="Content-Security-Policy" ...>` ile harici ağ istekleri engellenmelidir (`default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; form-action 'none';`). Not: `script-src` için tek dosyalık HTML'de satır içi betik SHA-256 hash'i veya ayrı modül kullanılmıyorsa `connect-src 'none'` ile veri sızıntısı (exfiltration) tamamen kapatılabilir.
- **XSS Koruması:** Mevcut `_safe_json_for_script` (`</`, `<!--`, `\u2028`, `\u2029` kaçışı) korunmalı; inceleyici notları DOM'a `innerHTML` yerine yalnızca `textContent` ile basılmalıdır.

---

## 2. WCAG 2.2 AA Ekran Okuyucu Ergonomisi, Yüksek Kontrast ve Odak Yönetimi

### 2.1 Mevcut Durum ve Tespit Edilen Eksikler
- `src/templates/preview.html` ve `preview.js` içinde `#lightbox` ve `#shortcuts-modal` için `role="dialog" aria-modal="true"`, `#toast-container` ve `#multi-select-bar` için `aria-live="polite"` mevcuttur.
- Ancak **fotoğraf triyaj ızgarası** standart `div` kartlarından oluşmaktadır:
  - W3C APG **Grid** deseni (`role="grid"`, `aria-multiselectable="true"`, `role="row"`, `role="gridcell"`, `aria-selected`) ve **Roving `tabindex`** uygulanmamıştır.
  - `Shift+Click` ile toplu seçim (`preview.js` satır 1000) yalnızca fare (pointer) ile çalışır; klavye-yalnız kullanıcılar için `Shift+Space`, `Shift+Arrow*` veya `Ctrl+A` karşılığı yoktur.
  - `preview.css` içinde yalnızca 4 form elemanında `:focus` stili vardır; genel `:focus-visible` halkası, `@media (forced-colors: active)`, `@media (prefers-contrast: more)` ve WCAG 2.2 SC 2.4.11 (`scroll-padding`) kuralları eksiktir.

### 2.2 Fotoğraf Triyaj Izgarasında W3C APG Grid + Roving `tabindex`
W3C ARIA Authoring Practices Guide (APG) **Layout Grid** ve **Data Grid** spesifikasyonlarına göre, yüzlerce fotoğraf kartının bulunduğu bir ızgarada her kartı `Tab` sırasına sokmak klavye kullanıcılarını ve ekran okuyucuları kilitler.

- **Tek Tab Durağı (Single Tab Stop):** Izgara kapsayıcısı (`role="grid"`, `aria-multiselectable="true"`) içinde aynı anda yalnızca **bir** hücre veya birincil etkileşimli öğe `tabindex="0"` taşır; diğer tüm hücreler `tabindex="-1"` değerindedir.
- **Ok Tuşlarıyla Gezinme:** Izgara odaklandığında `ArrowRight` / `ArrowLeft` / `ArrowDown` / `ArrowUp`, `Home` / `End` (satır başı/sonu) ve `Ctrl+Home` / `Ctrl+End` (ızgara başı/sonu) odak yönetimini devralır; önceki öğeye `tabindex="-1"`, yeni hedefe `tabindex="0"` atanır ve `.focus()` çağrılır.
- **Klavye-Yalnız Çoklu Seçim (`Shift+Click` Eşdeğerleri):**
  - `Space` (veya `x`): Odaktaki fotoğraf kartının seçim durumunu (`aria-selected="true"/"false"`) değiştirir ve `lastSelectedIdx` çapasını günceller.
  - `Shift + ArrowRight / ArrowLeft / ArrowDown / ArrowUp`: Odağı taşırken aralıktaki kartlara çoklu seçimi uzatır.
  - `Shift + Space`: Odaktaki albüm grubunun/satırının tamamını seçer.
  - `Ctrl + A` (ızgara odaklandığında): Görünür tüm filtrelenmiş kartları seçer.
- **Ekran Okuyucu Uygulama Modu Uyarısı:** Ekran okuyucular `role="grid"` içine girince *uygulama (application/forms) moduna* geçer ve yalnızca odaklanabilir öğeleri veya bunları etiketleyen `aria-label` / `aria-labelledby` içeriklerini okur. Bu nedenle her `gridcell` (veya içindeki birincil düğme) fotoğrafın dosya adını, hedef albümünü, güven skorunu ve dahil edilme durumunu özetleyen açık bir erişilebilir ada sahip olmalıdır.

### 2.3 WCAG 2.2 AA Odak Görünürlüğü ve Engellenmemiş Odak (SC 2.4.11)
WCAG 2.2 ile gelen yeni başarı ölçütleri doğrudan sabit üst çubuklu (sticky header) ve yüzen alt çubuklu (`#multi-select-bar`) arayüzleri hedefler:

| Başarı Ölçütü / Standart | Seviye | Gereksinim | Proje UI Etkisi |
| :--- | :--- | :--- | :--- |
| **WCAG 2.2 SC 2.4.11** (*Focus Not Obscured - Minimum*) | **AA** | Klavye odağı alan bileşen, yazar tarafından oluşturulan sabit içerik tarafından **tamamen** gizlenmemelidir. | Sabit `.app-header` ve alttaki yüzen `#multi-select-bar`, klavyeyle gezilen fotoğraf kartını örtebilir. |
| **W3C Teknik C43** (*CSS `scroll-padding`*) | Teknik | `html` veya kaydırma kapsayıcısına `scroll-padding-top` ve `scroll-padding-bottom` tanımlanarak odaklanan öğenin sabit çubukların altında kalması önlenir. | `scroll-padding-top: 76px; scroll-padding-bottom: 88px;` eklenmelidir. |
| **WCAG 2.2 SC 2.4.13** (*Focus Appearance*) | AAA (Hedef En İyi Pratik) | Odak göstergesi en az `2px` kalınlığında çevre alanına ve odaklanmış/odaklanmamış pikseller arasında en az `3:1` kontrasta sahip olmalıdır. | `:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }` tüm etkileşimli öğelere uygulanmalıdır. |
| **WCAG 1.4.11** (*Non-text Contrast*) | **AA** | UI bileşeni sınırları, seçim onay kutuları ve odak halkaları arka plana karşı en az `3:1` kontrast sağlamalıdır. | Yarı saydam seçili kart katmanları ve kenarlıklar 3:1 oranına göre doğrulanmalıdır. |

### 2.4 `forced-colors` ve `prefers-contrast` Desteği
CSS Media Queries Level 5 ve MDN / Chrome / Microsoft kılavuzlarına göre:
- **`@media (forced-colors: active)` (Windows High Contrast Mode):**
  - Tarayıcı yazar renklerini, `box-shadow`, `text-shadow` ve gradyanları devre dışı bırakır; yerine sınırlı bir sistem renk paleti uygular.
  - Seçili kartları (`is-selected`) ve durum rozetlerini ayırt etmek için yalnızca `box-shadow` veya arka plan tonu kullanmak **yetersizdir**; `forced-colors: active` altında `border: 2px solid Highlight` veya `outline: 2px solid ButtonText` gibi gerçek kenarlıklar ve CSS System Color çiftleri (`Canvas`/`CanvasText`, `ButtonFace`/`ButtonText`, `Highlight`/`HighlightText`, `GrayText` yalnızca devre dışı öğeler için) kullanılmalıdır.
  - `forced-color-adjust: none` **yalnızca** fotoğraf önizleme görselleri gibi rengin kendisinin bilgi taşıdığı alanlarda kullanılmalı, metin içeren arayüz kartlarında asla estetik amaçlı kullanılmamalıdır.
- **`@media (prefers-contrast: more)`:**
  - macOS "Increase Contrast" veya yüksek kontrast tercih eden kullanıcılar için kenarlıkları keskinleştirmeli (`border-style: solid; border-width: 2px;`), soluk ikincil metinlerin (`--muted`) kontrastını en az `7:1` (AAA) seviyesine çekmeli ve dekoratif yarı saydamlıkları kaldırmalıdır.
  - *Dikkat:* W3C Media Queries Level 5 spesifikasyonuna göre parametresiz `@media (prefers-contrast)` kullanmak yanlıştır çünkü `prefers-contrast: less` (migren vb. nedenlerle düşük kontrast isteyen kullanıcılar) için de tetiklenir. Her zaman açıkça `prefers-contrast: more` hedeflenmelidir.

### 2.5 `aria-live` (`polite` vs `assertive`) ile Arka Plan İş İlerleyişi
`preview.html` içindeki İşlemler (`#jobs-modal`) sekmesi uzun süren tarama, analiz ve yürütme işlerini çalıştırır. WAI-ARIA 1.3 ve MDN kılavuzlarına göre:
- **`aria-live="polite"` (Varsayılan Tercih):** İş durumu geçişleri ("Tarama başlatıldı", "Analiz tamamlandı: 200 fotoğraf", toplam ilerleme yüzdesi veya her %20'lik kilometre taşı) için kullanılmalıdır. Ekran okuyucunun mevcut cümlesini bölmez.
- **`aria-live="assertive"` / `role="alert"` (Yalnızca Kritik Durumlar):** Yalnızca kullanıcının acil müdahalesini gerektiren kritik hatalarda (ör. Google oturumu düştü, API kota limiti aşıldı, yürütme başarısız oldu) kullanılmalıdır.
- **Anti-Pattern (Kaçınılması Gerekenler):**
  - Canlı log kutusunun (`#jobs-log-box`) kendisine `aria-live` koymak, her log satırında ekran okuyucuyu boğar. Bunun yerine ayrı, görsel olarak gizli (`.sr-only`) bir durum bölgesi (`#jobs-sr-status`) tutulmalı ve yalnızca anlamlı durum/aşama değişiklikleri throttled/debounced biçimde buraya yazılmalıdır.
  - Canlı bölge öğesi sayfa yüklendiğinde DOM'da **boş** olarak hazır bulunmalı, sonradan dinamik olarak `aria-live` eklenmemelidir (ekran okuyucuların bölgeyi kaydetmesi için).

---

## 3. Zaman Yolculuğu (Time-Travel) Anlık Görüntüleri ve Çok Dallı Plan Versiyonlama

### 3.1 Mevcut Durum ve Sınırlar
- **`src/maintenance.py` (`compare_plan_files`):** İki `plan.json` dosyasını (`plan_a_path`, `plan_b_path`) yalnızca özet metrikler (`total`, `writable`, `add_to_existing`, `create_and_add`, `noise_album`, `unassigned_review`, `skip`, `distinct_albums`, `avg_similarity`) düzeyinde karşılaştırır. Hangi `media_key` öğelerinin bir plandan diğerine albüm değiştirdiğini, atlandığını veya eklendiğini göstermez; seçici birleştirme (`cherry-pick`) yapamaz.
- **`src/db_schema.py` (`plan_actions`) ve `src/database.py` (`replace_plan_actions`):** `plan_actions` tablosu `media_key TEXT UNIQUE NOT NULL` kısıtına sahiptir. Yeni bir plan yüklendiğinde `execution_status != 'completed'` olan tüm satırlar silinip üzerine yazılır. Bu nedenle önceki `plan_v1` ve alternatif `plan_v2` dalları veritabanında saklanamaz.

### 3.2 İçerik Adreslemeli (Content-Addressed) Anlık Görüntü Mimarisi
Git ve Doltlite/TerminusDB gibi içerik adreslemeli sistemlerin yerel SQLite uygulamalarına uyarlanmasıyla hem disk alanı korunur hem de deterministik zaman yolculuğu sağlanır:

1. **RFC 8785 (JCS) + SHA-256 Kanonik Özetleme:**
   - Python'da `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` (veya tam JCS uyumu için sayı/UTF-8 normalizasyonu) ile her `PlanAction` veya `PlanDocument` alt ağacı deterministik bayt dizisine dönüştürülür ve SHA-256 özeti (`snapshot_hash`) alınır.
   - İçerik değişmediyse aynı özet üretilir; gereksiz tekrar kayıt (deduplication) önlenir.
2. **İki Katmanlı SQLite Şeması (Hibrit Snapshot + Delta Modeli):**
   - `plan_snapshots`: `(snapshot_id TEXT PRIMARY KEY, parent_id TEXT, branch_name TEXT, plan_run_id TEXT, content_hash TEXT UNIQUE, message TEXT, author TEXT, created_at TIMESTAMP, payload_json TEXT)`.
   - `plan_branches`: `(branch_name TEXT PRIMARY KEY, head_snapshot_id TEXT REFERENCES plan_snapshots(snapshot_id), updated_at TIMESTAMP)`.
   - İsteğe bağlı olarak büyük planlar için tam `payload_json` yerine `sqlite-history-json` / Doltlite yaklaşımıyla: her *N* adımda bir tam kontrol noktası (checkpoint) ve arada RFC 6902 ileri/geri yamalar (`forward_patch`, `inverse_patch`) saklanabilir. Böylece hem `Undo/Redo` hem de keyfi iki anlık görüntü arası hızlı diff ($O(\Delta)$) mümkün olur.

### 3.3 `compare-plans` Uzantısı: Öğe Bazlı Yapısal Diff ve `cherry-pick` Birleştirme
`compare_plan_files` (`src/maintenance.py`) ve CLI `compare-plans` komutu üç aşamalı bir iş akışına genişletilmelidir:

1. **Öğe Bazlı Fark Analizi (`media_key` İndeksli):**
   - İki plan `media_key` üzerinden eşleştirilir ve 4 kategoriye ayrılır:
     - `added`: Yalnızca B planında yazılabilir (`writable`) hale gelenler.
     - `removed`: A planında yazılabilirken B planında `skip` veya `unassigned_review` olanlar.
     - `reassigned`: Her iki planda da yazılabilir olup `target_album_title` veya `action_type` değişenler.
     - `unchanged`: Özdeş kalanlar.
2. **Üç Yollu Birleştirme (`merge-plans --base <v0> --ours <v1> --theirs <v2>`):**
   - Ortak ata (`parent_id` veya `LCA` — Lowest Common Ancestor) üzerinden farklar çıkarılır; çakışmayan değişiklikler otomatik uygulanır, çakışanlar `conflicts.json` raporuna yazılır.
3. **Seçici Birleştirme (`cherry-pick`):**
   - Kullanıcının `plan_v2` içinden yalnızca belirli bir albümü (`--album "Kapadokya 2024"`), belirli `media_key` listesini veya yalnızca güven skoru eşiğinin üstündeki (`--min-similarity 0.85`) değişiklikleri `plan_v1` dalına aktarmasına olanak tanır.
   - Uygulanan her `cherry-pick` işlemi `plan_snapshots` tablosunda yeni bir anlık görüntü düğümü ve RFC 6902 `inverse_patch` oluşturarak tek tıkla geri alınabilir (`rollback`) kalır.

---

## 4. Kod Tabanı Eşleştirme ve Öncelikli Öneriler (P0 / P1 / P2)

| Öncelik | Eksen | Hedef Dosya(lar) | Somut Aksiyon |
| :--- | :--- | :--- | :--- |
| **P0** | Erişilebilirlik | `src/templates/preview.css` | Tüm etkileşimli öğelere `:focus-visible` (`2px solid`), `html` üzerine `scroll-padding-top/bottom` (WCAG 2.2 SC 2.4.11), `@media (forced-colors: active)` ve `@media (prefers-contrast: more)` kuralları ekle. |
| **P0** | Erişilebilirlik | `src/templates/preview.html`, `src/templates/preview.js` | Fotoğraf ızgarasını `role="grid"` + `aria-multiselectable="true"` + Roving `tabindex` modeline geçir; `Space`, `Shift+Arrow*`, `Shift+Space`, `Ctrl+A` klavye seçimini ekle. |
| **P0** | Erişilebilirlik | `src/templates/preview.html`, `src/templates/preview.js` | Arka plan işleri için gizli `#jobs-sr-status` (`aria-live="polite"`) ve kritik hatalar için `role="alert"` (`aria-live="assertive"`) ekle; `#jobs-log-box` akışını doğrudan okutmaktan kaçın. |
| **P1** | Ortak Kürasyon | `src/preview_report.py`, `src/templates/preview.js` | Paylaşılabilir paketlerde yerel mutlak yolları ve `SERVE_MODE` uç noktalarını gizle; CSP `<meta>` politikası ekle ve dışa aktarım için `base_plan_hash` + `media_key` adresli **RFC 6902 Review Patch** seçeneği sun. |
| **P1** | Versiyonlama | `src/maintenance.py` | `compare_plan_files` fonksiyonunu `media_key` bazlı yapısal diff (`added`, `removed`, `reassigned`) ve JSON çıktı desteğiyle genişlet; `--cherry-pick` alt komutu ekle. |
| **P2** | Versiyonlama | `src/db_schema.py`, `src/database.py` | `plan_snapshots` (RFC 8785 JCS + SHA-256) ve `plan_branches` tablolarını ekleyerek `replace_plan_actions` öncesi otomatik anlık görüntü al ve zaman yolculuğu geri dönüşü (`restore-snapshot`) sağla. |
| **P2** | Ortak Kürasyon | `src/maintenance.py` | İki veya daha fazla aile üyesinden gelen `.patch.json` dosyalarını deterministik üç yollu birleştirme ile harmanlayıp çakışma raporu üreten `merge-reviews` komutunu ekle. |

---

## 5. Kaynaklar ve Referanslar

| Başlık | Tür / Standart | URL |
| :--- | :--- | :--- |
| RFC 6902: JavaScript Object Notation (JSON) Patch | IETF Standard | https://www.ietf.org/rfc/rfc6902.html |
| RFC 7396: JSON Merge Patch | IETF Standard | https://www.rfc-editor.org/info/rfc7396/ |
| RFC 8785: JSON Canonicalization Scheme (JCS) | IETF Informational | https://www.ietf.org/rfc/rfc8785.html |
| Use JSON Patch to Resolve Conflicts | Mühendislik Deseni | https://neighbourhood.ie/blog/2020/09/15/use-json-patch-to-resolve-conflicts |
| Patch, diff, merge and format (Three-Way JSON Merge) | Referans Mimari | https://www.openpresentation.org/docs/reference/patch-diff-merge-format |
| Comparing and Patching JSON Documents Without Surprises | Mühendislik Rehberi | https://datahacks.dev/library/comparing-patching-json-documents |
| Content Security Policy (CSP) Implementation — MDN | Güvenlik Rehberi | https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CSP |
| W3C WCAG 2.2 Specification | W3C Recommendation | https://www.w3.org/TR/WCAG22/ |
| Understanding SC 2.4.11: Focus Not Obscured (Minimum) | W3C WAI | https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html |
| Technique C43: Using CSS scroll-padding to un-obscure content | W3C WAI | https://www.w3.org/WAI/WCAG22/Techniques/css/C43 |
| Understanding SC 2.4.13: Focus Appearance | W3C WAI | https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance |
| W3C APG: Grid (Interactive Tabular Data and Layout Containers) Pattern | W3C WAI-ARIA APG | https://www.w3.org/WAI/ARIA/apg/patterns/grid |
| W3C APG: Developing a Keyboard Interface (Roving tabindex) | W3C WAI-ARIA APG | https://www.w3.org/WAI/ARIA/apg/practices/keyboard-interface |
| ARIA: aria-multiselectable attribute — MDN | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Attributes/aria-multiselectable |
| ARIA live regions & aria-live attribute — MDN | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/Accessibility/ARIA/Guides/Live_regions |
| W3C Media Queries Level 5 (`prefers-contrast`, `forced-colors`) | W3C Working Draft | https://www.w3.org/TR/mediaqueries-5 |
| `forced-colors` CSS media feature — MDN | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/forced-colors |
| Color & Forced Colors Mode — Chrome for Developers | Web Guidance | https://developer.chrome.com/docs/modern-web-guidance/guides/visual-design/color |
| High Contrast Mode (HCM) Media Queries — Firefox Source Docs | Tarayıcı Belgesi | http://firefox-source-docs.mozilla.org/accessible/HCMMediaQueries.html |
| The Session Extension — SQLite | SQLite Docs | https://sqlite.org/sessionintro.html |
| Tracking SQLite table history using a JSON audit log (`sqlite-history-json`) | SQLite Pattern | https://til.simonwillison.net/sqlite/json-audit-log |
| How to Version Control a Database (Content-Addressing) — DoltHub | Mimari Makale | https://www.dolthub.com/blog/2026-01-07-how-to-version-control-a-database |
| Version Control Features (Doltlite Prolly Tree, Diff, Cherry-Pick) | Referans Mimari | https://deepwiki.com/dolthub/doltlite/3-version-control-features |
| Merge What You Can, Fork What You Can't: Managing Data Integrity in Local-First Software | Akademik Makale (PaPoC '22) | https://nicholasschiefer.com/papers/2022-papoc22-merge.pdf |
