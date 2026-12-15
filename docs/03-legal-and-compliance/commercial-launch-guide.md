# Ticari Lansman, Şirketleşme ve Fikri Mülkiyet Rehberi (`commercial-launch-guide.md`)

## TL;DR (AI Hızlı Özet)
Bu belge projenin mevcut MIT açık kaynak yerel yazılım aşamasından ticari ürüne (Desktop Pro / Open-Core / SaaS) geçişi için Türkiye (TTK, VUK, e-Fatura, MERSİS, ETBİS, İYS, KEP) ve global uyum çerçevesini özetler.
**Önemli:** Bu belge avukat ve mali müşavir onayına sunulacak operasyonel taslaktır; hukuki/mali danışmanlık yerine geçmez. Tüm kurumsal sicil verileri kodda bulunmadığından `[TODO]` bırakılmıştır.

**Bağımlı/İlgili Dosyalar:** [06_LEGAL_COMPLIANCE_AGENT.md](../00-agents/06_LEGAL_COMPLIANCE_AGENT.md) · [data-privacy-and-kvkk.md](data-privacy-and-kvkk.md) · [consumer-payment-and-contracts.md](consumer-payment-and-contracts.md) · [launch-readiness-checklist.md](launch-readiness-checklist.md)

---

## 1. Mevcut Hukuki Statü vs. Ticari Hedef

- **Canlı Depo Statüsü:** MIT Lisanslı ([LICENSE](../../LICENSE)) ücretsiz açık kaynak yazılım; kullanıcı kendi bilgisayarında çalıştırır ve kendi API anahtarını (BYOK) veya yerel Ollama modelini kullanır. Sunucu işletilmez, ödeme alınmaz.
- **Ticari Hedef (`[TODO: Kurucu kararı]`):** Ücretli lisans (Desktop Pro), yönetilen AI kredisi veya B2B/SaaS sürümüne geçilmeden önce aşağıdaki şirketleşme, vergi ve sicil adımları tamamlanmalıdır.

---

## 2. Şirketleşme, Vergi ve Yurt Dışı Bulut Uyarıları (Türkiye)

1. **Şirket Türü Seçimi:** `[TODO: Şahıs / Limited (Ltd. Şti.) / Anonim Şirket (A.Ş.) — yatırım/hibe (TÜBİTAK BiGG vb.) hedefleniyorsa A.Ş. veya Ltd. Şti. değerlendirilir]`
2. **Vergi, e-Fatura & e-Arşiv:**
   - Ücretli dijital lisans/abonelik satışında her işlem için e-Arşiv / e-Fatura düzenlenmelidir (`[TODO: Mali müşavir + e-Fatura entegratörü seçimi]`).
   - Yurt dışına yazılım/hizmet ihracatı yapılıyorsa KDV istisnası (KDVK m. 11/1-a) ve kazanç indirimi (GVK m. 89/13 / KVK m. 10/1-ğ) şartları mali müşavirle teyit edilmelidir.
3. **Yurt Dışı Bulut & AI API KDV-2 / Stopaj Uyarısı:**
   - Ticari sürümde şirket kendi adına yurt dışı API/bulut sağlayıcılarından (Google Cloud / Gemini API, GitHub, Cloudflare, AWS vb.) hizmet satın alırsa Türkiye'de **Sorumlu Sıfatıyla KDV (KDV-2)** ve hizmetin niteliğine göre **Kurumlar/Gelir Vergisi Stopajı** (çifte vergilendirmeyi önleme anlaşmaları kapsamında) doğabilir. `[TODO: Mali müşavir yazılı görüşü alınacak]`
   - Mevcut BYOK (kullanıcının kendi ücretsiz/ücretli Gemini anahtarı) mimarisinde bu fatura yükü şirkete doğmaz.

---

## 3. Resmi Kayıtlar ve Dijital Uyum Sicili (Türkiye)

| Kayıt / Sistem | Ne Zaman Zorunlu? | Mevcut Durum |
| :--- | :--- | :--- |
| **MERSİS & Vergi Levhası** | Ticari satış / faturalama başlangıcında | `[TODO: Şirket kuruluşu sonrası]` |
| **KEP (Kayıtlı Elektronik Posta)** | Resmi tebligat ve ticari şirket iletişimi | `[TODO]` |
| **ETBİS** | Elektronik ticaret / çevrimdışı olmayan dijital satış sitesi açıldığında | `[TODO: Kapsam teyidi — e-ticaret modeli belirlenince]` |
| **İYS (İleti Yönetim Sistemi)** | Ticari elektronik ileti (pazarlama e-postası/SMS) gönderilecekse | `[TODO: Pazarlama e-postası başlatılmadan önce]` |
| **VERBİS** | KVKK eşiklerine (çalışan/bilanço veya ana faaliyet özel nitelikli veri) ulaşılırsa | `[TODO: Hukuk danışmanı eşik teyidi]` |

---

## 4. Fikri Mülkiyet, Marka ve Açık Kaynak Lisans Hijyeni

- **Marka Tescili:** *"Google Photos"* Google LLC'nin tescilli markasıdır. Ticari marka tescilinde *"Google"* veya *"Google Photos"* ibaresini içeren bir marka adı tescil edilemez ve ticari marka ihlali riski taşır! Ticari lansman öncesi özgün bir marka adı (`[TODO: Özgün ticari marka adı & TÜRKPATENT / WIPO Sınıf 9 & 42 araştırması]`) seçilmesi zorunludur.
- **Açık Kaynak Bağımlılık Lisansları:** Proje MIT lisanslıdır; çekirdek bağımlılıklar ağırlıklı olarak MIT / Apache-2.0 / BSD-3-Clause lisanslıdır. **Atıf zorunluluğu:** Çevrimdışı GeoNames `cities15000` veri seti **CC BY 4.0** lisanslıdır (atıf [README.md](../../README.md) içinde mevcuttur ve ticari dağıtımda korunmalıdır).
- **Katkı Lisans Anlaşması (CLA) & Yatırımcı Due Diligence:** Open-Core / ticari lisanslama hedefleniyorsa dış katkılar için CLA/DCO politikası ve kurucu IP devir belgeleri (`[TODO: Avukat onaylı CLA & IP devir]`) hazırlanmalıdır.
