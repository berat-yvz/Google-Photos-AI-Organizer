# 35. Dijital Koruma, Bit-Rot Bütünlüğü ve Miras Arşivleme (Digital Preservation & Legacy Handoff)

> **Domain Kapsamı:** Uzun vadeli soğuk depolama (cold storage) bütünlüğü, kriptografik sağlama toplamı manifestoları (BagIt RFC 8493, SHA-256 / BLAKE3), medya formatı eskimesi (obsolescence) denetimi (LoC RFS, PRONOM / Siegfried, FFprobe) ve teknik bilgisi olmayan aile bireylerine onlarca yıl sonra bile Python veya sunucu gerektirmeden devredilebilecek kendi kendini açıklayan (self-describing) dijital miras arşivi mimarisi (OAIS ISO 14721, XMP ISO 16684-1, statik HTML/JSON DIP).

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Soğuk Depolama Bütünlüğü ve Kriptografik Sağlama Toplamı Manifestoları (Bit-Rot & Fixity)

Uzun vadeli arşivlemede en sinsi tehdit, donanımın tamamen çökmesi değil, depolama medyasının sessizce bozulmasıdır (**silent data corruption / bit-rot**). 1,53 milyon diski 41 ay boyunca izleyen büyük ölçekli bir saha çalışması, **3.855 diskte** (nearline disklerin **%0,86**'sı, enterprise disklerin **%0,065**'i) en az bir adet sağlama toplamı uyuşmazlığı (checksum mismatch) geliştiğini göstermiştir. Drive firmware'inin raporladığı gizli sektör hatalarından (latent sector errors) farklı olarak, sessiz bozulmalar disk kontrolcüsü tarafından hiç bildirilmez ve yalnızca üst katman kriptografik doğrulama (fixity checking) ile yakalanabilir.

#### Medya Türüne Göre Doğrulama ve Yenileme (Refresh) Periyotları
* **Sabit Diskler (HDD / NAS):** Digital Preservation Coalition (DPC) ve soğuk medya kılavuzlarına göre aktif veya raftaki HDD'ler **6 ayda bir ila 2–3 yılda bir** tam okuma (full-read checksum verification) testinden geçirilmeli, medya donanımı ise **5–7 yılda bir** yeni disklere taşınmalıdır (media refresh).
* **SSD'ler (Soğuk Depolamada Yüksek Risk):** NAND flash hücreleri yükü sızıntı akımı (leakage current) nedeniyle kaybeder. JEDEC tutma (retention) spesifikasyonuna göre güçsüz bırakılmış tüketici SSD'leri 30°C ortamda kabaca **1 yıl** içinde veri kaybı riskine girer. SSD'ler soğuk arşiv için önerilmez; zorunluysa yılda bir güç verilip yalnızca okunması değil **yeniden yazılması (rewrite)** gerekir.
* **Optik Medya (BD-R / BDXL):** Işık ve ısıya duyarlıdır; yıllık tam okuma kontrolü gerektirir.
* **Dosya Sistemi Bağımlılığı Tuzağı:** `cshatag` gibi araçlar hash değerini dosya sisteminin genişletilmiş özniteliklerinde (`xattr` — örn. `user.shatag.sha256`) saklar. Ancak taşınabilir USB disklerde çapraz platform uyumluluğu için yaygın kullanılan **exFAT** ve **FAT32** dosya sistemleri `xattr` desteklemez. Bu nedenle evrensel taşınabilirlik için düz metin tabanlı harici manifesto dosyaları zorunludur.

#### BagIt (IETF RFC 8493) ve `bagit-python`
**IETF RFC 8493** (*The BagIt File Packaging Format V1.0*), dijital arşivlerin dosya sistemi ve işletim sisteminden bağımsız olarak doğrulanabilir şekilde paketlenmesi için endüstri standardıdır:
* **Dizin Yapısı:** Kök dizinde `bagit.txt` (versiyon ve UTF-8 kodlama beyanı), `bag-info.txt` (insan/makine tarafından okunabilir paket metadatası), `data/` (asıl arşiv dosyalarını içeren payload dizini), `manifest-<algoritma>.txt` (payload dosyalarının hash listesi) ve `tagmanifest-<algoritma>.txt` (manifesto ve etiket dosyalarının kendi hash'leri) yer alır.
* **Format Kuralı:** `manifest-sha256.txt` içindeki her satır `<hex_checksum>  data/<goreli_yol>` biçimindedir ve yol ayracı her zaman POSIX `/` karakteridir.
* **`bagit-python` (`LibraryOfCongress/bagit-python`):** Kongre Kütüphanesi tarafından geliştirilen resmi Python kütüphanesi ve CLI aracıdır. Çok çekirdekli makinelerde `--processes N` parametresiyle paralel hash hesaplama, `--sha256` / `--sha512` desteği ve `bag.validate()` ile tam bütünlük doğrulaması sunar.

#### SHA-256 vs. BLAKE3 Performans ve Standartlık Dengesi
| Kriter | SHA-256 (FIPS 180-4) | BLAKE3 |
| :--- | :--- | :--- |
| **Mimari** | Seri sıkıştırma turları (64-byte bloklar birbirine bağımlı; tek çekirdekle sınırlı, donanım SHA-NI / ARMv8 ile hızlanır). | İkili Merkle ağacı (1 KiB chunk'lar); tüm CPU çekirdeklerine ve SIMD (AVX2 / AVX-512 / NEON) şeritlerine paralel dağılır. |
| **Throughput (Çok Çekirdekli)** | ~980 MiB/s (tipik donanım doğrulama hattı) | ~6.120 MiB/s (~6x–12x daha hızlı; büyük video arşivlerinde kritik) |
| **Python Ekosistemi** | Standart kütüphane (`hashlib.sha256`), sıfır bağımlılık. | `blake3` PyPI paketi (`blake3-py`, PyO3/Rust tabanlı, `hashlib` uyumlu API). |
| **Standart / Uzun Ömür** | RFC 8493 (BagIt) içinde yerel tanımlı; `sha256sum` / `Get-FileHash` her OS'ta yerleşik. | Çok hızlı ancak RFC 8493'te standart yerleşik isim listesinde yer almaz (ek manifesto veya yan doğrulama için idealdir). |

**Mimari Sonuç:** Uzun ömürlü uyumluluk (onlarca yıl sonra herhangi bir işletim sisteminde yerleşik araçlarla doğrulama) için **SHA-256 (`manifest-sha256.txt`)** birincil arşiv standardı olmalı; TB ölçeğindeki yerel NAS/disk taramalarında veya hızlı tekrarlı bütünlük kontrollerinde ise **BLAKE3** ikincil hız katmanı olarak kullanılmalıdır.

---

### 1.2. Medya Formatı Eskimesi Denetimi (Format Obsolescence Auditing)

Kişisel fotoğraf ve video arşivleri 15–25 yıllık bir zaman diliminde farklı kameralardan, telefonlardan ve mesajlaşma uygulamalarından gelen karmaşık formatlar biriktirir. Dosya uzantısı (`.avi`, `.mov`, `.mp4`) tek başına format sağlığını garanti etmez; asıl belirleyici olan **kapsayıcı (container) + iç akış kodeği (bitstream codec) + DRM/şifreleme durumu**dur.

#### Library of Congress Recommended Formats Statement (LoC RFS 2025–2026)
Kongre Kütüphanesi'nin **Recommended Formats Statement** kılavuzu, dijital koruma için tercih edilen ve kabul edilen format hiyerarşisini belirler:
* **Hareketli Görüntü (Video):**
  * *Tercih Edilen Koruma Master'ı:* **FFV1 Sürüm 3 (RFC 9043)** — Matroska (`.mkv`) kapsayıcısı içinde kayıpsız (lossless) intra-frame video kodeği. RFC 9043 ile gelen çerçeve içi **CRC bütünlük doğrulaması (frame fixity)** özelliği, tek bir video karesindeki bit bozulmasını bile tespit etmeyi sağlar. Alternatif olarak QuickTime (`.mov`) içinde **Apple ProRes 4444 (XQ) / 422 HQ** veya MXF içinde **IMF**.
  * *Kabul Edilen İzleme Kopyası (Viewing Proxy):* **MPEG-4 (`.mp4` / H.264 AVC)**.
  * *Kesin Kural:* Dosyalar erişimi engelleyen **hiçbir DRM veya şifreleme içermemelidir**.
* **Sabit Görüntü (Still Image):**
  * *Tercih Edilen:* **TIFF (`.tif`)**, **JPEG 2000 (`.jp2`)**, **PNG (`.png`)**, **JPEG/JFIF (`.jpg`)** (tercihen EXIF/IPTC/XMP gömülü metadata ile).
  * *Kabul Edilen:* **DNG (`.dng`)**, tescilli RAW formatları (`.nef`, `.crw`, `.arw`), **GIF (`.gif`)**.
  * *Riskli / Eskimiş:* **Microsoft BMP (`.bmp`)** (LoC tercih listesinde en alt sırada yer alır, sıkıştırmasızdır ve standart EXIF/XMP metadata gömme desteğinden yoksundur).
* **Yüksek Riskli Eski Video Formatları:** LoC Format Descriptions (FDD) kataloğuna göre `.avi` kapsayıcısı içindeki **Cinepak**, **Indeo**, **DivX**, **MJPEG**; Windows Media **`.wmv` (WMV9 / WMV9 Pro)**; eski mobil **`.3gp`** ve eski QuickTime kodekleri (Sorenson Video vb.) modern tarayıcılarda ve gelecekteki oynatıcılarda donanım/yazılım desteğini hızla kaybetmektedir.

#### PRONOM, Siegfried ve FFprobe ile İki Katmanlı Denetim
Dosya formatı denetimi tek bir araçla yapılamaz; **imza tabanlı format tanıma** ile **akış/kodek incelemesi** birleştirilmelidir:
1. **PRONOM & Siegfried (`richardlehane/siegfried`):**
   * **PRONOM**, Birleşik Krallık Ulusal Arşivleri (The National Archives) tarafından sürdürülen 2.000'den fazla formatın ikili (binary) ve kapsayıcı imzasını barındıran açık kayıt sistemidir. Her formata kalıcı bir **PUID** (PRONOM Unique Identifier, örn. `fmt/471`) atar.
   * **Siegfried**, Go dilinde yazılmış, Java bağımlılığı olan DROID'in aksine tek bir statik ikili dosya olarak çalışan çok hızlı bir PRONOM tarayıcısıdır (`sf -json -hash sha256 <dizin>`). Uzantısı yanlış veya eksik dosyaları bile byte imzasından tanır.
2. **FFprobe (`ffmpeg.org/ffprobe`):**
   * PRONOM/Siegfried bir dosyanın `.avi` veya `.mov` olduğunu söyler ancak içindeki video kodeğinin modern `h264` mü yoksa ölü `cinepak` / `indeo5` mı olduğunu ayırt edemez.
   * `ffprobe -v quiet -print_format json -show_format -show_streams <dosya>` komutuyla `codec_name`, `codec_tag_string`, `pix_fmt`, `width`, `height` ve `bit_rate` çıkarılarak gerçek **kodek eskimesi risk puanı** hesaplanabilir.

---

### 1.3. Kendi Kendini Açıklayan Dijital Miras ve Devir Arşivi (OAIS, XMP, Zero-Runtime DIP)

Bir fotoğraf arşivi yalnızca bugünkü sahibi için değil, 30–50 yıl sonra Python, SQLite veya özel yazılımları çalıştırmayı bilmeyecek aile bireyleri için de anlaşılabilir olmalıdır.

#### OAIS Referans Modeli (ISO 14721:2025 / CCSDS 650.0-M-3)
Açık Arşiv Bilgi Sistemi (**OAIS**) modeli üç temel paket türü tanımlar:
* **SIP (Submission Information Package):** Üreticiden (ör. Google Fotoğraflar / telefon) arşive giren ham veri.
* **AIP (Archival Information Package):** Uzun vadeli koruma için saklanan paket. İki bileşenden oluşur: **Content Information** (medya dosyası + onu anlamayı sağlayan Representation Information) ve **Preservation Description Information (PDI)** (Provenance/köken, Reference/kimlik, Fixity/sağlama toplamı, Context/bağlam).
* **DIP (Dissemination Information Package):** Belirlenen Topluluk (Designated Community — bu projede aile bireyleri) tarafından doğrudan tüketilebilen erişim paketi. E-ARK DIP spesifikasyonu, bir DIP'in hedeflenen erişim yazılımı (ör. herhangi bir modern web tarayıcısı) tarafından ek kurulum gerektirmeden işlenebilir olmasını şart koşar.

#### XMP Sidecar Standardı (ISO 16684-1:2019)
Orijinal medya dosyalarının hash bütünlüğünü (fixity) bozmamak için AI etiketleri, açıklamalar, yüz/kişi adları ve konum bilgileri doğrudan orijinal JPEG/MP4 dosyalarının içine yazılmak yerine **XMP (Extensible Metadata Platform)** yan dosyalarında (sidecar) saklanmalıdır:
* **Dosya Adlandırma:** Immich, Lightroom, darktable ve digiKam ile tam uyumlu standart kural: `IMG_0001.jpg.xmp` (tercih edilen) veya `IMG_0001.xmp`.
* **Standart RDF/XML İsim Alanları:**
  * Açıklama: `dc:description`, `tiff:ImageDescription`
  * Tarih: `exif:DateTimeOriginal`, `photoshop:DateCreated`
  * Konum: `exif:GPSLatitude`, `exif:GPSLongitude`
  * Etiketler / Albümler / Kişiler: `digiKam:TagsList`, `lr:HierarchicalSubject`, `IPTC:Keywords`, `xmp:Rating`
* Bu sayede arşiv gelecekte Immich, digiKam veya herhangi bir DAM (Digital Asset Management) yazılımına içe aktarıldığında tüm AI sınıflandırmaları sıfır veri kaybıyla otomatik okunur.

#### 3-2-1 Yedekleme Kuralı ve Sıfır-Bağımlılık (Zero-Runtime) Miras Paketi
Kongre Kütüphanesi (*Personal Digital Archiving*) ve DPC yönergelerine göre:
* **3-2-1 Kuralı:** Verinin **3** kopyası, en az **2** farklı depolama medyasında (ör. yerel NAS/HDD + harici soğuk disk veya bulut), en az **1** kopyası farklı coğrafi konumda (offsite) tutulmalıdır. Ana (master) dosyalar ile erişim (access) kopyaları ayrı tutulmalı, düzenlemeler yalnızca kopyalar üzerinde yapılmalıdır.
* **Sıfır-Bağımlılık Aile Devri (Self-Describing DIP):**
  1. Kök dizinde düz metin **`00_README_BENI_OKU.txt`** (arşivin ne olduğu, klasör yapısı, checksum doğrulamasının nasıl yapılacağı, SQLite ve JSON şemalarının açıklaması).
  2. **`index.html`** — Hiçbir backend sunucusu, Python veya veritabanı bağlantısı gerektirmeyen, doğrudan `file://` protokolüyle tarayıcıda açılabilen, içinde albüm/kişi/tarih/konum araması yapabilen statik HTML+JS galeri.
  3. **`archive_catalog.json`** — `organizer.db` içindeki tüm albümler, fotoğraflar, `visual_summary`, `tags_json`, `people_clusters` ve konum bilgilerinin okunabilir düz JSON dökümü.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut proje mimarisi incelendiğinde (`src/db_schema.py`, `src/maintenance.py`, `src/preview_report.py`), dijital koruma ve miras arşivleme için çok güçlü bir temel bulunduğu ancak soğuk depolama bütünlüğü ve format denetimi katmanlarının henüz eksik olduğu görülmektedir:

1. **Veritabanı Şeması (`src/db_schema.py`):**
   * `photos` tablosu `media_key`, `dedup_key`, `file_name`, `taken_at_ms`, `geo_lat`/`geo_lon`, `geo_city`/`geo_country_name`, `res_width`/`res_height`, `is_video`, `video_duration_ms`, `is_favorite` alanlarını tutuyor; `vision_analyses` tablosu `visual_summary`, `primary_domain`, `activity_label`, `theme`, `tags_json`, `suggested_album` verilerini saklıyor; `people_clusters` ve `photo_people` kişi etiketlerini (`display_name`, `alias_code`, `is_pet`) içeriyor.
   * **Eksiklik:** `photos` tablosunda henüz yerel arşivlenen dosyanın **kriptografik hash'ini** (`sha256`, `blake3`), **PRONOM PUID / MIME türünü**, **video/ses kodeğini** (`video_codec`, `audio_codec`) veya **format risk durumunu** (`preservation_risk`) tutan sütunlar bulunmamaktadır.
2. **Bakım ve Sağlık Denetimi (`src/maintenance.py`):**
   * `run_doctor()` fonksiyonu `organizer.db` üzerinde `PRAGMA quick_check` çalıştırıyor ve disk kullanımını (`db_bytes`, `thumbs_bytes`, `contact_sheets_bytes`) raporluyor.
   * **Geliştirme Alanı:** `run_doctor()` şu an yalnızca çalışma zamanı veritabanı ve önbellek sağlığını kontrol ediyor; uzun vadeli yedekleme için atomik SQLite anlık görüntüsü (`VACUUM INTO`), BagIt manifesto doğrulaması veya eski video kodeklerinin envanterini henüz sunmuyor.
3. **HTML Galeri Altyapısı (`src/preview_report.py`):**
   * `generate_plan_preview_html()`, `_safe_json_for_script()` ve `_to_preview_img_src()` fonksiyonları zaten güvenli inline JSON gömme ve göreli dosya yolu çözümleme mekanizmasına sahip.
   * Ancak mevcut rapor `ThreadingHTTPServer` ile etkileşimli plan düzenleme (Phase 3b) odaklıdır. Aynı şablon motoru genişletilerek tamamen **salt-okunur, sunucusuz (serverless) bir Miras Galerisi (DIP)** çıktısı üretilebilir.

---

## 3. Uygulama Yol Haritası ve Öncelikli Öneriler (P0 / P1 / P2)

### P0 — Kritik Bütünlük ve Veri Güvenliği
* **`organizer.db` Atomik Arşiv Yedeği (`VACUUM INTO` + `PRAGMA integrity_check`):** WAL modundaki SQLite veritabanını doğrudan kopyalamak `-wal` / `-shm` tutarsızlığına yol açabilir. Export/yedekleme öncesinde `VACUUM INTO 'backup/organizer_snapshot.db'` ile tek dosyalı, sıkıştırılmış ve tutarlı bir kopya üretilmeli, ardından `PRAGMA integrity_check` ile doğrulanmalıdır.
* **BagIt (RFC 8493) Paketleme ve `manifest-sha256.txt` Üretimi:** Dışa aktarılan veya yerel indirilen medya arşivi için `bagit-python` (`--processes` paralel mod) veya standart `hashlib.sha256` ile `data/`, `bagit.txt`, `bag-info.txt`, `manifest-sha256.txt` ve `tagmanifest-sha256.txt` yapısı oluşturulmalıdır.
* **Kriptografik Doğrulama CLI Komutu (`verify-archive`):** Mevcut `src/maintenance.py` içine eklenecek bir komutla `manifest-sha256.txt` (ve isteğe bağlı hızlı tarama için `blake3` yan manifestosu) taranarak sessiz bit-rot vakaları raporlanmalıdır.

### P1 — Format Eskimesi Denetimi ve XMP Sidecar Üretimi
* **Medya Formatı ve Kodek Denetçisi (`audit-formats`):** Yerel arşiv dizininde **Siegfried (`sf -json`)** (veya Python fallback olarak dosya imzası) + **FFprobe** çalıştırılarak `.avi` (Cinepak/Indeo/DivX), `.wmv`, `.3gp`, `.bmp` ve eski QuickTime dosyaları tespit edilmeli; `photos` tablosuna (veya ayrı bir `preservation_audit` tablosuna) `pronom_puid`, `video_codec`, `obsolescence_risk` olarak kaydedilmelidir.
* **LoC RFS Uyumlu Göç (Migration) Önericisi:** Riskli tespit edilen videolar için kullanıcıya iki aşamalı dönüşüm komutu/rehberi sunulmalıdır:
  * *Arşiv Master'ı:* `ffmpeg -i input.avi -c:v ffv1 -level 3 -g 1 -c:a flac output.mkv` (RFC 9043 FFV1 v3 + Matroska).
  * *Aile İzleme Kopyası (DIP):* `ffmpeg -i input.avi -c:v libx264 -crf 18 -c:a aac output.mp4`.
* **ISO 16684-1 XMP Sidecar Üreticisi:** Orijinal dosyaya dokunmadan her medyanın yanına `<dosya_adi>.xmp` dosyası yazılarak `vision_analyses.visual_summary` (`dc:description`), `tags_json` (`digiKam:TagsList` / `IPTC:Keywords`), `taken_at_ms` (`exif:DateTimeOriginal`), GPS koordinatları ve `people_clusters.display_name` bilgileri kalıcı hale getirilmelidir.

### P2 — Kendi Kendini Açıklayan Dijital Miras Paketi (Zero-Runtime DIP)
* **Tek Tıkla Aile Mirası Dışa Aktarımı (`export-legacy-bundle`):**
  * Kök dizinde düz metin **`00_README_BENI_OKU.txt`** (arşivin yapısı, 3-2-1 kuralı hatırlatması ve herhangi bir OS'ta `sha256sum -c manifest-sha256.txt` doğrulama talimatı).
  * **`archive_catalog.json`**: Tüm albüm, fotoğraf, AI özeti, kişi ve konum verilerinin standart UTF-8 JSON çıktısı.
  * **`index.html`**: `src/preview_report.py` altyapısındaki `_safe_json_for_script()` ve göreli yol mantığı kullanılarak, hiçbir Python/sunucu gerektirmeyen, tarayıcıda çevrimdışı çalışan arama, filtreleme ve kişi/albüm gezinti arayüzü.

---

## 4. Kaynaklar ve Referanslar

| # | Kaynak / Standart / Araç | Kurum / Yazar | Kapsam | URL |
| :- | :--- | :--- | :--- | :--- |
| 1 | **RFC 8493: The BagIt File Packaging Format (V1.0)** | IETF (Kunze et al.) | Soğuk depolama paketleme ve `manifest-sha256.txt` standardı | https://www.ietf.org/rfc/rfc8493 |
| 2 | **LibraryOfCongress/bagit-python** | Library of Congress | Python BagIt kütüphanesi ve paralel manifest CLI | https://github.com/LibraryOfCongress/bagit-python |
| 3 | **BLAKE3 Official Repository** | BLAKE3-team | Merkle ağacı tabanlı paralel kriptografik hash | https://github.com/BLAKE3-team/BLAKE3 |
| 4 | **blake3 Python Bindings (PyPI)** | O'Connor (blake3-py) | Python için Rust/SIMD tabanlı `blake3` paketi | https://pypi.org/project/blake3 |
| 5 | **SHA-256 vs BLAKE3 for Backup Validation** | BackupValidation | Çok çekirdekli yedek doğrulama throughput kıyaslaması | https://www.backupvalidation.org/automated-backup-integrity-check-implementation/checksum-validation-pipelines/sha-256-vs-blake3-for-backup-validation |
| 6 | **File Hash Algorithms Benchmarks** | Utilities Bunker | CRC-32C, xxHash, SHA-256, BLAKE2b ve BLAKE3 kıyaslaması | https://utilitiesbunker.com/kb/file-hash-algorithms |
| 7 | **Silent Corruption: 1.53M-Drive Field Study** | Hesela | Disklerde sessiz bit-rot (checksum mismatch) istatistikleri | https://hesela.com/analyses/silent-corruption-checksum-mismatches |
| 8 | **Bit-Rot Verification Schedules for Cold Media** | Big Iron | HDD, SSD (JEDEC sızıntı riski), optik ve `cshatag`/`exFAT` | https://www.bigiron.cc/guides/bit-rot-verification-schedules-for-cold-media |
| 9 | **Fixity Checking Guide** | University of Melbourne | Checksum üretimi, periyodik doğrulama ve DPC kuralları | https://library.unimelb.edu.au/digital-stewardship/digital-preservation/digital-preservation-guides/fixity-checking |
| 10 | **Recommended Formats Statement (RFS 2025–2026)** | Library of Congress | Koruma için tercih/kabul edilen video ve görsel formatları | https://www.loc.gov/preservation/resources/rfs/RFS%202025-2026.pdf |
| 11 | **RFS – Moving Image Works** | Library of Congress | FFV1 v3 (Matroska), ProRes, IMF ve MP4 proxy hiyerarşisi | https://www.loc.gov/preservation/resources/rfs/moving.html |
| 12 | **RFS – Still Image Works** | Library of Congress | TIFF, JPEG 2000, PNG, JPEG, DNG/RAW tercihleri | https://www.loc.gov/preservation/resources/rfs/stillimg.html |
| 13 | **Preferences for Still Image Content** | Library of Congress | BMP formatının sınırlamaları ve tercih sıralaması | https://www.loc.gov/preservation/digital/formats/content/still_preferences.shtml |
| 14 | **Format Descriptions for Moving Images (FDD)** | Library of Congress | AVI (Cinepak/Indeo/DivX), WMV9, FFV1 format tanımları | https://www.loc.gov/preservation/digital/formats/fdd/video_fdd.shtml |
| 15 | **RFC 9043: FFV1 Video Coding Format** | IETF (Niedermayer, Rice, Martinez) | Kayıpsız video koruma kodeği ve çerçeve içi CRC fixity | https://www.rfc-editor.org/rfc/rfc9043.html |
| 16 | **PRONOM Technical Registry** | The National Archives (UK) | PUID tanımlayıcıları ve dosya formatı imza veritabanı | https://pronom.nationalarchives.gov.uk/about |
| 17 | **DROID File Format Identification Tool** | The National Archives (UK) | PRONOM tabanlı referans format tarama aracı | https://www.nationalarchives.gov.uk/information-management/manage-information/preserving-digital-records/droid |
| 18 | **Siegfried (GitHub & Docs)** | Richard Lehane (IT for Archivists) | Go tabanlı hızlı PRONOM/FDD/MIME format tanıma aracı | https://github.com/richardlehane/siegfried |
| 19 | **File Format Identification Reports (Code4Lib)** | Code4Lib Journal | Siegfried ve DROID çıktı alanlarının teknik analizi | https://journal.code4lib.org/articles/16351 |
| 20 | **FFprobe Documentation** | FFmpeg Project | Medya kapsayıcısı ve iç akış kodeği denetimi | https://ffmpeg.org/ffprobe.html?read=studio |
| 21 | **ISO 14721:2025 (OAIS Reference Model)** | ISO / CCSDS | SIP, AIP, PDI ve DIP arşiv paketleme modeli | https://www.iso.org/standard/87471.html?browse=tc |
| 22 | **CCSDS 650.0-M-3 (OAIS Magenta Book)** | CCSDS | OAIS teknik referans spesifikasyonu (2024) | https://ccsds.org/Pubs/650x0m3.pdf |
| 23 | **OAIS Guide to Good Practice** | Archaeology Data Service | AIP ve DIP içerik/PDI bileşenlerinin pratik açıklaması | https://guides.archaeologydataservice.ac.uk/guidesintro/oais |
| 24 | **E-ARK AIP & DIP Specifications** | DILCIS Board / Open Preservation | Uzun vadeli AIP ve erişim odaklı DIP paketleme standartları | https://dilcis.eu/specifications/aip |
| 25 | **ISO 16684-1:2019 (XMP Specification)** | ISO | Genişletilebilir Metadata Platformu veri modeli ve RDF/XML | https://www.iso.org/standard/75163.html?browse=ics |
| 26 | **FADGI Digitization Guidelines (3rd Ed.)** | FADGI | XMP sidecar, gömülü metadata ve depolama önerileri | https://www.digitizationguidelines.gov/guidelines/HIGHLIGHTED_Technical%20Guidelines%20for%20Digitizing%20Cultural%20Heritage%20Materials_3rd%20Edition_05092023.pdf |
| 27 | **XMP Sidecars Conventions** | Immich Documentation | `.jpg.xmp` adlandırma ve standart RDF etiket eşlemeleri | https://docs.immich.app/features/xmp-sidecars |
| 28 | **Personal Digital Archiving** | Library of Congress | Kişisel fotoğraf/video arşivleme ve medya ömrü kılavuzları | https://digitalpreservation.gov/personalarchiving |
| 29 | **The 3-2-1 Rule (Community Archives Toolkit)** | Digital Preservation Coalition | 3 kopya, 2 farklı medya, 1 offsite yedekleme stratejisi | https://www.dpconline.org/digipres/implement-digipres/community-archives-dp-toolkit/community-archives-toolkit-matrix/community-archives-make-copies/community-archives-make-copies-2 |
