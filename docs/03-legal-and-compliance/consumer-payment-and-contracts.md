# Tüketici Hukuku, Ödeme Aktivasyonu ve Sözleşmeler (`consumer-payment-and-contracts.md`)

## TL;DR (AI Hızlı Özet)
Mevcut depo ücretsiz MIT açık kaynaklıdır ve ödeme kodu içermez; bu belge ücretli B2C (Desktop Pro / abonelik) veya B2B lisanslamaya geçildiğinde gerekli 6502/Mesafeli Satış, dijital içerik cayma istisnası, ödeme kuruluşu aktivasyon şartları ve B2B SLA/DPA çerçevesini tanımlar.
**Not:** Operasyonel hazırlık taslağıdır; tüm sözleşmeler yayınlanmadan önce avukat tarafından hazırlanmalı/onaylanmalıdır.

**Bağımlı/İlgili Dosyalar:** [commercial-launch-guide.md](commercial-launch-guide.md) · [domain-disclaimer-and-regulations.md](domain-disclaimer-and-regulations.md) · [launch-readiness-checklist.md](launch-readiness-checklist.md)

---

## 1. B2C Tüketici Hukuku (6502 Sayılı Kanun & Mesafeli Sözleşmeler Yönetmeliği)

Ücretli bireysel lisans veya abonelik sunulduğunda aşağıdaki belgeler ödeme ekranında açık ve onaylanabilir şekilde sunulmalıdır (`[TODO: Avukat onaylı kesin metinler]`):

1. **Ön Bilgilendirme Formu:** Satıcı unvanı, MERSİS/VKN, KEP/iletişim, ürün kapsamı, KDV dahil toplam fiyat, yenileme/iptal koşulları, teknik uyumluluk (Python/OS/Chrome gereksinimi).
2. **Mesafeli Satış Sözleşmesi:** Teslim şekli (anında dijital lisans anahtarı/indirme), kullanım hakkı kapsamı, garanti ve sorumluluk sınırları.
3. **Dijital İçerikte Cayma Hakkı İstisnası (MSY m. 15/1-ğ):**
   - Elektronik ortamda anında ifa edilen hizmetler veya tüketiciye anında teslim edilen gayrimaddi mallarda cayma hakkı istisnasının geçerli olabilmesi için **ifaya başlanmadan önce tüketicinin açık onayı** ve cayma hakkını kaybedeceğine dair bilgilendirme onayı kayıt altına alınmalıdır.
   - Müşteri memnuniyeti açısından gönüllü 7–14 gün iade politikası (`[TODO: Kurucu ticari kararı]`) ayrıca tanımlanabilir.
4. **Otomatik Yenilenen Abonelikler:** İptal mekanizması satın alma kadar kolay olmalı ve yenileme öncesi e-posta hatırlatması gönderilmelidir.

---

## 2. Ödeme Kuruluşu Canlı Aktivasyon Şartları (PayTR / iyzico / Stripe / Lemon Squeezy)

| Şart | Türkiye (PayTR / iyzico) | Global (Stripe / Lemon Squeezy / Paddle — MoR) |
| :--- | :--- | :--- |
| **Kurumsal Kimlik** | Şirket vergi levhası, imza sirküleri, ticari IBAN, MERSİS | Şirket veya Merchant-of-Record (MoR) hesabı (Paddle/Lemon Squeezy KDV/Sales Tax yükünü üstlenir) |
| **Zorunlu Web Sayfaları** | Hakkımızda, İletişim, Mesafeli Satış, Ön Bilgilendirme, İptal/İade, KVKK Aydınlatma, SSL (HTTPS) | Terms of Service, Privacy Policy, Refund Policy, Support Contact, SSL (HTTPS) |
| **Kart Güvenliği** | PCI-DSS uyumlu hosted checkout / iFrame (kart verisi kendi sunucumuzda ASLA tutulmaz) | Stripe Checkout / MoR hosted checkout |
| **Kod Tabanı Durumu** | `[TODO: Ödeme sağlayıcısı seçimi ve entegrasyon kodu henüz yok]` | `[TODO: Global MoR seçimi]` |

---

## 3. B2B Sözleşmeler (SLA, DPA, Lisans) ve Haksız Rekabet Koruması

- **B2B Lisans & DPA (Veri İşleme Sözleşmesi):** Kurumsal/stüdyo müşterilere yerel kurulum lisanslanırsa veri müşteri cihazında kalır (DPA kapsamı minimumdur); bulut API aracılığı yapılırsa alt-işleyici listesi (Google Cloud vb.) ve SLA (`[TODO: Hedef çalışma süresi ve destek SLA]`) sözleşmeye eklenir.
- **Haksız Rekabet & Marka Koruması (TTK m. 54+):**
  - Rakip ürünleri (Google Photos, Immich, Lightroom vb.) kötüleyen veya doğrulanmamış kıyaslama iddiaları yasaktır.
  - *"Google Photos ile resmi ortaklık"* izlenimi verecek logo, renk taklidi veya alan adı kullanımı kesinlikle yasaktır.
  - MIT açık kaynak çekirdeği ile ticari eklentilerin sınırları (Open-Core) lisans dosyasında şeffafça ayrılır.
