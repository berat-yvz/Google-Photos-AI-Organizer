# Alan 73: Çoklu Bulut Bağımsızlığı, 3-2-1-1-0 Yedekleme ve `restic`/`rclone`

*Katalog ID:* **K-146**, **K-147** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/maintenance.py`, `src/database.py`, `main.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 3-2-1-1-0 Yedekleme Stratejisi ve `sqlite3 .backup` + `restic` (**K-146**)
`organizer.db` (SQLite WAL) dosyasını doğrudan dosya kopyalamasıyla yedeklemek yazma ortasında bozulmaya yol açabilir.
- **Tutarlı Anlık Görüntü:** Önce `sqlite3.Connection.backup()` (veya `.backup`) ile tutarlı anlık görüntü alınıp `PRAGMA integrity_check` doğrulanmalıdır.
- **`restic` + `rclone` İstemci Taraflı Şifreleme:** `restic` (AES-256 / Poly1305) ile yerel NAS'a ve `rclone` köprüsüyle S3 / Backblaze B2 / Cloudflare R2 gibi nesne depolamaya (Object Lock / Versioning ile fidye yazılımına karşı değişmez kopya) artımlı, tekilleştirilmiş yedek alınır.

### 1.2 Otomatik Kurtarma Tatbikatı (*Restore Drill*) ve Sağlayıcı Taşınabilirliği (**K-147**)
- **"0 Hata" İlkesi:** `restic check` ve periyodik geçici klasöre `restore latest` + `PRAGMA integrity_check` tatbikatı olmadan yedekleme tamamlanmış sayılmaz.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/maintenance.py` | `doctor --backup-db <hedef>` komutunda `sqlite3.Connection.backup()` + `PRAGMA integrity_check` doğrulamasını standartlaştır. |
| **P1** | `main.py`, `src/maintenance.py` | İsteğe bağlı `restic` / `rclone` dışa aktarım betiği ve GFS (`keep-daily/weekly/monthly`) saklama politikası şablonu sun. |
| **P2** | `src/cluster_planner.py` | `album_membership` ve `plan_items` çıktılarını Google Fotoğraflar dışı sağlayıcılara (Immich/iCloud/OneDrive) taşınabilir JSON/XMP değişim formatında dışa aktar. |

---

## 3. Kaynaklar
- **K-146:** 3-2-1-1-0 Backup Framework, `restic` Client-Side Encryption & `rclone` Object Lock Patterns
- **K-147:** SQLite Online `.backup` + `PRAGMA integrity_check` & Automated Restore Drill Verification
