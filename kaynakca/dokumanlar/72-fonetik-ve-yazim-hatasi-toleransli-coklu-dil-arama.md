# Alan 72: Fonetik ve Yazım Hatası Toleranslı Çoklu Dil Arama

*Katalog ID:* **K-144**, **K-145** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/db_schema.py`, `src/database.py`, `src/preview_report.py`, `src/metadata_utils.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 SQLite FTS5 `trigram` + *RapidFuzz* İki Aşamalı Yerel Arama (**K-144**)
Kullanıcılar yerel galeride `"kapadokyaa"`, `"cappadocia"` veya `"izmir"` ararken tam eşleşme (`LIKE '%...%'`) yavaş kalır ve yazım hatalarını kaçırır:
- **Aşama 1 (FTS5 `trigram` Aday Getirimi):** SQLite FTS5 `tokenize='trigram'` sanal tablosu metni 3 karakterlik örtüşen parçalara böler ve milyonlarca satır arasından <5 ms'de ilk 50–100 adayı çıkarır.
- **Aşama 2 (*RapidFuzz* Yeniden Sıralama):** C++ tabanlı `rapidfuzz.fuzz.token_set_ratio` yalnızca bu 50–100 aday üzerinde çalışarak mikrosaniyeler içinde yazım hatası toleranslı kesin sıralama üretir.

### 1.2 *Double Metaphone* Fonetik Eşleştirme ve Türkçe Karakter Katlama (**K-145**)
- **Fonetik Anahtar (`phonetic_key`):** *Double Metaphone* ile telaffuzu benzeyen ama yazılışı farklı kişi/yer adları (`"Schwarzenegger"` ↔ `"Shwarzengr"`, `"Jonathan"` ↔ `"Jonathon"`) yakalanır.
- **Türkçe-İngilizce Normalizasyon:** `unicodedata.normalize('NFKD', ...)` ve Türkçe `İ/ı/ş/ğ/ü/ö/ç` → ASCII katlama ön-işlemiyle diakritik kaynaklı kaçırmalar sıfırlanır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/db_schema.py`, `src/database.py` | `photos_fts` sanal tablosunda `tokenize='trigram'` + Türkçe diakritik katlama desteği ekleyerek <5 ms aday getirimi sağla. |
| **P1** | `src/preview_report.py` | Web Kontrol Paneli arama kutusunda `FTS5 trigram` + `RapidFuzz` iki aşamalı yazım hatası toleranslı arama uç noktası (`/api/search`) sun. |
| **P2** | `src/metadata_utils.py` | Kişi ve şehir adları için `Double Metaphone` `phonetic_key` desteği ekle. |

---

## 3. Kaynaklar
- **K-144:** SQLite FTS5 *Trigram Tokenizer* & *RapidFuzz* Two-Stage Typo-Tolerant Search Architecture
- **K-145:** *Double Metaphone* Phonetic Indexing & Unicode NFKD Multilingual Diacritic Folding
