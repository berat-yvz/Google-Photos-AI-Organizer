# v1.2 üçüncü tur doğrulaması

## TL;DR (AI Hızlı Özet)
Gerçek arşivden izole edilen örnekte albüm üyeliğiyle uyum, eşik seçimine duyarlı. Kümeleme varsayılanları korundu. Chrome’da fotoğraf görünümünün JavaScript belleği yaklaşık %65 azaldı. Tekrarlı gezinmede toplam süreç belleğindeki kazanç sınırlı kaldı.

**Bağımlı/İlgili Dosyalar:** [İkinci tur](round2.md) · [Tarayıcı ölçümü](../../benchmarks/browser_memory.py) · [Panel üretimi](../../src/preview_report.py) · [Kümeleme](../../src/clustering.py)

## Yerel doğrulama

Kaynak veritabanının WAL dosyası yokken dosya düzeyinde kopya alındı. Gerçek dosyalarda güncelleme yapılmadı. Kümeleme sorgusu kopyada salt okunur çalıştı. Plan çıktısı için yalnızca kopyada küçük resim yolları değiştirildi. Kaynak veritabanı, plan ve önizlemenin SHA-256 değerleri karşılaştırıldı. Gerçek fotoğraf, albüm adı, tanımlayıcı ve vektörler rapora veya pakete dahil edilmedi.

Tek albümde bulunan, modeli kayıtlı ve aynı boyuttaki vektörler kullanıldı. Medya anahtarı sırasıyla tek bileşenli ABTT uygulandı. Aynı veriyle yoğun ve seyrek yollar karşılaştırıldı. Albüm üyeliği yaklaşık referanstır. Etiketlerin bağımsızlığı ve model eğitiminden ayrıklığı garanti edilemez. Bu, tam planlama veya elle etiketlenmiş doğruluk testi değildir.

| Yöntem | Minimum benzerlik | ARI | NMI | B-Cubed F1 | Kapsama |
|---|---:|---:|---:|---:|---:|
| Yoğun | 0,25 | 0,4015 | 0,6932 | 0,5096 | %99,48 |
| Seyrek | 0,25 | 0,4243 | 0,6931 | 0,5326 | %99,11 |
| Seyrek | 0,35 | 0,3521 | 0,7006 | 0,4728 | %98,12 |
| Seyrek | 0,45 | 0,2698 | 0,7009 | 0,3841 | %95,58 |
| Seyrek | 0,55 | 0,1758 | 0,6916 | 0,3016 | %88,60 |

Kapsama, birden fazla üyesi olan kümelere düşen öğelerin oranıdır. Seyrek yol için deneyde geçiş eşiği 1.000, yoğun yol için 5.000 seçildi. Hem ilk hem son koşuda beş yapılandırma aynı sonuçları verdi. 0,35 eşiği yanlış birleşmeleri azaltırken yanlış ayrılmaları artırdı. Sadece NMI ile seçim yapılmadı.

## Chrome ve tek dosyalık çıktı

Aynı planın önceki ve yeni HTML dosyaları çevrimdışı Chrome’da dönüşümlü olarak üçer kez açıldı. Her ölçümde yeni tarayıcı, 1280 × 800 pencere ve aynı yerel JPEG içerikleri kullanıldı. Görüntüler ve tüm işlem alanları sıra dahil karşılaştırıldı. Büyük çevrimdışı çıktılarda 1.000 öğeden sonra JPEG verileri betik kodundan ayrılıyor. 64 öğelik bloklar gerektiğinde okunuyor. Yalnızca son blok JavaScript önbelleğinde tutuluyor. Küçük dosyaların biçimi ve sunucu bağlantıları korunuyor.

| Medyan | Önce | Sonra |
|---|---:|---:|
| İlk kapağa kadar (ms) | 366 | 258 |
| Boş Chrome süreçleri (MiB) | 651,4 | 648,9 |
| Kapaklar (MiB) | 787,8 | 743,0 |
| Fotoğraflar (MiB) | 838,2 | 788,2 |
| Üç inceleme ve dönüş sonrası (MiB) | 865,0 | 859,7 |
| Kapaklarda JS belleği (MiB) | 14,75 | 6,24 |
| Fotoğraflarda JS belleği (MiB) | 15,64 | 5,42 |
| Üç dönüş sonrası JS belleği (MiB) | 11,87 | 5,16 |

Chrome çalışma kümesi işlem toplamıdır. Paylaşılan sayfalar mükerrer sayılabilir. Ölçümler belirli anlardaki bellek kullanımını gösterir. Bunlar tepe bellek değerleri değildir. Boş tarayıcı her koşuda düşüldüğünde fotoğraf görünümünün ek maliyeti medyan 185,0 MiB’den 139,2 MiB’ye indi. Üç dönüş sonrasında fark yaklaşık 2,5 MiB ile sınırlı kaldı. Önceki turun 100K sentetik ölçümü farklı bir veri setidir.

## Yeniden çalıştırma

İki yerel HTML dosyası ile sanal ortamda aşağıdaki komut kullanılabilir. Yalnızca güvenilen çevrimdışı panel çıktıları kullanılmalıdır. Çıktılar sırayla önceki ve sonraki sürüme aittir.

~~~powershell
.\.venv\Scripts\python.exe -m benchmarks.browser_memory once.html sonra.html
~~~

## Windows x64 paketi

PyInstaller 6.22.3 ve Python 3.13.9 ile oluşturulan imzasız ZIP 124.776.179 bayt. SHA-256 değeri `e45168c5cdd98214eb806d8da0a6b80fed99b3a6dd01c46ad5b4639490e787ab`. ZIP bütünlüğü, gömülü şablonların kaynakla eşitliği, ayrı dizine açılan uygulamanın yardım komutu, panel, durum, hesap ve iş uçları doğrulandı. Derlenmiş uygulamada çevrimdışı altın set çalıştı. PyInstaller paketleme sırasında pycparser.lextab, pycparser.yacctab, tzdata ve scipy.special._cdflib modüllerini bulamadığını bildirdi. Temiz Windows sanal makinesi, kod imzası ve canlı hesap doğrulaması kapsam dışındaydı.
