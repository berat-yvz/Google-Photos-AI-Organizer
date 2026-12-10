# Alan 13: Ajan Protokolleri (MCP), Çevrimdışı Arşiv İçe Aktarma ve Çoklu Ekosistem Entegrasyonları

> **Kapsam:** Bu araştırma dokümanı, **Google Photos AI Organizer** projesinin tekil bir Google Fotoğraflar RPC boru hattından çıkarak:
> 1. Yapay zekâ ajanlarına (Claude Desktop, Cursor, Antigravity vb.) güvenli biçimde bağlanan yerel bir **Model Context Protocol (MCP)** sunucusuna (*Agentic Photo Curator*) dönüşmesini,
> 2. **Google Takeout JSON yan dosyaları (sidecar)** üzerinden tarayıcı ve ağ kısıtları olmadan tam kütüphane içe aktarma/senkronizasyon yapabilmesini,
> 3. **Immich, PhotoPrism ve yerel NAS/disk klasörleri** için temiz bir çoklu arka uç (*Multi-Backend Adapter*) protokolü sunmasını,
> 4. **31 Mart 2025 sonrası Google Photos Library API kısıtları ve Picker API** ile gerçekçi hibrit iş akışları kurgulamasını
>
> derinlemesine teknik literatür, resmi dokümantasyonlar ve mevcut kod tabanımız (`main.py`, `src/gphotos_rpc.py`, `src/executor.py`, `src/database.py`, `src/safety.py`) ışığında inceler.

---

## İçindekiler

1. [Projeyi Yerel Bir MCP Sunucusu Olarak Sunma (*Agentic Photo Curator*)](#1-projeyi-yerel-bir-mcp-sunucusu-olarak-sunma-agentic-photo-curator)
2. [Google Takeout JSON Yan Dosyalarıyla Çevrimdışı Tam Kütüphane İçe Aktarma](#2-google-takeout-json-yan-dosyalarıyla-çevrimdışı-tam-kütüphane-içe-aktarma)
3. [Immich, PhotoPrism ve Yerel NAS/Disk için Çoklu Arka Uç Adaptör Mimarisi](#3-immich-photoprism-ve-yerel-nasdisk-için-çoklu-arka-uç-adaptör-mimarisi)
4. [Google Photos Picker API ve Mart 2025 Sonrası Library API ile Hibrit İş Akışları](#4-google-photos-picker-api-ve-mart-2025-sonrası-library-api-ile-hibrit-iş-akışları)
5. [Önceliklendirilmiş Uygulama Yol Haritası (P0 / P1 / P2)](#5-önceliklendirilmiş-uygulama-yol-haritası-p0--p1--p2)
6. [Kaynaklar ve Referanslar](#6-kaynaklar-ve-referanslar)

---

## 1. Projeyi Yerel Bir MCP Sunucusu Olarak Sunma (*Agentic Photo Curator*)

### 1.1. Literatür ve Teknik Bulgular

**Model Context Protocol (MCP)**, büyük dil modellerinin (LLM) ve ajan istemcilerinin yerel veri kaynaklarına, araçlara (*Tools*), salt-okunur kaynaklara (*Resources*) ve istem şablonlarına (*Prompts*) JSON-RPC 2.0 üzerinden standartlaştırılmış biçimde erişmesini sağlar. Python ekosisteminde resmi referans SDK (`mcp` paketi, `modelcontextprotocol/python-sdk`), yüksek seviyeli dekoratör arayüzü olarak **`FastMCP`** sınıfını (`from mcp.server.fastmcp import FastMCP, Context`) sunar. Tip etiketlerinden (`type annotations`) ve docstring'lerden otomatik olarak JSON Schema 2020-12 girdi/çıktı şemaları türetilir.

#### Taşıma Katmanı (Transport): `stdio` vs. `Streamable HTTP`

MCP belirtimi iki birincil taşıma katmanı tanımlar (eski yalnızca-SSE aktarımı yerini Streamable HTTP'ye bırakmıştır):

| Özellik | `stdio` Transport | `Streamable HTTP` Transport |
| :--- | :--- | :--- |
| **Kullanım Senaryosu** | Yerel masaüstü/IDE ajanları (Claude Desktop, Cursor, Antigravity) | Ağ üzerinden veya web arayüzüyle paralel çalışan servisler |
| **Süreç Modeli** | İstemci sunucuyu alt süreç (*subprocess*) olarak başlatır; `stdin`/`stdout` üzerinden JSON-RPC çerçeveleri akar | Uzun ömürlü HTTP uç noktası (`POST`/`GET`), yanıtlar JSON veya SSE akışı olarak döner |
| **Güvenlik Yüzeyi** | Ağ portu açılmaz; yalnızca yerel işletim sistemi kullanıcısının yetkisiyle çalışır | Loopback (`127.0.0.1`) bağlama, `Origin` doğrulaması (DNS rebinding koruması), 4 MiB varsayılan gövde sınırı ve isteğe bağlı OAuth 2.1 gerekir |
| **Durum Yönetimi** | Süreç ömrüne bağlı durumlu (*stateful*) | `stateless_http=True, json_response=True` ile durumsuz (ölçeklenebilir) veya oturumlu (*stateful*) |
| **Kritik Kısıt** | **`stdout` tamamen JSON-RPC'ye ayrılmalıdır**; tek bir `print()` veya Rich tablosu protokolü bozar (tüm loglar `stderr`'e yönlendirilmelidir) | Eşzamanlı oturum sınırı ve boşta kalma (*idle timeout*) yönetimi gerekir |

#### Araç Ek Açıklamaları (`ToolAnnotations`), Yapılandırılmış Çıktı ve İnsan-Onaylı Kapılar (Elicitation)

MCP 2025-03-26 ve 2025-11-25 şemaları, araçların davranışını istemciye bildirmek için iki önemli mekanizma sunar:

1. **`ToolAnnotations` İpuçları:** Her araç dört isteğe bağlı ipucu taşıyabilir:
   - `readOnlyHint` (varsayılan `false`): Araç ortam durumunu değiştirmiyorsa `true`.
   - `destructiveHint` (varsayılan `true`, yalnızca `readOnlyHint=false` iken anlamlı): Silme/geri alınamaz değişiklik yapmıyor, yalnızca ekleme yapıyorsa `false`.
   - `idempotentHint` (varsayılan `false`): Aynı argümanlarla tekrar çağrıldığında ek yan etki üretmiyorsa `true` (ör. bizim checkpoint'li albüm ekleme yürütücümüz).
   - `openWorldHint` (varsayılan `true`): Kapalı yerel SQLite indeksinde çalışan araçlar için `false`.
   - **Kritik Güvenlik Notu:** MCP spesifikasyonu, `ToolAnnotations` alanlarının yalnızca **ipucu (hint)** olduğunu, güvenilmeyen sunuculardan gelen ipuçlarına dayanarak güvenlik kararı verilmemesi gerektiğini açıkça belirtir. Gerçek güvenlik sunucu tarafında zorunlu kılınmalıdır.

2. **Yapılandırılmış Çıktı (`outputSchema` / `structuredContent`):** Araçlar hem insan/LLM okunabilir `TextContent` hem de JSON Schema 2020-12 ile doğrulanmış `structuredContent` döndürerek ajanların plan özetlerini, albüm istatistiklerini ve fotoğraf kimliklerini halüsinasyon olmadan işlemesini sağlar.

3. **MCP Elicitation (İnsan-Onaylı Etkileşim):** `ctx.elicit(...)` mekanizması, bir yazma aracı çalışmadan önce MCP istemcisi üzerinden kullanıcıdan yapılandırılmış (Pydantic şemalı) açık onay veya URL tabanlı doğrulama istemeye olanak tanır. İstemci elicitation desteklemiyorsa, sunucu tarafında **iki aşamalı dry-run hash onayı** (*plan → `plan_hash` → execute with `confirm_hash`*) zorunlu geri dönüş (*fallback*) olarak uygulanmalıdır.

4. **MCP Resources (`@mcp.resource(...)`):** Veritabanındaki dinamik ama salt-okunur görünümler (ör. `gphotos://stats`, `gphotos://albums`, `gphotos://plans/current`, `gphotos://photos/{media_key}`) araç çağrısı yükü olmadan doğrudan bağlam (*context*) olarak eklenebilir.

5. **Sektör Referansı — PhotoPrism Yerleşik MCP Sunucusu:** PhotoPrism'in resmi MCP uygulaması (`docs.photoprism.app/developer-guide/api/mcp`), tam da bu ilkeyi doğrular biçimde başlangıçta **tamamen salt-okunur** 6 kütüphane aracı (`search_media`, `get_media`, `list_collections`, `get_collection`, `list_people`, `list_labels`) sunar ve erişim belirteçlerinde `mcp read photos albums people labels` şeklinde açık kapsam ayrımı zorunlu tutar.

### 1.2. Mevcut Kod Tabanımızla Bağlantı

Kod tabanımız MCP sunucusu olarak sunulmaya mimari açıdan oldukça elverişlidir, ancak birkaç kritik bağlanma noktasına dikkat edilmelidir:

- **Zengin CLI Yüzeyi (`main.py`):** Halihazırda 18 Typer komutu (`status`, `audit-albums`, `geo-enrich`, `plan`, `compare-plans`, `estimate`, `doctor`, `execute` vb.) ve alt katmanda bunları besleyen saf Python fonksiyonları (`run_plan`, `run_execute`, `Database.get_pipeline_stats`, `Database.get_completed_run_history`) mevcuttur.
- **Kritik `stdout` Kirliliği Riski:** `main.py`, `src/executor.py` ve yardımcı modüllerde `console = Console()` (Rich) varsayılan olarak `sys.stdout`'a yazar. Bir `stdio` MCP sunucusunda bu fonksiyonların doğrudan çağrılması JSON-RPC çerçevelerini bozar. MCP katmanı ya doğrudan `Database` / çekirdek servis fonksiyonlarını çağırmalı ya da Rich konsolunu `Console(stderr=True)` olarak izole etmelidir.
- **Hazır Güvenlik Bariyerleri (`src/executor.py` & `src/safety.py`):** `run_execute(...)` varsayılan olarak `execute=False` (dry-run) çalışır, `only_albums` ve `limit_actions` filtrelerini destekler, mutasyon öncesi `create_sqlite_backup(...)` ile sıcak SQLite yedeği alır, tarihli/dondurulmuş/paylaşılan albümlere yazmayı `SafetyViolationError` ile engeller ve `apply_with_bisection` ile idempotent checkpoint tutar. Bu tasarım, MCP yazma araçları için hazır bir "savunma derinliği" (*defense-in-depth*) sağlar.
- **SQLite WAL Eşzamanlılığı (`src/database.py`):** Veritabanımız zaten WAL (*Write-Ahead Logging*) modunda çalıştığından, bir MCP sunucusu arka planda okuma sorguları yaparken yerel `ui` paneli (port 8765) veya CLI işlemleri kilitlenmeden çalışabilir; ancak MCP salt-okunur araçları için bağlantının `mode=ro` (read-only URI) ile açılması ek güvenlik sağlar.

### 1.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Salt-Okunur Yerel `stdio` MCP Sunucusu (`src/mcp_server.py` + `python main.py mcp`):**
  - Resmi `mcp` Python SDK (`FastMCP("gphotos-organizer")`) ile salt-okunur araçlar: `get_library_status`, `list_albums`, `search_photos_local` (tarih, şehir, `primary_domain`, `activity_label`, kişi aliası ve `in_album` filtresiyle SQLite sorgusu), `inspect_current_plan`, `preview_plan_dry_run`, `compare_plans`, `estimate_quota`.
  - Tüm bu araçlar `ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)` ile işaretlenmeli ve yapılandırılmış JSON (`BaseModel` çıktısı) dönmelidir.
  - Salt-okunur MCP Resources: `gphotos://status`, `gphotos://albums`, `gphotos://plan/current`, `gphotos://photo/{media_key}`.
  - `stdio` başlatılırken tüm Python `logging` ve Rich çıktıları kesin olarak `sys.stderr`'e yönlendirilmelidir.
- **[P1] İnsan-Onaylı (Human-in-the-Loop) Yazma Araçları ve İki Aşamalı Onay Kapısı:**
  - `plan_thematic_albums` (yalnızca yerel `plan.json` üretir; `readOnlyHint=False, destructiveHint=False, openWorldHint=False`) ve `execute_approved_plan` araçları.
  - `execute_approved_plan` aracı varsayılan olarak `dry_run=True` kalmalı; gerçek yazma için hem `ctx.elicit(...)` kullanıcı onayı (destekleyen istemcilerde) hem de bir önceki `preview_plan_dry_run` çağrısından dönen deterministik SHA-256 `plan_digest` parametresi zorunlu tutulmalıdır.
  - Güvenlik gereği MCP üzerinden `execute_approved_plan` çağrılarında `limit_actions` üst sınırı (ör. tek çağrıda en fazla 250 öğe) ve `allow_shared_album_writes=False` kilidi korunmalıdır.
- **[P2] `Streamable HTTP` Transportu ve Kürasyon İstemleri (Prompts):**
  - `python main.py mcp --transport streamable-http --host 127.0.0.1 --port 8766` seçeneği (`stateless_http=True, json_response=True`), yerel Bearer token doğrulaması ve katı `Origin` başlığı kontrolüyle (DNS rebinding'e karşı) eklenebilir.
  - Hazır MCP Prompts: `triage_unassigned_photos` (kararsız `unassigned_review` karelerini ajanın kullanıcıyla adım adım sınıflandırması) ve `audit_album_overlaps` (örtüşen albümler için `canonical_album_map` önerisi).

---

## 2. Google Takeout JSON Yan Dosyalarıyla Çevrimdışı Tam Kütüphane İçe Aktarma

### 2.1. Literatür ve Teknik Bulgular

Google Takeout, Google Fotoğraflar kütüphanesinin tamamını çevrimdışı arşivler (`.zip` / `.tgz` parçaları) olarak dışa aktarır. Ancak Google, medya dosyalarının EXIF başlıklarını doğrudan güncellemek yerine düzenlenmiş tarih, GPS, açıklama, favori ve kişi etiketlerini ayrı **JSON yan dosyalarına (*sidecar*)** yazar. Topluluk araçlarının (`immich-go`, `GooglePhotosTakeoutHelper`, `ExifTool` topluluğu) 2024–2026 dönemindeki saha bulguları, Takeout dosya adlandırmasında çok sayıda belgelenmemiş kırılma olduğunu ortaya koymuştur:

#### 1. `.supplemental-metadata.json` Geçişi ve 46/51 Karakter Kesme Kuralı
- **2024 sonu sessiz değişiklik:** Google, klasik `IMG_1234.jpg.json` şemasını duyurmaksızın `IMG_1234.jpg.supplemental-metadata.json` biçimine geçirdi. Aynı Takeout arşivinde hem eski hem yeni biçim bir arada bulunabilir.
- **51 karakter toplam / 46 karakter gövde sınırı:** Google, yan dosya adını `.json` (5 karakter) hariç **46 karakter** (toplam 51 karakter; ZIP arşivlerinde UTF-16 kod birimi sayımıyla) olacak şekilde keser. `.supplemental-metadata` eki tek başına 22 karakter olduğundan, 24 karakterden uzun neredeyse her medya dosyasında ek rastgele noktalardan budanır:
  - `20161105_170829.jpg` → `20161105_170829.jpg.supplemental-metadata.json` (kesilmez)
  - `MVIMG_20191230_232926.jpg` → `MVIMG_20191230_232926.jpg.supplemental-metadat.json`
  - `PXL_20240817_202602411.mp4` → `PXL_20240817_202602411.mp4.supplemental-metada.json`
  - `Screenshot_20231027_123303_Facebook.jpg` → `Screenshot_20231027_123303_Facebook.jpg.supple.json`
  - Çok uzun adlarda (`>= 46` karakter) `.supplemental-metadata` tamamen silinir, hatta `.jpg` uzantısının bir kısmı da kesilir: `PXL_20230809_203449253.LONG_EXPOSURE-02.ORIGINA.jpg` → `PXL_20230809_203449253.LONG_EXPOSURE-02.ORIGIN.json`.

#### 2. Asimetrik Yineleme Numaralandırması (`(1)`, `(2)`, `(N)`)
Aynı klasörde adaş dosyalar bulunduğunda Google, yineleme sayacını medya dosyasında **uzantıdan önce**, yan dosyada ise **kesilmiş ekin sonuna** yerleştirir (Immich issue #30319 ve GPTH issue #353):
- Medya: `2025-04-28(3516).jpg`
- Yan dosya (yeni): `2025-04-28.jpg.supplemental-metadata(3516).json`
- Yan dosya (eski): `2025-04-28.jpg(3516).json`

Bu asimetri nedeniyle basit `%F.json` veya tek satırlık `ExifTool -tagsfromfile` komutları bu dosyaları sessizce atlar.

#### 3. Düzenlenmiş Kopyalar (`-edited`) ve Live/Motion Fotoğraflar
- **Yerelleştirilmiş `-edited` ekleri:** Google Fotoğraflar'da düzenlenen kopyalar kullanıcının arayüz diline göre en az 12 farklı ek alır (`-edited`, `-düzenlendi`, `-bearbeitet`, `-modifié`, `-editado`, `-modificato`, `-bewerkt`, `-edytowany`, `-redigerad`, `-muokattu`, `-отредактировано`, `-編集済み`). Bu dosyaların kendi JSON'u yoktur; orijinal dosyanın yan dosyasını devralmaları gerekir.
- **Live / Motion Photos:** iOS Live Photo (`.HEIC` + `.MOV`) veya Android Motion Photo video bileşenlerinin çoğu zaman ayrı JSON'u yoktur; aynı taban adlı fotoğrafın yan dosyasından tarih ve GPS devralınır.

#### 4. JSON Şema Alanları ve Klasör Yapısı
Tipik bir Takeout yan dosyası şu kritik alanları barındırır:
- `title`: Orijinal kesilmemiş dosya adı (uzun kesilmiş dosya adlarını kurtarmada birincil çapa).
- `description`: Kullanıcının eklediği açıklama.
- `photoTakenTime.timestamp` ve `creationTime.timestamp`: Unix saniye cinsinden çekim ve yükleme zamanı (`photoTakenTime` birincildir).
- `geoDataExif` vs. `geoData`: `geoDataExif` kameranın kaydettiği gerçek EXIF GPS bilgisidir; `geoData` ise Google'ın tahmini veya kullanıcı tarafından sonradan elle girilen konumudur (sıfır `0.0, 0.0` olmayan değerlerde `geoDataExif` → `geoData` öncelik zinciri uygulanmalıdır).
- `people`: `[{"name": "..."}]` biçiminde etiketlenmiş kişi adları.
- `favorited`: Boolean favori bayrağı.
- **Klasör ve Çok Parçalı ZIP Yapısı:** `Photos from YYYY/` yıl klasörleri tüm kütüphaneyi, diğer klasörler ise albümleri temsil eder (her albüm klasöründe albüm başlığı, açıklaması ve oluşturma tarihini tutan bir `metadata.json` bulunur). Aynı fotoğraf hem yıl klasöründe hem birden çok albüm klasöründe tekrarlanabilir; ayrıca çok parçalı ZIP'lerde bir medya dosyası `takeout-001.zip` içinde, onun JSON yan dosyası ise `takeout-004.zip` içinde gelebilir!

#### 5. Açık Kaynak Ekosistem Desenleri
- **`immich-go` (`simulot/immich-go`):** Çok parçalı ZIP'leri diske açmadan doğrudan akışla okur, önek tabanlı (*prefix-based*) sidecar eşleyici kullanır ve issue #1453 kapsamında disk taşmasını önlemek için **kalıcı kataloglu artımlı uzlaştırma** (*checksum-based logical assets + deferred metadata reconciliation*) mimarisini tanımlamıştır.
- **`GooglePhotosTakeoutHelper` (GPTH) vs. Yeni Nesil Çatallar:** Orijinal GPTH deposunda issue #353 (`.supplemental-metadata.json`) uzun süre birleştirilmeden açık kalmış; bunun üzerine `GooglePhotosTakeoutHelper_Neo`, `google-takeout-metadata-fixer` (Python) ve `gphotos-takeout-organizer` gibi modern araçlar önek eşleştirme, içerik-hash tekilleştirme ve 12 dilli `-edited` desteğini standartlaştırmıştır.
- **`ExifTool`:** Ham `-tagsfromfile "%d/${filename;$_.=\".supplemental-metadata\";length>46 and $_=substr($_,0,46);$_.=\".json\"}"` Perl ifadesi basit vakaları çözse de `(N)` asimetrisini, `-edited` kopyalarını ve eski/yeni karma arşivleri tek geçişte çözemez; bu nedenle eşleştirme Python tarafında yapılıp ExifTool yalnızca (istenirse) ikili yazma katmanı olarak kullanılmalıdır.

### 2.2. Mevcut Kod Tabanımızla Bağlantı

Mevcut boru hattımızda Faz 1 (`src/auth_and_scraper.py` + `src/gphotos_rpc.py`), kütüphaneyi ve albümleri canlı Patchright tarayıcı oturumu üzerinden sayfalarca `batchexecute` RPC çağrısıyla tarar. 50.000+ fotoğraflı bir arşivde bu işlem hem uzun sürer hem de oturum/hız sınırı (*rate limit*) riski taşır.

Takeout içe aktarıcısının mevcut şemamızla birebir örtüşen noktaları şunlardır:
- **`photos` Tablosu:** Takeout'tan gelen SHA-256 içerik özeti `dedup_key` olarak, göreli arşiv yolu veya deterministik özet `media_key` olarak (ör. `takeout:<sha256[:16]>`) yazılabilir. Yerel küçük resim (*thumbnail*) üretimi doğrudan ZIP/diskteki orijinal dosyadan Pillow ile çevrimdışı yapılabilir (0 ağ isteği).
- **`albums` ve `album_items` Tabloları:** Her albüm klasöründeki `metadata.json` dosyası `albums` tablosuna, içindeki dosyaların SHA-256 eşleşmeleri `album_items` tablosuna işlenir; böylece `skip_in_albums=True` mantığımız çevrimdışı ortamda da eksiksiz çalışır.
- **`src/geo_intelligence.py`:** Takeout JSON'daki `geoDataExif` / `geoData` koordinatları doğrudan mevcut `normalize_wgs84_coords` ve `OfflineGeoResolver` (GeoNames `cities15000`) hattını besler; Null Island `(0.0, 0.0)` süzgeciyle temizlenir.
- **`people_clusters` Tablosu:** JSON içindeki `people[].name` alanı, mevcut gizlilik kalkanı politikamıza uygun şekilde anonim alias'lara (`Person_01`, `Person_02`) dönüştürülerek `sync-people` RPC'sine gerek kalmadan doldurulabilir.
- **Hibrit Köprü:** Kullanıcı önce Takeout ile tüm kütüphaneyi çevrimdışı analiz edip planlayabilir, ardından canlı Google Fotoğraflar'da yalnızca `dedup_key` / dosya adı + zaman damgası eşleştirmesiyle gerçek `media_key` değerlerini çözebilir.

### 2.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Deterministik Takeout Sidecar Eşleyici ve CLI Komutu (`src/takeout_importer.py` + `python main.py import-takeout`):**
  - Çok aşamalı eşleştirme kademesi (her klasör için `SidecarIndex`):
    1. Tam ad + `.supplemental-metadata.json` veya `.json`
    2. 46 karakter UTF-16 önek kesme eşleştirmesi (`.supplemental-metadata` önekinin herhangi bir uzunluğu + `.json`)
    3. Asimetrik `(N)` yineleme eşleştirmesi (`stem(N).ext` ↔ `stem.ext.<prefix>(N).json`)
    4. 12+ dilli `-edited` / `-düzenlendi` soyma ve Live Photo (`.mp4`/`.mov` → `.heic`/`.jpg`) eşleştirme
    5. Son çare: klasördeki eşleşmemiş JSON dosyalarının içindeki `title` alanıyla doğrudan eşleştirme.
  - Zaman damgası önceliği: `photoTakenTime.timestamp` → EXIF `DateTimeOriginal` → dosya adı desen ayrıştırıcı (`src/maintenance.py` `backfill-metadata` mantığı) → `Photos from YYYY` klasör yılı.
- **[P1] Çok Parçalı ZIP Akışlı Tarama ve SHA-256 Tekilleştirme:**
  - `zipfile.ZipFile` ile birden fazla `takeout-*.zip` dosyasını diske tamamen açmadan iki geçişli tarama: Geçiş 1 tüm JSON sidecar'ları ve albüm `metadata.json` dosyalarını bellek içi indekse alır (disk/RAM maliyeti çok düşük); Geçiş 2 medya dosyalarını akışla okuyup SHA-256, `dHash` ve 512px WebP/JPEG thumbnail üretir, yıl ve albüm klasörlerindeki kopyaları tek mantıksal fotoğrafta birleştirir.
- **[P2] Artımlı Katalog Uzlaştırma ve XMP Dışa Aktarma:**
  - `immich-go #1453` deseninden esinlenerek, parça parça indirilen Takeout ZIP'leri arasında eksik kalan yan dosyaları sonradan eşleştirip SQLite kaydını güncelleyen artımlı uzlaştırma tablosu (`takeout_ingest_log`) ve isteğe bağlı ExifTool/XMP dışa aktarma (`export-xmp`).

---

## 3. Immich, PhotoPrism ve Yerel NAS/Disk için Çoklu Arka Uç Adaptör Mimarisi

### 3.1. Literatür ve Teknik Bulgular

Kullanıcıların giderek artan bir bölümü Google Fotoğraflar'dan kendi barındırdıkları (*self-hosted*) **Immich** veya **PhotoPrism** sunucularına ya da doğrudan **yerel NAS/disk** arşivlerine geçmektedir. Bu üç ekosistemin API ve veri modelleri incelendiğinde önemli mimari farklar ortaya çıkar:

#### 1. Immich REST API
- **Kimlik Doğrulama ve İzinler:** `x-api-key` HTTP başlığı ile ince taneli izin modeli sunar. Salt-okunur tarama için `album.read`, `asset.read`, `asset.view`, `person.read`; albüm organizasyonu için ek olarak `album.create`, `album.update`, `albumAsset.create` yeterlidir (`asset.delete` izni hiç verilmeden yapısal güvenlik sağlanır).
- **Temel Uç Noktalar:**
  - Albümler: `GET /api/albums` (liste), `POST /api/albums` (`{"albumName": "..."}` → `201`), `PATCH /api/albums/{id}` (başlık/açıklama güncelleme), `PUT /api/albums/{id}/assets` (`{"ids": [...]}` toplu ekleme → `BulkIdResponseDto[]`, 100'lük yığınlar önerilir).
  - Arama ve Listeleme: `POST /api/search/metadata` (`albumIds`, `personIds`, `takenAfter`, `takenBefore`, `city`, `country`, `withExif`, `withPeople`, `page`) ve `POST /api/search/smart` (Immich'in kendi CLIP/semantik arama motoru, `isNotInAlbum`, `ocr` filtreleriyle).
  - Kişiler ve Küçük Resimler: `GET /api/people?size=1000&withHidden=false`, `GET /api/assets/{id}/thumbnail`, `PUT /api/assets/{id}` (senkron açıklama güncelleme; XMP yan dosyası ise asenkron iş kuyruğuyla işlenir).
- **Immich v3 Kritik Kırılımı:** Immich v3'te `GET /api/albums/{id}` yanıtından gömülü `assets` dizisi kaldırılmıştır (HTTP 200 dönmesine rağmen albüm boş görünür). Albüm içeriklerini güvenilir biçimde çekmek için `POST /api/search/metadata` (`albumIds: [id]`) veya `GET /api/timeline/bucket?size=MONTH&albumId={id}` kullanılmalıdır.

#### 2. PhotoPrism REST API ve WebDAV
- **Kimlik Doğrulama:** Kullanıcıya bağlı *App Password* (`Authorization: Bearer <token>` veya `POST /api/v1/session`) ya da *Client Access Token* (`photoprism auth add`) ile kapsam tabanlı (`photos`, `albums`, `people`, `labels`, `webdav`, `mcp`, `read`, `write`) yetkilendirme sağlar. Not: `write` kapsamı salt-yazma değildir, etkilenen kaynağın üstverisini döndürür; ayrıca Client Access Token WebDAV için kullanılamaz (WebDAV için kullanıcı hesabı + App Password gerekir).
- **Temel Uç Noktalar:**
  - Fotoğraf/Stack Arama: `GET /api/v1/photos?merged=true&count=1000&offset=0&s={album_uid}&q=...` (PhotoPrism'de bir fotoğraf birden fazla dosyadan oluşan bir *Stack* olabilir; `merged=true` ardışık dosyaları tek fotoğrafta toplar). Kimlikler tahmin edilemeyen rastgele `UID` ve küçük resimler için SHA-1 `Hash` üzerinden yürür.
  - Albümler: `GET /api/v1/albums/{uid}`, `POST /api/v1/albums`, `POST /api/v1/albums/{uid}/photos` (`form.Selection` gövdesiyle).
  - WebDAV ve Yan Dosyalar: `originals/` ve `import/` klasörlerine WebDAV erişimi sunar; ancak yeni yüklemelerde varsayılan `PHOTOPRISM_AUTO_INDEX=300` (5 dakika) bekleme süresi vardır. ExifTool üzerinden JSON yan dosyaları üretir; yerleşik bağımsız `.xmp` okuyucusu ise sınırlı alan setini (başlık, açıklama, anahtar kelimeler, tarih, kamera, favori) destekler. Ayrıca resmi REST API henüz kesin bir kullanımdan kaldırma (*deprecation*) politikasına tabi değildir.

#### 3. Yerel NAS / Disk Klasörleri + XMP Yan Dosyaları
- **Kimlik ve Tekilleştirme:** İçerik özeti (`SHA-256` veya `xxHash`) `dedup_key`, kütüphane köküne göre normalize edilmiş POSIX yolu `media_key` olarak kullanılır.
- **Tahribatsız Albümleme Stratejileri:**
  1. **XMP Yan Dosyaları (`.xmp`):** Orijinal JPEG/HEIC/RAW dosyasına dokunmadan `dc:subject`, `lr:hierarchicalSubject` (ör. `Albümler|Doğa ve Yürüyüş`), `dc:description` alanlarına yazım (Lightroom, DigiKam, Immich ve PhotoPrism ile tam uyumlu).
  2. **Sanal Albüm Klasör Ağacı (Symlink / Hardlink):** `Albums/<Albüm Adı>/` altında sembolik veya sabit bağlantılar oluşturarak sıfır ek disk tüketimiyle dosya yöneticisinde doğrudan gezilebilir albümler üretmek (Windows/NAS ortamlarında symlink izni yoksa hardlink → JSON manifest geri dönüşü).

#### Karşılaştırma Matrisi

| Boyut | Google Photos (`batchexecute` RPC) | Immich REST API | PhotoPrism REST / WebDAV | Yerel NAS / Disk + XMP |
| :--- | :--- | :--- | :--- | :--- |
| **Kimlik Doğrulama** | Patchright tarayıcı çerezleri + `WIZ_global_data` | `x-api-key` (granüler izinler) | Bearer App Password / Access Token | Yerel dosya sistemi / SMB-NFS |
| **Kütüphane Tarama** | `lcxiM` (imleçli sayfalama) | `POST /api/search/metadata` | `GET /api/v1/photos?merged=true` | `os.scandir` + Exif/PIL |
| **Albüm Listeleme** | `Z5xsfc` + `snAcKc` | `GET /api/albums` + `search/metadata` | `GET /api/v1/albums` + `photos?s=` | Klasör / XMP / manifest |
| **Albüme Ekleme** | `OXvT9d` + `E1Cajb` (250'lik + bisection) | `POST /api/albums` + `PUT /api/albums/{id}/assets` | `POST /api/v1/albums` + `POST .../photos` | XMP `dc:subject` + symlink/hardlink |
| **Kişi Kümeleri** | `EzkLib` (kısıtlı web araması) | `GET /api/people` (doğrudan REST) | `GET /api/v1/subjects` / MCP `list_people` | XMP `mwg-rs:RegionList` |
| **Albüm Öğe Sınırı** | 20.000 (taşma bölme gerekli) | Pratik sınır yok | Pratik sınır yok | Dosya sistemi sınırı |
| **API Kararlılığı** | Resmi değil (şema kayması riski) | OpenAPI v2/v3 (yüksek; v3 albüm değişikliği) | Orta (resmi deprecation politikası yok) | En yüksek (açık standart XMP) |

#### Python `PhotoBackend` Protokol Tasarımı (`typing.Protocol`)

Arayüz Ayrımı İlkesi (*Interface Segregation Principle*) gereği okuma, yazma ve kişi/arama yetenekleri ayrı `@runtime_checkable` `Protocol` sınıflarına bölünmelidir; böylece salt-okunur kaynaklar (Takeout, Picker API) yazma metotlarını sahte (*stub*) olarak uygulamak zorunda kalmaz:

```python
from __future__ import annotations
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

@dataclass(frozen=True)
class BackendAlbum:
    album_key: str
    title: str
    item_count: int = 0
    is_shared: bool = False
    auth_key: str | None = None
    modified_ts_ms: int | None = None

@dataclass(frozen=True)
class BackendMediaItem:
    media_key: str
    dedup_key: str
    thumbnail_url: str | None = None
    local_path: str | None = None
    taken_at_ms: int | None = None
    lat: float | None = None
    lon: float | None = None
    location_name: str | None = None
    file_name: str | None = None
    is_video: bool = False

@dataclass(frozen=True)
class BatchWriteResult:
    applied_keys: list[str]
    failed_keys: list[str]
    error_message: str | None = None

@runtime_checkable
class PhotoReadBackend(Protocol):
    backend_name: str
    async def list_albums(self) -> list[BackendAlbum]: ...
    async def list_album_dedup_keys(self, album: BackendAlbum) -> set[str]: ...
    def iter_library_items(
        self, *, cursor: str | None = None, limit: int | None = None
    ) -> AsyncIterator[tuple[list[BackendMediaItem], str | None]]: ...
    async def fetch_thumbnail_bytes(self, item: BackendMediaItem, *, size_px: int = 512) -> bytes: ...

@runtime_checkable
class PhotoWriteBackend(Protocol):
    album_item_limit: int | None  # Google Photos: 20_000; Immich/Local: None
    write_batch_size: int         # Google Photos: 250; Immich: 100
    async def create_album(self, title: str) -> str: ...
    async def add_items_to_album(
        self, album_key: str, media_keys: Sequence[str], *, is_shared: bool = False
    ) -> BatchWriteResult: ...
```

### 3.2. Mevcut Kod Tabanımızla Bağlantı

- **`src/executor.py`:** `run_execute(..., rpc_client: Any | None = None)` parametresi hâlihazırda bağımlılık enjeksiyonu (*dependency injection*) için bir dikiş (*seam*) sunuyor. Ancak içinde `open_browser_session(config)`, `GPhotosRpcClient`, `add_items_to_shared_album` ve `apply_with_bisection` doğrudan Google Photos RPC'ye gömülü. Bu katmanın `PhotoWriteBackend` protokolünü kabul edecek şekilde soyutlanmasıyla, mevcut güvenlik kontrolleri (tarih yasağı, dondurulmuş albüm koruması, SQLite sıcak yedeği, idempotent checkpoint) sıfır kod tekrarıyla Immich, PhotoPrism ve yerel NAS için de otomatik olarak geçerli olur!
- **`src/gphotos_rpc.py` & `src/models.py`:** `RpcAlbum`, `RpcLibraryItem`, `RpcAlbumItem` modelleri doğrudan `BackendAlbum` ve `BackendMediaItem`'a haritalanabilir; `GPhotosRpcClient` tek bir ince sarmalayıcı (`GPhotosRpcBackend`) ile `PhotoReadBackend` + `PhotoWriteBackend` protokollerini eksiksiz sağlar.
- **`src/database.py`:** `photos` ve `albums` tablolarına `backend_type TEXT NOT NULL DEFAULT 'gphotos_rpc'` ve `external_uri TEXT` sütunlarının `PRAGMA user_version` göçüyle eklenmesi, tek bir SQLite kataloğunda birden fazla arka ucu (ör. Takeout'tan okuma + Immich'e yazma) yönetmeyi mümkün kılar.

### 3.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] `src/backends/` Paketinin ve `PhotoReadBackend` / `PhotoWriteBackend` Protokollerinin Tanımlanması:**
  - `src/backends/base.py`: Yukarıdaki protokoller ve ortak veri sınıfları.
  - `src/backends/gphotos_rpc.py`: Mevcut `GPhotosRpcClient` + `apply_with_bisection` + Patchright oturum yaşam döngüsünü bu protokollere uyarlayan varsayılan adaptör (sıfır geriye dönük kırılma).
  - `src/executor.py`: `rpc_client` yerine `backend: PhotoWriteBackend` kabul edecek (geriye dönük uyumluluk için `rpc_client` alias'ını koruyacak) şekilde güncellenmesi.
- **[P1] `ImmichBackend` ve `LocalFilesystemBackend` Adaptörleri:**
  - `src/backends/immich.py`: `httpx.AsyncClient` + `x-api-key`; Immich v3 uyumlu `POST /api/search/metadata` sayfalama, `GET /api/people` kişi senkronizasyonu, `PUT /api/albums/{id}/assets` (100'lük yığın + kısmi hata ayrıştırma).
  - `src/backends/local_fs.py`: Yerel/NAS klasör tarayıcısı, SHA-256 `dedup_key`, Pillow yerel thumbnail, tahribatsız XMP sidecar (`dc:subject` + `lr:hierarchicalSubject`) ve opsiyonel symlink/hardlink albüm ağacı.
- **[P2] `PhotoPrismBackend` ve Arka Uçlar Arası Köprü:**
  - `src/backends/photoprism.py`: Bearer App Password ile `/api/v1/photos?merged=true` ve `/api/v1/albums/{uid}/photos` desteği.
  - `config.yaml` içinde `backend.provider` seçimi ve `main.py doctor` komutunda seçili arka uç sağlık/izin denetimi.

---

## 4. Google Photos Picker API ve Mart 2025 Sonrası Library API ile Hibrit İş Akışları

### 4.1. Literatür ve Teknik Bulgular

#### 31 Mart 2025 Library API Değişiklikleri (Dönüm Noktası)
Google, 18 Eylül 2024'te duyurduğu ve **31 Mart 2025** itibarıyla yürürlüğe koyduğu politikayla Google Photos Library API'nin erişim modelini kökten daralttı:

- **Kaldırılan OAuth 2.0 Kapsamları (Artık `403 PERMISSION_DENIED` döner):**
  - `https://www.googleapis.com/auth/photoslibrary.readonly`
  - `https://www.googleapis.com/auth/photoslibrary.sharing`
  - `https://www.googleapis.com/auth/photoslibrary`
- **Kalan Library API Kapsamları (Yalnızca Uygulamanın Kendi Oluşturduğu Veri):**
  - `photoslibrary.appendonly` (yeni medya yükleme ve yeni albüm oluşturma)
  - `photoslibrary.readonly.appcreateddata` (yalnızca bu uygulamanın yüklediği öğeleri/albümleri okuma)
  - `photoslibrary.edit.appcreateddata` (`albums.addEnrichment`, `albums.batchAddMediaItems`, `albums.batchRemoveMediaItems` dahil — ancak **yalnızca** uygulamanın kendi oluşturduğu albüm ve medya öğeleri üzerinde!)
- **Paylaşılan Albümler:** Paylaşma, paylaşımı kaldırma, katılma, ayrılma ve paylaşılan albümleri listeleme uç noktalarının tamamı kaldırıldı (`403 PERMISSION_DENIED`).
- **Google Issue Tracker (#370538326) Yanıtı:** Geliştiricilerin onaylı uygulamalar için `photoslibrary.readonly` istisnası talebi Google tarafından `Won't Fix (Intended Behavior)` olarak kapatıldı. Yani hiçbir üçüncü parti uygulama veya MCP sunucusu resmi API üzerinden kullanıcının mevcut Google Fotoğraflar kütüphanesini tarayamaz, mevcut albümlerini listeleyemez veya mevcut fotoğraflarını albümlere ekleyemez.

#### Google Photos Picker API Oturum Akışı ve Teknik Sınırları
Google, mevcut kütüphaneden fotoğraf seçimi için tek resmi yol olarak **Google Photos Picker API**'yi (`https://www.googleapis.com/auth/photospicker.mediaitems.readonly`) sunmaktadır:

1. **Oturum Oluşturma (`POST /v1/sessions`):** Uygulama yeni bir `PickingSession` oluşturur. `pickingConfig.maxItemCount` en fazla **2.000** olabilir (boş veya `>2000` verilirse 2.000'e sabitlenir). Yanıtta `id`, `pickerUri`, `expireTime` ve `pollingConfig` (`pollInterval`, `timeoutIn`) döner.
2. **Kullanıcı Seçimi:** Uygulama `pickerUri` adresini (web için sonuna `/autoclose` ekleyerek) veya QR kodunu kullanıcıya gösterir. Kullanıcı Google Fotoğraflar arayüzüne gider, Google'ın kendi arama çubuğunu da kullanarak fotoğrafları **elle** seçip onaylar.
3. **Yoklama (*Polling* — `GET /v1/sessions/{sessionId}`):** Uygulama, `pollingConfig.pollInterval` süresine uyarak `mediaItemsSet == true` olana veya `timeoutIn` dolana kadar oturumu sorgular.
4. **Seçilen Öğeleri Listeleme ve İndirme (`GET /v1/mediaItems?sessionId=...`):** Her `PickedMediaItem.mediaFile` nesnesi bir `baseUrl` içerir.
   - `baseUrl` yalnızca **60 dakika** geçerlidir (kullanıcı izni iptal ederse daha erken düşer) ve Picker API'de indirme isteği geçerli OAuth Bearer başlığı gerektirir.
5. **Temizlik (`DELETE /v1/sessions/{sessionId}`):** Medya baytları indirildikten sonra oturum silinir.
6. **Yapısal Sınırlar:** Webhook yoktur (yeni fotoğrafları otomatik izleyemez), her oturum manuel insan seçimi gerektirir, oturum başına 2.000 öğe tavanı vardır ve Picker API üzerinden Google Fotoğraflar'da albüm oluşturma veya albüme ekleme **yapılamaz**.

### 4.2. Mevcut Kod Tabanımızla Bağlantı

Bu teknik gerçeklik, projemizin mimari gerekçesini net biçimde doğrular:

| Yetenek | Resmi Library + Picker API (Mart 2025+) | Mevcut Patchright `batchexecute` RPC (`src/gphotos_rpc.py`) |
| :--- | :--- | :--- |
| Tüm kütüphaneyi otomatik tarama | **İmkânsız** (`403 PERMISSION_DENIED`) | **Destekli** (`lcxiM` + imleçli devam) |
| Mevcut albümleri ve üyeliklerini okuma | **İmkânsız** (yalnızca app-created) | **Destekli** (`Z5xsfc` + `snAcKc` + delta önbellek) |
| Kişi/evcil hayvan kümelerini okuma | **İmkânsız** | **Destekli** (`EzkLib` salt-okunur) |
| Mevcut fotoğrafları albümlere ekleme | **İmkânsız** | **Destekli** (`OXvT9d`, `E1Cajb`, `laUYf` + bisection) |
| Kullanıcının elle seçtiği ≤2.000 fotoğrafı çerezsiz alma | **Destekli** (Picker API, OAuth 2.0) | Gerek yok (doğrudan tam erişim var) |
| Yerel/NAS fotoğraflarını yeni Google albümüne yükleme | **Destekli** (`appendonly` + `edit.appcreateddata`) | Gerekli değil / desteklenmiyor |

**Mimari Sonuç:** Resmi Google Photos API'leri, mevcut Patchright `batchexecute` RPC motorumuzu **ikame edemez**; çünkü projemizin temel değer önerisi *kullanıcının mevcut, dağınık kütüphanesini otomatik tarayıp mevcut/yeni tematik albümlere yerleştirmektir*. Ancak resmi API'ler iki belirli **hibrit iş akışında** değerli tamamlayıcılar olarak konumlanabilir:

1. **Çerezsiz Seçmeli Kürasyon Girişi (Picker API → Yerel AI + Immich/NAS):** Tarayıcı oturumu/Patchright kullanmak istemeyen kullanıcılar, Picker API ile Google Fotoğraflar'dan seçtikleri ≤2.000 fotoğrafı (ör. "2025 Tatili" aramasıyla) 60 dakikalık `baseUrl` penceresinde yerel SQLite + thumbnail önbelleğine çeker; ardından mevcut Gemini Vision + kümeleme + önizleme boru hattımız bunları Immich'e, PhotoPrism'e veya yerel NAS/XMP klasörlerine tematik albümler hâlinde düzenler.
2. **Yerel Arşivden Google Fotoğraflar'a Resmi Yükleme Köprüsü (`appendonly` + `edit.appcreateddata`):** Takeout veya yerel NAS'ta düzenlenmiş yeni fotoğrafları Google Fotoğraflar'a geri yüklemek isteyen kullanıcılar için, uygulama-yönetimli tematik albümler resmi Library API üzerinden güvenli ve uzun ömürlü biçimde oluşturulabilir.

### 4.3. Uygulanabilir Geliştirme Önerileri (P0 / P1 / P2)

- **[P0] Mimari Karar Kaydı (ADR) ve Kapsam Netleştirmesi:**
  - Proje dokümantasyonunda Patchright RPC'nin Mart 2025 sonrası API kısıtları nedeniyle birincil tam-kütüphane motoru olmaya devam edeceğinin, Picker API'nin ise yalnızca seçmeli giriş (*intake*) için tamamlayıcı rol oynayacağının açıkça kayıt altına alınması.
- **[P1] Opsiyonel Picker API Giriş Adaptörü (`src/backends/gphotos_picker.py` + `python main.py import-picker`):**
  - OAuth 2.0 PKCE akışı (`photospicker.mediaitems.readonly`), `POST /v1/sessions` (`maxItemCount`), tarayıcıda `pickerUri + "/autoclose"` açma veya terminalde QR kod gösterme, `pollingConfig.pollInterval` uyumlu polling, 60 dakika dolmadan `baseUrl` üzerinden 512px thumbnail (`=w512-h512`) veya orijinal medya indirme ve ardından `DELETE /v1/sessions/{sessionId}` ile oturumu temizleme.
- **[P2] Resmi `appendonly` Yükleme Köprüsü (`src/backends/gphotos_official_upload.py`):**
  - Yalnızca yerel NAS / Takeout kaynaklı fotoğrafları Google Fotoğraflar'a yeni tematik albümler olarak aktarmak isteyen kullanıcılar için `photoslibrary.appendonly` + `photoslibrary.edit.appcreateddata` kullanan opsiyonel yükleme adaptörü.

---

## 5. Önceliklendirilmiş Uygulama Yol Haritası (P0 / P1 / P2)

| Öncelik | Modül / Özellik | Kapsam ve Beklenen Etki | Bağımlılık |
| :---: | :--- | :--- | :--- |
| **P0** | `src/backends/base.py` & `gphotos_rpc.py` adaptörü | `PhotoReadBackend` / `PhotoWriteBackend` protokolleri; `executor.py` soyutlaması | `src/executor.py`, `src/gphotos_rpc.py` |
| **P0** | `src/mcp_server.py` (`python main.py mcp`, `stdio`) | Salt-okunur `FastMCP` araçları + MCP Resources + `stderr` izolasyonu | `mcp` SDK, `src/database.py` |
| **P0** | `src/takeout_importer.py` (`import-takeout`) | 46 karakter UTF-16 önek + `(N)` asimetrisi + 12 dil `-edited` eşleyici | `src/database.py`, `src/geo_intelligence.py` |
| **P1** | MCP İnsan-Onaylı Yazma Kapısı (`Elicitation` + `plan_digest`) | Ajanların güvenli biçimde dry-run plan üretip onaylı albüm yazması | P0 MCP sunucusu, `src/executor.py` |
| **P1** | `ImmichBackend` & `LocalFilesystemBackend` | Immich v3 uyumlu REST adaptörü + XMP/symlink yerel NAS adaptörü | P0 `PhotoBackend` protokolü |
| **P1** | Çok parçalı ZIP akışlı Takeout + SHA-256 tekilleştirme | Disk açmadan 50K–200K fotoğraflık Takeout'u albüm üyelikleriyle indeksleme | P0 `takeout_importer.py` |
| **P1** | `gphotos_picker.py` (`import-picker`) | Çerezsiz, OAuth 2.0 tabanlı ≤2.000 fotoğraflık hibrit seçmeli giriş | OAuth 2.0 istemci yapılandırması |
| **P2** | `Streamable HTTP` MCP + `PhotoPrismBackend` + `appendonly` köprüsü | Ağ/web uyumlu MCP, PhotoPrism `/api/v1` adaptörü ve resmi yükleme köprüsü | P1 tamamlanması |

---

## 6. Kaynaklar ve Referanslar

| # | Kaynak / Doküman | Kategori | URL |
| :---: | :--- | :--- | :--- |
| 1 | Model Context Protocol — *Schema Reference (`ToolAnnotations`, `outputSchema`, `Resource`)* | Resmi Spesifikasyon | https://modelcontextprotocol.io/specification/draft/schema |
| 2 | Model Context Protocol — *Building Servers with MCP Python SDK (`FastMCP`, Streamable HTTP, Elicitation)* | Resmi SDK Dokümanı | https://py.sdk.modelcontextprotocol.io/v1/server |
| 3 | MCP.Directory — *Build MCP in Python: FastMCP vs FastAPI-MCP vs Python SDK* | Teknik Analiz | https://fastmcp.me/blog/fastmcp-vs-fastapi-mcp-vs-python-sdk-2026 |
| 4 | PhotoPrism Developer Guide — *Model Context Protocol (MCP) Server & Scopes* | Resmi Doküman | https://docs.photoprism.app/developer-guide/api/mcp |
| 5 | FixMyTakeout — *The `.supplemental-metadata.json` Suffix and the 51-Character Cut* | Teknik Analiz | https://fixmytakeout.com/takeout/supplemental-metadata |
| 6 | MetaData Recover — *`.supplemental-metadata.json` & ExifTool Commands for Google Takeout* | Teknik Rehber | https://www.metadatarecover.com/guides/supplemental-metadata-json-google-takeout |
| 7 | `simulot/immich-go` — *Google Photos Takeout Importer & Issue #1453 (Incremental Catalog)* | Açık Kaynak Repo | https://github.com/simulot/immich-go |
| 8 | `simulot/immich-go` Issue #1453 — *Incremental Google Photos Takeout Import with Durable Reconciliation* | Tasarım Analizi | https://github.com/simulot/immich-go/issues/1453 |
| 9 | `TheLastGimbus/GooglePhotosTakeoutHelper` Issue #353 — *Supplemental Metadata Suffix & `(N)` Duplicates* | Hata Takibi | https://github.com/TheLastGimbus/GooglePhotosTakeoutHelper/issues/353 |
| 10 | `immich-app/immich` Issue #30319 — *Takeout Asymmetric Duplicate Index on Media vs. Sidecar* | Hata Takibi | https://github.com/immich-app/immich/issues/30319 |
| 11 | `muhib-karim/google-takeout-metadata-fixer` — *Python Sidecar Matcher (12 Locales, Truncation, Live Photos)* | Açık Kaynak Repo | https://github.com/muhib-karim/google-takeout-metadata-fixer |
| 12 | `Xentraxx/GooglePhotosTakeoutHelper_Neo` — *Modernized GPTH Fork & Album Manifest Modes* | Açık Kaynak Repo | https://github.com/Xentraxx/GooglePhotosTakeoutHelper_Neo |
| 13 | Immich API Documentation — *Assets, Albums (`addAssetsToAlbum`), Smart Search (`searchSmart`)* | Resmi API Dokümanı | https://api.immich.app/endpoints/albums/addAssetsToAlbum |
| 14 | Immich API Documentation — *Smart Asset Search (`POST /api/search/smart`)* | Resmi API Dokümanı | https://api.immich.app/endpoints/search/searchSmart |
| 15 | ImmichDrive API Notes — *Immich v3 Album Assets Breaking Change & API Key Permissions* | Teknik Referans | https://github.com/RyanEwen/ImmichDrive/blob/main/.codex/docs/immich-api.md |
| 16 | PhotoPrism Developer Guide — *Web Service REST API, Client Authentication & Search Endpoints* | Resmi Doküman | https://docs.photoprism.app/developer-guide/api/auth |
| 17 | PhotoPrism Developer Guide — *Search API Endpoints (`/api/v1/photos`, Stacks & UIDs)* | Resmi Doküman | https://docs.photoprism.app/developer-guide/api/search |
| 18 | PhotoPrism FAQ — *Metadata Sidecar Formats (JSON, XMP) & WebDAV Auto-Index* | Resmi Doküman | https://docs.photoprism.app/user-guide/faq |
| 19 | Google for Developers — *Updates to the Google Photos APIs (March 31, 2025 Scope Removal)* | Resmi Doküman | https://developers.google.com/photos/support/updates |
| 20 | Google for Developers — *Google Photos Picker API: Create and Manage Sessions* | Resmi Doküman | https://developers.google.com/photos/picker/guides/sessions |
| 21 | Google for Developers — *Google Photos Picker API: REST Resource `v1.sessions` (`maxItemCount`)* | Resmi API Dokümanı | https://developers.google.com/photos/picker/reference/rest/v1/sessions |
| 22 | Google for Developers — *Google Photos Picker API: List and Retrieve Media Items (`baseUrl` 60-min TTL)* | Resmi Doküman | https://developers.google.com/photos/picker/guides/media-items |
| 23 | Google Issue Tracker #370538326 — *`photoslibrary.readonly` Deprecation (`Won't Fix` Confirmation)* | Resmi Hata Takibi | https://issuetracker.google.com/issues/370538326 |
| 24 | `msavas2544/google-photos-picker` — *Python Client for Google Photos Picker API* | Açık Kaynak Repo | https://github.com/msavas2544/google-photos-picker |
