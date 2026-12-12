# Domain 56: Aşamalı Çözümleme (Progressive Decoding), BlurHash / ThumbHash ve Algılanan Hız (Perceived Performance)

> **Kapsam:** 1.000+ adet 512px yerel küçük resim (thumbnail) barındıran Web UI galeri önizlemesinde (`src/preview_report.py`, `src/templates/preview.js`, `src/templates/preview.css`) sıfır disk G/Ç (zero-I/O) anlık yer tutucu iskeletleri, ana iş parçacığı takılmasını (main-thread jank) önleyen tarayıcı çözümleme/önceliklendirme zamanlaması ve `IntersectionObserver` tabanlı ileri kaydırmalı ön-getirme (scroll-ahead prefetching) boru hattı.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Kompakt Görsel Yer Tutucular: ThumbHash vs. BlurHash

Görsel yoğunluklu galerilerde tam küçük resim dosyası diskten veya yerel HTTP sunucusundan (`127.0.0.1`) yüklenip çözümlenene kadar geçen sürede düzen kaymasını (Cumulative Layout Shift — CLS) ve boş gri kutu hissini ortadan kaldırmak için ultra kompakt yer tutucu (placeholder) kodlamaları kullanılır.

| Özellik | BlurHash (`woltapp/blurhash`) | ThumbHash (`evanw/thumbhash`) | Değerlendirme |
| :--- | :--- | :--- | :--- |
| **Bayt Boyutu** | ~20–30+ bayt (yapılandırılabilir `x_components` × `y_components`, tipik 4×3) | **~21–28 bayt** (opak görüntüler ~21 B, alfa kanallı ~25–28 B; Base64 ile ~28–37 karakter) | **Eşit / ThumbHash** (aynı ayak izinde daha fazla parlaklık detayı) |
| **Renk Uzayı ve Frekans** | RGB tabanlı Ayrık Kosinüs Dönüşümü (DCT) | **LPQ** renk uzayı ($L$: parlaklık, $P$: sarı-mavi, $Q$: kırmızı-yeşil) + optimize edilmiş IDCT alt kümesi | **ThumbHash** ($L$ için boyuta göre 5–7 terim, $P/Q$ için 3 terim; insan gözünün parlaklık hassasiyetine uyumlu) |
| **Alfa (Saydamlık) Kanalı** | Yok (saydam PNG/WebP'leri düz arka plan rengine ezer) | **Yerleşik (Native)** — `has_alpha` biti aktifse ek alfa AC katsayıları ve ölçek bloğu ekler | **ThumbHash** |
| **En-Boy Oranı (Aspect Ratio)** | Kodlamaz (ön yüzde `width`/`height` ayrıca saklanmalıdır) | **Hash içine kodlar** (`is_landscape` biti + frekans sınırlarıyla yaklaşık oran türetilir) | **ThumbHash** (ek metaveri bağımlılığını azaltır) |
| **JS Çözümleme (Decode)** | Hızlı (DCT), ancak ek boyut bilgisi gerekir | Alt-milisaniye (< 1 ms); `thumbHashToDataURL(hash)` doğrudan `data:image/png;base64,...` üretir, `thumbHashToRGBA(hash)` ham `{ w, h, rgba }` döndürür | **ThumbHash** |
| **Python Kodlama (Encode)** | Saf Python `blurhash` yavaş; 100×100 ön-küçültme gerektirir | `thumbhash-rs` (PyO3/Rust): **~1,12 ms** medyan (100×100 RGBA); saf Python `thumbhash`: **~29,0–29,7 ms** (**~26× hız farkı**) | **ThumbHash (`thumbhash-rs`)** |

#### ThumbHash İkili (Binary) Başlık Yapısı ve Sıfır-I/O SQLite Mimarisi
Evan Wallace'ın spesifikasyonuna göre ThumbHash ilk baytlardan itibaren ortalama rengi (DC bileşenleri) ön-yüklemeli (front-loaded) olarak saklar:
- **Bayt 0–2:** `l_dc` (6 bit), `p_dc` (6 bit), `q_dc` (6 bit), `l_scale` (5 bit), `has_alpha` (1 bit).
- **Bayt 3–4:** `l_count` (3 bit), `p_scale` (6 bit), `q_scale` (6 bit), `is_landscape` (1 bit).
- **Bayt 5+:** En-boy oranı ayrıntıları, $L$/$P$/$Q$ AC katsayıları ve varsa alfa AC katsayıları.

SQLite `photos` tablosunda 10.000 fotoğraf için 25 baytlık `BLOB` (veya Base64 `TEXT`, ~34–36 bayt) saklamak yalnızca **~250–360 KB** ek yer kaplar. Böylece Web UI açılışında JSON yükü (`items_payload`) içinde tek sorguda gelen `thumbhash` değerleri, yerel diskten tek bir JPEG/WebP dosyası bile okunmadan (`zero-I/O`) tüm görünür ve kaydırılan kartlar için anında renkli/bulanık iskeletler oluşturabilir.

---

### 1.2. Tarayıcı Görsel Çözümleme (Decoding) ve Öncelik Zamanlaması

1.000+ adet 512px küçük resmi içeren bir galeride darboğaz çoğu zaman ağ/disk aktarımı değil, **ana iş parçacığındaki (main thread) görüntü çözümleme ve boyama (rasterization/paint)** maliyetidir:
- **Kare Bütçesi (Frame Budget):** 60 FPS akıcılık için **16,67 ms**, 120 FPS ekranlar için **8,33 ms** bütçe vardır. Hızlı kaydırmada aynı anda 12–24 adet 512×512 JPEG/WebP görüntünün senkron çözümlenmesi ana iş parçacığını kilitleyerek (> 50 ms *Long Task*) takılmalara (jank) yol açar.

#### Temel HTML/DOM Özniteliklerinin Etkileşimi

1. **`decoding="async"` vs. `"sync"`:**
   - `decoding="async"` tarayıcıya sıkıştırılmış bit akışını (JPEG/WebP/AVIF) ana iş parçacığı dışında (background thread pool) çözebileceğini bildirir; kaydırma fiziğinin bozulmasını önler.
   - `decoding="sync"` yalnızca ilk ekrandaki kritik (LCP) görselin metinle aynı karede belirmesi istendiğinde kullanılır; binlerce galeri kartında kesinlikle kullanılmamalıdır.
2. **`fetchpriority="high"` / `"low"` / `"auto"`:**
   - Tarayıcının dahili ağ/istek kuyruğunda göreceli öncelik bildirir.
   - İlk görünümdeki (above-the-fold) ilk birkaç kart veya açılan Lightbox tam görseli için `fetchpriority="high"` uygundur.
   - Çok sayıda öğeye `high` vermek önceliklendirmeyi anlamsızlaştırır ("her şey yüksekse hiçbir şey yüksek değildir").
   - `web.dev` rehberine göre `loading="lazy"` ile `fetchpriority="high"` birlikte kullanıldığında `loading="lazy"` baskın gelir (görünüm alanına yaklaşana kadar istek ertelenir). Standart lazy görsellerde `fetchpriority="low"` yalnızca kritik üst alan (hero/UI) bant genişliğini korumak için tercih edilmelidir.
3. **`loading="lazy"` vs. `"eager"`:**
   - `loading="lazy"` yerel tarayıcı sezgisel mesafesine göre isteği erteler; ancak özel bir `rootMargin` (ör. 1–2 ekran ilerisi) veya hızlı kaydırmada iptal kontrolü sunmaz.
4. **`HTMLImageElement.decode()` (Programatik Ön-Çözümleme):**
   - `img.decode()` bir `Promise` döndürür; görsel indirilip **arka planda bitmap olarak çözümlendiğinde** resolve olur. DOM'a eklemeden veya görünür katmana almadan önce `await img.decode()` çağırmak, boyama anındaki senkron çözümleme sıçramalarını (stutter) ortadan kaldırır.
   - *Kritik Uyarı:* `loading="lazy"` atanmış bir `<img>` üzerinde görünüm alanına girmeden `.decode()` çağrılması bazı tarayıcılarda ağ yüklemesi başlamadığı için hata fırlatabilir; bu nedenle programatik boru hattında `IntersectionObserver` + `.decode()` birlikte yönetilmelidir.
5. **CSS `content-visibility: auto` ve `contain-intrinsic-size`:**
   - `loading="lazy"` ağ isteklerini ertelerken, `content-visibility: auto` görünüm dışındaki DOM alt ağaçlarının **düzen (layout), stil ve boyama (paint)** maliyetini tamamen atlar. CLS'yi önlemek için mutlaka `contain-intrinsic-size` ile eşleştirilmelidir.

---

### 1.3. `IntersectionObserver` İleri Kaydırmalı Ön-Getirme ve Aşamalı Boru Hattı

Tarayıcının yerleşik `loading="lazy"` davranışı üzerinde ince ayar yapmak ve 1.000+ kartlık galeride hızlı kaydırma (fling scroll) sırasında gereksiz disk/sunucu okumasını engellemek için üç katmanlı bir boru hattı önerilir:

1. **1–2 Ekran İleriden Ön-Çözümleme (`rootMargin`):**
   - `IntersectionObserver` `rootMargin: "100% 0px"` (veya `"900px 0px"`) ile yapılandırıldığında, kullanıcı henüz o satıra ulaşmadan 1–2 viewport öncesinden görselin yüklenmesi ve `img.decode()` ile arka planda bitmap'e çözülmesi tetiklenir.
   - Kullanıcı satıra ulaştığında görsel hem indirilmiş hem de GPU/bellek için çözümlenmiş olduğundan **anlık (0 ms algılanan gecikme)** geçiş sağlanır.
2. **Hızlı Kaydırmada Bayat Yüklemelerin İptali (Stale Load Cancellation):**
   - Standart `<img src="...">` ataması yapıldığında kullanıcı 5.000 px aşağı hızlıca kaydırsa bile ara satırlardaki HTTP istekleri kuyrukta kalır.
   - `fetch(src, { signal: controller.signal })` + `AbortController` deseni kullanıldığında, kart gözlem alanından (`!entry.isIntersecting`) erken çıkarsa `controller.abort()` çağrılarak bekleyen ağ isteği anında kesilir.
   - *Yerel dosya (`file://`) modu notu:* Çevrimdışı tek dosya HTML modunda `fetch()` CORS kısıtlamasına takılabileceği için, bu modda `<img loading="lazy" decoding="async">` + ThumbHash arka planı geri dönüş (fallback) yolu korunmalıdır; canlı sunucu (`127.0.0.1`) modunda ise `fetch()` + `AbortController` + `createImageBitmap()`/`img.decode()` tam kontrol sağlar.
3. **Aşamalı Geçiş (Progressive Pipeline):**
   - **Aşama 0 (0 ms):** ThumbHash (`thumbHashToDataURL`) kartın `.photo-frame` arka planı olarak çizilir.
   - **Aşama 1 (Görünüm ± 1,5 viewport):** 512px küçük resim `fetchpriority` ve `decoding="async"` / `img.decode()` ile hazırlanır; hazır olduğunda `opacity: 0 -> 1` (120–150 ms) geçişle yer tutucunun üzerine oturur.
   - **Aşama 2 (Tıklama):** Lightbox açıldığında tam çözünürlüklü önizleme `fetchpriority="high"` ile yüklenir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Kod tabanımızdaki ilgili dosya ve semboller incelendiğinde mevcut durum ve eksikler net biçimde görülmektedir:

- **`src/db_schema.py` (`photos` tablosu ve `apply_schema_migrations`):**
  - `photos` tablosunda `thumb_path`, `phash`, `res_width`, `res_height` sütunları mevcuttur; ancak **`thumbhash` sütunu yoktur**.
  - `apply_schema_migrations(conn)` fonksiyonu `PRAGMA table_info(photos)` kontrolüyle idempotent `ALTER TABLE photos ADD COLUMN ...` deseni kullanmaktadır; yeni sütun eklemeye doğrudan uygundur.
- **`src/database.py` (`get_photo_preview_metadata`):**
  - 500'lü parçalar hâlinde `p.thumb_path, p.file_name, p.location_name, p.is_video, p.url` sütunlarını çekmektedir. Buraya `p.thumbhash` (ve gerekiyorsa `p.res_width, p.res_height`) kolayca eklenebilir.
- **`src/preview_report.py` (`generate_plan_preview_html`, `create_preview_http_server`):**
  - `generate_plan_preview_html` içinde `items_payload` oluşturulurken yalnızca `img_src` (`_to_preview_img_src`) aktarılmaktadır; `thumbhash` alanı henüz taşınmamaktadır.
  - `serve_plan_preview` yerel `ThreadingHTTPServer` (`127.0.0.1`) üzerinden servis verdiği için canlı modda `fetch()` + `AbortController` + `img.decode()` boru hattı CORS engeli olmadan çalışabilir.
- **`src/templates/preview.js` (`PAGE_SIZE = 48`, `renderAll()`, kart oluşturma döngüsü):**
  - Satır 978–984 arasında `img` öğesi oluşturulurken yalnızca `img.loading = "lazy"; img.src = it.img_src;` atanmaktadır.
  - **`img.decoding = "async"`**, **`img.fetchPriority`** ve **`IntersectionObserver` tabanlı ön-çözümleme / iptal mekanizması yoktur**.
  - `renderAll()` her filtre, seçim veya "Daha fazla göster" tıklamasında `#main-container` içeriğini sıfırdan kurduğu için, önceki `IntersectionObserver` / `AbortController` referanslarının temizlenmemesi veya mevcut çözümlenmiş görsellerin yeniden işlenmesi riski vardır.
- **`src/templates/preview.css` (`.photo-grid`, `.photo-card`, `.photo-frame`):**
  - `.photo-frame` için `aspect-ratio: 1 / 1` tanımlıdır (bu CLS'yi büyük ölçüde engeller); ancak grup bölümlerinde (`.photo-section` veya `.photo-card`) **`content-visibility: auto`** ve **`contain-intrinsic-size`** tanımlı değildir. 1.000+ kart açıkken tüm DOM düğümleri tarayıcı tarafından düzen/boyama hesaplamasına dahil edilir.

---

## 3. Öncelikli Uygulama Yol Haritası (P0 / P1 / P2)

### P0 — Hemen Uygulanabilecek Sıfır Riskli Tarayıcı İyileştirmeleri
1. **`src/templates/preview.js` içinde `decoding="async"` ve İlk Ekran Önceliklendirmesi:**
   - Kart oluşturma döngüsünde tüm küçük resimlere `img.decoding = "async"` ekle.
   - İlk görünür satırdaki (ör. `globalPos < 12`) kartlarda `img.loading = "eager"` ve `img.fetchPriority = "high"`; kalan kartlarda `img.loading = "lazy"` ata.
   - Lightbox ana görseline (`#lb-img`) `decoding = "async"` ve `fetchPriority = "high"` ekle.
2. **`src/templates/preview.css` içinde `content-visibility: auto`:**
   - `.photo-card` veya grup kapsayıcılarına `content-visibility: auto; contain-intrinsic-size: auto 240px;` ekleyerek görünüm dışı kartların layout/paint maliyetini sıfırla.

### P1 — `IntersectionObserver` Ön-Çözümleme ve Hızlı Kaydırma İptali
1. **Tekil (Singleton) Gözlemci ve Temizlik:**
   - `renderAll()` başında varsa eski `IntersectionObserver` bağlantısını kes (`observer.disconnect()`) ve bekleyen tüm `AbortController` örneklerini iptal et.
2. **1,5 Ekran İleri Ön-Getirme (`rootMargin: "120% 0px"`):**
   - Canlı sunucu modunda (`http://127.0.0.1:...`), görünüm alanına 1,2 viewport yaklaşan kartlar için `fetch(src, { signal })` → `URL.createObjectURL(blob)` → `await img.decode()` → DOM'a yerleştirme boru hattını çalıştır; kart görünüm bölgesinden çıkmadan yükleme bitmediyse `controller.abort()` ile iptal et.
   - Çevrimdışı `file://` önizleme modunda ise `img.loading = "lazy"` + `img.decoding = "async"` güvenli geri dönüşünü koru.

### P2 — SQLite `thumbhash` Sütunu ve Sıfır-I/O Galeri İskeletleri
1. **Şema ve Migrasyon (`src/db_schema.py`):**
   - `photos` tablosuna `thumbhash TEXT` (Base64 ~34 karakter) veya `BLOB` (~25 bayt) sütunu ekle ve `apply_schema_migrations` içinde idempotent `ALTER TABLE` ile mevcut veritabanlarını güncelle.
2. **Python Kodlama Boru Hattı (`thumbhash-rs`):**
   - Küçük resim indirme/önbellekleme aşamasında `thumbhash-rs` (`~1,12 ms`/görsel) ile 100×100 RGBA üzerinden ThumbHash üretip `photos.thumbhash` sütununa yaz.
3. **Web UI Anlık İskelet (`src/preview_report.py` & `src/templates/preview.js`):**
   - `get_photo_preview_metadata` ve `items_payload` içine `thumbhash` alanını dahil et.
   - `preview.js` içine gömülecek ~100 satırlık saf JS `thumbHashToDataURL` çözücüsü ile kartın `.photo-frame` arka planını dosya okunmadan anında boya; gerçek küçük resim `decode()` sonrası yumuşak geçişle üstüne yerleşsin.

---

## 4. Kaynaklar ve Referanslar

| Kaynak / Başlık | Tür | URL |
| :--- | :--- | :--- |
| **ThumbHash Resmi Spesifikasyon ve Demo (Evan Wallace)** | Resmi Dokümantasyon | https://evanw.github.io/thumbhash/ |
| **evanw/thumbhash (JS, Rust, Swift, Java Referans Kodları)** | GitHub Deposu | https://github.com/evanw/thumbhash |
| **woltapp/blurhash (BlurHash Algoritma ve Spesifikasyon)** | GitHub Deposu | https://github.com/woltapp/blurhash |
| **thumbhash-rs (PyO3/Rust Python Paketi ve Benchmark)** | PyPI Paketi | https://pypi.org/project/thumbhash-rs/ |
| **Optimize resource loading with the Fetch Priority API** | web.dev Rehberi | https://web.dev/articles/fetch-priority |
| **Browser-level image lazy loading for the web** | web.dev Rehberi | https://web.dev/articles/browser-level-image-lazy-loading |
| **content-visibility: the new CSS property that boosts rendering performance** | web.dev Rehberi | https://web.dev/articles/content-visibility |
| **HTMLImageElement: decode() method** | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/decode |
| **HTMLImageElement: decoding property** | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/decoding |
| **HTMLImageElement: fetchPriority property** | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/API/HTMLImageElement/fetchPriority |
| **IntersectionObserver: rootMargin property** | MDN Web Docs | https://developer.mozilla.org/en-US/docs/Web/API/IntersectionObserver/rootMargin |
