# Geliştirme Önerileri ve Doküman–Kod Tutarsızlıkları

## TL;DR (AI Hızlı Özet)
Bu belge `kaynakca/` araştırma havuzundan üretilen **60 kaynaklı geliştirme önerisini (`GO-001`–`GO-060`)** ve doküman–kod mutabakat notlarını tutar.
**2026-12-15 Canlı Kod Senkron Notu:** Aşağıdaki tablodaki pek çok `P0`/`P1` öneri (ör. `GO-001/004/005` sadık başlık & toponim kalkanı, `GO-006/008/009` mikro-küme tamponu, `GO-011..014` Web UI güvenlik sertleştirmesi, `GO-016..020` SQLite v4 + FTS5, `GO-021..025` prompt-injection savunması, `GO-026..029` altın-set eval, `GO-047..050` SKOS/IPTC + `exporters.py`, `GO-051..060` JSONL PII redaksiyonu + `atomic_io.py` + lock/drain) çalışma ağacında uygulanıp test edilmiştir; tek tek satır bazlı statü güncellemesi [STATUS.md](../STATUS.md) ve `07_KNOWLEDGE_CURATOR` takibindedir.

**Bağımlı/İlgili Dosyalar:** [kaynakca/README.md](README.md) · [kaynakca/KATALOG.md](KATALOG.md) · [STATUS.md](../STATUS.md) · [docs/02-architecture/performance-and-status.md](../docs/02-architecture/performance-and-status.md)

---

Bu belge, araştırma bilgi veritabanından (`kaynakca/`) üretilen **somut, kaynaklı geliştirme önerilerini (`GO-001`–`GO-060`)** ve kod tabanıyla dokümantasyon arasındaki doğrulanmış tutarsızlıkları tek merkezde toplar.

**Proje Kuralları Uyumu:** Tüm öneriler yıkıcı-olmayan garanti (`src/safety.py`), deterministik tarih/dönem yasağı (`validate_thematic_album_title`), gizlilik varsayılanı (`send_person_names_to_llm: false`), loopback-only Web UI (`127.0.0.1`) ve sıfır canlı API'li `pytest` ilkelerine harfiyen uygundur.

**Son Güncelleme:** 2026-12-13 · **Toplam Kayıtlı Öneri:** 60 (`P0`: 14 · `P1`: 25 · `P2`: 21)

---

## 1. Öneri Kayıtları (`GO-001` – `GO-060`)

| ID | Öneri Adı | Öncelik | İlgili K-ID | Etkilenen Dosya / Modül | Durum |
| :---: | :--- | :---: | :---: | :--- | :---: |
| **GO-001** | Kanıt-Temelli Albüm Başlığı Sadakat Doğrulayıcısı | **P0** | `K-152`, `K-153` | `src/cluster_planner.py` | Önerildi |
| **GO-002** | `ClusterNameProposal` Şemasında Zorunlu Kanıt Atfı (`supporting_tags`) | **P1** | `K-153` | `src/models.py`, `src/cluster_planner.py` | Önerildi |
| **GO-003** | Küme-Özgü Ayırt Edicilik (c-TF-IDF / Specificity) Skoru ve Genel Başlık Reddi | **P1** | `K-154` | `src/cluster_planner.py`, `src/safety.py` | Önerildi |
| **GO-004** | Kanıtsız Toponim (Yer Adı) Halüsinasyon Kalkanı | **P0** | `K-152`, `K-154` | `src/safety.py`, `src/geo_intelligence.py`, `src/cluster_planner.py` | Önerildi |
| **GO-005** | Çok Dilli Başlık Biçim ve Dil Tutarlılığı Kapısı (`validate_album_title_quality`) | **P2** | `K-152`, `K-154` | `src/safety.py`, `src/vision_analyzer.py` | Önerildi |
| **GO-006** | Kuyruk-Farkındalıklı (Tail-Aware) Dinamik Minimum Albüm Boyutu | **P1** | `K-155` | `src/cluster_planner.py`, `config.yaml` | Önerildi |
| **GO-007** | P²OT Esinli Aşamalı Yüksek-Güven İki Geçişli Planlama | **P2** | `K-155`, `K-156` | `src/cluster_planner.py` | Önerildi |
| **GO-008** | Kısıtlı Mikro-Küme → Çatı (Umbrella) Konsolidasyon Katmanı | **P0** | `K-156` | `src/cluster_planner.py`, `src/clustering.py` | Önerildi |
| **GO-009** | `pending_micro_clusters` Artımlı Birikim Tamponu ve Mezuniyet Durumu | **P1** | `K-157` | `src/db_schema.py`, `src/database.py`, `src/cluster_planner.py` | Önerildi |
| **GO-010** | Web Kontrol Paneli'nde "Biriken Anılar" (Accumulating) Rozeti ve Tek-Tık Terfi | **P2** | `K-157` | `src/preview_report.py`, `src/templates/preview.js` | Önerildi |
| **GO-011** | Katı Loopback `Host` Başlığı Allowlist Kapısı (DNS Rebinding Koruması) | **P0** | `K-158` | `src/preview_report.py` | Önerildi |
| **GO-012** | 4 Katmanlı CSRF Kalkanı (`Sec-Fetch-Site` + `Origin` + `Content-Type` + `X-CSRF-Token`) | **P0** | `K-159` | `src/preview_report.py`, `src/templates/preview.js`, `src/templates/preview.html` | Önerildi |
| **GO-013** | `execute --execute` İçin Kısa Ömürlü Tek-Kullanımlık Onay Jetonu | **P1** | `K-159` | `src/job_runner.py`, `src/preview_report.py` | Önerildi |
| **GO-014** | Merkezi OWASP Güvenlik Başlıkları (`CSP`, `nosniff`, `DENY`, `CORP: same-origin`) | **P0** | `K-160` | `src/preview_report.py` | Önerildi |
| **GO-015** | Kalıcı Yerel `ui_audit_log` Yürütme Denetim İzi | **P2** | `K-160` | `src/job_runner.py`, `src/db_schema.py`, `src/maintenance.py` | Önerildi |
| **GO-016** | 200K+ Bileşik / Örtücü İndeks Seti ve `EXPLAIN QUERY PLAN` Testi | **P0** | `K-161` | `src/db_schema.py`, `tests/` | Önerildi |
| **GO-017** | `Database.__init__` / `close` PRAGMA Profili ve `PRAGMA optimize` | **P1** | `K-161` | `src/database.py` | Önerildi |
| **GO-018** | Harici İçerikli (External Content) `vision_fts` ve Tetikleyici Senkronu | **P1** | `K-162` | `src/db_schema.py`, `src/database.py` | Önerildi |
| **GO-019** | `cleanup` / `doctor` İçinde Artımlı FTS5 `merge` ve `integrity-check` | **P2** | `K-162` | `src/maintenance.py` | Önerildi |
| **GO-020** | `PRAGMA user_version` Sürüm Kapılı Göç Yöneticisi (Tam Tarama Önleme) | **P0** | `K-163` | `src/db_schema.py`, `src/database.py` | Önerildi |
| **GO-021** | Contact-Sheet Hücreler Arası Zehirlenme (Cross-Cell Poisoning) Dedektörü | **P0** | `K-164` | `src/vision_analyzer.py` | Önerildi |
| **GO-022** | İndirilen/Mesajlaşma Görselleri İçin Ayrı Contact-Sheet Havuzu (Trust-Tier) | **P1** | `K-164` | `src/vision_analyzer.py`, `src/contact_sheet.py` | Önerildi |
| **GO-023** | `sanitize_hint_text` Sertleştirme ve Spotlighting Delimiting | **P0** | `K-165` | `src/vision_analyzer.py` | Önerildi |
| **GO-024** | `matched_existing_album` Kapalı-Liste (Closed-Set) Zorunluluğu | **P1** | `K-165` | `src/vision_analyzer.py` | Önerildi |
| **GO-025** | Çevrimdışı `test_prompt_injection_defenses.py` Karşıt-Örnek Test Paketi | **P2** | `K-166` | `tests/` | Önerildi |
| **GO-026** | Çok-Senaryolu Çevrimdışı Altın-Set Kıyaslama Paketi (`ARI`/`AMI`/`H`/`C`/`FMI`) | **P0** | `K-167` | `tests/test_phase6_benchmark_and_hygiene.py` | Önerildi |
| **GO-027** | `compare-plans` İçinde `stability_ari` ve `reassignment_rate` Metriği | **P1** | `K-168` | `src/maintenance.py` | Önerildi |
| **GO-028** | Çevrimdışı Sıra-Değişmezlik ve %90→%100 Artımlı Kararlılık CI Testi | **P1** | `K-168` | `tests/` | Önerildi |
| **GO-029** | `baseline_metrics.json` Tabanlı CI Kalite Regresyon Kapısı ($\Delta \le 0.02$) | **P1** | `K-169` | `tests/`, `.github/workflows/ci.yml` | Önerildi |
| **GO-030** | `doctor --eval-offline` Çok-Algoritmalı Kıyaslama Raporu | **P2** | `K-169` | `src/maintenance.py`, `main.py` | Önerildi |
| **GO-031** | `infer_cluster_archetype` İçinde Çok-Yıllı Tekrarlama (`distinct_years`) Özelliği | **P1** | `K-170` | `src/event_segmenter.py` | Önerildi |
| **GO-032** | Yıllık Dairesel Yoğunlaşma ($\bar{R}$) Sinyali ve Geleneksel Etkinlik Birleştirme | **P1** | `K-171` | `src/event_segmenter.py`, `src/clustering.py` | Önerildi |
| **GO-033** | `exclude_narrow_event_albums` Kuralında Çok-Yıllı Koruma (`distinct_years >= 2`) | **P2** | `K-171` | `src/safety.py` | Önerildi |
| **GO-034** | Aylık Kütüphane Profilinde PELT Değişim Noktası Özeti (Taşınma/Evre Sınırı) | **P2** | `K-172` | `src/geo_intelligence.py`, `src/event_segmenter.py` | Önerildi |
| **GO-035** | Tarihsiz Tekrarlayan Tema Çevrimdışı Regresyon Testi | **P2** | `K-172` | `tests/` | Önerildi |
| **GO-036** | İsteğe Bağlı `MobileCLIP-S2` ONNX Sıfır-Token Ön-Sınıflandırıcı Eklentisi | **P1** | `K-173` | `src/vision_analyzer.py`, `config.yaml` | Önerildi |
| **GO-037** | Tam Çevrimdışı Gizlilik Modu İçin `SmolVLM-256M/500M` Adaptörü | **P2** | `K-173` | `src/vision_analyzer.py`, `config.yaml` | Önerildi |
| **GO-038** | Eşik-Ayarlanabilir Hibrit Bulut–Yerel Yönlendirici (`hybrid_router_threshold`) | **P1** | `K-174` | `src/vision_analyzer.py`, `src/database.py` | Önerildi |
| **GO-039** | `vision_analyses` + `user_feedback` Tabanlı CPU Öğrenci Sınıflandırıcı Damıtması | **P1** | `K-175` | `src/vision_analyzer.py`, `src/cluster_planner.py` | Önerildi |
| **GO-040** | Damıtılmış Öğrenci Doğruluk Denetimi (Holdout Shadow Eval `precision >= 0.95`) | **P2** | `K-175` | `src/vision_analyzer.py` | Önerildi |
| **GO-041** | Top-3 Semantik Öneri + Arama Odaklı Albüm Taşıma Seçicisi | **P1** | `K-176` | `src/templates/preview.js`, `src/preview_report.py` | Önerildi |
| **GO-042** | Akıllı Varsayılanlar ve Kart Dışsal Bilişsel Yük Temizliği | **P2** | `K-176` | `src/templates/preview.html`, `src/templates/preview.css` | Önerildi |
| **GO-043** | 3 Adımlı "Hızlı Triyaj" (Staged Focus) Modu (Önce Başlıklar & Düşük Güven) | **P0** | `K-177` | `src/templates/preview.html`, `src/templates/preview.js` | Önerildi |
| **GO-044** | `user_feedback` Öğrenme Geri Bildirim Bandı ve Hızlı Klavye Triyajı (`A`/`X`/`M`) | **P1** | `K-178` | `src/templates/preview.js` | Önerildi |
| **GO-045** | `plan_run_id` Anahtarlı `localStorage` Otomatik Taslak Kurtarma (Auto-Draft) | **P2** | `K-178` | `src/templates/preview.js` | Önerildi |
| **GO-046** | `other` / `hobby_tech` Yığılması İçin TnT-LLM İki Aşamalı Alt-Taksonomi Keşfi | **P1** | `K-179` | `src/vision_analyzer.py`, `src/cluster_planner.py` | Önerildi |
| **GO-047** | SKOS-Uyumlu İsteğe Bağlı `taxonomy.yaml` Kullanıcı Ontolojisi | **P1** | `K-180` | `src/config.py`, `src/models.py` | Önerildi |
| **GO-048** | `altLabel` ve `broader` Destekli Semantik Eşleştirme & Denetim | **P2** | `K-180` | `src/album_auditor.py`, `src/cluster_planner.py` | Önerildi |
| **GO-049** | 13 `PrimaryDomain` → IPTC `CV-Term` / XMP Hiyerarşik Eşleme Tablosu | **P2** | `K-181` | `src/database.py`, `src/maintenance.py` | Önerildi |
| **GO-050** | Çevrimdışı SKOS Bütünlük Doğrulayıcısı (Döngü / S14 / Tarih Yasağı) | **P2** | `K-181` | `src/maintenance.py`, `tests/` | Önerildi |
| **GO-051** | Standart Kütüphane Tabanlı Merkezi JSONL Günlükleyici (`src/logging_utils.py`) | **P1** | `K-182` | `src/executor.py`, `main.py` | Önerildi |
| **GO-052** | Merkezi `PrivacyRedactionFilter` (`logging.Filter` — PII/Token/E-posta Maskeleme) | **P0** | `K-183` | `src/executor.py`, `src/vision_analyzer.py`, `src/gphotos_rpc.py` | Önerildi |
| **GO-053** | `contextvars` Tabanlı `run_id` / `phase` Korelasyon Kimliği | **P2** | `K-183` | `main.py`, `src/job_runner.py` | Önerildi |
| **GO-054** | `RotatingFileHandler` + `gzip` Arşivleme ve 30 Günlük `cleanup` Saklama | **P1** | `K-184` | `src/executor.py`, `src/maintenance.py` | Önerildi |
| **GO-055** | Sıfır-Dış-Ağ Yerel Performans Telemetrisi Özeti (`status --verbose`) | **P2** | `K-184` | `main.py`, `src/database.py` | Önerildi |
| **GO-056** | Çapraz-Platform Süreçler Arası Yazma Kilidi (`data/.pipeline.lock`) | **P0** | `K-185` | `main.py`, `src/job_runner.py`, `src/executor.py` | Önerildi |
| **GO-057** | Yazma İşlemlerinde `BEGIN IMMEDIATE` Bağlam Yöneticisi | **P1** | `K-185` | `src/database.py` | Önerildi |
| **GO-058** | `atomic_write_text`: `flush` + `os.fsync` + Windows `PermissionError` Retry | **P1** | `K-186` | `src/preview_report.py`, `src/album_auditor.py`, `src/cluster_planner.py` | Önerildi |
| **GO-059** | Faz 4 Zarif Durdurma (Graceful Shutdown Drain) ve Parti Checkpoint'i | **P1** | `K-187` | `src/executor.py` | Önerildi |
| **GO-060** | `doctor` İçinde Hot-WAL / Yarım Kalmış Checkpoint ve Lock Denetimi | **P2** | `K-187` | `src/maintenance.py` | Önerildi |

---

### Detaylı Öneri Kartları

#### `GO-001` — Kanıt-Temelli Albüm Başlığı Sadakat Doğrulayıcısı (`P0`)
- **Çözdüğü Problem:** `name_umbrella_clusters` çıktısında LLM dil önseli kaynaklı nesne/etkinlik halüsinasyonları.
- **Kullanıcıya Faydası:** Albüm başlıkları yalnızca kümede gerçekten bulunan görsel kanıtlara dayanır; manuel başlık düzeltme ihtiyacı azalır.
- **Bilimsel/Teknik Dayanak:** CHAIR (EMNLP 2018), POPE (EMNLP 2023), FaithScore (Findings of EMNLP 2024) (`K-152`, `K-153`).
- **Gerekli Veri:** Küme üyelerinin yerel `tags_json`, `visual_summary`, `activity_label`, `geo_city`, `location_name` sütunları.
- **Algoritma / Teknoloji:** NFKD normalizasyonu + stop-word temizliği + kanıt havuzu örtüşme oranı (ve isteğe bağlı yerel `embedding_blob` kosinüs doğrulaması).
- **Etkilenen Dosya/Modül:** `src/cluster_planner.py` (`name_umbrella_clusters`).
- **Riskler:** Eş anlamlı/üst kavram (hypernym) başlıkların yanlış reddi — düşük eşikli semantik benzerlik yedeği ile azaltılır.

#### `GO-002` — `ClusterNameProposal` Şemasında Zorunlu Kanıt Atfı (`P1`)
- **Çözdüğü Problem:** LLM'in başlığı hangi küme verisine dayanarak ürettiğinin izlenememesi.
- **Kullanıcıya Faydası:** Şeffaf ve denetlenebilir albüm önerileri.
- **Bilimsel/Teknik Dayanak:** FaithScore atomik olgu çıkarımı (`K-153`).
- **Gerekli Veri:** Mevcut `cluster_briefs` JSON yükü.
- **Algoritma / Teknoloji:** Pydantic şema genişletmesi (`supporting_tags: list[str]`) + deterministik kanıt doğrulaması.
- **Etkilenen Dosya/Modül:** `src/models.py` (`ClusterNameProposal`), `src/cluster_planner.py`.
- **Riskler:** Minimal token artışı (~10–20 çıktı tokenı/küme).

#### `GO-003` — Küme-Özgü Ayırt Edicilik (c-TF-IDF / Specificity) Skoru (`P1`)
- **Çözdüğü Problem:** Aşırı genel veya birbirine aşırı benzeyen çatı başlıkların üretilmesi.
- **Kullanıcıya Faydası:** Her albümün net ve ayırt edilebilir bir başlığa sahip olması.
- **Bilimsel/Teknik Dayanak:** CLIPScore ve bilgi içeriği / ayırt edicilik marjı (`K-154`).
- **Gerekli Veri:** Küme centroid vektörleri ve `GENERIC_SUGGESTED_TITLES_SET` / `CATCHALL_ALBUM_TITLES_SET`.
- **Algoritma / Teknoloji:** Centroid ayırt edicilik marjı ($\text{sim}(t, c_i) - \max_{j \neq i}\text{sim}(t, c_j)$) + c-TF-IDF terim seçimi.
- **Etkilenen Dosya/Modül:** `src/cluster_planner.py`, `src/safety.py`.
- **Riskler:** Çok benzer iki gezide marjın düşük çıkması — `geo_city` önceliğiyle dengelenir.

#### `GO-004` — Kanıtsız Toponim (Yer Adı) Halüsinasyon Kalkanı (`P0`)
- **Çözdüğü Problem:** VLM'in GPS verisi olmadan sahil/mimari görselinden yanlış şehir/ülke adı (ör. "Santorini", "Bodrum") uydurması.
- **Kullanıcıya Faydası:** Yanlış şehir/ülke etiketli seyahat albümlerinin tamamen önlenmesi.
- **Bilimsel/Teknik Dayanak:** HallusionBench (CVPR 2024) ve POPE (EMNLP 2023) (`K-152`, `K-154`).
- **Gerekli Veri:** `OfflineGeoResolver` şehir sözlüğü ve kümenin `geo_city` / `geo_country_name` / `location_name` sütunları.
- **Algoritma / Teknoloji:** Sözlük tabanlı toponim taraması + ≥%20 küme kanıtı eşiği.
- **Etkilenen Dosya/Modül:** `src/safety.py`, `src/geo_intelligence.py`, `src/cluster_planner.py`.
- **Riskler:** Şehir adıyla eşsesli ortak isimler (ör. "Batman", "Nice") — küçük/büyük harf ve `mobility_state` bağlamıyla filtrelenir.

#### `GO-005` — Çok Dilli Başlık Biçim ve Dil Tutarlılığı Kapısı (`P2`)
- **Çözdüğü Problem:** `vision.language: "tr"` modunda İngilizce başlık sızıntısı veya aşırı uzun/tutarsız başlıklar.
- **Kullanıcıya Faydası:** Tekdüze, temiz ve dil tutarlı albüm listesi.
- **Bilimsel/Teknik Dayanak:** Deterministik son-doğrulama kapısı (`K-152`, `K-154`).
- **Gerekli Veri:** `config.vision.language` ve mevcut albüm başlık listesi.
- **Algoritma / Teknoloji:** Kelime sayısı (2–6), NFKD + RapidFuzz yakın-çakışma kontrolü ve dil tutarlılık sezgisi.
- **Etkilenen Dosya/Modül:** `src/safety.py`, `src/vision_analyzer.py`.
- **Riskler:** Özel markalı/İngilizce yerleşik etkinlik adları — allowlist ile korunur.

#### `GO-006` — Kuyruk-Farkındalıklı (Tail-Aware) Dinamik Minimum Albüm Boyutu (`P1`)
- **Çözdüğü Problem:** Sıkı ve yüksek saflıklı 18–34 fotoğraflık tematik kümelerin sabit `min_album_size: 35` duvarı yüzünden `unassigned_review` havuzuna düşmesi.
- **Kullanıcıya Faydası:** Daha yüksek albüm kapsama oranı (coverage) ve daha az manuel triyaj.
- **Bilimsel/Teknik Dayanak:** OLTR (CVPR 2019), GCD (CVPR 2022), P²OT (ICLR 2024) (`K-155`).
- **Gerekli Veri:** Küme iç tutarlılığı (`cohesion_score`), `primary_domain`, `activity_label`.
- **Algoritma / Teknoloji:** `cohesion >= min_cohesion + 0.12` koşuluna bağlı uyarlanabilir alt sınır.
- **Etkilenen Dosya/Modül:** `src/cluster_planner.py` (`_cluster_min_size_for`), `config.yaml`.
- **Riskler:** Eşiğin fazla gevşemesi albüm sayısını artırabilir — sıkı cohesion koşuluyla sınırlandırılır.

#### `GO-007` — P²OT Esinli Aşamalı Yüksek-Güven İki Geçişli Planlama (`P2`)
- **Çözdüğü Problem:** Büyük (head) albümlerin kuyruk (tail) sınır örneklerini kendisine çekmesi (frequency bias).
- **Kullanıcıya Faydası:** Küçük tematik albümlerin daha yüksek doğrulukla korunması.
- **Bilimsel/Teknik Dayanak:** P²OT (ICLR 2024) ve ROLSSL (2024) (`K-155`, `K-156`).
- **Gerekli Veri:** `stage3_vectors`, `album_abtt_centroids`, CSLS skorları.
- **Algoritma / Teknoloji:** Yüksek güvenli çekirdek sabitleme + ikinci geçişte frekans-dengeli skorlama.
- **Etkilenen Dosya/Modül:** `src/cluster_planner.py`.
- **Riskler:** Küçük kütüphanelerde (<500 foto) ek karmaşıklık — yalnızca `N >= 1000` için aktif edilir.

#### `GO-008` — Kısıtlı Mikro-Küme → Çatı (Umbrella) Konsolidasyon Katmanı (`P0`)
- **Çözdüğü Problem:** 5–12 fotoğraflık uyumlu mikro-kümelerin (`M_i`) mevcut albümlere uymadığı için tek tek `unassigned_review` havuzunda dağılması.
- **Kullanıcıya Faydası:** İlgili küçük anılar (ör. 3 ayrı kafe ziyareti) tek bir tutarlı tematik çatı albümünde birleşir.
- **Bilimsel/Teknik Dayanak:** BIRCH iki aşamalı mikro-küme konsolidasyonu (`K-156`).
- **Gerekli Veri:** Yetim `micro_clusters` centroid'leri, `primary_domain`, `cannot_link` matrisi.
- **Algoritma / Teknoloji:** Aynı `primary_domain` + `cannot_link` korumalı agglomerative birleştirme + `apply_cohesion_guard` doğrulaması.
- **Etkilenen Dosya/Modül:** `src/cluster_planner.py`, `src/clustering.py`.
- **Riskler:** Farklı şehir gezilerinin karışması — `enable_cannot_link_trips` sert kısıtıyla engellenir.

#### `GO-009` — `pending_micro_clusters` Artımlı Birikim Tamponu (`P1`)
- **Çözdüğü Problem:** Parti parti (`scan --limit 200 --resume`) taramalarda henüz eşiğe ulaşmamış mikro-kümelerin her turda yeniden yetim kalması.
- **Kullanıcıya Faydası:** Mikro-kümeler turlar arasında birikir ve eşiğe ulaştığında otomatik albüme mezun olur.
- **Bilimsel/Teknik Dayanak:** BIRCH `partial_fit` artımlı CF özeti (`K-157`).
- **Gerekli Veri:** `media_key` listesi, `centroid_blob`, `archetype`, `plan_run_id`.
- **Algoritma / Teknoloji:** SQLite `pending_micro_clusters` tablosu (idempotent migrasyon) ve artımlı centroid birleştirme.
- **Etkilenen Dosya/Modül:** `src/db_schema.py`, `src/database.py`, `src/cluster_planner.py`.
- **Riskler:** Eskiyen mikro-kümelerin birikmesi — TTL / eski run temizliği (`cleanup`) ile yönetilir.

#### `GO-010` — Web Kontrol Paneli'nde "Biriken Anılar" (Accumulating) Görünümü (`P2`)
- **Çözdüğü Problem:** `unassigned_review` içinde gerçek aykırı karelerle eşiğe yaklaşan mikro-kümelerin karışık görünmesi.
- **Kullanıcıya Faydası:** Kullanıcı "9/12 foto" rozetini görüp isterse tek tıkla albüme terfi ettirebilir.
- **Bilimsel/Teknik Dayanak:** Artımlı HITL triyaj UX (`K-157`).
- **Gerekli Veri:** `plan.json` içindeki `accumulating_micro_clusters` bölümü.
- **Algoritma / Teknoloji:** Vanilla JS filtre/rozet + `user_feedback` kaydı.
- **Etkilenen Dosya/Modül:** `src/preview_report.py`, `src/templates/preview.js`.
- **Riskler:** Arayüz kalabalığı — varsayılan olarak daraltılabilir alt bölüm olarak sunulur.

#### `GO-011` — Katı Loopback `Host` Başlığı Allowlist Kapısı (`P0`)
- **Çözdüğü Problem:** `src/preview_report.py` HTTP sunucusunun DNS Rebinding saldırılarına (`Host: evil.example:8765`) karşı korumasız olması.
- **Kullanıcıya Faydası:** Harici zararlı sitelerin yerel fotoğraf önizlemelerini okuması ve API'yi çağırması engellenir.
- **Bilimsel/Teknik Dayanak:** WICG Private Network Access (§5.3–5.4) (`K-158`).
- **Gerekli Veri:** HTTP `Host` başlığı ve `server.server_address[1]` (`bound_port`).
- **Algoritma / Teknoloji:** Sabit allowlist (`127.0.0.1:<port>`, `localhost:<port>`, `[::1]:<port>`) → uyumsuzsa `403 Forbidden`.
- **Etkilenen Dosya/Modül:** `src/preview_report.py` (`PreviewRequestHandler`).
- **Riskler:** Yok; yalnızca loopback üzerinde çalışır ve mevcut `pytest` testleriyle uyumludur.

#### `GO-012` — 4 Katmanlı CSRF Kalkanı (`P0`)
- **Çözdüğü Problem:** `POST /api/jobs/run` (`execute --execute`, `cleanup --execute`) ve `/api/save-plan` uç noktalarının `Content-Type: text/plain` + `mode: "no-cors"` Simple Request CSRF saldırısına açık olması.
- **Kullanıcıya Faydası:** Kullanıcının ziyaret ettiği harici bir web sayfası yerel kontrol paneli üzerinden Google Fotoğraflar'a yazma veya plan değiştirme tetikleyemez.
- **Bilimsel/Teknik Dayanak:** OWASP CSRF Prevention Cheat Sheet, W3C Fetch Metadata (`Sec-Fetch-Site`), MDN (`K-159`).
- **Gerekli Veri:** `Sec-Fetch-Site`, `Origin`, `Content-Type`, oturum içi `X-CSRF-Token`.
- **Algoritma / Teknoloji:** `secrets.token_urlsafe(32)` + `hmac.compare_digest` + `403`/`415` reddi.
- **Etkilenen Dosya/Modül:** `src/preview_report.py`, `src/templates/preview.js`, `src/templates/preview.html`.
- **Riskler:** Eski veya harici test istemcileri — `tests/` içindeki mevcut `urllib` testleri `X-CSRF-Token` ve `Content-Type: application/json` gönderecek şekilde güncellenir.

#### `GO-013` — `execute --execute` İçin Kısa Ömürlü Tek-Kullanımlık Onay Jetonu (`P1`)
- **Çözdüğü Problem:** `options.confirmed = true` boole değerinin tekrar oynatılabilir (replayable) olması.
- **Kullanıcıya Faydası:** Google Fotoğraflar'a yazma adımı yalnızca aktif `plan_run_id` için tek seferlik kullanıcı onayıyla çalışır.
- **Bilimsel/Teknik Dayanak:** OWASP User Interaction-Based CSRF Defense (`K-159`).
- **Gerekli Veri:** `plan_run_id`, zaman damgası, sunucu içi HMAC/nonce.
- **Algoritma / Teknoloji:** 120 saniye ömürlü tek-kullanımlık onay jetonu (`consume_execute_nonce`).
- **Etkilenen Dosya/Modül:** `src/job_runner.py`, `src/preview_report.py`.
- **Riskler:** Süresi dolan jetonda kullanıcıdan onay kutusunu yeniden işaretlemesi istenir.

#### `GO-014` — Merkezi OWASP Güvenlik Başlıkları (`P0`)
- **Çözdüğü Problem:** `PreviewRequestHandler` yanıtlarında `CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `Cross-Origin-Resource-Policy` ve `Referrer-Policy` başlıklarının bulunmaması.
- **Kullanıcıya Faydası:** Clickjacking, MIME sniffing ve harici sitelerin yerel thumbnail önizlemelerini `<img>` ile yüklemesi engellenir.
- **Bilimsel/Teknik Dayanak:** OWASP HTTP Security Response Headers Cheat Sheet (`K-160`).
- **Gerekli Veri:** Statik/dinamik yanıt türleri (HTML, JSON, görsel).
- **Algoritma / Teknoloji:** `_send_security_headers()` yardımcı metodu + HTML için `nonce` tabanlı CSP.
- **Etkilenen Dosya/Modül:** `src/preview_report.py`.
- **Riskler:** Inline event handler varsa CSP ihlali — `preview.js` zaten harici/ayrı şablon olarak gömülüdür; `nonce` ile temiz çalışır.

#### `GO-015` — Kalıcı Yerel `ui_audit_log` Yürütme Denetim İzi (`P2`)
- **Çözdüğü Problem:** `BackgroundJobManager` iş geçmişinin sunucu kapanınca bellekten silinmesi.
- **Kullanıcıya Faydası:** Hangi işlemin ne zaman yapıldığını ve çıkış kodunu sonradan `doctor` üzerinden denetleme imkânı.
- **Bilimsel/Teknik Dayanak:** Yerel denetlenebilirlik ve olay müdahale prensipleri (`K-160`).
- **Gerekli Veri:** `job_id`, `action`, `sanitized_args`, `started_at`, `finished_at`, `exit_code`.
- **Algoritma / Teknoloji:** SQLite `ui_audit_log` tablosu (PII ve token içermez).
- **Etkilenen Dosya/Modül:** `src/job_runner.py`, `src/db_schema.py`, `src/maintenance.py`.
- **Riskler:** Düşük; satır sayısı sınırlı (ör. son 500 kayıt).

#### `GO-016` — 200K+ Bileşik / Örtücü İndeks Seti ve `EXPLAIN QUERY PLAN` Testi (`P0`)
- **Çözdüğü Problem:** 50K–200K+ satırlı `photos`, `vision_analyses` ve `api_usage_log` tablolarında tam tablo taramaları ve geçici sıralamalar.
- **Kullanıcıya Faydası:** Büyük kütüphanelerde `analyze`, `plan`, `status` ve Web Kontrol Paneli yanıtları milisaniye düzeyinde kalır.
- **Bilimsel/Teknik Dayanak:** SQLite Query Planner §1.7 & §2.3–3.2 (`K-161`).
- **Gerekli Veri:** Mevcut SQLite tabloları (`photos`, `vision_analyses`, `api_usage_log`, `plan_actions`).
- **Algoritma / Teknoloji:** 4 bileşik/örtücü B-tree indeksi + `pytest` `EXPLAIN QUERY PLAN` doğrulaması.
- **Etkilenen Dosya/Modül:** `src/db_schema.py`, `tests/`.
- **Riskler:** Minimal disk artışı (~%5–8); toplu yazmalarda WAL altında ihmal edilebilir maliyet.

#### `GO-017` — `Database.__init__` / `close` PRAGMA Profili ve `PRAGMA optimize` (`P1`)
- **Çözdüğü Problem:** Eksik `busy_timeout`, `temp_store=MEMORY` ve güncel olmayan sorgu planlayıcı istatistikleri.
- **Kullanıcıya Faydası:** Eşzamanlı Web UI + CLI erişiminde `database is locked` hatası önlenir ve sorgu planları güncel kalır.
- **Bilimsel/Teknik Dayanak:** SQLite PRAGMA dokümantasyonu (SQLite 3.46.0+ `PRAGMA optimize`) (`K-161`).
- **Gerekli Veri:** Yerel SQLite bağlantısı.
- **Algoritma / Teknoloji:** `busy_timeout=30000`, `temp_store=MEMORY`, `cache_size=-32000`, `close()` içinde `PRAGMA optimize;`.
- **Etkilenen Dosya/Modül:** `src/database.py`.
- **Riskler:** Yok; salt bağlantı düzeyinde standart SQLite ayarlarıdır.

#### `GO-018` — Harici İçerikli `vision_fts` ve Tetikleyici Senkronu (`P1`)
- **Çözdüğü Problem:** Metin kopyalamadan yüksek hızlı Türkçe/İngilizce tam-metin araması yapılamaması.
- **Kullanıcıya Faydası:** 200K fotoğrafta disk şişmeden milisaniyelik BM25 arama.
- **Bilimsel/Teknik Dayanak:** SQLite FTS5 §4.4 External Content Tables (`K-162`).
- **Gerekli Veri:** `vision_analyses` metin sütunları.
- **Algoritma / Teknoloji:** `fts5(content='vision_analyses', tokenize='unicode61 remove_diacritics 2')` + `AFTER INSERT/UPDATE/DELETE` tetikleyicileri.
- **Etkilenen Dosya/Modül:** `src/db_schema.py`, `src/database.py`.
- **Riskler:** Tetikleyici dışı ham SQL güncellemelerinde desenkronizasyon — `integrity-check` ile denetlenir.

#### `GO-019` — Artımlı FTS5 `merge` ve `integrity-check` Bakımı (`P2`)
- **Çözdüğü Problem:** Tam FTS5 `optimize` işleminin büyük veritabanlarında uzun bloklamalara yol açması.
- **Kullanıcıya Faydası:** Arka planda kesintisiz ve sağlıklı tam-metin indeksi.
- **Bilimsel/Teknik Dayanak:** SQLite FTS5 §6.8–6.9 (`merge` komutu) (`K-162`).
- **Gerekli Veri:** `vision_fts` sanal tablosu.
- **Algoritma / Teknoloji:** Artımlı `merge` (`-N` / `N`) ve `integrity-check`.
- **Etkilenen Dosya/Modül:** `src/maintenance.py`.
- **Riskler:** Düşük; yalnızca `cleanup`/`doctor` sırasında çalışır.

#### `GO-020` — `PRAGMA user_version` Sürüm Kapılı Göç Yöneticisi (`P0`)
- **Çözdüğü Problem:** `apply_schema_migrations` içindeki iki `UPDATE photos` sorgusunun her `Database(...)` açılışında (her `GET /api/status` dahil) tam tablo taraması yapması.
- **Kullanıcıya Faydası:** 200K fotoğrafta bağlantı açılış süresi saniyelerden `<1 ms`'ye düşer, WAL yazma kilidi yarışı biter.
- **Bilimsel/Teknik Dayanak:** SQLite `PRAGMA user_version` ve `ALTER TABLE` §8 12 adımlı göç (`K-163`).
- **Gerekli Veri:** `PRAGMA user_version` tamsayısı.
- **Algoritma / Teknoloji:** Sürüm kapısı + gelecekteki yapısal göçler için otomatik yedek + `PRAGMA foreign_key_check`.
- **Etkilenen Dosya/Modül:** `src/db_schema.py`, `src/database.py`.
- **Riskler:** Eski veritabanlarının ilk kez açılışında 1 kerelik göç — idempotent olduğundan güvenlidir.

#### `GO-021` — Contact-Sheet Hücreler Arası Zehirlenme Dedektörü (`P0`)
- **Çözdüğü Problem:** 3×3 contact-sheet içindeki tek bir zehirli görselin diğer 8 masum fotoğrafın etiketini/özetini manipüle etmesi.
- **Kullanıcıya Faydası:** Harici/WhatsApp görselleri kişisel fotoğraf albümlerinin etiketlerini bozamaz.
- **Bilimsel/Teknik Dayanak:** Bagdasaryan vd. (2023), FigStep (AAAI 2025 Oral), OWASP LLM01:2025 (`K-164`).
- **Gerekli Veri:** `GridCellAnalysis` yanıtları ve hücre `dHash` Hamming mesafeleri.
- **Algoritma / Teknoloji:** Yüksek `dHash` farkına rağmen ≥5 hücrede tekrarlı metin çökmesi tespiti + izole tekil yeniden analiz.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`.
- **Riskler:** Gerçekten çok benzer 5+ karede yanlış alarm — `dHash` mesafe koşuluyla önlenir.

#### `GO-022` — Güvenilmez Medya İçin Ayrı Contact-Sheet Havuzu (`P1`)
- **Çözdüğü Problem:** WhatsApp/indirilen görsellerin kamera orijinalleriyle aynı VLM bağlamını paylaşması.
- **Kullanıcıya Faydası:** Kişisel kamera anıları harici görsellerden tamamen yalıtılır.
- **Bilimsel/Teknik Dayanak:** OWASP LLM01:2025 Trust Boundary Isolation (`K-164`).
- **Gerekli Veri:** `photos.source_hint` (`camera_original` vs diğerleri).
- **Algoritma / Teknoloji:** Contact-sheet gruplamasında `trust_tier` bölümlemesi.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`, `src/contact_sheet.py`.
- **Riskler:** Son yarı-dolu batch'te 1 ekstra API çağrısı (ihmal edilebilir).

#### `GO-023` — `sanitize_hint_text` Sertleştirme ve Spotlighting Delimiting (`P0`)
- **Çözdüğü Problem:** Dosya adı ve `description` içindeki yeni satır/rol taklidi metinlerinin prompt enjeksiyonuna yol açması.
- **Kullanıcıya Faydası:** Güvenilmez metaveriler VLM'in sistem talimatlarını geçersiz kılamaz.
- **Bilimsel/Teknik Dayanak:** Hines vd. (2024) Spotlighting (>%50 → <%2 saldırı başarısı) (`K-165`).
- **Gerekli Veri:** `file_name`, `description`, `location_name`, `existing_albums`.
- **Algoritma / Teknoloji:** Kontrol karakteri temizliği + 120 karakter sınırı + tek-oturumluk XML/JSON veri sınırları.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`.
- **Riskler:** Yok; görev başarımı kaybı ihmal edilebilir düzeydedir.

#### `GO-024` — `matched_existing_album` Kapalı-Liste Zorunluluğu (`P1`)
- **Çözdüğü Problem:** Enjeksiyon veya halüsinasyonla katalogda olmayan bir `matched_existing_album` adının döndürülmesi.
- **Kullanıcıya Faydası:** Mevcut albüm eşleştirmeleri yalnızca gerçek ve uygun albümlerle sınırlı kalır.
- **Bilimsel/Teknik Dayanak:** OWASP LLM01:2025 çıktı doğrulama (`K-165`).
- **Gerekli Veri:** `existing_albums` başlık kümesi.
- **Algoritma / Teknoloji:** Deterministik `casefold()` üyelik kontrolü (yoksa `None`).
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`.
- **Riskler:** Yok.

#### `GO-025` — Çevrimdışı Karşıt-Örnek Prompt Enjeksiyon Test Paketi (`P2`)
- **Çözdüğü Problem:** Enjeksiyon savunmalarının kod değişikliklerinde sessizce regresyona uğraması.
- **Kullanıcıya Faydası:** CI'da her PR'da otomatik güvenlik doğrulaması.
- **Bilimsel/Teknik Dayanak:** OWASP LLM01:2025 Önlem #7 (`K-166`).
- **Gerekli Veri:** Sahte/mocked VLM yanıtları ve enjekte edilmiş metaveri örnekleri.
- **Algoritma / Teknoloji:** Çevrimdışı `pytest` birim testleri (sıfır canlı API).
- **Etkilenen Dosya/Modül:** `tests/`.
- **Riskler:** Yok.

#### `GO-026` — Çok-Senaryolu Çevrimdışı Altın-Set Kıyaslama Paketi (`P0`)
- **Çözdüğü Problem:** Mevcut 30 fotoğraflık dengeli sentetik testin uzun-kuyruk, yüksek boyutlu anizotropi ve eksik GPS senaryolarını temsil edememesi ve şans-düzeltmesiz NMI kullanması.
- **Kullanıcıya Faydası:** Algoritma ve eşik değişikliklerinin gerçek kütüphane profillerindeki etkisi nesnel olarak ölçülür.
- **Bilimsel/Teknik Dayanak:** Rosenberg & Hirschberg (2007) V-Measure, Vinh vd. (JMLR 2010) AMI, scikit-learn §2.3.11 (`K-167`).
- **Gerekli Veri:** Deterministik tohumlu (`seed=42`) 4 sentetik profil.
- **Algoritma / Teknoloji:** `ARI`, `AMI`, `Homogeneity`, `Completeness`, `V-Measure(beta=0.5)`, `FMI`, `Coverage`.
- **Etkilenen Dosya/Modül:** `tests/test_phase6_benchmark_and_hygiene.py`.
- **Riskler:** CI süresini <2 sn artırır; tamamen çevrimdışıdır.

#### `GO-027` — `compare-plans` İçinde Kararlılık (`stability_ari`) ve Churn Metriği (`P1`)
- **Çözdüğü Problem:** İki `plan.json` arasındaki yapısal küme kararlılığının sayısal olarak görülememesi.
- **Kullanıcıya Faydası:** Kullanıcı `config.yaml` değişikliğinin mevcut planı ne kadar sarstığını tek komutta görür.
- **Bilimsel/Teknik Dayanak:** von Luxburg (2010) Clustering Stability (`K-168`).
- **Gerekli Veri:** İki `plan.json` dosyasındaki ortak `media_key` atamaları.
- **Algoritma / Teknoloji:** `adjusted_rand_score` + `reassignment_rate`.
- **Etkilenen Dosya/Modül:** `src/maintenance.py` (`compare_plan_files`).
- **Riskler:** Yok; `scikit-learn` zaten yüklüdür.

#### `GO-028` — Sıra-Değişmezlik ve %90→%100 Artımlı Kararlılık CI Testi (`P1`)
- **Çözdüğü Problem:** Girdi sırası değiştiğinde veya yeni fotoğraflar eklendiğinde kümelerin aşırı salınması.
- **Kullanıcıya Faydası:** Haftalık artımlı taramalarda albüm önerileri kararlı kalır.
- **Bilimsel/Teknik Dayanak:** von Luxburg (2010) (`K-168`).
- **Gerekli Veri:** Altın-set profilleri.
- **Algoritma / Teknoloji:** Shuffle `ARI >= 0.95` ve %90→%100 artımlı `ARI >= 0.85` `pytest` doğrulaması.
- **Etkilenen Dosya/Modül:** `tests/`.
- **Riskler:** Düşük; eşikler deterministik tohumla sabitlenir.

#### `GO-029` — `baseline_metrics.json` Tabanlı CI Kalite Regresyon Kapısı (`P1`)
- **Çözdüğü Problem:** Yeni bir iyileştirmenin başka bir profilde sessiz kalite düşüşü yaratması.
- **Kullanıcıya Faydası:** Her sürümde doğrulanmış kümeleme kalitesi tabanı.
- **Bilimsel/Teknik Dayanak:** Çok-metrikli Pareto / alt-sınır regresyon kapısı (`K-169`).
- **Gerekli Veri:** `baseline_metrics.json`.
- **Algoritma / Teknoloji:** `pytest` içinde $\Delta \le 0.02$ sapma kapısı (güvenlik değişmezlerinde sıfır tolerans).
- **Etkilenen Dosya/Modül:** `tests/`, `.github/workflows/ci.yml`.
- **Riskler:** Kasıtlı algoritma değişikliğinde `baseline_metrics.json` güncellemesi gerekir (istenilen davranış).

#### `GO-030` — `doctor --eval-offline` Çok-Algoritmalı Kıyaslama Raporu (`P2`)
- **Çözdüğü Problem:** Geliştiricilerin `agglomerative` / `hdbscan` / `finch` kıyaslamasını tek komutta raporlayamaması.
- **Kullanıcıya Faydası:** Hızlı ve tekrarlanabilir yerel deney akışı.
- **Bilimsel/Teknik Dayanak:** Çevrimdışı değerlendirme standardı (`K-169`).
- **Gerekli Veri:** Çevrimdışı altın-set profilleri.
- **Algoritma / Teknoloji:** Salt-okunur CLI/JSON özet tablosu.
- **Etkilenen Dosya/Modül:** `src/maintenance.py`, `main.py`.
- **Riskler:** Yok.

#### `GO-031` — `infer_cluster_archetype` İçinde Çok-Yıllı Tekrarlama Özelliği (`P1`)
- **Çözdüğü Problem:** Tek seferlik dar etkinliklerle yıllar boyu tekrarlanan tematik etkinliklerin yalnızca `span_days` ile ayırt edilmesi.
- **Kullanıcıya Faydası:** Yıllık tekrarlanan aile/kutlama anıları tutarlı tarihsiz tematik çatıda birleşir.
- **Bilimsel/Teknik Dayanak:** Bossard vd. (ICCV 2013) Stopwatch HMM & PEC (`K-170`).
- **Gerekli Veri:** `taken_at_ms`, `moment_id_by_media`.
- **Algoritma / Teknoloji:** `distinct_years` ve `distinct_moments` arketip sinyalleri.
- **Etkilenen Dosya/Modül:** `src/event_segmenter.py`.
- **Riskler:** Tarihli başlık üretimi riski — `validate_thematic_album_title` ile kesin engellenir.

#### `GO-032` — Yıllık Dairesel Yoğunlaşma ($\bar{R}$) Sinyali (`P1`)
- **Çözdüğü Problem:** Farklı yılların aynı takvim haftasında tekrarlanan kutlamalar arasında zamansal bağ kurulmaması.
- **Kullanıcıya Faydası:** Çok yıllık doğum günleri ve geleneksel kutlamalar parçalanmaz.
- **Bilimsel/Teknik Dayanak:** SciPy `vonmises` dairesel istatistik (`K-171`).
- **Gerekli Veri:** `taken_at_ms`, `PERSON_XX`, `primary_domain`.
- **Algoritma / Teknoloji:** Dairesel açı $\theta_i = 2\pi \cdot \text{doy}_i / 365.25$, $\bar{R}$ ve hafif `recurring_event_boost` (`+0.06`).
- **Etkilenen Dosya/Modül:** `src/event_segmenter.py`, `src/clustering.py`.
- **Riskler:** İlgisiz aynı-hafta fotoğraflarının karışması — yalnızca ortak `PERSON_XX` + `celebration` koşulunda uygulanır.

#### `GO-033` — `exclude_narrow_event_albums` Kuralında Çok-Yıllı Koruma (`P2`)
- **Çözdüğü Problem:** Her yıl güncellenen geleneksel albümlerin tek-olay sanılıp dondurulma riski.
- **Kullanıcıya Faydası:** Geleneksel çatı albümleri yeni yılların fotoğraflarını kabul etmeye devam eder.
- **Bilimsel/Teknik Dayanak:** Dairesel tekrarlama analizi (`K-171`).
- **Gerekli Veri:** `album_photos.taken_at_ms`.
- **Algoritma / Teknoloji:** `distinct_years >= 2` muafiyeti.
- **Etkilenen Dosya/Modül:** `src/safety.py`.
- **Riskler:** Düşük.

#### `GO-034` — Aylık Kütüphane Profilinde PELT Değişim Noktası Özeti (`P2`)
- **Çözdüğü Problem:** Taşınma/yaşam evresi sınırlarının statik ev üssü yarıçapıyla bulanıklaşması.
- **Kullanıcıya Faydası:** Taşınma sonrası yeni şehrin otomatik yeni ev üssü olarak ayrılması.
- **Bilimsel/Teknik Dayanak:** Killick vd. (JASA 2012) PELT $O(N)$ ve Truong vd. (2018) (`K-172`).
- **Gerekli Veri:** `taken_at_ms`, `geo_city`.
- **Algoritma / Teknoloji:** Doğrusal maliyetli değişim noktası tespiti.
- **Etkilenen Dosya/Modül:** `src/geo_intelligence.py`, `src/event_segmenter.py`.
- **Riskler:** Az fotoğraflı (<6 ay) arşivlerde gereksiz bölünme — minimum pencere şartıyla korunur.

#### `GO-035` — Tarihsiz Tekrarlayan Tema Regresyon Testi (`P2`)
- **Çözdüğü Problem:** Tekrarlayan olay birleştirmesinin tarih yasağını ihlal etme riski.
- **Kullanıcıya Faydası:** CI garantili tarihsiz tematik adlandırma.
- **Bilimsel/Teknik Dayanak:** Deterministik güvenlik doğrulaması (`K-172`).
- **Gerekli Veri:** 3 yıllık sentetik kutlama/tatil verisi.
- **Algoritma / Teknoloji:** Çevrimdışı `pytest`.
- **Etkilenen Dosya/Modül:** `tests/`.
- **Riskler:** Yok.

#### `GO-036` — İsteğe Bağlı `MobileCLIP-S2` ONNX Ön-Sınıflandırıcı (`P1`)
- **Çözdüğü Problem:** Kare/4:3 oranlı meme, fiş ve afişlerin sıfır-token filtreden kaçıp bulut VLM kotası harcaması.
- **Kullanıcıya Faydası:** Ücretsiz Gemini kotasında belirgin tasarruf.
- **Bilimsel/Teknik Dayanak:** Vasu vd. (CVPR 2024) MobileCLIP-S2 (2,3× hızlı) (`K-173`).
- **Gerekli Veri:** Yerel thumbnail görselleri.
- **Algoritma / Teknoloji:** Opsiyonel ONNX Runtime sıfır-atış sınıflandırma (`margin >= 0.15`).
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`, `config.yaml`.
- **Riskler:** Varsayılan kurulumu ağırlaştırma — kesinlikle opsiyonel eklenti olarak tutulur.

#### `GO-037` — Tam Çevrimdışı Gizlilik Modu İçin `SmolVLM` Adaptörü (`P2`)
- **Çözdüğü Problem:** Hiçbir görseli buluta göndermek istemeyen 4–8 GB RAM'li kullanıcılar için yerel VLM seçeneği eksikliği.
- **Kullanıcıya Faydası:** `<1 GB` bellek ayak iziyle %100 çevrimdışı görsel sınıflandırma.
- **Bilimsel/Teknik Dayanak:** Marafioti vd. (2025) SmolVLM-256M/500M (`K-173`).
- **Gerekli Veri:** Yerel thumbnail'ler.
- **Algoritma / Teknoloji:** Ollama / llama.cpp / ONNX yerel VLM adaptörü.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`, `config.yaml`.
- **Riskler:** Türkçe nüans kalitesi bulut Gemini'den düşük olabilir — açıkça "çevrimdışı gizlilik modu" olarak konumlanır.

#### `GO-038` — Eşik-Ayarlanabilir Hibrit Bulut–Yerel Yönlendirici (`P1`)
- **Çözdüğü Problem:** Kolay ve karmaşık tüm fotoğrafların aynı bulut VLM kotasından geçmesi.
- **Kullanıcıya Faydası:** Kalite düşmeden bulut API çağrılarında %30–40 tasarruf.
- **Bilimsel/Teknik Dayanak:** Ding vd. (ICLR 2024) Hybrid LLM Query Routing (`K-174`).
- **Gerekli Veri:** Yerel prototip/sınıflandırıcı güven marjı ve `api_usage_log`.
- **Algoritma / Teknoloji:** `vision.hybrid_router_threshold` ile dinamik yerel vs. 3×3 bulut yönlendirmesi.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`, `src/database.py`.
- **Riskler:** Düşük eşikte kalite kaybı — varsayılan muhafazakâr eşik + shadow eval ile korunur.

#### `GO-039` — CPU Öğrenci Sınıflandırıcı Damıtması (`P1`)
- **Çözdüğü Problem:** Kullanıcının kendi tekrarlayan yaşam temalarının (kendi kedisi, iş yeri, sık mekanlar) her seferinde bulut VLM'e sorulması.
- **Kullanıcıya Faydası:** İlk 500+ analizden sonra kullanıcının kütüphanesine özgü sıfır-kotalı yerel tanıma.
- **Bilimsel/Teknik Dayanak:** Hinton, Vinyals & Dean (2015) Knowledge Distillation (`K-175`).
- **Gerekli Veri:** `vision_analyses`, `user_feedback`, `photo_people`, EXIF/GPS öznitelikleri.
- **Algoritma / Teknoloji:** `scikit-learn` L2 doğrusal/prototip öğrenci modeli (CPU'da <2 sn, GPU gereksiz).
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`, `src/cluster_planner.py`.
- **Riskler:** Aşırı uyum (overfitting) — `GO-040` holdout denetimiyle engellenir.

#### `GO-040` — Damıtılmış Öğrenci Holdout Shadow Eval (`P2`)
- **Çözdüğü Problem:** Kişisel öğrenci modelin düşük doğrulukla devreye girmesi.
- **Kullanıcıya Faydası:** Yalnızca kanıtlanmış (`precision >= 0.95`) sınıflarda yerel karar.
- **Bilimsel/Teknik Dayanak:** Kalibre öğretmen–öğrenci doğrulaması (`K-175`).
- **Gerekli Veri:** %20 ayrılmış `vision_analyses` doğrulama dilimi.
- **Algoritma / Teknoloji:** Sınıf-bazlı precision eşiği ve otomatik bulut geri dönüşü.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`.
- **Riskler:** Yok.

#### `GO-041` — Top-3 Semantik Öneri + Arama Odaklı Albüm Taşıma Seçicisi (`P1`)
- **Çözdüğü Problem:** 30+ albümlü kütüphanelerde düz açılır listede hedef albümü aramanın karar yorgunluğu yaratması.
- **Kullanıcıya Faydası:** Fotoğraf taşıma işlemi tek tıkla 3 kat hızlanır.
- **Bilimsel/Teknik Dayanak:** NN/g Simplicity vs. Choice (`K-176`).
- **Gerekli Veri:** `plan.json` aday albüm benzerlikleri.
- **Algoritma / Teknoloji:** Üstte Top-3 öneri + filtreli arama kutusu (vanilla JS).
- **Etkilenen Dosya/Modül:** `src/templates/preview.js`, `src/preview_report.py`.
- **Riskler:** Yok.

#### `GO-042` — Akıllı Varsayılanlar ve Kart Dışsal Bilişsel Yük Temizliği (`P2`)
- **Çözdüğü Problem:** Kart görünümündeki fazla teknik rozet ve metinlerin görsel taramayı yavaşlatması.
- **Kullanıcıya Faydası:** Temiz, fotoğraf-odaklı hızlı görsel tarama.
- **Bilimsel/Teknik Dayanak:** NN/g Minimize Cognitive Load & Progressive Disclosure (`K-176`).
- **Gerekli Veri:** Mevcut kart verileri.
- **Algoritma / Teknoloji:** 2-seviyeli görünüm (kartta yalnızca temel sinyal, Lightbox'ta teknik detay).
- **Etkilenen Dosya/Modül:** `src/templates/preview.html`, `src/templates/preview.css`.
- **Riskler:** Yok.

#### `GO-043` — 3 Adımlı "Hızlı Triyaj" (Staged Focus) Modu (`P0`)
- **Çözdüğü Problem:** 500–2.000 fotoğraflık bir planda tüm albümlerin aynı ağırlıkla sunulmasının karar yorgunluğuna ve hatalı onaylara yol açması.
- **Kullanıcıya Faydası:** İnceleme süresi ~1–2 dakikaya iner; dikkat yalnızca yeni başlıklara ve düşük güvenli %10–20 kareye odaklanır.
- **Bilimsel/Teknik Dayanak:** NN/g Staged Disclosure (`K-177`).
- **Gerekli Veri:** `plan.json` eylem türleri ve `similarity_score`.
- **Algoritma / Teknoloji:** 3 aşamalı rehberli akış (1. Yeni Başlıklar → 2. Düşük Güven/İnceleme → 3. Özet & Kaydet).
- **Etkilenen Dosya/Modül:** `src/templates/preview.html`, `src/templates/preview.js`.
- **Riskler:** İleri kullanıcıların tam görünüme erişimi — tek tıkla "Tüm Görünüm" geçişiyle korunur.

#### `GO-044` — `user_feedback` Öğrenme Bildirimi ve Hızlı Klavye Triyajı (`P1`)
- **Çözdüğü Problem:** Kullanıcının yaptığı düzeltmelerin sonraki turları iyileştirdiğini görememesi ve fare bağımlı yavaş triyaj.
- **Kullanıcıya Faydası:** Şeffaf HITL öğrenme geri bildirimi ve klavyeyle yüksek hızlı inceleme.
- **Bilimsel/Teknik Dayanak:** Amershi vd. (ACM CHI 2019) Guidelines for Human-AI Interaction (`K-178`).
- **Gerekli Veri:** `/api/save-plan` geri bildirim sayısı ve klavye olayları.
- **Algoritma / Teknoloji:** Kayıt sonrası öğrenme bandı + Lightbox `A`/`X`/`M`/`→` kısayolları.
- **Etkilenen Dosya/Modül:** `src/templates/preview.js`.
- **Riskler:** Metin giriş alanlarında kısayol çakışması — `INPUT`/`TEXTAREA` odak kontrolüyle önlenir.

#### `GO-045` — `localStorage` Otomatik Taslak Kurtarma (`P2`)
- **Çözdüğü Problem:** Uzun bir inceleme oturumunda sekme kazara kapanınca kaydedilmemiş düzenlemelerin kaybolması.
- **Kullanıcıya Faydası:** Sıfır emek kaybı ve stressiz çok-oturumlu inceleme.
- **Bilimsel/Teknik Dayanak:** Hata toleranslı HITL oturum sürekliliği (`K-178`).
- **Gerekli Veri:** `plan_run_id` ve yerel düzenleme farkları.
- **Algoritma / Teknoloji:** Yalnızca `127.0.0.1` kökeninde `localStorage` taslak kaydı + geri yükleme/temizleme bandı.
- **Etkilenen Dosya/Modül:** `src/templates/preview.js`.
- **Riskler:** Eski `plan_run_id` taslaklarının çakışması — `plan_run_id` eşleşmesiyle izole edilir.

#### `GO-046` — TnT-LLM İki Aşamalı Alt-Taksonomi Keşfi (`P1`)
- **Çözdüğü Problem:** Kullanıcının kişisel hobilerinin 13 sabit `PrimaryDomain` içinde `other`/`hobby_tech` altında yığılması.
- **Kullanıcıya Faydası:** Kütüphaneye özgü 3–8 alt-kategori önerisi (ör. `3d_printing`, `cycling`).
- **Bilimsel/Teknik Dayanak:** TaxoExpan (2020) ve TnT-LLM (Microsoft Research, 2024) (`K-179`).
- **Gerekli Veri:** `vision_analyses` (`visual_summary`, `tags_json`).
- **Algoritma / Teknoloji:** `gemma-4-31b-it` tek çağrılık alt-taksonomi önerisi + kullanıcı onayı.
- **Etkilenen Dosya/Modül:** `src/vision_analyzer.py`, `src/cluster_planner.py`.
- **Riskler:** Aşırı parçalanma — üst sınır (maks. 8 alt-kavram) ile dengelenir.

#### `GO-047` — SKOS-Uyumlu İsteğe Bağlı `taxonomy.yaml` (`P1`)
- **Çözdüğü Problem:** Kullanıcıların kendi kavram hiyerarşisini ve eş anlamlılarını tanımlayamaması.
- **Kullanıcıya Faydası:** Çekirdek 13 sınıf bozulmadan 2. seviye kişisel ontoloji.
- **Bilimsel/Teknik Dayanak:** W3C SKOS Reference (`prefLabel`, `altLabel`, `broader`, S14) (`K-180`).
- **Gerekli Veri:** Opsiyonel yerel `taxonomy.yaml`.
- **Algoritma / Teknoloji:** Pydantic doğrulamalı SKOS kavram şeması.
- **Etkilenen Dosya/Modül:** `src/config.py`, `src/models.py`.
- **Riskler:** Hatalı kullanıcı YAML'ı — `GO-050` doğrulayıcısıyla engellenir.

#### `GO-048` — `altLabel` ve `broader` Destekli Eşleştirme (`P2`)
- **Çözdüğü Problem:** Eş anlamlı/alt kavramlı mevcut albümlerin düz başlık eşleşmesinde kaçması.
- **Kullanıcıya Faydası:** Daha isabetli mevcut albüm eşleştirmesi ve `audit-albums` tekilleştirme.
- **Bilimsel/Teknik Dayanak:** W3C SKOS §5 & §8 (`K-180`).
- **Gerekli Veri:** `taxonomy.yaml` + `albums.title`.
- **Algoritma / Teknoloji:** Eş anlamlı genişletmeli eşleştirme.
- **Etkilenen Dosya/Modül:** `src/album_auditor.py`, `src/cluster_planner.py`.
- **Riskler:** Düşük.

#### `GO-049` — IPTC `CV-Term` / XMP Hiyerarşik Eşleme (`P2`)
- **Çözdüğü Problem:** Proje-içi etiketlerin dış fotoğraf yöneticilerine standart taşınamaması.
- **Kullanıcıya Faydası:** Lightroom/Immich/DigiKam uyumlu kayıpsız dışa aktarım.
- **Bilimsel/Teknik Dayanak:** IPTC Photo Metadata 2025.1 & ISO 16684 XMP (`K-181`).
- **Gerekli Veri:** `PrimaryDomain` + `taxonomy.yaml`.
- **Algoritma / Teknoloji:** Deterministik `CV-Term` / `lr:hierarchicalSubject` eşleme tablosu.
- **Etkilenen Dosya/Modül:** `src/database.py`, `src/maintenance.py`.
- **Riskler:** Yok.

#### `GO-050` — Çevrimdışı SKOS Bütünlük Doğrulayıcısı (`P2`)
- **Çözdüğü Problem:** Kullanıcı ontolojisinde döngüsel üst-kavram veya tarihli başlık riski.
- **Kullanıcıya Faydası:** Anında `doctor` ve `pytest` doğrulaması.
- **Bilimsel/Teknik Dayanak:** W3C SKOS S13–S14 bütünlük koşulları (`K-181`).
- **Gerekli Veri:** `taxonomy.yaml`.
- **Algoritma / Teknoloji:** Graf döngü kontrolü + `validate_thematic_album_title`.
- **Etkilenen Dosya/Modül:** `src/maintenance.py`, `tests/`.
- **Riskler:** Yok.

#### `GO-051` — Merkezi JSONL Yapısal Günlükleyici (`P1`)
- **Çözdüğü Problem:** Düz metin `execute_*.log` dosyalarının CRLF enjeksiyonuna açık olması ve diğer fazlarda kalıcı yapısal günlük bulunmaması.
- **Kullanıcıya Faydası:** Makine-okunabilir, güvenli ve tek tip sorun giderme günlüğü.
- **Bilimsel/Teknik Dayanak:** OWASP Logging Cheat Sheet (CWE-93/117) & OpenTelemetry Logs Data Model (`K-182`).
- **Gerekli Veri:** Tüm fazların olay kayıtları.
- **Algoritma / Teknoloji:** Python `logging` + JSONL formatter (sıfır dış bağımlılık).
- **Etkilenen Dosya/Modül:** `src/executor.py`, `main.py`.
- **Riskler:** Yok.

#### `GO-052` — Merkezi `PrivacyRedactionFilter` (`P0`)
- **Çözdüğü Problem:** `src/executor.py` satır 256'daki `gdata.account` (e-posta) veya API istisnalarındaki token/anahtarların ham olarak `data/logs/` dosyasına yazılması.
- **Kullanıcıya Faydası:** Günlük paylaşımında sıfır PII, e-posta, token veya yerel kullanıcı yolu sızıntısı.
- **Bilimsel/Teknik Dayanak:** OWASP Logging Cheat Sheet & Python Logging Cookbook `Filter` (`K-183`).
- **Gerekli Veri:** Tüm `LogRecord` mesaj ve argümanları.
- **Algoritma / Teknoloji:** Deterministik regex redaksiyon filtresi + `pytest` canary testleri.
- **Etkilenen Dosya/Modül:** `src/executor.py`, `src/vision_analyzer.py`, `src/gphotos_rpc.py`.
- **Riskler:** Yok.

#### `GO-053` — `contextvars` Tabanlı `run_id` / `phase` Korelasyonu (`P2`)
- **Çözdüğü Problem:** Çok aşamalı çalıştırmalarda hata zincirinin tek kimlikle izlenememesi.
- **Kullanıcıya Faydası:** Tek `run_id` ile uçtan uca teşhis.
- **Bilimsel/Teknik Dayanak:** Python Logging Cookbook `contextvars` (`K-183`).
- **Gerekli Veri:** `plan_run_id` / `job_id`.
- **Algoritma / Teknoloji:** `contextvars.ContextVar` + `logging.Filter`.
- **Etkilenen Dosya/Modül:** `main.py`, `src/job_runner.py`.
- **Riskler:** Yok.

#### `GO-054` — `RotatingFileHandler` + `gzip` ve 30 Günlük Saklama (`P1`)
- **Çözdüğü Problem:** `data/logs/` klasörünün sınırsız büyümesi ve çoklu handler çakışması.
- **Kullanıcıya Faydası:** Sınırlı disk kullanımı ve Windows'ta kilit hatasız döndürme.
- **Bilimsel/Teknik Dayanak:** Python Logging Cookbook `RotatingFileHandler` + `gzip` (`K-184`).
- **Gerekli Veri:** `data/logs/*.jsonl`.
- **Algoritma / Teknoloji:** `maxBytes=5 MiB`, `backupCount=5`, `.gz` sıkıştırma, `cleanup` 30 gün kuralı.
- **Etkilenen Dosya/Modül:** `src/executor.py`, `src/maintenance.py`.
- **Riskler:** Yok.

#### `GO-055` — Yerel Performans Telemetrisi Özeti (`status --verbose`) (`P2`)
- **Çözdüğü Problem:** Faz hızları ve sıfır-token eleme tasarrufunun tek özette görülememesi.
- **Kullanıcıya Faydası:** Tamamen yerel (sıfır dış ağ) verimlilik raporu.
- **Bilimsel/Teknik Dayanak:** Yerel gözlemlenebilirlik (`K-184`).
- **Gerekli Veri:** `api_usage_log` ve yerel JSONL süre kayıtları.
- **Algoritma / Teknoloji:** Rich özet tablosu.
- **Etkilenen Dosya/Modül:** `main.py`, `src/database.py`.
- **Riskler:** Yok.

#### `GO-056` — Çapraz-Platform Süreçler Arası Yazma Kilidi (`P0`)
- **Çözdüğü Problem:** Web UI ve ayrı bir terminalden aynı anda yazıcı fazların (`scan`/`analyze`/`plan`/`execute`) çalışıp SQLite/JSON yarışına girmesi.
- **Kullanıcıya Faydası:** İki süreç asla birbirinin verisini bozamaz; çökmede çekirdek kilidi otomatik açılır.
- **Bilimsel/Teknik Dayanak:** SQLite Atomic Commit §3.2 & §9.1 (`K-185`).
- **Gerekli Veri:** `data/.pipeline.lock`.
- **Algoritma / Teknoloji:** `msvcrt.locking` (Windows) / `fcntl.flock` (POSIX) çekirdek kilidi.
- **Etkilenen Dosya/Modül:** `main.py`, `src/job_runner.py`, `src/executor.py`.
- **Riskler:** Ağ paylaşımı (SMB/NFS) üzerinde zayıf kilit — `doctor` yerel disk uyarısı verir.

#### `GO-057` — Yazma İşlemlerinde `BEGIN IMMEDIATE` Bağlamı (`P1`)
- **Çözdüğü Problem:** Varsayılan `DEFERRED` işlemde eşzamanlı okuma→yazma yükseltmesinin anında `SQLITE_BUSY` deadlock üretmesi.
- **Kullanıcıya Faydası:** Web UI + CLI eşzamanlı kullanımında sıfır beklenmedik kilit hatası.
- **Bilimsel/Teknik Dayanak:** SQLite Transaction §2.2 (`K-185`).
- **Gerekli Veri:** SQLite yazma bağlantısı.
- **Algoritma / Teknoloji:** `with db.write_transaction():` (`BEGIN IMMEDIATE`).
- **Etkilenen Dosya/Modül:** `src/database.py`.
- **Riskler:** Yok.

#### `GO-058` — `atomic_write_text` (`fsync` + Windows Retry) (`P1`)
- **Çözdüğü Problem:** `plan.json` / `config.yaml` yazımında elektrik kesintisinde 0-bayt dosya ve Windows'ta geçici `PermissionError`.
- **Kullanıcıya Faydası:** Kesintiye ve Windows antivirüs taramalarına dayanıklı yapılandırma/plan dosyaları.
- **Bilimsel/Teknik Dayanak:** Python `os.fsync` (`_commit`) & `os.replace` (`K-186`).
- **Gerekli Veri:** JSON / HTML / YAML çıktıları.
- **Algoritma / Teknoloji:** `.tmp` → `flush()` + `os.fsync()` → 3× retry'lı `os.replace()`.
- **Etkilenen Dosya/Modül:** `src/preview_report.py`, `src/album_auditor.py`, `src/cluster_planner.py`.
- **Riskler:** Yok.

#### `GO-059` — Faz 4 Zarif Durdurma (Graceful Shutdown Drain) (`P1`)
- **Çözdüğü Problem:** `execute --execute` ortasında `Ctrl+C` basıldığında aktif partinin yerel SQLite checkpoint'i yazılmadan kesilmesi.
- **Kullanıcıya Faydası:** Aktif parti güvenle tamamlanıp checkpoint kaydedildikten sonra temiz çıkış.
- **Bilimsel/Teknik Dayanak:** Kesinti-dayanıklı idempotent checkpoint (`K-187`).
- **Gerekli Veri:** `SIGINT`/`SIGTERM` sinyali ve aktif parti durumu.
- **Algoritma / Teknoloji:** Sinyal bayrağı + mevcut `apply_with_bisection` partisi bitince durma.
- **Etkilenen Dosya/Modül:** `src/executor.py`.
- **Riskler:** Çift `Ctrl+C` ile zorunlu çıkış seçeneği korunur.

#### `GO-060` — `doctor` İçinde Hot-WAL / Checkpoint / Lock Denetimi (`P2`)
- **Çözdüğü Problem:** Kesinti sonrası yarım kalmış `plan_actions` veya kilit durumunun kullanıcıya tek komutta raporlanmaması.
- **Kullanıcıya Faydası:** Tek `doctor` komutuyla tam kurtarma durumu görünürlüğü.
- **Bilimsel/Teknik Dayanak:** SQLite Atomic Commit §9.5 (`K-187`).
- **Gerekli Veri:** `.pipeline.lock`, `PRAGMA quick_check`, `plan_actions`.
- **Algoritma / Teknoloji:** Salt-okunur tanı raporu.
- **Etkilenen Dosya/Modül:** `src/maintenance.py`.
- **Riskler:** Yok.

---

## 2. Doküman–Kod Tutarsızlıkları (Doğrulanmış Bulgular)

Aşağıdaki tutarsızlıklar 2026-12-13 tarihinde gerçek kod tabanı (`src/`, `tests/`, `config.yaml`) ile dokümantasyon (`README.md`, `README.en.md`, `kaynakca/`) karşılaştırılarak doğrulanmıştır:

| No | Dosya / Konum | Dokümanda Yazan | Gerçek Kod / Depo Durumu | Durum / Aksiyon |
| :---: | :--- | :--- | :--- | :--- |
| **DK-01** | `README.en.md` (satır 440) | *"with 6 automatically migrated tables"* | `src/db_schema.py` içinde **10 tablo** tanımlıdır (`albums`, `album_photos`, `photos`, `vision_analyses`, `plan_actions`, `scan_state`, `people_clusters`, `photo_people`, `user_feedback`, `api_usage_log`). `README.md` ise 10 tablo olarak günceldir. | Bu çalışmada `README.en.md` güncel 10 tablo bilgisine çekildi. |
| **DK-02** | `kaynakca/README.md` & `kaynakca/KATALOG.md` (Bölüm 1) | *"60 Ana Alan / 207 Alt Konu"* | `kaynakca/ARASTIRMA_KONULARI.md` ve `KATALOG.md` Bölüm 3'te Alan 61–87 zaten mevcuttu; üst özet tablo ve `kaynakca/README.md` geride kalmıştı. | Tüm indeksler **87 Ana Alan / 288 Alt Konu / `K-187`** olarak senkronize edildi (`✅`). |
| **DK-03** | `README.md` (satır 219) | *"yalnızca sıkı allowlist içindeki CLI aksiyonlarına izin verir"* | Doğru (`src/job_runner.py` `build_allowlisted_cli_args` sıkı allowlist uygular); **ancak** `src/preview_report.py` `do_POST` içinde `Host`, `Origin`, `Sec-Fetch-Site`, `Content-Type` ve `X-CSRF-Token` doğrulaması henüz yoktur. | Alan 78 (`GO-011`, `GO-012`, `GO-014`) ile P0 olarak kayıt altına alındı. |
| **DK-04** | `README.md` (satır 487 & 536) | *"143 test, 26 dosya"* | `pytest --collect-only` ile **143 test** birebir doğrulandı. | Tutarlı (`✅`). |
| **DK-05** | `src/db_schema.py` & `src/database.py` | *"otomatik idempotent şema/veri göçleriyle yönetilen 10 tablo"* | Doğru; **ancak** `PRAGMA user_version` kapısı olmadığı için `apply_schema_migrations` içindeki iki `UPDATE photos` sorgusu her `Database(...)` açılışında (her `GET /api/status` dahil) tam tablo taraması yapar. | Alan 79 (`GO-020`) ile P0 olarak kayıt altına alındı. |
| **DK-06** | `src/vision_analyzer.py` (`sanitize_hint_text`) | *"Remove camera timestamp/date patterns from metadata hints"* | Tarih/kamera ön eki temizleniyor; **ancak** çok satırlı kontrol karakterleri ve Spotlighting sınır etiketleri yok. | Alan 80 (`GO-023`) ile P0 olarak kayıt altına alındı. |
| **DK-07** | `src/executor.py` (satır 256) | Gizlilik odaklı yerel günlükleme | `logger.info("Executing plan %s as account %s", doc.plan_run_id, gdata.account)` satırı kullanıcının Google hesap e-postasını maskelemeden `data/logs/execute_*.log` dosyasına yazıyor. | Alan 86 (`GO-052`) ile P0 olarak kayıt altına alındı. |
