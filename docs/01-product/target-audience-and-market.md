# Hedef Kitle, Pazar ve Dürüst Rakip Analizi (`target-audience-and-market.md`)

## TL;DR (AI Hızlı Özet)
Birincil hedef kitleler 5.000–200.000+ Google Fotoğraflar arşivine sahip gizlilik bilincine sahip bireyler, teknoloji/geliştirici kullanıcılar ve aile/etkinlik arşivi yöneticileridir.
Mevcut ürün MIT açık kaynaklı ücretsiz araçtır; gelecekteki olası ticari model (Open-Core / Desktop Pro / BYOK veya yerel-öncelikli abonelik) ve TAM/SAM/SOM rakamları doğrulanmamış varsayım olup `[TODO]` olarak işaretlenmiştir.
Rakiplere kıyasla ana avantaj; mevcut Google Fotoğraflar kütüphanesini taşımadan tematik olarak düzenleyebilmesi, yıkıcı-olmayan koruması ve sıfır-GPU çalışmasıdır.

**Bağımlı/İlgili Dosyalar:** [project-overview.md](project-overview.md) · [commercial-launch-guide.md](../03-legal-and-compliance/commercial-launch-guide.md) · [consumer-payment-and-contracts.md](../03-legal-and-compliance/consumer-payment-and-contracts.md)

---

## 1. Hedef Kitle Personaları

| Persona | Arşiv Profili | Temel Acı Noktası | Ürünün Sunduğu Değer |
| :--- | :--- | :--- | :--- |
| **1. Dijital Arşivci / Prosumer** | 15.000–100.000+ Google Fotoğraflar öğesi, yıllara yayılmış seyahat ve ekran görüntüsü yığını | Manuel albüm açmak haftalar sürer; Google Photos otomatik albümleri dağınık ve tarih odaklıdır | Kaldığı yerden devam eden parti işleme (`scan --resume`), 4 arketipli tematik albümleme, Web UI'da hızlı HITL onayı |
| **2. Gizlilik Odaklı Geliştirici / Self-Hoster** | Yerel NAS/Immich/Takeout arşivi + Google Fotoğraflar; veri egemenliği hassasiyeti | Fotoğrafları ve kişi adlarını 3. parti SaaS sunucularına yüklemek istemez | %100 yerel çalışma, `ollama`/`local_tfidf` sıfır-bulut seçeneği, anonim `PERSON_XX`, XMP/GeoJSON/BagIt dışa aktarım, salt-okunur MCP |
| **3. Aile & Etkinlik Küratörü** | 5.000–30.000 fotoğraf; çocuk, evcil hayvan, tatil ve kutlama anıları | Fişler, WhatsApp ekran görüntüleri ve bulanık kareler albümleri kirletir; yanlışlıkla silme korkusu | 6 sınıflı yerel gürültü ayrıştırması, `src/safety.py` silme yasağı, tek tıkla Web Kontrol Paneli (`gphotos.cmd ui`) |
| **4. Yaratıcı / Araştırmacı / Küçük Stüdyo** *(Gelecek B2B/Pro)* | Büyük proje/referans görsel havuzu | Semantik etiketleme, XMP/IPTC uyumu ve hızlı geri bulma ihtiyacı | `export` (ISO 16684-1 XMP + IPTC CV-Term), FTS5 Türkçe/İngilizce hibrit arama, taksonomi özelleştirme |

---

## 2. Pazar Çerçevesi (TAM / SAM / SOM)

> **Gerçeklik İlkesi Uyarısı:** Kod tabanında pazar araştırması raporu veya gelir/kullanıcı ölçümü yoktur. Aşağıdaki pazar çerçevesi yapısal tanımlamadır; parasal boyutlandırma doğrulanmış sektör raporlarıyla doldurulmalıdır.

- **TAM (Toplam Adreslenebilir Pazar):** Küresel bulut ve yerel kişisel fotoğraf yönetimi kullanıcıları (Google Photos, iCloud Photos, yerel arşivler) — `[TODO: Doğrulanmış üçüncü parti pazar raporu kaynağı ve USD hacmi eklenecek]`.
- **SAM (Hizmet Verilebilir Pazar):** 5.000+ fotoğraf arşivine sahip, masaüstü bilgisayar kullanan ve AI destekli otomatik tematik düzenleme / veri taşınabilirliği arayan prosumer, fotoğrafçı ve gizlilik odaklı segment — `[TODO: Türkiye ve Global segment büyüklüğü doğrulanacak]`.
- **SOM (Elde Edilebilir Pazar — İlk 12–24 Ay):** GitHub açık kaynak topluluğu, r/selfhosted / Immich / Google Photos power-user kanalları ve Türkiye/Global erken benimseyenler — `[TODO: Hedef aktif kullanıcı ve dönüşüm oranı kurucu tarafından belirlenecek]`.

---

## 3. Dürüst Rakip Analizi

| Ürün / Platform | Güçlü Yönleri | Zayıf Yönleri / Kısıtları | Google Photos AI Organizer'ın Konumu |
| :--- | :--- | :--- | :--- |
| **Google Photos (Yerleşik AI / Ask Photos)** | Sıfır kurulum, mobil entegrasyon, güçlü arama | Mevcut kütüphaneyi toplu tematik albümlere ayırıp yeniden dengelemez; kapalı ekosistem; kural/taksonomi denetimi sınırlı | Mevcut Google Photos hesabını doğrudan (silmeden) tematik albümlere böler ve XMP/BagIt ile dışa özgürlük verir |
| **Immich / PhotoPrism (Self-Hosted)** | Güçlü açık kaynak topluluk, tam yerel sunucu, mobil yedekleme | Kullanıcının tüm kütüphaneyi Google'dan çıkarıp sunucu/Docker kurmasını gerektirir; otomatik tematik albüm planlayıcı + HITL rebalancer sınırlı | Sunucu/Docker veya GPU gerektirmez; Google Photos üzerinde doğrudan çalışır ve XMP/Takeout ile Immich'e köprü kurabilir |
| **Excire Foto / Mylio / Adobe Lightroom** | Olgun masaüstü UX, profesyonel RAW/DAM iş akışları | Yüksek ücretli lisans/abonelik; Google Photos bulut albümleriyle doğrudan çalışmaz | Açık kaynak (MIT), sıfır lisans maliyeti, Free-Tier Gemini veya ücretsiz Ollama/TF-IDF ile çalışır |
| **Google Photos AI Organizer (Biz)** | Yıkıcı-olmayan RPC, tarih yasağı, ABTT+CSLS+HITL, 4–8 GB RAM, XMP/BagIt/MCP, 263 çevrimdışı test | **Dürüst Kısıtlar:** Resmi olmayan `batchexecute` RPC Google tarafı protokol değişimine duyarlıdır; ilk kurulumda Python/Chrome gerekir (henüz tek-tık `.exe`/`.dmg` kurucu yok) | `src/backends/` (Takeout & Local FS) ile platform bağımsızlığı ve ileride masaüstü paketleme ile bu kısıtları azaltma yolunda |

---

## 4. Gelir Modeli ve Birim Ekonomisi (Aday Çerçeve)

Mevcut sürüm **%100 ücretsiz, MIT açık kaynak** ve **BYOK (Bring Your Own Key)** modelindedir (kullanıcı kendi ücretsiz Google AI Studio anahtarını veya yerel Ollama modelini kullanır; bu sayede proje sahibinin sunucu/AI değişken maliyeti **0 USD**'dir).

Ticarileşme kararı alınırsa değerlendirilebilecek aday modeller (`[TODO: Kurucu kararı ve avukat/mali müşavir onayı gerekli]`):
1. **Open-Core + Masaüstü Kurucu (Desktop Pro):** Çekirdek CLI/MIT açık kaynak kalır; imzalı tek-tık Windows/macOS kurucu, gelişmiş yerel-model sihirbazı, çoklu-profil ve öncelikli destek tek seferlik lisans veya yıllık abonelikle sunulur (`[TODO: Fiyatlandırma kademeleri]`).
2. **Yönetilen AI Kredi Paketi (Opsiyonel):** Kendi API anahtarı almak istemeyen son kullanıcılar için şeffaf token kredisi (`[TODO: Brüt marj ve KDV/ödeme komisyonu hesabı]`).
3. **Birim Ekonomisi Metrikleri:** `[TODO: ARPU, CAC, LTV, Churn, ödeme komisyonu ve destek maliyeti — ticari lansman öncesi ölçülecek]`.
