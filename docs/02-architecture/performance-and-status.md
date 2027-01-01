# Performans, Önbellekleme, Gözlemlenebilirlik ve Teknik Borç (`performance-and-status.md`)

## TL;DR (AI Hızlı Özet)
Sistem 4–8 GB RAM'li standart bilgisayarlarda GPU olmadan 200K+ fotoğraf ölçeğini hedefleyecek şekilde SQLite WAL + 11 bileşik indeks + MRL 768 vektörler + `llm_decision_cache` + seyrek kümeleme (`sparse_clustering_threshold: 5000`) ile optimize edilmiştir.
265 çevrimdışı test ve altın-set regresyon kapısı (`baseline_metrics.json`) aktiftir; gerçek 100K+ yük/süre benchmarkları henüz canlı ortamda ölçülmediği için `[TODO]` olarak işaretlenmiştir.
WP-4.3/4.4 modülleri bağlıdır. İzole yerel pilot tamamlandı. Bağımsız etiketlerle doğrulama bekliyor.

**Bağımlı/İlgili Dosyalar:** [STATUS.md](../../STATUS.md) · [system-architecture.md](system-architecture.md) · [tests/fixtures/baseline_metrics.json](../../tests/fixtures/baseline_metrics.json) · [kaynakca/GELISTIRME_ONERILERI.md](../../kaynakca/GELISTIRME_ONERILERI.md)

- [v1.2 üçüncü tur](round3.md) yerel örneklemde kümeleme karşılaştırmasını ve Chrome bellek ölçümünü kapsar. Büyük önizlemeler JPEG bloklarını ihtiyaç oldukça okur.
- [v1.2 ikinci tur](round2.md) SQLite toplu yazımı, katı kümeleme eşiği ve 100K çevrimdışı panel ölçümlerini kapsar.
- [v1.2 sentetik ölçümleri](scale-validation.md) tamamlandı. 18 koşuda aynı ölçekteki küme üyelikleri korundu. 100K kalite hesabı medyanı 11,128 saniyeden 0,399 saniyeye indi.

---

## 1. Önbellek, Depolama ve TTL Stratejisi

| Katman | Konum / Mekanizma | Politika / Sınır |
| :--- | :--- | :--- |
| **Thumbnail Önbelleği** | `data/.cache/thumbnails/` (`=w512-h512-no`) | `paths.thumbnail_cache_max_mb: 2048` (2 GB üst sınır; `cleanup --include-thumbs` ile temizlenebilir) |
| **Albüm Örnekleri** | `data/.cache/album_samples/` | Aktif tematik albüm başına en fazla 5 örnek; delta senkronla değişmeyen albümlerde yeniden indirilmez |
| **Contact-Sheet Izgaraları** | `data/.cache/contact_sheets/` | `vision.auto_clean_contact_sheets: true` ile analiz sonrası otomatik temizlenir |
| **GeoNames Coğrafi Veri** | `data/.cache/geo/` (`cities15000.zip`) | Tek sefer indirilir, `SciPy cKDTree` ile tamamen çevrimdışı sorgulanır |
| **Embedding Vektörleri** | SQLite `vision_analyses.embedding_blob` & `albums.centroid_blob` | Kalıcı önbellek; MRL `output_dim: 768` ile 3072-boyuta göre ~4× daha az disk/RAM; albüm başlığı değişirse centroid sıfırlanır |
| **LLM Karar Önbelleği** | SQLite `llm_decision_cache` | `vision.enable_llm_decision_cache: true` ile tekrarlayan judge ve naming çağrıları sıfır API maliyetiyle döner |
| **Execute Onay Jetonu** | Bellek içi (`src/preview_report.py`) | `_EXECUTE_NONCE_TTL_SECONDS = 120.0` (tek kullanımlık, 2 dk TTL) |

---

## 2. Gözlemlenebilirlik ve Yerel Telemetri

- **Sıfır-Dış-Telemetri:** Uygulama proje sahibine hiçbir analitik veya telemetri göndermez; tüm gözlemlenebilirlik yereldir.
- **Yapısal Günlükleme (`src/logging_utils.py`):** `data/logs/execute.jsonl` dosyasına PII/API anahtarı maskelenmiş (`PrivacyRedactionFilter`) JSONL günlükleri yazılır.
- **API & Maliyet Takibi (`api_usage_log`):** Faz, işlem, model, istek sayısı, fallback, token, maliyet, gecikme (`latency_ms`) ve yerel yönlendirme tasarrufu kaydedilir; `.\gphotos.cmd status` son 24 saati özetler.
- **Sağlık & Tanılama (`doctor` & `library_health_snapshots`):** SQLite `PRAGMA quick_check`, WAL/kilit kontrolü, FTS5 bütünlüğü ve kütüphane sağlık skoru geçmişi izlenir.

---

## 3. Değerlendirme, Regresyon ve Yük Testi Durumu

- **Çevrimdışı Birim & Entegrasyon Testleri:** **265 test / 49 dosya** (`pytest -v`), ~100% çevrimdışı ve deterministik.
- **Altın-Set Regresyon Kapısı (`src/offline_eval.py`, `tests/test_golden_eval_regression.py`):** [tests/fixtures/baseline_metrics.json](../../tests/fixtures/baseline_metrics.json) eşiklerine karşı ARI, AMI, Homogeneity, Completeness ve V-Measure regresyonu CI'da otomatik denetlenir.
- **Gerçek Büyük Ölçek (50K–200K Fotoğraf) Uçtan Uca Yük / Süre Benchmarkı:** `[TODO: 50K/100K/200K sentetik veya gerçek kütüphane üzerinde p50/p95 plan süresi, pik RAM ve SQLite FTS5 sorgu gecikmesi ölçülüp kaydedilecek]`

---

## 4. Tamamlanan Başlıca Optimizasyonlar

1. **VLM Maliyet Azaltma (~9×):** 3×3 contact-sheet + dHash burst yayılımı + yerel ön filtreler (`EzkLib` + dosya adı + UI flatness + Laplacian).
2. **Vektör & Bellek Optimizasyonu (~4×):** MRL `embedding_output_dim: 768` ve `sparse_clustering_threshold: 5000` (+ opsiyonel `usearch`).
3. **SQLite 200K+ Hazırlığı:** `PRAGMA user_version` hızlı açılış kapısı, 11 hedefli bileşik/örtücü indeks ve harici içerikli FTS5 (`vision_fts`).
4. **Dayanıklılık:** `atomic_write_text` + `data/.pipeline.lock` + Faz 4 `apply_with_bisection` ve zarif durdurma checkpoint'i.

---

## 5. Önceliklendirilmiş Açık Teknik Borçlar

| Öncelik | Teknik Borç / Görev | İlgili Modül |
| :---: | :--- | :--- |
| **P0** | Yerel ve bulut sağlayıcılarını ayrı test arşivlerinde değerlendirme | [Akış testleri](../../tests/test_product_flow.py) |
| **P1** | `src/cluster_planner.py` (142 KB) ve `src/database.py` (116 KB) dosyalarının daha küçük, tek sorumluluklu alt modüllere bölünmesi | `src/cluster_planner.py`, `src/database.py` |
| **P1** | 200K karma içerik ve yüksek boyutlu vektörlerle uçtan uca stres testi | `tests/`, `src/offline_eval.py` |
| **P2** | `kaynakca/GELISTIRME_ONERILERI.md` içindeki 60 önerinin (`GO-001`–`GO-060`) tamamı için tek tek `Uygulandı` / `Kısmi` / `Önerildi` durum mutabakatı | `kaynakca/GELISTIRME_ONERILERI.md` |
| **P2** | Son kullanıcılar için tek-tık masaüstü kurucu / PyInstaller veya `uv tool` paketleme hattı | `[TODO: Paketleme stratejisi]` |

## Sentetik ölçek ölçümü

[Regresyon testi](../../tests/test_product_flow.py) 7 sabit tohumuyla 128 merkez çevresinde 100.000 adet 32 boyutlu vektör üretir. Seyrek graf eşiği bu deneyde 1.000 olarak seçildi. Windows üzerinde tek koşuda 128 küme ve ARI 1,000 ölçüldü. Pytest çağrı süresi 1,20 saniyeydi. Ayrı bir karşılaştırmada önceki ilk eşleşme döngüsü ve merkez hesabı 11,144 saniye, yeni ön gruplama 0,723 saniye sürdü. Her ikisi 3.200 mikro grup üretti.

Açık grup sayısı kova başına 256 ile sınırlıdır. Daha erken kapatılan gruplar sonraki graf aşamasında merkezleriyle temsil edilir. USearch kurulmadığında bloklu tam aramanın işlem maliyeti hâlâ kareseldir. Bu ölçüm dosya okuma, VLM, 768 boyutlu gerçek gömmeler, önizleme ve uçtan uca bellek kullanımını kapsamaz.

## Seyrek graf ve çevrimdışı rapor

[Seyrek kümeleme](../../src/clustering.py), k-NN kenarlarını azalan benzerlik sırasıyla işler. Grupları birleştirmeden önce birim vektörlerin normalize edilmemiş ortalamalarının iç çarpımını denetler. Bu değer iki grubun mikro merkezleri arasındaki tüm çapraz kosinüslerin ortalamasıdır. Tam ortalama bağlantılı hiyerarşik kümelemeden farklı olarak aday kenarlar bir kez değerlendirilir. Fotoğraf sayısı yerine her mikro merkeze eşit ağırlık verilir.

[Önizleme](../../src/preview_report.py) JPEG verisini her öğe için ayrı kodlar. [Atomik yazıcı](../../src/atomic_io.py) işlem yarıda kalırsa önceki dosyayı korur. HTML dosyası ve tarayıcı belleği hâlâ plan büyüklüğüyle artar. [Regresyon testleri](../../tests/test_product_flow.py) zincirleme birleşmeyi, eksik video karesini ve yazma kesintisini kapsar.
