# Yerel sahne incelemesi / Offline scene review

## TL;DR (AI Hızlı Özet)

Bu bağımsız araç, yerel CLIP modeliyle 20 sahne türü arasında seçim yapar. Etiketler inceleme amaçlıdır. Google hesabına bağlanmaz ve albüm planını değiştirmez.

**Bağımlı/İlgili Dosyalar:** [Modül](../../src/scene_review.py) · [Testler](../../tests/test_scene_review.py) · [README](../../README.md)

## Kurulum ve çalıştırma

Proje ortamına isteğe bağlı `onnxruntime>=1.18` ve `tokenizers>=0.21,<0.22` paketlerini kurun. CLIP ViT-B/32 modelinin birbiriyle uyumlu ONNX görsel ve metin kodlayıcılarını ve tokenizer dosyasını güvenilir yerel kaynaktan hazırlayın. Araç model indirmez.

- `vision.onnx` girdisi `pixel_values`, ilk çıktı görüntü vektörüdür.
- `text_model_quantized.onnx` girdisi `input_ids`, ilk çıktı metin vektörüdür.
- `tokenizer.json` CLIP sözlüğünü kullanır. Dolgu için 49407 kullanılır.

Özel çalışma klasöründeki `data/input.json` dosyasında her anonim anahtarın karşısına bir fotoğraf veya sıralı dört kare koyun. Yollar bu dosyanın dizinine göre çözülür. Video kareleri önceden hazırlanmalıdır.

```json
{"p1":["photo.jpg"],"v1":["frame0.jpg","frame1.jpg","frame2.jpg","frame3.jpg"]}
```

```powershell
python -m src.scene_review data/input.json --models .cache/video-runtime --gallery --language tr
```

Sonuçlar `input.scenes.json` ve isteğe bağlı `input.scenes.html` dosyalarına yazılır. Galeri gömülü fotoğraflar içerir. Bu dosyaları ve `.scene-cache` klasörünü özel tutun. Aynı komutu tekrar çalıştırmak tamamlanan girdilerin puanlarını yeniden kullanır. İçerik, model, metin kalıpları veya işlem sürümü değişirse ilgili puanlar yeniden hesaplanır.

## Karar sınırları

Üç İngilizce ifade kalıbından üretilen vektörlerin ortalamasıyla her kare puanlanır. En iyi ortalama kosinüs benzerliği en az 0,22 ve ilk iki sınıf arasındaki fark en az 0,02 olmalıdır. Videoda en az üç kare aynı sınıfı desteklemelidir. Eşikler sezgiseldir. Etiket sayısı model doğruluğunu ölçmez. Otomatik albüm yazımı için kullanılmamalıdır.

## English quick start

Prepare the three matching CLIP ViT-B/32 files above and install the optional scene dependencies. Use the example manifest with paths relative to its folder and run the command with `--language en`. The tool reads one photo or four pre-extracted frames per entry. Repeating the command resumes from the local score cache. The optional HTML embeds private thumbnails. A scene suggestion never authorizes an album change.

## Albüm önerisi

[Albüm karar modülü](../../src/album_fusion.py) planlayıcıdan bağımsız bir Python arayüzüdür. Varsayılan CLI akışı değişmez. Girdi olarak aynı albüm sırasına göre düzenlenmiş, merkezlenmiş ve birim uzunluğa getirilmiş DINO ve CLIP vektörleri kullanılır. Her model için `album_scores` çağrılır. Referanslar en az üç farklı örnek içermelidir. Kullanıcının seçtiği örnek hedef grupta bulunur. `corrections` aynı örneği reddedilen albümle eşler. Sönümlü Rocchio düzeltmesinden sonra merkez ve en yakın üç örnek eşit ağırlık alır.

`AlbumFusion.decide` her karede DINO ve CLIP puanlarını %60 ve %40 oranında birleştirir. Kare ortalamasının ağırlığı %85, çekimin iki yanındaki 15 dakikalık komşuluğun ağırlığı %15’tir. Sahne etiketi belge veya hedefte hiç desteklenmeyen bir sınıfsa öneri bekletilir. Etiket yoksa `plan_item` en az üç komşu, 0,75 bağlam desteği ve 0,20 sıralama farkı ister. Bunlar olasılık değil, inceleme eşikleridir.

Çağıran taraf güncel uygun albümleri, hassasiyet ve sahiplik kontrollerini, algısal karma mesafesini, bağlam çatışmalarını ve yeniden örnekleme kararlılığını sağlamalıdır. [Testler](../../tests/test_album_fusion.py) bekletme koşullarını gösterir. Modülün ağ erişimi ve hesap yazma yetkisi yoktur.

## Index

[Artımlı dizin](../../src/vector_index.py) ayrı bir klasör izleme servisi çalıştırmaz. Tarama, yerel klasör veya Takeout içe aktarma, görsel analiz ve `plan --fusion` aşamalarında çalışır. Yeni medya bu aşamalardan birinde görüldüğünde dizine alınır. Ana planın atama durumu dizin yenilemeyle değişmez.

- Windows x64, macOS 14+ arm64 ve Ubuntu x64 [RC3 paketleri](desktop-rc3.md) model dosyalarını paket içinden okur. Kaynak kurulumda `onnxruntime`, `tokenizers>=0.21,<0.22` ve `imageio-ffmpeg==0.6.0` gerekir. Profil veritabanının yanındaki `fusion-models` klasöründe [sabitlenmiş dört dosyayı](../../tools/model_assets.py) bulundurun.
- Önbellek aynı profilin `fusion-cache.db` dosyasında tutulur. Model özeti, işlem sürümü veya dosya yolu, boyutu ve zaman damgaları değiştiğinde ilgili vektörler yeniden hesaplanır. Dosya içeriğinin aynı boyut ve zaman bilgileriyle değiştirilmesi algılanmayabilir. Yeni girdiler 12’li gruplar halinde saklanır. Kesintiden sonra tamamlanan gruplar kullanılır.
- Vektör değişirse merkezleme ve `fusion-inputs.npz` yayını tüm seçili küme için tekrarlanır. Aynı girdilerde model yüklenmez. `fusion-excluded.json` isteğe bağlı özel medya anahtarı listesidir. Bu dosyalar ve kare önbelleği paylaşılmamalıdır.
- Yerel MP4 ve MOV dosyaları için dört kare çıkarılır. Google taramasında yalnızca kapak varsa kapak vektörü tutulur ve video önerisi ertelenir. Tam video otomatik indirilmez. Dört yerel kare hazır olduğunda sonraki güncelleme bunları algılar.
- Windows builds use PyInstaller and PowerShell 7. Install the [workflow dependencies](../../.github/workflows/desktop.yml) and place verified model files under `.cache/video-runtime` before running `python -m tools.windows_candidate`. The Windows CI job downloads pinned public model files during packaging. Neither a cloud account nor network access is needed for local vector inference.

## Fusion

[Entegrasyon](../../src/fusion_plan.py) mevcut planın yalnızca atanmamış girdilerine `candidate_albums` altında öneri ekler. Hesap veya ağ erişimi gerektirmez. Standart `plan` komutu ayrı çalışır.

```powershell
python main.py plan --fusion --output data/review-only.json
python main.py plan --fusion
python main.py ui
```

İlk komut ayrı kopya üretir. İkinci komut ana planın önerilerini günceller. Paneldeki **İşlemler → Önerileri yenile** aynı işlemi sunar. **Albüm önerileri** filtresi, öneri varsa görünür. Çevrimdışı HTML bir anlık görüntüdür. Tercihlerin SQLite’a yazılması için yerel sunucu üzerinden kaydedin. Bu işlem Google Fotoğraflar’a yazmaz.

**Öğrenme.** Yenileme sırasında `user_feedback` içindeki tercihler, başlangıç tercihlerini aynı medya anahtarı için geçersiz kılar. Başka bir hedef seçmek eski öneriye olumsuz, yeni hedefe olumlu örnek verir. Tek başına reddetmek yalnızca ilgili eşleşmeyi engeller. Elle atanmış veya hariç tutulmuş öğeler yeniden atanmaz. Vektörleri olan örnekler sonraki yenilemede Rocchio düzeltmesine ve zaman çizelgesine katılır. Model ağırlıkları değiştirilmez.

**Local input contract.** Place a trusted `fusion-inputs.npz` next to the profile database. The index is private and specific to a collection. With local model files installed, refresh also updates the index. Without those files the existing snapshot remains usable. No runtime model downloads. A scene JSON alone is insufficient.

- `keys` is a unique string array. `dino` and `clip` are aligned, centered, unit-normalized float matrices. Pickle is disabled.
- `meta` is a scalar JSON string. `refs` maps album keys to lists of reference keys. `preferences` maps each initial manual example to a pair of accepted and prior album keys. A missing prior key is null.
- `queries` maps media keys to one image or four ordered frame keys. `scenes` maps keys to scene IDs or null. `dedup` holds the expected deduplication key per query. `conflicts` holds the number of known context conflicts per query.
- Scores are local evidence, not probabilities. At least 18 of 20 reference resamples must keep the target. The [offline tests](../../tests/test_fusion_plan.py) include a synthetic input example.
