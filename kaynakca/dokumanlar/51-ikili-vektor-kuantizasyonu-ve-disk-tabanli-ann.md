# Domain 51: İkili Vektör Kuantizasyonu (Binary Quantization) ve Disk Tabanlı ANN İndeksleme

Bu doküman, Google Photos AI Organizer projesinde yüksek boyutlu anlamsal gömülerin (`gemini-embedding-001` 3072d, `bge-m3` 1024d) **500.000+ fotoğraf** ölçeğine **4–8 GB RAM** bütçesi içinde ölçeklenmesi için **ikili/çok-bitli vektör kuantizasyonu**, **disk tabanlı / bellek eşlemeli (mmap) Yaklaşık En Yakın Komşu (ANN) indeksleri** ve **kuantizasyon farkındalıklı ABTT + normalizasyon sıralaması** konularındaki akademik ve mühendislik bulgularını sentezler.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. İkili (Binary) ve Çok-Bitli Kuantizasyon, RaBitQ ve Asimetrik Arama

Yüksek boyutlu `float32` vektörlerin her boyutu 4 bayt (32 bit) yer kaplar. İkili Kuantizasyon (Binary Quantization — BQ), her boyutu işaret fonksiyonu ($\text{sign}(x_i) \in \{0, 1\}$ veya $\{-1, +1\}$) ile tek bite indirgeyerek **32× bellek sıkıştırma** sağlar.

* **Donanım Hızlandırması (`XOR` + `popcount`):** İkili kodlar arasındaki Hamming mesafesi, kayan noktalı çarpma-toplama yerine CPU'nun tek saat çevriminde çalışan bit düzeyinde `XOR` ve `POPCNT` (veya ARM NEON / AVX-512 VPOPCNTDQ) komutlarıyla hesaplanır. Birim normalize edilmiş ve merkezlenmiş vektörlerde Hamming mesafesi, açısal (kosinüs) uzaklıkla doğrusal olarak ilişkilidir.
* **Yüksek Boyutlarda Bilgi Korunumu (1024d vs. 3072d):** Qdrant'ın `text-embedding-3-large` üzerindeki ampirik değerlendirmelerine göre, **3072 boyutlu** modellerde anlamsal bilgi çok daha geniş bir koordinat uzayına yayıldığı için 1-bit BQ + yeniden puanlama (*rescoring*) ile recall oranı **%97–%99** bandına geri kazanılabilir. **1024 boyut** (`bge-m3` gibi) 1-bit BQ için önerilen alt eşik sınırında yer alır; burada aşırı örnekleme (*oversampling*) tek başına 3072d kadar hızlı doymayabilir.
* **1.5-bit ve 2-bit Kuantizasyon (Sıfır Yakını Hassasiyeti):** Sıfıra yakın değerlerin tek bitte sert biçimde $\pm 1$'e yuvarlanmasından doğan kaybı azaltmak için Qdrant (v1.15.0+) **1.5-bit** (~24× sıkıştırma) ve **2-bit** (~16× sıkıştırma) modlarını sunar. Özellikle 1024d ve altı vektörlerde 2-bit kuantizasyon, sıfır civarındaki değerleri ayrı kodlayarak temel recall'ı belirgin biçimde korur.
* **RaBitQ ve Extended RaBitQ (SIGMOD 2024 & SIGMOD 2025):** Gao ve Long tarafından geliştirilen **RaBitQ** (*arXiv:2405.12497*), klasik Product Quantization (PQ) yöntemlerinin aksine **keskin bir teorik hata sınırı** sunan rastgele ortogonal rotasyon tabanlı bir 1-bit kuantizasyon yöntemidir. Devam çalışması **Extended RaBitQ** (*arXiv:2409.09913*), yöntemi 2-bit, 3-bit ve 4-bit gibi keyfi çok-bitli bütçelere genelleyerek aynı bellek bütçesinde klasik PQ/SQ yöntemlerine kıyasla asimptotik olarak optimal hata sınırı ve daha yüksek recall sağlar.
* **Asimetrik Kuantizasyon ve Aşırı Örnekleme + Yeniden Puanlama (*Oversampling + Rescoring*):**
  1. **Asimetrik Mesafe Hesabı (ADC):** Veritabanı vektörleri 1-bit (veya 2-bit) ikili kod olarak RAM'de tutulurken, sorgu vektörü `float32` (veya `int8`) hassasiyetinde korunur; böylece sorgu tarafında kuantizasyon gürültüsü sıfırlanır.
  2. **İki Aşamalı Geri Kazanım:** İlk aşamada RAM'deki ikili kodlar üzerinden `oversampling` çarpanı (ör. `1.5×` – `4.0×` hedef $k$) ile geniş bir aday havuzu çekilir. İkinci aşamada yalnızca bu adayların tam hassasiyetli (`float32` veya `int8`) vektörleri diskten (SQLite `BLOB` veya `mmap` dosyası) okunarak kesin kosinüs/iç çarpım skoruyla yeniden sıralanır (*rescoring*).

| Kuantizasyon Yöntemi | Sıkıştırma Oranı | 500k × 1024d (`bge-m3`) | 500k × 3072d (`gemini-embedding-001`) | Recall Korunumu (Rescoring ile) |
| :--- | :--- | :--- | :--- | :--- |
| **`float32` (Ham)** | 1× (Referans) | 2,05 GB | 6,14 GB | %100 (Tam kesinlik) |
| **`float16`** | 2× | 1,02 GB | 3,07 GB | ~%99,9 |
| **`int8` (Skaler)** | 4× | 512 MB | 1,54 GB | ~%99,5+ |
| **2-bit İkili (BQ-2b)** | 16× | 128 MB | 384 MB | ~%98–%99 (`oversampling` 2×) |
| **1.5-bit İkili** | ~24× | ~85 MB | ~256 MB | ~%97–%99 (`oversampling` 2–3×) |
| **1-bit İkili / RaBitQ** | 32× | 64 MB | 192 MB | ~%97–%99 (3072d'de `oversampling` 2–4×) |

*(Not: Tablodaki boyutlar yalnızca ham vektör yükünü gösterir; HNSW/Vamana grafik kenarları ayrıca düğüm başına `M × 4–8 bayt` ekler; ör. $M=32$ için 500k düğümde ~64–128 MB.)*

---

### 1.2. Disk Tabanlı ANN ve Bellek Eşlemeli (`mmap`) Grafik İndeksler

500.000+ fotoğraf için tam `float32` HNSW grafiğini RAM'de tutmak (özellikle 3072d için >6,5 GB) 4–8 GB RAM'li kullanıcı bilgisayarlarında bellek taşmasına (OOM) yol açar. Üç temel disk tabanlı / `mmap` mimarisi öne çıkar:

1. **DiskANN / Vamana (Subramanya et al., NeurIPS 2019):**
   * HNSW'nin çok katmanlı yapısının aksine **Vamana**, tek katmanlı yönlü bir grafik kullanır ve `RobustPrune` algoritmasıyla kenarları budar.
   * **Temel Parametreler:** Maksimum düğüm derecesi $R$, arama listesi boyutu $L$ ve budama çarpanı $\alpha \ge 1$. İlk geçişte $\alpha = 1$ ile yerel komşuluk kurulur; ikinci geçişte $\alpha > 1$ (genellikle `1.2`) ile uzun menzilli "otoyol" kenarları eklenerek SSD okuma sıçrama (hop) sayısı ve gecikme en aza indirilir.
   * **Mimari:** Sıkıştırılmış kodlar (PQ veya ikili kodlar) RAM'de yönlendirme için tutulurken, tam hassasiyetli vektörler ve komşuluk listeleri SSD'den talep üzerine okunur.
2. **USearch (`unum-cloud/usearch`) ve `view=True` (`mmap`):**
   * Tek dosyalı, C++ tabanlı hafif bir HNSW motorudur; Python bağlamalarında `dtype="b1"` (1-bit ikili), `"i8"` (int8), `"f16"` ve `"f32"` tiplerini doğrudan destekler.
   * `Index.restore("index.usearch", view=True)` (veya `index.view(...)`) çağrısı dosyayı işletim sisteminin sanal bellek alanına `mmap` ile eşler. Açılışta **fiziksel RAM (RSS) tüketimi neredeyse sıfırdır**; yalnızca sorgu sırasında dokunulan grafik ve vektör sayfaları işletim sistemi sayfa önbelleğine (*page cache*) yüklenir. (`view=True` salt okunurdur; ekleme için yeniden inşa veya yazılabilir mod gerekir.)
3. **FAISS `OnDiskInvertedLists` ve `IndexIVFPQ` (`IO_FLAG_MMAP`):**
   * K-means tabanlı kaba niceleyici (*coarse quantizer*) merkezlerini RAM'de tutar; ters çevrilmiş listeleri (*posting lists*) `OnDiskInvertedLists` ile diskte saklar ve yalnızca bayt ofset tablosunu RAM'de tutar.
   * `faiss.read_index(..., faiss.IO_FLAG_MMAP)` ile diskten okuma yapılır. Python ortamında `OMP_NUM_THREADS` sınırlandırılmazsa toplu sorgularda OpenMP geçici tamponları bellek sıçramasına yol açabilir; bu nedenle büyük sorgu matrisleri (`batch_size=1000–5000`) parçalanarak çalıştırılmalıdır.

---

### 1.3. Kuantizasyon Farkındalıklı ABTT ve Normalizasyon Sıralaması

Mu, Bhat ve Viswanath'ın **All-but-the-Top (ABTT)** çalışması (*ICLR 2018, arXiv:1702.01417*), önceden eğitilmiş gömü uzaylarının iki yapısal kusur taşıdığını gösterir: **sıfır olmayan global ortalama vektör ($\mu \neq 0$)** ve **varyansın birkaç baskın temel bileşende (top-PC) yoğunlaşması (anizotropi)**.

Bu geometrik bozulma, ikili ve skaler kuantizasyonu doğrudan bozar:

* **Neden ABTT Önce Gelmelidir?**
  1. **Bit Entropisinin Korunması:** Eğer $\mu \neq 0$ iken $\text{sign}(x_i)$ uygulanırsa, birçok koordinatın işareti tüm vektörler için $\mu_i$'nin işaretiyle aynı çıkar (ör. bitlerin %80'i `1` olur). Bu durum Hamming mesafesinin ayırt ediciliğini çökertir. Mean-centering ($x - \mu$) her koordinatın sıfır etrafında dengeli (~%50 `0`, ~%50 `1`) dağılmasını sağlayarak bit başına entropiyi $H(b_i) \to 1$ bite yaklaştırır.
  2. **Üst Bileşenlerin Baskınlığını Kırma:** İlk $D$ temel bileşen çıkarılmadan yapılan kuantizasyonda, tüm vektörler aynı dar konide kümelendiği için en anlamlı bitler yalnızca ortak/gürültülü yönleri kodlar; ince anlamsal farklar kuantizasyon gürültüsünde kaybolur.
  3. **Ters Sıra Neden İmkânsızdır?** Önce 1-bit veya `int8` kuantizasyon yapılıp *ardından* ABTT uygulanmaya çalışılırsa, ortalama ve üst özvektör projeksiyonları kaybolmuş/kuantize edilmiş koordinatlar üzerinden kestirilemez ve açısal sıralama (*angular recall*) geri döndürülemez biçimde bozulur.
* **Önerilen İşlem Sırası:**
  1. **ABTT:** Ham vektörlerden global ortalama $\mu$ çıkarılır ve üst $k$ temel bileşen ($u_{\text{top}}$) projeksiyonu silinir.
  2. **L2-Normalizasyon:** Projeksiyon sonrası vektör boyları tekrar birim küreye ($\|v\|_2 = 1$) çekilir.
  3. **(Opsiyonel) Ortogonal Rotasyon:** RaBitQ'daki gibi rastgele ortogonal matris veya Hadamard dönüşümü uygulanarak varyans tüm koordinatlara eşit dağıtılır.
  4. **Kuantizasyon:** Bu izotropik ve birim-normalize vektörler `1-bit` / `2-bit` / `int8` formatına paketlenir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızda bu mimariye doğrudan temas eden iki kritik nokta bulunmaktadır:

1. **`src/embeddings.py` (`pack_vector`, `unpack_vector`, `apply_abtt`):**
   * `pack_vector` (satır 27–29) ve `unpack_vector` (satır 32–34), vektörleri doğrudan ham `np.float32` bayt dizisine (`tobytes()` / `frombuffer()`) dönüştürmektedir. İkili veya `int8` paketleme (`np.packbits`, `int8` ölçekleme) henüz yoktur.
   * `apply_abtt` (satır 42–84), tam olarak doğru matematiksel sırayı uygular: `mu` çıkarımı $\rightarrow$ `randomized_svd` / `svd` ile üst bileşenlerin çıkarılması $\rightarrow$ `_l2_normalize_rows` ile yeniden L2-normalizasyonu. Ancak tüm `photo_matrix` ve `album_matrix` verisini tek seferde RAM'de `np.vstack` ile birleştirmektedir. 500.000 × 3072d `float32` matrisi için bu adım tek başına **>6 GB RAM** gerektirir ve SVD kopyalarıyla 8 GB RAM sınırını aşar.
   * `embed_texts_ollama` (satır 122–153) varsayılan olarak `bge-m3` (1024d), `resolve_effective_embedding_spec` (satır 104–119) ise Gemini tarafında `gemini-embedding-001` (3072d) kullanmaktadır.
2. **`src/db_schema.py` (`vision_analyses.embedding_blob`):**
   * `vision_analyses` tablosundaki `embedding_blob BLOB` sütunu (satır 100), her fotoğrafın ham `float32` vektörünü SQLite içinde saklar. 500k fotoğrafta 3072d `float32` yalnızca SQLite dosyasında ~6,14 GB yer kaplar ve kümeleme/planlama sırasında tüm `BLOB`'ların Python belleğine çekilmesi ciddi bir bellek darboğazı yaratır.

---

## 3. P0 / P1 / P2 Mimari Öneriler

### P0 (Kritik — Düşük RAM Güvencesi ve Doğru Sıralama)
1. **ABTT Parametrelerini ($\mu$, $U_{\text{top}}$) Örneklemden Öğren ve Akışsal (Streaming) Uygula:** 500k vektörü `np.vstack` ile RAM'e yığmak yerine, örneklemden (ör. 20k–50k fotoğraf) $\mu$ ve `randomized_svd` ile $U_{\text{top}}$ hesaplanıp kaydedilmeli; kalan vektörler parça parça (*chunked*) `apply_abtt` + L2-normalizasyondan geçirilmelidir.
2. **Sıralamayı Kilitle (`ABTT -> L2-Norm -> Kuantize`):** İkili veya `int8` kuantizasyon hiçbir zaman ham `embedding_blob` üzerine doğrudan uygulanmamalı; mutlaka ABTT ve L2-normalizasyon sonrası izotropik vektörler üzerinden üretilmelidir.

### P1 (Yüksek Öncelik — 500k Ölçeği için Bellek ve Hız)
1. **İki Aşamalı Asimetrik Arama (`1-bit / 2-bit` RAM Ön Filtre + Diskten `Rescoring`):**
   * `gemini-embedding-001` (3072d) için **1-bit BQ** (192 MB / 500k vektör, 32× sıkıştırma) + `oversampling=3.0`; `bge-m3` (1024d) için **2-bit BQ** (128 MB / 500k) veya **`int8` skaler kuantizasyon** (512 MB / 500k) tercih edilmelidir.
   * İlk aday listesi RAM'deki kompakt ikili/`int8` indeksten çekilmeli, ardından yalnızca top-$k \times \text{oversampling}$ adayın ham vektörleri SQLite `embedding_blob` veya `mmap` deposundan okunarak kesin kosinüs/CSLS skoruyla yeniden puanlanmalıdır.
2. **`USearch` `view=True` (`mmap`) İndeks Katmanı:** SQLite'taki tam tarama (*brute-force*) yerine `USearch` ile `dtype="i8"` veya `dtype="b1"` indeks dosyası oluşturulup sorgu sırasında `Index.restore(..., view=True)` ile bellek eşlemeli olarak açılmalıdır.

### P2 (İleri Optimizasyon — RaBitQ ve DiskANN / FAISS)
1. **RaBitQ / Ortogonal Rotasyon Entegrasyonu:** İkili kuantizasyon öncesi `apply_abtt` çıktısına sabit seed'li bir ortogonal rotasyon (Hadamard veya QR ortogonal matrisi) uygulanarak `bge-m3` (1024d) üzerinde 1-bit recall'ı artırılabilir.
2. **Milyon+ Ölçeği İçin FAISS `OnDiskInvertedLists` / DiskANN:** Koleksiyon 1M+ fotoğrafa ulaştığında, `IVF-PQ` + `OnDiskInvertedLists` veya tek katmanlı Vamana (DiskANN) grafiği ile indeks belleği sabit tutulabilir.

---

## 4. Kaynaklar ve Referanslar

| Kaynak / Başlık | Yazar / Kurum | Konu & Katkı | URL |
| :--- | :--- | :--- | :--- |
| **RaBitQ: Quantizing High-Dimensional Vectors with a Theoretical Error Bound for Approximate Nearest Neighbor Search** | Jianyang Gao, Cheng Long (SIGMOD 2024) | Teorik hata sınırlı 1-bit rastgele rotasyonlu ikili kuantizasyon | https://arxiv.org/abs/2405.12497 |
| **Practical and Asymptotically Optimal Quantization of High-Dimensional Vectors (Extended RaBitQ)** | Jianyang Gao, Cheng Long (SIGMOD 2025) | 2-bit / 4-bit / çok-bitli asimptotik optimal vektör kuantizasyonu | https://arxiv.org/abs/2409.09913 |
| **All-but-the-Top: Simple and Effective Postprocessing for Word Representations** | Jiaqi Mu, Suma Bhat, Pramod Viswanath (ICLR 2018) | Anizotropi, global ortalama çıkarma ve üst temel bileşen (ABTT) temizliği | https://arxiv.org/abs/1702.01417 |
| **Qdrant Quantization Documentation** | Qdrant | 1-bit, 1.5-bit, 2-bit BQ, asimetrik kuantizasyon, `oversampling` & `rescoring` | https://qdrant.tech/documentation/guides/quantization/ |
| **USearch: Smaller & Faster Single-File Vector Search Engine** | Unum Cloud | `dtype="b1"` / `"i8"` / `"f16"` ve `view=True` (`mmap`) bellek eşlemeli HNSW | https://github.com/unum-cloud/usearch |
| **FAISS Wiki: Storing IVF Indexes on Disk** | Meta AI (FAISS) | `OnDiskInvertedLists`, `IO_FLAG_MMAP` ve disk tabanlı `IVF-PQ` | https://github.com/facebookresearch/faiss/wiki/On-disk-storage |
| **DiskANN: Fast Accurate Billion-point Nearest Neighbor Search on a Single Node** | Subramanya et al. (Microsoft Research, NeurIPS 2019) | Vamana tek katmanlı grafik ($R, L, \alpha$) ve SSD tabanlı ANN mimarisi | https://github.com/microsoft/DiskANN |
