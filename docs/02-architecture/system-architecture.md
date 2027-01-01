# Sistem Mimarisi ve Veritabanı Tasarımı (`system-architecture.md`)

## TL;DR (AI Hızlı Özet)
Sistem yerel-öncelikli 5 katmandan oluşur: CLI/Web/MCP arayüz katmanı, Faz 0–4 pipeline orkestrasyonu, AI/algoritmik zekâ çekirdeği, `src/safety.py` + OWASP güvenlik bariyeri ve SQLite WAL (Şema v4: 14 tablo, 11 indeks, `vision_fts` + 3 trigger) kalıcılık katmanı.
GPU/PyTorch gerektirmez (Python 3.11+, 4–8 GB RAM); Google Fotoğraflar ile açık Chrome oturumu içinden yalnızca allowlist kapsamındaki `batchexecute` RPC çağrılarıyla konuşur.

**Bağımlı/İlgili Dosyalar:** [codebase-guide.md](codebase-guide.md) · [pipelines-and-automation.md](pipelines-and-automation.md) · [adr-log.md](adr-log.md) · [src/db_schema.py](../../src/db_schema.py) · [SECURITY.md](../../SECURITY.md)

---

## 1. Katmanlı Sistem Mimarisi

```mermaid
flowchart TD
    subgraph UI["Kullanıcı & Ajan Arayüz Katmanı"]
        CLI["CLI: main.py (25 Typer Komutu)"]
        WEB["Yerel Web Kontrol Paneli (127.0.0.1:8765, 14 API Ucu)"]
        MCP["Salt-Okunur MCP Sunucusu (3 Araç)"]
    end

    subgraph SEC["Güvenlik & Eşzamanlılık Bariyeri"]
        SAFE["src/safety.py (RPC Allowlist & Tarih Yasağı)"]
        WEBSEC["Host Allowlist + 4 Katmanlı CSRF + 120s Execute Nonce + OWASP"]
        JOBS["src/job_runner.py (Allowlist Subprocess Koşucu)"]
        PRIV["privacy_shield.py + sensitive_shield.py + logging_utils.py"]
        LOCK["atomic_io.py + data/.pipeline.lock"]
    end

    subgraph PIPE["Pipeline & Zekâ Motoru"]
        P1["Faz 1: auth_and_scraper + gphotos_rpc + geo_intelligence"]
        P2["Faz 2: contact_sheet + vision_analyzer + local_vlm"]
        P3["Faz 3: embeddings + event_segmenter + clustering + cluster_planner"]
        P4["Faz 4: executor + album_rebalancer + album_auditor"]
        PORT["Taşınabilirlik: exporters + taxonomy + backends"]
    end

    subgraph DATA["Yerel Kalıcılık & Dış Servisler"]
        DB[("SQLite WAL: data/organizer.db (14 Tablo + FTS5)")]
        CACHE["data/.cache/ (Thumbnails, Album Samples, GeoNames)"]
        GPHOTOS["Google Photos batchexecute RPC (Patchright / CDP)"]
        LLM["Gemini / Gemma 4 API veya Yerel Ollama / TF-IDF"]
    end

    CLI --> P1 & P2 & P3 & P4 & PORT
    WEB --> WEBSEC --> JOBS --> CLI
    WEB --> DB
    MCP --> DB
    P1 & P4 --> SAFE --> GPHOTOS
    P2 & P3 --> PRIV --> LLM
    P1 & P2 & P3 & P4 & PORT --> LOCK --> DB
    P1 & P2 --> CACHE
```

---

## 2. Doğrulanmış Teknoloji Yığını ve Paket Sürümleri

Aşağıdaki sürümler [pyproject.toml](../../pyproject.toml), [requirements.txt](../../requirements.txt) ve canlı `.venv` ortamından doğrulanmıştır:

| Katman | Paket | Alt Sınır (`pyproject.toml`) | Kurulu Sürüm (`.venv`) | Kullanım Amacı |
| :--- | :--- | :---: | :---: | :--- |
| **Tarayıcı & RPC** | `patchright` | `>=1.64.0` | `1.64.4` | Kalıcı Chrome / CDP oturumu & `batchexecute` RPC |
| **VLM & Embedding** | `google-genai` | `>=1.0.0` | `3.7.0` | Gemini Vision, Gemma 4 metin/judge, `gemini-embedding-001` |
| **Veri & Config** | `pydantic` / `PyYAML` / `python-dotenv` | `>=2.9` / `>=6.0.2` / `>=1.0.1` | `2.14.4` / `6.0.4` / `1.2.4` | Config doğrulama, Structured Outputs, `.env` |
| **Görüntü İşleme** | `Pillow` / `ImageHash` | `>=10.4.0` / `>=4.3.1` | `13.0.0` / `4.3.2` | Contact-sheet A1..C3, Laplacian, UI flatness, 64-bit dHash |
| **Bilimsel & ML** | `numpy` / `scipy` / `scikit-learn` | `>=2.0` / `>=1.14` / `>=1.5` | `2.5.5` / `1.18.1` / `1.9.1` | ABTT (`randomized_svd`), CSLS, `cKDTree`, HDBSCAN/Agglomerative |
| **Dayanıklılık** | `tenacity` | `>=9.0.0` | `9.1.4` | Yeniden deneme & üstel geri çekilme |
| **CLI & Arayüz** | `typer` / `rich` | `>=0.12.5` / `>=13.9.0` | `0.29.3` / `15.0.0` | 25 CLI komutu, ilerleme çubukları ve tablolar |
| **Opsiyonel Ölçek** | `usearch` (`[scale]`) | `>=2.16.0` | Opsiyonel | Büyük kütüphanelerde (`>=5000`) yaklaşık komşu (ANN) |
| **Kalite & Test** | `pytest` / `pytest-asyncio` / `ruff` | `>=8.3` / `>=0.24` / `>=0.8` | `9.2.0` / kurulu / `0.17.6` | 265 çevrimdışı test & statik lint |

---

## 3. Veritabanı Mimarisi (`src/db_schema.py` — SQLite WAL Şema v4)

`data/organizer.db` veritabanı `PRAGMA journal_mode=WAL`, sürüm kapılı göç yöneticisi (`CURRENT_SCHEMA_VERSION = 4`, `PRAGMA user_version`) ile çalışır. Toplam **14 tablo**, **11 indeks** ve **3 FTS5 senkron tetikleyicisi** içerir.

```mermaid
erDiagram
    albums ||--o{ album_photos : "album_media_key"
    photos ||--o| vision_analyses : "media_key"
    photos ||--o| plan_actions : "media_key"
    photos ||--o{ user_feedback : "media_key"
    people_clusters ||--o{ photo_people : "cluster_id"
    vision_analyses ||--o| vision_fts : "FTS5 triggers (ai/ad/au)"

    albums {
        TEXT album_media_key PK
        TEXT title
        INTEGER is_shared
        INTEGER is_thematic_eligible
        BLOB centroid_blob
        INTEGER embedding_dim
    }
    photos {
        TEXT media_key PK
        TEXT dedup_key
        TEXT phash
        TEXT burst_group_id
        INTEGER taken_at_ms
        REAL geo_lat
        REAL geo_lon
        TEXT mobility_state
        TEXT status
    }
    vision_analyses {
        TEXT media_key PK
        TEXT primary_domain
        TEXT theme
        TEXT suggested_album
        INTEGER is_noise
        REAL confidence
        BLOB embedding_blob
        TEXT search_text_folded
    }
    plan_actions {
        INTEGER id PK
        TEXT plan_run_id
        TEXT media_key UK
        TEXT action_type
        TEXT target_album_title
        TEXT execution_status
    }
```

### Tüm 14 Tablonun Özeti
1. **`albums`**: Mevcut kişisel/paylaşılan albümler, `is_thematic_eligible`, zaman aralığı (`start_ts_ms`/`end_ts_ms`) ve önbellekli `centroid_blob`.
2. **`album_photos`**: Albüm ↔ `dedup_key` eşlemesi ve aktif albümlerden seçilen en fazla 5 örnek (`is_sample`, `sample_thumb_path`).
3. **`photos`**: Taranan kütüphane öğeleri (`media_key` ≠ `dedup_key`), dHash/burst, E7→WGS84 GPS, GeoNames şehir/ülke, `mobility_state`, keskinlik, `server_noise_hint` ve durum makinesi (`pending` → `analyzed` → `planned` → `organized` / `skipped_video`).
4. **`vision_analyses`**: VLM etiketleri (`primary_domain`, `social_context`, `activity_label`, `theme`, `tags_json`), gürültü tipi, güven skoru, MRL `embedding_blob` ve Türkçe katlanmış `search_text_folded`.
5. **`plan_actions`**: Faz 3'te üretilen ve Faz 4'te `completed`/`failed` işaretlenen yürütme checkpoint tablosu.
6. **`scan_state`**: Kaldığı yerden devam eden `library_scan_cursor:<source>` ve son senkronizasyon anahtar-değer deposu.
7. **`people_clusters`** & 8. **`photo_people`**: `sync-people` ile indekslenen anonim `PERSON_XX` / `PET_XX` kümeleri ve fotoğraf bağları.
9. **`user_feedback`**: Web Kontrol Paneli kullanıcı düzeltmelerini (taşıma/reddetme) saklayan Rocchio/Tip-Adapter geri bildirim hafızası.
10. **`api_usage_log`**: Faz, işlem, model, token, maliyet, gecikme, yerel yönlendirme ve tasarruf edilen API çağrısı telemetrisi.
11. **`llm_decision_cache`**: Tekrarlayan judge/naming çağrılarını önleyen deterministik LLM karar önbelleği.
12. **`pending_micro_clusters`**: Henüz minimum albüm boyutuna ulaşmamış anı kümeleri için artımlı birikim tamponu.
13. **`library_health_snapshots`**: Kütüphane sağlık skoru, organize olma oranı ve metaveri bütünlüğü geçmişi.
14. **`vision_fts`**: Harici içerikli FTS5 sanal tablosu; `vision_analyses_ai`, `vision_analyses_ad`, `vision_analyses_au` tetikleyicileri ve `fold_turkish_search_text` ile Türkçe karakter duyarlı hızlı tam metin arama sağlar.

*(İndeksler: 11 indeks — `idx_album_photos_dedup_key`, `idx_photos_dedup_key`, `idx_photos_status`, `idx_photos_burst_group`, `idx_photo_people_dedup_key`, `idx_photo_people_cluster_id`, `idx_photos_taken_at`, `idx_photos_pipeline_queue`, `idx_vision_plan_lookup`, `idx_api_usage_created`, `idx_plan_actions_run_status`.)*

---

## 4. Çok Katmanlı Güvenlik Mimarisi

1. **RPC Koruma Katmanı ([src/safety.py](../../src/safety.py)):** İzinli okuma (`lcxiM`, `EzkLib`, `EWgK9e`, `Z5xsfc`, `snAcKc`), izinli yazma (`OXvT9d`, `E1Cajb`, yalnızca `--execute`), varsayılan kapalı paylaşılan yazma (`laUYf`) ve kalıcı engelli 10 yıkıcı RPC (`FORBIDDEN_RPC_IDS`).
2. **Yerel Web Sunucusu Sertleştirmesi ([src/preview_report.py](../../src/preview_report.py)):** Yalnızca `127.0.0.1`, `Host` allowlist (DNS rebinding koruması), `Sec-Fetch-Site` + `Origin` + `Content-Type` + `X-CSRF-Token`, 120s tek kullanımlık `/api/execute-token` nonce, CSP nonce + OWASP başlıkları.
3. **LLM & Gizlilik Savunması:** `spotlight_untrusted_block` prompt-injection sınırlandırması, `matched_existing_album` kapalı-liste doğrulaması, kanıtsız toponim filtresi, `PrivacyRedactionFilter` günlük maskelemesi ve `sensitive_shield.py` bulut öncesi karantina.
4. **Süreç & Dosya Güvenliği:** `job_runner.py` sıkı CLI allowlist'i, `data/.pipeline.lock` süreçler arası yazma kilidi, `atomic_write_text` (`flush` + `fsync` + `os.replace`) ve `--execute` öncesi otomatik SQLite yedeği.
