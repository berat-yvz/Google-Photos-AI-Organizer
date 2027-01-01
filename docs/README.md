# docs/ — Google Photos AI Organizer Kurumsal Dokümantasyon Merkezi

## TL;DR (AI Hızlı Özet)
Bu dizin projenin AI-Native işletim sistemi, ürün/tasarım stratejisi, teknik mimari, hukuki/ticari uyum ve minimum tokenlı AI bağlam dosyalarının tek doğruluk kaynağıdır.
Her doküman en fazla 5 satırlık `## TL;DR` özetiyle başlar; tüm teknik gerçekler canlı koddan türetilmiştir ve bilinmeyen kurumsal alanlar `[TODO: ...]` olarak işaretlenmiştir.
Akademik literatür ve araştırma kartları çifte kopya oluşturulmadan [kaynakca/](../kaynakca/README.md) havuzunda tutulur.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](../AGENTS.md) · [STATUS.md](../STATUS.md) · [README.md](../README.md) · [kaynakca/README.md](../kaynakca/README.md)

---

## Dokümantasyon Haritası

### 00 — AI Personel Kadrosu & SOP ([00-agents/](00-agents/00_ORCHESTRATOR_AND_HANDOFF.md))
| Dosya | Rol | Kapsam |
| :--- | :--- | :--- |
| [00_ORCHESTRATOR_AND_HANDOFF.md](00-agents/00_ORCHESTRATOR_AND_HANDOFF.md) | Orchestrator | Görev devir kartı, `STATUS.md` senkronu, çakışma çözümü, token bütçesi |
| [01_CTO_ARCHITECT_AGENT.md](00-agents/01_CTO_ARCHITECT_AGENT.md) | CTO / Chief Architect | Sistem mimarisi, SQLite şeması, RPC/API kontratları, ADR |
| [02_FULLSTACK_DEV_AGENT.md](00-agents/02_FULLSTACK_DEV_AGENT.md) | Fullstack Dev | Python/JS kod standartları, tip güvenliği, i18n, Ruff/Pytest kapısı |
| [03_UI_UX_DESIGN_AGENT.md](00-agents/03_UI_UX_DESIGN_AGENT.md) | UI/UX Design | Tasarım sistemi, WCAG 2.2 AA erişilebilirlik, Light/Dark & responsive |
| [04_QA_PERFORMANCE_SECURITY_AGENT.md](00-agents/04_QA_PERFORMANCE_SECURITY_AGENT.md) | QA / Perf / Sec | Çevrimdışı test otomasyonu, altın-set eval, güvenlik & CI/CD |
| [05_PRODUCT_GROWTH_AGENT.md](00-agents/05_PRODUCT_GROWTH_AGENT.md) | Product & Growth | Ürün vizyonu, personalar, rakip analizi, ticarileşme ve büyüme |
| [06_LEGAL_COMPLIANCE_AGENT.md](00-agents/06_LEGAL_COMPLIANCE_AGENT.md) | Legal & Compliance | KVKK/GDPR, Google ToS riski, tüketici/sözleşme ve AI beyan denetimi |
| [07_KNOWLEDGE_CURATOR_AGENT.md](00-agents/07_KNOWLEDGE_CURATOR_AGENT.md) | Knowledge Curator | `kaynakca/` bilgi havuzu, 3 kademeli kaynak doğrulama, RAG/YAML indeksi |

### 01 — Ürün, Pazar, Tasarım & Kurumsal Sicil
- [project-overview.md](01-product/project-overview.md) — Ürün tanımı, değerleme tezi/hendekler (moat), kod doğrulamalı durum karnesi
- [target-audience-and-market.md](01-product/target-audience-and-market.md) — Hedef kitle personaları, pazar (TAM/SAM/SOM), dürüst rakip analizi, gelir modeli
- [brand-and-design-system.md](01-product/brand-and-design-system.md) — Koddan çıkarılmış HEX/RGBA paleti, tipografi, gölgeler, WCAG AA ve zorunlu UI kuralları
- [competitions-and-grants.md](01-product/competitions-and-grants.md) — Kilometre taşları, yarışma/hibe ve yatırımcı Data Room sicili

### 02 — Teknik Mimari, Kod, Pipeline, Performans & ADR
- [system-architecture.md](02-architecture/system-architecture.md) — Katmanlı mimari Mermaid diyagramı, paket sürümleri, 14 tablolu ERD ve güvenlik katmanları
- [codebase-guide.md](02-architecture/codebase-guide.md) — 25 CLI komutu, 14 HTTP API ucu, 3 MCP aracı ve 41 Python modülü rehberi
- [pipelines-and-automation.md](02-architecture/pipelines-and-automation.md) — Faz 0–4, hibrit VLM/embedding, otopilot, export ve CI akış diyagramları
- [performance-and-status.md](02-architecture/performance-and-status.md) — Önbellek/TTL stratejisi, gözlemlenebilirlik, altın-set eval ve önceliklendirilmiş teknik borçlar
- [Sentetik arşivler](02-architecture/scale-validation.md) — 1K, 10K ve 100K kayıtla 18 ölçüm
- [SQLite ve 100K panel](02-architecture/round2.md) — Toplu yazma, karma temalar ve tarayıcı gecikmeleri
- [Yerel pilot ve Windows paketi](02-architecture/round3.md) — Kümeleme eşikleri, Chrome belleği ve paket doğrulaması
- [adr-log.md](02-architecture/adr-log.md) — Kod tabanından çıkarılmış gerçek Mimari Karar Kayıtları (ADR-001..ADR-009) + şablon

### 03 — Hukuk, Gizlilik & Ticari Çıkış Hazırlığı
- [commercial-launch-guide.md](03-legal-and-compliance/commercial-launch-guide.md) — Şirketleşme, vergi/e-Fatura, MERSİS/ETBİS/İYS/KEP, fikri mülkiyet ve Due Diligence
- [data-privacy-and-kvkk.md](03-legal-and-compliance/data-privacy-and-kvkk.md) — Veri envanteri, özel nitelikli biyometrik/görsel veri rızası, yurt dışı AI aktarımı, silme/dışa aktarma analizi
- [consumer-payment-and-contracts.md](03-legal-and-compliance/consumer-payment-and-contracts.md) — 6502/Mesafeli Satış, dijital cayma istisnası, ödeme kuruluşu aktivasyonu ve B2B SLA/DPA
- [domain-disclaimer-and-regulations.md](03-legal-and-compliance/domain-disclaimer-and-regulations.md) — Google Photos ToS sınırları, AI halüsinasyon/C2PA yasak vs. güvenli ifadeler sözlüğü
- [launch-readiness-checklist.md](03-legal-and-compliance/launch-readiness-checklist.md) — Fazlara ayrılmış Teknik + Hukuki + Ödeme + Operasyonel Go-Live Kontrol Listesi

### 04 — Minimum Tokenlı AI Bağlam Merkezi
- [MASTER-PROMPT.md](04-ai-context/MASTER-PROMPT.md) — Repo erişimli tek satır prompt (~120 token), web sohbet paketi (~1.1K token) ve dosya ekleme matrisi
- [TOKEN-EFFICIENT-CONTEXT.md](04-ai-context/TOKEN-EFFICIENT-CONTEXT.md) — Ultra-sıkıştırılmış (<1.5K token) tam proje özeti
- [DEVELOPMENT-RULES.md](04-ai-context/DEVELOPMENT-RULES.md) — Değişmez altın kurallar ve Anti-Pattern tablosu

### Kaynakça & RAG Bilgi Havuzu (Birleşik)
- [kaynakca/README.md](../kaynakca/README.md) — 87 alan / 288 konu (`K-001`–`K-187`), 3 kademeli kaynak güvenilirlik standardı ve YAML şablonları
