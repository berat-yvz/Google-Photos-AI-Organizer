# Birincil Kaynakça ve 3 Kademeli Güvenilirlik İndeksi (`primary-sources.md`)

## TL;DR (AI Hızlı Özet)
Bu belge projenin çekirdek algoritmalarını, güvenlik standartlarını ve veri taşınabilirliği mimarisini destekleyen en kritik birincil kaynakları 3 kademeli güvenilirlik sınıflandırmasıyla (`tier-1-regulatory`, `tier-2-peer-reviewed`, `tier-3-market`) özetler.
Tam 187 kayıtlık katalog için [KATALOG.md](../KATALOG.md), Alan 76–87'deki 49 doğrulanmış birincil kaynak için [KAYNAK_ENVANTERI.md](../KAYNAK_ENVANTERI.md) kullanılır.

**Bağımlı/İlgili Dosyalar:** [kaynakca/README.md](../README.md) · [kaynakca/KATALOG.md](../KATALOG.md) · [kaynakca/KAYNAK_ENVANTERI.md](../KAYNAK_ENVANTERI.md) · [docs/02-architecture/adr-log.md](../../docs/02-architecture/adr-log.md)

---

## 1. `tier-1-regulatory` — Resmî Standartlar, Güvenlik Rehberleri ve Çekirdek Dokümanlar

| Alan / K-ID | Kurum & Standart / Doküman | Projede Kullanıldığı Modül | Bağlantı |
| :--- | :--- | :--- | :--- |
| **Güvenlik (`K-158`–`K-160`)** | WICG Private Network Access · OWASP CSRF & HTTP Security Headers · MDN `Sec-Fetch-Site` | `src/preview_report.py` | [OWASP CSRF](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| **LLM Güvenliği (`K-166`)** | OWASP GenAI Security Project — *LLM01:2025 Prompt Injection* | `src/vision_analyzer.py`, `tests/test_prompt_injection_defenses.py` | [OWASP LLM01:2025](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) |
| **Veritabanı (`K-161`–`K-163`, `K-185`)** | SQLite Consortium — Query Planning, FTS5 Extension, PRAGMA, ALTER TABLE & Atomic Commit | `src/db_schema.py`, `src/database.py` | [sqlite.org/fts5](https://www.sqlite.org/fts5.html) |
| **Taksonomi & İhracat (`K-180`–`K-181`)** | W3C SKOS Reference · IPTC Photo Metadata Standard (ISO 16684-1 XMP) · RFC 7946 GeoJSON · RFC 8493 BagIt | `src/taxonomy.py`, `src/exporters.py` | [W3C SKOS](https://www.w3.org/TR/skos-reference/) · [IPTC](https://iptc.org/standards/photo-metadata/iptc-standard/) |
| **Günlükleme & I/O (`K-182`–`K-186`)** | OWASP Logging Cheat Sheet · OpenTelemetry Logs Spec · Python Logging Cookbook & `os.replace` | `src/logging_utils.py`, `src/atomic_io.py` | [OWASP Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) |
| **Konum Veri Seti** | GeoNames `cities15000` (CC BY 4.0) | `src/geo_intelligence.py` | [geonames.org](https://www.geonames.org/) |

---

## 2. `tier-2-peer-reviewed` — Hakemli Akademik Temel Kaynaklar

| Alan / K-ID | Yazar (Yıl) & Yayın | Projede Kullanıldığı Modül | Bağlantı |
| :--- | :--- | :--- | :--- |
| **Anizotropi & Hubness (`K-001`–`K-011`)** | ABTT (All-but-the-Top) · CSLS · PhotoTOC (Platt) · FINCH (Sarfraz et al., CVPR 2019) | `src/embeddings.py`, `src/event_segmenter.py`, `src/clustering.py` | [KATALOG.md](../KATALOG.md) |
| **Başlık Sadakati (`K-152`–`K-154`)** | Rohrbach et al. (CHAIR, EMNLP 2018) · Li et al. (POPE, EMNLP 2023) · Jing et al. (FaithScore, EMNLP 2024) · Guan et al. (HallusionBench, CVPR 2024) · Hessel et al. (CLIPScore, EMNLP 2021) | `src/cluster_planner.py`, `src/safety.py` | [arXiv:2311.01477](https://arxiv.org/abs/2311.01477) |
| **Uzun Kuyruk Kümeleme (`K-155`)** | Liu et al. (OLTR, CVPR 2019) · Vaze et al. (GCD, CVPR 2022) · Zhang et al. (P²OT, ICLR 2024) | `src/clustering.py`, `src/cluster_planner.py` | [arXiv:2401.09266](https://arxiv.org/abs/2401.09266) |
| **Değerlendirme (`K-167`–`K-168`)** | Rosenberg & Hirschberg (V-Measure, EMNLP 2007) · Vinh et al. (AMI, JMLR 2010) · von Luxburg (Stability, FnTML 2010) | `src/offline_eval.py`, `tests/test_golden_eval_regression.py` | [JMLR v11/vinh10a](https://jmlr.org/papers/v11/vinh10a.html) |
| **Tekrarlayan Olaylar (`K-170`–`K-172`)** | Bossard et al. (ICCV 2013) · Killick et al. (PELT, JASA 2012) · Truong et al. (2018) | `src/event_segmenter.py` | [arXiv:1101.1438](https://arxiv.org/abs/1101.1438) |
| **Hibrit Yönlendirme & UX (`K-173`–`K-179`)** | Vasu et al. (MobileCLIP, CVPR 2024) · Ding et al. (Hybrid LLM, ICLR 2024) · Amershi et al. (CHI 2019) · Wan et al. (TnT-LLM, KDD 2024) | `src/vision_analyzer.py`, `src/taxonomy.py`, `src/templates/preview.js` | [arXiv:2404.14618](https://arxiv.org/abs/2404.14618) |

---

## 3. `tier-3-market` — Teknik Ön Baskılar ve Uzman UX Yayınları

| Alan / K-ID | Yazar / Kurum (Yıl) | Projede Kullanıldığı Modül | Bağlantı |
| :--- | :--- | :--- | :--- |
| **Prompt Spotlighting (`K-164`–`K-165`)** | Bagdasaryan et al. (2023) · Hines et al. (Microsoft Research, 2024 — Spotlighting) | `src/vision_analyzer.py` | [arXiv:2403.14720](https://arxiv.org/abs/2403.14720) |
| **Küçük VLM & Damıtma (`K-173`, `K-175`)** | Marafioti et al. (SmolVLM, 2025) · Hinton, Vinyals & Dean (2015) | `src/local_vlm.py`, `src/vision_analyzer.py` | [arXiv:2504.05299](https://arxiv.org/abs/2504.05299) |
| **Triyaj UX (`K-176`–`K-177`)** | Nielsen Norman Group (NN/g) — Progressive Disclosure, Simplicity vs Choice, Minimize Cognitive Load | `src/templates/preview.{html,css,js}` | [NN/g Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/) |
