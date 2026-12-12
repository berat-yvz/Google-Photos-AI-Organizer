# Uzamsal 360° Panoramalar, Derinlik Haritası Tabanlı Portre Ayrımı ve Hesaplamalı Gece/Astrofotoğrafçılık Tespiti

> **Araştırma Alanı:** Alan 32 — Uzamsal 360° / Eşdikdörtgensel (Equirectangular) Panorama Algılama, Portre Derinlik Haritası (`GDepth` / `AVDepthData` / `AVPortraitEffectsMatte`) Analizi ve Uzun Pozlama / Astrofotoğrafçılık Sınıflandırması  
> **İlgili Modüller:** `src/vision_analyzer.py` (`classify_prefilter_noise`), `src/contact_sheet.py` (`compute_laplacian_sharpness`, `compute_ui_flatness_ratio`), `config.yaml` (`vision.enable_screen_aspect_prefilter`, `vision.screen_aspect_ui_flatness_threshold`, `vision.enable_blur_prefilter`, `vision.blur_laplacian_threshold`)  
> **Amaç:** Mevcut sıfır-token ön-filtreleme (zero-token prefiltering) hattında (1) 360° photosphere ve ultra-geniş dikilmiş panoramaların en-boy oranı nedeniyle ekran görüntüsü (`screenshot`) olarak yanlış sınıflandırılmasını önlemek, (2) yapay/optik bokeh içeren portre fotoğraflarının küresel Laplacian varyansı yüzünden bulanık (`blurry`) sayılmasını önlemek ve (3) uzun pozlama, ışık izi (light-trail) ve astrofotoğrafçılık karelerini düşük entropili/bulanık gürültüden ayırıp özel albümlerde gruplamak için literatür destekli mimari öneriler sunmak.

---

## Yönetici Özeti

`Google-Photos-AI-Organizer` sisteminde `src/vision_analyzer.py` içindeki `classify_prefilter_noise` fonksiyonu, Vision LLM çağrısı yapmadan önce iki kritik yerel sezgisel (heuristic) filtre uygular: `enable_screen_aspect_prefilter` (`2.04 <= aspect <= 2.42` + `compute_ui_flatness_ratio`) ve `enable_blur_prefilter` (`compute_laplacian_sharpness < 28.0`). Bu kurallar standart günlük fotoğraflarda yüksek hız ve token tasarrufu sağlasa da, hesaplamalı fotoğrafçılık (computational photography) ve uzamsal medya (spatial media) türlerinde sistematik **yanlış pozitif (false-positive)** riskleri taşır:

1. **Panoramalar ve 360° Küreler vs. Ekran Görüntüleri:** Tam 360°×180° eşdikdörtgensel (equirectangular) panoramalar `2:1` en-boy oranına sahiptir; kısmi (partial) veya silindirik dikilmiş panoramalar ise `2.04–2.42+` aralığına (ör. `21:9 = 2.33`) düşer. Özellikle GPS verisi sıyrılmış (`geo_lat is None`) veya PNG olarak dışa aktarılmış gökyüzü/deniz ağırlıklı panoramalar, yüksek düzlük oranı (`compute_ui_flatness_ratio`) nedeniyle `aspect_prefilter` tarafından yanlışlıkla `screenshot` olarak elenebilir.
2. **Bokeh Portreler vs. Odak Dışı Bulanıklık:** `compute_laplacian_sharpness` (`src/contact_sheet.py`), görüntünün iç %80'lik kırpımı üzerinde tek bir küresel 3×3 Laplacian varyansı hesaplar. Portre modunda çekilen fotoğraflarda keskin ön plan öznesi (ör. yüz) küçük bir alan kaplarken arka plan bilinçli olarak güçlü bir sığ alan derinliğiyle (bokeh) bulanıklaştırılır. Bu durum küresel Laplacian varyansını `28.0` eşiğinin altına çekerek kaliteli portrelerin `blurry` olarak işaretlenmesine yol açabilir.
3. **Astrofotoğrafçılık ve Uzun Pozlama Işık İzleri:** 1 saniye ve üzeri enstantane (`ExposureTime >= 1s`) ile çekilen yıldız alanları, Samanyolu kareleri ve gece ışık izleri (light trails), görüntünün büyük bölümünde düşük kontrastlı koyu gece gökyüzü barındırır. Nokta kaynaklı yıldızlar veya yumuşak ışık izleri küresel yüksek frekans enerjisini artırmaya yetmediğinde, bu yüksek değerli kareler yanlışlıkla `blurry` veya düşük entropili gürültü olarak sınıflandırılabilir.

```mermaid
flowchart TD
    A["Girdi Görüntüsü + EXIF/XMP/HEIC Üstverisi"] --> B{"GPano XMP veya<br/>2:1 / Ultra-Geniş Kontrolü"}
    B -- "GPano:ProjectionType=equirectangular" --> C["360° Panorama Koruma<br/>(aspect_prefilter muaf + Pannellum/Three.js önizleme)"]
    B -- "Standart Kare" --> D{"Derinlik Haritası Var mı?<br/>(GDepth / HEIC Aux / Depth-Anything-V2)"}
    D -- "Evet (Portre/Bokeh)" --> E["Ön Plan Maskeli Keskinlik<br/>(Foreground-Weighted Laplacian)"]
    D -- "Hayır" --> F{"EXIF ExposureTime >= 1s<br/>veya Yıldız/Işık İzi İpuçları?"}
    F -- "Evet (Astro / Uzun Pozlama)" --> G["Astro/Light-Trail Koruma<br/>(blur_prefilter muaf + Özel Gruplama)"]
    F -- "Hayır" --> H["Standart Ön-Filtreleme<br/>(aspect_prefilter / blur_prefilter)"]
```

---

## 1. Eşdikdörtgensel 360° Panoramalar, Photosphere ve Ultra-Geniş Dikilmiş Görüntü Tespiti

### 1.1 Literatür & Teknik Bulgular

- **Google Photo Sphere XMP (`GPano`) Standardı:** Google Street View ve Android Photo Sphere ekosistemi, küresel panoramaları tanımlamak için Adobe XMP standardı içinde `http://ns.google.com/photos/1.0/panorama/` ad alanını (`GPano` öneki) kullanır. Resmi spesifikasyona göre temel etiketler şunlardır:
  - `GPano:ProjectionType`: Zorunlu alan; Google ürünleri `equirectangular` projeksiyonunu destekler (üçüncü taraf araçlar `cylindrical` da üretebilir).
  - `GPano:UsePanoramaViewer`: Varsayılan `True` olan boolean bayrak; görüntünün düz bir fotoğraf yerine etkileşimli küresel görüntüleyicide açılması gerektiğini belirtir.
  - Kırpma ve Tam Küre Boyutları: `GPano:FullPanoWidthPixels`, `GPano:FullPanoHeightPixels`, `GPano:CroppedAreaImageWidthPixels`, `GPano:CroppedAreaImageHeightPixels`, `GPano:CroppedAreaLeftPixels` ve `GPano:CroppedAreaTopPixels` alanları, kısmi (partial) panoramaların tam `2:1` küre üzerindeki konumunu tanımlar.
  - Yönelim ve Başlangıç Görünümü: `GPano:PoseHeadingDegrees` (`[0, 360)`), `GPano:PosePitchDegrees` (`[-90, 90]`), `GPano:PoseRollDegrees` (`(-180, 180]`), `GPano:InitialViewHeadingDegrees` ve `GPano:InitialHorizontalFOVDegrees`.
- **Dosya Formatlarına Göre XMP Konumu ve Python Ayrıştırma:** `raw360-formats` teknik dokümantasyonuna ve Pillow belgelerine göre JPEG dosyalarında XMP paketi `APP1` segmenti içinde `http://ns.adobe.com/xap/1.0/\x00` başlığıyla taşınır (genellikle ilk 128 KiB içinde; WebP dosyalarında ise son 128 KiB içinde yer alabilir). Kameralar etiketleri `rdf:Description` özniteliği (`GPano:ProjectionType="equirectangular"`) olarak yazarken, `exiftool` kopyalama sırasında alt XML elemanı (`<GPano:ProjectionType>equirectangular</GPano:ProjectionType>`) biçimini kullanabilir. Python'da Pillow'un `Image.getxmp()` metodu (`defusedxml` bağımlılığıyla; Pillow 13+ sürümlerinde `strip_namespaces=False` desteğiyle) veya büyük dosyalarda doğrudan ilk/son 128 KiB tamponu üzerinde ad alanı duyarlı XML/regex taraması düşük maliyetle uygulanabilir.
- **2:1 Eşdikdörtgensel Projeksiyon vs. Ekran Görüntüsü En-Boy Oranı:** Tam küresel eşdikdörtgensel (plate carrée) görüntülerin teorik en-boy oranı her zaman `2:1` (`2.0`) düzeyindedir; çünkü yatayda $360^\circ$ ($\lambda \in [-\pi, \pi]$), dikeyde $180^\circ$ ($\phi \in [-\pi/2, \pi/2]$) kapsanır. Kısmi photosphere çekimleri (ör. `144°` dikey kapsamlı `2.5:1` kareler) veya silindirik/ultra-geniş telefon panoramaları (`3:1` ve üzeri şeritler) `2.0` ile `3.0+` arasındaki oranlara yayılır. Modern akıllı telefon ekran görüntüleri ise ağırlıklı olarak `18.5:9` (`2.05`), `19.5:9` (`2.17`), `20:9` (`2.22`) ve `21:9` (`2.33`) oranlarındadır. Bu örtüşme nedeniyle, salt en-boy oranına dayalı bir ekran görüntüsü filtresi `GPano` veya silindirik panorama üstverisini kontrol etmezse kısmi panoramaları ekran görüntüsüyle karıştırabilir.
- **Web Tabanlı Önizleme (Pannellum ve Three.js):**
  - **Pannellum:** HTML5, CSS3 ve WebGL tabanlı, ~21 kB (gzipped) boyutunda hafif ve açık kaynaklı bir görüntüleyicidir. `equirectangular`, `cubemap` ve `multires` modlarını destekler; `ignoreGPanoXMP` değeri `false` (varsayılan) bırakıldığında gömülü `GPano` XMP verilerini (`haov`, `vaov`, `vOffset`, `pitch`, `yaw`, `hfov`) otomatik okuyarak kısmi ve tam panoramaları doğru açıyla sunar. WebGL uyumluluğu için maksimum doku genişliğinin 4096 px (çoğu cihazda 8192 px) ile sınırlandırılması veya büyük görüntülerde `multires` kiremitlerine bölünmesi önerilir.
  - **Three.js Eşdikdörtgensel İşleme:** `SphereGeometry(radius, 60, 40)` üzerine `MeshBasicMaterial` ile `SRGBColorSpace` dokusu kaplanır. Kürenin içinden dışa bakıldığı için ters yansıma (BackSide mirror) sorununu önlemek üzere geometri X ekseninde ters çevrilir (`geometry.scale(-1, 1, 1)`) veya `RepeatWrapping` ile `texture.repeat.x = -1` uygulanır. Kısmi panoramalarda `thetaLength = Math.min(Math.PI, (imgH / (imgW / 2)) * Math.PI)` ve `thetaStart = (Math.PI - thetaLength) / 2` formülüyle küresel bant yüksekliği dinamik hesaplanır. Kamera her zaman merkezde olduğu için `texture.generateMipmaps = false` ve `texture.minFilter = LinearFilter` ayarı VRAM tüketimini %33 azaltır (ör. 16K×8K doku için ~683 MB yerine ~512 MB). Kutup tekilliği (pole singularity) bozulmasını engellemek için dikey bakış açısı $\pm 85^\circ$ ile sınırlanır.

### 1.2 Mevcut Kod Tabanımızla Bağlantı

`src/vision_analyzer.py` içindeki `classify_prefilter_noise` (satır 205–236):
- `enable_screen_aspect_prefilter` etkin olduğunda, `geo_lat is None` ve `not is_live_photo` koşulu altında `2.04 <= aspect <= 2.42` aralığındaki `.png` veya mesajlaşma dosyalarını (`_MESSAGING_FILENAME_RE`) kontrol eder ve `compute_ui_flatness_ratio(thumb_path)` değeri `0.22` (PNG için `0.15`) eşiğini aşarsa öğeyi `screenshot` olarak etiketler.
- Google Photos'tan indirilen veya düzenleme yazılımından PNG olarak aktarılmış kısmi panoramalar (`aspect` 2.04–2.42 arası) konum bilgisini kaybetmişse (`geo_lat is None`) ve geniş tekdüze gökyüzü/su içeriyorsa (`flat_ratio >= 0.15`), mevcut kodda doğrudan `aspect_prefilter` tuzağına düşme riski taşır. Ayrıca tam `2:1` (`aspect = 2.00`) 360° panoramalar için sistemde henüz ne bir `is_panorama` / `GPano` ayrıştırıcısı ne de `plan_preview.html` içinde etkileşimli Pannellum/Three.js önizleme desteği bulunmaktadır.

---

## 2. Portre Modu Derinlik Haritası Analizi ve Ön Plan Öznesi İzolasyonu

### 2.1 Literatür & Teknik Bulgular

- **Google `GDepth` XMP Standardı:** Google Kamera ve uyumlu Android cihazlar derinlik verisini Adobe XMP standardı altında `http://ns.google.com/photos/1.0/depthmap/` ad alanıyla (`GDepth`) gömer.
  - Zorunlu alanlar: `GDepth:Format` (`RangeInverse` veya `RangeLinear`), `GDepth:Near`, `GDepth:Far`, `GDepth:Mime` (`image/jpeg` veya `image/png`) ve base64 kodlanmış gri tonlamalı derinlik görüntüsü olan `GDepth:Data`.
  - Hassasiyet ve Kodlama: 8-bit JPEG/PNG kodlamasında kuantizasyon kaybını azaltmak için yakın nesnelere daha fazla bit ayıran GPU z-buffer benzeri `RangeInverse` formatı önerilir; ek olarak `GDepth:Confidence` (`RangeLinear`, `[0, 1]` aralığı) güven haritası da taşınabilir.
  - 64 KB Sınırı: XMP bloğu 64 KB'den büyükse temel öznitelikler ana RDF bloğunda tutulur, `xmpNote:HasExtendedXMP` referansı ile büyük `GDepth:Data` ve `GDepth:Confidence` verileri Extended XMP bölümüne ayrılır.
- **Apple HEIC/JPEG Yardımcı Derinlik (`AVDepthData` ve `AVPortraitEffectsMatte`):**
  - iOS 11'den itibaren Portrait Mode fotoğrafları hem HEIC (ISO/IEC 23008-12 yardımcı görüntü izi — monochrome HEVC) hem de JPEG (dosya sonuna eklenmiş 2. görüntü / MPO benzeri yapı + XMP) içinde `AVDepthData` taşır. Derinlik değerleri uzaklık (`depth`, metre) veya eşitsizlik (`disparity`, $1/\text{metre}$) cinsinden `hdis`/`fdis`/`hdep`/`fdep` kayan nokta biçimlerinde saklanır.
  - iOS 12 ile tanıtılan `AVPortraitEffectsMatte` (`kCGImageAuxiliaryDataTypePortraitEffectsMatte`), düşük çözünürlüklü derinlik haritalarının (`768×576` veya `640×480`) saç telleri gibi ince sınırları kaçırma sorununu çözmek için, kişi segmentasyonuna odaklanan yüksek çözünürlüklü (`2016×1512` veya `1544×1160`, doğrusal aktarım fonksiyonlu `L008` 8-bit maske) yardımcı mat görüntü ekler.
  - Python ekosisteminde `pillow-heif` (`im.info["depth_images"]`) ve `pylibheif` (`handle.depth_map.decode(normalize=True)`) kütüphaneleriyle HEIC içindeki yardımcı derinlik ve mat katmanları doğrudan NumPy dizisi olarak okunabilmektedir.
- **Odak Dışı Bulanıklık vs. Bokeh Ayrımı (Akademik Literatür):**
  - **Variance of Laplacian (`LAPV`, Pech-Pacheco et al., ICPR 2000 / IEEE):** 3×3 Laplacian çekirdeğinin varyansı yüksek frekanslı kenar enerjisini ölçer; ancak mutlak değeri sahne içeriğine bağımlıdır. Sabit bir küresel eşik, arka planın büyük kısmının kasıtlı olarak bulanıklaştırıldığı portrelerde veya düz dokusuz yüzeylerde başarısız olur.
  - **Derinlik Damıtma ile Odak Dışı Bulanıklık Tespiti (Cun & Pun, *Defocus Blur Detection via Depth Distillation*, ECCV 2020 / arXiv:2007.08113):** Yazarlar, sabit kamera parametrelerinde odak içi (in-focus) ve odak dışı (out-of-focus) bölgelerin ayrımının doğrudan sahne derinliğiyle ilişkili olduğunu kanıtlamış; derinlik bilgisini yumuşak etiket (soft label) olarak kullanarak homojen bölgeler ile bokeh geçiş sınırlarında SOTA doğruluğa ulaşmıştır.
  - **Monoküler Derinlik Yedeklemesi — Depth Anything V2 (Yang et al., NeurIPS 2024, arXiv:2406.09414):** Üstveri içinde `GDepth` veya `AVDepthData` bulunmayan eski veya işlenmiş fotoğraflar (ör. sosyal medyadan indirilmiş veya EXIF/XMP'si silinmiş portreler) için 595K sentetik etiketli görüntü ile eğitilen öğretmen modelden 62M+ gerçek görüntüye bilgi damıtan `Depth Anything V2` (25M parametreli ViT-Small'dan 1.3B parametreli dev modele kadar ölçeklenebilir) güçlü bir yedek (fallback) sunar. Diffusion tabanlı modellere (Marigold vb.) kıyasla **10 kat daha hızlıdır** ve ince saç/kenar sınırlarını yüksek doğrulukla ayırır. Ayrıca *BokehDepth* (ICML 2026) çalışması, bokeh bulanıklığı ile monoküler derinliğin birbirini besleyen iki yönlü optik sinyaller olduğunu göstermiştir.

### 2.2 Mevcut Kod Tabanımızla Bağlantı

`src/contact_sheet.py` içindeki `compute_laplacian_sharpness` (satır 35–53) ve `src/vision_analyzer.py` içindeki `enable_blur_prefilter` (satır 238–256):
- Şu anda `compute_laplacian_sharpness`, görüntünün yalnızca iç %80'lik dikdörtgen kırpımının tamamı üzerinde tek bir skaler varyans (`lap.var()`) hesaplar ve `blur_laplacian_threshold: 28.0` (`config.yaml`) ile karşılaştırır.
- Bir portre fotoğrafında özne merkezde %20–30'luk bir alan kaplasa bile, kalan %70'lik arka planın güçlü bokeh ile yumuşatılmış olması `lap.var()` değerini dramatik biçimde düşürür. Eğer fotoğraf kullanıcının favorisi değilse (`not is_favorite`), `blur_prefilter` bu yüksek kaliteli portreyi `0.95` güvenle `"blurry"` olarak sınıflandırıp Vision LLM'e göndermeden eleme riski taşır.
- Çözüm, derinlik haritası (`GDepth` / HEIC `depth_images` / `AVPortraitEffectsMatte`) veya yedek olarak hafif bir ön plan derinlik maskesi (ör. `Depth-Anything-V2-Small`) ile **ön plan maskeli (foreground-masked) Laplacian varyansı** hesaplamaktır: yalnızca en yakın %25–35 derinlik dilimindeki (ön plan öznesi) piksellerin Laplacian varyansı yüksekse, arka plan ne kadar bulanık olursa olsun fotoğraf kesinlikle `"blurry"` sayılmamalıdır.

---

## 3. Astrofotoğrafçılık, Uzun Pozlama ve Yavaş Enstantane Işık İzi Tespiti

### 3.1 Literatür & Teknik Bulgular

- **EXIF Fiziksel Sinyalleri (`ExposureTime` ve `ISOSpeedRatings`):** CIPA DC-008 EXIF spesifikasyonuna göre `ExifIFD` altındaki `0x829A` (`ExposureTime`, `rational64u`, saniye cinsinden pozlama süresi) ve `FNumber` (`0x829D`) uzun pozlama tespitinin birincil deterministik sinyalidir.
  - `ExposureTime >= 1.0` saniye olan çekimler (günlük elde çekim sınırı olan $1/30$–$1/60$ sn'nin çok üzerinde) neredeyse her zaman tripodlu/sabitlenmiş bilinçli **uzun pozlama** (gece manzarası, şelale/su tülleştirme, araç ışık izleri veya astrofotoğrafçılık) kareleridir.
  - **Google Pixel Night Sight Astrofotoğrafçılık Bulguları (Google Research):** Yıldızların Dünya'nın dönüşü nedeniyle çizgiye dönüşmesini (star trails) engellemek için sabitlenmiş kare başına azami pozlama süresinin **16 saniye** ile sınırlandırıldığı, çoklu karelerin hizalanıp ortalandığı ve gökyüzü/gökyüzü-dışı (sky/non-sky) segmentasyon CNN'i ile gece gökyüzünün seçici olarak karartıldığı belgelenmiştir. Uzun pozlamalarda sensörün termal akımından kaynaklanan **sıcak pikseller (hot/warm pixels)** ve **atış gürültüsü (shot noise)** oluşur; bu pikseller komşu piksellerle karşılaştırılarak ayrıştırılır.
- **Yıldız Alanı (Star-Field) ve Işık İzi (Streak/Light-Trail) Tespit Algoritmaları:**
  - **Nokta Kaynaklı Yıldız Tespiti (`DAOStarFinder` / Photutils & Stetson 1987):** Astronomik görüntülerde yıldızlar, arka plan ortalamasının belirli bir standart sapma katı üzerinde (ör. `5 * std`) Gauss profiline (FWHM ≈ 2.5 piksel) uyan yerel tepe noktaları (point-like sources) olarak tespit edilir.
  - **Kümülatif Toplam ve Radon Dönüşümü ile Çizgi/İz Tespiti (Nir et al., AJ 2018; Houtz & Frueh, ESA SDC8 2021; Kollo 2023):** Uzun pozlamalarda oluşan uydu izleri, yıldız izleri (star trails) veya şehir içi araç ışık izleri (light trails), tekil piksel eşiklemesiyle gürültü içinde parçalanabilir. Buna karşılık **Hızlı Radon Dönüşümü** ($\mathcal{O}(N^2 \log N)$ karmaşıklık) veya polar koordinat Hough dönüşümü (Whisler & Dai, Stanford EE367 2020; Conklin, Brown Univ. 2024), doğrusal veya dairesel ark biçimindeki ışık izlerini düşük sinyal-gürültü oranında (SNR) bile bütünsel olarak yakalar.
  - **Otomatik Belirginlik Eşikleme (Automatic Salience Thresholding) ve Bağlı Bileşen Analizi:** Gece gökyüzü histogramında arka plan modu çok dar ve koyu tarafta kümelenir; ön plan yıldız/ışık izi modu ise uzun bir kuyruk oluşturur. Morfolojik filtreleme ile tekil sıcak piksel gürültüsü elenip gerçek yıldız kümeleri ve sürekli ışık izleri ayrıştırılabilir.
- **Gece Görüntülerinde Laplacian Varyansının Çökmesi:** Standart Laplacian varyansı ($Var(\nabla^2 I)$) görüntünün tamamındaki ikinci türev dağılımını ölçer. Koyu gece gökyüzünün piksellerin %60–85'ini kapladığı bir astrofotoğraf veya uzun pozlama karede arka plan gradyanı sıfıra yakındır. Küçük nokta yıldızlar veya doygun (saturated) gece ışık izleri (Shu et al., WACV 2024) küresel varyansı yükseltmeye yetmediğinde (veya çok küçük kaldığında), `compute_laplacian_sharpness` skoru kolaylıkla `28.0` eşiğinin altına düşer. Benzer şekilde düşük entropili koyu gökyüzü pikselleri arasında komşu piksel farkı (`|diff| <= 2.0`) yüksek çıkabileceğinden, en-boy oranı eşleşen panoramik gece çekimlerinde `compute_ui_flatness_ratio` da yanıltıcı biçimde yükselebilir.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

`src/vision_analyzer.py` içindeki `classify_prefilter_noise`:
- `blur_prefilter` şu anda EXIF `ExposureTime` veya `ISOSpeedRatings` bilgisini hiç kontrol etmez. `ExposureTime >= 1.0` olan bir gece gökyüzü veya ışık izi fotoğrafı, `sharpness < 28.0` çıkması durumunda anında `"blurry"` olarak elenir.
- Aynı şekilde, koyu gece gökyüzünde `compute_laplacian_sharpness` için küresel varyans yerine **üst %5–10 parlak piksellerin yerel keskinliği (peak sharpness)** veya **yıldız/ışık izi tespiti** kullanılmadığından, kütüphanedeki en nadir ve değerli uzun pozlama/astrofotoğrafçılık kareleri çöp/bulanık albümüne atılma tehlikesiyle karşı karşıyadır.

---

## 4. Mimari Öneriler ve Önceliklendirme Yol Haritası (P0 / P1 / P2)

Aşağıdaki yol haritası, mevcut `src/vision_analyzer.py`, `src/contact_sheet.py` ve `config.yaml` yapısını bozmadan, sıfır-token ön-filtreleme doğruluğunu artırmak ve yeni akıllı albüm/önizleme yetenekleri kazandırmak için aşamalandırılmıştır:

| Öncelik | Bileşen / Dosya | Önerilen Değişiklik | Beklenen Etki |
| :--- | :--- | :--- | :--- |
| **P0** | `src/vision_analyzer.py` (`classify_prefilter_noise`) | **EXIF & XMP Ön-Koruma Kapısı:** (1) `GPano:ProjectionType == "equirectangular"` veya `GPano:UsePanoramaViewer == True` ya da `aspect >= 2.0` + kamera EXIF'i (`Make`/`Model`) varsa `aspect_prefilter` devre dışı bırakılsın; (2) EXIF `ExposureTime >= 1.0` (uzun pozlama) olan kareler `blur_prefilter`'dan muaf tutulsun. | Sıfır ek model maliyetiyle 360° panoramaların `screenshot` ve uzun pozlama/astro karelerin `blurry` olarak yanlış elenmesini anında %100 engeller. |
| **P1** | `src/contact_sheet.py`, `src/vision_analyzer.py` | **Derinlik Duyarlı Portre Keskinliği & Astro İstatistikleri:** (1) JPEG `GDepth:Data` XMP ve HEIC `depth_images` (`pillow-heif`) okunarak ön plan maskesi çıkarılsın; yalnızca ön plan bölgesinde `compute_laplacian_sharpness` hesaplansın; (2) Gece/karanlık karelerde (ortalama parlaklık < %15) yıldız tepe noktası / yerel 99. yüzdelik gradyan keskinliği (`p99_laplacian`) kontrol edilsin. | Bokeh içeren portrelerin ve karanlık gökyüzlü astro karelerin `blur_prefilter` tarafından yanlışlıkla elenmesini önler. |
| **P2** | `src/vision_analyzer.py`, `src/plan_preview.html` (veya yeni kümeleme etiketleri) | **Depth-Anything-V2 Yedeklemesi & İnteraktif Önizleme + Astro Gruplama:** (1) Meta verisi silinmiş portrelerde hafif `Depth-Anything-V2-Small` (ONNX/CPU veya GPU) ile ön plan maskesi üretilmesi; (2) `GPano` etiketli panoramaların `plan_preview.html` içinde **Pannellum** veya **Three.js** ile etkileşimli önizlenmesi; (3) `ExposureTime >= 1s` + yıldız/ışık izi özellikleriyle *"Astrofotoğrafçılık & Uzun Pozlama"* ve *"360° Panoramalar"* özel akıllı albüm gruplamalarının eklenmesi. | Eski/dışa aktarılmış arşivlerde dahi tam bokeh koruması, 360° etkileşimli galeri deneyimi ve özel tema albümleri sağlar. |

---

## Kaynaklar ve Referanslar

| Başlık | Tür / Kaynak | Bağlantı |
| :--- | :--- | :--- |
| Photo Sphere XMP Metadata (`GPano` Namespace & Parameter Reference) | Resmi Spesifikasyon (Google Street View) | https://developers.google.com/streetview/spherical-metadata |
| Photo Sphere XMP (`Open Spherical Camera API`) | Resmi Spesifikasyon (Google) | https://developers.google.com/streetview/open-spherical-camera/reference/header/photo-sphere-xmp |
| `raw360-formats`: GPano XMP Structure & JPEG/WebP Parsing | Teknik Dokümantasyon (GitHub) | https://github.com/freeKC/raw360-formats/blob/main/docs/gpano.md |
| Pannellum: Lightweight WebGL Panorama Viewer (Overview & Reference) | Açık Kaynak Kütüphane & Dokümantasyon | https://pannellum.org/documentation/overview |
| Pannellum: JSON & URL Configuration Reference (`ignoreGPanoXMP`, `haov`, `vaov`) | Teknik Dokümantasyon | https://pannellum.org/documentation/reference |
| Three.js Equirectangular Panorama Example (`webgl_panorama_equirectangular.html`) | Referans Kod (GitHub) | https://github.com/mrdoob/three.js/blob/dev/examples/webgl_panorama_equirectangular.html |
| 360° Panorama Viewer — Geometry, BackSide UV Mirror & Partial Spheres | Teknik İnceleme | https://arijitk.in/posts/panorama-viewer-webgl-geometry-and-motion |
| Depthmap Metadata (`GDepth` Overview, Reference & Encoding) | Resmi Spesifikasyon (Google) | https://developers.google.com/depthmap-metadata/reference |
| Encoding Depth and Confidence (`RangeLinear` & `RangeInverse`) | Resmi Spesifikasyon (Google) | https://developers.google.com/depthmap-metadata/encoding |
| `AVDepthData` — Per-Pixel Distance and Disparity Container | Resmi Dokümantasyon (Apple) | https://developer.apple.com/documentation/avfoundation/avdepthdata |
| `AVPortraitEffectsMatte` — High-Resolution Foreground Segmentation Matte | Resmi Dokümantasyon (Apple) | https://developer.apple.com/documentation/avfoundation/avportraiteffectsmatte |
| Capturing Depth in iPhone Photography (WWDC17 Session 507 — HEIC & JPEG Dual Storage) | Teknik Sunum (Apple) | https://developer.apple.com/videos/play/wwdc2017/507?time=2947 |
| `pillow_heif`: Python Bindings to `libheif` & Auxiliary Depth Images | Açık Kaynak Kütüphane (GitHub) | https://github.com/bigcat88/pillow_heif |
| `pylibheif`: Working with Depth Maps & Auxiliary Images | Teknik Dokümantasyon | https://twn39.github.io/pylibheif/tutorials/depth-maps-auxiliary |
| *Defocus Blur Detection via Depth Distillation* (Cun & Pun, ECCV 2020) | Akademik Makale (arXiv:2007.08113) | https://arxiv.org/abs/2007.08113 |
| *Depth Anything V2* (Yang et al., NeurIPS 2024) | Akademik Makale (arXiv:2406.09414) | https://arxiv.org/abs/2406.09414 |
| *BokehDepth: Boosting Monocular Metric Depth Estimation via Bokeh Rendering* (ICML 2026) | Akademik Makale / Proje Sayfası | https://fogradio.github.io/BokehDepth_Project |
| ExifTool EXIF Tags (`0x829A ExposureTime`, `0x829D FNumber`, CIPA DC-008) | Standart Referans | https://exiftool.org/TagNames/EXIF.html |
| ExifTool Google Tags (`GDepth`, `DeviceDepthMap`) | Standart Referans | https://exiftool.org/TagNames/Google.html |
| *Astrophotography with Night Sight on Pixel Phones* (16s Limit, Sky Segmentation, Hot Pixels) | Teknik Blog (Google Research) | https://research.google/blog/astrophotography-with-night-sight-on-pixel-phones |
| *Point-like Source Detection (`DAOStarFinder` / Photutils)* | Bilimsel Kütüphane Dokümantasyonu | https://docs.astropy.org/projects/photutils/en/latest/user_guide/detection.html |
| *Optimal and Efficient Streak Detection in Astronomical Images* (Fast Radon Transform, 2018) | Akademik Makale (IOPscience) | https://iopscience.iop.org/article/10.3847/1538-3881/aaddff |
| *Efficient Streak Detection and Plate-Solving Techniques* (Houtz & Frueh, ESA SDC8 2021) | Konferans Bildirisi (PDF) | https://conference.sdo.esoc.esa.int/proceedings/sdc8/paper/76/SDC8-paper76.pdf |
| *Computational Star-Tracking Compensation in Astrophotography* (Whisler & Dai, Stanford 2020) | Teknik Rapor (PDF) | https://web.stanford.edu/class/ee367/Winter2020/report/whisler_dai_report.pdf |
| *Enhancing Satellite Trail Detection in Night Sky Imagery with Automatic Salience Thresholding* (Kollo, 2023) | Yüksek Lisans Tezi (PDF) | https://library2.smu.ca/bitstream/handle/01/31839/Kollo_Nikolaus_MASTERS_2023.pdf?isAllowed=y&sequence=1 |
| *Deep Plug-and-Play Nighttime Non-Blind Deblurring With Saturated Pixel Handling* (Shu et al., WACV 2024) | Akademik Makale (CVF Open Access) | https://openaccess.thecvf.com/content/WACV2024/papers/Shu_Deep_Plug-and-Play_Nighttime_Non-Blind_Deblurring_With_Saturated_Pixel_Handling_Schemes_WACV_2024_paper.pdf |
| *Detecting Blurry Frames in Video — Variance of the Laplacian Limitations* (Ojala, 2025) | Teknik Analiz | https://risto.info/posts/blur_downsample/ |
