# Kaynakça ve Araştırma Bilgi Veritabanı (`kaynakca/`)

Bu klasör, **Google Photos AI Organizer** projesinin algoritmik, mimari, yapay zekâ, güvenlik ve ürün kararlarını besleyen **merkezi araştırma ve bilgi veritabanıdır**.

Edindiğimiz akademik makaleleri, teknik dokümantasyonları, kıyaslama (benchmark) sonuçlarını ve deney notlarını burada yapılandırılmış biçimde saklayarak hem geliştiriciler hem de yapay zekâ asistanları için kalıcı bir mühendislik bilgi havuzu oluşturuyoruz.

---

## Klasör Yapısı ve Mevcut Bilgi Havuzu (84 Ana Alan / 279 Alt Konu / `K-001`–`K-178`)

```text
kaynakca/
├── README.md                  # Bu kılavuz: kullanım kuralları ve iş akışı
├── KATALOG.md                 # Tüm araştırma dosyalarının ve kaynakların merkezi indeksi (K-001–K-178)
├── ARASTIRMA_KONULARI.md      # Projeyle ilgili 279 araştırma konusunun haritası (Alan 01–84)
├── ARASTIRMA_DURUMU.md        # Alan bazlı ilerleme takip çizelgesi ve sonraki kapsam önerileri
├── GELISTIRME_ONERILERI.md    # Önceliklendirilmiş öneri kayıtları (GO-001+) ve doküman–kod tutarsızlıkları
├── KAYNAK_ENVANTERI.md        # Doğrulanmış birincil kaynak envanteri ve güven derecesi dağılımı
├── SABLON_KAYNAK.md           # Yeni kaynak eklerken kopyalanacak standart şablon
├── makaleler/                 # Akademik makale sentezleri ve literatür taramaları
│   ├── 02-embedding-anizotropi-ve-benzerlik-metrikleri.md
│   ├── 03-cok-gorunumlu-kumeleme-ve-olay-segmentasyonu.md
│   ├── 04-yerel-on-filtreleme-goruntu-kalitesi-ve-burst.md
│   ├── 07-human-in-the-loop-ogrenme-ve-aktif-geri-bildirim.md
│   ├── 11-kisisel-cok-modlu-bellek-ve-dogal-dil-arama.md
│   ├── 12-akilli-tekrar-temizligi-ve-album-kurasyonu.md
│   ├── 21-kisisel-fotograf-bilgi-grafi-ve-seyahat-rotalari.md
│   ├── 26-el-yazisi-tanima-htr-ve-fiziksel-arsiv-dijitallestirme.md
│   ├── 28-yasa-dayanikli-yuz-eslestirme-ve-olay-bazli-kisi-yeniden-tanima.md
│   ├── 32-uzamsal-360-derinlik-haritasi-ve-hesaplamali-fotografcilik.md
│   ├── 36-filigran-qr-barkod-ve-ekran-goruntusu-koken-analizi.md
│   ├── 37-hareket-bulanikligi-deblur-ve-uzay-zamansal-tekillestirme.md
│   ├── 41-kavram-kaymasi-ve-uzun-donemli-album-evrimi.md
│   ├── 42-acik-kelime-dagarcigi-nesne-tespiti-ve-mikro-taksonomi.md
│   ├── 46-kompozisyon-skoru-estetik-ve-akilli-kirpma.md
│   ├── 48-album-hiyerarsisi-coklu-etiket-ve-graf-tekillestirme.md
│   ├── 53-ekran-goruntusu-aksiyon-cikarimi-ve-ozel-medya-siniflari.md
│   ├── 57-capraz-dilli-baslik-kanoniklestirme-ve-emoji-duyarli-kumeleme.md
│   ├── 58-olay-siniri-belirsizligi-ve-cok-gunlu-gezi-birlestirme.md
│   ├── 62-album-kapagi-estetigi-kolaj-duzeni-ve-paylasim-kartlari.md
│   ├── 64-belge-makbuz-bilet-ve-garanti-yasam-dongusu.md
│   ├── 71-yapay-zeka-uretimi-sentetik-gorsel-tespiti-ve-ani-korumasi.md
│   ├── 75-video-bolumleme-otomatik-altyazi-ve-sesli-anlatim.md
│   ├── 76-sadik-album-basligi-uretimi-ve-halusinasyon-onleme.md
│   ├── 77-uzun-kuyruk-dagilimi-ve-mikro-kume-konsolidasyonu.md
│   └── 82-tekrarlayan-yasam-olaylari-ve-mevsimsellik-oruntu-madenciligi.md
├── dokumanlar/                # Protokol, modeller, kotalar, I/O, ANN, CLI, eklenti ve UX
│   ├── 08-gphotos-protokolu-tarayici-otomasyonu-ve-guvenilirlik.md
│   ├── 09-sistem-mimarisi-veritabani-ve-web-ux.md
│   ├── 13-ajan-protokolleri-mcp-ve-ekosistem-entegrasyonlari.md
│   ├── 16-bulut-ve-acik-agirlikli-ai-modelleri-karsilastirmasi.md
│   ├── 17-api-kotalari-fiyatlandirma-token-ve-maliyet-ekonomisi.md
│   ├── 18-ai-gelistirici-araclari-sdk-ve-yapisal-cikti.md
│   ├── 19-yerel-model-calistirma-motorlari-ve-optimizasyon.md
│   ├── 22-zamanlanmis-otomasyon-ve-akilli-dinamik-albumler.md
│   ├── 23-masaustu-paketleme-dagitim-ve-coklu-profil.md
│   ├── 25-veri-tasinabilirligi-yerellestirme-ve-fotograf-kitabi.md
│   ├── 27-sifir-bilgi-sifreleme-yerel-kasa-ve-coklu-cihaz-senkronu.md
│   ├── 30-ortak-kurasyon-erisilebilirlik-ve-plan-versiyonlama.md
│   ├── 31-renk-bilimi-hdr-profiller-ve-yeni-nesil-kodekler.md
│   ├── 35-dijital-koruma-bit-rot-butunlugu-ve-miras-arsivleme.md
│   ├── 38-vektor-indeksi-yasam-dongusu-ve-model-gocu.md
│   ├── 43-asenkron-boru-hatti-geri-basinci-ve-yuksek-verimli-io.md
│   ├── 47-prompt-derleme-semantik-onbellekleme-ve-token-cebiri.md
│   ├── 50-eklenti-mimarisi-kanca-sistemi-ve-kullanici-betikleri.md
│   ├── 51-ikili-vektor-kuantizasyonu-ve-disk-tabanli-ann.md
│   ├── 54-dosya-sistemi-izleme-ve-guc-farkindalikli-indeksleme.md
│   ├── 56-asama-cozumleme-blurhash-thumbhash-ve-algilanan-hiz.md
│   ├── 60-cli-ergonomisi-otomatik-tamamlama-ve-hata-kurtarma-ux.md
│   ├── 61-negatif-uzay-arsiv-cop-senkronizasyonu-ve-unutulma-hakki.md
│   ├── 65-ani-videosu-ken-burns-ve-slayt-gosterisi-uretimi.md
│   ├── 68-yerel-ag-mobil-triyaj-ve-qr-eslestirme.md
│   ├── 72-fonetik-ve-yazim-hatasi-toleransli-coklu-dil-arama.md
│   ├── 73-coklu-bulut-bagimsizligi-3-2-1-yedekleme-ve-rclone.md
│   ├── 78-yerel-web-kontrol-paneli-guvenligi-ve-api-sertlestirme.md
│   └── 79-sqlite-200k-sorgu-plani-fts5-ve-goc-guvenligi.md
├── notlar/                    # VLM, coğrafi zekâ, saat/TZ, gizlilik, XAI, analitik ve GDPR/C2PA
│   ├── 01-vlm-maliyet-ve-kota-optimizasyonu.md
│   ├── 05-cografi-zeka-ve-hareketlilik-modellemesi.md
│   ├── 06-kisi-sosyal-baglam-ve-gizlilik-modellemesi.md
│   ├── 14-medya-turleri-metadata-kurtarma-ve-gorsel-zenginlestirme.md
│   ├── 15-ileri-gizlilik-yerel-cikarim-ve-yasam-evreleri.md
│   ├── 24-ileri-gorsel-analitik-exif-ve-uzman-siniflandiricilar.md
│   ├── 29-ses-konusma-akustik-sahne-ve-sesli-komut-kurasyonu.md
│   ├── 33-takvim-baglam-capraz-referanslama-ve-yasam-tarzi-taksonomisi.md
│   ├── 39-kutuphane-analitik-panosu-ve-zaman-mekan-isi-haritalari.md
│   ├── 40-telif-gdpr-riza-ve-sorumlu-kisisel-ai-yonetisimi.md
│   ├── 44-aciklanabilir-yapay-zeka-ve-album-atama-gerekcelendirme.md
│   ├── 52-coklu-kamera-saat-kaymasi-ve-zaman-dilimi-onarimi.md
│   ├── 63-kulturel-takvim-tatil-ve-dini-etkinlik-zekasi.md
│   ├── 67-koleksiyon-bosluk-analizi-ve-hikaye-tamamlama.md
│   ├── 70-yesil-yapay-zeka-karbon-ve-enerji-verimli-indeksleme.md
│   ├── 74-medya-kaynak-uygulamasi-ve-koken-siniflandirmasi.md
│   ├── 83-kucuk-vlm-damitma-ve-hibrit-bulut-yerel-yonlendirme.md
│   └── 84-karar-yorgunlugu-ve-progresif-aciklama-triyaj-ux.md
└── benchmarklar/              # Değerlendirme metrikleri, donanım, E2E/kaos/güvenlik/SBOM ve süre
    ├── 10-degerlendirme-metrikleri-ve-guvenlik-hijyeni.md
    ├── 20-donanim-gereksinimleri-termal-ve-calisma-suresi-benchmark.md
    ├── 34-kaos-muhendisligi-tanilama-ve-kendi-kendini-iyilestirme.md
    ├── 45-medya-ayristirici-guvenligi-exif-bomb-ve-dos-dayanikliligi.md
    ├── 49-farksal-gizlilik-sentetik-veri-ve-gizli-kiyaslama.md
    ├── 55-web-arayuzu-gorsel-regresyon-ve-e2e-test-otomasyonu.md
    ├── 59-bagimlilik-tedarik-zinciri-guvenligi-sbom-ve-tekrarlanabilir-derleme.md
    ├── 66-coklu-cozunurluk-piramidi-ve-kaba-ince-on-kumeleme.md
    ├── 69-kutuphane-saglik-skoru-ve-kalite-borcu-denetimi.md
    ├── 80-cok-modlu-gorsel-prompt-enjeksiyonu-ve-ocr-guvenligi.md
    └── 81-cevrimdisi-altin-set-degerlendirme-ve-regresyon-kapilari.md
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
   - Yeni kaynağa benzersiz bir kimlik (`K-179`, `K-180`...) verip [KATALOG.md](KATALOG.md) tablosuna ekleyin.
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
