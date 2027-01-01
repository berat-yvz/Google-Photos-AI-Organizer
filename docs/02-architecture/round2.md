# v1.2 ikinci tur ölçümleri

## TL;DR (AI Hızlı Özet)
100K kaydın SQLite yazımı 9,32 saniyeden ayrı işlemlerle 8,24 ve birleşik işlemlerle 6,30 saniyeye indi. Panelin ilk açılışı 1,15 saniyeden 0,68 saniyeye düştü. Katı eşik seçildiğinde erken birleşen yakın temalar ayrıldı.

**Bağımlı/İlgili Dosyalar:** [Ham ölçümler](../../benchmarks/round2-results.json) · [SQLite ve Chrome](../../benchmarks/round2.py) · [Kümeleme](../../benchmarks/mixed.py) · [İlk tur](scale-validation.md)

## SQLite

Aynı Windows makinesinde her koşuda yeni bir geçici veritabanı kullanıldı. 500 kayıtlık 200 partide fotoğraf, Türkçe analiz, FTS5, 768 boyutlu float32 vektör ve imleç yazıldı. Süre yalnızca veritabanı yöntemlerini kapsar. İlk turdaki üretim dahil süreyle doğrudan kıyaslanmamalı.

| 100K | 1 (s) | 2 (s) | 3 (s) | Medyan (s) | Son WAL (MiB) |
|---|---:|---:|---:|---:|---:|
| Önce | 9,584 | 9,319 | 9,230 | 9,319 | 5,47 |
| Ayrı işlemler | 8,950 | 7,950 | 8,244 | 8,244 | 5,80 |
| Parti başına tek işlem | 6,162 | 6,296 | 6,344 | 6,296 | 6,05 |

Analiz yazımı 64 satırlık parametreli SQL ifadelerine bölündü. İç yöntemler dış yazma işlemini erken kapatmıyor. Tarama imleci ve fotoğraflar birlikte kaydediliyor. Ağ beklemesi sırasında kilit tutulmuyor. Birleşik ölçüm aynı anda hazır verileri kapsar. Gerçek iş akışında tarama, görsel analiz ve vektör üretimi ayrı zamanlarda gerçekleşebilir. Son WAL boyutu tepe değeri değildir. Son DB yaklaşık 422 MiB. Her açılış kontrolünde 100 bin vektör, Türkçe arama, son imleç ve quick_check doğrulandı.

## Kümeleme

Her satır 7, 42 ve 83 tohumlarının medyanıdır. Her arşivde 6.000 kayıt, 128 boyut, 48 dengesiz tema, seri çekimler ve %5 bağımsız aykırı öğe var. Karma profilde konum yaklaşık %65, an bilgisi %35 eksik. Seyrek profilde her fotoğraf ayrı an kabul edilerek grafik yolu zorlandı.

| Profil | ARI önce → sonra | NMI önce → sonra | B-Cubed F1 önce → sonra | Hatalı birleşen çift | Hatalı ayrılan çift |
|---|---|---|---|---|---|
| Yakın temalar | 0,9088 → 1 | 0,9288 → 1 | 0,839 → 1 | 258.338 → 0 | 55.830 → 0 |
| Karma | 0,9481 → 0,9481 | 0,9550 → 0,9550 | 0,9500 → 0,9500 | 0 → 0 | 165.168 → 165.168 |
| Seyrek | 0,9306 → 0,9306 | 0,9470 → 0,9470 | 0,9423 → 0,9423 | 0 → 0 | 224.218 → 224.218 |

Yakın temalarda her iki sürümde uzaklık eşiği 0,05. İlk aşama daha önce 0,88 benzerlikte geri alınamaz birleşme yapabiliyordu. Artık bu ayarda en az 0,95 gerekiyor. Diğer profillerde varsayılan 0,14 değişmedi. Benzerlik eşiğini genel olarak gevşetmek ayrı temaları birleştirebileceği için kalan ayrılma hataları ayrıca incelenmeli.

## Çevrimdışı Chrome paneli

Chrome 159, 100 bin işlem, 100 albüm, 64 boyutlu vektörler ve 10 bin gömülü küçük resim kullanıldı. 100 sentetik renk örneği tekrarlandı. Geri kalanında yer tutucu vardı. İlk açılış dosyaya gezinmeden ilk kapak ve iki çizim karesine kadar ölçüldü. Tıklamalar da iki çizim karesi içerir. Üç bağımsız süreçteki medyanlar aşağıdadır.

| Ölçüm | Önce | Son |
|---|---:|---:|
| Dosya (MiB) | 62,04 | 27,52 |
| HTML üretimi (s) | 5,042 | 4,654 |
| Python süreç tepe belleği (MiB) | 602,16 | 457,56 |
| Açılış (s) | 1,152 | 0,677 |
| Yeni albüm filtresi (ms) | 22,1 | 26,5 |
| Fotoğraf dizini (ms) | 263,6 | 76,1 |
| Öncelikli inceleme (ms) | 298,5 | 38,1 |
| İlk fotoğraf sayfası kartları | 4.800 | 384 |
| Fotoğraf görünümü DOM öğeleri | 56.207 | 5.335 |
| JS belleği, açılış (MiB) | 69,31 | 67,20 |
| JS belleği, öncelikli inceleme (MiB) | 66,66 | 80,36 |

4.000 üzeri işlemlerde alan adları bir kez yazılıyor. Üstveri 500 kayıtlık parçalarla okunuyor. Büyük planlarda benzerlik matrisi bloklara ayrıldı. Fotoğraf dizini sayfada sekiz grup gösteriyor. Albüm içi sayfalar en fazla 240 kartla sınırlı. Geri alma yalnızca etkilenen kayıtları saklıyor. Tüm koşularda 5.264 öncelikli kayıt bulundu. Son koşularda ikinci sayfada dışlama ve geri alma da denetlendi.

Basit filtre ve inceleme anındaki JS belleği arttı. Çöp toplama zorlanmadı. Yalnızca son sürümde Chrome süreçlerinin çalışma kümesi toplamı açılışta 874,7, fotoğraflarda 928,1 ve incelemede 950,9 MiB ölçüldü. Paylaşılan sayfalar birden çok kez sayılabilir. Önceki sürümle toplam tarayıcı RAM karşılaştırması yapılamaz. Tamamı farklı 100 bin görselli arşiv, canlı hesap ve mobil tarayıcılar bu deneye dahil değil.

## Tekrarlama

Proje sanal ortamında her komut ayrı süreçte çalıştırılır. Chrome yerel kurulu olmalıdır. Ham veride before başlangıcı, standalone ayrı işlemleri, atomic birleşik yazımı ve ara paneli, final ise son Chrome ölçümlerini gösterir. Başlangıç verisi değişikliklerden önceki çalışma ağacına aittir.

~~~powershell
foreach ($i in 1..3) {
    .\.venv\Scripts\python.exe -m benchmarks.round2 writes standalone
    .\.venv\Scripts\python.exe -m benchmarks.round2 writes atomic
    .\.venv\Scripts\python.exe -m benchmarks.round2 panel atomic
}
.\.venv\Scripts\python.exe -m benchmarks.mixed
~~~
