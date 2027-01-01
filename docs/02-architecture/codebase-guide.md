# Kod Tabanı Rehberi (`codebase-guide.md`)

## TL;DR (AI Hızlı Özet)
Bu rehber projedeki **25 CLI komutunu**, **14 yerel Web API ucunu**, **3 salt-okunur MCP aracını**, **41 Python kaynak modülünü** (`main.py` + `src/`) ve **3 Web şablon dosyasını** nokta atışı sorumluluklarıyla haritalar.
[Masaüstü başlatıcısı](../../desktop.py) aynı CLI işçilerini ayrı kullanıcı profilinde çalıştırır.

**Bağımlı/İlgili Dosyalar:** [system-architecture.md](system-architecture.md) · [pipelines-and-automation.md](pipelines-and-automation.md) · [STATUS.md](../../STATUS.md) · [main.py](../../main.py)

---

## 1. CLI Komut Haritası (`main.py` — 25 Komut)

| Kategori | Komut | İşlevi |
| :--- | :--- | :--- |
| **Kurulum & Oturum** | `setup`, `init-login`, `doctor`, `status` | İlk kurulum sihirbazı, Chrome/CDP oturumu, bütünlük/kilit/WAL tanılama, kütüphane & API özeti |
| **Yerel arşiv** | `import-takeout`, `smart-albums` | [Yerel içe aktarım](../../src/backends/ingest.py), panel için akıllı albüm sonuçları |
| **Faz 1 (İndeksleme)** | `sync-albums`, `scan`, `geo-enrich`, `sync-people`, `audit-albums` | Delta albüm senkronu, kütüphane tarama (`--resume`), GeoNames konum zekâsı, anonim kişi senkronu, çevrimdışı albüm denetimi (`--apply`) |
| **Faz 2 (Analiz)** | `estimate`, `analyze`, `backfill-metadata`, `backfill-taxonomy` | Maliyet tahmini, yerel ön filtre + VLM analiz, dosya adından tarih kurtarma, metin modeliyle taksonomi tamamlama |
| **Faz 3 (Plan & UI)** | `plan`, `preview`, `ui`, `compare-plans`, `run` | ABTT+CSLS/HDBSCAN/FINCH dry-run planı, tek-dosya HTML üretimi, yerel Web Kontrol Paneli, iki planı ARI/kapsam kıyaslama, güvenli uçtan uca dry-run |
| **Faz 4 & Bakım** | `execute`, `cleanup` | `--execute` kilitli Google Photos yazma (otomatik yedek + bisection), önbellek/contact-sheet temizliği |
| **Taşınabilirlik & AI** | `export`, `verify-archive`, `mcp` | XMP/GeoJSON/BagIt/SQLite dışa aktarım, BagIt bütünlük doğrulama, salt-okunur MCP sunucusu |

---

## 2. Yerel Web Kontrol Paneli HTTP API Uçları (`src/preview_report.py` — 14 Uç)

Sunucu yalnızca `127.0.0.1:8765` (varsayılan) üzerinde çalışır:

| Metod & Yol | İşlev | Güvenlik |
| :--- | :--- | :--- |
| `GET /` | Etkileşimli Web Kontrol Paneli HTML (inline CSS/JS, CSP nonce, CSRF token) | Host allowlist + OWASP başlıkları |
| `GET /api/account` | Yerel profil ve son doğrulama zamanı. Canlı oturum kanıtı değildir. | Loopback |
| `POST /api/account/reset` | Yönetilen profili aynı dizinde yedeğe taşır | CSRF, açık onay, boş iş kuyruğu ve profil kilidi |
| `GET /api/status` | DB istatistikleri, tarama imleci, önerilen sonraki adım ve sağlık özeti | Loopback |
| `GET /api/albums-overview` | Mevcut albümlerin uygunluk/dondurulma durumu ve sayıları | Loopback |
| `POST /api/albums/eligibility` | Albüm uygunluk (`is_thematic_eligible`) güncellemesi | 4 katmanlı CSRF |
| `POST /api/save-plan` | Düzenlenen planı atomik olarak `data/plan.json` + `user_feedback` DB'ye kaydeder | 4 katmanlı CSRF + tarih yasağı |
| `GET /api/jobs` | Aktif/geçmiş arka plan CLI işleri ve UTF-8 log akışı | Loopback |
| `POST /api/jobs/run` | Allowlist CLI aksiyonu veya otopilot zinciri başlatır | 4 katmanlı CSRF + `execute` için nonce |
| `POST /api/jobs/cancel` | Çalışan arka plan işini iptal eder | 4 katmanlı CSRF |
| `POST /api/execute-token` | `execute --execute` için plan içeriğine veya ayrı otopilot işlemine bağlı 120s ömürlü tek kullanımlık onay jetonu üretir | 4 katmanlı CSRF |
| `GET /api/search` | FTS5 Türkçe/İngilizce tam metin fotoğraf araması | Loopback + parametreli SQL |
| `GET /api/analytics` | Kütüphane analitiği, aktivite heatmap SVG ve sağlık skoru | Loopback |
| `POST /api/rebalance-analyze` & `POST /api/rebalance-apply` | Benzer albümleri analiz eder ve seçili yeniden dengeleme güncellemelerini uygular | 4 katmanlı CSRF |

---

## 3. Salt-Okunur MCP Sunucusu (`src/mcp_server.py` — 3 Araç)

`gphotos-ai-organizer-readonly` sunucusu JSON-RPC stdio üzerinden yerel SQLite veritabanına **yalnızca salt-okunur** erişim sağlar:
- `search_photos` — FTS5 + domain/şehir/tarih filtreli fotoğraf araması
- `list_albums` — Mevcut albümler, uygunluk durumu ve öğe sayıları
- `get_library_stats` — Kütüphane durum dağılımı ve sağlık özeti

---

## 4. Çekirdek Modüller Haritası (`src/` — 40 Python + 3 Şablon)

### A. Aktif Üretim Modülleri (CLI / Pipeline / Web Bağlantılı)
| Modül | Sorumluluk |
| :--- | :--- |
| [main.py](../../main.py) | Typer CLI giriş noktası (25 komut) |
| [src/config.py](../../src/config.py) | Pydantic v2 `config.yaml` şeması ve doğrulayıcı |
| [src/models.py](../../src/models.py) | RPC DTO'ları, Structured Output (Vision/Judge/Naming) ve `PlanDocument` |
| [src/db_schema.py](../../src/db_schema.py) | SQLite WAL Şema v4 (14 tablo, 11 indeks, FTS5 + 3 trigger, TR katlama) |
| [src/database.py](../../src/database.py) | SQLite WAL erişim katmanı, `user_feedback`, `llm_decision_cache`, FTS5, checkpoint |
| [src/safety.py](../../src/safety.py) | RPC allowlist, yıkıcı RPC engeli, tarih/etkinlik yasağı, toponim ve başlık kalite kapısı |
| [src/atomic_io.py](../../src/atomic_io.py) | `flush` + `fsync` + Windows retry'lı `atomic_write_text` ve `data/.pipeline.lock` |
| [src/logging_utils.py](../../src/logging_utils.py) | Merkezi JSONL günlükleyici ve `PrivacyRedactionFilter` |
| [src/privacy_shield.py](../../src/privacy_shield.py) | TCKN/Luhn doğrulama ve dışa aktarım PII temizleyici |
| [src/exit_codes.py](../../src/exit_codes.py) & [src/cli_ui.py](../../src/cli_ui.py) | Standart CLI çıkış kodları ve Rich yardımcı bileşenleri |
| [src/gphotos_rpc.py](../../src/gphotos_rpc.py) | Sayfa içi `batchexecute` RPC istemcisi + `apply_with_bisection` hata izolasyonu |
| [src/auth_and_scraper.py](../../src/auth_and_scraper.py) | Faz 0–1: Patchright/CDP oturumu, delta albüm senkronu, `scan --resume`, `sync-people` |
| [src/contact_sheet.py](../../src/contact_sheet.py) | `=w512-h512-no` URL, dHash burst, Laplacian bulanıklık, UI flatness, A1..C3 & R1..R3 |
| [src/metadata_utils.py](../../src/metadata_utils.py) | Çok dilli başlık/dosya adı tarih kurtarma ve kaynak ipucu çıkarımı |
| [src/geo_intelligence.py](../../src/geo_intelligence.py) | E7→WGS84 normalizasyonu, çevrimdışı GeoNames + `cKDTree` ev/gezi sınıflandırması |
| [src/vision_analyzer.py](../../src/vision_analyzer.py) | Faz 2: Yerel ön filtreler, albüm profilleme, VLM + fallback zinciri, prompt-injection kalkanı |
| [src/embeddings.py](../../src/embeddings.py) | MRL dilimleme, ABTT (`randomized_svd`), adaptif CSLS, Rocchio/Tip-Adapter, Gemini/Ollama/TF-IDF |
| [src/event_segmenter.py](../../src/event_segmenter.py) | PhotoTOC log-gap olay/gezi segmentasyonu, 4 arketip, çok-yıllı tekrarlama & değişim noktası |
| [src/clustering.py](../../src/clustering.py) | Multi-view graf, Agglomerative/HDBSCAN/FINCH, büyük ölçek (`usearch`), Cohesion Guard, smoothing |
| [src/cluster_planner.py](../../src/cluster_planner.py) | Faz 3: Eşleştirme, Gemma 4 judge, mikro-küme konsolidasyonu, medoid isimlendirme, plan üretimi |
| [src/album_auditor.py](../../src/album_auditor.py) | Çevrimdışı albüm denetimi ve `config.yaml --apply` birleştirici |
| [src/album_rebalancer.py](../../src/album_rebalancer.py) | Web UI üzerinden benzer albüm analizi ve yeniden dengeleme motoru |
| [src/preview_report.py](../../src/preview_report.py) | Faz 3b: Tek-dosya HTML üretici, Heatmap SVG ve loopback Web Kontrol Paneli sunucusu |
| [src/job_runner.py](../../src/job_runner.py) | Allowlist korumalı arka plan CLI iş koşucu ve gece otopilot orkestratörü |
| [src/executor.py](../../src/executor.py) | Faz 4: `--execute` kilitli, otomatik yedekli, bisection'lı ve zarif durdurmalı yürütücü |
| [src/maintenance.py](../../src/maintenance.py) | `setup`, `estimate`, `compare-plans`, `doctor`, `cleanup`, `backfill-metadata`, sağlık skoru |
| [src/offline_eval.py](../../src/offline_eval.py) | Çevrimdışı altın-set ARI/AMI/V-Measure regresyon değerlendiricisi |
| [src/taxonomy.py](../../src/taxonomy.py) | SKOS kullanıcı ontolojisi yükleyici ve 13 `PrimaryDomain` → IPTC CV-Term eşlemesi |
| [src/exporters.py](../../src/exporters.py) | ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt ve SQLite `VACUUM INTO` ihracatçıları |
| [src/mcp_server.py](../../src/mcp_server.py) | Salt-okunur JSON-RPC MCP sunucusu |
| `src/templates/preview.{html,css,js}` | Çevrimdışı uyumlu, tr/en i18n, Light/Dark, foto-öncelikli Web Kontrol Paneli şablonları |

### B. Yeni WP-4.3 / WP-4.4 Çekirdek Modülleri
- [src/local_vlm.py](../../src/local_vlm.py) — Sıfır ek bağımlılıklı yerel Ollama / OpenAI-uyumlu `/v1/chat/completions` VLM adaptörü + VRAM `unload_model`.
- [src/sensitive_shield.py](../../src/sensitive_shield.py) — Bulut öncesi ICAO 9303 MRZ, TCKN, Luhn kart, IBAN ve tıbbi/kimlik anahtar kelime yerel karantinası + C2PA/sentetik AI köken tespiti.
- [src/smart_albums.py](../../src/smart_albums.py) — Turing-tamamlanmamış allowlist JSON-AST → parametreli SQL dinamik akıllı albüm derleyicisi.
- [src/video_keyframes.py](../../src/video_keyframes.py) — IG-VLM 2×2 video keyframe ızgara birleştirici + opsiyonel sistem `ffmpeg` çıkarıcısı.
- `src/backends/` ([base.py](../../src/backends/base.py), [local_fs.py](../../src/backends/local_fs.py), [takeout_importer.py](../../src/backends/takeout_importer.py)) — Google Photos dışında yerel dosya sistemi ve Google Takeout JSON sidecar okuma adaptörleri.

## Hesap ve entegrasyon sınırları

Canlı doğrulama yalnızca açık oturum kontrolünün sonucudur. Ağ hatası oturumun kapandığını kanıtlamaz. Eski veya harici profiller otomatik sahiplenilmez. Yeni yerel profillerde yol, dizin kimliği ve veritabanı kaydı birlikte denetlenir. Sıfırlama Google oturumunu uzaktan iptal etmez. `.browser-backup-*` klasöründe çerezler kalabilir. Bu klasörü paylaşmayın.

| Yol | Kapsam |
| --- | --- |
| Mevcut Chrome oturumu | Uygulamanın [izin listesi](../../src/safety.py) ile sınırlı, resmi API kapsamı dışında kalan RPC akışı. |
| [Picker](https://developers.google.com/photos/picker/guides/sessions) | Kullanıcının seçtiği öğeleri sağlar. Tüm arşivi kendiliğinden taramaz. |
| [Library API](https://developers.google.com/photos/library/reference/rest/v1/albums/batchAddMediaItems) | Albüme ekleme için hem albümü hem öğeleri uygulama oluşturmuş olmalıdır. |

Resmi API geçişi öncesi [kapsam değişiklikleri](https://developers.google.com/photos/support/updates) ve [OAuth gereksinimleri](https://developers.google.com/photos/overview/authorization) yeniden değerlendirilmelidir.
