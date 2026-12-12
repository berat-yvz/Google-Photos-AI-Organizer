# Alan 70: Yeşil Yapay Zekâ, Karbon ve Enerji Verimli İndeksleme

*Katalog ID:* **K-140**, **K-141** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/vision_analyzer.py`, `src/database.py`, `src/maintenance.py`, `config.yaml`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Karbon-Farkındalıklı Zamanlama ve `CodeCarbon` Telemetrisi (**K-140**)
Büyük fotoğraf kütüphanelerinde yerel VLM/embedding çıkarımı veya gece toplu işleri önemli elektrik tüketimine yol açar:
- **Zamansal Kaydırma (*Temporal Shifting*):** *Green Software Foundation* ve *CarbonEdge* yaklaşımlarına göre acil olmayan gece indeksleme işleri (ör. 50.000 fotoğrafın yerel Ollama VLM ile taranması), şebekenin yenilenebilir enerji payının yüksek olduğu saatlere kaydırılabilir.
- **`CodeCarbon` ile Ölçüm:** RAPL (CPU) ve NVML (GPU) üzerinden kWh ve $\text{gCO}_2\text{eq}$ ölçümü yapılarak nicemleme (`Q4_K_M`) ve `3×3` contact-sheet paketlemesinin gerçek enerji tasarrufu doğrulanır.

### 1.2 Sıfır-Token Ön-Eleme ile Enerji ve Maliyet Tasarrufu (**K-141**)
- `detect_zero_token_noise`, `RAW+JPEG` birleştirme ve `3×3` contact-sheet paketlemesi yalnızca API kotasını değil, aynı zamanda **Wh/fotoğraf** enerji tüketimini de %60–85 oranında düşürür.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/vision_analyzer.py`, `src/database.py` | `api_usage_log` ve `estimate` çıktısında sıfır-token ön-eleme ile önlenen çağrı sayısını (`saved_api_calls`) ve tahmini enerji tasarrufunu raporla. |
| **P1** | `config.yaml`, `src/maintenance.py` | İsteğe bağlı `CodeCarbon` entegrasyonuyla yerel çıkarım Wh / $\text{gCO}_2\text{eq}$ telemetrisi ekle. |
| **P2** | `src/job_runner.py` | Gece zamanlı toplu işlerde şebeke karbon yoğunluğu veya düşük tarife saat penceresi desteği sun. |

---

## 3. Kaynaklar
- **K-140:** *CodeCarbon* & *Green Software Foundation* — Carbon-Aware Temporal Shifting & Local Inference Telemetry
- **K-141:** *CarbonEdge* & Early-Exit / Quantized Local VLM Energy Efficiency Studies
