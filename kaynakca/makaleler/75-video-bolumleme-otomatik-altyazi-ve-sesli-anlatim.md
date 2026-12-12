# Alan 75: Video Bölümleme, Otomatik Altyazı ve Filmstrip Önizleme

*Katalog ID:* **K-150**, **K-151** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/vision_analyzer.py`, `src/preview_report.py`, `src/db_schema.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 `PySceneDetect` Sahne Değişimi Bölümleme ve `faster-whisper` WebVTT (**K-150**)
Uzun aile ve gezi videoları (5–20 dk) tek bir ham dosya olarak kaldığında hem taranması hem de Web Kontrol Paneli'nde incelenmesi zordur:
- **`PySceneDetect` (`ContentDetector`):** Görsel kesme ve sahne geçişlerini tespit ederek videoyu mantıksal alt-bölümlere (chapters) ayırır.
- **`faster-whisper` + WebVTT (`transcript.vtt`):** CTranslate2 tabanlı yerel ASR ile video içi konuşmalar zaman damgalı WebVTT altyazısına dönüştürülür ve FTS5 üzerinden aranabilir hale gelir.

### 1.2 Hover Önizleme İçin Sprite Sheet ve `#xywh=` WebVTT (**K-151**)
- **Filmstrip Sprite Sheet (`sprite.jpg`):** FFmpeg ile her 5 saniyede bir `160×90` küçük kare çıkarılıp tek bir ızgara görseline (`sprite.jpg`) birleştirilir ve `seek_thumbnails.vtt` (`sprite.jpg#xywh=x,y,w,h`) ile eşlenir. Böylece Web Kontrol Paneli'nde tüm videoyu indirmeden zaman çubuğu üzerinde anlık kare önizlemesi sağlanır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/vision_analyzer.py` | Video anahtar kare seçiminde `PySceneDetect` sahne sınırlarını kullanarak her sahneden 1 temsili kare al. |
| **P1** | `src/preview_report.py` | Yerel video önizlemeleri için `160×90` sprite sheet + `#xywh=` WebVTT hover önizleme desteği ekle. |
| **P2** | `src/db_schema.py` | `faster-whisper` ile üretilen video altyazı metinlerini `photos_fts` indeksine bağla. |

---

## 3. Kaynaklar
- **K-150:** *PySceneDetect* Content-Aware Scene Chaptering & *faster-whisper* WebVTT Subtitling
- **K-151:** HTML5 Video Hover Preview — FFmpeg Thumbnail Sprite Sheets & `#xywh=` WebVTT Spatial Media Fragments
