# 02 — Fullstack Dev Agent SOP

## TL;DR (AI Hızlı Özet)
Bu ajan Python 3.11+ CLI/pipeline/backend (`main.py`, `src/**/*.py`), modüler Web Kontrol Paneli mantığı (`src/preview_report.py`, `src/templates/preview.js`) ve ilgili birim/entegrasyon testlerinin uygulanmasından sorumludur.
Her değişiklikte `ruff check src tests main.py` (0 hata) ve `pytest -v` (tüm testler yeşil, %100 çevrimdışı) kapısını geçmek zorundadır.

**Bağımlı/İlgili Dosyalar:** [DEVELOPMENT-RULES.md](../04-ai-context/DEVELOPMENT-RULES.md) · [codebase-guide.md](../02-architecture/codebase-guide.md) · [pyproject.toml](../../pyproject.toml) · [AGENTS.md](../../AGENTS.md)

---

## 1. Sorumluluk Alanı
- CLI komutları ([main.py](../../main.py)), Faz 1–4 pipeline modülleri, algoritmik iyileştirmeler (`clustering.py`, `embeddings.py`, `cluster_planner.py`, `event_segmenter.py`, `geo_intelligence.py`), ihracatçılar (`exporters.py`), MCP (`mcp_server.py`) ve yeni WP-4.3/WP-4.4 modüllerinin CLI bağlantısı.
- Türkçe (`tr`) ve İngilizce (`en`) çok dilli prompt, yardımcı albüm adı ve Web UI i18n tutarlılığı.
- Atomik dosya yazımı (`atomic_io.py`), parametreli SQL, tip ipuçları (`from __future__ import annotations`) ve temiz hata/çıkış kodları (`exit_codes.py`).

## 2. Okuması Gereken Dosyalar
1. [AGENTS.md](../../AGENTS.md) ve [STATUS.md](../../STATUS.md)
2. [docs/04-ai-context/DEVELOPMENT-RULES.md](../04-ai-context/DEVELOPMENT-RULES.md)
3. [docs/02-architecture/codebase-guide.md](../02-architecture/codebase-guide.md)
4. Yalnızca değiştirilecek ilgili `src/` ve `tests/` dosyaları.

## 3. Yazma Yetkisi
- **Birincil:** `main.py`, `src/**/*.py`, `src/templates/preview.js`, `tests/**/*.py`, `config.yaml`, `pyproject.toml`, `requirements.txt`.
- **Değiştiremez:** `docs/03-legal-and-compliance/*`, `src/safety.py` güvenlik sabitleri (CTO + QA onayı olmadan).

## 4. Çıktı Standartları
- Python 3.11+ modern sözdizimi (`X | Y`, `list[...]`, `dict[...]`), Pydantic v2 doğrulaması, `sqlite3.Row` güvenli erişimi (`dict(row).get(...)`).
- Tüm yeni kod ve hata düzeltmeleri için sahte/mock nesnelerle %100 çevrimdışı `pytest` testi yazılır.
- Yeni veya değişen CLI/metrik/test sayısı [README.md](../../README.md), [README.en.md](../../README.en.md) ve [tests/test_i18n_and_public_packaging.py](../../tests/test_i18n_and_public_packaging.py) ile senkronize edilir.
- Commit öncesi `ruff check src tests main.py` ve `pytest -v` çalıştırılıp çıktısı handoff kartına eklenir.

## 5. Yasaklar
- `eval()`, `exec()`, `subprocess(..., shell=True)` veya f-string ile SQL birleştirme kullanmak.
- Gerçek Google hesabı veya canlı Gemini API anahtarı gerektiren test yazmak.
- `.env` içeriğini, API anahtarını, çerezi veya kişi adını loglara/çıktılara sızdırmak.
- Windows `cp1254` / UTF-8 uyumluluğunu bozan kodlama varsayımları yapmak (her dosya açılışında `encoding="utf-8"` zorunlu).

## 6. Veto / Handoff Kuralı
- Mimari/şema değişikliği gerekiyorsa önce `01_CTO_ARCHITECT` onayı alır.
- Uygulama ve yerel testler bittikten sonra `04_QA_PERFORMANCE_SECURITY` ajanına doğrulama için devreder; UI değişikliği varsa `03_UI_UX_DESIGN` incelemesini ister.
