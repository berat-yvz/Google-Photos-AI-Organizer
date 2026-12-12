# Alan 66: Çoklu Çözünürlük Piramidi ve Kaba-İnce (Coarse-to-Fine) Ön-Kümeleme

*Katalog ID:* **K-132**, **K-133** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/clustering.py`, `src/cluster_planner.py`, `src/embeddings.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Kaba-İnce (Coarse-to-Fine) İki Aşamalı Mikrokümeleme (**K-132**)
50.000–200.000+ fotoğraflık kütüphanelerde tüm kareler üzerinde doğrudan $O(N^2)$ tam benzerlik matrisi kurmak hem bellek (RAM) hem de süre açısından darboğaz yaratır:
- **Aşama 1 (Kaba Mikrokümeler):** Önce zaman yakınlığı + GPS hücresi + `dHash` benzerliği ile çok hızlı $O(N \log N)$ mikrokümeler (micro-clusters / BIRCH benzeri) oluşturulur. Örneğin 100.000 fotoğraf ~8.000–12.000 mikrokümeye indirgenir.
- **Aşama 2 (İnce Semantik Graf):** Yalnızca mikroküme temsilcileri (centroid/medoid) üzerinde çok görünümlü semantik graf + FINCH/HDBSCAN çalıştırılır; böylece bellek ve işlem maliyeti **10×–14×** düşer.

### 1.2 İki Aşamalı MRL (Matryoshka) Getirimi ve Bellek-Eşlemeli Tarama (**K-133**)
- **Matryoshka Two-Stage Retrieval:** Tek bir MRL gömme vektörünün ilk 64–128 boyutuyla kaba aday havuzu (top-K) süzülür, ardından yalnızca adaylar üzerinde tam boyutlu (768d/3072d) kosinüs benzerliği hesaplanır. Ek depolama maliyeti sıfırdır.
- **Sıfır-Kopya Vektör Okuma:** `np.frombuffer(..., dtype=np.float32)` ve `np.memmap` ile SQLite `embedding_blob` verileri kopyalanmadan toplu matris çarpımına sokulur.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/clustering.py` | `N > 10_000` kütüphaneler için zaman/GPS/dHash tabanlı kaba mikrokümeleme ön-aşaması ekleyerek $O(N^2)$ bellek patlamasını önle. |
| **P1** | `src/embeddings.py`, `src/cluster_planner.py` | MRL destekli modellerde ilk 128 boyutla hızlı aday eleme + tam boyutla yeniden sıralama (two-stage retrieval) uygula. |
| **P2** | `src/cluster_planner.py` | `embedding_blob` okumasında `np.frombuffer` tabanlı vektörize matris yığını kullanarak RAM ve CPU süresini düşür. |

---

## 3. Kaynaklar
- **K-132:** Coarse-to-Fine Micro-Clustering & Two-Stage Retrieval Cascade Architectures
- **K-133:** Kusupati et al. — *Matryoshka Representation Learning (MRL)* Adaptive Prefix Slicing & Zero-Copy Vector Scanning
