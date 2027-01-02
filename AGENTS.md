# AGENTS.md — AI-Native Şirket İşletim Sistemi (Master Router)

## TL;DR (AI Hızlı Özet)
Google Photos AI Organizer; Python 3.11+, SQLite WAL (14 tablo + FTS5), Patchright `batchexecute` RPC, Gemini/Gemma/Ollama VLM-embedding ve yerel loopback (`127.0.0.1`) Web Kontrol Paneli ile çalışan yıkıcı-olmayan tematik albüm düzenleyicisidir.
Her ajan oturuma yalnızca bu dosya + [STATUS.md](STATUS.md) + göreve uygun tek uzman dosyasıyla başlar.
Kod değişikliği sonrası `ruff check src tests main.py` ve `pytest -v` kapısı zorunludur; yıkıcı RPC eklenmesi veya tarih bazlı albüm üretimi kesinlikle yasaktır.

**Bağımlı/İlgili Dosyalar:** [STATUS.md](STATUS.md) · [README.md](README.md) · [docs/README.md](docs/README.md) · [docs/04-ai-context/TOKEN-EFFICIENT-CONTEXT.md](docs/04-ai-context/TOKEN-EFFICIENT-CONTEXT.md) · [docs/04-ai-context/DEVELOPMENT-RULES.md](docs/04-ai-context/DEVELOPMENT-RULES.md)

---

## 1. Proje Özeti

**Google Photos AI Organizer** (`v1.2.0rc3`, MIT Lisansı), Google Fotoğraflar kütüphanelerini tarih klasörleri yerine konu, mekân, seyahat, etkinlik ve sosyal bağlam temalı albümlere ayıran, yerel-öncelikli (local-first), kaldığı yerden devam edebilen (resumable) bir Python CLI (25 komut) + yerel Web Kontrol Paneli (14 API ucu) + salt-okunur MCP sunucusu (3 araç) platformudur. Google Photos Library API'nin 31 Mart 2025 sonrası `photoslibrary.readonly` kısıtına takılmadan, açık Chrome oturumu içinden yalnızca allowlist kapsamındaki RPC çağrılarını çalıştırır ve fotoğraf silme/arşivleme/albümden çıkarma işlemlerini kod seviyesinde kalıcı olarak engeller (`src/safety.py`).

---

## 2. Görev → Dosya Yönlendirme Tablosu (Minimum Token Kuralı)

Bir göreve başlarken tüm repoyu tarama; önce yalnızca satırdaki dosyaları oku:

| Görev Türü | Öncelikle Okunacak Dosyalar | Sorumlu Ajan SOP |
| :--- | :--- | :--- |
| **Oturum Başlangıcı / Görev Devri** | [STATUS.md](STATUS.md), [docs/04-ai-context/TOKEN-EFFICIENT-CONTEXT.md](docs/04-ai-context/TOKEN-EFFICIENT-CONTEXT.md) | [00_ORCHESTRATOR_AND_HANDOFF.md](docs/00-agents/00_ORCHESTRATOR_AND_HANDOFF.md) |
| **Mimari, DB Şeması, RPC, ADR** | [docs/02-architecture/system-architecture.md](docs/02-architecture/system-architecture.md), [docs/02-architecture/adr-log.md](docs/02-architecture/adr-log.md) | [01_CTO_ARCHITECT_AGENT.md](docs/00-agents/01_CTO_ARCHITECT_AGENT.md) |
| **Python / CLI / Pipeline / API Kodu** | [docs/02-architecture/codebase-guide.md](docs/02-architecture/codebase-guide.md), [docs/04-ai-context/DEVELOPMENT-RULES.md](docs/04-ai-context/DEVELOPMENT-RULES.md) | [02_FULLSTACK_DEV_AGENT.md](docs/00-agents/02_FULLSTACK_DEV_AGENT.md) |
| **Web Kontrol Paneli UI/UX & CSS** | [docs/01-product/brand-and-design-system.md](docs/01-product/brand-and-design-system.md), [src/templates/preview.css](src/templates/preview.css) | [03_UI_UX_DESIGN_AGENT.md](docs/00-agents/03_UI_UX_DESIGN_AGENT.md) |
| **Test, Performans, Güvenlik, CI** | [docs/02-architecture/performance-and-status.md](docs/02-architecture/performance-and-status.md), [SECURITY.md](SECURITY.md) | [04_QA_PERFORMANCE_SECURITY_AGENT.md](docs/00-agents/04_QA_PERFORMANCE_SECURITY_AGENT.md) |
| **Ürün, Pazar, Yol Haritası, Büyüme** | [docs/01-product/project-overview.md](docs/01-product/project-overview.md), [docs/01-product/target-audience-and-market.md](docs/01-product/target-audience-and-market.md) | [05_PRODUCT_GROWTH_AGENT.md](docs/00-agents/05_PRODUCT_GROWTH_AGENT.md) |
| **KVKK/GDPR, ToS, Ticarileşme, Hukuk** | [docs/03-legal-and-compliance/data-privacy-and-kvkk.md](docs/03-legal-and-compliance/data-privacy-and-kvkk.md), [docs/03-legal-and-compliance/launch-readiness-checklist.md](docs/03-legal-and-compliance/launch-readiness-checklist.md) | [06_LEGAL_COMPLIANCE_AGENT.md](docs/00-agents/06_LEGAL_COMPLIANCE_AGENT.md) |
| **Araştırma, Makale, RAG Bilgi Havuzu** | [kaynakca/README.md](kaynakca/README.md), [kaynakca/KATALOG.md](kaynakca/KATALOG.md), [kaynakca/GELISTIRME_ONERILERI.md](kaynakca/GELISTIRME_ONERILERI.md) | [07_KNOWLEDGE_CURATOR_AGENT.md](docs/00-agents/07_KNOWLEDGE_CURATOR_AGENT.md) |

---

## 3. AI Personel Yazma Yetki Matrisi

| Ajan Rolü | Birincil Yazma Yetkisi | Veto / Salt-Okunur Alanı |
| :--- | :--- | :--- |
| **Orchestrator (`00`)** | `STATUS.md`, `AGENTS.md`, `CHANGELOG.md`, handoff kartları | Kod yazmaz; çakışma ve kapsamı yönetir |
| **CTO / Architect (`01`)** | `docs/02-architecture/*`, `src/db_schema.py`, `src/models.py`, `src/safety.py` | Yıkıcı RPC ve şema kırıcı göçleri veto eder |
| **Fullstack Dev (`02`)** | `main.py`, `src/**/*.py`, `tests/**/*.py`, `config.yaml` | `docs/03-legal-and-compliance/` ve güvenlik kısıtlarını esnetemez |
| **UI/UX Design (`03`)** | `src/templates/*`, `docs/01-product/brand-and-design-system.md` | Backend RPC/DB güvenlik katmanlarını değiştiremez |
| **QA / Perf / Sec (`04`)** | `tests/**`, `.github/workflows/*`, `SECURITY.md`, `docs/02-architecture/performance-and-status.md` | Kırık test, Ruff hatası veya CSRF/RPC açığında merge veto yetkisi |
| **Product / Growth (`05`)** | `docs/01-product/*`, `README.md`, `README.en.md` | Kodda olmayan metrik/özellik vaat edemez |
| **Legal / Compliance (`06`)** | `docs/03-legal-and-compliance/*`, disclaimer metinleri | PII sızıntısı veya hukuka aykırı iddia tespitinde release veto yetkisi |
| **Knowledge Curator (`07`)** | `kaynakca/**`, `docs/README.md` | Doğrulanmamış/kaynaksız akademik atıf ekleyemez |

---

## 4. Asla İhlal Edilmeyecek Altın Kurallar

1. **Yıkıcı-Olmayan Garanti (`src/safety.py`):** Fotoğraf silme (`XwAOJf`), albümden çıkarma (`ycV3Nd`/`LjmOue`), arşivleme (`w7TP3c`), kilitli klasör veya metadata değiştirme RPC'leri **asla** eklenmez ve allowlist'e alınmaz.
2. **Deterministik Tarih Yasağı:** `"Ocak 2026"`, `"Yaz 2024"`, `"14.05.2024"` gibi tarih/dönem tabanlı yeni albüm üretimi yasaktır (`validate_thematic_album_title`).
3. **Gizlilik Varsayılanı:** `privacy.send_person_names_to_llm: false` varsayılanı bozulmaz; gerçek kişi adları, `.env` anahtarları, cookie/token veya yerel mutlak kullanıcı yolları asla loglara, dokümanlara veya bulut LLM promptlarına yazılmaz.
4. **Loopback-Only Web Güvenliği:** Web Kontrol Paneli yalnızca `127.0.0.1` üzerinde dinler; tüm mutasyon uçları CSRF + Origin/Sec-Fetch-Site korumalıdır; `job_runner.py` keyfi shell komutu çalıştırmaz.
5. **Çevrimdışı Test & Linter Kapısı:** Tüm `pytest` testleri canlı Google hesabı veya API anahtarı olmadan çevrimdışı çalışmalıdır. Her değişiklikte `ruff check` ve `pytest -v` sıfır hatayla geçmelidir.
6. **Progressive Disclosure & Sıfır Halüsinasyon:** Her aktif `.md` dosyası `## TL;DR (AI Hızlı Özet)` ve `**Bağımlı/İlgili Dosyalar:**` ile başlar; kodda olmayan kurumsal/hukuki/finansal bilgiler `[TODO: ...]` olarak bırakılır.

---

## 5. Hızlı Doğrulama Komutları

```powershell
# Linter (0 hata zorunlu)
.\.venv\Scripts\ruff.exe check src tests main.py

# Çevrimdışı test paketi (293 test, 53 dosya)
.\.venv\Scripts\python.exe -m pytest -v

# Sağlık & CLI kontrolü
.\gphotos.cmd doctor
.\gphotos.cmd status
```
