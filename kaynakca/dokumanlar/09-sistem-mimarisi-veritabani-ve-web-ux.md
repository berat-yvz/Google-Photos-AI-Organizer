# 09 — Sistem Mimarisi, Veritabanı Performansı, Ölçeklenebilirlik ve Fotoğraf Odaklı Web UX

> **Kapsam:** Google Photos AI Organizer projesinin 50.000–200.000+ fotoğraflık kütüphanelere düşük RAM tüketimiyle ölçeklenmesi; SQLite WAL yazma/okuma optimizasyonu, çevrimiçi yedekleme ve güvenli şema göçleri; 1.000+ kartlık önizleme arayüzünde vanilla JS tabanlı yüksek hızlı triyaj UX mimarisi; ve 512px küçük resim (thumbnail) disk önbelleğinin format, dizin parçalama ve tahliye (eviction) tasarımı.

---

## 1. 50.000–200.000+ Fotoğrafa Düşük RAM ile Ölçeklenme: Seyrek k-NN Grafları, Vektör İndeksleri, Kuantizasyon ve `mmap`

### 1.1 Literatür ve Teknik Bulgular

#### Yoğun (Dense) $N \times N$ Benzerlik Matrisinin Bellek Duvarı
Kümeleme ve çok-görünümlü graf (multi-view graph) algoritmalarında klasik yaklaşım, $N$ adet gömme (embedding) vektöründen tam ikili kosinüs benzerlik matrisi $S = X X^\top \in \mathbb{R}^{N \times N}$ ve boolean kısıt matrisleri (`cannot_link`) üretmektir. Ancak $O(N^2)$ bellek karmaşıklığı büyük kütüphanelerde hızla tüketici donanımlarının sınırını aşar:

| Fotoğraf Sayısı ($N$) | `float32` $N \times N$ Matrisi | `bool` `cannot_link` Matrisi | Çalışma Kopyası (`base_sim.copy()`) Dahil Tepe RAM | Seyrek $k$-NN Grafı ($k=30$, CSR `float32` + `int32`) |
| --- | ---: | ---: | ---: | ---: |
| 5.000 | 100 MB | 25 MB | ~225 MB | ~1,2 MB |
| 20.000 | 1,6 GB | 400 MB | ~3,6 GB | ~4,8 MB |
| 50.000 | 10,0 GB | 2,5 GB | ~22,5 GB | ~12,0 MB |
| 100.000 | 40,0 GB | 10,0 GB | ~90,0 GB | ~24,0 MB |
| 200.000 | 160,0 GB | 40,0 GB | ~360,0 GB | ~48,0 MB |

Bu tablo, 50.000 fotoğraf eşiğinde yoğun matris yaklaşımının 16–32 GB RAM'li masaüstü makinelerde `MemoryError` veya yoğun disk takası (swap thrashing) ile çökmesinin kaçınılmaz olduğunu gösterir. Çözüm, kümeleme girişini $O(N^2)$ yoğun matristen $O(N \cdot k)$ boyutlu **seyrek $k$-en yakın komşu ($k$-NN) grafına** (CSR — Compressed Sparse Row) taşımak ve komşuları Yaklaşık En Yakın Komşu Araması (ANNS) ile bulmaktır.

#### Gömülü Vektör Arama Kütüphanelerinin Karşılaştırması
Douze ve ark. (2024, *The Faiss Library*, arXiv:2401.08281) ve Malkov & Yashunin (2018, *HNSW*, arXiv:1603.09320) literatürü ile `sqlite-vec`, `USearch` ve `hnswlib` karşılaştırmalı ölçütleri (100.000 vektör × 1.536 boyut, ~614 MB ham `float32` veri varsayımıyla) aşağıdaki mimari ödünleşimleri ortaya koyar:

| Boyut / Özellik | `sqlite-vec` | `USearch` | `hnswlib` | `FAISS` (`IVF-SQ8` / `HNSW`) |
| --- | --- | --- | --- | --- |
| **İndeks Algoritması** | SIMD Brute-Force (Flat / `vec0`) | HNSW (özel SIMD: AVX-512, NEON) | HNSW (referans C++11) | Flat, IVF-PQ, IVF-SQ, HNSW, NSG |
| **Recall@10** | %100 (kesin) | %97,5 – %99,2 | %98,0 – %99,5 | %95,0 – %99,5 (yapılandırmaya bağlı) |
| **Sorgu Gecikmesi (p95, 100K×1536)** | ~4,8 ms (AVX2) – 35–89 ms (1M SIFT) | < 0,85 ms | ~1,1 ms | < 1–10 ms (OpenMP çok çekirdekli) |
| **İndeks RAM Tüketimi (100K×1536, `f32`)** | ~0 MB sabit (SQLite sayfalama) | ~820 MB (`f32`) / ~205 MB (`i8`) | ~980 MB (yalnızca RAM) | ~180–650 MB (`IVF-SQ8` ile çok düşük) |
| **Kuantizasyon Desteği** | `float32`, `int8`, `bit` (1-bit) | `f32`, `f16`, `bf16`, `i8`, `b1` | Yalnızca `float32` (graf kenarları + f32) | `f32`, `f16`, `SQ8`, `SQ4`, `PQ`, `Binary` |
| **Disk / `mmap` Desteği** | Tek SQLite dosyası, parçalı okuma | Sıfır-kopya `mmap()` (`index.view()`) | Tam bellek dump (`save_index`) | `IO_FLAG_MMAP` (`OnDiskInvertedLists`) |
| **ACID & İlişkisel Filtreleme** | Tam SQLite WAL + SQL `WHERE` | Yok (dış anahtar eşleme gerekli) | Yok (boolean maske) | Yok (IDSelector / metadata dışta) |
| **Paket / Kurulum Maliyeti** | Tek C dosyası, sıfır bağımlılık | Hafif C++11 wheel, çoklu dil | Hafif C++11 wheel | Büyük ikili (OpenBLAS/OpenMP; Windows'ta conda/wheel) |

Temel çıkarımlar:
1. **`sqlite-vec`:** ACID uyumlu tek dosya mimarisi ve sıfır ek bağımlılığı sayesinde ~100K–150K vektöre kadar (özellikle `int8` veya 1-bit kuantizasyonla) doğrudan SQL sorguları içinde metadata filtreleriyle (`WHERE is_noise = 0 AND is_video = 0`) çalışır. Ancak `vec0` tabloları henüz HNSW gibi alt-lineer graf indeksi yerine parçalı (chunked) SIMD tam tarama yaptığından, tüm $N$ nokta için $N$ kez $k$-NN sorgusu çalıştırmak ($O(N^2)$ toplam tarama) 100K+ ölçeğinde yavaş kalır.
2. **`USearch`:** HNSW grafını `f16`/`bf16`/`int8`/`b1` kuantizasyon ve **sıfır-kopya `mmap()` (`view()`)** ile birleştirir. 200.000 × 768 boyutlu bir kütüphane `int8` ile yalnızca ~154 MB vektör + ~40–60 MB HNSW kenar listesi (~210 MB toplam) tutar; `mmap` ile işletim sistemi sayfa önbelleğinden okunur ve 2 GB RAM sınırında bile rahatça çalışır.
3. **`hnswlib`:** Yüksek recall ve olgunluk sunar, ancak yerel `int8`/binary kuantizasyon ve `mmap` görünümü olmadığından 100K+ yüksek boyutlu vektörde RAM baskısı `USearch`'ten belirgin biçimde yüksektir.
4. **`FAISS`:** Douze ve ark. (2024) belirttiği gibi bellek baskısı kritik olduğunda `IVF` + `SQ8` (skaler kuantizasyon) veya `PQ` (çarpım kuantizasyonu) + yeniden sıralama (`RFlat`) hattı en yüksek sıkıştırmayı verir; ancak Windows kurulum karmaşıklığı ve ağır ikili boyutu nedeniyle yerel masaüstü Python araçlarında `USearch` daha pratik bir gömülü seçenektir.

#### Kuantizasyon (`int8` ve 1-bit Binary) ile Bellek ve Hız Kazanımı
- **Skaler Kuantizasyon (`int8`):** Her boyutu min/max ölçeklemesiyle `[-127, 127]` aralığına eşlemek vektör belleğini **4× azaltır** (768-dim: 3.072 bayt → 768 bayt; 200.000 fotoğraf: 614 MB → 153 MB). Kosinüs benzerliği için L2-normalize edilmiş gömmelerde Recall@10 kaybı tipik olarak **<%1** düzeyindedir.
- **İkili Kuantizasyon (`1-bit / binary`):** `sign(x)` ile her boyutu 1 bite indirmek belleği **32× azaltır** (768-dim: 96 bayt; 200.000 fotoğraf: 19,2 MB) ve Hamming uzaklığı `POPCNT`/`XOR` SIMD komutlarıyla hesaplanır. Tek başına %5–15 recall kaybı yaşatabileceğinden literatürde **iki aşamalı (oversampling + rescore)** mimari önerilir: 1-bit veya `int8` indeksle ilk $4k$–$10k$ aday hızlıca çekilir, ardından diskten veya bellekten `f16`/`f32` vektörlerle kesin kosinüs skoru yeniden hesaplanır.

### 1.2 Mevcut Kod Tabanımızla Bağlantı

Kod tabanımızda (`src/clustering.py`, `src/db_schema.py`, `src/config.py`) ölçeklenebilirlik açısından üç kritik darboğaz tespit edilmiştir:

1. **Yoğun $N \times N$ Benzerlik ve `cannot_link` Matrisleri (`src/clustering.py`):**
   - `build_multiview_similarity_matrix()` fonksiyonu (satır 237–238) doğrudan `sim = np.clip(vectors @ vectors.T, -1.0, 1.0).astype(np.float32)` ve `cannot_link = np.zeros((n, n), dtype=bool)` tahsis etmektedir.
   - `finch_cluster()` fonksiyonu (satır 147–162) `base_sim` yanında ilk iterasyonda `c_sim = base_sim.copy()` oluşturarak RAM tüketimini ikiye katlamaktadır; ayrıca `cannot_link` kontrolü (satır 168–175) iç içe döngülerle yoğun alt-matris maskelemesi yapmaktadır.
   - 50.000 fotoğrafta bu iki matris + kopya toplam ~22,5 GB RAM talep ederek süreci çökertir.
2. **Seyrek Çok-Görünümlü Artırımların Yoğun Matrise Yazılması (`src/clustering.py`):**
   - Fotoğraf anları (`moment_groups`), gezi bölümleri (`trip_groups`) ve kişi ortak-görünüm ters indeksi (`by_person` → `candidate_pairs`) aslında yapısal olarak **seyrek** bloklar üretir, ancak mevcut kod bunları yoğun `sim[np.ix_(arr, arr)]` matrisine eklemektedir.
   - Benzer biçimde farklı şehirler arası `cannot_link` ayrımı (satır 293–330) $O(N_{\text{trip}}^2)$ ikili döngüyle yoğun boolean matrise yazılmaktadır; oysa her fotoğrafın `city_key` ve `(lat, lon)` bilgisi $O(1)$ kontrolle seyrek graf kenarı eklenirken filtrelenebilir.
3. **Ham `float32` BLOB Depolama ve İndeks Eksikliği (`src/db_schema.py`, `src/config.py`):**
   - `vision_analyses.embedding_blob` ve `albums.centroid_blob` ham `float32` BLOB olarak saklanır. `gemini-embedding-001` varsayılan 3072 boyutta (veya `embedding_output_dim` ile 768 boyutta) çalıştığında 200.000 fotoğraf için yalnızca `embedding_blob` sütunu 768-dim'de ~614 MB, 3072-dim'de ~2,45 GB veritabanı boyutu oluşturur; tüm vektörleri Python'a `np.vstack` ile çekmek planlama aşamasında RAM baskısını artırır.

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **Seyrek $k$-NN Grafına Geçiş ($N > 5.000$ Eşiğiyle Hibrit Yol):**
   - Küçük kütüphanelerde ($N \le 5.000$) mevcut kesin yoğun matris korunabilir; $N > 5.000$ olduğunda `USearch` (HNSW, `dtype="i8"` veya `dtype="f16"`) ile her fotoğraf için en yakın $k=30$–$50$ semantik komşu bulunarak doğrudan `scipy.sparse.csr_matrix` grafı inşa edilmelidir.
   - `moment_groups`, `trip_groups` ve `people_sets` blok artırımları yalnızca mevcut $k$-NN kenarları üzerine (ve aynı an/gezi içindeki kronolojik komşulara) seyrek kenar olarak eklenmelidir.
   - `cannot_link` için yoğun $N \times N$ boolean matris tamamen kaldırılmalı; bunun yerine her düğüme `(mobility_state, city_key, country_code, lat, lon)` özniteliği bağlanarak seyrek graf kenar oluşturma ve FINCH küme birleştirme sırasında $O(1)$ kural kontrolü yapılmalıdır.
2. **Seyrek FINCH ve HDBSCAN Entegrasyonu:**
   - FINCH algoritmasının özü her düğümün yalnızca **1. en yakın komşusunu** (`1-NN`) bulmaktır. İlk seviyede `USearch` ile `1-NN` doğrudan $O(N \log N)$ sürede bulunabilir; üst seviyelerde küme sayısı $k \ll N$ hızla düştüğünden (genellikle 1. seviyede $N \to N/4$) sonraki seviyeler düşük bellekli centroid `USearch` sorgularıyla yürütülebilir.
   - `sklearn.cluster.HDBSCAN(metric="precomputed")` doğrudan seyrek CSR uzaklık grafı kabul eder (minimum yayılan ağaç üzerinde yalnızca mevcut kenarlar işlenir).
3. **`USearch` `mmap()` + `int8` İndeks Dosyası ve İsteğe Bağlı `sqlite-vec`:**
   - `data/.cache/embeddings.usearch` dosyası `index.save()` / `Index.restore(..., view=True)` (`mmap`) ile kalıcı hale getirilmeli; `vision_analyses.embedding_blob` için `embedding_output_dim: 768` + `float16` (veya `int8` + ölçek katsayısı) depolama seçeneği sunularak SQLite boyutu ve RAM %50–75 küçültülmelidir.
   - İnteraktif "benzer fotoğrafları bul" veya "mevcut albüm centroid eşleştirme" sorguları için `sqlite-vec` (`vec0` + `int8` vektör) tek-dosya ACID uyumu sayesinde mükemmel bir tamamlayıcıdır.

---

## 2. SQLite WAL Toplu Yazma Performansı, Bileşik İndeksleme, `PRAGMA` Ayarları, Çevrimiçi Yedekleme ve İdempotent Şema Göçleri

### 2.1 Literatür ve Teknik Bulgular

#### WAL Modu ve Üretim `PRAGMA` Yığını
SQLite'ın varsayılan ayarları (`journal_mode=DELETE`, `synchronous=FULL`, `cache_size=-2000`, `mmap_size=0`, `busy_timeout=0`) geriye dönük uyumluluk ve tek-işlemli konservatif güvenlik için tasarlanmıştır. Resmi SQLite dokümantasyonu (`sqlite.org/wal.html`, `sqlite.org/pragma.html`) ve güncel yüksek-verimlilik ölçütleri, WAL modunda altı temel `PRAGMA` ayarının performans farkını netleştirir:

| `PRAGMA` Ayarı | Varsayılan | Önerilen Değer (64-bit Masaüstü) | Etki ve Güvenlik Garantisi |
| --- | --- | --- | --- |
| `journal_mode` | `DELETE` | `WAL` (dosyada kalıcı) | Okuyucular yazıcıyı, yazıcı okuyucuları engellemez; yazma TPS 3–10× artar. |
| `synchronous` | `FULL` | `NORMAL` (her bağlantıda) | `fsync` her `COMMIT` yerine yalnızca checkpoint'te çalışır; yazma TPS 2–5× artar. Elektrik kesintisinde veritabanı **bozulmaz**, yalnızca son checkpoint edilmemiş işlemler geri alınabilir. |
| `cache_size` | `-2000` (~2 MB) | `-65536` (64 MiB, negatif = KiB) | Sıcak B-tree sayfaları bellek içi önbellekte kalır; tekrarlı indeks okumaları 10–100× hızlanır. |
| `mmap_size` | `0` (kapalı) | `268435456` (256 MiB) | `read()` sistem çağrısı ve çekirdek-kullanıcı kopyalaması azalır. (Not: 32-bit sistemlerde `0` tutulmalıdır.) |
| `temp_store` | `DEFAULT` (disk) | `MEMORY` (her bağlantıda) | Geçici sıralama (`ORDER BY`), `GROUP BY` ve geçici B-tree'ler disk I/O yerine RAM'de yürütülür. |
| `busy_timeout` | `0` ms | `5000` – `30000` ms | Eşzamanlı yazma/checkpoint kilitlerinde hemen `SQLITE_BUSY` dönmek yerine bekleyip yeniden dener. |
| `wal_autocheckpoint` | `1000` sayfa (~4 MB) | `1000` – `2000` sayfa (~4–8 MB) | `-wal` dosyasının sınırsız büyümesini (read latency artışı) önler. |

Tekli `INSERT` + `COMMIT` yerine toplu yazmaların tek bir açık işlem (`BEGIN IMMEDIATE ... COMMIT`) içine alınması, WAL + `synchronous=NORMAL` ile birleştiğinde saniyede ~279 yazmadan **33.000+ yazmaya (>100× artış)** çıkılmasını sağlar. Ayrıca bağlantı kapanmadan önce `PRAGMA optimize;` çalıştırılması, SQLite sorgu planlayıcısının (`ANALYZE`) güncel indeks istatistiklerini minimum maliyetle korumasını sağlar.

#### Bileşik (Composite) ve Kısmi (Partial) İndeksleme
SQLite B-tree indeksleri **en soldaki önek (leftmost prefix)** kuralıyla çalışır. Bir sorgu hem eşitlik (`WHERE status = 'analyzed' AND is_video = 0 AND is_burst_rep = 1`) hem de aralık/sıralama (`ORDER BY taken_at_ms`) içeriyorsa:
- Ayrı tek-sütunlu indeksler (`idx_photos_status`, `idx_photos_taken_at`) birlikte verimli kullanılamaz; SQLite yalnızca birini seçip kalan satırları tablo taramasıyla (table lookup) filtreler.
- Eşitlik sütunları önde, aralık/sıralama sütunu sonda olacak şekilde tanımlanan bileşik indeks `(status, is_video, is_burst_rep, taken_at_ms)` veya belirli bir alt kümeyi hedefleyen **kısmi indeks** (`CREATE INDEX ... WHERE status = 'pending'`) hem indeks boyutunu küçültür hem de `EXPLAIN QUERY PLAN` çıktısında `USE TEMP B-TREE FOR ORDER BY` maliyetini ortadan kaldırır.

#### Çevrimiçi Yedekleme (`sqlite3.Connection.backup`)
WAL modundaki bir SQLite veritabanı çalışırken dosya sisteminden düz `shutil.copy()` veya `cp` ile kopyalanırsa `.db`, `-wal` ve `-shm` dosyaları arasında tutarsız anlık görüntü (corrupted snapshot) oluşabilir. Python standart kütüphanesindeki `sqlite3.Connection.backup(target, pages=100, sleep=0.05)` metodu SQLite'ın resmi Online Backup API'sini çağırır:
- Aktif okuyucu ve yazıcılar çalışırken bile **tutarlı, WAL'sız, tek dosyalı** bir yedek üretir.
- `pages=100` gibi küçük adımlarla kopyalama yapıldığında kilitleri kısa süreli tutup bırakır; böylece önizleme sunucusu veya arka plan işleri kesintiye uğramaz.

#### Güvenli ve İdempotent Şema Göçleri (`PRAGMA user_version`)
SQLite, dosya başlığında 32-bitlik yerleşik bir sürüm tamsayısı (`PRAGMA user_version`) barındırır. Her bağlantı açılışında `PRAGMA table_info(...)` ile tüm tabloları yoklamak ve veri-dönüştürücü `UPDATE` sorgularını tekrar çalıştırmak yerine:
1. Açılışta `PRAGMA user_version` okunur (`O(1)`, tek başlık okuması).
2. Eğer `current_version < TARGET_SCHEMA_VERSION` ise yalnızca o zaman `BEGIN IMMEDIATE` altında sırayla eksik göç adımları (`v1 → v2 → ...`) uygulanır ve sonunda `PRAGMA user_version = N` güncellenir.
3. Veri dönüştüren veya sütun yeniden yapılandıran (tablo yeniden oluşturma gerektiren) göçlerden önce otomatik `conn.backup()` ile zaman damgalı yedek alınır.

### 2.2 Mevcut Kod Tabanımızla Bağlantı

`src/database.py`, `src/db_schema.py` ve `src/preview_report.py` incelemesinde aşağıdaki somut durum ve fırsatlar belirlenmiştir:

1. **Eksik Performans `PRAGMA`'ları (`src/database.py`, satır 40–47):**
   - `Database.__init__` halihazırda `journal_mode=WAL`, `foreign_keys=ON`, `synchronous=NORMAL` ve `timeout=30.0` ayarlarını doğru biçimde uygulamaktadır.
   - Ancak `cache_size`, `mmap_size`, `temp_store=MEMORY` ve kapanışta `PRAGMA optimize` tanımlı değildir. 100.000+ fotoğraflık kütüphanede varsayılan ~2 MB sayfa önbelleği yoğun `JOIN` (`photos` ⋈ `vision_analyses` ⋈ `album_photos`) sorgularında sürekli disk okumasına yol açar.
2. **Her Bağlantı Açılışında Tam Şema + Veri Göçü Maliyeti (`src/database.py` satır 45–47, `src/db_schema.py` satır 167–250, `src/preview_report.py` satır 343):**
   - `Database.__init__` her çağrıldığında `SCHEMA_SQL` çalıştırılmakta ve ardından `apply_schema_migrations(self.conn)` içinde `PRAGMA table_info(...)` çağrıları ile **tüm `photos` tablosunu tarayan E7 koordinat düzeltme `UPDATE` sorgusu** (satır 239–250) koşulsuz olarak çalıştırılmaktadır.
   - Üstelik `src/preview_report.py` içindeki `GET /api/status` ucu (satır 343) her istekte `with Database(...) as db:` diyerek yeni bir bağlantı açmakta; bu da her durum sorgusunda şema betiğini ve tam-tablo `UPDATE` taramasını yeniden tetiklemektedir!
3. **Bileşik İndeks Eksikleri (`src/db_schema.py`):**
   - `photos` tablosunda yalnızca tek-sütunlu indeksler (`dedup_key`, `status`, `burst_group_id`, `taken_at_ms`) mevcuttur.
   - `plan_actions` tablosunda `plan_run_id` ve `execution_status` üzerinde hiç indeks yoktur.
   - `vision_analyses` tablosunda `is_noise` filtresi sıkça `photos.status = 'analyzed'` ile birleştirilir (`src/maintenance.py` satır 195–200), ancak kapsayıcı/bileşik indeks bulunmamaktadır.
4. **Çevrimiçi Yedekleme Eksikliği (`src/maintenance.py` / `src/database.py`):**
   - `run_doctor()` içinde `PRAGMA quick_check` yapılması olumludur; ancak `execute` veya büyük göç öncesi `sqlite3.Connection.backup()` kullanan yerleşik bir yedekleme komutu/kancası yoktur.

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **Standartlaştırılmış `PRAGMA` Profili ve `PRAGMA optimize` (`src/database.py`):**
   ```python
   self.conn.execute("PRAGMA journal_mode=WAL;")
   self.conn.execute("PRAGMA synchronous=NORMAL;")
   self.conn.execute("PRAGMA foreign_keys=ON;")
   self.conn.execute("PRAGMA temp_store=MEMORY;")
   self.conn.execute("PRAGMA cache_size=-65536;")      # 64 MiB
   self.conn.execute("PRAGMA mmap_size=268435456;")    # 256 MiB (64-bit)
   self.conn.execute("PRAGMA wal_autocheckpoint=1000;")
   self.conn.execute("PRAGMA busy_timeout=30000;")
   ```
   `close()` metodunda ise `self.conn.execute("PRAGMA optimize;")` çağrılmalıdır.
2. **`PRAGMA user_version` Tabanlı Göç Kapısı (`src/db_schema.py`):**
   - `CURRENT_SCHEMA_VERSION` sabiti tanımlanmalı; `PRAGMA user_version` bu değere eşitse `SCHEMA_SQL` ve `apply_schema_migrations()` (özellikle E7 `UPDATE` taraması) **tamamen atlanmalıdır**.
   - Sürüm yükseltmesi gerektiğinde, göç başlamadan önce `data/backups/organizer_pre_v{N}_{ts}.db` konumuna `conn.backup()` ile atomik çevrimiçi yedek alınmalıdır.
3. **Hedefli Bileşik ve Kısmi İndeksler (`src/db_schema.py`):**
   - `CREATE INDEX IF NOT EXISTS idx_photos_pipeline_hot ON photos(status, is_video, is_burst_rep, taken_at_ms);`
   - `CREATE INDEX IF NOT EXISTS idx_photos_geo_pending ON photos(geo_lat, geo_lon) WHERE geo_lat IS NOT NULL AND geo_city IS NULL;`
   - `CREATE INDEX IF NOT EXISTS idx_plan_actions_run_status ON plan_actions(plan_run_id, execution_status);`
   - `CREATE INDEX IF NOT EXISTS idx_vision_noise_embed ON vision_analyses(is_noise, media_key) WHERE embedding_blob IS NULL;`
4. **`sqlite3.Connection.backup()` ile `backup` Bakım Komutu ve `execute` Öncesi Güvenlik Yedeği:**
   - `Database.backup_to(dest_path, pages=200)` metodu eklenerek hem `doctor`/`cleanup` yanına `backup` CLI komutu kazandırılmalı hem de `execute` fazı başlamadan önce otomatik anlık yedek alınmalıdır.

---

## 3. Fotoğraf Odaklı Yüksek Hızlı Triyaj Web UX: Sanal Kaydırma, Klavye Triyajı, `Shift+Click`, Undo/Redo ve SSE

### 3.1 Literatür ve Teknik Bulgular

#### 1.000+ Fotoğraf Kartı İçin Sanal Kaydırma (Virtual Scrolling / Windowing) ve `content-visibility`
DOM düğüm sayısı 1.500–3.000 sınırını aştığında tarayıcıların stil hesaplama (Recalculate Style), düzen (Layout/Reflow) ve bellek maliyeti doğrusal olmaktan çıkıp belirgin biçimde bozulur. Web.dev ve tarayıcı performans analizleri iki tamamlayıcı tekniği öne çıkarır:

1. **CSS `content-visibility: auto` + `contain-intrinsic-size`:**
   - Ekran dışındaki (off-screen) albüm bölümleri veya satır grupları için tarayıcının layout ve paint işini tamamen atlamasını sağlar; yalnızca kullanıcı yaklaştığında işler. Chrome ölçütlerinde 1.000+ off-screen bölümlü sayfalarda ilk çizim (initial render) süresinde **%80'e varan** hızlanma raporlanmıştır.
   - Ancak `content-visibility: auto` DOM düğümlerini bellekten **silmez**; 10.000 kart ve her kartın içinde 80 seçenekli bir `<select>` varsa yine 800.000+ DOM düğümü bellekte tutulur.
2. **Vanilla JS Izgara Sanallaştırması (Row-Based Virtualization / Windowing):**
   - Sabit veya bilinen satır yüksekliğine (`rowHeight`) ve sütun sayısına (`cols`, `ResizeObserver` ile hesaplanan) sahip bir fotoğraf ızgarasında, toplam yükseklik tek bir boşluk öğesi (`spacer` yüksekliği = `totalRows * rowHeight`) ile temsil edilir.
   - Yalnızca görünür pencere (`scrollTop` .. `scrollTop + viewportHeight`) + üstte/altta 2–3 satırlık tampon (`overscan`) içindeki satırlar DOM'da tutulur (10.000 fotoğraf olsa bile DOM'da aynı anda yalnızca **~30–60 kart** bulunur; ilk çizim < 50 ms, bellek < 5 MB, 60 fps kaydırma).
   - **DOM Paylaşımı (Event Delegation & Tekil Açılır Menü):** Her kartın içine ayrı bir `<select>` (ve içinde 50–100 `<option>`) koymak yerine, yalnızca kullanıcı bir karttaki "Taşı..." düğmesine tıkladığında açılan **tek bir paylaşımlı popover/combobox** kullanmak DOM düğüm sayısını **%90–98 oranında** azaltır.

#### Klavye Odaklı Fotoğraf Triyajı, `Shift+Click` ve Komut Tabanlı Undo/Redo
Profesyonel fotoğraf triyaj araçlarının (Photo Mechanic, Adobe Lightroom, Immich) ortak ergonomik ilkeleri:
- **Izgara Düzeyinde Klavye Odağı (Roving Tabindex):** Kullanıcının yalnızca Lightbox içinde değil, doğrudan ızgara görünümünde de ok tuşları (`←/→/↑/↓` veya `J/K`) ile aktif kart imlecini hareket ettirebilmesi; `Space` veya `X` ile dahil et/çıkar, `M` ile hızlı albüm taşıma komut paletini (fuzzy search) açabilmesi, `Enter` ile Lightbox'a geçebilmesi.
- **Kararlı `Shift+Click` Aralık Seçimi:** Sanal kaydırma kullanıldığında DOM'da yalnızca görünür kartlar yer aldığından, `Shift+Click` seçimi DOM sırasına (`renderedCardOrder`) değil, **filtrelenmiş mantıksal veri dizisindeki indekse** (`filteredItems[a..b]`) göre çalışmalıdır; böylece ekran dışındaki aralıklar da kesintisiz seçilebilir.
- **Delta / Komut Tabanlı Undo + Redo Yığını:** Her tıklamada tüm `ITEMS` dizisinin tam kopyasını (`O(N)`) almak yerine, yalnızca değişen öğelerin önceki ve sonraki alanlarını tutan **delta komut nesneleri** (`{ type: 'batch_patch', patches: [{ idx, before, after }] }`) saklamak hem belleği $O(\Delta)$'ya indirir hem de `Ctrl+Z` (Undo) yanında `Ctrl+Shift+Z` / `Ctrl+Y` (Redo) desteğini zahmetsiz kılar.

#### Canlı Arka Plan İşi Takibi: Server-Sent Events (SSE) vs Short Polling
MDN Web Docs (*Using Server-Sent Events*) ve gerçek zamanlı iletişim mimarisi karşılaştırmalarına göre tek yönlü (sunucu → tarayıcı) canlı log ve ilerleme akışları için **SSE (`EventSource`)**, kısa aralıklarla yapılan HTTP polling'e kıyasla belirgin üstünlük sağlar:

| Özellik | Short Polling (`setInterval` + `fetch`) | Server-Sent Events (`EventSource` / `text/event-stream`) | WebSocket |
| --- | --- | --- | --- |
| **İletişim Yönü** | İstemci sorar → Sunucu yanıtlar | Tek yönlü (Sunucu → İstemci push) | Çift yönlü |
| **Gecikme (Latency)** | Ortalama $T_{\text{poll}}/2$ (1,5 sn'de ~750 ms) | Anlık (< 10 ms, satır üretildiği an) | Anlık |
| **Bant Genişliği / Yük** | Her tikte tüm tampon (400 satır) + HTTP başlıkları | Yalnızca yeni eklenen tek satır (`data: ...\n\n`) | Çok düşük |
| **Otomatik Yeniden Bağlanma** | Manuel kodlanmalı | Yerleşik (`Last-Event-ID` + `retry:`) | Manuel kodlanmalı |
| **Python `ThreadingHTTPServer` Uyumu** | Doğrudan | Doğrudan (ek kütüphanesiz, `text/event-stream` + `flush()`) | Ek kütüphane gerektirir |
| **HTTP/1.1 Dikkat Noktası** | Kısa süreli soketler | Tarayıcı başına alan adı limiti (6 eşzamanlı bağlantı) — tek bir paylaşımlı akış kullanılmalı | Yükseltme (Upgrade) |

### 3.2 Mevcut Kod Tabanımızla Bağlantı

`src/templates/preview.js`, `src/preview_report.py` ve `src/job_runner.py` dosyalarında mevcut mimari oldukça temiz bir temel sunmakla birlikte, büyük planlarda (1.000–20.000+ fotoğraf) performans ve ergonomi sınırlarına takılan beş somut nokta görülmektedir:

1. **Her Etkileşimde Tam DOM Yeniden İnşası (`src/templates/preview.js`, satır 804–1099):**
   - `renderAll()` her çağrıldığında `container.textContent = ""` ile tüm albüm bölümlerini ve fotoğraf kartlarını sıfırdan silip yeniden oluşturmaktadır. Tek bir fotoğrafın `included` tikine basmak veya tek bir kart seçmek tüm sayfanın DOM'unu yıkar, kaydırma konumunu/odağı sarsar ve görsellerin yeniden yerleşmesine neden olur.
2. **Kart Başına `<select>` Çoğalması ve "Tümünü Göster" Patlaması (`src/templates/preview.js`, satır 618–656, 962–1094):**
   - Her fotoğraf kartının altında `buildAlbumSelect()` ile tüm `AVAILABLE_ALBUMS` listesini içeren ayrı bir `<select>` üretilmektedir. 1.000 kart × 80 albüm seçeneği = **80.000 `<option>` düğümü** demektir.
   - Grup bazlı `PAGE_SIZE` düğmesi geçici bir rahatlama sağlasa da kullanıcı "Tümünü göster" dediğinde veya 30 farklı grubu açık tuttuğunda DOM düğüm sayısı hızla on binleri aşar.
3. **Tam Kopya (Full-Snapshot) Undo ve Redo Eksikliği (`src/templates/preview.js`, satır 549–573):**
   - `pushUndoSnapshot()` her işlemde `ITEMS.map(...)` ile tüm diziyi kopyalar (40 adım × 10.000 öğe = 400.000 nesne). Ayrıca `redoStack` (`Ctrl+Y` / `Ctrl+Shift+Z`) bulunmamaktadır.
4. **Yalnızca Lightbox İçi Klavye Triyajı (`src/templates/preview.js`, satır 1278–1313):**
   - `/` (arama), `?` (kısayollar), `Ctrl+Z` (geri al) ve `ESC` global çalışır; ancak ok tuşları ve `Space` satır 1299'daki `if (!lbEl.classList.contains("open")) return;` koruması nedeniyle yalnızca Lightbox açıkken aktiftir.
5. **1,5 Saniyelik Short Polling ve Tam Log Tamponu Gönderimi (`src/templates/preview.js` satır 1555–1597, `src/job_runner.py` satır 114–125):**
   - `setInterval(refreshJobs, 1500)` her 1,5 saniyede `GET /api/jobs` isteği atar ve `deque(maxlen=400)` içindeki **tüm 400 satırı** JSON olarak baştan gönderir; istemci de `logBox.textContent = lines.join("\n")` ile tüm log kutusunu baştan yazar.

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **İki Aşamalı DOM Optimizasyonu (Hızlı Kazanım + Sanallaştırma):**
   - **Kısa vadede:** Her karta ayrı `<select>` koymak yerine tek bir paylaşımlı "Hızlı Albüm Seçici" popover'ı kullanılmalı; albüm bölümlerine `content-visibility: auto; contain-intrinsic-size: 1px 600px;` eklenmeli; tek kart üzerindeki `included` veya `selectedKeys` değişikliklerinde `renderAll()` yerine yalnızca ilgili kartın CSS sınıfı (`card.classList.toggle(...)`) ve üst sayaçlar güncellenmelidir (targeted DOM patching).
   - **Orta vadede (1.000+ kart):** Tek bir albüm seçildiğinde veya tüm liste görüntülendiğinde vanilla JS satır-bazlı sanal kaydırıcı (`ResizeObserver` + `requestAnimationFrame` throttle + `overscan = 3` satır) devreye alınmalı; `Shift+Click` indeksleri `renderedCardOrder` yerine doğrudan aktif filtrelenmiş veri dizisine bağlanmalıdır.
2. **Delta Tabanlı Undo/Redo Yığını:**
   - `pushUndoSnapshot()` yerine `applyCommand(patches)` yapısı kurulmalı; yalnızca etkilenen `media_key` öğelerinin `{ before, after }` farkları saklanarak hem `Ctrl+Z` hem `Ctrl+Shift+Z` / `Ctrl+Y` (Redo) sıfır gecikmeyle desteklenmelidir.
3. **Izgara Düzeyinde Klavye Triyaj Modu:**
   - Aktif kart odağı (`focusedMediaKey`) eklenerek ızgarada `←/→/↑/↓` ile gezinme, `Space`/`X` ile dahil et/çıkar, `S` ile çoklu seçim ekleme, `M` ile filtrelenebilir albüm taşıma paleti ve `Enter` ile Lightbox açma kısayolları sağlanmalıdır.
4. **SSE (`GET /api/jobs/stream`) ile Canlı Log ve İlerleme Akışı:**
   - `src/job_runner.py` içine `threading.Condition` + artan sıra numaralı (`seq_id`) olay tamponu eklenip, `src/preview_report.py` üzerinde `Content-Type: text/event-stream; charset=utf-8` ve `Cache-Control: no-cache` başlıklarıyla `GET /api/jobs/stream` ucu açılmalıdır.
   - İstemci `new EventSource("/api/jobs/stream")` ile yalnızca yeni log satırlarını (`logBox.append(document.createTextNode(line + "\n"))`) ekleyerek hem `1500 ms` gecikmesini hem de tekrarlı 400-satır serileştirmesini ortadan kaldırır; bağlantı koparsa `Last-Event-ID` üzerinden kaldığı satırdan otomatik devam eder (eski `/api/jobs` ucu yedek/fallback olarak korunabilir).

---

## 4. Küçük Resim (Thumbnail) Disk Önbelleği Mimarisi: Format Seçimi, LRU Tahliye ve Inode Şişmesini Önleme

### 4.1 Literatür ve Teknik Bulgular

#### 512px Çözünürlükte JPEG vs WebP vs AVIF: Sıkıştırma Oranı, Encode ve Decode Hızı
MDN (*Image file type and format guide*), Kodak/gerçek-dünya sıkıştırma kıyaslamaları ve 2026 tarayıcı motoru ölçütleri (Chrome/Edge/Firefox/Safari) üç format arasındaki temel ödünleşimi net biçimde ortaya koyar:

| Metrik | JPEG (`q=80–85`) | WebP (Lossy `q=80–85`) | AVIF (`q=65–85`, speed 6) |
| --- | --- | --- | --- |
| **Dosya Boyutu (JPEG'e göre)** | Baz (%100) | **%25–34 daha küçük** (bazı testlerde %45–55'e kadar) | **%45–50+ daha küçük** (WebP'den ~%20–30 küçük) |
| **512×512 Tipik Dosya Boyutu** | ~35–55 KB | ~20–35 KB | ~12–22 KB |
| **200.000 Fotoğraf Disk Alanı** | ~7,0 – 11,0 GB | ~4,0 – 7,0 GB | ~2,4 – 4,4 GB |
| **Encode Hızı (8-çekirdek / tekil)** | Çok hızlı (~310 fps) | Hızlı (~42 fps; AVIF'ten 3–4× hızlı) | Yavaş (~14 fps; speed 4'te 10×+ yavaş) |
| **Decode Gecikmesi (Tarayıcı/CPU)** | En hızlı (baz) | Çok hızlı (JPEG'e yakın, donanım/VP8 destekli) | 2–4× daha yüksek CPU maliyeti (yoğun ızgarada TBT riski) |
| **Tarayıcı ve Python Desteği** | %100 evrensel | %97–99+ (tüm modern tarayıcılar + Pillow yerleşik) | %90–95+ (Chrome 85+, Firefox 93+, Safari 16+; Pillow 11.3+ veya `pillow-avif-plugin`) |

**512px yerel önbellek için kritik mimari değerlendirme:**
- Google Fotoğraflar CDN'i (`lh3.googleusercontent.com`) URL sonuna `=w512-h512-no-rw` eklendiğinde görseli **sunucu tarafında doğrudan WebP** olarak servis edebilir; böylece yerel CPU'da yeniden kodlama (transcoding) maliyeti **sıfır** olurken hem ağ indirme süresi hem de disk alanı %25–35 azalır.
- AVIF diskte en küçük boyutu sunsa da, yüzlerce 512px kartın hızla kaydırıldığı yerel bir triyaj ızgarasında AV1 yazılım çözümlemesi (software decode) ana iş parçacığı ve CPU sıcaklığı üzerinde WebP'ye göre 2–4× daha fazla yük yaratır; ayrıca yerel diskten (localhost) servis yapılırken ağ darboğazı olmadığı için **decode hızı dosya boyutundan daha kritiktir**. Bu nedenle **WebP**, yerel yüksek-hızlı fotoğraf triyaj önbelleği için optimum dengedir.

#### Dosya Sistemi Inode Şişmesi, Düz Dizin Darboğazı ve Depolama Stratejileri
50.000–200.000 küçük dosyanın (20–50 KB) tek bir düz dizinde (`thumbnails/`) toplanması işletim sistemleri ve dosya sistemleri üzerinde ciddi yan etkiler doğurur:
- **NTFS (Windows) ve ext4 (Linux) Dizin İşlemleri:** Modern NTFS (B+ tree) ve ext4 (`dir_index` htree) tekil dosya açma (`open()`) işlemlerinde $O(\log N)$ performans verse de, dizin listeleme (`os.walk`, `rglob`, Windows Explorer, yedekleme/antivirüs tarayıcıları) ve dizin girişi parçalanması yüz binlerce dosyada dramatik biçimde yavaşlar. Ayrıca ext4'te silinen dosyaların dizin blokları otomatik küçülmez ve her 16 KiB için sabit inode ayrıldığından milyonlarca küçük dosya disk alanı dolmadan `ENOSPC` (inode tükenmesi) hatasına yol açabilir.
- **2-Seviyeli Hash Parçalama (Directory Sharding):** Git (`.git/objects/ab/cdef...`) ve Nginx/Squid önbelleklerinin (`levels=1:2`) standartlaştırdığı yöntemdir. `sha256(media_key)` veya `media_key` önekine göre `ab/cd/{media_key}.webp` (veya tek seviye 256 klasör `ab/{media_key}.webp` → 200.000 dosyada klasör başına ~781 dosya) kullanmak her alt dizini işletim sistemi dentry önbelleğine sığacak boyutta tutar.
- **Alternatif: Ayrı Bir SQLite BLOB Önbellek Veritabanı (`thumbs_cache.db`):** SQLite'ın resmi kıyaslamasına göre (*35% Faster Than The Filesystem*, `sqlite.org/fasterthanfs.html`), 10–100 KB boyutundaki küçük ikili nesneleri tek bir SQLite veritabanından okumak çoğu masaüstü dosya sisteminde tek tek dosya açıp okumaktan **~%35 daha hızlıdır**, **sıfır inode tüketir** ve `DELETE` + `PRAGMA incremental_vacuum` ile disk alanını tek işlemde yönetir. (Not: Önizleme HTML'si `serve` modunda HTTP üzerinden servis yaptığında `/thumbs/{media_key}` ucu doğrudan bu veritabanından `ETag` + `Cache-Control: immutable` ile akış yapabilir; ancak çevrimdışı tek-dosya HTML açılışı için diskte parçalı dizin yapısı daha uyumludur.)

#### LRU ve Durum Tabanlı Önbellek Tahliyesi (Eviction)
Önbelleğin diskte sınırsız büyümesini önlemek için iki katmanlı bir tahliye politikası önerilir:
1. **Durum Tabanlı (Lifecycle) Tahliye:** `status IN ('organized', 'skipped', 'skipped_video')` olan fotoğrafların küçük resimleri artık analiz veya planlama için gerekli değildir; güvenli biçimde ilk tahliye adaylarıdır.
2. **Boyut Bütçeli LRU (Least Recently Used) Tahliye:** Kullanıcı `cache_max_gb` (ör. 2 GB) gibi bir üst sınır belirlediğinde, son erişim zamanına (`last_accessed_at` veya dosya `mtime` + DB kaydı) göre en eski tamamlanmış/işlenmemiş önbellek girdileri otomatik olarak temizlenir; aktif `pending` ve `analyzed` (planlanmamış) fotoğraflar tahliyeden korunur (pinned).

### 4.2 Mevcut Kod Tabanımızla Bağlantı

`src/auth_and_scraper.py`, `src/config.py`, `src/maintenance.py` ve `src/preview_report.py` incelemesinde aşağıdaki somut yapı gözlemlenmiştir:

1. **Tek Düz Dizin ve Sabit `.jpg` Formatı (`src/auth_and_scraper.py` satır 823, `src/config.py` satır 19):**
   - Küçük resimler `dest = thumbs_dir / f"{item.media_key}.jpg"` biçiminde doğrudan `data/.cache/thumbnails/` altına düz olarak yazılmaktadır. 100.000 fotoğrafta tek dizinde 100.000 dosya birikir; Windows Defender / NTFS dizin taramaları ve `run_doctor()` içindeki `_dir_size_bytes()` (`os.walk`, `src/maintenance.py` satır 139–147) belirgin biçimde yavaşlar.
   - `thumbnail_size_param` varsayılan olarak `"w512-h512-no"` (JPEG) kullanmaktadır; WebP desteği (`-rw`) henüz aktif değildir.
2. **Manuel ve Yalnızca Durum Tabanlı Temizlik (`src/maintenance.py` satır 49–137):**
   - `run_cleanup()` varsayılan olarak `delete_completed_thumbs=False` ile yalnızca geçici `contact_sheets/` dosyalarını temizler. Disk bütçesi bazlı otomatik LRU tahliye mekanizması yoktur.
3. **Statik Önbellek Başlıkları Eksikliği (`src/preview_report.py` satır 376–382):**
   - `PreviewRequestHandler.do_GET` küçük resimleri servis ederken `Cache-Control` veya `ETag` başlığı göndermemektedir; bu da tarayıcının sayfa yenilemelerinde veya yeniden çizimlerde aynı küçük resimleri tekrar tekrar sunucudan istemesine neden olur.

### 4.3 Uygulanabilir Geliştirme Önerileri

1. **256-Kovalı Hash Alt-Dizin Yapısı (Geriye Dönük Uyumlu):**
   - Yeni indirilen küçük resimler `sha1(media_key)[:2]` önekiyle `data/.cache/thumbnails/{h[:2]}/{media_key}.webp` (256 alt dizin; 200.000 fotoğrafta dizin başına ~781 dosya) yoluna kaydedilmelidir.
   - `photos.thumb_path` sütunu zaten tam/göreli yolu sakladığından, mevcut düz dizindeki eski `.jpg` dosyaları kırılmadan yeni yapıyla birlikte sorunsuz çalışır.
2. **CDN Seviyesinde WebP (`w512-h512-no-rw`) + İsteğe Bağlı Yerel Fallback:**
   - `config.browser.thumbnail_size_param` için `"w512-h512-no-rw"` (WebP) seçeneği sunulmalı; yanıt `Content-Type: image/webp` ise `.webp`, değilse `.jpg` uzantısıyla kaydedilmelidir. Bu değişiklik sıfır yerel CPU maliyetiyle disk ve indirme boyutunu **~%30 azaltır**.
3. **HTTP Önbellek Başlıkları (`src/preview_report.py`):**
   - Değişmez (`media_key` anahtarlı) küçük resimler için `Cache-Control: public, max-age=31536000, immutable` başlığı eklenerek tarayıcı bellek/disk önbelleğinden anlık yükleme sağlanmalıdır.
4. **Disk Bütçeli Hibrit LRU + Durum Tahliyesi (`src/maintenance.py`):**
   - `PathsConfig` veya `MaintenanceConfig` içine `thumbnail_cache_max_mb: int = 2048` eklenmeli; tarama (`scan`) sonunda veya `cleanup` çalıştırıldığında bütçe aşılırsa önce `organized`/`skipped_video`, ardından en eski `updated_at` değerine sahip (aktif planda olmayan) küçük resimler LRU sırasıyla silinip `thumb_path = NULL` güncellenmelidir.

---

## 5. Önceliklendirilmiş Uygulama Yol Haritası

| Öncelik | Alan | Somut Değişiklik | Beklenen Etki |
| :---: | --- | --- | --- |
| **P0** | SQLite & Şema | `PRAGMA user_version` göç kapısı + `cache_size`/`mmap_size`/`temp_store` + bileşik indeksler | `/api/status` ve sorgu gecikmelerinde 10×+ düşüş; gereksiz tam-tablo `UPDATE` kalkar |
| **P0** | Web UX | Paylaşımlı tekil albüm seçici popover + `content-visibility: auto` + hedefli DOM güncelleme | 1.000+ kartta DOM düğüm sayısında %90+ azalma, sıfır tıklama takılması |
| **P1** | Ölçeklenme | $N > 5.000$ için `USearch` (`int8` + `mmap`) seyrek $k$-NN grafı ve kural-bazlı `cannot_link` | 100.000 fotoğrafta RAM tüketimi ~90 GB → **< 500 MB** |
| **P1** | Thumbnail Önbelleği | `w512-h512-no-rw` (WebP) + `h[:2]/` 256-kovalı dizin + `Cache-Control: immutable` | ~%30 disk/ağ tasarrufu, inode/dizin darboğazı çözümü, anlık tarayıcı çizimi |
| **P2** | Canlı İzleme & Triyaj | `GET /api/jobs/stream` (SSE) + Delta Undo/Redo (`Ctrl+Y`) + ızgara klavye triyajı | Sıfır polling yükü, anlık log akışı, tam klavye ile hızlı plan düzenleme |
| **P2** | Dayanıklılık | `sqlite3.Connection.backup()` ile `execute`/göç öncesi otomatik çevrimiçi yedek | Sıfır veri kaybı riski, kesintisiz WAL yedeklemesi |

---

## Kaynaklar ve Referanslar

| # | Kaynak / Makale / Dokümantasyon | Alan | Bağlantı (URL) |
| :-: | --- | --- | --- |
| 1 | Douze, M. et al. (2024). *The Faiss Library* (arXiv:2401.08281) | Vektör Arama & Kuantizasyon | https://arxiv.org/abs/2401.08281 |
| 2 | Malkov, Y. A., & Yashunin, D. A. (2018). *Efficient and Robust Approximate Nearest Neighbor Search Using Hierarchical Navigable Small World Graphs* (arXiv:1603.09320) | HNSW Graf İndeksi | https://paperswithcode.co/paper/1603.09320 |
| 3 | Faiss Official Documentation — Research Foundations & Index Guidelines | Vektör İndeksleme | https://faiss.ai/index.html |
| 4 | Garcia, A. (2024). *Introducing sqlite-vec v0.1.0: a vector search SQLite extension that runs everywhere* | `sqlite-vec` Benchmark | https://alexgarcia.xyz/blog/2024/sqlite-vec-stable-release/index.html |
| 5 | Nadhebe. *Embedded Vector Search Compared: SQLite-vec vs USearch vs LanceDB vs HNSWLib* | Gömülü Vektör Kıyaslaması | https://www.nadhebe.com/comparisons/embedded-vector-search-sqlite-vec-usearch-lancedb-hnswlib |
| 6 | Vardanian, A. *RetriEval — Vector Search Engine Benchmark Suite (USearch, FAISS, cuVS)* | Kuantizasyon & SIMD | https://github.com/ashvardanian/RetriEval |
| 7 | SQLite Official Documentation — *Write-Ahead Logging (WAL)* | SQLite WAL | https://www.sqlite.org/wal.html |
| 8 | SQLite Official Documentation — *Pragma Statements Supported by SQLite* | SQLite `PRAGMA` | https://www.sqlite.org/pragma.html |
| 9 | SQLite Official Documentation — *35% Faster Than The Filesystem* | SQLite vs Küçük Dosyalar | https://www.sqlite.org/fasterthanfs.html |
| 10 | Python 3 Documentation — `sqlite3.Connection.backup` | Çevrimiçi Yedekleme | https://docs.python.org/3.9/library/sqlite3.html#sqlite3.Connection.backup |
| 11 | Sesame Disk. *Performance Tuning SQLite for High-Throughput Applications* | WAL & `PRAGMA` Ölçütleri | https://sesamedisk.com/sqlite-performance-tuning-high-throughput |
| 12 | SQLite Hardening. *PRAGMA Optimization Guide* | İş Yükü Profilleri | https://productionhardening.org/wal-optimization-concurrency-tuning/pragma-optimization-guide |
| 13 | MDN Web Docs — *Using Server-Sent Events (`EventSource`)* | SSE Protokolü | https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events |
| 14 | web.dev — *`content-visibility`: the new CSS property that boosts your rendering performance* | DOM Çizim Optimizasyonu | https://web.dev/articles/content-visibility |
| 15 | web.dev — *Virtualize large lists with react-window* (Windowing prensipleri) | Sanal Kaydırma | https://web.dev/articles/virtualize-long-lists-react-window |
| 16 | MDN Web Docs — *Image file type and format guide* (JPEG, WebP, AVIF) | Görsel Formatları | https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Image_types |
| 17 | media-delivery.com — *AVIF vs WebP Compression Benchmarks (Kodak suite)* | Sıkıştırma & Decode Ölçütü | https://www.media-delivery.com/core-media-fundamentals-next-gen-formats/avif-vs-webp-compression-benchmarks |
| 18 | God of Tools (2026). *WebP vs AVIF vs JPEG XL Benchmark* | CPU Decode Maliyeti | https://www.godoftools.com/blog/webp-vs-avif-vs-jpeg-xl-benchmark |
| 19 | Tsai, C.-C. et al. (SOSP 2015). *How to Get More Value From Your File System Directory Cache* | Dosya Sistemi Dizin Önbelleği | https://www.cs.unc.edu/~porter/pubs/sosp15-final-onecol.pdf |
| 20 | kindatechnical. *How a File System Lays Out Data: Extents, Directories, ext4 and XFS* | ext4/NTFS Inode & Sharding | https://kindatechnical.com/operating-systems/lesson-69-ntfs-deep-dive.html |
