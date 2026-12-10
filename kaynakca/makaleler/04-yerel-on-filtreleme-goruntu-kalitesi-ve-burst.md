# 04 — Yerel Ön Filtreleme, Görüntü Kalitesi, Burst Gruplama ve Hafif Sınıflandırma

> **Kapsam:** Google Photos AI Organizer hattında (pipeline) bulut tabanlı Vision-Language Model (VLM) çağrılarını ve token maliyetini azaltmak, gürültü (ekran görüntüsü, bulanık çekim, fiş/belge, meme) öğelerini sıfır veya milisaniye düzeyinde yerel hesaplamayla ayrıştırmak ve seri çekim (burst) gruplarından en kaliteli temsilci kareyi seçmek için akademik literatür ve üretim kıyaslamalarına dayalı teknik referans dokümanı.

---

## Yönetici Özeti ve Mimari Bağlam

Kişisel fotoğraf arşivlerinde (özellikle 10.000+ öğeli kütüphanelerde) öğelerin %25–45'i ya yakın-kopya seri çekimlerden (burst), ya odak dışı/hareket bulanıklı karelerden ya da anı değeri düşük ekran görüntüsü, fiş, belge ve mesajlaşma görsellerinden oluşur. Bu öğelerin tamamını VLM (ör. Gemini Vision) contact sheet'lerine göndermek hem API maliyetini şişirir hem de kümeleme (clustering) aşamasında anlamsal gürültü yaratır.

Mevcut kod tabanımız (`src/contact_sheet.py`, `src/metadata_utils.py`, `src/vision_analyzer.py`, `src/config.py`, `src/auth_and_scraper.py`) halihazırda güçlü bir **sıfır-token yerel ön filtreleme** çekirdeğine sahiptir:

- **Burst gruplama:** 64-bit `dHash` + Hamming mesafesi (`max_distance=5`) + zaman penceresi (`max_time_gap_seconds=180.0`) ve temsilci seçiminde favori + Laplacian keskinlik sıralaması (`assign_burst_groups`).
- **Bulanıklık ön filtresi:** İç %80 kırpılmış gri tonlamalı görüntüde 3×3 ayrık Laplacian varyansı (`compute_laplacian_sharpness`, varsayılan eşik `blur_laplacian_threshold=28.0`).
- **Ekran görüntüsü ön filtresi:** Çok dilli dosya adı regex'i (`is_unambiguous_screenshot_filename`), sunucu indeksi ipuçları ve en-boy oranı (`2.04 <= aspect <= 2.42`) + komşu piksel düzlüğü oranı (`compute_ui_flatness_ratio`, varsayılan eşik `0.22`, PNG için `0.15`).

Aşağıdaki beş bölümde bu yerel hattın her bir bileşeni güncel akademik literatür ve CPU kıyaslamalarıyla derinlemesine incelenmekte, mevcut kod tabanıyla doğrudan eşleştirilmekte ve kademeli (tiered) geliştirme yol haritası sunulmaktadır.

---

## 1. Algısal Özetleme (Perceptual Hashing) Karşılaştırması: dHash, pHash, wHash, SSIM ve PDQ

### 1.1 Literatür ve Teknik Bulgular

Algısal özetleme (perceptual hashing), kriptografik özetlerin (SHA-256) aksine görsel olarak benzer iki görüntünün özet bit dizilerinin de birbirine yakın (düşük Hamming mesafesi) olmasını amaçlar. Burst (seri çekim) ve yakın-kopya (near-duplicate) tespitinde başlıca beş yaklaşım öne çıkar:

1. **dHash (Difference Hash):** Görüntü `9×8` (veya `N+1 × N`) gri tonlamaya küçültülür; her piksel sağındaki komşusuyla karşılaştırılarak 64 bitlik yatay gradyan işareti üretilir.
   - **Güçlü yanları:** En hızlı algoritmadır (çoğu zaman `< 1 ms` CPU süresi); doğrusal parlaklık/kontrast değişimlerine ve JPEG yeniden sıkıştırmaya karşı doğal olarak dayanıklıdır.
   - **Zayıf yanları:** Küçük kırpmalara (cropping), 1–2°'den büyük döndürmelere, kadraj kaymalarına (el titremesiyle sahnenin yatay kayması) ve yatay çevirmelere (flip) karşı kırılgandır.
2. **pHash (Perceptual DCT Hash):** Görüntü `32×32` gri tonlamaya indirgenir, 2B Ayrık Kosinüs Dönüşümü (2D-DCT) uygulanır ve DC bileşeni hariç sol üst `8×8` düşük frekans katsayısı medyan değere göre ikilileştirilir (64 bit).
   - **Güçlü yanları:** Frekans uzayında çalıştığı için yeniden boyutlandırma, yüksek JPEG sıkıştırması, hafif bulanıklık, renk/gama düzeltmeleri ve hafif el titremesi kaynaklı mikro kaymalara karşı `dHash`'ten belirgin biçimde daha kararlıdır. Geleneksel benzerlik eşiği 64 bitte Hamming mesafesi `<= 10` olarak kullanılır.
   - **Zayıf yanları:** DCT maliyeti nedeniyle `dHash`'ten ~2–3× daha yavaştır (ancak 512×512 bir görselde yine ~1–3 ms mertebesindedir); büyük kırpmalarda ve ayna çevirmede (mirror) başarımı düşer.
3. **wHash (Wavelet Hash):** DCT yerine 2B Ayrık Dalgacık Dönüşümü (Haar veya Daubechies DWT) kullanır.
   - **Bulgular:** 2025/2026 dönemli karşılaştırmalı tekilleştirme çalışmalarında (MDPI *Electronics*, 2026) `wHash`'in hem uzamsal hem frekans bilgisini koruyarak bulanıklık, filtreleme ve küçük döndürmelere karşı `aHash` ve `dHash`'e göre daha dengeli bir dayanıklılık-hız profili sunduğu gösterilmiştir.
4. **Meta PDQ (Perceptual Difference / DCT + Quality Hash):** Meta (Facebook) tarafından ThreatExchange kapsamında açık kaynaklaştırılan 256-bitlik algısal özet algoritmasıdır. İki geçişli Jarosz kutu filtresi ile `64×64` ölçekleme sonrası `16×16` 2B-DCT uygular ve her görsel için bir **kalite skoru (`quality ∈ [0, 100]`)** üretir.
   - **Güçlü yanları:** 256-bit kapasitesi sayesinde büyük arşivlerde yanlış pozitif (false positive) çarpışma oranı `dHash`/`pHash`'e göre dramatik biçimde düşüktür. Ayrıca dihedral (8 farklı döndürme/çevirme) varyantlarını tek seferde üretebilir. Geleneksel eşik 256 bitte Hamming mesafesi `<= 31` (yaklaşık %12 bit farkı) şeklindedir. Ürettiği `quality` skoru, düz renkli/düşük gradyanlı görsellerde (ör. karanlık kareler veya boş ekranlar) hash güvenilirliğinin düştüğünü doğrudan bildirir.
   - **Zayıf yanları:** Kırpma (özellikle %15+ kenar kırpması) durumunda klasik DCT tabanlı tüm yöntemler gibi mesafe hızla artar.
5. **SSIM (Structural Similarity Index Measure — Wang, Bovik, Sheikh & Simoncelli, IEEE TIP 2004):** Piksel hata metrikleri (MSE/PSNR) yerine parlaklık (luminance), kontrast (contrast) ve yapısal (structure) korelasyonu yerel pencerelerde ölçer (`[-1, 1]`, `1.0` özdeşlik).
   - **Rolü:** `O(N²)` çiftli karşılaştırma gerektirdiği için tek başına indeksleme (hashing) aracı değildir; ancak hash ile aday gösterilen dar bir burst çiftinde (ör. Hamming mesafesi sınırda kalan 2 kare arasında) **ikinci aşama doğrulayıcı (verification)** olarak kullanıldığında parlaklık kayması ile gerçek sahne değişimini yüksek doğrulukla ayırt eder.

#### Karşılaştırmalı Özet Tablosu

| Yöntem | Çıktı Boyutu | Tipik CPU Hızı (512px) | Parlaklık / JPEG Dayanımı | Küçük Kadraj Kayması / Kırpma | Döndürme / Çevirme | Tipik Burst Eşiği |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **dHash** | 64 bit | ~0.5–1.5 ms | Yüksek | Düşük | Düşük | `d <= 5` (sıkı) / `<= 8` |
| **pHash (DCT)** | 64 bit | ~1.5–3.5 ms | Çok Yüksek | Orta | Düşük | `d <= 8–10` |
| **wHash (Haar)** | 64 bit | ~2–5 ms | Yüksek | Orta | Orta-Düşük | `d <= 8–10` |
| **Meta PDQ** | 256 bit | ~2–5 ms (C++/Rust/Cython) | Çok Yüksek | Orta | Yüksek (dihedral ile) | `d <= 31` (kalite `>= 50`) |
| **SSIM** | Sürekli `[-1, 1]` | ~5–15 ms / çift | Çok Yüksek | Düşük (hizalama gerekir) | Düşük | `SSIM >= 0.85` |

### 1.2 Mevcut Kod Tabanımızla Bağlantı

- `src/contact_sheet.py` içinde `compute_dhash_hex(image_path, hash_size=8)` fonksiyonu `imagehash.dhash` kullanarak 64-bit (16 hex karakter) özet üretir.
- `assign_burst_groups()` fonksiyonu zaman sırasına göre kayan bir pencere (`deque`, varsayılan `max_time_gap_seconds=180.0`) tutar ve yalnızca **grup lideri (ilk gelen kare)** ile `dHash` Hamming mesafesi (`<= 5`) karşılaştırması yapar.
- Bu tasarım hız ve bellek açısından çok verimlidir (`O(N · W)`), ancak iki pratik zayıflığı vardır:
  1. **Lider-bağımlı sürüklenme (leader-only matching) ve mikro kadraj kayması:** Seri çekimde kullanıcı kamerayı hafifçe kaydırdığında veya HDR/poz değişimi olduğunda, 64-bit `dHash` mesafesi 6–10 bit aralığına çıkabilir ve aynı burst ikiye bölünebilir.
  2. **Düz/karanlık görsellerde yanlış birleştirme:** Gece çekimleri, siyah ekranlar veya tek renkli ekran görüntülerinde 64-bit `dHash` entropisi çok düşer; 180 saniye içindeki farklı iki karanlık kare yanlışlıkla aynı burst grubuna düşebilir.

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **Çift Aşamalı (Hybrid) Burst Eşleştirme (`dHash` + `pHash` veya `PDQ`):**
   - Birincil eşleştirme için `dHash` (`<= 5`) korunabilir; sınır bölgedeki adaylar (`6 <= dHash <= 10` ve `Δt <= 30 sn`) için `pHash` (`<= 8`) veya `SSIM >= 0.85` doğrulaması eklenmelidir. Bu sayede ekstra hesaplama yalnızca aday çiftlerin <%5'inde çalışır.
2. **Düşük Entropili Hash Koruması (Quality Guard):**
   - PDQ'nun `quality` metriğine benzer şekilde, 64-bit `dHash` içinde `bit_count()` aşırı uçtaysa (`< 6` veya `> 58` bit) ya da görüntünün gri tonlama standart sapması çok düşükse (`std < 12.0`), burst birleştirme için yalnızca `dHash`'e güvenilmeyip `pHash` + daha sıkı zaman penceresi (`Δt <= 15 sn`) zorunlu kılınmalıdır.
3. **Kayan Son-Üye Karşılaştırması (Single-Linkage Burst Zinciri):**
   - `assign_burst_groups` içinde yalnızca grup lideriyle değil, grubun **son eklenen karesiyle** de (sıkı bir zaman farkı, ör. `<= 10 sn` koşuluyla) karşılaştırma yapmak, yürürken veya pan yaparken çekilen ardışık burst dizilerini parçalanmaktan kurtarır.

---

## 2. Bulanıklık ve Odak Kalitesi Metrikleri (512×512 Önizlemeler Özelinde)

### 2.1 Literatür ve Teknik Bulgular

Görüntü bulanıklığı literatürde iki ana sınıfa ayrılır: optik sistem kaynaklı **odak dışı bulanıklık (defocus blur)** ve kamera/nesne hareketi kaynaklı **hareket bulanıklığı (motion blur)**. Odak ölçümü operatörlerinin en kapsamlı kıyaslaması **Pertuz, Puig & Garcia (2013, *Pattern Recognition*)** tarafından 36 farklı odak ölçüm operatörü üzerinde yapılmıştır.

1. **Laplacian Varyansı (Pech-Pacheco et al., 2000; Pertuz et al., 2013):**
   - Görüntüye 2. türev Laplacian çekirdeği uygulanıp varyansı hesaplanır: $\text{FM}_{\text{LAPV}} = \text{Var}(\nabla^2 I)$.
   - **512×512 Ölçekleme Etkisi:** Google Photos sunucusundan `=w512-h512-no` ile indirilen önizlemeler yüksek çözünürlüklü (ör. 12 MP) kaynaktan alt örneklenmiştir (downscaling). Alt örnekleme doğal olarak bir alçak geçiren filtre (low-pass) ve keskinleştirme/anti-aliasing etkisi yaratır; bu nedenle tam çözünürlükte `100+` olan tipik PyImageSearch eşiği, 512×512 önizlemelerde çok daha dar ve düşük bir aralığa (`~20–50`) sıkışır.
   - **Zayıf Yanları:** (a) **Gürültü duyarlılığı:** 2. türev operatörü olduğu için düşük ışıklı (yüksek ISO) fotoğraflardaki sensör kumlanmasını (noise) "yüksek keskinlik" sanır. (b) **Düşük dokulu / bokeh sahneler:** Sığ alan derinlikli portreler, gökyüzü, kar veya sade duvar önü çekimlerinde kadrajın büyük kısmı pürüzsüz olduğundan küresel Laplacian varyansı yanıltıcı biçimde düşük çıkar ve net bir portreyi yanlışlıkla "bulanık" etiketleyebilir.
2. **Tenengrad (Sobel Gradyan Enerjisi — Krotkov 1986; Pertuz et al., 2013):**
   - 1. türev Sobel yatay/dikey gradyanlarının kareleri toplamının ortalamasını (veya eşik üstü ortalamasını) hesaplar: $\text{FM}_{\text{TENG}} = \frac{1}{N}\sum (G_x^2 + G_y^2)$.
   - **Bulgular:** Pertuz et al. (2013) deneylerinde **Tenengrad** ve **Modified Laplacian (SML)** operatörleri, gürültü ve kontrast değişimi altında standart Laplacian varyansından belirgin biçimde daha gürbüz (robust) bulunmuştur; çünkü 1. türev yüksek frekanslı piksel gürültüsünü 2. türev kadar büyütmez.
3. **FFT Yüksek Frekans Enerjisi (De & Masilamani, 2013):**
   - 2B Hızlı Fourier Dönüşümü (2D-FFT) ile frekans spektrumu merkeze kaydırılır; düşük frekanslı merkez disk maskelenip kalan yüksek frekans bileşenlerinin büyüklük ortalaması veya oranı ölçülür.
   - **Avantajı:** Küresel odak kaybı ve yönlü hareket bulanıklığında (motion blur spektrumda karakteristik sıfır-geçiş bantları bırakır) uzamsal varyans yöntemlerine göre daha kararlı bir sinyal verir; ancak 512×512 boyutunda JPEG blok artefaktları (8×8 DCT sınırları) yapay yüksek frekans ekleyebileceğinden küçük bir Gaussian yumuşatma veya Hanning penceresi ile kullanılmalıdır.
4. **Referanssız Görüntü Kalitesi Metrikleri — BRISQUE ve NIQE:**
   - **BRISQUE (Mittal, Moorthy & Bovik, IEEE TIP 2012):** Uzamsal alanda yerel normalize parlaklık (MSCN — Mean Subtracted Contrast Normalized) katsayılarını Genelleştirilmiş Gaussian Dağılımı (GGD) ve Asimetrik GGD (AGGD) ile iki ölçekte (orijinal ve 0.5×) modelleyerek 36 boyutlu Doğal Sahne İstatistikleri (NSS) vektörü çıkarır ve önceden eğitilmiş bir SVR modeliyle kalite puanı (`0` en iyi, `100` en kötü) üretir.
   - **NIQE (Mittal, Soundararajan & Bovik, IEEE SPL 2013):** "Tamamen kör" (completely blind) bir metriktir; insan etiketli bozuk görüntülerle eğitilmez, yalnızca temiz doğal görüntülerin çok değişkenli Gaussian (MVG) modelinden olan Mahalanobis mesafesini ölçer.
   - **512×512 Önizlemelerdeki Sınırlamalar:** BRISQUE/NIQE, bulanıklığın yanı sıra JPEG sıkıştırma ve gürültüyü de tek bir "doğallık" skorunda birleştirir. Ancak (1) ekran görüntüleri, belgeler ve illüstrasyonlar "doğal sahne" olmadığından yüksek (kötü) BRISQUE/NIQE skoru alırlar; (2) 512×512 boyutunda CPU süresi ~25–80 ms olup Laplacian/Tenengrad'a (`< 2 ms`) göre 20–40× daha yavaştır. Bu nedenle tüm arşivde birincil filtre değil, **gri bölge (uncertain band) doğrulayıcısı** olarak konumlandırılmalıdır.

#### 512×512 Önizlemeler İçin Bulanıklık Metrikleri Karşılaştırması

| Metrik | Türev / Uzay | CPU Süresi (512px) | ISO Gürültüsü Dayanımı | Bokeh / Düz Arka Plan Dayanımı | 512px Önizlemede Önerilen Rol |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Laplacian Varyansı** | 2. türev (uzamsal) | ~0.8–1.5 ms | Düşük | Düşük (küresel hesapta) | Hızlı 1. aşama eleme |
| **Bölgesel (Tile) Tenengrad** | 1. türev (Sobel) | ~1.5–2.5 ms | Yüksek | **Yüksek** (en keskin %20 blok seçilirse) | Birincil bulanıklık metriği (önerilen) |
| **FFT Yüksek Frekans Oranı** | Frekans (2D-FFT) | ~4–8 ms | Orta | Orta | Hareket bulanıklığı (motion blur) teyidi |
| **BRISQUE / NIQE** | NSS (MSCN + GGD) | ~25–80 ms | Yüksek | Orta (doğal fotolarda) | Gri bölge doğrulama / kalite puanı |

### 2.2 Mevcut Kod Tabanımızla Bağlantı

- `src/contact_sheet.py` içindeki `compute_laplacian_sharpness()` fonksiyonu görüntüyü gri tonlamaya çevirir, `>= 64px` ise kenarlardan %10 kırparak **iç %80 bölgede** 3×3 Laplacian varyansını hesaplar. Bu iç %80 kırpması, kenar çerçevelerini ve vinyet etkisini dışlamak açısından doğru bir mühendislik kararıdır.
- `src/vision_analyzer.py` (satır 238–256) video ve favori olmayan öğelerde `sharpness < config.vision.blur_laplacian_threshold` (varsayılan `28.0`) koşuluyla öğeyi doğrudan `"blurry"` (`blur_prefilter`, güven `0.95`) olarak işaretler.
- **Potansiyel Yanlış Pozitif Riski:** Sığ alan derinlikli (bokeh) bir portre fotoğrafında arka planın %75'i bulanık, yalnızca yüz bölgesi (%25) jilet gibi netse, iç %80'lik tüm alanın küresel Laplacian varyansı `28.0`'ın altına düşebilir. Benzer şekilde sisli manzara veya minimalist mimari çekimler de düşük küresel varyans verebilir.

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **Blok-Tabanlı Top-K Keskinlik (Bokeh Koruması):**
   - İç %80 bölgeyi `4×4` (16 adet) ızgaraya bölüp her blokta **Tenengrad (Sobel gradyan enerjisi)** veya Laplacian varyansı hesaplayın; küresel ortalama yerine **en keskin üst %25 bloğun (top-4 tile) ortalamasını** alın. Bokeh'li bir portrede yüz blokları yüksek skor vereceği için fotoğraf korunurken, gerçekten odak dışı veya sarsılmış bir çekimde tüm 16 blok düşük kalacaktır.
2. **Gürültü Ön Yumuşatma (Gaussian Pre-Smoothing):**
   - Laplacian veya Tenengrad öncesinde `3×3` hafif bir Gaussian bulanıklaştırma (`sigma=0.6`) veya `σ_noise` tahmini uygulamak, yüksek ISO'lu gece çekimlerindeki kumlanmanın yanlışlıkla "keskin" sayılmasını engeller.
3. **Gri Bölge (Uncertain Band) + Yüz/Konu Farkındalığı:**
   - Tek bir sert eşik (`< 28.0`) yerine iki bant kullanın: `kesin_bulanık` (`score < T_low`) doğrudan `blur_prefilter` ile elenir; `gri_bölge` (`T_low <= score < T_high`) ise FFT yüksek frekans oranı ile teyit edilir veya VLM contact sheet'ine gönderilir. Ayrıca `metadata_utils.py` üzerinden o fotoğrafta kişi kümesi (`people_entries`) varsa daha muhafazakâr (düşük) bir eşik uygulanmalıdır.

---

## 3. Estetik Puanlama ve En İyi Burst Karesi Seçimi

### 3.1 Literatür ve Teknik Bulgular

Bir seri çekim (burst) grubunda teknik olarak en keskin (en yüksek Laplacian varyanslı) kare her zaman en iyi fotoğraf değildir: kişinin gözü kapalı olabilir, garip bir yüz ifadesi yakalanmış olabilir, kadraj eğik veya aşırı pozlanmış olabilir. Modern en iyi kare seçimi (best-frame selection), **teknik kalite + estetik puanlama + portre/ifade sezgileri** bileşimine dayanır.

1. **NIMA — Neural Image Assessment (Talebi & Milanfar, IEEE TIP 2018):**
   - ImageNet ön eğitimli bir CNN omurgasının (MobileNet veya Inception-v2) son katmanı değiştirilerek AVA (Aesthetic Visual Analysis) ve TID2013 veri setlerinde tek bir skaler yerine **1–10 puan olasılık dağılımı** tahmin edecek şekilde **Earth Mover's Distance (EMD)** kayıp fonksiyonuyla eğitilmiştir.
   - **Önemi:** MobileNet tabanlı NIMA varyantı yalnızca ~3.2M parametreyle hem teknik hem estetik kalite dağılımını (ortalama + standart sapma) tahmin edebilir; ONNX'e dönüştürüldüğünde CPU'da ~10–25 ms içinde çalışır.
2. **LAION-Aesthetics Predictor (Schuhmann et al., 2022):**
   - Önceden çıkarılmış `CLIP ViT-L/14` görsel gömme (embedding) vektörleri üzerine eğitilmiş çok hafif bir doğrusal/MLP regresyon başlığıdır (AVA + SAC + Logos veri setleriyle eğitilmiş `sac+logos+ava1-l14-linearMSE`).
   - **Avantajı:** Eğer hattın başka bir aşamasında (ör. görsel arama veya kümeleme için) zaten CLIP embedding hesaplanıyorsa, LAION-Aesthetics skoru **neredeyse sıfır ek maliyetle (< 0.1 ms)** elde edilir. Ancak tek başına CLIP ViT-L/14'ü CPU'da çalıştırmak (~150–400 ms) yalnızca burst seçimi için ağırdır.
3. **CLIP-IQA (Wang, Chan & Loy, AAAI 2023):**
   - Önceden eğitilmiş CLIP modelini sıfır-atış (zero-shot) zıt anlamlı istem çiftleriyle (antonym prompt pairings — ör. `"Good photo."` vs `"Bad photo."`, `"Sharp photo."` vs `"Blurry photo."`, `"Bright photo."` vs `"Dark photo."`) kullanarak hem algısal kaliteyi (look) hem de soyut estetiği (feel) puanlar. Fine-tuning gerektirmemesi büyük esneklik sağlar; `CLIP-IQA+` varyantı CoOp prompt öğrenimiyle doğruluğu daha da artırır.
4. **Portre ve Yüz İfadesi Sezgileri (Göz Açıklığı, Gülümseme ve Google Top Shot Yaklaşımı):**
   - **Eye Aspect Ratio — EAR (Soukupová & Čech, CVWW 2016):** 6 göz çevresi yüz işaret noktası (facial landmark) üzerinden dikey/yatay mesafe oranı hesaplanır:
     $$\text{EAR} = \frac{\|p_2 - p_6\| + \|p_3 - p_5\|}{2 \|p_1 - p_4\|}$$
     Göz açıkken EAR sabit (~0.25–0.35), göz kırpıldığında keskin biçimde sıfıra (`< 0.18–0.20`) düşer. MediaPipe Face Landmarker veya hafif ONNX 68-nokta / 5-nokta yüz algılayıcıları ile CPU'da ~5–15 ms içinde hesaplanabilir.
   - **Google Pixel Top Shot / Best Take Prensipleri:** Google'ın Pixel 3'ten itibaren geliştirdiği Top Shot yaklaşımı, seri çekim karelerini sıralarken şu sinyalleri birleştirir: (i) yüzlerde gözlerin açık olması ve gülümseme/doğal ifade, (ii) yüzlerin kadraj içinde tam görünmesi ve kameraya bakış, (iii) hareket bulanıklığının minimum olması ve pozlama dengesi (aşırı parlak/karanlık kırpılma olmaması).
   - **Hafif Kompozisyon ve Pozlama Sezgileri (API'siz, < 2 ms):**
     - **Histogram kırpılma cezası:** Çok koyu (`< 10`) veya aşırı yanık (`> 245`) piksellerin oranını cezalandırma.
     - **Üçler kuralı / odak ağırlık merkezi:** En yüksek gradyan enerjisinin kadrajın kenarlarına yapışmaması, merkez/üçler kesişimine yakın olması.

### 3.2 Mevcut Kod Tabanımızla Bağlantı

- `src/contact_sheet.py` içindeki `assign_burst_groups()` (satır 161–174) her burst grubunda en iyi temsilciyi (`is_burst_rep = True`) şu öncelik sırasıyla seçer:
  1. `is_favorite` (kullanıcı favorisi ise öncelik 1),
  2. `sharpness_score` (Laplacian varyansı en yüksek olan),
  3. Orijinal indeks (`-orig_idx`, yani daha erken çekilen kare).
- **Eksiklik:** Favori işaretlenmemiş 5–8 karelik bir portre burst'ünde, kişinin gözünü kırptığı ama arka plandaki yaprakların rüzgarla daha keskin çıktığı kare en yüksek Laplacian varyansına sahip olup temsilci seçilebilir. Temsilci olmayan kareler VLM analizinden atlandığında, albüme gözü kapalı kare girme riski doğar.

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **Çok Sinyalli Burst Temsilci Skorlaması (`compute_burst_rep_score`):**
   - Yalnızca `len(members) > 1` olan burst grupları için (tüm arşivde değil, sadece seri çekim adaylarında!) ek bir yerel skorlayıcı çalıştırın:
     $$S_{\text{burst}} = 0.40 \cdot \hat{S}_{\text{sharp}} + 0.25 \cdot \hat{S}_{\text{exposure}} + 0.35 \cdot \hat{S}_{\text{face/aesthetic}}$$
   - Burada $\hat{S}_{\text{sharp}}$ blok-tabanlı Tenengrad keskinliği, $\hat{S}_{\text{exposure}}$ histogram dinamik aralık / kırpılma puanı, $\hat{S}_{\text{face/aesthetic}}$ ise yüz tespit edildiyse EAR (göz açıklığı) + yüz bölgesi keskinliği, yüz yoksa opsiyonel MobileNet-NIMA ONNX estetik puanıdır.
2. **Yüz Bölgesinde Yerel Keskinlik:**
   - Fotoğrafta kişi kümesi (`people_entries`) biliniyorsa veya hafif yüz tespiti (ör. YuNet ONNX, ~300 KB, CPU'da ~3–5 ms) yüz bulduysa, keskinlik ölçümünü tüm kadraj yerine **yüz sınırlayıcı kutusu (bounding box)** üzerinde ağırlıklandırın.
3. **Opsiyonel NIMA / CLIP-IQA Eklentisi:**
   - İleride yerel CLIP/SigLIP görsel embedding'leri etkinleştirilirse, aynı vektör üzerinden `LAION-Aesthetics` MLP başlığı (< 0.1 ms) veya `CLIP-IQA` zıt istem skorları sıfır ek omurga maliyetiyle burst sıralamasına entegre edilebilir.

---

## 4. Milisaniye Düzeyinde Hafif Yerel Sınıflandırıcılar (Ekran Görüntüsü, Belge, Fiş, Meme)

### 4.1 Literatür ve Teknik Bulgular

VLM çağrısı öncesinde doğal fotoğrafları sentetik/dijital görsellerden (ekran görüntüsü, sohbet kaydı, meme, taranmış belge, fiş/fatura) ayırmak için iki tamamlayıcı paradigma vardır: **klasik el yapımı istatistiksel öznitelikler (< 2 ms)** ve **ONNX Runtime üzerinde çalışan hafif derin öğrenme modelleri (5–25 ms CPU)**.

1. **Klasik İstatistiksel Öznitelikler (Renk Histogramı, Kenar Yoğunluğu, Arayüz Düzlüğü):**
   - Doğal fotoğraflar (kamera sensörü kaynaklı) sürekli ton geçişleri, Gaussian/Poisson sensör gürültüsü ve pürüzsüz renk histogramları üretir. Buna karşılık ekran görüntüleri, belgeler ve memeler şu ayırt edici imzalara sahiptir (Ke, Tang & Jing, CVPR 2006; belge blok sınıflandırma literatürü; *Page Classification for Print Imaging Pipeline*, arXiv:2504.03020):
     - **Arayüz Düzlüğü (UI Flatness / Zero-Gradient Ratio):** Komşu pikseller arasındaki farkın `<= 2` olduğu piksel çiftlerinin oranı ekran görüntülerinde, sohbet uygulamalarında ve beyaz arka planlı belgelerde çok yüksektir.
     - **Renk Histogramı Keskinliği / Benzersiz Renk Yoğunluğu (Color Sparsity & Entropy):** Ekran görüntülerinde ve memelerde histogram birkaç keskin tepede (arka plan rengi, metin rengi, durum çubuğu rengi) yoğunlaşır; en baskın 3–5 renk kümesi görüntünün %50–85'ini kaplayabilir.
     - **Yatay/Dikey Eksen Hizalı Kenar Oranı (Axis-Aligned Edge Ratio):** UI pencereleri, sohbet balonları, belge kenarları ve meme şablonları (üst/alt siyah veya beyaz bantlar) 0° ve 90° açılı keskin kenarlarda aşırı yoğunlaşma gösterir; doğal fotoğraflarda kenar yönelimleri (HOG / gradient orientation histogram) daha izotropiktir.
     - **Belge/Fiş İmzası:** Yüksek ortalama parlaklık + düşük renk doygunluğu (HSV `S` kanalı medyanı `< 0.12`) + yüksek yerel ikili kontrast (koyu metin / açık kağıt).
2. **Hafif CNN Mimarileri ve ONNX Runtime CPU Kıyaslamaları:**
   - **MobileNetV3 (Howard et al., ICCV 2019):** Donanım-farkında sinir mimarisi araması (NAS), derinlemesine ayrılabilir evrişimler (depthwise separable convolutions), Squeeze-and-Excitation (SE) blokları, `hard-swish` aktivasyonu ve global ortalama havuzlama sonrası yeniden tasarlanmış son katman ile yüksek verimlilik sağlar.
     - `MobileNetV3-Small`: ~2.5M parametre, ~56M MACs.
     - `MobileNetV3-Large`: ~5.4M parametre, ~219M MACs (%75.2 ImageNet Top-1).
   - **EfficientNet-Lite (Tan & Le, 2020):** EfficientNet'in SE blokları kaldırılarak ve `swish` yerine `ReLU6` kullanılarak kenar cihazlar ve INT8 nicemleme (quantization) için uyarlanmış halidir (`EfficientNet-Lite0` %75.1 Top-1).
   - **CPU Gecikme ve Nicemleme Kıyaslaması:** Bağımsız kıyaslamalarda (TildAlice Raspberry Pi 4 & mobil CPU testleri) `MobileNetV3-Large`, neredeyse aynı doğrulukta (`%75.2` vs `%75.1`) `EfficientNet-Lite0`'dan ~%35 daha hızlı çalışmaktadır (Pi 4 üzerinde 89 ms vs 136 ms; modern masaüstü x86_64/ARM64 CPU'larda **ONNX Runtime** ile `MobileNetV3-Small` FP32'de **~3–8 ms**, dinamik/statik **INT8 nicemleme** ile **~1.5–4 ms**). INT8 nicemleme tipik olarak **1.7–1.9× hızlanma** sağlarken doğruluk kaybı yalnızca %0.8–1.2 düzeyinde kalır.
   - **ONNX Runtime Avantajı:** Operatör birleştirme (operator fusion) ve düşük çağrı ek yükü sayesinde CPU'da TFLite ve ham PyTorch'a kıyasla 2–3× daha düşük gecikme ve çok daha küçük bağımlılık ayak izi (`onnxruntime` ~15–25 MB, PyTorch gerektirmez) sunar.

### 4.2 Mevcut Kod Tabanımızla Bağlantı

- `src/metadata_utils.py`:
  - `is_unambiguous_screenshot_filename()` (satır 166–170) çok dilli dosya adı regex'i ile (`Screenshot`, `Ekran Görüntüsü`, `Bildschirmfoto`, `Captura`, vb.) sıfır-maliyetli kesin tespit yapar.
  - `classify_media_source()` (satır 173–198) `live_camera`, `screenshot`, `whatsapp`, `messaging`, `camera`, `social_dl` kaynak ipuçları üretir.
- `src/contact_sheet.py` & `src/vision_analyzer.py`:
  - `compute_ui_flatness_ratio()` (satır 56–69) komşu gri piksel farkı `<= 2.0` olan çiftlerin oranını hesaplar.
  - `vision_analyzer.py` (satır 205–236) yalnızca `geo_lat is None`, `2.04 <= aspect <= 2.42`, `(is_messaging or is_png)` ve `flat_ratio >= 0.22` (PNG için `0.15`) koşulları **aynı anda** sağlandığında `"screenshot"` kararı verir.
- **Mevcut Kapsam Boşlukları:**
  1. **Kırpılmış ekran görüntüleri ve 16:9 / 4:3 / kare memeler:** En-boy oranı `2.04–2.42` dışına çıktığı için `aspect_prefilter`'a hiç girmez ve VLM'e gider.
  2. **Fiş, fatura, belge ve beyaz tahta fotoğrafları:** Kamerayla çekildikleri için GPS verisi (`geo_lat`) içerebilirler ve en-boy oranları 4:3 (1.33) olduğundan şu an tamamen VLM'e gönderilmektedir.
  3. **WhatsApp/Telegram üzerinden gelen memeler ve infografikler:** `source_hint == "whatsapp"` veya `"social_dl"` olarak işaretlenseler bile yerel içerik sınıflandırıcısı olmadığı için tamamı contact sheet'e girmektedir.

### 4.3 Uygulanabilir Geliştirme Önerileri

1. **Kademe 1 — Genişletilmiş Öznitelik Vektörü + Hafif GBDT / Lojistik Regresyon (< 3 ms, Sıfır Derin Öğrenme Bağımlılığı):**
   - `compute_ui_flatness_ratio()` yanına 4 ucuz NumPy/Pillow özniteliği ekleyin:
     - `top_color_dominance` (nicemlenmiş 64-renk histogramında en baskın 3 rengin kapladığı alan oranı),
     - `axis_aligned_edge_ratio` (yatay/dikey kenar enerjisinin diyagonal kenar enerjisine oranı),
     - `low_saturation_bright_ratio` (belge/fiş için yüksek parlaklık + düşük doygunluk piksellerinin oranı),
     - `border_band_uniformity` (meme şablonlarındaki üst/alt sabit renkli bantların tespiti).
   - Bu 5–8 öznitelik + metadata (`source_hint`, `has_gps`, `aspect_ratio`, `is_png`) ile 500–1000 etiketli örnek üzerinde eğitilmiş minik bir LightGBM/Lojistik Regresyon modeli (< 100 KB) bile ekran görüntüsü, belge ve doğal fotoğraf ayrımında yüksek kesinlik (precision > %96) sağlar.
2. **Kademe 2 — 5-Sınıflı `MobileNetV3-Small` INT8 ONNX Ön Sınıflandırıcı (~3–6 ms CPU):**
   - Sınıflar: `{natural_photo, screenshot_ui, document_receipt, meme_graphic, blurry_unusable}`.
   - Yalnızca yüksek güvenle (`p >= 0.92`) gürültü sınıfına giren ve favori olmayan öğeler VLM'den muaf tutulur; emin olunmayan (`0.50 < p < 0.92`) öğeler güvenli biçimde Gemini contact sheet'ine aktarılır (**fail-safe yönlendirme**).
   - Model boyutu ~2–3 MB ONNX olup `onnxruntime` ile tamamen yerel ve çevrimdışı çalışır.

---

## 5. Hafif OCR ve Metin Yoğunluğu Ön Filtrelemesi (Fiş, Fatura, Slayt, Beyaz Tahta)

### 5.1 Literatür ve Teknik Bulgular

Fotoğraf arşivlerindeki belge, fiş, fatura, ders notu, sunum slaytı ve beyaz tahta görsellerinin ortak ayırt edicisi **yüksek uzamsal metin yoğunluğu (text-area ratio)** ve **düzenli satır geometrisidir**. Bu ayrımı yapmak için tam OCR (metin tanıma — recognition) çalıştırmak çoğu zaman gereksizdir; **yalnızca metin bölgesi tespiti (text detection)** veya **bağlı bileşen (connected component) sezgileri** çok daha hızlı bir ön filtre sağlar.

1. **Klasik Bilgisayarlı Görü: SWT ve MSER (< 5–15 ms):**
   - **SWT — Stroke Width Transform (Epshtein, Ofek & Wexler, CVPR 2010):** Her piksel için o pikselin ait olduğu olası karakter çizgi kalınlığını (stroke width) Canny kenarları ve gradyan doğrultusu boyunca ışın (ray) atarak hesaplar. Doğal yaprak/doku kenarlarının aksine harf karakterleri neredeyse sabit çizgi kalınlığına (düşük `std/mean` oranı) sahiptir.
   - **MSER — Maximally Stable Extremal Regions (Matas et al., 2002; Chen et al., ICIP 2011 Edge-Enhanced MSER):** Farklı eşik seviyelerinde alanı kararlı kalan bağlı bileşenleri bulur; kenar-zenginleştirilmiş MSER + uzaklık dönüşümü (distance transform) ile karakter bileşenleri hızlıca gruplanır.
   - **Ön Filtre Olarak Kullanımı:** Fiş, fatura ve ekran görüntülerinde SWT/MSER bileşenlerinin yatay hizalı satırlar oluşturma oranı ve toplam kapladığı alan (bounding-box coverage) doğal fotoğraflardan keskin biçimde ayrılır; ancak karmaşık arka planlı sahne metinlerinde (tabela, tişört yazısı) yanlış pozitif oranı derin öğrenme tabanlı detektörlere göre daha yüksektir.
2. **EAST — An Efficient and Accurate Scene Text Detector (Zhou et al., CVPR 2017):**
   - Aday önerisi (region proposal) ve kelime bölütleyici ara aşamaları ortadan kaldıran, tek aşamalı tamamen evrişimli (FCN) bir sahne metin detektörüdür (RBOX / QUAD geometrisi + NMS). OpenCV `dnn` modülüyle (`frozen_east_text_detection.pb`, ~96 MB) doğrudan çalışabilse de, modern PP-OCRv4/v5/v6 mobil detektörlerine göre model boyutu büyük (~96 MB vs ~4.5 MB) ve CPU gecikmesi daha yüksektir.
3. **PaddleOCR / PP-OCRv4–v5–v6 Mobile Detektörleri ve RapidOCR (ONNX Runtime):**
   - **Mimari:** PaddleOCR ailesinin metin detektörü **DBNet (Differentiable Binarization)** tabanlıdır. `PP-OCRv4_mobile_det` yalnızca **~4.5 MB** (ONNX) boyutundadır; metin tanıma (Rec) ve açı sınıflandırma (Cls) kapatılıp **yalnızca `Det` aşaması** çalıştırıldığında görüntüdeki tüm metin kutularını ve kaplama oranını döndürür.
   - **CPU Kıyaslamaları (RapidOCR resmi dokümantasyonu & üretim testleri, 2025–2026):**
     - `RapidOCR` (ONNX Runtime `CPUProvider` ile) ağır `paddlepaddle` çerçevesine ihtiyaç duymadan PP-OCRv4/v5/v6 modellerini çalıştırır.
     - `PP-OCRv4_mobile_det` CPU'da (tam ölçekli kıyaslama görsellerinde) **~170 ms** (H-mean `0.851`), `PP-OCRv5_mobile_det` ~195 ms (H-mean `0.794`–`0.85+`) düzeyindedir; ancak bizim hattımızda görseller zaten **512×512** (veya detektör girişinde `limit_side_len=384`–`512`) olduğu için yalnızca `Det` aşaması masaüstü CPU'da **~25–60 ms** aralığına iner.
     - Yeni nesil `PP-OCRv6` (`tiny`, `small`, `medium`) modelleri RapidOCR `>= 3.9.0` ile desteklenmekte olup düşük bellek ayak iziyle fatura/fiş okumasında yüksek doğruluk sunmaktadır.
4. **Tesseract OCR (Ray Smith, 2007; v4/v5 LSTM):**
   - Geleneksel belge ve taranmış sayfalarda güçlüdür (`--psm 6` veya `--psm 11`), ancak sahne metinlerinde (eğik fiş, beyaz tahta, karmaşık arka plan) ön işleme (binarization/deskew) olmadan doğruluğu hızla düşer ve tam sayfa LSTM taraması CPU'da **300–1200 ms** sürebilir. Bu nedenle **ön filtreleme (prefiltering)** aşaması için uygun değildir; yalnızca kesin belge/fiş olarak ayrılmış görsellerde (istenirse metin arama indeksi oluşturmak için) arka plan görevi olarak değerlendirilmelidir.

#### Metin Yoğunluğu Ön Filtreleme Yöntemleri Karşılaştırması

| Yöntem | Model Boyutu | CPU Gecikmesi (512px) | Fiş / Belge / Slayt Başarımı | Karmaşık Sahne Gürültü Dayanımı | Ön Filtre Uygunluğu |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **MSER / SWT (OpenCV/NumPy)** | 0 MB | ~5–15 ms | Orta-Yüksek | Düşük-Orta | Hızlı 1. aşama tetikleyici |
| **EAST (OpenCV DNN)** | ~96 MB | ~80–180 ms | Yüksek | Yüksek | Orta (model boyutu ağır) |
| **RapidOCR (`PP-OCRv4/v6_det` only)** | **~4.5 MB** | **~25–60 ms** | **Çok Yüksek** | **Çok Yüksek** | **En İyi (Önerilen)** |
| **Tesseract 5 LSTM** | ~15–40 MB | ~300–1200 ms | Yüksek (düz belgede) | Çok Düşük | Düşük (yalnızca sonradan indeksleme) |

### 5.2 Mevcut Kod Tabanımızla Bağlantı

- Şu anda kod tabanımızda (`src/vision_analyzer.py`, `src/contact_sheet.py`) herhangi bir yerel metin yoğunluğu veya OCR ön filtresi bulunmamaktadır.
- `src/vision_analyzer.py` (satır 190–195) yalnızca Google Fotoğraflar'ın kendi sunucu tarafı `server_noise_hint` etiketine güvenmektedir. Ancak sunucu indeksinin yakalayamadığı (veya yerel albüm dışı yeni yüklenmiş) fişler, kargo etiketleri, ders slaytları, beyaz tahta fotoğrafları ve uzun metinli sohbet ekran görüntüleri doğrudan Gemini Vision contact sheet'lerine gönderilmektedir.
- Ek olarak, `3×3` contact sheet'te her hücre `384×384` piksele küçültüldüğünden (`build_contact_sheet`, `cell_size=384`), küçük yazılı bir fiş veya slayt VLM tarafından bazen düşük güvenle (`< 0.65`) sınıflandırılıp tekil yeniden analize (re-check) düşmekte ve iki kez API maliyeti yaratmaktadır.

### 5.3 Uygulanabilir Geliştirme Önerileri

1. **İki Aşamalı "Metin Yoğunluğu Kapısı" (Gated Text-Density Prefilter):**
   - Her fotoğrafta OCR çalıştırmak yerine, yalnızca **aday öğelerde** (ör. `people_entries` boş, `is_favorite == False`, ve (i) `low_saturation_bright_ratio > 0.45` veya (ii) `ui_flatness_ratio > 0.15` veya (iii) `source_hint in ("whatsapp", "social_dl", "other")`) **RapidOCR yalnız-detektör (`use_det=True, use_cls=False, use_rec=False`)** çalıştırın.
2. **Belge / Fiş / Slayt Karar Metrikleri:**
   - Detektörün döndürdüğü metin kutularından 3 basit metrik hesaplayın:
     - `text_box_count`: Algılanan metin satırı/bloğu sayısı.
     - `text_area_ratio`: Metin kutularının toplam alanının görsel alanına oranı.
     - `line_alignment_score`: Kutuların yatay eksende paralel satır oluşturma tutarlılığı.
   - **Karar Kuralı:** `text_box_count >= 8` ve `text_area_ratio >= 0.18` (ve fotoğrafta yüz yoksa) ise görseli yüksek güvenle yerel olarak `document` / `receipt` veya `screenshot` (UI flatness yüksekse) sınıfına ayırın; VLM tokenı harcamayın.
3. **Opsiyonel Arama Zenginleştirmesi:**
   - Yerel olarak `document`/`receipt` etiketi alan öğelerde istenirse asenkron olarak `RapidOCR` tanıma (`Rec`) aşaması çalıştırılıp çıkarılan ilk 100–200 karakterlik metin yerel SQLite önbelleğine kaydedilebilir; böylece "fatura", "reçete", "slayt" alt albüm ayrımı bulut API olmadan yapılabilir.

---

## Önerilen Kademeli Yerel Ön Filtreleme Mimarisi (Özet Yol Haritası)

Aşağıdaki kademeli mimari, her aşamada artan hesaplama maliyetini yalnızca bir önceki aşamadan sızan belirsiz adaylara uygulayarak ortalama öğe başına işlem süresini **< 5 ms** düzeyinde tutmayı hedefler:

```mermaid
flowchart TD
    A["512x512 Önizleme + Metadata"] --> B["Kademe 0 (<0.1 ms)<br/>Sunucu İpucu + Dosya Adı Regex"]
    B -->|Eşleşti| OUT1["Kesin Gürültü: screenshot / document"]
    B -->|Devam| C["Kademe 1 (1-3 ms)<br/>dHash + Blok Tenengrad + UI Düzlüğü + Renk/Kenar"]
    C -->|Kesin Bulanık & Favori Değil| OUT2["Kesin Gürültü: blurry"]
    C -->|Burst Adayı| D["Burst Temsilci Seçici<br/>dHash + pHash/SSIM + Yüz EAR + Blok Keskinlik"]
    D -->|Temsilci Değil| OUT3["Burst Kopyası (VLM Atla)"]
    C -->|Belge / Ekran Adayı & Yüz Yok| E["Kademe 2 (5-40 ms, Seçici)<br/>MobileNetV3-Small ONNX ve/veya RapidOCR Det-Only"]
    E -->|p >= 0.92 Gürültü| OUT4["Yerel Gürültü: receipt / doc / screenshot / meme"]
    E -->|Doğal Fotoğraf veya Belirsiz| F["Kademe 3: Gemini Vision Contact Sheet"]
    D -->|Burst Temsilcisi| F
```

---

## Kaynaklar ve Referanslar

| # | Konu | Kaynak Başlığı / Makale | URL |
| :-: | :--- | :--- | :--- |
| 1 | Perceptual Hashing | Comparative Evaluation of Perceptual Hashing and Deep Embedding Methods for Robust and Efficient Image Deduplication (MDPI *Electronics*, 2026) | https://www.mdpi.com/2079-9292/15/7/1493 |
| 2 | Perceptual Hashing | Meta ThreatExchange — PDQ Perceptual Image Hashing Reference Implementation & Spec | https://github.com/facebook/ThreatExchange/tree/main/pdq |
| 3 | Perceptual Hashing | pHash vs dHash: Perceptual Image Hashing Guide (MojoAuth) | https://mojoauth.com/compare-hashing-algorithms/phash-vs-dhash |
| 4 | Perceptual Hashing | Perceptual Hashing: pHash, PDQ Explained (ImgKey) | https://imgkey.com/perceptual-hashing |
| 5 | Perceptual Hashing | Wang, Z., Bovik, A. C., Sheikh, H. R., & Simoncelli, E. P. (2004). *Image Quality Assessment: From Error Visibility to Structural Similarity*, IEEE TIP | https://computervisiononline.com/explains/ssim-paper |
| 6 | Blur & Focus Metrics | Pertuz, S., Puig, D., & Garcia, M. A. (2013). *Analysis of focus measure operators for shape-from-focus*, Pattern Recognition 46(5) | http://isp-utb.github.io/seminario/papers/Pattern_Recognition_Pertuz_2013.pdf |
| 7 | Blur & Focus Metrics | Autofocus using OpenCV: A Comparative Study of Focus Measures for Sharpness Assessment (OpenCV Blog) | https://opencv.org/blog/autofocus-using-opencv-a-comparative-study-of-focus-measures-for-sharpness-assessment |
| 8 | Blur & Focus Metrics | Blur Detection with OpenCV — Variance of the Laplacian (PyImageSearch) | https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv |
| 9 | NR-IQA (BRISQUE) | Mittal, A., Moorthy, A. K., & Bovik, A. C. (2012). *No-Reference Image Quality Assessment in the Spatial Domain (BRISQUE)*, IEEE TIP | https://live.ece.utexas.edu/publications/2012/TIP%20BRISQUE.pdf |
| 10 | NR-IQA (NIQE) | Mittal, A., Soundararajan, R., & Bovik, A. C. (2013). *Making a "Completely Blind" Image Quality Analyzer (NIQE)*, IEEE Signal Processing Letters | https://www.semanticscholar.org/paper/5dad43d74eeca023c96230d2187af1bd404936e3 |
| 11 | Aesthetic Scoring | Talebi, H., & Milanfar, P. (2018). *NIMA: Neural Image Assessment*, IEEE TIP (PMID: 29994025) | https://pubmed.ncbi.nlm.nih.gov/29994025 |
| 12 | Aesthetic Scoring | Schuhmann, C. — Improved Aesthetic Predictor (CLIP+MLP, LAION-Aesthetics) | https://github.com/Christophschuhmann/Improved-Aesthetic-Predictor |
| 13 | Aesthetic Scoring | Wang, J., Chan, K. C. K., & Loy, C. C. (2023). *Exploring CLIP for Assessing the Look and Feel of Images (CLIP-IQA)*, AAAI 2023 | https://github.com/IceClear/CLIP-IQA |
| 14 | Aesthetic Scoring | Hentschel, S., Kobs, K., & Hotho, A. (2022). *CLIP knows image aesthetics*, Frontiers in Artificial Intelligence | https://www.frontiersin.org/journals/artificial-intelligence/articles/10.3389/frai.2022.976235/full |
| 15 | Burst & Eye-Open | Soukupová, T., & Čech, J. (2016). *Real-Time Eye Blink Detection using Facial Landmarks (EAR)*, 21st Computer Vision Winter Workshop | https://scholar.google.com/scholar?q=Soukupova+T%2C+Cech+J+%282016%29+Real-time+eye+blink+detection+using+facial+landmarks.+In%3A+Proceedings+computer+vision+winter+workshop |
| 16 | Burst Selection | Google Pixel Top Shot — Feature Overview & Selection Heuristics (Android Authority) | https://www.androidauthority.com/google-pixel-3-top-shot-blog-936664 |
| 17 | Lightweight Classifiers | Howard, A. et al. (2019). *Searching for MobileNetV3*, ICCV 2019 (CVF Open Access) | http://openaccess.thecvf.com/content_ICCV_2019/papers/Howard_Searching_for_MobileNetV3_ICCV_2019_paper.pdf |
| 18 | Lightweight Classifiers | MobileNetV3 vs EfficientNet-Lite CPU & INT8 Quantization Latency Benchmarks (TildAlice) | https://tildalice.io/mobilenet-v3-efficientnet-lite-raspberry-pi-benchmark |
| 19 | Lightweight Classifiers | ONNX Runtime vs TFLite Inference Speed Benchmark on MobileNetV3 (TildAlice) | https://tildalice.io/onnx-runtime-vs-tflite-android-benchmark |
| 20 | Document / Photo Features | Ke, Y., Tang, X., & Jing, F. (2006). *The Design of High-Level Features for Photo Quality Assessment*, CVPR 2006 | https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/photoquality_cvpr06.pdf |
| 21 | Document / Receipt Class. | Page Classification for Print Imaging Pipeline (Text, Picture, Mixed, Receipt, Highlight — arXiv:2504.03020) | https://arxiv.org/html/2504.03020v1 |
| 22 | OCR / Text Detection | Zhou, X. et al. (2017). *EAST: An Efficient and Accurate Scene Text Detector*, CVPR 2017 | https://arxiv.org/abs/1704.03155 |
| 23 | OCR / Text Detection | RapidOCR — ONNX Runtime CPUProvider vs CoreML Benchmarks (PP-OCRv4 Det) | https://rapidai.github.io/RapidOCRDocs/v3.7.0/blog/2026/02/28/coreml-vs-cpu-provider-onnxruntime-rapidocr |
| 24 | OCR / Text Detection | RapidOCR Documentation — PP-OCRv4 / PP-OCRv5 / PP-OCRv6 Parameters & Models | https://rapidai.github.io/RapidOCRDocs/latest/install_usage/rapidocr/parameters |
| 25 | OCR / Text Detection | Fast OCR in Production: RapidOCR, ONNX Runtime and Bounded Queues (PolyReID) | https://polyreid.com/blog/en/rapidocr-onnx-runtime-production |
| 26 | OCR / Text Detection | Epshtein, B., Ofek, E., & Wexler, Y. (2010). *Detecting Text in Natural Scenes with Stroke Width Transform (SWT)*, CVPR 2010 (libccv docs) | https://libccv.org/doc/doc-swt |
| 27 | OCR / Text Detection | Chen, H. et al. (2011). *Robust Text Detection in Natural Images with Edge-Enhanced MSER*, IEEE ICIP 2011 | https://huizhongchen.github.io/papers/ICIP2011_RobustTextDetection.pdf |
