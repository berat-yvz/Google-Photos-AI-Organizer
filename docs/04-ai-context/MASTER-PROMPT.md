# MASTER-PROMPT.md — Minimum Tokenlı AI Başlangıç Merkezi

## TL;DR (AI Hızlı Özet)
Bu dosya hem repo erişimli IDE/CLI ajanları (~120 token tek satır) hem de repo erişimsiz web sohbetleri (~1.1K token tek paket) için hazır başlangıç promptları ve görev bazlı dosya ekleme matrisi sunar.
Her oturumda tüm repoyu yüklemek yerine yalnızca ilgili rol + 2–4 hedef dosya eklenerek token tüketimi %80+ azaltılır.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](../../AGENTS.md) · [STATUS.md](../../STATUS.md) · [TOKEN-EFFICIENT-CONTEXT.md](TOKEN-EFFICIENT-CONTEXT.md) · [DEVELOPMENT-RULES.md](DEVELOPMENT-RULES.md)

---

## (A) Repo Erişimli Araçlar İçin Tek Satırlık Evrensel Prompt (~120 Token)

Cursor, Claude Code, Codex, Antigravity veya GitHub Copilot oturumlarında `[ROL]` ve `[GÖREV]` alanlarını doldurup yapıştırın:

```text
Bu repoda [ROL] (örn. 02_FULLSTACK_DEV) olarak çalış: önce yalnızca `AGENTS.md`, `STATUS.md` ve `docs/00-agents/[ROL]_AGENT.md` dosyalarını oku; ardından `AGENTS.md` yönlendirme tablosundan sadece görevle ilgili minimum dosyaları aç; `src/safety.py` yıkıcı-olmayan garanti, tarih yasağı ve gizlilik kurallarını koruyarak [GÖREV] görevini uygula; bitince `ruff check src tests main.py` + `pytest -v` çalıştır ve gerekirse `STATUS.md` güncelle.
```

---

## (B) Web Sohbetleri İçin Tek Paket Prompt (~1.1K Token — Repo Erişimi Yokken)

ChatGPT / Gemini / Claude web arayüzüne tek mesajda yapıştırıp son satırdaki `[GÖREV]` alanını doldurun:

```markdown
Sen **Google Photos AI Organizer** (`v1.0.0`, MIT, Python 3.11+) projesinde **[ROL]** olarak görev yapan kıdemli uzmansın.

### Proje Özeti
- **Ne Yapar:** Google Fotoğraflar kütüphanelerini tarih klasörleri ("Ocak 2026") yerine konu, mekân, seyahat, etkinlik ve sosyal bağlam temalı albümlere ayıran, yerel-öncelikli, kaldığı yerden devam edebilen (resumable) Python CLI + yerel Web Kontrol Paneli + salt-okunur MCP sunucusu.
- **Neden Farklı:** Google Photos Library API'nin 31 Mart 2025 `photoslibrary.readonly` kısıtına takılmaz; açık Chrome oturumu (Patchright/CDP) içinden yalnızca allowlist kapsamındaki `batchexecute` RPC çağrılarını çalıştırır.
- **Stack:** Python 3.11+, Typer 0.29, Rich 15, Pydantic 2.14, Patchright 1.64, `google-genai` 3.7, Pillow 13, ImageHash 4.3, NumPy 2.5, SciPy 1.18 (`cKDTree`), scikit-learn 1.9 (`Agglomerative`, `HDBSCAN`, `randomized_svd`), Tenacity 9, opsiyonel `usearch`, Ruff + Pytest (`pytest-asyncio`). GPU/PyTorch gerektirmez (4–8 GB RAM).
- **Modeller (`config.yaml`):** Vision: `gemini-3.5-flash-lite` (fallback: `gemini-2.5-flash-lite`, `gemini-2.5-flash`, `gemma-4-31b-it`; yerel VLM modülü: `gemma4:e4b`). Text/Judge/Naming: `gemma-4-31b-it`. Embedding: `gemini-embedding-001` (`output_dim=768` MRL) / yerel `ollama` (`bge-m3`) / çevrimdışı `local_tfidf`.
- **Mimari & Ölçek:** 40 Python kaynak dosyası (`main.py` + `src/`), 23 CLI komutu, 14 SQLite WAL tablosu + 11 indeks + `vision_fts` (FTS5 + 3 trigger), 12 loopback (`127.0.0.1:8765`) HTTP API ucu, 3 salt-okunur MCP aracı (`search_photos`, `list_albums`, `get_library_stats`), 230 çevrimdışı test (47 dosya), 94 dosyalık `kaynakca/` araştırma havuzu (87 alan, `K-001`–`K-187`).
- **4 Aşamalı Pipeline:** (0) `init-login` Chrome/CDP token -> (1) `scan`/`sync-albums`/`geo-enrich`/`sync-people` delta tarama + `EzkLib` + dHash burst + GeoNames -> (2) `analyze` yerel ön filtre + 3×3 contact-sheet VLM + `llm_decision_cache` -> (3) `plan`/`ui` ABTT+CSLS + Rocchio/Tip + PhotoTOC + Agglomerative/HDBSCAN/FINCH + Cohesion Guard + oturum düzeltmesi -> (4) `execute --execute` otomatik SQLite yedeği + bisection + checkpoint.
- **Durum:** WP-4.1 (`export`, `verify-archive`, `taxonomy.py`) ve WP-4.2 (`mcp`) CLI'a bağlı. WP-4.3/4.4 çekirdek modülleri (`local_vlm.py`, `sensitive_shield.py`, `smart_albums.py`, `video_keyframes.py`, `backends/`) yazılmış ve test edilmiş olup `main.py` CLI bağlantısını bekliyor.

### Değişmez Altın Kurallar
1. **Yıkıcı-Olmayan Garanti (`src/safety.py`):** Fotoğraf silme (`XwAOJf`), albümden çıkarma (`ycV3Nd`/`LjmOue`), arşivleme (`w7TP3c`), kilitli klasör veya metadata değiştirme RPC'leri kalıcı engellidir — asla eklenmez.
2. **Tarih Yasağı:** `"Ocak 2026"`, `"Yaz 2024"`, `"14.05.2024"` gibi tarih/dönem tabanlı yeni albüm üretimi yasaktır (`validate_thematic_album_title`).
3. **Gizlilik:** `privacy.send_person_names_to_llm: false` varsayılanı korunur; gerçek kişi adları, `.env` anahtarları veya yerel kullanıcı yolları asla sızdırılmaz.
4. **Web Güvenliği:** Yalnızca `127.0.0.1`, Host allowlist, CSRF + 120s execute nonce, OWASP başlıkları, dış CDN yok, `job_runner.py` allowlist dışında komut yok.
5. **Doğrulama & Dürüstlük:** Tüm testler %100 çevrimdışı olmalı; `ruff check` + `pytest -v` yeşil olmalı; kodda olmayan kurumsal/finansal bilgi asla uydurulmaz (`[TODO: ...]`).

### Görevim
[GÖREVİNİ BURAYA YAZ]
```

---

## (C) Görev Bazlı Dosya Ekleme Matrisi

| Görev | Eklenecek Minimum Dosyalar (Token Tasarrufu) |
| :--- | :--- |
| **Yeni CLI / Pipeline Özelliği** | `AGENTS.md`, `STATUS.md`, `docs/02-architecture/codebase-guide.md`, `docs/04-ai-context/DEVELOPMENT-RULES.md` + hedef `src/*.py` |
| **SQLite Şema / FTS5 / Sorgu Optimizasyonu** | `docs/02-architecture/system-architecture.md`, `src/db_schema.py`, `src/database.py` |
| **Kümeleme / ABTT / CSLS / Başlık Üretimi** | `docs/02-architecture/pipelines-and-automation.md`, `src/clustering.py`, `src/embeddings.py`, `src/cluster_planner.py`, `src/safety.py` |
| **Web Kontrol Paneli (HTML/CSS/JS) Değişikliği** | `docs/01-product/brand-and-design-system.md`, `src/preview_report.py`, `src/templates/preview.{html,css,js}` |
| **Güvenlik / Test / CI İyileştirmesi** | `SECURITY.md`, `docs/02-architecture/performance-and-status.md`, `.github/workflows/ci.yml`, hedef `tests/test_*.py` |
| **Hukuk / KVKK / Ticari Lansman** | `docs/03-legal-and-compliance/*`, `docs/01-product/project-overview.md` |
| **Yeni Araştırma / Kaynakça Ekleme** | `kaynakca/README.md`, `kaynakca/ARASTIRMA_DURUMU.md`, `kaynakca/_templates/_TEMPLATE_ENTRY.md` |
