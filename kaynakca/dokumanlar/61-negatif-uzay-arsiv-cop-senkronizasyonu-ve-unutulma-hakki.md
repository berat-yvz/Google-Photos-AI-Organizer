# Alan 61: Negatif Uzay Temizliği, Arşiv/Çöp Senkronizasyonu ve Unutulma Hakkı

*Katalog ID:* **K-122**, **K-123** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/auth_and_scraper.py`, `src/db_schema.py`, `src/database.py`, `src/cluster_planner.py`, `src/preview_report.py`, `config.yaml`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Arşivlenmiş, Çöp Kutusuna Taşınmış ve Kilitli Klasör (`Locked Folder`) Senkronizasyonu (**K-122**)
Google Fotoğraflar'da kullanıcı bir fotoğrafı **Arşiv'e** taşıdığında, **Çöp Kutusu'na** attığında veya **Kilitli Klasör'e** aldığında, bu öğeler ana akıştan çıkarılır. Ancak yerel `organizer.db` içinde yalnızca ekleme/güncelleme (`upsert`) yapılıp silinme/arşivlenme durumu takip edilmezse:
- Çöp kutusundaki veya silinmiş bir fotoğraf albüm planına (`plan_items`) girmeye devam edebilir,
- `executor.py` aşamasında `404` / geçersiz medya anahtarı hataları üretir veya kullanıcının özellikle gizlemek istediği bir kareyi yeni albüm önerisinde yüzeye çıkarır.
- **SQLite Soft-Delete & Partial Index Deseni:** `photos` tablosunda `deleted_at TEXT` / `is_archived INTEGER DEFAULT 0` alanları tutulup `CREATE INDEX idx_photos_active ON photos(taken_at) WHERE deleted_at IS NULL AND is_archived = 0;` şeklinde **kısmi indeks (partial index)** kullanılması, hem sorgu performansını korur hem de aktif olmayan karelerin kümelemeye sızmasını engeller.

### 1.2 İstenmeyen Kişi / Tarih / Anı Bastırma (*Negative Space Curation*) (**K-122**)
Modern fotoğraf kütüphanelerinde kullanıcılar eski ilişkileri, travmatik dönemleri veya belirli kişileri ("Hide Person / Hide Dates") albüm önerilerinden, kapak fotoğraflarından ve "On This Day" özetlerinden çıkarmak ister.
- **Deterministik Bastırma Listesi:** `config.yaml` veya `suppression_rules` tablosunda `excluded_person_ids`, `excluded_date_ranges` ve `excluded_keywords` tanımlanarak `cluster_planner.py` ve `preview_report.py` öncesinde sert filtre uygulanmalıdır.

### 1.3 Vektör İndeksi ve Önbelleklerde Unutulma Hakkı (*Cache Eviction & Tombstone Compaction*) (**K-123**)
Bir fotoğraf silindiğinde veya bastırıldığında yalnızca `photos` satırını işaretlemek yetmez; `embedding_blob`, `album_centroids.centroid_blob`, `thumbnail_cache` ve FTS5 kayıtlarında da tutarlı temizlik gerekir:
- **Sürüm Tabanlı Önbellek Anahtarı (Versioned Cache Keys) & Write-Through Eviction:** Silme/bastırma işleminde ilgili `media_key` thumbnail dosyası ve sorgu önbelleği aynı işlem (transaction) içinde düşürülmeli; etkilenen albümlerin `centroid_blob` değerleri bir sonraki `plan` çalıştırmasında yeniden hesaplanmalıdır.
- **HNSW / ANN Tombstone Sıkıştırması:** Eğer `sqlite-vec` veya HNSW graf indeksi kullanılıyorsa, biriken mantıksal silme (tombstone) düğümlerinin geri çağırma (recall) oranını düşürmemesi için periyodik `VACUUM` / indeks yeniden inşa (compaction) eşiği tanımlanmalıdır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/db_schema.py`, `src/database.py` | `photos` tablosuna `is_archived` ve `deleted_at` (soft-delete tombstone) sütunları ile `WHERE deleted_at IS NULL AND is_archived = 0` kısmi indeksi ekle; `cluster_planner.py` yalnızca aktif fotoğrafları okusun. |
| **P1** | `config.yaml`, `src/cluster_planner.py` | `safety.excluded_person_ids` ve `safety.excluded_date_ranges` bastırma listelerini ekleyip planlama ve kapak seçiminde deterministik eleme uygula. |
| **P2** | `src/maintenance.py` | `doctor --purge-tombstones` komutuyla silinmiş/arşivlenmiş fotoğraflara ait `thumbnail_cache` dosyalarını ve yetim `embedding_blob` kayıtlarını temizle, `VACUUM` çalıştır. |

---

## 3. Kaynaklar
- **K-122:** SQLite Partial Indexes & Soft-Delete Tombstone Pattern (SQLite Docs & Production Indexing Patterns)
- **K-123:** Vector Index Deletion, Tombstone Compaction & Write-Through Cache Eviction Strategies
