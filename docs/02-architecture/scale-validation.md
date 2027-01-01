# v1.2 sentetik arşiv ölçümleri

## TL;DR (AI Hızlı Özet)
100K kayıtta kalite hesabı medyanı 11,128 saniyeden 0,399 saniyeye indi. Küme üyelikleri üç ölçekte de korundu. Yeni 100K koşularında sürenin yaklaşık %80'i veri üretimi ve SQLite yazımına gidiyor.

**Bağımlı/İlgili Dosyalar:** [Ölçüm kodu](../../benchmarks/scale.py) · [18 ham sonuç](../../benchmarks/scale-results.json) · [Performans durumu](performance-and-status.md)

## Süre ve kaynak tüketimi

Süreler saniye cinsindendir. Bellek süreçlerin tepe çalışma kümesinin medyanı, disk ise bağlantı kapandıktan sonraki SQLite dosyasıdır.

| Kayıt | Sürüm | 1 | 2 | 3 | Medyan | Tepe MiB | Disk MiB |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1K | Önce | 0,162 | 0,170 | 0,172 | 0,170 | 161,383 | 4,379 |
| 1K | Sonra | 0,143 | 0,144 | 0,160 | 0,144 | 161,668 | 4,379 |
| 10K | Önce | 1,277 | 1,243 | 1,315 | 1,277 | 221,164 | 42,156 |
| 10K | Sonra | 1,056 | 1,068 | 1,061 | 1,061 | 221,383 | 42,156 |
| 100K | Önce | 24,368 | 34,060 | 33,704 | 33,704 | 603,500 | 420,715 |
| 100K | Sonra | 10,902 | 10,763 | 11,233 | 10,902 | 601,941 | 420,715 |

| Kayıt | Sürüm | Üretim ve yazma | Yeniden açma | Okuma | Kümeleme | Kalite hesabı |
|---|---|---:|---:|---:|---:|---:|
| 1K | Önce | 0,118 | 0,005 | 0,008 | 0,030 | 0,012 |
| 1K | Sonra | 0,097 | 0,004 | 0,008 | 0,025 | 0,011 |
| 10K | Önce | 0,967 | 0,019 | 0,064 | 0,115 | 0,110 |
| 10K | Sonra | 0,847 | 0,020 | 0,067 | 0,065 | 0,060 |
| 100K | Önce | 18,451 | 0,263 | 0,961 | 2,685 | 11,128 |
| 100K | Sonra | 8,735 | 0,140 | 0,550 | 1,088 | 0,399 |

Aşamaların medyanları bağımsız hesaplandı. Toplamdaki %67,7 düşüş bu makinede gözlenen farktır. Önceki 100K yazma aşaması 10,87–18,87 saniye arasında değişti. Koşular sürüm sırasıyla yapıldı, işletim sistemi önbelleği sıfırlanmadı ve ilk tur sırasında ayrıca 10K cProfile incelemesi çalıştı. Disk ve işlemci yükü ayrıştırılamadığı için toplam farkın tamamı optimizasyona atfedilemez.

## Kalite

| Kayıt | Gerçek / bulunan tema | ARI | NMI | B-Cubed F1 | Yanlış birleşen / ayrılan çift |
|---|---:|---:|---:|---:|---:|
| 1K | 63 / 62 | 0,9829 | 0,997314 | 0,9919 | 256 / 0 |
| 10K | 64 / 63 | 0,9835 | 0,997326 | 0,9919 | 25.600 / 0 |
| 100K | 64 / 64 | 1 | 1 | 1 | 0 / 0 |

Aynı ölçekteki altı koşunun tüm metrikleri ve her öğeyi kümesinin ilk üyesine eşleyen dizinin SHA-256 özetleri eşit. İki yakın tema küçük ölçeklerde birleşiyor. Varsayılan 5.000 üst düğüm sınırı nedeniyle 100K seyrek komşuluk yolunu kullanıyor. Bu sonuç gerçek arşivlere genellenemez. Küçük örneğe göre üretim eşikleri değiştirilmedi.

## Yapılan değişiklikler

- B-Cubed için her öğede küme kesişimi almak yerine gerçek ve tahmin edilen etiket çiftleri bir kez sayılıyor. Bir hücrede k öğe varsa ağırlıklı katkının payı k² oluyor.
- En fazla 32 üyeli tutarlı gruplar ilk temsilciyle toplu karşılaştırılıyor. Sınırdaki, karma veya sıfır vektör içeren gruplar sıralı algoritmaya dönüyor. Seyrek grafikte önceki blok serbest bırakılıyor.
- ASCII arama metninde gereksiz Unicode ayrıştırması atlanıyor. Türkçe karakterlerde eski dönüşüm korunuyor. SQLite dayanıklılık ayarları değişmedi.

## Yöntem ve yeniden çalıştırma

Windows, Core i9-13900H, 15,7 GiB fiziksel bellek, Python 3.13.9, SQLite 3.51.0, NumPy 2.5.5, scikit-learn 1.9.1. Sayısal kitaplıklar iki iş parçacığıyla sınırlandı. USearch kurulu değildi.

Her süreçte yeni bir geçici veritabanı, tohum 42, 768 boyutlu float32 vektörler, 64 merkez ve 16 öğelik aynı temalı anlar kullanıldı. İlk iki merkez yakın üretildi. Sabit tohum süre değişkenliğini ölçmeyi sağlıyor. 500 satırlık partilerde fotoğraf kayıtları, örnek analizler, FTS ve vektörler yazıldı. Yarıda bağlantı düzgün kapatıldı, tekrar açılıp imleç ve kaydedilen vektör sayısı doğrulandı. Son okumada anahtar sırası ve toplam kayıt sayısı kontrol edildi.

Süreye paket yükleme, merkez ve anahtar hazırlığı, sonuç özeti ve geçici dizin temizliği dahil değil. Ani güç kaybı, WAL tepe boyutu, medya dosyaları, VLM, gerçek Google oturumu, tam planlama ve web paneli ölçülmedi.

~~~powershell
foreach ($n in 1000, 10000, 100000) {
    foreach ($i in 1..3) {
        .\.venv\Scripts\python.exe -m benchmarks.scale $n
        if ($LASTEXITCODE) { throw "Ölçüm başarısız" }
    }
}
~~~
