# STATUS.md — Canlı Proje Durumu ve AI Oturum Hafızası

## TL;DR (AI Hızlı Özet)
Kod tabanı `v1.2.0rc3` aşamasındadır: 45 Python kaynak modülü, 25 CLI komutu, 14 SQLite WAL tablosu (FTS5 dahil), 14 loopback Web UI API ucu, 3 salt-okunur MCP aracı ve 293 çevrimdışı pytest testi aktiftir.
WP-4.3/4.4 CLI ve yerel akışa bağlandı. Windows x64 paketi yerel tarama ve HTTP 200 kontrollerinden geçti. Aday yerel test sertifikası ile imzalandı. Güvenilir yayıncı imzası bekliyor.
Temizlik ve AI-Native kurumsal dokümantasyon mimarisi kurulmuştur; ticari çıkış/şirketleşme bilgileri `[TODO]` olarak işaretlidir.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](AGENTS.md) · [docs/00-agents/00_ORCHESTRATOR_AND_HANDOFF.md](docs/00-agents/00_ORCHESTRATOR_AND_HANDOFF.md) · [docs/02-architecture/performance-and-status.md](docs/02-architecture/performance-and-status.md) · [docs/03-legal-and-compliance/launch-readiness-checklist.md](docs/03-legal-and-compliance/launch-readiness-checklist.md)

- [v1.2 üçüncü tur](docs/02-architecture/round3.md) yerel örneklemde kümeleme karşılaştırmasını ve Chrome bellek ölçümünü kapsar. Büyük önizlemeler JPEG bloklarını ihtiyaç oldukça okur.
- [v1.2 ikinci tur](docs/02-architecture/round2.md) SQLite toplu yazımı, katı kümeleme eşiği ve 100K çevrimdışı panel ölçümlerini kapsar.
- [v1.2 sentetik ölçümleri](docs/02-architecture/scale-validation.md) tamamlandı. 18 koşuda aynı ölçekteki küme üyelikleri korundu. 100K kalite hesabı medyanı 11,128 saniyeden 0,399 saniyeye indi.

- Hesap paneli profil varlığını ve doğrulama zamanını ayrı gösterir. [Profil sıfırlama](docs/02-architecture/codebase-guide.md) yalnızca yönetilen dizini yerel yedeğe taşır. Yedek çerez içerebilir.
- Otopilot eksik planlamada uygulamayı durdurur. Yedek bütünlüğü kontrol edilir. Değerlendirme yanlış birleştirilen ve ayrılan çiftleri sayar.

---

## 1. Oturum Özeti

- **Son Güncelleme:** 2026-12-15
- **Sürüm:** `1.2.0rc3` ([pyproject.toml](pyproject.toml))
- **Çalışma Ağacı Durumu:** Aktif geliştirme (WP-4.x modülleri + kurumsal dokümantasyon mimarisi commit öncesi doğrulama aşamasında)

---

## 2. Tamamlanan Ana Bileşenler

- **Faz 0–4 Uçtan Uca Pipeline:** `init-login`, `sync-albums`, `scan` (delta + `EzkLib` + dHash burst + E7→WGS84), `geo-enrich` (GeoNames + `cKDTree`), `sync-people`, `analyze` (yerel ön filtreler + 3×3 contact-sheet + fallback zinciri + `llm_decision_cache`), `plan` (ABTT + CSLS + Rocchio/Tip feedback + PhotoTOC + Agglomerative/HDBSCAN/FINCH + mikro-küme konsolidasyonu + Cohesion Guard + oturum düzeltmesi), `ui`/`preview`, `execute --execute` (otomatik DB yedeği + bisection + graceful drain).
- **Veri Taşınabilirliği & AI Entegrasyonu:** `export` (ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt, SQLite `VACUUM INTO`), `verify-archive`, `mcp` (salt-okunur 3 araç), `taxonomy.py` (SKOS/IPTC eşleme), `album_rebalancer.py`, `offline_eval.py` (altın-set regresyon kapısı).
- **Güvenlik & Dayanıklılık:** `safety.py` RPC allowlist, prompt-injection spotlighting, OWASP güvenlik başlıkları + CSRF + tek kullanımlık 120s execute nonce, `atomic_io.py`, `logging_utils.py` + `privacy_shield.py` PII redaksiyonu, süreçler arası `data/.pipeline.lock`.
- **Dokümantasyon & Bilgi Havuzu:** `AGENTS.md`, `STATUS.md`, `docs/00-agents/` (8 ajan SOP), `docs/01-product/`, `docs/02-architecture/`, `docs/03-legal-and-compliance/`, `docs/04-ai-context/` ve `kaynakca/` (87 alan, 288 konu, `K-001`–`K-187`, YAML/RAG şablonları).

---

## 3. Yerel akış

[RC3](docs/02-architecture/desktop-rc3.md), [profil başına vektör önbelleğini](docs/02-architecture/scene-review.md#index) ve üç platform paketinde çevrimdışı model dosyalarını içerir.

`plan --fusion` ve paneldeki öneri yenileme işlemi [yerel dizini](docs/02-architecture/scene-review.md#fusion) kullanır. Öneri tek başına yazma eylemi oluşturmaz.

[Yerel sahne incelemesi](docs/02-architecture/scene-review.md) ayrı bir modül olarak kullanılabilir. Ana planı değiştirmez. [Albüm karar modülü](src/album_fusion.py) manuel tercihleri, DINO ve CLIP puanlarını, sahne ve çekim bağlamını birleştirir.

[İçe aktarma](src/backends/ingest.py) → [analiz](src/vision_analyzer.py) → [plan](src/cluster_planner.py) → [albüm seçkisi](src/templates/preview.js). Akıllı albüm JSON çıktısı paneli filtreler. [Masaüstü](desktop.py) ayrı kullanıcı profili kullanır. Örnek komutlar [README](README.md) içinde.

## 4. Kritik Go-Live / Yayın Blocker'ları

- **Teknik:**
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
| Loopback HTTP API Uçları (`preview_report.py`) | **14 uç** | Doğrudan kod taraması |
| SQLite WAL Şeması (`db_schema.py`) | **14 tablo, 11 indeks, 3 FTS5 trigger** | Doğrudan kod taraması |
| Çevrimdışı Test Paketi (`tests/`) | **293 test / 53 dosya** | `pytest -v` |
| Araştırma Bilgi Havuzu (`kaynakca/`) | **87 alan / 288 konu / `K-001`–`K-187`** | `kaynakca/ARASTIRMA_DURUMU.md` |
| Aktif Kullanıcı / GitHub Yıldız / İndirme | `[TODO: Canlı GitHub/telemetri ölçümü yok]` | Manuel güncelleme |
| MRR / ARR / Dönüşüm Oranı / CAC / LTV | `[TODO: Henüz ticari fiyatlandırma/ödeme yok]` | Manuel güncelleme |

---

## 6. Bir Sonraki Oturumun İlk Görevi

1. [Offline CI](.github/workflows/ci.yml) sonuçlarını Ubuntu ve Windows üzerinde Python 3.11 ve 3.13 için doğrula.
2. Salt-okunur pilot sonrası seyrek yöntem için bağımsız etiketli arşivde kalite ölçümünü tekrarla ve farklı RAM bütçelerinde tarayıcı belleğini ölç.
3. `docs/01-product/` ve `docs/03-legal-and-compliance/` içindeki `[TODO: ...]` alanlarını proje sahibinin ticari/kurumsal kararlarına göre doldur.
