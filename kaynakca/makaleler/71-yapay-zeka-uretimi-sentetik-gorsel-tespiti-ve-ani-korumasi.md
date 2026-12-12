# Alan 71: Yapay Zekâ Üretimi (Sentetik) Görsel Tespiti ve Anı Koruması

*Katalog ID:* **K-142**, **K-143** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/contact_sheet.py`, `src/vision_analyzer.py`, `src/db_schema.py`, `src/cluster_planner.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 C2PA/EXIF Olmayan Sentetik Görsellerin Frekans ve CLIP Özellikleriyle Tespiti (**K-142**)
WhatsApp veya sosyal medyadan indirilen Midjourney/DALL-E/Flux görsellerinde genellikle C2PA veya EXIF üretici etiketi silinmiş olur.
- ***Synthbuster* (Bammey, 2023/2024):** Difüzyon modellerinin üst-örnekleme (upsampling) katmanlarının Fourier (FFT) spektrumunda bıraktığı periyodik artık izlerini analiz eder.
- ***UnivFD* (Universal Fake Detection) & *DIRE*:** Önceden eğitilmiş CLIP görsel gömme uzayı üzerinde doğrusal sınıflandırıcı (linear probe) veya difüzyon yeniden yapılandırma hatası kullanarak görülmemiş yeni üretici modellere bile genelleme yapar.

### 1.2 JPEG Sıkıştırma Dayanıklılığı ve Anı Albümü Yalıtımı (**K-143**)
- **JPEG Yeniden Sıkıştırma Etkisi:** *"Fake or JPEG?"* çalışmasının gösterdiği gibi, sosyal medya JPEG sıkıştırması yüksek frekanslı spektral izleri zayıflatır; bu nedenle spektral dedektörlerin CLIP tabanlı anlamsal/doku özellikleriyle birleştirilmesi gerekir.
- **Yıkıcı-Olmayan Yalıtım:** Tespit edilen sentetik görseller (`is_synthetic_ai = 1`) silinmez; yalnızca gerçek aile/gezi albümlerine karışması engellenerek ayrı bir **"AI & Sentetik Görseller"** sanal görünümünde toplanır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/db_schema.py`, `src/cluster_planner.py` | `photos` tablosuna `is_synthetic_ai INTEGER DEFAULT 0` alanı ekleyip sentetik görsellerin gerçek gezi/aile albümlerine girmesini engelle. |
| **P1** | `src/contact_sheet.py` | C2PA/EXIF üretici etiketi olmayan kareler için hafif FFT spektral + CLIP linear-probe `is_synthetic_ai` ön-sınıflandırıcısı ekle. |
| **P2** | `src/preview_report.py` | Web Kontrol Paneli'nde `AI & Sentetik` filtresi sun. |

---

## 3. Kaynaklar
- **K-142:** Bammey (2023/2024) — *Synthbuster*, *DIRE* (Wang et al.) & *UnivFD* CLIP-Based Universal Fake Detection
- **K-143:** *Fake or JPEG?* — Compression Robustness in AI-Generated Image Forensics
