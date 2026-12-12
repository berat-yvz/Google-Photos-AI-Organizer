# 43. Asenkron Boru Hattı Geri Basıncı ve Yüksek Verimli G/Ç (Asyncio Backpressure, High-Throughput Image I/O & Connection Pooling)

Bu doküman, Google Photos AI Organizer projesinin `scan` ve `contact_sheet` aşamalarında binlerce küçük resmin (thumbnail) eşzamanlı indirilmesi, bellekte çözülmesi (decoding), `dHash` / Laplacian keskinlik hesaplanması ve SQLite veritabanına yazılması sırasında ortaya çıkan bellek patlaması, olay döngüsü (event loop) tıkanması ve soket/port tükenmesi sorunlarına karşı **literatür, resmi dokümantasyon ve kıyaslama (benchmark) bulgularını** özetler.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Asyncio Üretici-Tüketici Geri Basıncı (Backpressure) ve Sınırlı Kuyruklar

Yüksek hacimli G/Ç boru hatlarında (ör. 10.000+ fotoğraf taraması), ağ indirme hızı ile CPU/disk işleme hızı arasında doğal bir dengesizlik oluşur. Üretici (indirme katmanı), tüketici (`dHash`, Laplacian, SQLite yazımı) katmanından hızlı çalıştığında **geri basınç (backpressure)** uygulanmazsa bellek tüketimi kontrolsüz biçimde büyür (OOM riski).

- **`asyncio.gather(*coros)` Anti-Paterni:**
  - `asyncio.gather(*(process(item) for item in items))` çağrısı, `items` listesindeki tüm öğeler için **aynı anda** korutin nesneleri ve `Task` sarmalayıcıları oluşturup olay döngüsüne zamanlar.
  - İçeride `asyncio.Semaphore` kullanılsa bile, binlerce bekleyen korutin (closure değişkenleri, `RpcLibraryItem` referansları, istisna çerçeveleri) bellekte tutulur. Bu durum hem RAM kullanımını artırır hem de olay döngüsü zamanlayıcısında (scheduler) gereksiz yük oluşturur.
- **`asyncio.Queue(maxsize=N)` ile Doğal Geri Basınç:**
  - Python resmi `asyncio` dokümantasyonuna göre `maxsize > 0` verildiğinde, kuyruk dolduğunda `await queue.put(item)` çağrısı otomatik olarak **askıya alınır (suspend)**.
  - Tüketici işçilerden (worker) biri `await queue.get()` ile öğe çekip `queue.task_done()` çağrısı yapana kadar üretici bekler. Böylece bellekteki ham JPEG baytları veya bekleyen iş yükü kesin bir üst sınırda (`N`) tutulur.
  - Kuyruk kapatılırken sabit sayıda işçi (worker pool) için `None` sentinel (nöbetçi) değerleri kuyruğa bırakılır ve `await queue.join()` ile tüm öğelerin işlendiği garanti altına alınır.
- **`asyncio.BoundedSemaphore` vs `asyncio.Semaphore`:**
  - `Semaphore`, yalnızca eşzamanlı yürütme sayısını sınırlar; yanlışlıkla fazla `release()` çağrılırsa sayaç başlangıç değerinin üzerine çıkar ve sessizce sınırı bozar.
  - `BoundedSemaphore` ise başlangıç değerinin üzerine çıkıldığında `ValueError` fırlatarak kaynak sızıntısı veya senkronizasyon hatalarını yakalar.
  - **Rol Ayrımı:** `BoundedSemaphore` eşzamanlı açık ağ isteği veya alt kaynak erişimini sınırlar; `asyncio.Queue(maxsize=...)` ise aşamalar arası (indirme → CPU işleme → toplu SQLite yazımı) veri akışını ve bellek tavanını yönetir.
- **SQLite Tek-Yazıcı (Single-Writer) ve Toplu İşlem (Batching) Modeli:**
  - Her thumbnail sonrası ayrı `UPDATE` + `COMMIT` yapmak SQLite WAL (Write-Ahead Logging) modunda bile disk `fsync` / kilit çekişmesi yaratır.
  - Bunun yerine, işlemci işçilerinden çıkan sonuçlar (`media_key, dest, phash, sharpness`) ikinci bir sınırlı kuyruğa (`db_queue`) aktarılıp tek bir asenkron DB yazıcı işçisi tarafından örneğin `50–200` öğelik gruplar (batch) halinde `executemany` + tek transaction ile yazıldığında disk G/Ç yükü dramatik biçimde düşer.

---

### 1.2. Yüksek Verimli Görüntü Çözümleme (Decoding) ve Yeniden Boyutlandırma

Binlerce JPEG küçük resmin çözülmesi, gri tonlamaya (`L`) veya `RGB`'ye çevrilmesi ve kontakt sayfalara (contact sheet) yerleştirilmesi boru hattının ana CPU darboğazını oluşturur.

| Kütüphane / Yaklaşım | Mimari | Bellek Ayak İzi (RSS) | Hız & Ölçekleme | GIL Davranışı |
| :--- | :--- | :--- | :--- | :--- |
| **Standart Pillow (`PIL`)** | Tam görüntüyü sıkıştırılmamış piksel tamponu olarak RAM'e yükler (eager) | Yüksek (piksel alanıyla doğrusal) | Tek iş parçacıklı (per-call) | Ağır C uzantılarında (resize, save, dönüştürme) GIL'i serbest bırakır |
| **Pillow + `Image.draft()`** | JPEG DCT katsayılarından 1/2, 1/4, 1/8 oranında hızlı ön-çözümleme | Orta | JPEG'de hızlı; tam boyut gerekmediğinde ideal | C katmanında GIL serbest |
| **Pillow-SIMD + `libjpeg-turbo`** | x86 AVX2/SSE4 vektörizasyonu + SIMD JPEG codec | Yüksek (Pillow ile aynı bellek modeli) | Standart Pillow'a göre **4x–6x** daha hızlı resize/filtre | C katmanında GIL serbest |
| **`pyvips` (`libvips`)** | Talep güdümlü (demand-driven), yatay iş parçacıklı, karo (tile) tabanlı akış | **Çok Düşük** (sabit düşük RAM; 5x–10x daha az) | Pillow'a göre **3x–5x** daha hızlı; native **shrink-on-load** | C kütüphanesi seviyesinde GIL'i bırakır ve kendi iç thread havuzunu tüm çekirdeklere yayar |

- **Pillow'da `libjpeg-turbo` ve `Image.draft()` Etkisi:**
  - `libjpeg-turbo`, Huffman çözümleme ve IDCT adımlarını SIMD komutlarıyla hızlandırır.
  - Büyük JPEG'lerden küçük boyutlu `dHash` (ör. `9x8`) üretirken tüm görüntüyü tam çözünürlükte açmak gereksizdir. `Image.draft("L", (64, 64))` gibi bir çağrı, JPEG decoder'ın 1/8 ölçekte doğrudan gri tonlamalı DCT bloklarını çözmesini sağlar.
- **`pyvips` (`libvips`) Akış Mimarisi ve Dikkat Edilmesi Gerekenler:**
  - `libvips`, görüntüyü `128x128` gibi küçük karolara bölerek işler ve `vips_thumbnail()` üzerinden **shrink-on-load** (yükleme anında küçültme) uygular.
  - **Eşzamanlılık Tuzağı:** `pyvips` zaten kendi içinde tüm CPU çekirdeklerini kullanan bir thread havuzu çalıştırır. `pyvips` çağrılarını yüksek sayıda `ThreadPoolExecutor` işçisi içine koymak çekirdek çekişmesine (thread oversubscription) yol açar; gerekirse `pyvips.concurrency_set(1)` ile sınırlanmalıdır.
- **`ThreadPoolExecutor` vs `ProcessPoolExecutor` (`asyncio.to_thread`):**
  - **Pillow + NumPy iş yükü:** Pillow'un JPEG decode/resize/convert C rutinleri ve NumPy vektör işlemleri (Laplacian varyansı) ağırlıklı olarak **GIL'i serbest bırakır**. Bu nedenle `dHash` + Laplacian + kontakt sayfa birleştirme işlemleri için **`ThreadPoolExecutor` (veya `asyncio.to_thread`)** çoğu senaryoda `ProcessPoolExecutor`'daki süreç başlatma (Windows'ta `spawn` maliyeti) ve `pickle`/IPC serileştirme yükü olmadan çok çekirdekli hızlanma sağlar.
  - **Ne zaman `ProcessPoolExecutor`?** Saf Python döngüleri (ör. `imagehash` içindeki yoğun Python katmanı veya çok büyük ham dizi serileştirmesi olmayan dosya yolu tabanlı toplu işler) CPU çekirdeğini GIL yüzünden tıkıyorsa, işçi başına yalnızca dosya yolu + parametre geçirilerek sınırlı sayıda süreçle (`max_workers = os.cpu_count()`) `ProcessPoolExecutor` tercih edilir.
  - **En Kritik Kural:** Olay döngüsü (event loop) iş parçacığında **asla** senkron `Image.open(...)` veya `Path.write_bytes(...)` çalıştırılmamalıdır; aksi halde ağ G/Ç ve kalp atışı (heartbeat) zamanlamaları donar.

---

### 1.3. HTTP/2 Bağlantı Havuzlama, Keep-Alive ve Windows/Linux Dosya Tanımlayıcı Sınırları

Eşzamanlı `8–32x` (veya daha yüksek) küçük resim indirme işlemlerinde her istekte yeni TCP/TLS bağlantısı açmak veya tarayıcı IPC köprüsünden geçmek hem gecikmeyi artırır hem de işletim sistemi ağ yığınını tüketir.

- **Windows `WinError 10055` (`WSAENOBUFS`) ve Geçici Port Tükenmesi (Ephemeral Port Exhaustion):**
  - Windows'ta giden TCP bağlantıları için varsayılan dinamik (ephemeral) port aralığı genellikle `49152–65535` (~16.384 port) arasındadır.
  - Bağlantılar Keep-Alive ile yeniden kullanılmadan hızla açılıp kapatıldığında, kapanan soketler Windows TCP/IP yığınında varsayılan olarak `TIME_WAIT` (2MSL, tarihsel olarak 240 saniyeye kadar) durumunda bekletilir.
  - Binlerce kısa ömürlü istek bu port havuzunu tükettiğinde Windows **`WinError 10055` (WSAENOBUFS)** veya **`WinError 10048` (WSAEADDRINUSE)** fırlatır.
  - **Uygulama Düzeyi Çözüm:** Tekil, uzun ömürlü bir `httpx.AsyncClient` veya `aiohttp.ClientSession` örneği paylaşılmalıdır; döngü içinde istemci oluşturmak bağlantı havuzunu tamamen devre dışı bırakır.
  - **OS Düzeyi Tanı & Ayar (Windows):** `netsh int ipv4 show dynamicport tcp` ve `netstat -ano` ile `TIME_WAIT` birikimi izlenebilir; gerektiğinde `netsh int ipv4 set dynamicport tcp start=1025 num=64511` veya `HKLM\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters` altında `MaxUserPort` / `TcpTimedWaitDelay` (ör. 30 sn) ayarları uygulanır.
- **Linux/macOS `EMFILE` (`Errno 24: Too many open files`):**
  - Unix sistemlerde her açık soket ve dosya bir dosya tanımlayıcısı (file descriptor) tüketir. Standart `ulimit -n` çoğu dağıtımda `1024` gibi düşük bir değerdir.
  - Sınırsız eşzamanlılıkta `EMFILE` hatasını önlemek için uygulama tarafında havuz limitleri konulmalı ve gerekirse `ulimit -n 65536` artırılmalıdır.
- **`httpx.AsyncClient` (HTTP/2 Çoklama) vs `aiohttp.TCPConnector`:**
  - **`httpx` (`http2=True`):** `pip install "httpx[http2]"` (`h2` paketi) ile etkinleştirilir. Hedef sunucu (ör. `lh3.googleusercontent.com` Google CDN) HTTP/2 destekliyorsa, **tek bir TCP + TLS bağlantısı** üzerinden onlarca eşzamanlı isteği paralel akışlar (streams) halinde çoklar (multiplexing). Bu sayede `32x` eşzamanlı indirme bile yalnızca **1–2 ephemeral port** tüketir.
  - **`httpx.Limits` Varsayılanları:** `max_connections=100`, `max_keepalive_connections=20`, `keepalive_expiry=5.0`. Küçük resim indirme kuyrukları için `max_keepalive_connections` değerini eşzamanlılık tavanına (ör. `32`) eşitlemek gereksiz TLS el sıkışmalarını önler.
  - **`aiohttp.TCPConnector`:** HTTP/1.1 tabanlıdır. `limit` (varsayılan `100`), `limit_per_host` (varsayılan `0` — sınırsız! Tek bir CDN host'una vururken mutlaka `16–32` gibi bir değere sabitlenmelidir), `ttl_dns_cache=300` ve `enable_cleanup_closed=True` parametreleri kritik öneme sahiptir.
- **Olay Döngüsü Seçimi:**
  - Windows'ta Python 3.8+ varsayılan olarak IOCP tabanlı **`ProactorEventLoop`** kullanır ve yüksek eşzamanlı soket G/Ç için uygundur. Linux/macOS ortamlarında ise **`uvloop`** olay döngüsü ek yükünü belirgin biçimde azaltır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Projemizdeki `src/auth_and_scraper.py` ve `src/contact_sheet.py` dosyaları incelendiğinde aşağıdaki somut darboğazlar tespit edilmiştir:

1. **Sınırsız `asyncio.gather` ve Olay Döngüsü Blokajı (`src/auth_and_scraper.py`):**
   - `818–865` satırlarında `sem = asyncio.Semaphore(config.browser.thumbnail_concurrency)` tanımlanıp hemen ardından `await asyncio.gather(*(_process_thumb(item) for item in queued_items))` çalıştırılmaktadır. Tüm `queued_items` için korutinlerin tek seferde yaratılması, büyük kütüphanelerde gereksiz bellek tutulumuna yol açar.
   - `_process_thumb` içinde `compute_dhash_hex(dest)` (satır `837`) ve `compute_laplacian_sharpness(dest)` (satır `839`) doğrudan **event loop thread'i üzerinde senkron** çalışmaktadır. Ayrıca `db.update_photo_thumb_and_hash(...)` (satır `843`) her fotoğraf için ayrı SQLite yazımı yapmaktadır.
2. **Ağ İndirme Mekanizması (`src/auth_and_scraper.py`):**
   - `_download_via_context_or_page` (satır `246–288`), her küçük resim için Playwright `context.request.get(url, timeout=30_000)` kullanmakta, başarısız olursa `page.evaluate(fetch(...))` ile tarayıcı içinde `ArrayBuffer` → Base64 dönüşümü yapıp Python tarafında `base64.b64decode` ve senkron `dest_path.write_bytes(...)` çağırmaktadır.
   - Playwright APIRequestContext ve in-page Base64 IPC köprüsü, doğrudan HTTP/2 bağlantı havuzuna (`httpx.AsyncClient(http2=True)`) kıyasla yüksek serileştirme ve bellek kopyalama maliyeti taşır.
3. **Tekrarlı Disk Okuma ve JPEG Çözümleme (`src/contact_sheet.py`):**
   - `compute_dhash_hex` (satır `27–32`) ve `compute_laplacian_sharpness` (satır `35–53`) aynı `dest` dosyasını diskten **iki kez** ayrı ayrı `Image.open(image_path)` ile açıp JPEG decode etmektedir (`RGB` ve `L`).
   - `build_contact_sheet` (satır `250–326`) ve `build_album_sample_sheet` (satır `329–385`) her hücreyi tek iş parçacığında sırayla `Image.open` + `ImageOps.pad` ile işlemektedir.

---

## 3. Önceliklendirilmiş Mimari Öneriler (P0 / P1 / P2)

### P0 — Acil / Yüksek Etki (Darboğazı Doğrudan Çözenler)
1. **CPU ve Disk İşlemlerini Olay Döngüsünden Çıkarma:**
   - `compute_dhash_hex`, `compute_laplacian_sharpness` ve `dest_path.write_bytes` çağrılarını `asyncio.to_thread(...)` veya paylaşılan bir `ThreadPoolExecutor` içine taşıyın.
   - Tek bir `Image.open()` (veya bellek içi `io.BytesIO(body)`) üzerinden hem `dHash` hem Laplacian keskinlik skorunu hesaplayan birleşik bir yardımcı fonksiyon (`compute_thumb_metrics_from_bytes`) yazarak **çift disk okuma ve çift JPEG decode** maliyetini ortadan kaldırın.
2. **Sınırlı Üretici-Tüketici Kuyruğu (`asyncio.Queue`) ile Geri Basınç:**
   - `asyncio.gather(*(_process_thumb(item) for item in queued_items))` yerine sabit sayıda indirme işçisi ve `asyncio.Queue(maxsize=thumbnail_concurrency * 2)` kullanın. Böylece `queued_items` uzunluğu 50.000 olsa bile bellekte aynı anda yalnızca sınırlı sayıda iş öğesi tutulur.

### P1 — Orta Vadeli / Ölçeklenebilirlik İyileştirmeleri
3. **HTTP/2 Paylaşımlı İstemci Havuzu (`httpx.AsyncClient(http2=True)`):**
   - Google Photos `lh3.googleusercontent.com` thumbnail URL'leri için Playwright çerezlerini tek seferde `httpx.Cookies` içerisine aktarıp tek bir `httpx.AsyncClient(http2=True, limits=httpx.Limits(max_connections=32, max_keepalive_connections=32))` havuzu kullanın; `page.evaluate(fetch)` yalnızca 401/403 fallback olarak kalsın.
   - Bu sayede Windows'ta `WinError 10055` (ephemeral port tükenmesi) riski sıfıra yaklaşır ve HTTP/2 akış çoklamasıyla indirme gecikmesi düşer.
4. **Toplu SQLite Yazımı (Batched DB Writer):**
   - İşlenen thumbnail metriklerini (`media_key, thumb_path, phash, sharpness`) bir `db_queue` üzerinden tek yazıcıya aktarıp `50–100` kayıtlık gruplar halinde tek transaction ile commit edin.

### P2 — İleri Düzey Optimizasyonlar
5. **Pillow `Image.draft()` veya `pyvips` Değerlendirmesi:**
   - Yüksek çözünürlüklü ara görsellerde `Image.draft()` veya kurulum bağımlılığı kabul edilebilir ortamlarda `pyvips` (`vips_thumbnail` shrink-on-load) ile bellek tavanını daha da düşürün.
6. **Kontakt Sayfa Oluşturmada Paralel Ön-Çözümleme:**
   - `build_contact_sheet` içinde 9–16 hücrenin JPEG decode + `ImageOps.pad` adımlarını küçük bir `ThreadPoolExecutor` ile paralel hazırlayıp ana tuvale yapıştırın (Pillow C uzantıları GIL'i bıraktığı için ek bellek kopyası olmadan hızlanma sağlar).

---

## 4. Kaynaklar ve Referanslar

| Başlık | Kaynak / Kurum | URL |
| :--- | :--- | :--- |
| Python `asyncio` Queues (`Queue`, `maxsize`, `task_done`) | Python Software Foundation | https://docs.python.org/3/library/asyncio-queue.html |
| Python `asyncio` Synchronization Primitives (`BoundedSemaphore`) | Python Software Foundation | https://docs.python.org/3/library/asyncio-sync.html |
| Python `concurrent.futures` (`ThreadPoolExecutor` & `ProcessPoolExecutor`) | Python Software Foundation | https://docs.python.org/3/library/concurrent.futures.html |
| `libvips` Speed and Memory Use Benchmarks | libvips / GitHub Wiki | https://github.com/libvips/libvips/wiki/Speed-and-memory-use |
| `vips-bench` Benchmark Harness | libvips / GitHub | https://github.com/libvips/vips-bench |
| `Pillow-SIMD` (SSE4/AVX2 & `libjpeg-turbo` Benchmarks) | Uploadcare / GitHub | https://github.com/uploadcare/pillow-simd |
| HTTPX Resource Limits (`httpx.Limits`) | Encode / HTTPX Docs | https://www.python-httpx.org/advanced/clients/#resource-limits |
| HTTPX HTTP/2 Support (`http2=True`) | Encode / HTTPX Docs | https://www.python-httpx.org/advanced/http2/ |
| `aiohttp` Connectors (`TCPConnector`, `limit_per_host`) | aio-libs / aiohttp Docs | https://docs.aiohttp.org/en/stable/client_advanced.html#connectors |
| `aiohttp` Client Reference API | aio-libs / aiohttp Docs | https://docs.aiohttp.org/en/stable/client_reference.html |
| Windows Sockets Error Codes (`WSAENOBUFS` / `10055`) | Microsoft Learn | https://learn.microsoft.com/en-us/windows/win32/winsock/windows-sockets-error-codes-2 |
| TCP/IP Ephemeral Port Exhaustion & `MaxUserPort` / `TcpTimedWaitDelay` | Microsoft Learn | https://learn.microsoft.com/en-us/troubleshoot/windows-client/networking/tcp-ip-port-exhaustion-troubleshooting |
