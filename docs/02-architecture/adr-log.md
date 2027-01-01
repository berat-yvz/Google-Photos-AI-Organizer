# Mimari Karar Kayıtları (`adr-log.md`)

## TL;DR (AI Hızlı Özet)
Bu dosya mevcut kod tabanından doğrulanmış **9 gerçek Mimari Karar Kaydını (`ADR-001`–`ADR-009`)** ve yeni kararlar için standart ADR şablonunu içerir.
Her karar doğrudan ilgili kaynak modüllere ve `kaynakca/` bilimsel/teknik dayanaklarına bağlanmıştır; yeni yapısal değişiklikler `01_CTO_ARCHITECT` onayıyla buraya eklenir.

**Bağımlı/İlgili Dosyalar:** [system-architecture.md](system-architecture.md) · [01_CTO_ARCHITECT_AGENT.md](../00-agents/01_CTO_ARCHITECT_AGENT.md) · [src/safety.py](../../src/safety.py) · [kaynakca/KATALOG.md](../../kaynakca/KATALOG.md)

---

## ADR-001: Patchright/CDP İçinden Allowlist `batchexecute` RPC Kullanımı
- **Durum:** Kabul Edildi ve Üretimde (`src/gphotos_rpc.py`, `src/auth_and_scraper.py`, `src/safety.py`)
- **Bağlam:** Google Photos Library API, 31 Mart 2025 sonrası `photoslibrary.readonly` kapsamını kaldırdığı için üçüncü parti uygulamalar mevcut kütüphaneyi okuyamıyor. DOM kaydırma/tıklama otomasyonu ise kırılgan ve yavaş.
- **Karar:** Açık Chrome oturumu (kalıcı Patchright profili veya `--cdp`) içinden `fetch(..., { credentials: 'include' })` ile doğrudan Google Fotoğraflar `batchexecute` RPC uçlarına istek atılır; tüm RPC ID'leri `src/safety.py` katı allowlist'i ile denetlenir.
- **Sonuçlar:** Yüksek hız ve 31 Mart 2025 kısıtını aşma yeteneği kazanıldı. **Risk:** Google protokol değişimi veya ToS riski — uzun vadeli çıkış kapısı olarak `src/backends/` (Local FS, Takeout) ve `src/exporters.py` eklendi.

## ADR-002: Kod Seviyesinde Yıkıcı-Olmayan Garanti ve Deterministik Tarih Yasağı
- **Durum:** Kabul Edildi ve Değişmez Kural (`src/safety.py`, `src/executor.py`)
- **Bağlam:** Kişisel fotoğraf arşivlerinde yanlışlıkla silme, arşivleme veya eski bir etkinlik albümünü bozma kabul edilemez bir kullanıcı güven kaybıdır.
- **Karar:** `FORBIDDEN_RPC_IDS` (`XwAOJf`, `ycV3Nd`, `LjmOue`, `w7TP3c`, `StLnCe`, `Pp2Xxe`, `EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd`) kalıcı olarak engellenir; paylaşılan albümlere yazma varsayılan kapalıdır; tarih/dönem tabanlı albüm adları `validate_thematic_album_title` ile reddedilir; `--execute` öncesi otomatik SQLite yedeği alınır.
- **Sonuçlar:** Sıfır veri kaybı garantisi sağlandı; tüm yeni modüller (Smart Albums, Rebalancer) aynı güvenlik kapısını paylaşır.

## ADR-003: Yerel-Öncelikli Tek Dosyalı SQLite WAL (Şema v4) + Harici İçerikli FTS5
- **Durum:** Kabul Edildi ve Üretimde (`src/db_schema.py`, `src/database.py`)
- **Bağlam:** Ayrı bir PostgreSQL/Redis/Qdrant kurulumu son kullanıcı kurulum sürtünmesini aşırı artırır.
- **Karar:** Tüm durum, embedding blob'ları, geri bildirim hafızası, LLM önbelleği ve FTS5 arama tek `data/organizer.db` SQLite WAL dosyasında tutulur; `PRAGMA user_version` (`CURRENT_SCHEMA_VERSION = 4`) ile hızlı idempotent göç yapılır.
- **Sonuçlar:** Sıfır sunucu kurulumu, kolay yedekleme (`VACUUM INTO`), 200K+ hedefi için 11 bileşik indeks ve Türkçe karakter katlamalı FTS5 arama elde edildi.

## ADR-004: 3×3 Contact-Sheet VLM Analizi + Çoklu Model Fallback Zinciri
- **Durum:** Kabul Edildi ve Üretimde (`src/contact_sheet.py`, `src/vision_analyzer.py`, `config.yaml`)
- **Bağlam:** Fotoğrafları tek tek bulut VLM'e göndermek Free Tier RPM/RPD kotalarını hızla tüketir.
- **Karar:** Yerel ön filtrelerden (`EzkLib`, dosya adı, UI flatness, Laplacian) geçen burst temsilcileri kronolojik 3×3 (`A1..C3`) ızgaralarda birleştirilerek analiz edilir; `gemini-3.5-flash-lite` 429 kotasına ulaşırsa `gemini-2.5-flash-lite` → `gemini-2.5-flash` → `gemma-4-31b-it` zincirine geçilir; güven `< 0.65` hücreler tekil doğrulanır.
- **Sonuçlar:** API çağrı sayısında ~9× tasarruf ve yüksek Free-Tier sürekliliği sağlandı; `spotlight_untrusted_block` ile çapraz hücre prompt-injection riski azaltıldı.

## ADR-005: ABTT + Adaptif CSLS + MRL 768 + Multi-View Kümeleme + Rocchio/Tip HITL
- **Durum:** Kabul Edildi ve Üretimde (`src/embeddings.py`, `src/clustering.py`, `src/event_segmenter.py`, `src/cluster_planner.py`)
- **Bağlam:** Ham kosinüs benzerliği yüksek boyutlu embedding uzayında anizotropi ve hubness ("her şeye benzeyen genel albüm") sorununa yol açar.
- **Karar:** MRL `output_dim: 768` vektörler üzerinde ABTT (`randomized_svd`), adaptif CSLS hubness düzeltmesi, PhotoTOC olay/gezi segmentasyonu, uzak şehirler arası `cannot-link`, `Agglomerative`/`HDBSCAN`/`FINCH`, `Cohesion Guard`, 45 dk/500 m oturum düzeltmesi ve Web UI `user_feedback` tabanlı Rocchio/Tip-Adapter öğrenmesi uygulanır.
- **Sonuçlar:** Daha temiz tematik kümeler, ~4× düşük vektör belleği ve kullanıcı düzeltmelerinden öğrenen planlama elde edildi.

## ADR-006: Sıfır-CDN Çevrimdışı Uyumlu Yerel Web Kontrol Paneli & 4 Katmanlı Güvenlik
- **Durum:** Kabul Edildi ve Üretimde (`src/preview_report.py`, `src/job_runner.py`, `src/templates/`)
- **Bağlam:** Kullanıcıların büyük planları güvenle incelemesi ve CLI komutlarını kolayca yönetmesi gerekir; ancak yerel HTTP sunucuları DNS rebinding ve CSRF risklerine açıktır.
- **Karar:** Python stdlib `ThreadingHTTPServer` yalnızca `127.0.0.1` üzerinde çalışır; harici CDN olmadan tek dosya HTML üretebilir; `Host` allowlist, 4 katmanlı CSRF, 120s execute nonce, CSP nonce, OWASP başlıkları ve allowlist `job_runner.py` zorunlu tutulur.
- **Sonuçlar:** Sıfır ek web framework bağımlılığı, tam çevrimdışı uyumluluk ve yüksek yerel güvenlik sağlandı.

## ADR-007: Çevrimdışı GeoNames (`cKDTree`) ve Anonim Kişi Bağlamı (`PERSON_XX`)
- **Durum:** Kabul Edildi ve Üretimde (`src/geo_intelligence.py`, `src/auth_and_scraper.py`)
- **Bağlam:** Konum koordinatlarını bulut ters-jeokodlama API'lerine veya gerçek kişi isimlerini LLM'lere göndermek gizliliği ve kotayı zedeler.
- **Karar:** E7 mikro-dereceler yerelde WGS84'e çevrilir ve çevrimdışı GeoNames `cities15000` + `SciPy cKDTree` ile çözülür; `sync-people` varsayılan kapalıdır ve açıldığında dahi `privacy.send_person_names_to_llm: false` ile LLM'e yalnızca anonim `PERSON_XX` / `PET_XX` kodları verilir.
- **Sonuçlar:** Sıfır konum API maliyeti ve güçlü varsayılan kişisel gizlilik sağlandı.

## ADR-008: Açık Standart Veri Taşınabilirliği (XMP/GeoJSON/BagIt) ve Salt-Okunur MCP
- **Durum:** Kabul Edildi ve Üretimde (`src/exporters.py`, `src/taxonomy.py`, `src/mcp_server.py`)
- **Bağlam:** Kullanıcıların ürettiği zengin tematik etiketlerin tek platforma kilitlenmemesi ve yerel AI ajanlarıyla güvenle paylaşılabilmesi gerekir.
- **Karar:** ISO 16684-1 XMP (IPTC CV-Term / SKOS hiyerarşili), RFC 7946 GeoJSON, RFC 8493 BagIt ve SQLite `VACUUM INTO` dışa aktarımı ile yalnızca okuma yapan `mcp` sunucusu eklendi.
- **Sonuçlar:** Immich/Lightroom/digiKam uyumluluğu ve kriptografik bütünlük doğrulaması (`verify-archive`) kazanıldı.

## ADR-009: Çevrimdışı Altın-Set Regresyon Kapısı ve Sıfır-Canlı-API CI
- **Durum:** Kabul Edildi ve Üretimde (`src/offline_eval.py`, `tests/`, `.github/workflows/ci.yml`)
- **Bağlam:** Kümeleme ve prompt değişiklikleri canlı API testleri olmadan sessiz kalite düşüşlerine yol açabilir.
- **Karar:** Tüm `pytest` testleri (263 test) tamamen çevrimdışı çalışır; `tests/fixtures/baseline_metrics.json` üzerinden ARI/AMI/V-Measure regresyonu CI'da otomatik doğrulanır.
- **Sonuçlar:** Hızlı, ücretsiz, deterministik Windows + Linux CI güvencesi sağlandı.

---

## Yeni ADR Şablonu

```markdown
## ADR-XXX: [Kısa Karar Başlığı]
- **Durum:** Önerildi | Kabul Edildi | Değiştirildi (ADR-YYY) | Reddedildi
- **Tarih / Sahip:** YYYY-AA-GG / `01_CTO_ARCHITECT`
- **Bağlam:** (Çözülen teknik/ürün problemi ve kısıtlar)
- **Karar:** (Seçilen mimari yaklaşım ve etkilenen modüller)
- **Alternatifler:** (Reddedilen seçenekler ve nedenleri)
- **Sonuçlar & Riskler:** (Artılar, ödünleşimler, izlenecek metrikler)
```
