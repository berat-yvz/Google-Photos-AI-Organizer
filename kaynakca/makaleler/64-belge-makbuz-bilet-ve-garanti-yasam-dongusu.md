# Alan 64: Belge, Makbuz, Bilet ve Garanti Yaşam Döngüsü

*Katalog ID:* **K-128**, **K-129** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/vision_analyzer.py`, `src/contact_sheet.py`, `src/db_schema.py`, `src/cluster_planner.py`, `src/preview_report.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Geçici (Ephemeral) Yardımcı Kareler ve Akıllı Telefon Galeri Yaşam Döngüsü (**K-128**)
Akıllı telefon galerilerindeki görsellerin büyük bir bölümü anı fotoğrafı değil, **geçici işlevsel (ephemeral utility)** karelerdir: otopark yeri fotoğrafı, uçak biniş kartı, konser bileti QR kodu, kargo takip ekran görüntüsü veya geçici ürün etiketi.
- **Zaman Aşımı (TTL) Tabanlı Yaşam Döngüsü:** Bu kareler yakalandıktan sonraki ilk birkaç gün/saat kritikken, etkinlik tarihi geçtikten sonra anı albümlerini kirleten kalıcı gürültüye dönüşür.
- **Yıkıcı-Olmayan İzolasyon:** `detect_zero_token_noise` ve hafif OCR/belge sınıflandırıcısı tarafından yakalanan kareler asla silinmez; bunun yerine `ephemeral_utility` veya `receipt_document` alt-türüyle ana anı akışından yalıtılır ve Web Kontrol Paneli'nde ayrı bir **"Belgeler & Geçici Kareler"** sekmesinde sunulur.

### 1.2 Fatura, Garanti Belgesi ve Biletlerin Yapısal Çıkarımı (**K-129**)
- **OCR-Free / Hafif Belge Modelleri:** *Donut* ve *LayoutLMv3* veya yerel VLM JSON çıktısı ile fiş/fatura karelerinden `vendor`, `date`, `total_amount` ve `warranty_months` alanları çıkarılabilir.
- **Otomatik Sanal Koleksiyon:** Tarih veya tutar içeren belgeler tema albümlerine karıştırılmadan kendi sanal dizinlerinde aranabilir hale getirilir.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/vision_analyzer.py`, `src/db_schema.py` | `noise_reason` alanını `ephemeral_ticket`, `receipt_invoice`, `ui_screenshot` alt-türleriyle zenginleştirip bu karelerin ana tema albümlerine sızmasını kesin engelle. |
| **P1** | `src/preview_report.py` | Web Kontrol Paneli'nde `Belgeler & Geçici Kareler` için salt-okunur filtre sekmesi ve satıcı/tarih bazlı hızlı arama sun. |
| **P2** | `src/cluster_planner.py` | Süresi geçmiş bilet/QR kareleri için kullanıcıya yalnızca bilgi amaçlı "Arşivlenebilir Geçici Kareler" raporu üret (otomatik silme yapmadan). |

---

## 3. Kaynaklar
- **K-128:** Smartphone Gallery Lifecycle, Ephemeral Utility Captures & Screenshot/Receipt Clutter Studies
- **K-129:** *Donut* / *LayoutLMv3* Document Understanding & Structured Receipt/Warranty Extraction Patterns
