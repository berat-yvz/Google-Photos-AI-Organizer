# Domain 27: Sıfır Bilgi Şifreleme, Yerel Kasa ve Çoklu Cihaz Senkronizasyonu

Bu doküman, **Google Photos AI Organizer** projesinin **çoklu cihaz çevrimdışı durum senkronizasyonu** (`organizer.db` ve `plan.json` için CRDT mimarileri: `cr-sqlite`, `Automerge`, `Yjs` / `pycrdt`, LWW-Element-Set ve işlem tabanlı senkronizasyon), **beklemede (at-rest) veritabanı ve önbellek şifrelemesi** (`SQLCipher` / `sqlcipher3` WAL modu performansı, `AES-256-GCM` ve `Argon2id` anahtar türetme ile `data/.cache/thumbnails` koruması) ve **sıfır bilgi (zero-knowledge) uçtan uca şifreli bulut kasa adaptörleri** (`Ente Photos` CLI/mimarisi ve `Cryptomator` Vault Format 8 / FUSE / WebDAV bağlama) konularındaki teknik spesifikasyonları, benchmark verilerini, kod tabanı eşlemesini ve P0/P1/P2 yol haritasını içerir.

---

## 1. Çoklu Cihaz Senkronizasyonu İçin CRDT Mimarileri (`organizer.db` ve `plan.json`)

Kullanıcıların aynı Google Fotoğraflar kütüphanesini birden fazla masaüstü/dizüstü bilgisayarda (ör. ev masaüstü + seyahat dizüstü bilgisayarı) **çevrimdışı (offline)** düzenleyip sonradan çakışmasız birleştirebilmesi (local-first mimari) için Çakışmasız Çoğaltılmış Veri Tipleri (**CRDT — Conflict-Free Replicated Data Types**) kullanılır.

### 1.1 Kuramsal Model: Durum Tabanlı (CvRDT) vs. İşlem Tabanlı (CmRDT) vs. Delta-Durum

| Boyut | Durum Tabanlı (CvRDT) | İşlem Tabanlı (CmRDT) | Delta-Durum (Delta-CRDT) |
| :--- | :--- | :--- | :--- |
| **İletilen Veri** | Tüm durum kafesi (lattice state) | Tekil mutasyon işlemleri (ops) | Son senkronizasyondan bu yana değişen delta'lar |
| **Ağ / Taşıma Gereksinimi** | Herhangi bir taşıma (HTTP, S3, dosya senkronu); tekrar ve sırasız teslimata dayanıklı | Güvenilir nedensel yayın (reliable causal broadcast), tam bir kez teslimat | Durum tabanlı kadar esnek; tamponlama/onay (ack) takibi gerektirir |
| **Bant Genişliği Maliyeti** | Veri büyüdükçe yüksek | Çok düşük (güncelleme başına onlarca bayt) | Düşük (yalnızca farklar gönderilir) |
| **Geçmiş / Geri Alma** | Yok (yalnızca son durum) | Ayrıntılı işlem günlüğü ile zaman yolculuğu / geri alma mümkün | Sınırlı (yalnızca son durum veya delta penceresi) |
| **LWW-Element-Set Davranışı** | Eleman ekleme/silme zaman damgaları (HLC) ile birleştirilir | `add(e, tag)` ve gözlemlenen etiketleri silen `remove(e, observed_tags)` | `cr-sqlite` varsayılanı: satır için remove-wins, sütun için LWW |

### 1.2 Kütüphane Karşılaştırması: `cr-sqlite` vs. `pycrdt` (Yjs/Yrs) vs. `Automerge`

| Özellik | `cr-sqlite` (`vlcn-io/cr-sqlite`) | `pycrdt` (Yjs / Rust `Yrs` bağlaması) | `Automerge` (Rust/WASM/Python) |
| :--- | :--- | :--- | :--- |
| **Veri Modeli** | SQLite tabloları — Conflict-Free Replicated Relations (`CRR`) | Paylaşılan tipler (`Text`, `Array`, `Map`, `XmlFragment`) | Zengin JSON belgeleri (iç içe map, liste, metin) |
| **Birleştirme Granülaritesi** | Satır (PK) ve Sütun (hücre bazlı LWW / Fractional Index / Counter) | Karakter / alan bazlı | Karakter / alan bazlı |
| **Silme Semantiği** | **Delete-wins (Remove-wins)** + tombstone saat satırı | Add-wins (`YMap` / `YArray`) | Add-wins / düzenlemede diriltme (revive-on-edit) |
| **Senkron Protokolü** | `crsql_changes` sanal tablosu + `db_version` imleci (`crsql_tracked_peers`) | State Vector (`{clientId: clock}`) + `lib0` değişken uzunluklu ikili fark | Bloom filtresi tabanlı senkronizasyon + sütunsal sıkıştırma |
| **Okuma Performansı** | Standart SQLite ile **aynı (0 ek yük)** | Bellek içi belge rekonstruksiyonu | Tüm işlem geçmişinden yükleme (`B4` izinde ~652 ms; 200K güncellemede ~535 ms) |
| **Yazma / Boyut Maliyeti** | CRR tablolarında **ekleme (INSERT) ~2.5x daha yavaş**; geçmiş saklanmadığı için sabit depolama çarpanı | 50K güncellemede snapshot ~62–111 KB; en düşük çalışma belleği ve en küçük ağ yükü (~2–4 KB delta) | Her değişiklik 30 µs commit maliyeti (Yjs: 3–9 µs); en küçük metin/snapshot boyutu (~39 KB @ 50K) ancak update log büyük (~6.7 MB @ 50K) |
| **Projedeki Hedef Artefakt** | `data/organizer.db` (ilişkisel tablolar) | `data/plan.json` (hiyerarşik albüm aksiyon ağacı) | `data/plan.json` (tam denetim izi gerekiyorsa) |

### 1.3 `cr-sqlite` ve Mevcut `src/db_schema.py` Uyumluluk Analizi (Kritik Kısıtlar)

`src/db_schema.py` ve `src/database.py` incelendiğinde, mevcut şemanın doğrudan `SELECT crsql_as_crr(...)` ile CRR'ye dönüştürülmesini engelleyen **dört yapısal kısıt** tespit edilmiştir:

1. **`AUTOINCREMENT` Yasağı (`plan_actions`):**
   * `src/db_schema.py` içinde `plan_actions.id INTEGER PRIMARY KEY AUTOINCREMENT` tanımlıdır.
   * `cr-sqlite` (`is_table_compatible` doğrulaması), `AUTOINCREMENT` anahtar sözcüğünü **kesin olarak reddeder**; çünkü iki çevrimdışı cihaz bağımsız olarak `id=42` ürettiğinde birleştirme sırasında farklı satırlar sessizce tek satırda çarpışır.
   * **Çözüm:** `plan_actions` için deterministik veya küresel tekil birincil anahtar (ör. `media_key` zaten `UNIQUE NOT NULL` olduğu için doğrudan PK yapılmalı veya `UUIDv7` kullanılmalıdır).
2. **Kontrollü Yabancı Anahtar (Checked Foreign Key) Yasağı:**
   * `src/database.py` satır 43'te `PRAGMA foreign_keys=ON;` etkindir ve `vision_analyses.media_key`, `plan_actions.media_key` ile `photo_people.cluster_id` (`ON DELETE CASCADE`) üzerinde kontrol edilen yabancı anahtar kısıtları vardır.
   * `cr-sqlite`, satır düzeyinde veya kısmi senkronizasyon sırasında referans bütünlüğü garantisi bozulabileceği için **kontrol edilen foreign key kısıtlarına izin vermez** (yalnızca kontrolsüz / uygulama katmanında doğrulanan ilişkilere izin verir).
3. **Birincil Anahtar Dışı `UNIQUE` İndeks Yasağı:**
   * `plan_actions.media_key UNIQUE NOT NULL` gibi PK dışındaki `UNIQUE` kısıtları `cr-sqlite` tarafından reddedilir (çünkü tek satır için iki ayrı kimlik üretilerek birleştirme sırasında ayrışmaya yol açar).
4. **Varsayılan Değer (`DEFAULT`) Gereksinimi ve Şema Göçü:**
   * Anahtar olmayan her `NOT NULL` sütunun mutlaka bir `DEFAULT` değerine sahip olması gerekir (`albums.title`, `photos.dedup_key`, `vision_analyses.visual_summary` vb. şu an `DEFAULT` değerine sahip değildir).
   * Şema değişiklikleri doğrudan `ALTER TABLE` ile değil, `crsql_begin_alter('tablo')` ve `crsql_commit_alter('tablo')` sarmalayıcıları ile yapılmalıdır. Bağlantı kapatılmadan önce mutlaka `SELECT crsql_finalize();` çağrılmalıdır.

> [!IMPORTANT]
> **Seçici CRR Stratejisi:** `cr-sqlite` ekleme işlemlerini ~2.5x yavaşlattığı için tüm tablolar CRR yapılmamalıdır. Toplu yüklenen (bulk-ingest) `photos` veya yerel önbellek yolları (`thumb_path`, `sample_thumb_path`) ve `scan_state` yerel tablo olarak bırakılmalı; yalnızca kullanıcı/plan durumunu taşıyan `albums`, `plan_actions`, `user_feedback` ve `people_clusters` tablolarının CRR uyumlu alt kümeleri senkronize edilmelidir.

### 1.4 `plan.json` İçin `pycrdt` (Yjs/Yrs) Entegrasyonu

`data/plan.json`, kullanıcı tarafından tarayıcı önizlemesinde (`data/plan_preview.html`) veya CLI üzerinden incelenen ve değiştirilen hiyerarşik bir öneri belgesidir.
* `pycrdt`, Rust tabanlı `Yrs` motorunu Python'a sunar ve `Doc`, `Map`, `Array` tipleri ile `doc.transaction()` (bloklamayan) veya çoklu iş parçacığı için `Doc(allow_multithreading=True)` + `doc.new_transaction(timeout=3)` API'sini sağlar.
* `pycrdt` yalnızca **durum vektörü (state vector)** farklarını değiş tokuş ettiği için, 10 KB'lık bir planda 50 düzenleme yapıldığında ağ üzerinden yalnızca ~2–4 KB delta taşınır.
* **Dikkat Noktası:** `Yjs`/`pycrdt` istemci kimlikleri (`clientID`) 53-bit işaretsiz tamsayılardır; rastgele üretimde düşük de olsa çakışma riskine karşı cihaz başına kalıcı ve benzersiz ID ataması yapılmalıdır.

---

## 2. Beklemede (At-Rest) Veritabanı ve Küçük Resim Önbelleği Şifrelemesi

Projenin yerel çalışma dizininde (`src/config.py` `PathsConfig`) hassas kişisel veriler ve biyometrik/görsel özetler iki ana yüzeyde saklanır:
1. `data/organizer.db` (ve `-wal`, `-shm` yan dosyaları): Fotoğraf üstverileri, GPS koordinatları (`geo_lat`, `geo_lon`, `geo_city`), `vision_analyses.visual_summary`, yüz kümeleri (`people_clusters`) ve gömme vektörleri (`embedding_blob`).
2. `data/.cache/thumbnails`, `data/.cache/album_samples`, `data/.cache/contact_sheets`: `w512-h512-no` boyutunda indirilmiş küçük resimler ve birleştirilmiş kontakt sayfalar.

### 2.1 `SQLCipher` / `sqlcipher3` ve WAL Modu Performansı

`src/database.py` şu anda standart `sqlite3` ile şu PRAGMA'ları kullanmaktadır:
* `PRAGMA journal_mode=WAL;`
* `PRAGMA foreign_keys=ON;`
* `PRAGMA synchronous=NORMAL;`

**SQLCipher Mimari ve Performans Bulguları:**
* **Tam Şifreleme (WAL Dahil):** SQLCipher yalnızca ana `.db` dosyasını değil, `-wal` dosyasını, geri alma günlüğünü (rollback journal) ve geçici ifade günlüklerini de sayfa sayfa aynı anahtarla şifreler.
* **Kriptografik Tasarım (v4 vs. v5):**
  * **SQLCipher 4.x** (`sqlcipher3` PyPI `0.6.5` paketi kendinden derlenmiş wheel ile harici bağımlılık olmadan SQLCipher 4.x sunar): **AES-256-CBC** + sayfa sonu **HMAC-SHA512** bütünlük doğrulaması + rastgele sayfa IV + **PBKDF2-HMAC-SHA512** (varsayılan `256.000` iterasyon) ve varsayılan `4096` bayt sayfa boyutu kullanır.
  * **SQLCipher 5.0-beta** (Eylül 2026): Eski CODEC hook yerine resmi **SQLite VFS shim** mimarisine geçmiştir; varsayılan şifreleme olarak **AES-256-GCM (AEAD)**, `512.000` PBKDF2 iterasyonu ve `8192` bayt varsayılan sayfa boyutu kullanır.
* **Performans Ek Yükü ve Sayfa Boyutu Tuzağı:**
  * Genel okuma/yazma ek yükü standart SQLite'a göre yaklaşık **%5–15** düzeyindedir.
  * **Bağlantı Başlatma Darboğazı:** Varsayılan PBKDF2 (`256.000` iterasyon ~297 ms; `64.000` iterasyon ~71.8 ms) her yeni bağlantıda tekrar çalıştığı için `Database` sınıfında tekil (singleton) uzun ömürlü bağlantı kullanılmalı **veya** Python tarafında **Argon2id** ile türetilmiş 256-bit yüksek entropili ham anahtar (`PRAGMA key = "x'...'";`) verilerek SQLCipher içi KDF tamamen atlanmalıdır.
  * **`cipher_page_size = 4096` vs `8192` Uyarısı:** SQLCipher 4.20 / 5.0 üzerinde yapılan FTS5 ve küçük yazma benchmarklarında (1.000 küçük yazma sonrası sorgular), `8192` bayt sayfa boyutunun bazı çoklu satır sorgularında p95 gecikmeyi **115–119 ms'den 3.257–18.550 ms'ye** çıkardığı gözlemlenmiştir; `4096` bayt (modern SSD/OS blok boyutu) çok daha kararlı kalmaktadır. Yeni veritabanı oluşturulurken `PRAGMA cipher_page_size = 4096;` ilk tablo yaratılmadan önce set edilmelidir.
  * **İstatistik Profili:** Darboğaz analizi için `PRAGMA cipher_stat_crypto = ON;` ve `SELECT * FROM sqlcipher_stat;` (`kdf-time`, `encrypt-time`, `decrypt-time`, `hmac-time`) kullanılabilir.

### 2.2 Anahtar Türetme: PBKDF2 vs. Argon2id (RFC 9106 & OWASP)

Kullanıcı parolasından anahtar türetmek için PBKDF2 yerine bellek-zor (memory-hard) **Argon2id** (`cryptography >= 44.0.0` içindeki `cryptography.hazmat.primitives.kdf.argon2.Argon2id` veya `argon2-cffi`) kullanılmalıdır.

| KDF Profili / Kaynak | Bellek (`m`) | İterasyon (`t`) | Paralellik (`p`) | Ölçülen Gecikme | Kullanım Senaryosu |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **OWASP Minimum (2026)** | `19 MiB` (`19456 KiB`) | `2` | `1` | ~18–29 ms | Etkileşimli hızlı açılış (minimum güvenlik tabanı) |
| **RFC 9106 İkinci Öneri** | `64 MiB` (`65536 KiB`) | `3` | `4` | ~54–132 ms | **Masaüstü kasa kilidi açma için ideal varsayılan** |
| **RFC 9106 Birinci Öneri** | `2 GiB` (`2097152 KiB`) | `1` | `4` | ~1.23 s | Yüksek güvenlikli tek seferlik kasa anahtarı türetme |
| **PBKDF2-HMAC-SHA512 (256K)** | İhmal edilebilir | `256.000` | — | ~297 ms | Yalnızca FIPS-140 zorunluluğu veya ham SQLCipher uyumu |

> [!TIP]
> **Önerilen Anahtar Hiyerarşisi:** Kullanıcının parolası açılışta **yalnızca bir kez** `Argon2id` (`m=65536`, `t=3`, `p=4`, 16 bayt rastgele tuz) ile 256-bit Anahtar Şifreleme Anahtarı (**KEK**) türetir. KEK, rastgele üretilmiş 256-bit **Master Key**'i çözer. `organizer.db` bu Master Key'den HKDF ile türetilen ham hex anahtar (`x'...'`) ile açılır; böylece her SQLite bağlantısında PBKDF2 beklemesi yaşanmaz ve `data/.cache/thumbnails` dosyaları için aynı Master Key'den ayrı bir alt anahtar türetilebilir.

### 2.3 Küçük Resim Önbelleği (`data/.cache/thumbnails`) Şifrelemesi: `AES-256-GCM` vs. `ChaCha20-Poly1305`

`data/.cache/thumbnails` dizini binlerce 20–100 KB boyutunda JPEG/WebP dosyası içerir (`w512-h512-no`). Python `cryptography` (`AESGCM` ve `ChaCha20Poly1305`) kütüphanesi ile ölçülen güncel benchmark verileri şöyledir:

| Algoritma | 1 KB Gecikme / Hız | 10 KB Hız | 100 KB Hız | 1 MB Hız (AES-NI Açık) | AES-NI Olmadan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **AES-256-GCM** | `0.001 ms` (~1.38–2.63 GB/s) | ~5.16 GB/s (`0.002 ms`) | ~9.05 GB/s (`0.011 ms`) | **~6.24 – 9.45 GB/s** | ~153–169 MB/s (zamanlama saldırısı riski) |
| **ChaCha20-Poly1305** | `0.001 ms` (~0.93–1.01 GB/s) | ~2.61 GB/s (`0.004 ms`) | ~3.52 GB/s (`0.029 ms`) | ~1.66 – 3.47 GB/s | **~1.0 – 2.0 GB/s** (sabit zamanlı) |

* **Pratik Sonuç:** Modern masaüstü/dizüstü işlemcilerde (x86_64 AES-NI veya ARMv8 Crypto Extensions) **AES-256-GCM**, ChaCha20-Poly1305'e göre **2.6x – 3.75x daha hızlıdır**. 100 KB'lık bir küçük resmin şifrelenmesi veya çözülmesi yalnızca **11 mikrosaniye (0.011 ms)** sürer; yani 10.000 küçük resmi çözmek toplamda ~110 ms CPU süresi harcar ve disk I/O darboğazı oluşturmaz.
* **Nonce ve AAD Güvenliği:** Her küçük resim dosyası için 12 baytlık taze `os.urandom(12)` nonce üretilmeli (dosya başına tek anahtarla $2^{32}$ dosya sınırının altında kalınır veya dosya başına HKDF alt anahtarı kullanılır) ve **Associated Data (AAD)** olarak `media_key` / `dedup_key` verilmelidir. Böylece bir saldırganın iki şifreli küçük resim dosyasının yerini değiştirmesi (file-swap attack) GCM etiketi (16 bayt) doğrulamasında anında yakalanır.
* **Kontakt Sayfa Temizliği:** `data/.cache/contact_sheets` altındaki geçici birleştirilmiş görseller (`auto_clean_contact_sheets = True`) ya doğrudan bellek içi (`io.BytesIO`) işlenmeli ya da işlem biter bitmez güvenli silinmelidir.

---

## 3. Uçtan Uca Şifreli Bulut Kasa Adaptörleri (`Ente Photos` ve `Cryptomator`)

Proje şu anda Google Fotoğraflar'dan veri okumak için tarayıcı otomasyonu ve RPC (`src/auth_and_scraper.py`, `src/gphotos_rpc.py`) kullanmaktadır. Gelecekte planlanan **`PhotoReadBackend`** soyutlamasının yanına gizlilik odaklı, sıfır bilgi (zero-knowledge) depolama adaptörleri olarak **Ente Photos** ve **Cryptomator** entegre edilebilir.

### 3.1 Ente Photos Mimarisi ve `ente-cli`

* **Sıfır Bilgi Anahtar Zinciri:**
  * Kayıt sırasında istemci yerel bir `masterKey` üretir; kullanıcı parolasından **Argon2id** ile `keyEncryptionKey` türetilir ve yalnızca şifrelenmiş `encryptedMasterKey` sunucuya gönderilir.
  * Her albüm/klasör (`collection`) için bir `collectionKey`, her dosya için rastgele `fileKey` üretilir.
  * **Kriptografik Primitifler (`libsodium`):** Anahtarlar `crypto_secretbox_easy` (**XSalsa20-Poly1305**) ile, dosya içerikleri ise parçalı (chunked) olarak `crypto_secretstream_*` (**XChaCha20-Poly1305**, 192-bit nonce) ile şifrelenir. Paylaşım ve yetkilendirme belirteçleri için `crypto_box_seal` (**X25519 + XSalsa20-Poly1305**) kullanılır.
* **İstemci Tarafı Yapay Zeka Uyumu:** Ente, yüz tanıma ve anlamsal aramayı sunucu yerine istemci cihazda çalıştırır; bu felsefe, projemizin `PrivacyConfig.send_person_names_to_llm = False` ilkesiyle birebir örtüşür.
* **`ente-cli` Entegrasyon Modeli:**
  * Resmi `ente` CLI aracı (`config.yaml` ile kendi kendine barındırılan `ente-server` / MinIO veya yönetilen AB sunucularına bağlanabilir), `ente export` komutuyla şifreli blob'ları indirip yerel bellekte çözerek albüm klasörlerine artımlı (incremental) olarak aktarabilir.
  * **Adaptör Yaklaşımı:** `EnteReadBackend`, `ente-cli` alt sürecini (headless export/sync) veya doğrudan Ente API + `PyNaCl` (`libsodium`) kütüphanesini kullanarak küçük resimleri doğrudan çözülmüş bellek akışı olarak `vision_analyzer.py` hattına besleyebilir.

### 3.2 Cryptomator Vault Format 8 ve FUSE / WebDAV Bağlama

* **Kasa Yapısı (`vault.cryptomator` ve `masterkey.cryptomator`):**
  * `masterkey.cryptomator`: Kullanıcı parolasından **scrypt** ile türetilen KEK, RFC 3394 anahtar sarma (key wrapping) ile 256-bit şifreleme anahtarı ve 256-bit MAC anahtarını (toplam 512-bit ham masterkey) korur.
  * `vault.cryptomator`: Ham 512-bit masterkey ile imzalanmış (`HMAC-SHA256/384/512`) bir **JWT** dosyasıdır; `format: 8`, `shorteningThreshold: 220` ve `cipherCombo: "SIV_GCM"` alanlarını içerir.
* **Dosya Adı ve İçerik Şifrelemesi:**
  * **Dosya Adları (AES-SIV):** Deterministik şifreleme için üst dizin ID'si **AAD** olarak verilerek **AES-SIV** uygulanır; çıktı `base64url` kodlanıp `.c9r` (uzun yollarda `.c9s`) uzantısı alır. Dizinler arası dosya taşıma manipülasyonunu engeller.
  * **Dosya Başlığı (68 bayt):** 12-bayt nonce + AES-GCM ile şifrelenmiş 40-bayt yük (32-bayt dosya içerik anahtarı) + 16-bayt GCM etiketi.
  * **Dosya İçeriği (32 KiB Parçalar):** Her 32 KiB parça, 12-bayt nonce ve 16-bayt GCM etiketi (toplam 32 KiB + 28 bayt) ile **AES-GCM** kullanılarak şifrelenir. Parça sırasını ve dosya başlığına bağlılığı korumak için AAD içine `64-bit big-endian parça numarası + başlık nonce'u` eklenir.
* **Sanal Dosya Sistemi Katmanı (`cryptomator-cli`):**
  * **FUSE (Önerilen):** Windows'ta **WinFsp**, macOS'ta **macFUSE / FUSE-T**, Linux'ta **fuse3** kullanır. Rastgele erişimli (random-access) okuma ve dosya kilitlemede yüksek performans sağlar; diskte şifresiz kopya bırakmaz.
  * **WebDAV (Yedek / Fallback):** `127.0.0.1` loopback üzerinde yerel bir WebDAV sunucusu açar (`FallbackMounter`). Ek sürücü gerektirmez ancak performansı düşüktür ve Windows'ta **4 GB maksimum dosya boyutu** gibi işletim sistemi kısıtlarına takılabilir.

### 3.3 Depolama Arka Uçları Karşılaştırması

| Kriter | Google Photos (`gphotos_rpc.py`) | Ente Photos (`ente-cli` / API) | Cryptomator Vault (`cryptomator-cli` + FUSE) |
| :--- | :--- | :--- | :--- |
| **Gizlilik Modeli** | Sağlayıcı erişebilir (sunucu taraflı AI/tarama) | **Sıfır Bilgi E2EE** (`XChaCha20-Poly1305`) | **Sıfır Bilgi İstemci Şifreleme** (`AES-GCM` + `AES-SIV`) |
| **Barındırma** | Google Bulut | Ente AB Bulutu veya Self-hosted (`Museum` + S3/MinIO) | Herhangi bir bulut (Google Drive, OneDrive, S3, NAS, yerel disk) |
| **Meta Veri Koruması** | Açık | Albüm, dosya adı, EXIF, konum tamamen şifreli | Dosya/klasör adları (`AES-SIV`) ve içerik tamamen şifreli |
| **Python Erişim Yöntemi** | Playwright + RPC | `ente-cli` alt süreci veya `PyNaCl` + API | FUSE bağlama noktası üzerinden standart `pathlib.Path` okuma |
| **Ana Risk / Kısıt** | Oturum çerezi kırılganlığı, RPC değişimleri | AGPL-3.0 lisanslı sunucu/CLI; büyük arşivlerde export süresi | Windows'ta WinFsp kurulumu; WebDAV fallback'te 4 GB / hız sınırı |

---

## 4. Kod Tabanı Eşlemesi ve Uygulama Yol Haritası (P0 / P1 / P2)

### Önceliklendirilmiş Öneriler

| Öncelik | Hedef Modül / Dosya | Önerilen Mimari Değişiklik | Beklenen Etki |
| :--- | :--- | :--- | :--- |
| **P0 (Acil / Temel Güvenlik)** | `src/database.py`, `src/config.py` | **SQLCipher + Argon2id Entegrasyonu:** Opsiyonel `SecurityConfig` (`encrypt_db: bool`, `encrypt_cache: bool`) eklenmesi. `sqlcipher3` ile `PRAGMA cipher_page_size = 4096;` ve Python `Argon2id` (`m=65536, t=3, p=4`) üzerinden türetilen ham anahtar (`PRAGMA key = "x'...'";`) kullanımı. `data/.cache/thumbnails` dosyalarının `AESGCM` + `media_key` AAD ile şifrelenmesi. | Yerel diskteki GPS, kişi kümeleri, görsel özetler ve küçük resimlerin tamamen korunması; ham anahtar sayesinde bağlantı başlatma gecikmesinin sıfıra indirilmesi. |
| **P1 (Çoklu Cihaz Senkronu)** | `src/db_schema.py`, `src/plan_sync.py` (yeni) | **Hibrit CRDT Senkron Katmanı:** `data/plan.json` durumunun `pycrdt` (`YMap`/`YArray`) ile delta senkronizasyonuna geçirilmesi (~2–4 KB güncellemeler). `db_schema.py` içindeki kullanıcı/plan tablolarının (`albums`, `plan_actions`, `user_feedback`, `people_clusters`) `AUTOINCREMENT` ve checked FK'lerden arındırılarak `cr-sqlite` (`crsql_as_crr`) uyumlu hale getirilmesi. | İki dizüstü/masaüstü arasında internet olmadan yapılan albüm onaylarının/düzenlemelerinin çakışmasız birleştirilmesi. |
| **P2 (Gizlilik Odaklı Arka Uç)** | `src/backends/` (`PhotoReadBackend` soyutlaması) | **Cryptomator & Ente Adaptörleri:** Mevcut `gphotos_rpc.py` okuma yolunu soyutlayarak `CryptomatorVaultBackend` (WinFsp/FUSE bağlama noktası üzerinden salt okunur tarama) ve `EnteCliBackend` (`ente export` artımlı besleme) eklenmesi. | Google Fotoğraflar'a bağımlı kalmadan sıfır bilgi şifreli bulut kasaları üzerinde AI albüm düzenleme yeteneği. |

---

## Kaynaklar ve Referanslar

| Başlık | URL | Kapsam |
| :--- | :--- | :--- |
| **CR-SQLite Official Docs & Design Principles** | https://vlcn.io/docs/cr-sqlite/intro | `crsql_as_crr`, `crsql_changes`, mimari ilkeler |
| **CR-SQLite Constraints Documentation** | https://vlcn.io/docs/cr-sqlite/constraints | Yabancı anahtar, `UNIQUE` ve `CHECK` kısıtları |
| **How CR-SQLite Transactions Work Today** | https://vlcn.io/blog/how-crsqlite-transactions-work-today | 2.5x yazma maliyeti, sabit depolama, `db_version` |
| **CR-SQLite GitHub Repository** | https://github.com/vlcn-io/cr-sqlite | Kaynak kod, performans verileri, CRR semantiği |
| **pycrdt Documentation (Yrs Python Bindings)** | https://y-crdt.github.io/pycrdt/usage | `Doc`, `Map`, `Array`, senkron/asenkron işlemler |
| **CRDT Benchmarks (Yjs vs Automerge vs Loro)** | https://kizakicorp.github.io/crdt-benchmarks | B4/C1 bellek, boyut ve kodlama hızı ölçümleri |
| **Notes on CRDT E2EE Applications (2025)** | https://kerkour.com/crdt-end-to-end-encryption-research-notes | Yjs vs Automerge 50K–200K güncelleme benchmarkları |
| **SQLCipher Design & WAL Encryption** | https://www.zetetic.net/sqlcipher/design | AES-256-CBC/HMAC, WAL ve statement journal şifrelemesi |
| **SQLCipher Performance Optimization** | https://www.zetetic.net/sqlcipher/performance | Ham anahtar, `kdf_iter`, sayfa boyutu ayarları |
| **SQLCipher 5.0.0-beta Release Notes** | https://www.zetetic.net/blog/2026/09/15/sqlcipher-5.0.0-beta | VFS shim mimarisi, AES-256-GCM AEAD, 512K KDF |
| **SQLCipher FTS5 8 KiB vs 4 KiB Page Issue** | https://discuss.zetetic.net/t/fts5-queries-take-seconds-after-small-writes-with-8-kib-pages-sqlcipher-4-20-0-and-5-0-0-beta-1-fine-with-4-kib/7311/1 | 4096 vs 8192 bayt sayfa boyutu p95 gecikme bulgusu |
| **sqlcipher3 PyPI Package** | https://pypi.org/project/sqlcipher3 | Python DB-API 2.0 kendinden derlenmiş SQLCipher 4.x |
| **RFC 9106: Argon2 Memory-Hard Function** | https://www.rfc-editor.org/rfc/rfc9106 | Argon2id birinci (2 GiB) ve ikinci (64 MiB) önerileri |
| **Python cryptography Argon2id Docs** | https://cryptography.io/en/stable/hazmat/primitives/key-derivation-functions | `Argon2id` sınıfı (v44.0.0+) parametre spesifikasyonu |
| **AES-256-GCM vs ChaCha20-Poly1305 Benchmark** | https://rjwave.org/ijedr/papers/IJEDR2604165.pdf | Python 3.13 / `cryptography` 1 KB–1 MB hız ölçümleri |
| **AES-NI Hardware Acceleration Report** | https://github.com/rbernabe2/aesni-bench/blob/main/docs/REPORT.md | AES-NI açık/kapalı 1 KB–1 GB karşılaştırması |
| **Ente Photos Architecture Specification** | https://ente.io/architecture | `masterKey`, `collectionKey`, `fileKey`, `XChaCha20-Poly1305` |
| **Ente CLI Documentation** | https://ente.io/help/photos/features/utilities/cli | `ente export`, otomatik yedekleme ve NAS akışları |
| **Cryptomator Security Architecture (Format 8)** | https://docs.cryptomator.org/security/architecture | `vault.cryptomator` JWT, `SIV_GCM`, FUSE vs WebDAV |
| **Cryptomator Vault Cryptography** | https://docs.cryptomator.org/security/vault | 32 KiB parça yapısı, AAD, dosya başlığı şifrelemesi |
| **Cryptomator CLI Repository** | https://github.com/cryptomator/cli | WinFsp / macFUSE / fuse3 / `FallbackMounter` WebDAV |
