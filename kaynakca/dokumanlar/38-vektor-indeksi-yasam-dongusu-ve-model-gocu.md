# 38. Vektör İndeksi Yaşam Döngüsü ve Model Göçü (Vector Index Lifecycle & Model Migration)

> **Domain Kapsamı:** Çoklu gömme (embedding) sağlayıcıları (`gemini-embedding-001` 3072d / MRL 768d, `ollama:bge-m3` 1024d, `local_tfidf` 256d/384d) arasında geçiş yapıldığında ortaya çıkan karma model ve karma boyut (mixed-model / mixed-dimension) zehirlenmesini önleyen doğrulama koruyucuları (guardrails), çalışan centroid'leri silmeden sıfır kesintili (zero-downtime) aşamalı yeniden gömme ve çok modelli vektör önbelleği (`photo_embeddings` / blue-green) göç mimarisi ile API kotasının tıkandığı senaryolarda eski ve yeni vektör uzaylarını köprüleyen modeller arası uzay hizalama (Orthogonal Procrustes, Linear Ridge Mapping, Relative Representations, CKA — Centered Kernel Alignment) yöntemleri.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Karma Model ve Karma Boyut Vektör Korumaları (Mixed-Model & Mixed-Dimension Guardrails)

Üretim vektör indekslerinde ve yerel SQLite BLOB önbelleklerinde en sinsi hata sınıfı, sistemin hata fırlatmadan **sessizce anlamsız benzerlik skorları üretmesidir** (*silent cross-space ranking*). Literatür ve saha mühendisliği notları (Palinode #222, LightRAG `vector_space.py`, Adroit Consulting 2026, Nalar.dev 2026) bu sorunun iki ayrı biçimde ortaya çıktığını göstermektedir:

1. **Boyut Uyuşmazlığı (Dimension Skew — Gürültülü Hata):** Örneğin `gemini-embedding-001` (3072d) ile `ollama:bge-m3` (1024d) veya `local_tfidf` (256d) vektörleri aynı matrise (`np.stack`) sokulmaya çalışıldığında şekil uyuşmazlığı hatası oluşur ya da yazma yolu başarısız olur. Bu görece "iyi" senaryodur çünkü sessizce yanlış sıralama üretmek yerine patlar; ancak kısmi önbellek güncellemelerinde eksik vektörlü öğelerin kümelemeden düşmesine yol açabilir.
2. **Eşit Boyutlu Farklı Model Uzayı (Equal-Dimension Space Skew — Sessiz Bozulma):** İki farklı modelin aynı boyutta çıktı vermesi (örneğin iki farklı 768d veya 1024d model ya da aynı modelin farklı `task_type`/talimat ön-eki ile üretilmiş sürümleri), koordinat eksenlerinin aynı anlamsal temele (basis) sahip olduğu anlamına gelmez. `A-query · B-document` iç çarpımı geometrik olarak tanımlı olsa da anlamsal olarak geçersizdir; kosinüs benzerliği `0.8` iki farklı modelde aynı alaka olasılığını temsil etmez. Bu durumda indeks yanıt verir, gecikme normal görünür, ancak ilk sorgudan itibaren sıralama ve eşik kararları bozulur.

#### Tam Kodlama Sözleşmesi (Encoding Contract) ve Kanıtlanabilir Köken (Provenance)
RAG ve vektör indeksleme mühendisliğinde (RAG Engineering 04, Open for AI 2026) tekil vektör boyutunun değil, **tam kodlama sözleşmesinin** bir bütün olarak kimliklendirilmesi gerekir:
* **Model Kimliği ve Revizyonu:** Sağlayıcı + kanonik model adı + sürüm/revizyon etiketi.
* **Çıktı Boyutu ve Kısaltma Politikası:** İstenen `output_dimensionality` değeri.
* **Normalizasyon ve Metrik:** L2 normalizasyon durumu, kosinüs / iç çarpım / Öklid metriği.
* **Rol / Talimat Ön-Eki ve Metin Hazırlama Revizyonu:** Sorgu/belge asimetrik ön-ekleri (`task_type`), metin şablonu (ör. fotoğraf özeti + kişi etiketleri + konum birleştirme formatı).

Bu alanların kanonik bir özeti (digest/profile) indeks metadatasına ve ideal olarak her satıra kaydedilmeli; okuma/sorgu zamanında aktif konfigürasyonla uyuşmazlık saptandığında **sessizce devam etmek yerine açık ve eyleme geçirilebilir bir hata veya kontrollü yeniden hesaplama** tetiklenmelidir.

#### Matryoshka Representation Learning (MRL) Kuralları ve `gemini-embedding-001` Tuzağı
Kusupati vd. (NeurIPS 2022, arXiv:2205.13147) tarafından önerilen **Matryoshka Representation Learning (MRL)**, gömme vektörünü iç içe geçmiş (nested) alt-vektörlerin tek başına anlamlı olacak şekilde eğitilmesini sağlar. Bu sayede `gemini-embedding-001` gibi MRL destekli modellerde `output_dimensionality` parametresiyle 3072d'den 1536d veya 768d'ye düşmek sıfırdan yeniden eğitim gerektirmez. Ancak kritik iki mühendislik kuralı vardır:
* **Keyfi Kısaltma Yasağı:** Yalnızca MRL ile eğitilmiş modellerin ön-ekleri kısaltılabilir; MRL desteği olmayan bir modelin (`bge-m3` dışı rastgele bir yoğun model veya `TruncatedSVD` çıktısı) ilk $k$ bileşenini kesmek vektör yapısını tahrip eder. Her boyut adayı ayrı bir vektör uzayı olarak ele alınmalıdır.
* **MRL Sonrası Zorunlu L2 Yeniden Normalizasyon:** Google Gemini API dokümantasyonuna göre `gemini-embedding-001` tam boyutlu (3072d) çıktıyı otomatik L2-normalize döndürürken, `output_dimensionality < 3072` (ör. 768d veya 1536d) istendiğinde döndürülen alt-vektörün L2 normu 1.0'ın altına düşer (tipik olarak ~0.58 civarı). İstemci tarafında manuel L2 normalizasyonu yapılmazsa kosinüs/nokta çarpım sıralamaları ve eşik değerleri ciddi biçimde bozulur. Öte yandan, **elde zaten önbelleğe alınmış 3072d `gemini-embedding-001` vektörü varsa**, API'ye hiç yeni çağrı yapmadan istemci tarafında `normalize(vec[:768])` işlemiyle MRL alt-boyutuna sıfır maliyetle dönüştürülebilir.

---

### 1.2. Sıfır Kesintili Aşamalı Yeniden Gömme ve Vektör Önbelleği Göçü (Zero-Downtime Staged Re-Embedding)

Mevcut gömme sütununun veya koleksiyonunun yerinde silinip üzerine yazılması (*in-place overwrite*), göç sırasında kota tükenmesi, ağ kesintisi veya kalite gerilemesi yaşandığında çalışan indeksin ve albüm centroid'lerinin tamamen kaybolmasına neden olur. Üretim sistemlerinde (Qdrant Embedding Migration, AlloyDB AI, Azure AI Search, pgvector üretim kılavuzları) üç temel mimari desen öne çıkar:

1. **Mavi/Yeşil Koleksiyon veya Tablo (Blue-Green Collections / Tables):** Eski model `v1` için ayrı, yeni model `v2` için ayrı bir koleksiyon/tablo oluşturulur. Canlı trafik `v1` üzerinden akarken `v2` arka planda doldurulur; doğrulama sonrası atomik bir işaretçi/alias değişikliğiyle okuma trafiği `v2`'ye çevrilir. Geri dönüş (rollback) anlıktır çünkü `v1` dokunulmadan durur.
2. **Adlandırılmış Vektörler / Gölge Sütunlar (Named Vectors / Shadow Columns):** Aynı kayıt/tablo içinde `embedding_v1` yanında `embedding_v2` gölge sütunu açılır (ör. Qdrant 1.18+ Named Vectors veya PostgreSQL `ALTER TABLE ... ADD COLUMN embedding_v2`). Yük (payload) ve birincil kimlikler kopyalanmaz. Göç tamamlanıp doğrulandıktan sonra eski sütun düşürülür.
3. **Çok Modelli Normalize Vektör Önbellek Tablosu (Multi-Model Vector Cache Table):** Özellikle yerel SQLite tabanlı uygulamalarda tek bir `embedding_blob` sütunu yerine `(entity_key, model_id, dim, text_hash, vec_blob, updated_at)` bileşik birincil anahtarına sahip ayrı bir önbellek tablosu (`photo_embeddings` ve `album_centroids`) tutmak en esnek yaklaşımdır. Kullanıcı `gemini-embedding-001` (3072d) ↔ `gemini-embedding-001` (MRL 768d) ↔ `ollama:bge-m3` (1024d) arasında istediği kadar gidip gelebilir; hiçbir modelin önbelleği diğerini ezmez.

#### Artımlı, Kota Dostu Arka Plan Doldurma (Quota-Paced Backfill) Kuralları
* **Önce Çift Yazma (Dual-Write), Sonra Filigran (Watermark), Ardından Kaynaktan Backfill:** Yeni gelen veya güncellenen öğeler her iki aktif modele de yazılır; geçmiş veriler ise eski vektörden değil doğrudan **kaynak metinden (source of truth)** okunarak yeniden gömülür.
* **Silme / Bayatlama Tuzağı (The Delete & Stale-Update Trap):** Backfill işlemi uzun sürerken bir fotoğraf gürültü (noise) olarak işaretlenir veya metni güncellenirse, eski bir snapshot'tan okuyan backfill işçisi güncel kaydın üzerine yazmamalıdır. Çözüm: Kayıt bazlı `content_hash` / sürüm damgası kontrolü ile koşullu upsert (*upsert only if text_hash matches current source*).
* **Kaldığı Yerden Devam Edilebilirlik (Checkpoint & Idempotency):** Her batch sonrasında atomik veritabanı işlemiyle ilerleme kaydedilir (`WHERE target_model_row IS NULL` veya cursor). API hız sınırları (429 / günlük kota) için üstel geri çekilme (exponential backoff + jitter) uygulanır; kota dolduğunda işlem mevcut `v1` indeksini bozmadan temiz şekilde durur.
* **Gölge Okuma ve Kalite Kapısı (Shadow Reads & Quality Gates):** Tam kesim (cutover) öncesi aynı sorgu kümesi hem `v1` hem `v2` üzerinde kendi uyumlu sorgu vektörleriyle çalıştırılıp Top-k örtüşme (overlap) ve küme tutarlılığı ölçülür; yalnızca tüm öğeler hazır olduğunda veya kalite kapısı geçildiğinde aktif model bayrağı atomik olarak değiştirilir.

---

### 1.3. Modeller Arası Gömme Uzayı Hizalama (Cross-Model Embedding Space Alignment)

Tam yeniden gömmenin API kotası, maliyet veya çevrimdışı kısıtlar nedeniyle bloke olduğu durumlarda, eski model (`X` uzayı) ile yeni model (`Y` uzayı) arasında doğrudan benzerlik hesaplayabilmek için **uzay hizalama (latent space alignment)** teknikleri kullanılır:

#### 1) Hizalama Öncesi Geometrik Uyumluluk Testi: CKA (Centered Kernel Alignment)
Kornblith vd. (ICML 2019, PMLR 97) tarafından tanıtılan **Centered Kernel Alignment (CKA)**, farklı boyut ve mimarilere sahip iki sinir ağı temsil uzayının benzerliğini ölçer. Klasik Canonical Correlation Analysis (CCA), veri noktası sayısı boyut sayısından küçükken ($n < d$) anlamlı ölçüm yapamazken, CKA bu kısıttan muaftır ve iki uzayın çiftler arası benzerlik matrislerinin (representational similarity matrices) tutarlılığını $[0, 1]$ aralığında ölçer:
$$\text{CKA}(K, L) = \frac{\text{HSIC}(K, L)}{\sqrt{\text{HSIC}(K, K)\,\text{HSIC}(L, L)}}$$
burada lineer CKA için $K = \tilde{X}\tilde{X}^\top$ ve $L = \tilde{Y}\tilde{Y}^\top$ merkezlenmiş (mean-centered) Gram matrisleridir. Araştırmalar (arXiv:2610.09411v2, Maniparambil vd. CVPR 2024), iki uzay arasındaki yüksek CKA değerinin, az sayıda veya sıfır eşleşmiş örnekle bile doğrusal/ortogonal hizalamanın başarılı olup olmayacağını güçlü biçimde öngördüğünü göstermektedir. Yani CKA, bir "hizalamaya değer mi?" ön-kapısı (gate) olarak kullanılabilir.

#### 2) Ortogonal Procrustes Dönüşümü (Orthogonal Procrustes)
Maystre vd. (arXiv:2510.13406, 2025) ve *Canonicalizing Multimodal Contrastive Representation Learning* (arXiv:2602.17584) çalışmaları, benzer veri üzerinde eğitilmiş farklı gömme modellerinin iç geometrilerinin (çiftler arası iç çarpımların) büyük ölçüde korunduğunu ve merkezlenmiş, L2-normalize edilmiş çapraz örnek (anchor set) çiftleri $\{x_i, y_i\}_{i=1}^N$ üzerinden kapalı formda bir **Ortogonal Procrustes** dönüşümü $\hat{Q}$ ile hizalanabileceğini kanıtlamıştır:
$$\hat{Q} = \arg\min_{Q^\top Q = I} \|\tilde{Y} - Q\tilde{X}\|_F^2$$
Çözüm, çapraz kovaryans matrisi $M = \tilde{Y}\tilde{X}^\top$'nin Tekil Değer Ayrışımı (SVD) ile elde edilir:
$$U \Sigma V^\top = \text{SVD}(M) \implies \hat{Q} = U I_{\tilde{d} \times d} V^\top$$
* **Özellikleri:** Ortogonal dönüşüm kaynak uzayın kendi iç açılarını ve normlarını bozmaz (izometri). $d < \tilde{d}$ veya $d > \tilde{d}$ durumlarında dikdörtgen birim matris $I_{\tilde{d} \times d}$ sayesinde yarı-ortogonal (semi-orthogonal) izdüşüm doğal olarak çalışır.

#### 3) Genel Doğrusal / Ridge İzdüşümü ve Çoklu Model Evreni (Linear Mapping & GCPA)
Lähner ve Moeller (PMLR 243, 2024), farklı mimarilerden gelen uzayların her zaman katı biçimde izometrik olmadığını, bu nedenle katı ortogonal kısıt yerine **regülarize edilmiş doğrusal dönüşümün (Ridge Regression: $\min_W \|Y - XW\|_F^2 + \lambda\|W\|_F^2$)** pratikte daha sıkı hizalama sağlayabildiğini göstermiştir. Benzer şekilde Achara vd. (ICML 2026, PMLR 306), $M \ge 3$ modelin hizalanması için **Generalized Procrustes Analysis (GPA)** tabanlı ortak bir evren üzerine yön düzeltmesi ekleyen **GCPA (Geometry-Corrected Procrustes Alignment)** yöntemini önermiştir.

#### 4) Göreceli Temsiller (Relative Representations — Anchor-Based Stitching)
Moschella vd. (2023) ve Maiorca vd. (NeurIPS 2023) tarafından geliştirilen **Relative Representations** yaklaşımı, mutlak koordinat sistemini dönüştürmek yerine her iki uzayda da ortak bilinen küçük bir **çapa kümesi (anchor set $A$, örn. 64–256 adet çift gömülmüş fotoğraf/albüm)** seçer. Her vektör, bu çapalarla olan kosinüs benzerlikleri vektörüne dönüştürülür:
$$X_{\text{rel}} = X_{\text{abs}} \cdot A_X^\top, \qquad Y_{\text{rel}} = Y_{\text{abs}} \cdot A_Y^\top$$
Böylece farklı boyutlara ($3072\text{d}$ ve $1024\text{d}$) sahip iki model, aynı $|A|$ boyutlu göreceli uzayda eğitim gerektirmeden doğrudan karşılaştırılabilir.

#### 5) Geriye Dönük Uyumlu Temsil Öğrenimi (Backward-Compatible Training — BCT)
Shen vd. (CVPR 2020), büyük galerilerde yeniden gömme (backfill) maliyetini ortadan kaldırmak için yeni modelin eski modelle doğrudan karşılaştırılabilir uzayda eğitilmesini sağlayan BCT çerçevesini sunmuştur. Hazır API/yerel modellerde (Gemini, Ollama `bge-m3`) ağırlıkları yeniden eğitemediğimiz için, pratik uygulamamızda **eğitimsiz (training-free) post-hoc yöntemler** (Anchor-tabanlı Orthogonal Procrustes / Ridge Mapping + CKA kalite kapısı) uygulanabilir çözümdür.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Kod tabanımızdaki ilgili modüller (`src/db_schema.py`, `src/database.py`, `src/embeddings.py`, `src/cluster_planner.py`, `src/config.py`, `src/maintenance.py`, `src/album_auditor.py`) incelendiğinde aşağıdaki somut bulgular ve açıklar tespit edilmiştir:

1. **Tek Sütunlu Üzerine Yazma Mimarisi (`src/db_schema.py`, `src/database.py`):**
   * `albums` tablosu (satır 18–20) tek bir `centroid_blob BLOB`, `embedding_model TEXT`, `embedding_dim INTEGER` üçlüsüne sahiptir.
   * `vision_analyses` tablosu (satır 100–102) tek bir `embedding_blob BLOB`, `embedding_model TEXT`, `embedding_dim INTEGER` üçlüsüne sahiptir.
   * Kullanıcı `config.yaml` içinde sağlayıcıyı `gemini` (3072d) yerine `ollama` (`bge-m3`, 1024d) veya MRL `embedding_output_dim: 768` yaptığında ve `plan` çalıştırdığında, `db.update_photo_embeddings_batch` ve `db.update_album_centroid` mevcut BLOB'ların **üzerine yazar**. Eski modelin vektörleri kalıcı olarak silinir; geri dönülmek istendiğinde tüm API kotası yeniden harcanmak zorunda kalır.

2. **`_is_cached_embedding_compatible` MRL Boyut Körlüğü (`src/cluster_planner.py`):**
   * Satır 725'te `eff_provider, eff_emb_model, _ = resolve_effective_embedding_spec(...)` çağrılırken 3. dönüş değeri olan `expected_output_dim` (`config.vision.embedding_output_dim`) `_` ile atılmaktadır.
   * Satır 662–678'deki `_is_cached_embedding_compatible` fonksiyonu yalnızca `stored_dim == actual_dim` ve `stored_model == eff_model` kontrolü yapar; aktif `expected_output_dim` ile karşılaştırmaz!
   * **Sonuç:** Önbellekte `gemini-embedding-001` ile üretilmiş `3072d` vektörler varken kullanıcı `embedding_output_dim: 768` ayarladığında, eski 3072d kayıtlar "uyumlu" sayılır; yalnızca yeni fotoğraflar 768d üretilir. Ardından satır 1118–1160'taki `dominant_dim` mekanizması devreye girer ve `only_cached_embeddings=True` ise azınlıkta kalan yeni 768d (veya eski 3072d) vektörleri sessizce plandan düşürür; `False` ise çoğunluk boyutuna uymayanları yeniden API çağrısıyla gömer. Oysa MRL sayesinde 3072d → 768d dönüşümü **sıfır API çağrısıyla** `normalize_vector(vec[:768])` ile yerel olarak yapılabilir!

3. **Eşit Boyutlu Farklı Modeller ve Eksik Provenance (`src/cluster_planner.py`, `src/album_auditor.py`, `src/maintenance.py`):**
   * `src/cluster_planner.py` satır 676–677: `if stored_model is None: return eff_provider == "gemini"` varsayımı, `embedding_model` sütunu `NULL` olan eski veya bozuk satırları otomatik olarak Gemini sayar; eğer o satır aslında 768d MRL veya başka bir modeldense yalnızca `all_dims` kontrolüne yakalanır.
   * `src/album_auditor.py` satır 209 & 228: `_unpack_norm_centroid(row["centroid_blob"])` çağrısında `embedding_model` hiç kontrol edilmez; yalnızca `len(shapes) == 1` kontrolü yapılır. Farklı iki 1024d veya 768d modelden gelen albüm centroid'leri varsa ABTT ve benzerlik denetimi sessizce yanlış uzayları karşılaştırır; farklı boyutlar varsa ABTT tamamen atlanır.
   * `src/maintenance.py` satır 316 & 327: Kota tahmininde `(not a["embedding_model"] or ...)` yerine `(a["embedding_model"] and a["embedding_model"] != eff_model)` yazıldığı için `embedding_model IS NULL` olan veya `embedding_dim != expected_output_dim` olan satırlar yeniden gömme tahminine dahil edilmez.

4. **`local_tfidf` Boyut ve Tekrarlanabilirlik Sınırı (`src/embeddings.py`):**
   * `fit_transform_local_tfidf` (satır 156–181) varsayılan `max_dim: int = 256` kullanır (`n_samples - 1` ile sınırlıdır) ve her çalıştırmada korpusa bağlı yeni bir `TruncatedSVD` uzayı kurar; bu nedenle `local_tfidf` vektörleri kalıcı önbelleğe yazılmaz ve başka modellerle doğrudan birleştirilemez.

---

## 3. Önerilen İyileştirmeler (P0 / P1 / P2)

### P0 — Acil Hata Önleme ve MRL / Provenance Koruması
1. **Tam Kodlama Sözleşmesi Kontrolü (`_is_cached_embedding_compatible`):**
   * `resolve_effective_embedding_spec` fonksiyonundan dönen `expected_output_dim` değerini `cluster_planner.py` ve `maintenance.py` içinde aktif olarak kullanın.
   * `stored_model is None` durumunda varsayılan kabul yerine "legacy/unknown provenance" uyarısı verin (veya yalnızca boyut 3072 ise açıkça `gemini-embedding-001` olarak etiketleyip/doğrulayıp kullanın).
   * `album_auditor.py` içinde albüm centroid'lerini yüklerken `embedding_model` + `embedding_dim` uyumluluğunu doğrulayın; karma model varsa audit adımında sessiz karşılaştırma yapmak yerine kullanıcıyı uyarın.
2. **Sıfır Maliyetli MRL Yerel Dilimleme (Client-Side MRL Truncation):**
   * Aktif model `gemini-embedding-001` ve `expected_output_dim < 3072` (örn. 768 veya 1536) ise, önbellekte 3072d (veya `> expected_output_dim`) vektör bulunduğunda API'ye gitmek yerine `normalize_vector(vec[:expected_output_dim])` ile anında ve ücretsiz uyarlayın.
3. **Kota Tahmincisi Düzeltmesi (`src/maintenance.py`):**
   * `albums_need_emb` ve `photos_need_emb` sayaçlarında `embedding_dim != expected_output_dim` ve `embedding_model IS NULL` durumlarını da hesaba katın.

### P1 — Çok Modelli Vektör Önbelleği ve Sıfır Kesintili Göç Altyapısı
1. **Normalize Çok Modelli Önbellek Tabloları (`photo_embeddings` ve `album_centroids`):**
   * `src/db_schema.py` içine `(media_key, model_tag, dim, text_hash, vec_blob, updated_at)` şemasına sahip `photo_embeddings` ve `(album_media_key, model_tag, dim, text_hash, centroid_blob, updated_at)` şemasına sahip `album_centroids` tabloları ekleyin.
   * Mevcut `vision_analyses.embedding_blob` ve `albums.centroid_blob` sütunlarını aktif (working) okuma alanı olarak koruyup, model değiştirildiğinde eski modelin verisini yeni tablolarda saklayarak **geri dönüşü (rollback) anlık ve ücretsiz** hale getirin.
2. **Artımlı, Kota Dostu `migrate-embeddings` / Backfill Komutu:**
   * `text_hash` (SHA-256) tabanlı artımlı doldurma ile yalnızca eksik veya metni değişmiş öğeleri batch'ler halinde (`--batch-size`, `--max-requests`) yeni modelle gömen, `DailyQuotaExhaustedError` veya 429 aldığında o ana kadarki checkpoint'i koruyup mevcut `vision_analyses` / `albums` aktif indeksini bozmayan bir göç hattı kurun.
   * Tüm fotoğraflar ve albüm centroid'leri yeni modelde %100 hazır olduğunda atomik kesim (cutover) yapın.

### P2 — Kota Kısıtlı Senaryolarda Modeller Arası Uzay Köprüleme (Cross-Model Alignment)
1. **Çapa Tabanlı Ortogonal Procrustes / Ridge Köprüsü (Anchor-Based Alignment):**
   * Kullanıcı `gemini-embedding-001` → `ollama:bge-m3` veya yeni bir Gemini sürümüne geçerken yalnızca küçük bir çapa kümesini (ör. tüm albüm centroid metinleri + örneklenen 128–256 fotoğraf özeti) yeni modelle gömebiliyorsa:
     * Önce ortak çapa kümesi üzerinde **Lineer CKA** hesaplayın.
     * CKA eşiği (ör. $\ge 0.65$) geçilirse, eski uzaydaki kalan fotoğraf vektörlerini yeni uzaya taşımak için SVD tabanlı **Orthogonal Procrustes** (veya boyut farkı büyükse L2-regülarize **Ridge Regression**) matrisi $W$ öğrenin; eşik altındaysa kullanıcıya tam yeniden gömme önerin.
2. **Gölge Okuma Kalite Kapısı (Shadow Eval):**
   * Model geçişlerinde mevcut albüm eşleşmelerinin Top-1 / Top-3 örtüşme oranını (`overlap@k`) raporlayarak yeni modelin mevcut eşiklerle (`merge_min_similarity`, `existing_album_min_similarity`) uyumlu olup olmadığını planlama öncesi doğrulayın.

---

## 4. Kaynaklar ve Referanslar

| # | Başlık | Yazar / Kurum | Özet / Katkı | URL |
| :--- | :--- | :--- | :--- | :--- |
| 1 | **Switching embedding models silently mixes two embedding spaces in one index (Issue #222)** | Palinode (GitHub) | Aynı/farklı boyutlu model geçişlerinde sessiz çapraz uzay sıralama hatası analizi | https://github.com/phasespace-labs/palinode/issues/222 |
| 2 | **LightRAG `vector_space.py` — Embedding-space provenance** | HKUDS / LightRAG | Boyutun kimlik olmadığı, model+boyutun birlikte doğrulanması (`assert_vector_space_matches`) | https://github.com/HKUDS/LightRAG/blob/main/lightrag/kg/vector_space.py |
| 3 | **RAG Engineering 04: Embedding Models and Vector Index Compatibility** | Binzhan Go | Tam kodlama sözleşmesi (encoder ID, revizyon, boyut, normalizasyon, talimat ön-eki) | https://binzhango.github.io/posts/2026/09-05-rag-engineering-04-embedding-profile-index-contract |
| 4 | **You Cannot Mix Two Vector Spaces: The Re-Embed Playbook** | Adroit Consulting | Kısmi backfill, yazma/okuma skew ve MRL kısaltma tuzakları | https://adroit.io/field-notes/embedding-migration-dual-index-2026 |
| 5 | **Similarity, Indexing, and Space Migration** | AI-Agent-Engineer | Katmanlı göç deneyleri ve yerinde karma yazmanın neden güvensiz olduğu | https://gaos6e.github.io/AI-Agent-Engineer/en/embeddings/04-similarity-indexing-and-space-migration |
| 6 | **Model, Dimension, and Normalization Selection** | AI-Agent-Engineer | MRL kısaltma ve yeniden normalizasyon kuralları | https://gaos6e.github.io/AI-Agent-Engineer/en/embeddings/02-model-dimension-and-normalization |
| 7 | **Treat Embedding Model Changes as Index Migrations** | Nalar.dev | Model sürümünü indeks şemasının parçası sayma ve dual-index sınırı | https://nalar.dev/treat-embedding-model-changes-as-index-migrations |
| 8 | **Embeddings and Vector Databases: Enterprise Guide** | Open for AI | Paralel aday indeks ile sıfır karışımlı model göçü adımları | https://openforai.com/insights/embeddings-vector-databases |
| 9 | **Best practices for vector indexes** | Amazon Web Services (DynamoDB) | Çoklu indeks ile modelleri yan yana kıyaslama ve göç | https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/VectorSearchBestPractices.html |
| 10 | **Matryoshka Representation Learning (NeurIPS 2022)** | Kusupati et al. (UW / Google / Harvard) | İç içe geçmiş alt-vektör temsilleri (MRL) temel makalesi | https://arxiv.org/abs/2205.13147 |
| 11 | **Migrate to a New Embedding Model with Zero Downtime in Qdrant** | Qdrant | Blue-green koleksiyonlar ve Named Vectors ile sıfır kesintili göç | https://qdrant.tech/documentation/tutorials-operations/embedding-model-migration |
| 12 | **Qdrant Embedding Migration Without Downtime** | Noor Yasser | Dual-write, devam ettirilebilir (resumable) backfill ve atomik alias değişimi | https://nooryasser.com/articles/qdrant-embedding-model-migration-zero-downtime |
| 13 | **Embedding model migration best practices guide** | Microsoft Learn (Azure AI Search) | İkinci vektör alanı vs ayrı indeks ödünleşimleri ve tutarlılık | https://learn.microsoft.com/en-us/azure/search/vector-search-how-to-migrate-embedding-models |
| 14 | **Upgrade Embedding Models in AlloyDB AI with Zero Downtime** | Google Cloud Blog | `text-embedding-005` (768d) → `gemini-embedding-001` (3072d) canlı göç | https://cloud.google.com/blog/products/databases/upgrade-embedding-models-in-alloydb-ai-with-zero-downtime |
| 15 | **Embedding Model Migration: Re-Index 10M+ Vectors With No Downtime** | LongShortLabs | Dual-write → watermark → kaynaktan backfill sıralaması ve silme tuzağı | https://insights.longshortlabs.com/articles/embedding-model-migration |
| 16 | **Embeddings rot too. Running pgvector in production.** | Omiid.me | Gölge sütun (`embedding_v2`), `isNull` ile devam ettirilebilir backfill ve kesim | https://omiid.me/notebook/64/embeddings-rot-too-running-pgvector-in-production |
| 17 | **Re-Embedding Migration: Upgrade RAG Indexes Safely** | Formation Blog | Sürüm sıralı idempotent upsert, tombstone ve gölge okuma doğrulaması | https://formation.dev/blog/embedding-model-upgrade-migration |
| 18 | **Embed v3 retires on Azure Feb 15: a dual-index re-embedding plan** | Infro.io | Kota kısıtlı throttle edilmiş backfill, checkpoint ve `doc_version` kontrolü | https://infro.io/blog/embed-v3-retires-on-azure-feb-15-a-dual-index-re-embedding-plan |
| 19 | **When Embedding Models Meet: Procrustes Bounds and Applications** | Maystre et al. (UiPath / Spotify, 2025) | Ortogonal Procrustes son-işleme ile farklı gömme modellerini hizalama sınırları | https://arxiv.org/html/2510.13406 |
| 20 | **Canonicalizing Multimodal Contrastive Representation Learning** | arXiv:2602.17584 | SVD tabanlı Ortogonal Procrustes ($Q = U I_{\tilde{d}\times d} V^\top$) ile geri uyumlu model yükseltme | https://arxiv.org/html/2602.17584 |
| 21 | **Multi-Way Representation Alignment (ICML 2026)** | Achara et al. (PMLR 306) | 3+ model için GPA ve Geometry-Corrected Procrustes Alignment (GCPA) | https://proceedings.mlr.press/v306/achara26a.html |
| 22 | **On the Direct Alignment of Latent Spaces (2024)** | Lähner & Moeller (PMLR 243) | İzometrik olmayan uzaylarda doğrusal dönüşümün ortogonal kısıta üstünlüğü | https://proceedings.mlr.press/v243/lahner24a/lahner24a.pdf |
| 23 | **Latent Space Translation via Semantic Alignment (NeurIPS 2023)** | Maiorca et al. | Çapa kümesi (anchor set) üzerinden göreceli temsillerle sıfır-atış uzay çevirisi | https://proceedings.neurips.cc/paper_files/paper/2023/file/ad5fa03c906ca15905144ca3fbf2a768-Paper-Conference.pdf |
| 24 | **Similarity of Neural Network Representations Revisited (ICML 2019)** | Kornblith et al. (PMLR 97) | Yüksek boyutlu temsil uzayları için Centered Kernel Alignment (CKA) metriği | https://proceedings.mlr.press/v97/kornblith19a.html |
| 25 | **Shared Geometry As A Rosetta Stone: Cross-Modal Alignment Without Paired Data** | arXiv:2610.09411v2 | Eşleşmemiş veride Wasserstein Procrustes ve CKA'nın hizalama başarısını öngörmesi | https://arxiv.org/html/2610.09411v2 |
| 26 | **Do Vision and Language Encoders Represent the World Similarly? (CVPR 2024)** | Maniparambil et al. | Yerel CKA metriği ile hizalanmamış uzaylar arası sıfır-atış eşleştirme | https://openaccess.thecvf.com/content/CVPR2024/papers/Maniparambil_Do_Vision_and_Language_Encoders_Represent_the_World_Similarly_CVPR_2024_paper.pdf |
| 27 | **Unsupervised Alignment of Embeddings with Wasserstein Procrustes (AISTATS 2019)** | Grave et al. (PMLR 89) | Ortogonal + permütasyon matrisi ile gözetimsiz gömme hizalama | https://proceedings.mlr.press/v89/grave19a.html |
