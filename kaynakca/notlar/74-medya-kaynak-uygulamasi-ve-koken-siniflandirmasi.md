# Alan 74: Medya Kaynak Uygulaması ve Köken (*Provenance*) Sınıflandırması

*Katalog ID:* **K-148**, **K-149** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/metadata_utils.py`, `src/contact_sheet.py`, `src/cluster_planner.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Dosya Adı ve EXIF `Make`/`Model`/`Software` İmzalarıyla Kaynak Tespiti (**K-148**)
Bir fotoğrafın doğrudan kamera sensöründen mi çıktığı yoksa WhatsApp/Telegram/web üzerinden mi indirildiği, dosya adı ve EXIF izlerinden anlaşılabilir:
- **Doğrudan Kamera Çekimi:** `Make`, `Model`, `DateTimeOriginal` ve OEM dosya adı (`PXL_...`, `IMG_xxxx.JPG`, `YYYYMMDD_HHMMSS.jpg`) tamdır.
- **WhatsApp Standart/HD İletimi:** EXIF (`GPS`, `Make/Model`, `DateTimeOriginal`) silinir ve Android'de dosya `IMG-YYYYMMDD-WAxxxx.jpg` olarak yeniden adlandırılır (tarih çekim değil indirme tarihidir).
- **WhatsApp Belge Modu:** Dosya sıkıştırılmadan bayt-birebir iletilir; tüm EXIF korunur.

### 1.2 Orijinal Kamera Çekimi Önceliklendirmesi ve Çıkartma/Meme Ayıklama (**K-149**)
- **Temsilci/Kapak Önceliği:** Aynı olayda kullanıcının kendi çektiği yüksek çözünürlüklü orijinal kare, gruptan gelen sıkıştırılmış WhatsApp kopyasına göre `cover_media_key` ve temsilci seçiminde önceliklendirilmelidir.
- **Çıkartma/Meme Filtresi:** 512×512 WebP çıkartmalar ve şeffaf PNG'ler anı albümlerinden dışlanır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/metadata_utils.py` | Dosya adı (`IMG-*-WA*`, `PXL_*`, `Screenshot_*`) + EXIF `Make`/`Model` varlığından `source_provenance` (`camera_original`, `whatsapp_compressed`, `downloaded_media`) sınıflandırması üret. |
| **P1** | `src/cluster_planner.py` | Albüm kapağı ve burst kazananı seçiminde `camera_original` karelerine öncelik bonusu ver. |
| **P2** | `src/contact_sheet.py` | 512×512 WebP çıkartmaları ve şeffaf PNG'leri sıfır-token gürültü filtresinde ayıkla. |

---

## 3. Kaynaklar
- **K-148:** Image Provenance Forensics — Camera Originals vs. WhatsApp Standard/HD/Document Metadata Behavior
- **K-149:** EXIF `Make`/`Model`/`Software` & OEM Filename Pattern Classification
