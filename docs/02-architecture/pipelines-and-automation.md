# Pipeline'lar, Otomasyon ve Entegrasyon Akışları (`pipelines-and-automation.md`)

## TL;DR (AI Hızlı Özet)
Bu belge 4 aşamalı çekirdek fotoğraf düzenleme boru hattını, hibrit VLM/embedding kota geri dönüş (fallback) akışını, Web Kontrol Paneli gece otopilotunu, standart veri ihracat hattını ve GitHub Actions çevrimdışı CI otomasyonunu Mermaid diyagramlarıyla belgeler.
Tüm yazma akışları varsayılan olarak Dry-Run'dır; yalnızca bilinçli `--execute` onayı (Web UI'da 120s tek kullanımlık nonce) ile Google Fotoğraflar'a albüm yazar.

**Bağımlı/İlgili Dosyalar:** [system-architecture.md](system-architecture.md) · [codebase-guide.md](codebase-guide.md) · [performance-and-status.md](performance-and-status.md) · [.github/workflows/ci.yml](../../.github/workflows/ci.yml)

---

## 1. Ana Pipeline Akışı (Faz 0 → Faz 4)

```mermaid
flowchart LR
    F0["Faz 0: init-login\n(Chrome / CDP -> SNlM0e)"]
    F1["Faz 1: sync-albums + scan + geo-enrich\n(Delta RPC, EzkLib, dHash, GeoNames)"]
    F2["Faz 2: analyze\n(Yerel Ön Filtre + 3x3 Contact-Sheet VLM)"]
    F3["Faz 3: plan + ui/preview\n(ABTT+CSLS, PhotoTOC, HDBSCAN/FINCH, HITL)"]
    F4["Faz 4: execute --execute\n(Otomatik Yedek + OXvT9d/E1Cajb + Bisection)"]

    F0 --> F1 --> F2 --> F3
    F3 -- "Web UI Düzeltmeleri (user_feedback)" --> F3
    F3 -- "Bilinçli Onay" --> F4
```

### Aşama Özetleri
- **Faz 0 (`init-login`):** Patchright kalıcı profili veya `--cdp` ile `script[data-id="_gd"]` içinden oturum tokenları (`SNlM0e`, `FdrFJe`) doğrulanır.
- **Faz 1 (`sync-albums`, `scan`, `geo-enrich`, `sync-people`):** Salt-okunur RPC (`Z5xsfc`, `snAcKc`, `lcxiM`, `EWgK9e`, `EzkLib`) ile artımlı tarama yapılır; `=w512-h512-no` thumbnail indirilir, 64-bit dHash burst grupları oluşturulur, E7 koordinatları WGS84'e çevrilir ve çevrimdışı GeoNames + `cKDTree` ile `home_base`/`day_trip`/`domestic_trip`/`international_trip` hesaplanır.
- **Faz 2 (`analyze`):** Yerel ön filtreler (`EzkLib` + dosya adı + UI flatness + Laplacian bulanıklık) API çağrısı yapmadan 6 yardımcı sınıfı ayırır. Kalan temsilciler kronolojik 3×3 contact-sheet halinde VLM'e gönderilir; güven `< 0.65` hücreler tekil doğrulanır ve sonuçlar burst kopyalarına yayılır.
- **Faz 3 (`plan`, `ui`):** Hedef albüm centroid'leri yüklenir, `canonical_album_map` ve `user_feedback` (Rocchio/Tip-Adapter) uygulanır. ABTT + CSLS eşleştirmesi, sınırda Gemma 4 judge, PhotoTOC olay/gezi segmentasyonu, multi-view graf + Agglomerative/HDBSCAN/FINCH, mikro-küme konsolidasyonu, Cohesion Guard, medoid isimlendirme (toponim & tarih yasağı) ve 45 dk/500 m oturum düzeltmesiyle `data/plan.json` + `data/plan_preview.html` üretilir.
- **Faz 4 (`execute --execute`):** Önce zaman damgalı SQLite yedeği (`data/backups/`) alınır. Dondurulmuş veya paylaşılan albümlere yazma engellenir. Yeni albümler `OXvT9d` ile açılır (20.000 öğe sınırında otomatik bölünür), fotoğraflar `E1Cajb` ile 250'şerli partiler + `apply_with_bisection` hata izolasyonu + zarif durdurma checkpoint'iyle eklenir.

---

## 2. Hibrit VLM & Embedding Kota Yönetimi Akışı

```mermaid
flowchart TD
    IN["Analiz / Plan İsteği"] --> PRE{"Yerel Ön Filtre\nveya Cache Hit?"}
    PRE -- "Evet (EzkLib / Blur / UI / Cache)" --> ZERO["0 API Çağrısı"]
    PRE -- "Hayır (VLM Gerekli)" --> V1["gemini-3.5-flash-lite\n(3x3 Contact-Sheet)"]
    V1 -- "HTTP 429 / Günlük Kota" --> V2["Fallback Zinciri:\ngemini-2.5-flash-lite -> 2.5-flash -> gemma-4-31b-it"]
    V2 -- "Yapısal Çıktı & Kısmi Kurtarma" --> SAVE["SQLite vision_analyses + llm_decision_cache"]

    EMB["Embedding Gerekli"] --> EP{"embedding_provider"}
    EP -- "gemini" --> EG["gemini-embedding-001 (MRL 768)\nKota Dolunca --only-cached-embeddings"]
    EP -- "ollama" --> EO["Yerel Ollama (bge-m3)\n0 Bulut Kotası"]
    EP -- "local_tfidf" --> ET["Çevrimdışı TF-IDF\n0 Ağ Çağrısı"]
```

---

## 3. Web Kontrol Paneli Otopilot Akışı (`src/job_runner.py`)

`build_autopilot_steps` fonksiyonu gece/toplu çalıştırma için bağımlılık sırasına göre 8 salt-okunur/dry-run adımı (ve onaylıysa 9. adım olarak `execute`) allowlist üzerinden sırayla yürütür:

1. `sync-albums` → 2. `scan --limit <N> --resume` → 3. `backfill-metadata` → 4. `geo-enrich` → 5. `analyze` → 6. `plan` *(Gemini kotası dolarsa otomatik `local_tfidf` yedeği)* → 7. `audit-albums` → 8. `cleanup` (dry-run) → *(isteğe bağlı, yalnızca açık onay kutusu + 120s nonce ile)* 9. `execute --execute`.

---

## 4. Veri Taşınabilirliği, MCP ve CI/CD Otomasyonu

- **Standart İhracat (`export` & `verify-archive`):** [src/exporters.py](../../src/exporters.py) SQLite verisini PII-temiz olarak ISO 16684-1 `.xmp` sidecar'larına, RFC 7946 `.geojson` seyahat haritasına, RFC 8493 BagIt SHA-256 arşiv paketine veya tek dosyalık SQLite `VACUUM INTO` yedeğine dönüştürür.
- **Salt-Okunur MCP (`mcp`):** Dış AI ajanlarının (Claude Desktop, Cursor vb.) yerel fotoğraf belleğini değiştirmeden sorgulaması için `search_photos`, `list_albums`, `get_library_stats` sunar.
- **Çevrimdışı CI (`.github/workflows/ci.yml`):** `main`/`master` push ve PR olaylarında `ubuntu-latest` + `windows-latest` üzerinde Python `3.11` ve `3.13` matrisinde `ruff check src tests main.py` ve `pytest -v` çalıştırır.
- **Ödeme / SaaS Cron / Web Deploy:** Kod tabanında yoktur (yerel-öncelikli masaüstü/CLI aracıdır; ticari bulut/ödeme otomasyonu gerekirse `[TODO: Faz 2+ ticari mimari]` olarak tasarlanacaktır).
