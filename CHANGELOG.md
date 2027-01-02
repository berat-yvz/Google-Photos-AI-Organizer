# CHANGELOG.md — Değişiklik Günlüğü

## TL;DR (AI Hızlı Özet)
Bu dosya [Keep a Changelog](https://keepachangelog.com/) ve Semantic Versioning düzeninde projenin doğrulanmış Git geçmişini ve güncel çalışma ağacı eklentilerini izler.
Güncel geliştirme dalı 4 aşamalı pipeline, yerel Web Kontrol Paneli, 14 tablolu SQLite WAL + FTS5 şeması, 25 CLI komutu, 3 salt-okunur MCP aracı ve 290 çevrimdışı testi kapsar.

**Bağımlı/İlgili Dosyalar:** [STATUS.md](STATUS.md) · [README.md](README.md) · [docs/02-architecture/adr-log.md](docs/02-architecture/adr-log.md)

---

## [Unreleased] — Hesap güvenliği ve v1.2 performans çalışmaları

- [RC3](docs/02-architecture/desktop-rc3.md) ile macOS arm64 ve Ubuntu x64 paketlerine yerel modeller, FFmpeg, temiz ortam kontrolleri ve isteğe bağlı yayıncı imzalama desteği eklendi.

- 1.2.0rc2 ile [artımlı dizin](docs/02-architecture/scene-review.md#index), Windows model paketi, dört zaman noktasından yerel video örneklemesi ve sentetik medya ile paket doğrulaması eklendi.

- CLI ve panelde yerel öneri yenileme, gerekçe görünümü, kalıcı tercih ve tek eşleşmeyi reddetme desteği eklendi. Profil değişikliklerinde yenileme durdurulur.
- [Albüm karar modülü](src/album_fusion.py) iki görsel modelin aynı albümü desteklemesini ve yakın çekimlerden kanıt gelmesini arar.
- [Yerel CLIP sahne incelemesi](docs/02-architecture/scene-review.md) için içerik tabanlı önbellek, dört kare uzlaşması ve çevrimdışı galeri eklendi.

- Öncelikli incelemede fotoğraf başına en fazla üç daha yakın albüm ve kosinüs benzerliği farkı gösteriliyor. Kullanıcı onayı olmadan taşıma yapılmıyor.
- Yoğunluğa duyarlı üyelik ve birleştirme eşikleri, son kullanıcı tercihi ve uyumlu geçmiş örneklerle yerel Rocchio güncellemesi eklendi.
- Windows adayına otomatik sürüm, geçici test imzası, SHA-256 ve ayrı Windows çalıştırıcısında paket kontrolü eklendi.

- [v1.2 üçüncü tur](docs/02-architecture/round3.md) yerel örneklemde kümeleme karşılaştırmasını ve Chrome bellek ölçümünü kapsar. Büyük önizlemeler JPEG bloklarını ihtiyaç oldukça okur.
- [v1.2 ikinci tur](docs/02-architecture/round2.md) SQLite toplu yazımı, katı kümeleme eşiği ve 100K çevrimdışı panel ölçümlerini kapsar.
- [v1.2 sentetik ölçümleri](docs/02-architecture/scale-validation.md) tamamlandı. 18 koşuda aynı ölçekteki küme üyelikleri korundu. 100K kalite hesabı medyanı 11,128 saniyeden 0,399 saniyeye indi.

- Hesap paneli profil varlığını ve doğrulama zamanını ayrı gösterir. [Profil sıfırlama](docs/02-architecture/codebase-guide.md) yalnızca yönetilen dizini yerel yedeğe taşır. Yedek çerez içerebilir.
- Otopilot eksik planlamada uygulamayı durdurur. Yedek bütünlüğü kontrol edilir. Değerlendirme yanlış birleştirilen ve ayrılan çiftleri sayar.

### Added
- Kapak galerisi, çevrimdışı gömülü önizleme, akıllı albüm filtresi ve [masaüstü başlatıcı](desktop.py).
- Yerel ve Takeout içe aktarımı, video kareleri, VLM seçimi, hassas metadata karantinası ve yerel kayıtlar için yazma engeli.
- En yakın açık gruba atama, sınırlı bellekle komşu arama ve 100 bin sentetik vektör regresyon testi.
- **AI-Native Şirket İşletim Sistemi & Kurumsal Dokümantasyon:** `AGENTS.md`, `STATUS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CHANGELOG.md`, `.github/` PR/Issue şablonları, `docs/00-agents/` (8 departman ajanı SOP), `docs/01-product/`, `docs/02-architecture/`, `docs/03-legal-and-compliance/`, `docs/04-ai-context/` ve `kaynakca/` RAG/YAML şablonları.
- **Veri Taşınabilirliği & Taksonomi (`WP-4.1`):** `src/exporters.py` (ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt, SQLite `VACUUM INTO`), `src/taxonomy.py` (SKOS/IPTC eşleme), `export` ve `verify-archive` CLI komutları.
- **Salt-Okunur MCP Sunucusu (`WP-4.2`):** `src/mcp_server.py` (`search_photos`, `list_albums`, `get_library_stats`) ve `mcp` CLI komutu.
- **Yeniden Dengeleme, Değerlendirme & Dayanıklılık:** `src/album_rebalancer.py`, `src/offline_eval.py` (+ `tests/fixtures/baseline_metrics.json`), `src/atomic_io.py`, `src/logging_utils.py`, `src/privacy_shield.py`, `src/cli_ui.py`, `src/exit_codes.py`.
- **SQLite WAL Şema v4:** `llm_decision_cache`, `pending_micro_clusters`, `library_health_snapshots`, `vision_fts` (FTS5 harici içerikli indeks + 3 senkron tetikleyici + Türkçe katlama).
- **Yeni Çekirdek Modüller (CLI entegrasyonu tamamlandı — `WP-4.3` / `WP-4.4`):** `src/local_vlm.py`, `src/sensitive_shield.py`, `src/smart_albums.py`, `src/video_keyframes.py`, `src/backends/` (`base.py`, `local_fs.py`, `takeout_importer.py`).
- **Kaynakça Genişlemesi:** Alan 85–87 (`kaynakca/makaleler/85-...`, `kaynakca/dokumanlar/86-...`, `87-...`).

### Changed
- Seyrek graf üzerinde gruplar arası ortalama kosinüs eşiği, zayıf bağlantılar üzerinden zincirleme birleşmeyi sınırlar.
- Çevrimdışı rapor, görselleri tek tek geçici dosyaya yazıp tamamlandığında atomik olarak yayımlar. Önbellekte karesi olmayan videolar kapakta ve büyük görünümde belirtilir.
- `README.md`, `README.en.md` ve `tests/test_i18n_and_public_packaging.py` canlı kod metrikleriyle (25 CLI komutu, 14 SQLite tablosu, 265 test / 49 dosya, MRL `768`) senkronize edildi.
- `pyproject.toml` bağımlılık sürümleri `requirements.txt` ile eşitlendi; eksik `pytest-asyncio>=0.24.0` dev grubuna eklendi.
- `src/cluster_planner.py` (`I001`) ve `src/clustering.py` (`SIM118` güvenli `dict(v).get(...)`) Ruff bulguları giderildi.

### Removed
- Yanlışlıkla oluşmuş `.github/modernize/` VS Code eklenti artıkları (~18 KB, yerel yol sızıntısı içeren `telemetrySender.path` dahil).
- Dolu klasörlerdeki 4 boş `.gitkeep` dosyası (`kaynakca/*/.gitkeep`).
- `pyproject.toml` içindeki 0 kullanımlı `parquet = ["duckdb>=1.1.0"]` opsiyonel bağımlılığı.

---

## [1.0.0] — 2026-12-13 (Doğrulanmış Git Geçmişi)

### Added
- **4 Aşamalı Yıkıcı-Olmayan Pipeline:** Patchright `batchexecute` RPC istemcisi, `EzkLib` sunucu gürültü indeksi, dHash burst, çevrimdışı GeoNames + `cKDTree`, `sync-people`, 3×3 contact-sheet VLM analizi, ABTT + CSLS + PhotoTOC + Agglomerative/HDBSCAN/FINCH + Cohesion Guard + oturum düzeltmesi.
- **Fotoğraf-Öncelikli Yerel Web Kontrol Paneli (`ui`):** SVG ikonlu arayüz, sabit (sticky) albüm başlıkları, önerilen sonraki adım göstergesi, canlı UTF-8 log akışlı İşlemler sekmesi, `Shift+Tık` toplu taşıma ve `user_feedback` hafızası (`458fb2e`..`af89eb5`).
- **Kaynakça Bilgi Havuzu (`kaynakca/`):** Alan 01–84 araştırmaları (`K-001`–`K-178`), `KATALOG.md`, `ARASTIRMA_KONULARI.md`, `ARASTIRMA_DURUMU.md`, `GELISTIRME_ONERILERI.md`, `KAYNAK_ENVANTERI.md` (`cbe2a48`..`206fb24`).
- **Çevrimdışı CI:** `.github/workflows/ci.yml` üzerinde Python `3.11` & `3.13` (`ubuntu-latest` + `windows-latest`) Ruff + Pytest doğrulaması.
