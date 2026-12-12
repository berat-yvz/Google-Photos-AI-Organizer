# 37 — Hareket Bulanıklığı Ayrımı, Tahribatsız Keskinlik Yerelleştirmesi ve Çapraz-Modlu Uzay-Zamansal Tekilleştirme

> **Kapsam:** Google Photos AI Organizer hattında (pipeline) tekil skaler Laplacian varyansının (`compute_laplacian_sharpness`) kasıtlı aksiyon/panning çekimlerini ve sığ alan derinlikli (bokeh) portreleri yanlışlıkla `"blurry"` olarak sınıflandırmasını önlemek için yönlü hareket bulanıklığı anizotropisi, belirginlik (saliency) ağırlıklı tahribatsız keskinlik yerelleştirmesi ve video anahtar kareleri / Live Photo durgun kareleri ile bitişik seri çekim (burst) fotoğrafları arasındaki çapraz-modlu uzay-zamansal tekilleştirme yöntemlerini inceleyen teknik referans dokümanı.

---

## Yönetici Özeti ve Mimari Bağlam

Kişisel fotoğraf ve video arşivlerinde bulanıklık tespiti ile kopya/yakın-kopya ayıklama (deduplication), birbirinden bağımsız iki basit eşik problemi gibi görünse de gerçek dünya çekim koşullarında doğrudan iç içe geçer:

1. **Aksiyon ve Panning Yanlış Pozitifleri:** Mevcut kod tabanımızda `src/contact_sheet.py` içindeki `compute_laplacian_sharpness` fonksiyonu, görüntünün iç %80'lik kırpımında tek bir global 3×3 ayrık Laplacian varyansı hesaplamaktadır. `src/vision_analyzer.py` ise favori olmayan fotoğraflarda bu değer `config.vision.blur_laplacian_threshold` (`28.0`) değerinin altındaysa öğeyi doğrudan `("blurry", "blur_prefilter", 0.95)` olarak etiketler. Oysa spor, çocuk/evcil hayvan hareketi veya kasıtlı kamera kaydırma (panning) çekimlerinde özne keskin kalırken arka plan yönlü hareket bulanıklığı (directional motion blur) taşır — ya da hareketli özne yaratıcı bir iz bırakırken sahnenin geri kalanı net olabilir. Global bir Laplacian eşiği bu iki durumu rastgele el titremesinden (camera shake) ayırt edemez.
2. **Sığ Alan Derinliği (Bokeh) Cezası:** Modern akıllı telefon portre modları ve geniş diyaframlı lensler, arka planın %60–75'ini bilinçli olarak odak dışı (defocus) bırakır. İç %80'lik bölgenin tamamı üzerinden alınan varyans, net özneyi bulanık arka planın düşük yüksek-frekans enerjisiyle ezer.
3. **Çapraz-Modlu Burst–Video Çakışması:** Kullanıcılar aynı anı yakalamak için hem seri çekim (burst) fotoğrafı hem de hemen ardından veya öncesinde kısa bir video / Live Photo / Motion Photo kaydeder. Mevcut `assign_burst_groups` (`src/contact_sheet.py`) ve `skip_videos: true` (`config.yaml`) ayarı yalnızca fotoğraflar arasında `dHash` Hamming mesafesi (`burst_hamming_threshold: 5`) ve zaman penceresi (`burst_max_gap_seconds: 180`) ile gruplama yapar. Video kareleri ile durgun fotoğraflar arasındaki en-boy oranı (ör. 16:9 vs. 4:3), kodek sıkıştırması, pozlama/HDR+ işleme farkı ve ±1–3 saniyelik kayma, 64-bit `dHash` eşleşmesini bozarak albümde aynı anın mükerrer görünmesine yol açar.

Bu doküman, her üç alt problem için akademik literatürü, standart kıyaslama veri setlerini ve mevcut kod tabanımıza doğrudan uyarlanabilecek P0/P1/P2 mimari önerilerini sunar.

---

## 1. Yönlü Hareket Bulanıklığı vs. Kamera Sarsıntısı vs. Kasıtlı Panning / Spor Aksiyonu

### 1.1 Literatür ve Teknik Bulgular

Görüntüdeki bulanıklık fiziksel kaynağına göre üç ana sınıfa ayrılır: (i) **odak dışı (defocus) bulanıklık** (izotropik disk/Gaussian benzeri nokta yayılım fonksiyonu — PSF), (ii) **kamera sarsıntısı (camera shake)** (el titremesine bağlı rastgele, çok yönlü veya uzayda değişken 6-DoF eğri yörüngeleri) ve (iii) **yönlü hareket bulanıklığı (directional motion blur)** (tek eksen boyunca doğrusal veya yerel doğrusal PSF).

- **Uzayda Değişken Kamera Sarsıntısı Taksonomisi:** Harmeling, Hirsch ve Schölkopf (NeurIPS 2010), gerçek kamera sarsıntısının yalnızca düzlemsel kayma olmadığını; kamera dönüşü (rotation) ve sahne derinliği değişimi nedeniyle görüntünün farklı bölgelerinde farklı PSF'ler üreten **uzayda değişken (space-variant)** bir doğrusal dönüşüm ($y = Ax$) olduğunu göstermiştir. Buna karşın kasıtlı **panning** çekimlerinde arka plan neredeyse tek bir baskın eksen boyunca uzanırken, takip edilen özne görece durağan ve keskindir.
- **Fourier Güç Spektrumu ve Radon Dönüşümü Anizotropisi:** Doğrusal hareket bulanıklığı, PSF doğrultusu boyunca yüksek frekansları seçici olarak bastırır ve 2B Fourier güç spektrumunda bulanıklık açısına dik yönde belirgin paralel sıfır-geçiş bantları / yönlü enerji düşüşü oluşturur:
  - Cho, Paris, Horn ve Freeman (CVPR 2011), görüntü kenarlarının **Radon dönüşümünü** kullanarak bulanıklık çekirdeğinin (blur kernel) yönelimsel projeksiyonlarını doğrudan kestirmiş ve keskin görüntüyü geri çatmaya gerek kalmadan çekirdek kestirimi yapılabildiğini kanıtlamıştır.
  - PLOS One (2020) çalışması, frekans spektrumunda Radon dönüşümü projeksiyonlarına dayalı **"Fark Değeri vs. Açı" (Difference value vs. Angle)** eğrisi ve otokorelasyon matrisi ile bulanıklık açısı ($\theta$) ve uzunluğunun ($M_d$) tek görüntüden yüksek doğrulukla kestirilebileceğini göstermiştir.
  - Ku, Xue ve Liang (*Sensors*, 2026), **Fourier–Radon** yaklaşımını 3.071 görüntülük GoPro, RealBlur-J ve RealBlur-R çiftleri üzerinde doğrulamıştır: Görüntü en uzun kenarı 256 piksele ölçeklenir, 2B Hann penceresi uygulanır, merkezlenmiş log güç spektrumu oluşturulur, merkezdeki 8 piksellik DC diski bastırılır ve `1°` adımlı Radon projeksiyonlarından maksimum varyansa sahip eksenel yön (`[-90°, 90°)`) seçilir. Bu işlem milisaniye mertebesinde çalışır ve yönlü hareket ile izotropik bulanıklığı net biçimde ayırır.
- **Yapı Tensörü (Structure Tensor) ile Yerel Anizotropi:** Yerel gradyan dış çarpımının düzleştirilmiş ortalaması $J = \rho * (\nabla I \nabla I^T)$ üzerinden hesaplanan özdeğerler ($\lambda_1 \ge \lambda_2$), yönlü tutarlılık (coherency / anisotropy) metriğini verir:
  $$C = \frac{\lambda_1 - \lambda_2}{\lambda_1 + \lambda_2 + \epsilon}$$
  Odak dışı bulanıklıkta ve rastgele çok yönlü el titremesinde gradyanlar her yönde zayıfladığı için belirgin bir küresel yönelim tepe noktası oluşmazken, kasıtlı panning veya hızlı yatay araç/spor çekimlerinde arka plan bloklarının yönelim histogramı dar bir açı aralığında keskin bir tepe (yüksek dairesel/eksenel anizotropi) gösterir.
- **Hareket vs. Odak Dışı Bulanıklık Ayrımı:** Su, Lu ve Tan (ACM MM 2011), tekil değer (singular value) bilgisi ve alfa kanalı dairesellik kısıtları kullanarak herhangi bir deblurring veya çekirdek kestirimi yapmadan bölgeleri hareket bulanıklığı ve odak dışı bulanıklık olarak sınıflandırmıştır. Kim, Son, Park, Cho ve Lee (Pacific Graphics / *Computer Graphics Forum*, 2018) ise her iki bulanıklık türünü aynı sahnede barındıran karma veri setiyle derin bağlamsal öznitelikler kullanarak doku içermeyen homojen bölgelerde dahi hareket ve odak dışı bulanıklığı ayırt etmiştir.
- **Çoklu Kare (Burst) Birikimi ile Sarsıntının Doğası:** Delbracio ve Sapiro (*IEEE TIP*, 2015 — *Fourier Burst Accumulation*), el titremesinin rastgele doğası gereği bir seri çekimdeki her karenin farklı biçimde bulanıklaştığını göstermiştir. Bu bulgu, burst gruplarında tek bir kötü karenin tüm anı çöpe atmaması gerektiğini doğrular.

### 1.2 Standart Kıyaslama Veri Setleri (Benchmarks)

| Veri Seti | Yazar & Yıl | Boyut (Eğitim / Doğrulama / Test) | Üretim Yöntemi | Kapsam ve Önemi |
| :--- | :--- | :--- | :--- | :--- |
| **Köhler et al.** | Köhler et al. (2012) | 4 keskin + 48 bulanık | 6D kamera hareket yörüngesi kaydı | Sentetik/kontrollü uzay-değişken kamera sarsıntısı referansı. |
| **GoPro** | Nah et al. (CVPR 2017) | 3.214 çift (2.103 / 0 / 1.111) | GoPro Hero4 Black @ 240 fps ardışık kare integrasyonu | Dinamik sahnelerde kamera sarsıntısı + nesne hareketi için temel kıyaslama. |
| **HIDE** | Shen et al. (ICCV 2019) | 8.422 çift (6.397 / 0 / 2.025) | 240 fps GoPro, 11 ardışık kare ortalaması; 65.784 insan bbox | Yaya/sokak sahnelerinde **ön plan insan hareketi vs. arka plan** ayrımı için kritik. |
| **RealBlur-R / RealBlur-J** | Rim et al. (ECCV 2020) | 4.738 çift, 232 sahne (3.758 / 0 / 980) | Çift kameralı eşzamanlı kısa/uzun pozlama (RAW & JPEG ISP) | Gerçek düşük ışık kamera sarsıntısı ve ISP gürültüsü; sentetik veri açığını kapatır. |
| **RSBlur / ReLoBlur** | Rim et al. (2022) / Li et al. (2023) | RSBlur: 13.358; ReLoBlur: 2.405 | Gerçek uzun/kısa pozlama çiftleri | Yüksek çözünürlüklü gerçek hareket ve yerel nesne bulanıklığı kıyaslamaları. |

### 1.3 Neden `blur_laplacian_threshold` Panning ve Aksiyon Karelerini Yanlış Sınıflandırıyor?

`compute_laplacian_sharpness` (L35–53, `src/contact_sheet.py`) izotropik ayrık Laplacian operatörünü (`[-4, 1, 1, 1, 1]`) tüm iç %80 alana uygular ve **tek bir global varyans** döndürür.
- Bir sporcuyu veya koşan çocuğu takip eden **panning** çekiminde, görüntünün %70–85'ini kaplayan arka plan yatay hareket bulanıklığı yüzünden düşük Laplacian tepkisi verir; özne üzerindeki yüksek frekanslar ortalama/varyans içinde seyrelir ve skor `28.0` eşiğinin altına düşebilir.
- Benzer şekilde, `w512-h512-no` küçük resimleri (thumbnail) üzerinde çalışırken yüksek frekanslar zaten JPEG + downsampling ile zayıflamıştır; yönlü hareketin bıraktığı tek eksenli kenar enerjisi izotropik Laplacian'da yeterince ağırlık kazanamaz.

---

## 2. Tahribatsız (Non-Destructive) Bulanıklık ve Keskinlik Yerelleştirmesi

### 2.1 Literatür ve Teknik Bulgular

Fotoğraf arşivi düzenleme (triage ve albümleme) sistemlerinde **üretken veya kör deblurring (deep deblurring)** modellerini ön işleme olarak çalıştırmak iki nedenle sakıncalıdır: (1) MIMOU-Net+, NAFNet veya Restormer gibi modeller yüksek GPU maliyeti gerektirir ve (2) aşırı bulanık bölgelerde var olmayan yüz/metin detayları **halüsinasyon** üreterek orijinal anı bütünlüğünü bozar. Bunun yerine literatür, görüntüyü değiştirmeden **yerel keskinlik haritası (sharpness/blur map)** çıkaran **tahribatsız (non-destructive)** yöntemlere odaklanır.

#### A. Blok / Yama Bazlı Frekans, Gradyan ve Doku Yöntemleri
- **Ayırt Edici Bulanıklık Öznitelikleri (Shi, Xu & Jia — CVPR 2014):** CUHK 1.000 görüntülük kısmi bulanıklık veri setini tanıtan bu çalışma, keskin ve bulanık yamaları ayırmak için (i) gradyan dağılımının basıklığını (kurtosis), (ii) yerel yamalarda log-güç spektrumunun ortalamasını ($\sum_\omega \log J(\omega)$) ve (iii) yerel filtre tepkilerini birleştirmiştir.
- **HiFST — Çok Ölçekli Gradyan DCT ve Yerel Entropi Ağırlıklandırması (Golestaneh & Karam — CVPR 2017):** HiFST, birden fazla ölçekte gradyan büyüklüklerinin yüksek frekanslı Ayrık Kosinüs Dönüşümü (DCT) katsayılarını sıralayıp birleştirir ($T_{i,j}$). Ardından $k \times k$ (`k=7`) komşulukta yerel entropi haritası ($\omega_{i,j}$) hesaplayarak bulanıklık haritasını $D = T \circ \omega$ şeklinde **belirgin (salient) yapılara göre ağırlıklandırır** ve kamera odak noktası haritasını (camera focus points map) çıkarır. HiFST, bulanıklık türünden (defocus veya motion) ve kamera ayarlarından bağımsız çalışır.
- **LBP Tabanlı Odak Dışı Segmentasyonu (Yi & Eramian — *IEEE TIP*, 2016):** Keskin yerel yamaların bulanık yamalara göre belirli dönüşe değişmez tekdüze Yerel İkili Örüntülere (rotation-invariant uniform LBP, $LBP_{8,1}^{riu2}$) çok daha yüksek oranda sahip olduğu gözlemine dayanır ($m_{LBP} \in [0, 1]$). Monotonik aydınlatma değişimlerine dayanıklıdır ve klasik yöntemlere kıyasla çok yüksek hız avantajı sunar.
- **Yerel Yama Rankı ve Ters Dağılımlı Bulanıklıklar:** Xu, Quan ve Ji (ICCV 2017) yerel gradyan yamalarının maksimum rankı ile bulanıklık miktarını ilişkilendirmiştir. Daha yakın dönemli HER-Net (*Complex & Intelligent Systems*, 2023) ise ön planın bulanık, arka planın net olduğu **"ters dağılımlı bulanıklık" (inversely-distributed blur)** vakalarını ve dokulu arka plan yanılsamalarını ele almıştır.

#### B. Belirginlik (Saliency) Ağırlıklı Keskinlik Puanlaması
İnsan görsel sistemi (HVS), bir fotoğrafın keskinliğini tüm piksellerin ortalamasına göre değil, **görsel olarak belirgin (salient) ön plan nesnelerinin** keskinliğine göre yargılar:
- **SBIBLE (Discrete Orthogonal Moments + SDSP Saliency):** Keskin ön plan + bulanık arka plan (bokeh) içeren fotoğrafların insan yargısında "keskin" kabul edildiğini vurgulayarak, blok bazlı keskinlik/enerji oranlarını **SDSP (Saliency Detection by Simple Priors)** haritasından elde edilen ağırlıklarla ($\tilde{W}_{ij}$) çarpar:
  $$\text{SBIBLE} = \frac{\sum_{i,j} \tilde{W}_{ij} \cdot E_{ij}}{\sum_{i,j} \tilde{W}_{ij} \cdot \sigma_{ij}^2}$$
- **GPSQ (*JVCI*, 2017):** Uzamsal alandan Gradyan Büyüklüğü (GM) ve spektral alandan Faz Uyumluluğu (Phase Congruency — PC) özniteliklerini çıkarıp yerel yapıyı görsel belirginlik (saliency) haritasıyla ağırlıklandırarak tek bir öznel-tutarlı kalite skoru üretir.
- **SRD + BISA Hibrit Çerçevesi (Liu et al. — *Sensors*, 2021):** 3 farklı Belirgin Bölge Tespiti (SRD) yöntemi ile 10 Kör Görüntü Keskinlik Değerlendirme (BISA) modelini birleştirmiş; özellikle **SORBD** (Saliency Optimization from Robust Background Detection) ile seçilen belirgin bölgelerin yalnızca merkez kırpımına (center crop) göre tutarlı biçimde daha doğru keskinlik tahmini sağladığını kanıtlamıştır.

### 2.2 Sığ Alan Derinliği ve Hareketli Özne İçin Yerelleştirme Stratejisi

Mevcut `compute_laplacian_sharpness` fonksiyonunun `64px` üzeri görsellerde uyguladığı `inner 80%` kırpımı, köşe/kenar vinyetini ve çerçeve sınırlarını dışlamak için yararlıdır ancak **merkez dışı (rule-of-thirds)** yerleştirilmiş keskin bir özneyi veya geniş bokeh arka planlı bir portreyi kurtaramaz.
- Görüntüyü $G \times G$ (ör. `4×4` veya `8×8`) ızgara bloklarına bölüp her blokta hem Laplacian varyansını hem de yüksek-frekans enerji / yerel kontrastı hesaplamak, ardından **en keskin üst %20–25 blokların (top-k% pooling)** veya **belirginlik (saliency) ağırlıklı blokların** skorunu kullanmak:
  - Tüm kadrajı bulanık gerçek bir kamera sarsıntısı çekiminde top-k bloklar bile düşük kalır (`blurry` doğru yakalanır).
  - Sığ alan derinlikli portrede veya panning çekiminde öznenin bulunduğu bloklar yüksek skoru korur ve yanlış `"blurry"` etiketlemesi engellenir.

---

## 3. Çıkarılan Video Kareleri / Live Photo Durgunları ile Bitişik Burst Fotoğrafları Arasında Çapraz-Modlu Uzay-Zamansal Tekilleştirme

### 3.1 Literatür ve Endüstri Mühendisliği Bulguları

Modern mobil fotoğrafçılıkta "tek bir an" kavramı artık tek bir dosya formatıyla sınırlı değildir:

- **Google Motion Photos & Top Shot (Google AI Blog, 2018):**
  - Pixel 2 ile tanıtılan **Motion Photo**, tam çözünürlüklü bir JPEG dosyasının sonuna XMP meta verisiyle işaretlenmiş ~3 saniyelik bir MP4 video akışı gömer; jiroskop ve OIS sensör verilerini optik akışla birleştirerek arka planı stabilize eder ve ön plan/arka plan paralaksını ayırır.
  - Pixel 3 **Top Shot**, deklanşör basımının ±1.5 saniye çevresinde **90 kareye kadar** analiz yapar; yüz/gülümseme puanı, düşük çözünürlüklü optik akış tabanlı **özne hareket belirginliği (subject motion saliency)**, jiroskop/OIS + pozlama süresi tabanlı **küresel hareket bulanıklığı skoru** ve 3A (AE/AF/AWB) puanlarını kullanarak en iyi alternatif kareleri HDR+ olarak Motion Photo içine kaydeder.
- **Apple Live Photos:** Genellikle eşleşen bir `ContentIdentifier` meta verisi taşıyan `.HEIC`/`.JPG` durgun görüntü ve `.MOV` kısa video çiftinden oluşur. Kullanıcı aynı sahnede hem Live Photo/video çekip hem de normal fotoğraf/burst çektiğinde, kütüphanede milisaniyeler veya birkaç saniye arayla neredeyse özdeş iki medya öğesi oluşur.

#### Algısal Özetleme (Perceptual Hashing) Sınırları ve Video Uzantıları
- **dHash vs. pHash vs. PDQ (Sharma et al. — *JVCI*, 2024; Ofcom, 2022):** 2 milyon görsel ve 9 varyasyon üzerinde yapılan kapsamlı kıyaslamada **`dHash`** en düşük hesaplama süresine sahipken **`PDQ`** (Meta tarafından açık kaynaklaştırılan 256-bit DCT tabanlı özet + `quality` skoru) dönüşümlere karşı **en yüksek dayanıklılığı** göstermiştir. Düz/özelliksiz karelerde PDQ'nun ürettiği `quality` metriği yanlış eşleşmeleri (hash collision) bastırır.
- **Video Özetleme — TMK+PDQF ve vPDQ (Meta, 2019; Tech Coalition *PHVSpec*, 2025):**
  - **TMK+PDQF** (Temporal Match Kernel + kayan noktalı 16×16 PDQ), kare özetlerini zaman ekseninde Fourier dönüşümüyle birleştirerek 256 öznitelikli Katman-1 ve 65.536 öznitelikli Katman-2 imzası üretir.
  - **vPDQ**, videoyu belirli aralıklarla karelere böler, her kareye PDQ + kalite toleransı uygular ve kare eşleşme yüzdesiyle karar verir.
  - **AWS Media Blog (2021)**, iki video akışı karşılaştırılırken siyah/boş karelerin yanlış pozitif üretmemesi için **kayan pencere (sliding window)** ve bulanık eşleşme oranı (ör. 4 karelik pencerede %70–75 eşleşme) kullanıldığını göstermiştir.

#### Neden Çapraz-Modlu (Video Karesi ↔ Burst Fotoğrafı) Eşleşmede Klasik dHash Yetersiz Kalır?
Bir video akışından çıkarılan anahtar kare (keyframe) ile aynı saniyelerde çekilmiş bir burst fotoğrafı arasında dört sistematik fark bulunur:
1. **En-Boy Oranı ve Görüş Alanı (Aspect Ratio / FoV):** Video genellikle `16:9` kırpılmış (ve elektronik görüntü sabitleme — EIS nedeniyle %5–15 daraltılmış) iken, fotoğraf `4:3` sensör tam kadrajıdır. `dHash` görüntüyü doğrudan `9×8` boyutuna ezdiği için en-boy oranı ve EIS kırpması bitlerin %15–30'unu kaydırarak `burst_hamming_threshold: 5` sınırını aşar.
2. **Kodek ve Dinamik Aralık Farkı:** Video H.264/HEVC 8-bit sıkıştırma ve hareket bulanıklığı taşırken, fotoğraf çoklu-kare HDR+ ton eşlemesi (tone mapping) içerir.
3. **Zaman Kayması:** Video başlangıcı/anahtar karesi ile fotoğrafın `taken_at_ms` değeri arasında saat yuvarlama veya deklanşör gecikmesi nedeniyle ±1–5 saniyelik farklar olabilir.

#### Modern İki Aşamalı Kaskad ve Uzay-Zamansal Eşleştirme
- **pHash → CLIP / DINOv2 Sıfır-Eğitim Kaskadı (Haq — SSRN, 2025):** Airbnb Duplicate-Image kıyaslamasında tek aşamalı hash yöntemlerinin ağır kırpma (heavy crop) altında başarısız olduğu, buna karşın hızlı bir algısal/zamansal aday filtresi ardından **CLIP** (veya **DINO / GeM**) gömümleriyle yeniden sıralama yapan iki aşamalı kaskadın hem düşük gecikmeyi hem de yüksek geri çağırmayı (recall) yakaladığı gösterilmiştir.
- **MLT-Dedup (KDD 2026 / arXiv:2606.12215):** Çok Düzeyli Video Kodlayıcı (ML-VE) ile seyrek klip düzeyi ve ince taneli kare düzeyi gömümleri birleştirir; aday çiftlerde **DiF-SiM** uzay-zamansal eşleştirme modülüyle tekrarlanan zaman segmentlerini konumlandırarak %90 kesinlikte tekrar oranını %91 azaltır.
- **Zamansal Ağ Akışı (TNP — SMU):** Anahtar karelerden biri hareket bulanıklığına uğradığında yerel nokta öznitelikleri (SIFT/ORB) düşse bile, komşu karelerle zamansal tutarlılığı koruyan sekans hizalama yaklaşımları geri çağırmayı %9,7 artırmıştır.
- **Derin Metrik Öğrenme (Kordopatis-Zilos et al. — ICCVW 2017):** Ara CNN katman öznitelikleri ve üçlü kayıp (triplet loss) ile farklı sıkıştırma/kırpma altındaki video-görüntü çiftlerini ortak bir gömme uzayına taşır.

---

## 4. Mevcut Kod Tabanımızla Bağlantı

Mevcut Google Photos AI Organizer mimarisinde bu üç konunun doğrudan temas ettiği noktalar şunlardır:

| Bileşen / Dosya | Mevcut Davranış | Tespit Edilen Kısıt / Boşluk |
| :--- | :--- | :--- |
| `src/contact_sheet.py` → `compute_laplacian_sharpness` (L35–53) | İç %80 kırpım üzerinde tekil global 3×3 Laplacian varyansı döndürür. | Yönlü panning / aksiyon bulanıklığını el titremesinden ayıramaz; sığ alan derinlikli (bokeh) portrelerde keskin özne arka plan yüzünden cezalandırılır. |
| `src/vision_analyzer.py` (L238–257) & `config.yaml` (`blur_laplacian_threshold: 28.0`) | `not is_video and not is_favorite` ise `sharpness < 28.0` olan tüm öğeleri `("blurry", "blur_prefilter", 0.95)` olarak eler. | Spor, koşan çocuk/evcil hayvan veya yaratıcı panning kareleri yanlışlıkla `"blurry"` albümüne düşebilir; VLM'e hiç ulaşamaz. |
| `src/contact_sheet.py` → `assign_burst_groups` (L77–160) & `config.yaml` (`burst_hamming_threshold: 5`, `burst_max_gap_seconds: 180`) | Yalnızca 64-bit `dHash` Hamming mesafesi `<= 5` ve `<= 180 sn` zaman penceresiyle fotoğrafları gruplar. | `16:9` EIS'li video anahtar kareleri ile `4:3` HDR+ burst fotoğrafları arasındaki en-boy oranı ve kırpma farkında `dHash` eşleşmesi kırılır. |
| `config.yaml` (`skip_videos: true`) & `src/auth_and_scraper.py` | Videolar tarama/analiz dışında tutulur; ancak ileride video anahtar kareleri veya Motion Photo / Live Photo eşleştirmesi açıldığında çapraz-modlu tekilleştirme mekanizması yoktur. | Aynı anı paylaşan video durgun karesi + burst fotoğrafı albümde iki ayrı öğe olarak kalır. |

---

## 5. P0 / P1 / P2 Uygulama Önerileri

### P0 — Hızlı Kazanımlar (Sıfır Yeni Model Bağımlılığı, Mevcut NumPy/PIL Yığını ile)
1. **Blok-Bazlı ve Merkez/Top-k% Ağırlıklı Keskinlik (`compute_laplacian_sharpness` Güncellemesi):**
   - İç %80 alanı tek bir skaler varyansa indirgemek yerine `4×4` (16 blok) ızgaraya bölün.
   - Her blok için Laplacian varyansı ($V_b$) hesaplayın.
   - Küresel skor olarak `max(global_var, percentile_75(V_b))` veya en keskin üst %25 blokların ortalamasını (`top_k_mean`) kullanın; böylece arka planın %70'i bokeh olan bir portrede keskin özne `28.0` eşiğinin üzerinde kalır.
2. **Hafif Yönlü Anizotropi Koruması (Gradient Orientation / Yapı Tensörü):**
   - `sharpness < blur_laplacian_threshold` (ör. `15.0 <= sharpness < 28.0`) sınır bölgesindeki kareler için Sobel/merkezi fark gradyanlarından $2 \times 2$ yapı tensörü tutarlılığı $C = (\lambda_1 - \lambda_2) / (\lambda_1 + \lambda_2 + \epsilon)$ ve baskın yönelim histogramı tepe oranı hesaplayın.
   - Yüksek yönlü tutarlılık + bölgesel keskin tepe saptanırsa öğeyi doğrudan `"blurry"` yapmak yerine `"needs_vlm"` (belirsiz) olarak VLM contact sheet'ine yönlendirin.

### P1 — Orta Vadeli İyileştirmeler (Keskinlik Yerelleştirme ve Çapraz-Modlu Aday Eşleştirme)
1. **Belirginlik (Saliency) + Çok Ölçekli Blok Keskinliği:**
   - Golestaneh & Karam (HiFST, CVPR 2017) ve SBIBLE yaklaşımından esinlenerek, hafif bir yerel kontrast/spektral artık (spectral residual) belirginlik haritası ile blok keskinliğini ağırlıklandırın (`weighted_sharpness`). Bu, özellikle hareketli ön plan + bulanık arka plan veya tersi durumlarda `blur_laplacian_threshold` kararlılığını artırır.
2. **Merkez-Kırpımlı Çoklu Hash / PDQ ile Çapraz-Modlu Video–Burst Eşleştirme:**
   - Video anahtar kareleri (veya Motion Photo/Live Photo MP4'ünden çıkarılan kareler) ile bitişik burst fotoğraflarını (`|Δt| <= 10–15 sn`) karşılaştırırken, `16:9` vs. `4:3` kırpma farkını ortadan kaldırmak için her iki öğenin **merkezi ortak kare/daire kırpımı (center square crop)** üzerinden `pHash` / `PDQ` özeti çıkarın.
   - Video karesinde PDQ `quality` skoru düşükse (karanlık/hareketli geçiş karesi) tek kare yerine ±1 saniyedeki komşu anahtar karelerden en yüksek `sharpness` değerine sahip kareyi karşılaştırın.

### P2 — Uzun Vadeli Mimari (Gömme Tabanlı Kaskad ve Video/Motion Photo Birleştirme)
1. **İki Aşamalı `Zaman Penceresi + Gömme` Çapraz-Modlu Tekilleştirme Kaskadı:**
   - Haq (2025) ve MLT-Dedup (2026) mimarisine paralel olarak:
     - **Aşama 1 (Kaba Aday):** `|Δt| <= 15 sn` (veya aynı `burst_max_gap_seconds` + coğrafi yakınlık) penceresindeki video anahtar kareleri ile burst fotoğraflarını eşleştir.
     - **Aşama 2 (İnce Doğrulama):** Mevcut gömme altyapısındaki (`gemini-embedding-001` veya yerel CLIP/DINOv2) kosinüs benzerliği + yerel keskinlik karşılaştırması ile tam fotoğrafın (HDR+) mı yoksa video karesinin mi albüm temsilcisi (`is_burst_rep`) olacağına karar ver; yüksek kaliteli durgun fotoğrafı koruyup mükerrer video karesini veya alt-kareyi birleştir.
2. **Motion Photo / Live Photo Meta Veri Farkındalığı:**
   - GCamera `MotionPhoto` / `MicroVideo` XMP etiketleri veya Apple `ContentIdentifier` eşleşmesi tespit edildiğinde, gömülü video akışı ile ana JPEG/HEIC dosyasını en baştan tek bir mantıksal medya birimi olarak bağlayıp albümde çift giriş oluşmasını önleyin.

---

## Kaynaklar ve Referanslar

| # | Başlık / Çalışma | Yazar / Kurum (Yıl) | Konu Alanı | URL |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Deep Multi-Scale Convolutional Neural Network for Dynamic Scene Deblurring (GoPro Dataset) | Nah, Kim & Lee (CVPR 2017) | Hareket Bulanıklığı / Veri Seti | https://openaccess.thecvf.com/content_cvpr_2017/papers/Nah_Deep_Multi-Scale_Convolutional_CVPR_2017_paper.pdf |
| 2 | Human-Aware Motion Deblurring (HIDE Dataset) | Shen et al. (ICCV 2019) | Ön Plan İnsan Hareketi / Veri Seti | https://openaccess.thecvf.com/content_ICCV_2019/html/Shen_Human-Aware_Motion_Deblurring_ICCV_2019_paper.html |
| 3 | Real-World Blur Dataset for Learning and Benchmarking Deblurring Algorithms (RealBlur) | Rim et al. (ECCV 2020) | Gerçek Dünya Bulanıklık Veri Seti | https://www.ecva.net/papers/eccv_2020/papers_ECCV/papers/123700188.pdf |
| 4 | Deep Learning in Motion Deblurring: Current Status, Benchmarks and Future Prospects | arXiv Survey (2024) | Kıyaslama Taraması (GoPro, HIDE, RealBlur, RsBlur) | https://arxiv.org/html/2401.05055v2 |
| 5 | Blur Kernel Estimation using the Radon Transform | Cho, Paris, Horn & Freeman (CVPR 2011) | Radon Dönüşümü / Yönlü PSF | https://people.csail.mit.edu/sparis/publi/2011/cvpr_radon/Cho_11_Blur_Kernel_Estimation.pdf |
| 6 | Improved estimation of motion blur parameters for restoration from a single image | PLOS One (2020) | Frekans Spektrumu Radon Açı Kestirimi | https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0238259 |
| 7 | Feature-Level Reliability of Directional-Kernel Richardson–Lucy Deblurring Under Kernel-Length and Direction Controls | Ku, Xue & Liang (*Sensors*, 2026) | Fourier–Radon 1° Anizotropi | https://pmc.ncbi.nlm.nih.gov/articles/PMC13517317 |
| 8 | Space-Variant Single-Image Blind Deconvolution for Removing Camera Shake | Harmeling, Hirsch & Schölkopf (NeurIPS 2010) | Kamera Sarsıntısı Taksonomisi | https://papers.nips.cc/paper_files/paper/2010/file/7f5d04d189dfb634e6a85bb9d9adf21e-Paper.pdf |
| 9 | Fourier Burst Accumulation | Delbracio & Sapiro (*IEEE TIP*, 2015) | Çoklu Kare / Sarsıntı Doğası | http://ieeexplore.ieee.org/document/7120097 |
| 10 | Defocus and Motion Blur Detection with Deep Contextual Features | Kim et al. (Pacific Graphics / CGF 2018) | Hareket vs. Defocus Ayrımı | https://cg.postech.ac.kr/papers/Kim2018Defocus.pdf |
| 11 | Spatially-Varying Blur Detection Based on Multiscale Fused and Sorted Transform Coefficients of Gradient Magnitudes (HiFST) | Golestaneh & Karam (CVPR 2017) | Yerel Keskinlik / Entropi Ağırlığı | https://openaccess.thecvf.com/content_cvpr_2017/papers/Golestaneh_Spatially-Varying_Blur_Detection_CVPR_2017_paper.pdf |
| 12 | Discriminative Blur Detection Features | Shi, Xu & Jia (CVPR 2014) | Gradyan Kurtosis & Güç Spektrumu | https://openaccess.thecvf.com/content_cvpr_2014/papers/Shi_Discriminative_Blur_Detection_2014_CVPR_paper.pdf |
| 13 | LBP-Based Segmentation of Defocus Blur | Yi & Eramian (*IEEE TIP*, 2016) | LBP Tabanlı Keskinlik Segmentasyonu | https://www.cs.usask.ca/faculty/eramian/defocusseg/defocusSeg.pdf |
| 14 | Blurred image region detection and classification | Su, Lu & Tan (ACM MM 2011) | Tekil Değer & Bulanıklık Sınıflandırma | https://dl.acm.org/doi/abs/10.1145/2072298.2072024 |
| 15 | Estimating Defocus Blur via Rank of Local Patches | Xu, Quan & Ji (ICCV 2017) | Yerel Yama Rankı ile Defocus | https://openaccess.thecvf.com/content_ICCV_2017/papers/Xu_Estimating_Defocus_Blur_ICCV_2017_paper.pdf |
| 16 | No-Reference Image Blur Assessment Based on Discrete Orthogonal Moments (SBIBLE) | NTU / IEEE | Saliency Ağırlıklı Blok Keskinliği | https://www.ntu.edu.sg/media/docs/librariesprovider106/publications/image-processing/no-reference-image-blur-assessment-based-on-discrete-orthogonal-moments.pdf?sfvrsn=f4c2987d_2 |
| 17 | Salient Region Guided Blind Image Sharpness Assessment | Liu et al. (*Sensors*, 2021) | SRD + BISA / SORBD Saliency | https://pmc.ncbi.nlm.nih.gov/articles/PMC8229120 |
| 18 | Quality assessment for real out-of-focus blurred images (GPSQ) | *JVCI* (2017) | GM + PC + Saliency Kalite Modeli | https://www.sciencedirect.com/science/article/abs/pii/S1047320317300676 |
| 19 | Efficient image blur detection via hierarchical edge guidance and region complementation (HER-Net) | *Complex & Intelligent Systems* (2023) | Ters Dağılımlı Bulanıklık Tespiti | https://link.springer.com/article/10.1007/s40747-023-01093-5 |
| 20 | Top Shot on Pixel 3 | Google Research Blog (2018) | Motion Photo & Burst Kare Seçimi | https://www.research.google/blog/top-shot-on-pixel-3/ |
| 21 | Behind the Motion Photos Technology in Pixel 2 | Google Research Blog (2018) | JPEG+MP4 Motion Photo Mimarisi | https://www.research.google/blog/behind-the-motion-photos-technology-in-pixel-2 |
| 22 | Open-Sourcing Photo- and Video-Matching Technology (PDQ & TMK+PDQF) | Meta / Facebook (2019) | Fotoğraf & Video Algısal Özetleme | https://about.fb.com/news/2019/08/open-source-photo-video-matching |
| 23 | PHVSpec: A Benchmark-based Analysis of Perceptual Hash Systems for Videos | Tech Coalition (2025) | TMK+PDQF & vPDQ Kıyaslaması | https://technologycoalition.org/wp-content/uploads/Tech-Coalition-Video-Hash-Benchmark-Paper.pdf |
| 24 | Distance distributions and runtime analysis of perceptual hashing algorithms | Sharma et al. (*JVCI*, 2024) | dHash / pHash / PDQ Hız ve Dayanıklılık | https://www.sciencedirect.com/science/article/abs/pii/S1047320324002669 |
| 25 | Overview of Perceptual Hashing Technology | Ofcom (2022) | dHash, pHash, PDQ, NeuralHash | https://www.ofcom.org.uk/siteassets/resources/documents/research-and-data/online-research/other/perceptual-hashing-technology.pdf?v=328806 |
| 26 | Automatically compare two videos to find common content | AWS Media Blog (2021) | Kayan Pencere Bulanık Eşleştirme | https://aws.amazon.com/blogs/media/automatically-compare-two-videos-to-find-common-content/ |
| 27 | Fast Near-Duplicate Image Retrieval with Zero-Training Cascades: pHash → CLIP vs ANN Frontiers | Haq (SSRN, 2025) | pHash → CLIP Kaskadı | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5407584 |
| 28 | MLT-Dedup: Efficient Large-Scale Online Video Deduplication via Multi-Level Representations and Spatial-Temporal Matching | KDD / arXiv (2026) | Çok Düzeyli Uzay-Zamansal Tekilleştirme | https://arxiv.org/html/2606.12215 |
| 29 | Near-Duplicate Video Retrieval With Deep Metric Learning | Kordopatis-Zilos et al. (ICCVW 2017) | Derin Metrik Öğrenme ile NDVR | https://openaccess.thecvf.com/content_ICCV_2017_workshops/papers/w5/Kordopatis-Zilos_Near-Duplicate_Video_Retrieval_ICCV_2017_paper.pdf |
| 30 | Scalable detection of partial near-duplicate videos by visual-temporal consistency | SMU Research | Zamansal Ağ Akışı (TNP) | https://ink.library.smu.edu.sg/cgi/viewcontent.cgi?article=7533&context=sis_research |
