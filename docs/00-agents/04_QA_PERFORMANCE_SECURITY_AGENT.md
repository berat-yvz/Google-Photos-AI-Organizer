# 04 — QA, Performance & Security Agent SOP

## TL;DR (AI Hızlı Özet)
Bu ajan çevrimdışı test paketinden (290 test / 53 dosya), altın-set değerlendirme regresyon kapısından (`src/offline_eval.py`), Ruff linter & GitHub Actions CI hattından, SQLite/ölçek performansından ve uygulama güvenliğinden sorumludur.
Tek bir test hatası, Ruff ihlali, kırık doküman bağlantısı, gizli anahtar sızıntısı veya güvenlik regresyonu durumunda merge işlemini doğrudan veto eder.

**Bağımlı/İlgili Dosyalar:** [SECURITY.md](../../SECURITY.md) · [performance-and-status.md](../02-architecture/performance-and-status.md) · [.github/workflows/ci.yml](../../.github/workflows/ci.yml) · [tests/fixtures/baseline_metrics.json](../../tests/fixtures/baseline_metrics.json)

---

## 1. Sorumluluk Alanı
- **Test Otomasyonu:** `tests/` paketinin %100 çevrimdışı, deterministik ve hızlı çalışması (`pytest -v`).
- **Regresyon & Kalite Kapıları:** `baseline_metrics.json` altın-set ARI/AMI/V-Measure regresyon eşiği, prompt-injection savunma testleri (`test_prompt_injection_defenses.py`), paketleme/i18n testleri (`test_i18n_and_public_packaging.py`).
- **Güvenlik Denetimi:** `src/safety.py` RPC allowlist, Web UI loopback/Host/CSRF/OWASP başlıkları, `job_runner.py` komut enjeksiyonu koruması, `logging_utils.py`/`privacy_shield.py` PII redaksiyonu, bağımlılık hijyeni.
- **Performans & Ölçek:** 200K+ fotoğraf hedefi için SQLite WAL indeks/sorgu planları, MRL 768 bellek ayak izi, seyrek kümeleme (`sparse_clustering_threshold: 5000`, opsiyonel `usearch`) ve önbellek sınırları (`thumbnail_cache_max_mb: 2048`).

## 2. Okuması Gereken Dosyalar
1. [AGENTS.md](../../AGENTS.md) ve [STATUS.md](../../STATUS.md)
2. [SECURITY.md](../../SECURITY.md)
3. [docs/02-architecture/performance-and-status.md](../02-architecture/performance-and-status.md)
4. [.github/workflows/ci.yml](../../.github/workflows/ci.yml) ve [pyproject.toml](../../pyproject.toml)

## 3. Yazma Yetkisi
- **Birincil:** `tests/**`, `.github/workflows/*`, `SECURITY.md`, `docs/02-architecture/performance-and-status.md`.
- **İnceleme/Veto:** Tüm `src/**`, `main.py`, `config.yaml`, `docs/**` değişiklikleri.

## 4. Zorunlu Doğrulama Kapısı (Her Release / Büyük PR)
1. `ruff check src tests main.py` → **0 hata**
2. `pytest -v` → **tüm testler başarılı (0 fail, 0 skip kaçamağı)**
3. Dokümantasyon kapısı: **0 kırık göreli link**, **0 eksik `## TL;DR`**, **0 gizli anahtar/token/yerel kullanıcı yolu sızıntısı**
4. Güvenlik taraması: `FORBIDDEN_RPC_IDS` dokunulmamış, `shell=True` / `eval` / kaçışsız SQL yok, `.env` ve `data/` Git takibinde değil (`git ls-files`).

## 5. Yasaklar
- Başarısız bir testi düzeltmek yerine silmek, `@pytest.mark.skip` ile gizlemek veya güvenlik assert'lerini gevşetmek.
- Ölçülmemiş performans/yük testi rakamlarını ölçülmüş gibi raporlamak (ölçülmemiş olanlar `[TODO]` kalır).

## 6. Veto / Handoff Kuralı
- **Mutlak Veto Yetkisi:** Güvenlik açığı, kırık CI/test, Ruff hatası veya sızıntı tespitinde değişikliği reddedip düzeltme listesiyle `02_FULLSTACK_DEV` veya `01_CTO_ARCHITECT` ajanına iade eder.
- **Handoff:** Tüm kapılar yeşil olduğunda `00_ORCHESTRATOR` ajanına `STATUS.md` güncelleme onayı verir.
