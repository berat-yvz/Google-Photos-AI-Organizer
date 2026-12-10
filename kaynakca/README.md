# Kaynakça ve Araştırma Bilgi Veritabanı (`kaynakca/`)

Bu klasör, **Google Photos AI Organizer** projesinin algoritmik, mimari, yapay zekâ, güvenlik ve ürün kararlarını besleyen **merkezi araştırma ve bilgi veritabanıdır**.

Edindiğimiz akademik makaleleri, teknik dokümantasyonları, kıyaslama (benchmark) sonuçlarını ve deney notlarını burada yapılandırılmış biçimde saklayarak hem geliştiriciler hem de yapay zekâ asistanları için kalıcı bir mühendislik bilgi havuzu oluşturuyoruz.

---

## Klasör Yapısı ve Mevcut Bilgi Havuzu (20 Ana Alan / 87 Alt Konu / 380+ Kaynak)

```text
kaynakca/
├── README.md                  # Bu kılavuz: kullanım kuralları ve iş akışı
├── KATALOG.md                 # Tüm araştırma dosyalarının ve kaynakların merkezi indeksi
├── ARASTIRMA_KONULARI.md      # Projeyle ilgili 87 araştırma konusunun haritası
├── SABLON_KAYNAK.md           # Yeni kaynak eklerken kopyalanacak standart şablon
├── makaleler/                 # Akademik makale sentezleri ve literatür taramaları
│   ├── 02-embedding-anizotropi-ve-benzerlik-metrikleri.md
│   ├── 03-cok-gorunumlu-kumeleme-ve-olay-segmentasyonu.md
│   ├── 04-yerel-on-filtreleme-goruntu-kalitesi-ve-burst.md
│   ├── 07-human-in-the-loop-ogrenme-ve-aktif-geri-bildirim.md
│   ├── 11-kisisel-cok-modlu-bellek-ve-dogal-dil-arama.md
│   └── 12-akilli-tekrar-temizligi-ve-album-kurasyonu.md
├── dokumanlar/                # Protokol, modeller, kotalar, SDK'lar, yerel motorlar ve UX
│   ├── 08-gphotos-protokolu-tarayici-otomasyonu-ve-guvenilirlik.md
│   ├── 09-sistem-mimarisi-veritabani-ve-web-ux.md
│   ├── 13-ajan-protokolleri-mcp-ve-ekosistem-entegrasyonlari.md
│   ├── 16-bulut-ve-acik-agirlikli-ai-modelleri-karsilastirmasi.md
│   ├── 17-api-kotalari-fiyatlandirma-token-ve-maliyet-ekonomisi.md
│   ├── 18-ai-gelistirici-araclari-sdk-ve-yapisal-cikti.md
│   └── 19-yerel-model-calistirma-motorlari-ve-optimizasyon.md
├── notlar/                    # VLM, coğrafi zekâ, gizlilik, medya türleri ve yerel çıkarım analizleri
│   ├── 01-vlm-maliyet-ve-kota-optimizasyonu.md
│   ├── 05-cografi-zeka-ve-hareketlilik-modellemesi.md
│   ├── 06-kisi-sosyal-baglam-ve-gizlilik-modellemesi.md
│   ├── 14-medya-turleri-metadata-kurtarma-ve-gorsel-zenginlestirme.md
│   └── 15-ileri-gizlilik-yerel-cikarim-ve-yasam-evreleri.md
└── benchmarklar/              # Değerlendirme metrikleri, donanım, termal ve çalışma süresi benchmarkları
    ├── 10-degerlendirme-metrikleri-ve-guvenlik-hijyeni.md
    └── 20-donanim-gereksinimleri-termal-ve-calisma-suresi-benchmark.md
```

---

## Yeni Kaynak Ekleme Akışı

1. **Uygun Alt Klasörü Seçin:**
   - Akademik bildiri / makale sentezi → `makaleler/`
   - Resmi API / kütüphane / protokol dokümanı → `dokumanlar/`
   - Uygulamalı tasarım analizi veya mimari not → `notlar/`
   - Ölçüm tablosu, deney çıktısı veya eval raporu → `benchmarklar/`
2. **Standart Dosya Adı Kullanın:**
   - Küçük harf, ASCII ve tire ile: `YYYY-kisa-konu-adi.md` veya alan numaralı `NN-konu-adi.md`
3. **Şablonu Doldurun:**
   - [SABLON_KAYNAK.md](SABLON_KAYNAK.md) dosyasını kopyalayın; özellikle **"Mevcut Kod Tabanımızla Bağlantı"** ve **"Uygulanabilir Geliştirme Önerileri"** bölümlerini doldurun.
4. **Kataloğa Kaydedin:**
   - Yeni kaynağa benzersiz bir kimlik (`K-078`, `K-079`...) verip [KATALOG.md](KATALOG.md) tablosuna ekleyin.
5. **Durum Etiketini Güncelleyin:**
   - `planlandı` — Okunacak / araştırılacak
   - `inceleniyor` — Araştırıldı, prototip veya uygulama aşamasında
   - `uygulandı` — Kod tabanında üretime alındı (ilgili `src/` modülü belirtilir)
   - `reddedildi` — Denendi ancak projeye uygun bulunmadı (neden not edilir)
   - `arşiv` — Artık güncel olmayan tarihsel referans

---

## Bilgi Veritabanı Olarak Kullanım İpuçları

- **Kod Geliştirme Öncesi:** Yeni bir özellik veya iyileştirme yapmadan önce [KATALOG.md](KATALOG.md) üzerinden ilgili alan dosyasındaki **P0/P1/P2 önerilerini** ve kod tabanında tespit edilmiş boşlukları inceleyin.
- **Yapay Zekâ Asistanı ile Çalışırken:** *"kaynakca/makaleler/02-embedding-anizotropi-ve-benzerlik-metrikleri.md içindeki MRL `output_dim=768` ve adaptif CSLS önerilerini uygula"* şeklinde doğrudan görev verebilirsiniz.
- **Gizlilik ve Repo Hijyeni:** Kişisel fotoğraf metaverileri, API anahtarları veya yerel mutlak dosya yolları yerine yalnızca göreli depo yolları ve açık erişim HTTPS bağlantıları saklayın.
