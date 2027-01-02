# TOKEN-EFFICIENT-CONTEXT.md — Ultra-Sıkıştırılmış Proje Özeti (<1.5K Token)

## TL;DR (AI Hızlı Özet)
Bu belge, herhangi bir yapay zeka ajanının tüm projeyi 1.500 tokendan az bütçeyle eksiksiz kavraması için tek sayfalık sıkıştırılmış mühendislik özetidir.
Ayrıntı gerektiğinde yalnızca ilgili uzman dokümana atlayın; tüm kod tabanını gereksiz yere okumayın.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](../../AGENTS.md) · [STATUS.md](../../STATUS.md) · [MASTER-PROMPT.md](MASTER-PROMPT.md) · [DEVELOPMENT-RULES.md](DEVELOPMENT-RULES.md)

---

## 1. Kimlik ve Kapsam
- **Ad / Sürüm / Lisans:** `google-photos-ai-organizer` `v1.2.0rc3` · MIT · `berat-yvz/Google-Photos-AI-Organizer`
- **Amaç:** Google Fotoğraflar kütüphanelerini tarih klasörleri yerine konu, mekân, seyahat, etkinlik ve kişi/evcil hayvan temalı albümlere ayıran yerel-öncelikli, yıkıcı-olmayan Python CLI + Web Kontrol Paneli + salt-okunur MCP sunucusu.
- **Donanım & Çalışma Ortamı:** Python `>=3.11` (CI: 3.11 & 3.13, Windows + Linux), 4–8 GB RAM, GPU/PyTorch gerekmez.

## 2. Teknoloji Yığını (Canlı Doğrulanmış)
- **Çekirdek:** `patchright 1.64`, `google-genai 3.7`, `pydantic 2.14`, `PyYAML 6.0`, `python-dotenv 1.2`, `pillow 13.0`, `ImageHash 4.3`, `numpy 2.5`, `scipy 1.18`, `scikit-learn 1.9`, `tenacity 9.1`, `typer 0.29`, `rich 15.0`.
- **Opsiyonel / Dev:** `usearch>=2.16` (seyrek büyük ölçekli kümeleme), `pytest 9.2`, `pytest-asyncio`, `ruff 0.17`.
- **Modeller (`config.yaml`):** Vision `gemini-3.5-flash-lite` (fallback: `gemini-2.5-flash-lite`, `gemini-2.5-flash`, `gemma-4-31b-it`; yerel VLM: `gemma4:e4b`), Text/Judge/Naming `gemma-4-31b-it`, Embedding `gemini-embedding-001` (`768` MRL) / `ollama` (`bge-m3`) / `local_tfidf`.

## 3. Mimari Özet & Yüzeyler
- **Kod Ölçeği:** 45 Python kaynak dosyası (`main.py` + `src/`), 3 Web şablonu (`src/templates/preview.{html,css,js}`), 53 test dosyası (**293 çevrimdışı test**), 94 kaynakça belgesi (`kaynakca/`, 87 alan / 288 konu / `K-001`–`K-187`).
- **25 CLI Komutu (`main.py`):** `init-login`, `import-takeout`, `smart-albums`, `scan`, `sync-albums`, `sync-people`, `audit-albums`, `geo-enrich`, `analyze`, `plan`, `preview`, `ui`, `execute`, `status`, `setup`, `compare-plans`, `backfill-metadata`, `backfill-taxonomy`, `cleanup`, `doctor`, `estimate`, `export`, `verify-archive`, `mcp`, `run`.
- **14 Loopback HTTP API Ucu (`127.0.0.1:8765`, `src/preview_report.py`):** `/api/account`, `/api/account/reset`, `/api/status`, `/api/save-plan`, `/api/jobs`, `/api/jobs/run`, `/api/jobs/cancel`, `/api/execute-token`, `/api/search`, `/api/analytics`, `/api/albums-overview`, `/api/albums/eligibility`, `/api/rebalance-analyze`, `/api/rebalance-apply`.
- **3 Salt-Okunur MCP Aracı (`src/mcp_server.py`):** `search_photos`, `list_albums`, `get_library_stats`.
- **14 SQLite WAL Tablosu (`src/db_schema.py`, Şema v4):** `albums`, `album_photos`, `photos`, `vision_analyses`, `plan_actions`, `scan_state`, `people_clusters`, `photo_people`, `user_feedback`, `api_usage_log`, `llm_decision_cache`, `pending_micro_clusters`, `library_health_snapshots`, `vision_fts` (+ 11 indeks, 3 FTS5 trigger, Türkçe karakter katlama).

## 4. Pipeline Özeti (Faz 0 → Faz 4)
1. **Faz 0 (`init-login`):** Patchright kalıcı Chrome profili (`data/.browser_profile`) veya `--cdp` ile `SNlM0e` / `FdrFJe` oturum token doğrulaması.
2. **Faz 1 (`scan` / `sync-albums` / `geo-enrich` / `sync-people`):** Salt-okunur `batchexecute` RPC (`Z5xsfc`, `snAcKc`, `lcxiM`, `EWgK9e`, `EzkLib`), delta albüm senkronu, `=w512-h512-no` thumbnail, 64-bit dHash burst, E7→WGS84 konum tamamlama ve GeoNames `cKDTree` (`home_base`/`day_trip`/`domestic_trip`/`international_trip`).
3. **Faz 2 (`analyze`):** Yerel ön filtreler (EzkLib + dosya adı + UI düzlük + Laplacian bulanıklık), aktif tematik albüm profilleme (R1..R3), kronolojik 3×3 contact-sheet VLM, düşük güven (<0.65) tekil doğrulama, `llm_decision_cache` ve burst yayılımı.
4. **Faz 3 (`plan` / `ui`):** ABTT + CSLS eşleştirme, Gemma 4 sınır doğrulama, PhotoTOC olay/gezi segmentasyonu, multi-view graf + Agglomerative/HDBSCAN/FINCH, mikro-küme konsolidasyonu + `pending_micro_clusters`, Cohesion Guard, medoid başlık üretimi (toponim & sadakat korumalı), 45 dk/500 m oturum düzeltmesi, `user_feedback` (Rocchio/Tip) ve Web Kontrol Paneli incelemesi.
5. **Faz 4 (`execute --execute`):** Otomatik SQLite yedeği, dondurulmuş/paylaşılan albüm koruması, yalnızca `OXvT9d` ve `E1Cajb`, 250'şerli parti + `apply_with_bisection` + zarif durdurma + checkpoint.

## 5. Kırmızı Çizgiler (Sıfır Taviz)
- **Yıkıcı RPC Yasak:** `XwAOJf`, `ycV3Nd`, `LjmOue`, `w7TP3c`, `StLnCe`, `Pp2Xxe`, `EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd` kalıcı engelli (`SafetyViolationError`).
- **Tarih Albümü Yasak:** Ay/yıl/tarih/mevsim ve istisna dışı tekil gün/hafta başlıkları reddedilir.
- **Gizlilik:** `send_person_names_to_llm: false`, PII redaksiyonlu günlükleme, `.env` ve `data/` Git dışı.
- **Web & Process Güvenliği:** Yalnızca `127.0.0.1`, Host allowlist, 4 katmanlı CSRF + 120s execute nonce, OWASP başlıkları, `job_runner.py` allowlist, harici CDN yok.
- WP-4.3/4.4 CLI entegrasyonu tamamlandı. Yerel akış için `run --backend local --root DIR --provider ollama` kullanılır.

## 6. Komutlar
- Lint: `.\.venv\Scripts\ruff.exe check src tests main.py`
- Test: `.\.venv\Scripts\python.exe -m pytest -v`
- Web UI: `.\gphotos.cmd ui` · Durum: `.\gphotos.cmd status` · Sağlık: `.\gphotos.cmd doctor`
