# Alan 65: Anı Videosu (Highlight Reel), Ken Burns ve Slayt Gösterisi Üretimi

*Katalog ID:* **K-130**, **K-131** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/preview_report.py`, `src/cluster_planner.py`, `main.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Yüz-Odaklı `zoompan` (Ken Burns) ve `xfade` ile Çevrimdışı MP4 Anı Videosu (**K-130**)
Kullanıcılar organize edilmiş bir albümü yalnızca Google Fotoğraflar'da görmekle kalmayıp, sevdikleriyle paylaşabilecekleri çevrimdışı bir **MP4 anı videosu (highlight reel)** olarak dışa aktarmak ister.
- **FFmpeg `zoompan` Titreme (Jitter) Sorunu ve Çözümü:** FFmpeg `zoompan` filtresi kırpma kutularını tam sayı piksellere yuvarladığı için 1080p görsellerde mikro titremeye (stutter) yol açar. Çözüm, `zoompan` öncesinde kareyi dahili olarak `scale=8000:-1` gibi yüksek bir tuvale ölçekleyip ardından hedef `1920x1080` çözünürlüğe indirmektir.
- **Yüz-Odaklı Pan/Zoom Yörüngesi:** OpenCV / yüz sınırlayıcı kutusundan alınan normalize merkez koordinatları `(rx, ry)`, `max(0, min(target - (iw/zoom)/2, iw - iw/zoom))` formülüyle kenar taşması olmadan pürüzsüz biçimde yüze odaklanır.
- **`xfade` Geçiş Zamanlaması:** `N` karelik slaytta `N-1` adet `xfade=transition=fade:duration=1.0:offset=...` zinciri ve `setpts=PTS-STARTPTS` ile akıcı geçiş sağlanır.

### 1.2 Donanım Hızlandırmalı Kodlama ve Ritim Senkronizasyonu (**K-131**)
- **Donanım Kodlayıcı Seçimi:** Tüketici dizüstülerinde CPU `libx264` yerine mevcutsa `h264_nvenc` (NVIDIA), `h264_qsv` (Intel QuickSync) veya `h264_videotoolbox` (macOS) kullanılarak dışa aktarım süresi 3–6× hızlandırılır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `main.py`, `src/preview_report.py` | İsteğe bağlı `export-reel --album "<ad>"` CLI komutu için `ffmpeg` varlık kontrolü ve yüz-odaklı `scale=8000:-1` + `zoompan` + `xfade` şablonu tasarla. |
| **P1** | `src/cluster_planner.py` | Anı videosu için albüm içinden en keskin ve en çeşitli 10–20 temsilci kareyi (medoid + MaxMin diversity) otomatik seç. |
| **P2** | `src/preview_report.py` | `h264_nvenc` / `h264_qsv` / `h264_videotoolbox` otomatik algılama ve `libx264` fallback desteği ekle. |

---

## 3. Kaynaklar
- **K-130:** FFmpeg `zoompan` Sub-Pixel Upscaling (`scale=8000:-1`), `xfade` Chaining & Face-Centered Pan/Zoom Math
- **K-131:** Hardware-Accelerated Local Video Encoding (`h264_nvenc`, `h264_qsv`, `h264_videotoolbox`)
