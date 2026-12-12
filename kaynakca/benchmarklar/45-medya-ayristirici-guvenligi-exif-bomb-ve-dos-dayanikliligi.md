# 45 — Medya Ayrıştırıcı Güvenliği, EXIF/Piksel Bombaları ve DoS Dayanıklılığı

> **Kapsam:** Güvenilmeyen kaynaklardan (paylaşılan albümler, Google Takeout arşivleri, harici medya/coğrafi veri paketleri) gelen görsel, arşiv ve metin üstverilerinin ayrıştırılması, yerel önizleme arayüzünde güvenli şekilde sunulması ve bellek/disk/XSS/path-traversal saldırılarına karşı savunma katmanları.

---

## 1. Literatür & Teknik Bulgular

### 1.1 Decompression Bombs (`MAX_IMAGE_PIXELS`), Bozuk Görsel Başlıkları ve Parser CVE'leri

Görsel ayrıştırıcılar (parser), sıkıştırılmış küçük bir bayt akışını (ör. birkaç kilobaytlık PNG veya JPEG) bellekte ham piksel matrisine (RGB/RGBA) açtığından **asimetrik bellek tüketimi** saldırılarına (Decompression Bomb / Pixel Bomb) açıktır.

* **Pillow `MAX_IMAGE_PIXELS` Mekanizması:**
  * Pillow (`PIL.Image`), varsayılan olarak `Image.MAX_IMAGE_PIXELS = 89_478_485` (~89,5 megapiksel; 24-bit RGB'de ~256 MB ham piksel belleği, yaklaşık 9.460 × 9.460 px) sınırını uygular.
  * Görsel başlığındaki boyutlar `MAX_IMAGE_PIXELS` değerini aştığında `Image.DecompressionBombWarning` üretilir.
  * Piksel sayısı `2 * MAX_IMAGE_PIXELS` (~178,9 megapiksel) eşiğini aştığında Pillow `Image.DecompressionBombError` fırlatarak dekodlama işlemini reddeder.
  * **Kritik Hata:** Büyük panoramalar için `Image.MAX_IMAGE_PIXELS = None` yapmak tüm süreçte DoS korumasını devre dışı bırakır; bunun yerine güvenilmeyen girdilerde `warnings.simplefilter("error", Image.DecompressionBombWarning)` ile uyarıyı da sert hataya çevirmek veya makul bir üst sınır (ör. `50_000_000`–`100_000_000` px) korumak gerekir.
* **Başlık ve Alt Seviye C Kütüphanesi (Parser) CVE'leri:**
  `MAX_IMAGE_PIXELS` yalnızca deklare edilen genişlik × yükseklik çarpımını denetler; oysa başlık/EXIF/renk profili veya bozuk tarama satırlarını (scanline) işleyen C katmanındaki hatalar piksel sınırından *önce* tetiklenebilir:
  * **Pillow (`CVE-2023-44271`):** Pillow < 10.0.0 sürümlerinde `ImageFont` / `ImageDraw.textlength` üzerinden aşırı uzun metin girdileriyle kontrolsüz bellek tahsisi ve OOM tabanlı DoS.
  * **Pillow (`CVE-2023-50447`):** Pillow <= 10.1.0 sürümlerinde `PIL.ImageMath.eval()` `environment` parametresi üzerinden keyfi kod çalıştırma (RCE; 10.2.0'da giderildi).
  * **Pillow (`CVE-2024-28219`):** Pillow < 10.3.0 sürümlerinde `_imagingcms.c` (`cms_transform_new`) içinde sınır kontrolsüz `strcpy` kullanımı nedeniyle yığın (buffer) taşması (10.3.0'da giderildi).
  * **`libjpeg-turbo` (`CVE-2020-13790`, `CVE-2023-2804`):** `CVE-2020-13790` (`rdppm.c` `get_rgb_row()` içinde heap-based buffer over-read) ve `CVE-2023-2804` (`jdmrgext.c` `h2v2_merged_upsample_internal()` içinde 12-bit/özel JPEG örneklerinde heap-based buffer overflow / OOB write) bozuk görsel dosyalarıyla bellek bozulmasına ve süreç çökmesine (`SIGSEGV` / DoS) yol açar.
  * **`libheif` (`CVE-2023-49462` ve kutu/EXIF ayrıştırıcı hataları):** HEIF/AVIF kapsayıcıları MP4 benzeri karmaşık kutu (`box`) hiyerarşisi içerir. `CVE-2023-49462` (`exif.cc` içinde bozuk EXIF meta verisi işlenirken segmentation violation) ve `stsz` gibi örnek boyutu kutularında sınır kontrolü eksiklikleri OOM veya çökme (DoS) doğurur.

---

### 1.2 Arşiv Gezintisi (Zip-Slip / Tar-Slip), Symlink Saldırıları ve Yol/Dosya Adı Sanitizasyonu

Google Takeout dışa aktarımları veya toplu içe aktarma (batch import) arşivleri açılırken yalnızca dosya uzantısına değil, arşiv üyesinin tam yoluna ve meta verilerine güvenmek kritik zafiyetlere yol açar:

* **Zip-Slip ve Tar-Slip (`CVE-2007-4559` & PEP 706):**
  * Arşiv üyeleri `../../hedef_disi_dosya` veya mutlak yollar (`/etc/...`, `C:\...`) içerebilir.
  * `tarfile.extractall()` tarihsel olarak yol doğrulaması yapmadığı için (`CVE-2007-4559`) Python 3.12+ (ve geri taşınan güvenlik yamaları) ile **PEP 706** (`filter="data"`) getirilmiştir. `filter="data"` mutlak yolları, `..` kaçışlarını, tehlikeli symlink'leri ve özel aygıt dosyalarını engeller.
  * `zipfile` modülünde `extract()` / `extractall()` temel `/` ve `..` temizliği yapsa da özel açma döngülerinde (`zf.open()` ile manuel yazım) veya çapraz platform senaryolarında açık doğrulama zorunludur.
* **`os.path.commonpath` vs `os.path.commonprefix` Tuzağı:**
  * `os.path.commonprefix(["/app/static", "/app/static_evil/x"])` karakter bazlı çalıştığından `/app/static` döndürür ve yol gezintisi denetimini **atar** (bypass).
  * Doğru yaklaşım yol bileşeni bazlı çalışan `os.path.commonpath([base_abs, target_abs]) == base_abs` veya Python 3.9+ için `Path.resolve().is_relative_to(base_dir.resolve())` kontrolüdür (Windows'ta farklı sürücü harfleri `ValueError` fırlatabileceğinden `try/except ValueError` ile yakalanmalıdır).
* **Symlink Saldırıları (`external_attr`):**
  * Unix ortamında oluşturulan ZIP arşivleri `ZipInfo.external_attr` alanının üst 16 bitinde POSIX dosya kipini taşır. `(info.external_attr >> 16) & 0xF000 == 0xA000` (`stat.S_IFLNK`) koşulu üyenin bir sembolik bağlantı olduğunu gösterir.
  * Güvenilmeyen arşivlerde sembolik bağlantılar hedef dizin dışına işaret edip sonraki dosyaların hedef dışına yazılmasına neden olabileceği için reddedilmelidir.
* **Kontrol Karakterleri ve Windows Ayrılmış Aygıt Adları:**
  * Windows işletim sisteminde `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9` ve `LPT1`–`LPT9` adları (uzantılı olsalar bile, ör. `NUL.txt`, `con.jpg`) MS-DOS miraslı aygıt sürücülerine yönlendirilir; bu adlara yazma girişimi sürecin kilitlenmesine veya beklenmeyen G/Ç hatalarına yol açabilir.
  * Ek olarak `< > : " / \ | ? *`, ASCII kontrol karakterleri (`0x00`–`0x1F`), baş/sondaki nokta ve boşluklar ile `..` bileşenleri platform bağımsız şekilde temizlenmeli veya reddedilmelidir.

---

### 1.3 Polyglot Dosyalar, SVG/HTML XSS ve Yerel Web Arayüzlerinde JSON Script-Breakout Sertleştirmesi

Yerel web sunucuları (loopback HTTP arayüzleri) ve tek dosyalık HTML raporları güvenilmeyen fotoğraf adlarını (`file_name`), albüm başlıklarını (`album_title`), konum adlarını (`location_name`) veya açıklamaları DOM içine işlediğinde üç temel risk doğar:

* **JSON Script-Breakout (OWASP XSS Prevention):**
  * Inline `<script>` bloğu içine JSON gömülürken string içinde geçen `</script>` dizisi HTML ayrıştırıcısının JS bağlamını erken kapatmasına ve keyfi `<script>` enjeksiyonuna (XSS) yol açar.
  * OWASP önerisi, `<`, `>`, `&` karakterlerinin Unicode kaçışlarıyla (`\u003c`, `\u003e`, `\u0026`) kodlanması, ayrıca JS satır sonlandırıcıları olan `U+2028` ve `U+2029` karakterlerinin kaçışlanmasıdır; alternatif olarak verinin çalıştırılmayan `<script type="application/json">` bloğunda taşınıp `JSON.parse()` ile okunmasıdır.
* **Polyglot Dosyalar ve SVG XSS:**
  * Bir dosya aynı anda geçerli bir JPEG/GIF/PNG başlığına ve gömülü HTML/JS yüküne sahip olabilir (polyglot). Ayrıca `.svg` dosyaları XML tabanlı olduğundan doğrudan `<script>` veya `onload=` olay işleyicisi barındırabilir.
  * Sunucu tarafında uzantı bazlı `mimetypes.guess_type()` kullanımı, dizinde `.svg` veya `.html` varsa `image/svg+xml` ya da `text/html` olarak sunulup aynı origin (`127.0.0.1`) üzerinde depolanmış XSS (Stored XSS) tetikleyebilir.
* **HTTP Güvenlik Başlıkları (`CSP` ve `X-Content-Type-Options: nosniff`):**
  * `X-Content-Type-Options: nosniff`, tarayıcının MIME-sniffing yaparak bir görseli veya metni HTML/JS olarak yorumlamasını engeller.
  * Sıkı bir `Content-Security-Policy` (ör. `default-src 'self'; script-src 'self' ...; object-src 'none'; base-uri 'none'`) inline enjeksiyonları ve yetkisiz betik yürütmeyi ikinci savunma hattı olarak durdurur.
* **Güvenli DOM Yerleştirme:**
  * Güvenilmeyen fotoğraf `file_name`, `visual_summary`, `reason` veya `target_album_title` değerleri asla `innerHTML` / `insertAdjacentHTML` ile değil, her zaman `textContent` ile DOM'a yazılmalıdır. Harici URL bağlantılarında (`href`) ise `https:` / `http:` şeması beyaz listelenerek `javascript:` protokolü engellenmelidir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Projemizdeki ilgili modüller incelendiğinde mevcut durum ve açık noktalar şunlardır:

| Bileşen / Dosya | Mevcut Uygulama | Güvenlik Durumu & Tespit Edilen Boşluklar |
| :--- | :--- | :--- |
| `src/contact_sheet.py` | `compute_dhash_hex`, `compute_laplacian_sharpness`, `compute_blockwise_sharpness`, `compute_ui_flatness_ratio` içinde doğrudan `Image.open(image_path)` çağrılıyor. | Pillow varsayılan `MAX_IMAGE_PIXELS` korunuyor; ancak `DecompressionBombWarning` uyarı olarak kalıyor (hata olarak yükseltilmemiş) ve `DecompressionBombError` / bozuk dosya istisnaları için merkezi güvenli açma sarmalayıcısı (safe image opener) yok. |
| `src/geo_intelligence.py` | `_download_geonames_cities15000` içinde `zipfile.ZipFile(io.BytesIO(zip_bytes))` ile `.txt` dosyası bellekten okunuyor; diske `extractall` yapılmıyor. | Şu an diske açılmadığı için Zip-Slip riski düşük; ancak gelecekte Takeout ZIP/TAR içe aktarıcısı eklenirse `is_relative_to` + `external_attr` symlink kontrolü + Windows ayrılmış ad filtresi şarttır. |
| `src/metadata_utils.py` | `parse_date_from_filename` içinde `Path(file_name.strip()).name` ile taban ad alınıp yalnızca regex ile tarih ayrıştırılıyor; dosya sistemine yazım yok. | Güvenli okuma yapıyor; ancak ileride dosya taşıma/yeniden adlandırma eklenirse `CON`/`NUL` ve kontrol karakteri sanitizasyonu gerekir. |
| `src/preview_report.py` | `_safe_json_for_script` fonksiyonu `</` -> `<\/`, `<!--` -> `<\!--`, `\u2028`, `\u2029` dönüşümü yapıyor. `do_GET` statik varlıkları `candidate.is_relative_to(asset_root)` ile doğruluyor. | **1)** `_safe_json_for_script` ham `<` yerine yalnızca `</` ve `<!--` hedefliyor; `<` ve `>` için `\u003c` / `\u003e` kullanımı daha kapsamlıdır. **2)** `do_GET` yanıtlarında `X-Content-Type-Options: nosniff` ve `Content-Security-Policy` başlıkları eksik. **3)** `mimetypes.guess_type()` statik dizindeki `.svg` veya `.html` dosyalarını aktif MIME tipiyle sunabilir. |
| `src/templates/preview.js` | Kullanıcı/fotoğraf metinleri (`file_name`, `visual_summary` vb.) `textContent` ile yazılıyor; `innerHTML` yalnızca sabit `ICON_SUN` / `ICON_MOON` ikonları için kullanılıyor. | DOM yerleştirme tarafı `textContent` kullanımı sayesinde güçlü. Ancak `ITEMS[i].url` gibi alanların `href` içine atanmasında `https://` şema doğrulaması eklenmelidir. |

---

## 3. P0 / P1 / P2 Sertleştirme Önerileri

### P0 — Acil / Yüksek Etkili Önlemler
1. **`src/preview_report.py` HTTP Yanıt Başlıklarını Sertleştirme:**
   * Tüm `do_GET` ve `_send_json` yanıtlarına `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` ve `Referrer-Policy: no-referrer` başlıkları eklenmelidir.
   * `index.html` için uygun bir `Content-Security-Policy` (ör. `default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'sha256-...'`) tanımlanmalı; statik varlık sunumunda `.svg` veya `.html` dosyalarının çalıştırılabilir MIME tipiyle doğrudan sunulması engellenmeli (yalnızca izin verilen raster görsel uzantıları `.jpg`, `.jpeg`, `.png`, `.webp` sunulmalı).
2. **`_safe_json_for_script` Güçlendirmesi:**
   * `src/preview_report.py` içindeki `_safe_json_for_script` fonksiyonunda `<`, `>`, `&` karakterleri sırasıyla `\u003c`, `\u003e`, `\u0026` ile değiştirilmeli veya veri `<script type="application/json">` bloğundan `JSON.parse()` ile okunmalıdır.

### P1 — Orta Vadeli Sağlamlaştırma
3. **Merkezi Güvenli Görsel Açıcı (`safe_open_image`):**
   * `src/contact_sheet.py` ve görsel okuyan diğer modüller için Pillow `MAX_IMAGE_PIXELS` sınırını açıkça koruyan, `DecompressionBombWarning` uyarısını hata olarak yakalayan ve `Image.open()` sonrası `img.verify()` veya boyut/format beyaz listesi (`JPEG`, `PNG`, `WEBP`, `HEIF`) uygulayan ortak bir yardımcı fonksiyon oluşturulmalıdır.
   * Bağımlılık taramasında `Pillow >= 10.3.0` (tercihen `11.x`), güncel `libjpeg-turbo` ve `libheif` sürümleri zorunlu tutulmalıdır.
4. **Arşiv ve Dosya Adı Sanitizasyon Yardımcıları (Takeout / Batch İçe Aktarım Hazırlığı):**
   * Gelecekteki herhangi bir `.zip` / `.tar` içe aktarıcısında:
     * `tarfile` için `filter="data"` (PEP 706) zorunlu kılınmalıdır.
     * `zipfile` için `Path.resolve().is_relative_to(dest.resolve())`, `(external_attr >> 16) & 0xF000 == 0xA000` symlink reddi, kontrol karakteri temizliği ve Windows ayrılmış ad (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`) engeli uygulanmalıdır.

### P2 — Savunma Derinliği ve İyileştirmeler
5. **URL Şema Doğrulaması ve Alt Süreç İzolasyonu:**
   * `src/templates/preview.js` içinde harici bağlantılara (`lb-link` vb.) yalnızca `https://` veya `http://` ile başlayan URL'lerin yazılmasına izin verilmelidir.
   * Büyük ölçekli güvenilmeyen albüm taramalarında C-kütüphanesi çökmelerinin (`SIGSEGV`) ana süreci düşürmemesi için ağır görsel dekodlama işlerinin izole worker süreçlerinde (bellek ve zaman aşımı sınırlarıyla) çalıştırılması değerlendirilmelidir.

---

## 4. Kaynaklar ve Referanslar

| Başlık | Kurum / Kaynak | Kapsam | URL |
| :--- | :--- | :--- | :--- |
| Pillow Image Module (`MAX_IMAGE_PIXELS`, `DecompressionBombError`) | Pillow Documentation | Decompression bomb eşiği ve uyarı/hata davranışı | https://pillow.readthedocs.io/en/stable/reference/Image.html |
| CVE-2023-44271 (Pillow `ImageFont` DoS) | NIST NVD | Kontrolsüz bellek tüketimi / OOM DoS | https://nvd.nist.gov/vuln/detail/CVE-2023-44271 |
| CVE-2023-50447 (Pillow `ImageMath.eval` RCE) | NIST NVD | Ortam parametresi üzerinden kod çalıştırma | https://nvd.nist.gov/vuln/detail/CVE-2023-50447 |
| CVE-2024-28219 (Pillow `_imagingcms.c` Buffer Overflow) | NIST NVD | Renk yönetimi modunda yığın taşması | https://nvd.nist.gov/vuln/detail/CVE-2024-28219 |
| CVE-2020-13790 (`libjpeg-turbo` Heap Buffer Over-read) | NIST NVD | Bozuk PPM girdisinde bellek aşımı | https://nvd.nist.gov/vuln/detail/CVE-2020-13790 |
| CVE-2023-2804 (`libjpeg-turbo` Heap Buffer Overflow) | NIST NVD | 12-bit/kayıpsız JPEG upsample taşması | https://nvd.nist.gov/vuln/detail/CVE-2023-2804 |
| CVE-2023-49462 (`libheif` `exif.cc` Crash / DoS) | NIST NVD | Bozuk EXIF bloğunda segmentation violation | https://nvd.nist.gov/vuln/detail/CVE-2023-49462 |
| PEP 706 — Filter for `tarfile.extractall` | Python Enhancement Proposals | `filter="data"` ile Tar-Slip / symlink koruması | https://peps.python.org/pep-0706/ |
| Python `zipfile` Documentation | Python Docs | ZIP arşiv okuma/açma ve `ZipInfo` alanları | https://docs.python.org/3/library/zipfile.html |
| Python `pathlib.PurePath.is_relative_to` | Python Docs | Güvenli alt yol doğrulama yöntemi | https://docs.python.org/3/library/pathlib.html#pathlib.PurePath.is_relative_to |
| Zip Slip Vulnerability Research | Snyk | Arşiv içi yol gezintisi saldırısı ve savunması | https://snyk.io/research/zip-slip-vulnerability |
| Cross Site Scripting Prevention Cheat Sheet | OWASP | JSON-in-script kaçışlama ve bağlam bazlı kodlama | https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html |
| Content Security Policy Cheat Sheet | OWASP | Inline script engelleme ve CSP kuralları | https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html |
| File Upload Cheat Sheet | OWASP | SVG XSS, polyglot dosyalar ve içerik doğrulama | https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html |
| `X-Content-Type-Options` HTTP Header | MDN Web Docs | MIME-sniffing koruması (`nosniff`) | https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Content-Type-Options |
