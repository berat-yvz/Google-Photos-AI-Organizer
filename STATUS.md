# STATUS.md — Canlı Proje Durumu ve AI Oturum Hafızası

## TL;DR (AI Hızlı Özet)
Kod tabanı `v1.0.0` aşamasındadır: 41 Python kaynak modülü, 25 CLI komutu, 14 SQLite WAL tablosu (FTS5 dahil), 12 loopback Web UI API ucu, 3 salt-okunur MCP aracı ve 241 çevrimdışı pytest testi aktiftir.
WP-4.3/4.4 CLI ve yerel akışa bağlandı. Windows x64 paketi yerel tarama ve HTTP 200 kontrollerinden geçti. İmzalama ve diğer işletim sistemlerinin doğrulaması bekliyor.
Temizlik ve AI-Native kurumsal dokümantasyon mimarisi kurulmuştur; ticari çıkış/şirketleşme bilgileri `[TODO]` olarak işaretlidir.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](AGENTS.md) · [docs/00-agents/00_ORCHESTRATOR_AND_HANDOFF.md](docs/00-agents/00_ORCHESTRATOR_AND_HANDOFF.md) · [docs/02-architecture/performance-and-status.md](docs/02-architecture/performance-and-status.md) · [docs/03-legal-and-compliance/launch-readiness-checklist.md](docs/03-legal-and-compliance/launch-readiness-checklist.md)

---

## 1. Oturum Özeti

- **Son Güncelleme:** 2026-12-15
- **Sürüm:** `1.0.0` ([pyproject.toml](pyproject.toml))
- **Çalışma Ağacı Durumu:** Aktif geliştirme (WP-4.x modülleri + kurumsal dokümantasyon mimarisi commit öncesi doğrulama aşamasında)

---

## 2. Tamamlanan Ana Bileşenler

- **Faz 0–4 Uçtan Uca Pipeline:** `init-login`, `sync-albums`, `scan` (delta + `EzkLib` + dHash burst + E7→WGS84), `geo-enrich` (GeoNames + `cKDTree`), `sync-people`, `analyze` (yerel ön filtreler + 3×3 contact-sheet + fallback zinciri + `llm_decision_cache`), `plan` (ABTT + CSLS + Rocchio/Tip feedback + PhotoTOC + Agglomerative/HDBSCAN/FINCH + mikro-küme konsolidasyonu + Cohesion Guard + oturum düzeltmesi), `ui`/`preview`, `execute --execute` (otomatik DB yedeği + bisection + graceful drain).
- **Veri Taşınabilirliği & AI Entegrasyonu:** `export` (ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt, SQLite `VACUUM INTO`), `verify-archive`, `mcp` (salt-okunur 3 araç), `taxonomy.py` (SKOS/IPTC eşleme), `album_rebalancer.py`, `offline_eval.py` (altın-set regresyon kapısı).
- **Güvenlik & Dayanıklılık:** `safety.py` RPC allowlist, prompt-injection spotlighting, OWASP güvenlik başlıkları + CSRF + tek kullanımlık 120s execute nonce, `atomic_io.py`, `logging_utils.py` + `privacy_shield.py` PII redaksiyonu, süreçler arası `data/.pipeline.lock`.
- **Dokümantasyon & Bilgi Havuzu:** `AGENTS.md`, `STATUS.md`, `docs/00-agents/` (8 ajan SOP), `docs/01-product/`, `docs/02-architecture/`, `docs/03-legal-and-compliance/`, `docs/04-ai-context/` ve `kaynakca/` (87 alan, 288 konu, `K-001`–`K-187`, YAML/RAG şablonları).

---

## 3. Yerel akış

[İçe aktarma](src/backends/ingest.py) → [analiz](src/vision_analyzer.py) → [plan](src/cluster_planner.py) → [albüm seçkisi](src/templates/preview.js). Akıllı albüm JSON çıktısı paneli filtreler. [Masaüstü](desktop.py) ayrı kullanıcı profili kullanır. Örnek komutlar [README](README.md) içinde.

## 4. Kritik Go-Live / Yayın Blocker'ları

- **Teknik:**
  - [ ] Çalışma ağacındaki bekleyen geliştirme değişikliklerinin atomik/temiz commit'lerle Git geçmişine alınması.
  - [ ] [Paketleri](.github/workflows/desktop.yml) temiz hedef sistemlerde kurup doğrula ve imzala.
- **Ticari & Hukuki (Ticarileştirme hedefleniyorsa):**
  - [ ] Şirketleşme, vergi/e-Fatura, MERSİS/ETBİS/İYS kayıtları (`[TODO: Kurucu kararı]`).
  - [ ] Google Photos resmi olmayan `batchexecute` RPC kullanımının ticari/B2C dağıtım açısından hukuki risk değerlendirmesi (avukat incelemesi + Takeout/Local-FS/Immich resmi-uyumlu arka uç önceliği).
  - [ ] KVKK/GDPR Aydınlatma Metni ve Kullanıcı Sözleşmesi avukat onayı.

---

## 5. Ölçüm Panosu (Canlı Kod Doğrulamalı vs. `[TODO]`)

| Metrik | Değer | Kaynak |
| :--- | :--- | :--- |
| Python Kaynak Modülleri (`main.py` + `src/`) | **41 dosya** | Doğrudan kod taraması |
| Web Kontrol Paneli Şablonları (`src/templates/`) | **3 dosya** | Doğrudan kod taraması |
| CLI Komut Sayısı (`main.py`) | **25 komut** | Doğrudan kod taraması |
| Loopback HTTP API Uçları (`preview_report.py`) | **12 uç** | Doğrudan kod taraması |
| SQLite WAL Şeması (`db_schema.py`) | **14 tablo, 11 indeks, 3 FTS5 trigger** | Doğrudan kod taraması |
| Çevrimdışı Test Paketi (`tests/`) | **241 test / 48 dosya** | `pytest -v` |
| Araştırma Bilgi Havuzu (`kaynakca/`) | **87 alan / 288 konu / `K-001`–`K-187`** | `kaynakca/ARASTIRMA_DURUMU.md` |
| Aktif Kullanıcı / GitHub Yıldız / İndirme | `[TODO: Canlı GitHub/telemetri ölçümü yok]` | Manuel güncelleme |
| MRR / ARR / Dönüşüm Oranı / CAC / LTV | `[TODO: Henüz ticari fiyatlandırma/ödeme yok]` | Manuel güncelleme |

---

## 6. Bir Sonraki Oturumun İlk Görevi

1. Mevcut çalışma ağacındaki değişiklikleri mantıklı commit gruplarına ayırarak (`feat(wp4)`, `docs(architecture)`, `chore(hygiene)`) Git'e kaydet ve CI'ın (`ubuntu-latest` + `windows-latest`, Python `3.11` & `3.13`) yeşil geçtiğini doğrula.
2. Salt-okunur pilot sonrası seyrek yöntem için bağımsız etiketli arşivde kalite ölçümünü tekrarla ve farklı RAM bütçelerinde tarayıcı belleğini ölç.
3. `docs/01-product/` ve `docs/03-legal-and-compliance/` içindeki `[TODO: ...]` alanlarını proje sahibinin ticari/kurumsal kararlarına göre doldur.
