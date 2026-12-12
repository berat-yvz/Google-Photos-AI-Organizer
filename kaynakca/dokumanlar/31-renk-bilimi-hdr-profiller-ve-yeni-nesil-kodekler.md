# Alan 31: Renk Bilimi, HDR Profiller, Yeni Nesil Kodekler ve Tahribatsız Düşük Işık Önizleme

**Kapsam:** Geniş renk gamutu (Display P3 / Rec. 2020) ve ISO 21496-1 UltraHDR gain-map korunması, yeni nesil görüntü kodekleri (HEIC, AVIF, JPEG XL) ile kamera RAW (`rawpy`/`LibRaw`) kod çözme boru hatlarının hız/bellek/ICC profil normalizasyonu ve yerel triyaj galerisinde tahribatsız düşük ışık/pozlama önizleme teknikleri.

---

## Yönetici Özeti

Modern akıllı telefon ve fotoğraf makinelerinden çıkan görsellerin büyük bölümü artık yalnızca 8-bit sRGB JPEG değildir; Display P3 geniş renk gamutu, ISO 21496-1 / Android UltraHDR kazanç haritaları (gain maps), 10/12-bit HEIC/AVIF/JXL konteynerleri ve kamera RAW dosyaları standart hâline gelmiştir. Mevcut kod tabanımızda Google Fotoğraflar'dan `=w512-h512-no` parametresiyle indirilen küçük resimler (`src/contact_sheet.py`, `src/auth_and_scraper.py`), Pillow üzerinden `img.convert("RGB")` ile doğrudan açılıp `icc_profile` parametresi verilmeden JPEG'e kaydedilmektedir. Bu durum:

1. **Geniş Gamut Solgunlaşması:** Display P3 veya Adobe RGB ICC profili dosya başlığından düştüğünde tarayıcı ve yapay zeka modelleri pikselleri sRGB olarak yorumlar; piksel baytları değişmese de ortalama doygunluk %16,6–%20,1 oranında düşer ve en doygun piksellerde renk hatası $\Delta E_{76} = 5,4\text{–}7,2$ seviyesine çıkar.
2. **UltraHDR Gain-Map Kaybı:** Klasik `Load -> Resize -> ExportJpeg` boru hatları JPEG sonu (EOI) sonrasındaki MPF ikincil kazanç haritası akışını atar veya çözünürlük senkronunu bozar; çıktı düz SDR'ye düşer.
3. **Gelecek Yerel / Takeout / NAS Arka Ucu Riski:** Yerel dosya ve Google Takeout arşivleri devreye girdiğinde HEIC (`pillow-heif`), AVIF (Pillow 11.3+ yerleşik `libavif`), JPEG XL (`pyjpegxl` / `pillow-jxl-plugin`) ve RAW (`rawpy` / `LibRaw`) dosyalarında `nclx` renk profili, EXIF `Orientation` çift döndürme tuzağı ve bellek patlamaları ortaya çıkacaktır.
4. **Karanlık Fotoğraf Triyajı:** `src/templates/preview.js` içindeki Lightbox şu anda ham `<img id="lb-img">` gösterimi yapar; karanlıkta çekilmiş/az pozlanmış fotoğrafları kaynak dosyaya dokunmadan incelemek için CSS `filter` veya WebGL2 fragment shader tabanlı tahribatsız bir "Pozlama / Gölge Kurtarma" aracı büyük triyaj kolaylığı sağlar.

---

## 1. Geniş Gamut (Display P3 / Rec. 2020) ve UltraHDR Gain-Map (ISO 21496-1) Korunması

### 1.1 Google Fotoğraflar `lh3.googleusercontent.com` Sunucu Taraflı Boyutlandırma Davranışı

Google Fotoğraflar `baseUrl` uç noktaları (`lh3.googleusercontent.com/...=w512-h512-no`), `w` ve `h` parametreleriyle en-boy oranını koruyarak sunucu taraflı ölçekleme yapar (`=d` parametresi orijinal baytları/metaveriyi indirir; `-no` parametresi ise video küçük resimlerindeki oynatma ikonu bindirmesini kaldırır). Google/Blogger URL parametre belgelerine göre `sm` bayrağı renk profillerini soyarken `ip` bayrağı metaveriyi korur; ancak standart `=w512-h512-no` küçük resim isteğinde sunucu taraflı yeniden kodlama (re-encode) gerçekleştiği için ikincil MPF gain-map akışlarının ve gömülü büyük ICC/EXIF bloklarının korunması garanti edilmez. Küçük boyutlu önizleme (512 px) için sunucu SDR taban görüntüyü döndürse bile, gelecekte yerel dosya / Google Takeout (`=d` eşdeğeri) arka ucunda orijinal Display P3 ve UltraHDR dosyalar doğrudan Python boru hattımıza girecektir.

### 1.2 Pillow `ImageCms` ile ICC Profili Koruma vs. sRGB Normalizasyonu

Pillow (`PIL.Image`), açılan bir görüntünün ham ICC profil baytlarını `img.info.get("icc_profile")` içinde tutar; ancak `resize()`, `thumbnail()` veya `convert("RGB")` sonrasında `save(..., format="JPEG")` çağrıldığında **varsayılan olarak `icc_profile` yazmaz** (PNG kaydında korur, JPEG ve WebP kaydında düşürür).

Yapılan ampirik ölçümlerde (Pillow 11.3, 2048×1536 örnek, CIELAB $\Delta E_{76}$):

| Düşen ICC Profili | Ortalama $\Delta E_{76}$ | 95. Yüzdelik $\Delta E_{76}$ | $\Delta E > 5$ Piksel Oranı | Ortalama Kroma (Doygunluk) Kaybı | En Doygun %5 Pikselde $\Delta E_{76}$ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Display P3** | 1,83 | 3,90 | %1,7 | **%16,6** | 5,4 |
| **Adobe RGB (1998)** | 2,91 | 5,27 | %7,4 | **%20,1** | 7,2 |

> [!IMPORTANT]
> Kırmızı, yeşil ve gökyüzü mavisi gibi yüksek doygunluklu bölgelerde oluşan bu solgunlaşma JPEG kalite (`quality=95` veya `100`) artırılarak çözülemez; çünkü piksel değerleri kaybolmamış, yalnızca renk uzayı etiketi (`icc_profile`, yaklaşık ~548 bayt) kaybolmuştur.

İki güvenli strateji vardır:

1. **Profili Taşıma (Passthrough):** Geniş gamut ekranlarda P3 canlılığını korumak için `img.save(..., icc_profile=img.info.get("icc_profile"))` geçilir.
2. **sRGB'ye Normalizasyon (`ImageCms`):** Tüm tarayıcılar, contact sheet'ler ve VLM (Gemini Vision) modelleri için tutarlı renk üretmek amacıyla pikseller LittleCMS 2 üzerinden dönüştürülür:
   ```python
   src_profile = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
   dst_profile = ImageCms.createProfile("sRGB")
   # Toplu işlemde buildTransform() önbelleğe alınmalıdır:
   transform = ImageCms.buildTransform(src_profile, dst_profile, "RGB", "RGB")
   srgb_img = ImageCms.applyTransform(img, transform)
   ```
   **Performans (Pillow 13.0 / LittleCMS 2, 1600×1067 RGB):** `buildTransform` tek seferlik **2,02 ms**, `applyTransform` **20,72 ms**, `profileToProfile` **22,65 ms** sürer. Aynı profil çifti (ör. iPhone Display P3 → sRGB) için `ImageCmsTransform` nesnesini önbelleğe almak binlerce küçük resimde dönüşüm maliyetini azaltır. (Not: Pillow 12.3+ sürümünde mod uyuşmazlığı durumunda `PyCMSError: mode mismatch` fırlatıldığı için `RGBA`/`L` görüntüleri önce `RGB`'ye almak veya moda özel transform tutmak gerekir.)

### 1.3 UltraHDR (v1.1) ve ISO 21496-1:2025 Gain-Map Mimarisi

Temmuz 2025'te yayımlanan **ISO 21496-1:2025** standardı ve Android **Ultra HDR v1.1** belirtimi, tek bir 10-bit görüntü yerine geriye dönük uyumlu üç bileşenli bir paket tanımlar:

1. **Taban (Baseline) SDR Görüntü:** Her eski görüntüleyicinin açabildiği standart 8-bit sRGB veya Display P3 JPEG (veya AVIF/HEIC).
2. **İkincil Kazanç Haritası (Gain Map):** JPEG dosyasında birincil EOI işaretçisinden sonra MPF (Multi-Picture Format) akışı olarak saklanan, genellikle `1/4` çözünürlüklü tek kanallı (luminance) veya 3 kanallı JPEG.
3. **Metaveri (XMP + ISO 21496-1 APP1):** `hdrCapacityMin` / `hdrCapacityMax` (headroom oranı), gamma ve offset parametreleri.

Doğrusal ışıkta kazanç uygulama formülü:
$$\text{pixel\_gain}(x,y) = \frac{Y_{\text{hdr}}(x,y) + \text{offset}_{\text{hdr}}}{Y_{\text{sdr}}(x,y) + \text{offset}_{\text{sdr}}}, \qquad \text{HDR}_{\text{rgb}} = \text{SDR}_{\text{rgb}} \cdot \left(1.0 + (\text{headroom} - 1.0) \cdot \text{gainmap}\right)$$

`libultrahdr` v1.4.0 ve `libvips 8.18` (ör. `sharp 0.35.5` `.keepGainMap()` / `.withGainMap()`) üzerinde yapılan testler, yalnızca taban görüntüyü yeniden boyutlandırmanın (ör. 1200×800 → 600×400) ikincil gain-map akışını tamamen sildiğini ve çıktıya yalnızca XMP kopyalansa bile `Map not detected` hatasıyla düz SDR'ye düşüldüğünü göstermektedir. Kazanç haritasının korunması için taban görüntüyle birlikte gain-map'in de orantılı küçültülmesi (1200×800 + 300×200 → 600×400 + 150×100; dosya boyutu ~9,8 KB'tan ~13,5 KB'a çıkar) gerekir.

**Tarayıcı Desteği ve CSS `dynamic-range-limit`:** UltraHDR JPEG, Chrome/Edge 116+ ve Safari 26+ tarafından yerel olarak HDR işlenir. Ancak küçük resim ızgaralarında parlak HDR piksellerin arayüzü patlatmasını önlemek için **W3C CSS Color HDR Level 1** kapsamında `dynamic-range-limit` özelliği kullanılabilir:
* Küçük resim kartlarında: `dynamic-range-limit: constrained-high;` (veya `standard`)
* Lightbox tam ekran incelemede: `dynamic-range-limit: no-limit;`
* *Destek:* Chrome/Edge 136+ tam destekli; Firefox ve Safari henüz desteklememektedir (progressive enhancement olarak güvenlidir).

---

## 2. Yeni Nesil Kodekler (HEIC, AVIF, JPEG XL) ve Kamera RAW Kod Çözme Boru Hatları

Gelecekte yerel disk, NAS veya Google Takeout arşivlerini tarayan bir arka uç eklendiğinde Pillow'un standart JPEG/PNG/WebP okuyucuları yetersiz kalacaktır.

### 2.1 Kodek Kütüphaneleri, Hız ve Bellek Karşılaştırması

| Format | Önerilen Python Kütüphanesi | Kod Çözme Hızı (Ölçülen) | Tepe Bellek (RAM) | EXIF / ICC / HDR Durumu ve Kritik Notlar |
| :--- | :--- | :--- | :--- | :--- |
| **HEIC / HEIF** | `pillow-heif` (≥ 1.8.0 / 1.9.0, `libheif`) | 12 MP: **1,40 s**<br>27 MP: **2,71 s**<br>48,8 MP: **1,95 s** | 12 MP: **120 MB**<br>27 MP: **232 MB**<br>48,8 MP: **371 MB** | `DECODE_THREADS=4` varsayılan. `DISABLE_SECURITY_LIMITS=False` tutulmalı. **Güvenlik:** `pi-heif` (1.4.0) sonlandırılmıştır ve `libheif 1.23.0` kaynaklı **CVE-2026-84383** heap buffer overflow açığı taşır; mutlaka güncel `pillow-heif` kullanılmalıdır. |
| **AVIF** | **Pillow ≥ 11.3.0** yerleşik `libavif` (`aom` / `dav1d`) | Yalnızca 8-bit RGB(A) kod çözme; kodlama `speed=6` (1600×1067): **278 ms** (61 KB) | Düşük (8-bit RGB(A) tamponu) | Pillow 11.3.0 ile wheel'lere yerleşik geldi (`pillow-avif-plugin` artık yalnızca eski Pillow sürümleri için gerekli). `info["icc_profile"]`, `exif`, `xmp` desteklenir. |
| **JPEG XL (.jxl)** | `pyjpegxl` (Rust + `libjxl` + `libjpeg-turbo`) veya `pillow-jxl-plugin` | 1440×960 RGB (10 thread):<br>`pyjpegxl`: **42,90 ms** (32,2 MP/s)<br>`pillow-jxl`: **46,56 ms** (29,7 MP/s)<br>Tek çekirdek `libjxl 0.10.1`: ~87–113 MP/s | `pyjpegxl` `decode_into`: **0,00 MB** Python heap<br>`pillow-jxl`: **11,88 MB** | `pyjpegxl` gömülü JPEG+JXL akışlarında `probe` işlemini **49 µs**'de yapar ve `to_pil()` ile ICC + EXIF'i sıfır kopyayla aktarır. |
| **Kamera RAW** (.CR3, .NEF, .ARW, .DNG) | `rawpy` (≥ 0.27 / 0.28, `LibRaw` sarıcısı) | Tam demosaic: yavaş (saniyeler)<br>`half_size=True`: 2×2 Bayer → 1 piksel, çok hızlı<br>`extract_thumb()`: milisaniye | `LibRaw` örnek başı ~**1 MB** stack + 4×16-bit çalışma tamponu (`half_size=True` ile çıktı RAM'i **4× azalır**) | Triyaj/küçük resim için tam demosaic yerine önce `raw.extract_thumb()` (gömülü JPEG önizleme) denenmeli, yoksa `raw.postprocess(half_size=True, output_color=rawpy.ColorSpace.sRGB, output_bps=8)` kullanılmalıdır. |

### 2.2 Kod Çözme Sırasında Sık Yapılan Renk ve Yönlendirme Hataları

1. **HEIC `nclx` Profili vs. ICC Yokluğu:** Apple cihazlarından çıkan pek çok HEIC dosyasında gömülü `icc_profile` bulunmaz; bunun yerine `im.info["nclx_profile"]` içinde `color_primaries = 12` (Display P3) tanımlıdır. `pillow-heif` ile açılan bir HEIC doğrudan JPEG'e çevrilirse `icc_profile` boş kalır ve renkler solar. Çözüm: `icc_profile` yoksa `nclx_profile.get("color_primaries") == 12` kontrol edilip Display P3 profili sentezlenmeli veya sRGB'ye dönüştürülmelidir.
2. **HEIC Çift Döndürme (Double-Rotation) Tuzağı:** `pillow-heif` dosyayı açarken EXIF/XMP yönlendirmesini piksel düzeyinde zaten uygular, `im.info["original_orientation"]` değerini saklar ve EXIF `Orientation` etiketini `1`'e sıfırlar. Üstüne tekrar `ImageOps.exif_transpose()` çağrılması güvenli olsa da özel EXIF kopyalama kodlarında eski `Orientation` değerini geri yazmak görüntünün ikinci kez dönmesine yol açar.
3. **HEIC Gömülü Küçük Resim Hızlandırması:** `pillow-heif` içinde Pillow'un `img.thumbnail((512, 512))` çağrısı, dosyada uygun boyutta gömülü bir küçük resim varsa tam 48 MP HEVC karesini çözmek yerine doğrudan gömülü küçük resmi çözerek bellek ve CPU süresinden büyük tasarruf sağlar.

---

## 3. Yerel Triyaj Galerisinde Tahribatsız Düşük Işık ve Pozlama Önizleme İyileştirmesi

Triyaj sırasında kullanıcı, karanlıkta veya ters ışıkta çekilmiş bir fotoğrafın silinip silinmeyeceğine karar vermek için gölgelerdeki ayrıntıyı (ör. yüzün net olup olmadığını) görmek ister. Kaynak dosyaya veya önbellekteki `.jpg` dosyasına dokunmadan yalnızca tarayıcı tarafında anlık iyileştirme sunmak için üç katmanlı teknik yelpaze değerlendirilmiştir:

### 3.1 Yöntemlerin Teknik ve Performans Karşılaştırması

| Yöntem | Çalışma Ortamı | Gecikme (512 px / 1080p) | Görüntü Kalitesi ve Sınırlar | Triyaj Galerisi Uygunluğu |
| :--- | :--- | :--- | :--- | :--- |
| **CSS `filter: brightness() contrast()`** | Tarayıcı Compositor (GPU) | **~4,3 ms paint** (sıfır JS yükü) | Doğrusal çarpan (`brightness(2.2)`): gölgeleri açarken açık alanları (highlight) hızla kırpar (clipping), yerel kontrast üretmez. | **Hızlı Mod / Fallback:** Tek satır CSS ile anlık tepki; hafif pozlama kontrolü için ideal. |
| **WebGL2 Fragment Shader (Gamma + Reinhard / ACES Ton Eşleme)** | GPU (WebGL2 `<canvas>`) | **< 1–2 ms** (512 px), 0,3–1,4 ms render | Doğrusal uzayda ($I^{1/\gamma}$) gölge kaldırma + yumuşak omuzlu highlight sıkıştırma (Reinhard / ACES Filmic) ile açık alanları patlatmadan karanlığı açar. `drawingBufferColorSpace = 'display-p3'` destekler. | **En İyi Denge (Önerilen P1):** Sıfır model indirme, gerçek zamanlı sürgü (EV / Shadow Lift / Gamma), P3 uyumlu. |
| **CLAHE (OpenCV.js / WASM) & Retinex (LIME / Retinexformer)** | CPU (WASM) veya GPU | CLAHE tek kare hızlıdır; LIME 640×480'de **580 ms**, 1080p'de **6,45 s**; RetinexNet 1080p'de **7,59 s** | Retinex tabanlı yöntemler gürültü amplifikasyonu riski taşır; LIME/SRIE gibi klasik optimizasyon çözücüleri interaktif triyaj için çok yavaştır. | **Uygun Değil (Retinex):** İnteraktif galeri gezintisi için gecikmesi yüksektir. |
| **Zero-DCE++ (10K Parametre) + ONNX Runtime Web** | WebGPU (FP16) veya WASM (SIMD) | PyTorch 1200×900: GPU **~1 ms** (1000 FPS) / CPU **~91 ms** (11 FPS). Tarayıcıda ONNX WebGPU ilk shader derlemesi **~250–500 ms**, sonraki çıkarım küçük modellerde **~13–100 ms** (WASM'da 1,4×–9,4× daha yavaş). | Piksel başına yüksek dereceli kuadratik eğri ($LE(I;\alpha) = I + \alpha I(1-I)$) tahmin eder; referanssızdır, aşırı karanlıkta gürültüyü bir miktar artırabilir. | **İleri Seviye / Opsiyonel (P2):** "Tek Tıkla AI Aydınlat" düğmesi olarak WebGPU destekli tarayıcılarda kullanılabilir. |

### 3.2 WebGL2 Tahribatsız Gölge Kurtarma Shader Yaklaşımı

`src/templates/preview.js` içindeki Lightbox (`#lb-img`) için, kullanıcı "Pozlama / Gölge İyileştirme" açtığında görseli gizli bir `<canvas>` üzerinde WebGL2 fragment shader ile çizmek:
1. Kaynak `<img>` dosyasını veya önbelleği asla değiştirmez.
2. sRGB'den doğrusal ışığa (`pow(rgb, vec3(2.2))`) geçip pozlama çarpanı ($2^{\text{EV}}$) + gölge kaldırma (shadow lift) uygular, ardından Reinhard/ACES ton eşleme eğrisiyle vurguları (highlights) koruyarak tekrar sRGB'ye (`pow(..., vec3(1.0/2.2))`) dönüştürür.
3. Chromium 104+ tarayıcılarda `gl.drawingBufferColorSpace = 'display-p3'` ile geniş gamut önizleme de korunabilir.

---

## 4. Mevcut Kod Tabanımızla Bağlantı

| Dosya / Sembol | Mevcut Davranış | Tespit Edilen Boşluk / Risk |
| :--- | :--- | :--- |
| `src/auth_and_scraper.py` (`build_sized_thumbnail_url` çağrıları) | `config.browser.thumbnail_size_param` (`w512-h512-no`) ile küçük resim indirir. | Sunucu taraflı SDR yeniden kodlama UltraHDR gain-map'i düşürür; yerel/Takeout arka ucuna geçildiğinde P3 ICC ve HEIC/AVIF/JXL/RAW doğrudan gelecektir. |
| `src/contact_sheet.py` (`compute_dhash_hex`, `compute_laplacian_sharpness`, `build_contact_sheet`, `build_album_sample_sheet`) | `Image.open(path)` sonrası doğrudan `img.convert("RGB")` ve `canvas.save(..., format="JPEG", quality=88)` kullanır. | `img.info.get("icc_profile")` hiç okunmaz ve `ImageCms` dönüşümü yapılmaz. Display P3/Adobe RGB görseller contact sheet'te sRGB'ye sıkıştırılmadan yapıştırılır ve %16,6–%20,1 doygunluk kaybıyla Gemini Vision'a gönderilir. |
| `src/preview_report.py` & `src/templates/preview.js` (`renderLightboxCurrent`) | `#lb-img.src = it.img_src` ile ham küçük resmi doğrudan DOM'da gösterir. | 1) CSS `dynamic-range-limit` yoktur; 2) Karanlık/az pozlanmış fotoğrafları triyaj sırasında incelemek için tahribatsız parlaklık/gölge/ton-eşleme önizleme aracı yoktur. |

---

## 5. Önceliklendirilmiş Aksiyon Planı (P0 / P1 / P2)

### P0 — Hemen Uygulanabilir, Yüksek Etki / Düşük Risk
1. **ICC Profil Normalizasyon Yardımcısı (`src/color_utils.py` veya `src/contact_sheet.py`):**
   * `Image.open()` sonrası `img.info.get("icc_profile")` kontrol edilmeli; profil varsa önbellekli `ImageCms.buildTransform(..., sRGB)` ile pikseller sRGB'ye dönüştürülmelidir.
   * Contact sheet çıktılarında (`build_contact_sheet`, `build_album_sample_sheet`) pikseller sRGB'ye normalize edildikten sonra kaydedilmeli, böylece hem Gemini Vision hem tüm tarayıcılar tutarlı renk görmelidir.
2. **CSS `dynamic-range-limit` Kademeli İyileştirmesi (`src/templates/preview.css`):**
   * Galeri kartlarındaki küçük resimlere `dynamic-range-limit: constrained-high;`, Lightbox görüntüsüne `dynamic-range-limit: no-limit;` eklenerek Chromium 136+ HDR ekranlarda arayüz parlaması engellenmelidir.

### P1 — Kısa/Orta Vadeli Geliştirmeler (Yerel/Takeout Desteği ve Lightbox Pozlama Aracı)
3. **Lightbox Tahribatsız Düşük Işık Önizleme (`src/templates/preview.js`):**
   * Lightbox araç çubuğuna basit bir **"Pozlama / Gölge"** aç-kapa ve sürgü eklenmesi: ilk aşamada sıfır bağımlılıklı CSS `filter: brightness(...) contrast(...)` veya tercih edilen **WebGL2 fragment shader** (lineer gamma lift + Reinhard highlight roll-off) ile karanlık karelerin kaynak dosyaya dokunulmadan incelenmesi.
4. **Çoklu Kodek Okuma Katmanı (Yerel/Takeout Arka Ucu İçin):**
   * **HEIC:** `pillow-heif` (≥ 1.9.0, CVE-2026-84383 düzeltmeli) ile `register_heif_opener()`; `nclx_profile` primaries=12 (Display P3) tespiti ve çift yönlendirme koruması.
   * **AVIF:** Pillow ≥ 11.3.0 yerleşik `libavif` desteği (`features.check("avif")` doğrulaması).
   * **JPEG XL:** `pyjpegxl` (veya `pillow-jxl-plugin`) entegrasyonu.
   * **RAW:** `rawpy` ile önce `extract_thumb()`, başarısız olursa `postprocess(half_size=True, output_color=rawpy.ColorSpace.sRGB, output_bps=8)`.

### P2 — İleri Seviye / Araştırma Aşaması
5. **UltraHDR Gain-Map Koruyucu Önbellek Yolu:** Yerel arşiv modunda yüksek çözünürlüklü önizleme üretilirken `libultrahdr` / `libvips 8.18+` üzerinden taban görüntü + `1/4` gain-map'in birlikte ölçeklenmesi.
6. **WebGPU Zero-DCE++ Tek Tık Aydınlatma:** İleri kullanıcılar için tarayıcıda `onnxruntime-web/webgpu` (FP16) üzerinden 10K parametreli Zero-DCE++ ile tek tıkla aşırı karanlık karelerin aydınlatılması (yalnızca WebGPU destekli Chromium oturumlarında etkinleştirilecek şekilde).

---

## 6. Kaynaklar ve Referanslar

| Başlık | URL | Konu |
| :--- | :--- | :--- |
| ISO 21496-1:2025 — Gain map metadata for image conversion | https://www.iso.org/standard/86775.html | Gain-map standardı |
| Android Media — Ultra HDR Image Format v1.1 | https://developer.android.com/media/platform/hdr-image-format | UltraHDR & ISO 21496-1 uyumluluğu |
| Google `libultrahdr` Reference Codec | https://github.com/google/libultrahdr | Gain-map kodlama/çözme API'si |
| NanToo — How Ultra HDR JPEGs Work and What Resizing Does | https://nandemo-tools.com/en/blog/ultra-hdr-jpeg-gain-map | Boyutlandırmada gain-map kaybı ölçümleri |
| VIPS Handbook — Ultra HDR and ISO 21496-1 Gain-Map Boundaries | https://vips.webp.se/en/recipes/formats/hdr-gain-map | `libvips 8.18` / `sharp` gain-map sınırları |
| Apple Developer — Applying Apple HDR Effect to Your Photos | https://developer.apple.com/documentation/appkit/applying-apple-hdr-effect-to-your-photos | Apple HDR gain-map formülü |
| Google Photos Library API — Access Media Items (`=w-h-no`) | https://developers.google.com/photos/library/legacy/guides/access-media-items | `baseUrl` boyutlandırma parametreleri |
| Pillow `ImageCms` Reference & Benchmarks | https://pillowpython.com/reference/imagecms | Display P3 → sRGB dönüşüm hızları |
| Your thumbnails look washed out: ICC profile, not JPEG quality | https://dev.to/iterandum/your-thumbnails-look-washed-out-its-the-icc-profile-not-jpeg-quality-4mh7 | ΔE76 ve %16,6–%20,1 kroma kaybı ölçümleri |
| `pillow-heif` PyPI & Security Advisory (CVE-2026-84383) | https://pypi.org/project/pillow-heif | HEIC kod çözme ve `pi-heif` uyarısı |
| HEIC in code: Python, Node, ImageMagick, FFmpeg | https://heic.fyi/learn/heic-for-developers | `pillow-heif` hız/RAM tablosu, `nclx` & rotasyon |
| Pillow Image File Formats (AVIF) | https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html | Pillow 11.3+ yerleşik `libavif` desteği |
| `pyjpegxl` PyPI (libjxl + libjpeg-turbo benchmarks) | https://pypi.org/project/pyjpegxl | JXL decode hızı, zero-alloc RAM, ICC/EXIF |
| `pillow-jxl-plugin` PyPI | https://pypi.org/project/pillow-jxl-plugin | Rust tabanlı Pillow JXL eklentisi |
| OpenBenchmarking — JPEG-XL Decoding `libjxl 0.10.1` | https://openbenchmarking.org/test/pts/jpegxl-decode | CPU MP/s kod çözme metrikleri |
| `rawpy` API & `LibRaw` Memory Notes | https://www.libraw.org/docs/API-notes.html | `LibRaw` yığın/dinamik bellek ve `half_size` |
| `rawpy` PyPI (`RawPy.extract_thumb`, `postprocess`) | https://letmaik.github.io/rawpy/api/rawpy.RawPy.html | RAW önizleme ve sRGB dönüşümü |
| WebKit — Wide Gamut 2D Graphics using HTML Canvas | https://webkit.org/blog/12058/wide-gamut-2d-graphics-using-html-canvas | Canvas2D `display-p3` desteği |
| Setting WebGL Drawing Buffer Color Space | https://ccameron-chromium.github.io/webgl-examples/p3.html | WebGL2 `drawingBufferColorSpace` |
| Chrome Developers — HDR Support with WebGPU Canvas Tone Mapping | https://developer.chrome.com/blog/new-in-webgpu-129 | `rgba16float` ve `toneMapping: extended` |
| IEEE TPAMI — Learning to Enhance Low-Light Image via Zero-DCE / Zero-DCE++ | https://ieeexplore.ieee.org/document/9369102 | Zero-DCE++ (10K param, 1000/11 FPS) |
| MDPI — Empirical Study on Retinex Methods for Low-Light Enhancement | https://www.mdpi.com/2072-4292/14/18/4608 | Retinex vs Zero-DCE vs CLAHE karşılaştırması |
| ONNX Runtime Web — WebGPU vs WASM Benchmarks | https://dev.to/yue_shu_c621a4a637f22396f/webgpu-vs-wasm-in-onnxruntime-web-14x-to-94x-faster-on-the-same-mac-depending-on-the-model-li5 | Tarayıcı içi FP16 WebGPU hızlanması |
| web.dev — Real-Time Effects For Images and Video (WebGL vs Canvas2D) | https://web.dev/articles/manipulating-live-effects | Fragment shader parlaklık/ton eşleme |
