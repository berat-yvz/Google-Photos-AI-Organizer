# Sektöre Özgü Regülasyonlar, Google ToS Sınırları ve AI Sorumluluk Reddi (`domain-disclaimer-and-regulations.md`)

## TL;DR (AI Hızlı Özet)
Bu belge kişisel fotoğraf yapay zekâsı alanındaki üç kritik hukuki/teknik sınırı belirler: (1) Google Photos resmi olmayan `batchexecute` RPC kullanımının ToS riski ve bağımsızlık uyarısı, (2) VLM/LLM halüsinasyon, sınıflandırma hatası ve hassas belge tespit sınırları, (3) UI ve pazarlama metinlerinde **yasak vs. güvenli ifadeler** sözlüğü.
**Not:** Avukat incelemesine sunulacak operasyonel uyum kılavuzudur.

**Bağımlı/İlgili Dosyalar:** [06_LEGAL_COMPLIANCE_AGENT.md](../00-agents/06_LEGAL_COMPLIANCE_AGENT.md) · [data-privacy-and-kvkk.md](data-privacy-and-kvkk.md) · [SECURITY.md](../../SECURITY.md)

---

## 1. Kritik Sektör ve Platform Sınırları

### A. Google Photos Bağımsızlığı ve Protokol Riski
- Bu yazılım **Google LLC ile bağlantılı, Google tarafından onaylanmış veya desteklenen resmî bir ürün değildir**.
- Google Photos Library API'nin 31 Mart 2025 kısıtlaması nedeniyle proje, kullanıcının kendi tarayıcı oturumu üzerinden yalnızca okuma ve albüm ekleme amaçlı `batchexecute` RPC çağrıları kullanır.
- **Platform Riski:** Google arayüz/protokol değişikliği yapabilir, hız sınırlaması (rate limit) uygulayabilir veya otomasyon kullanımını kendi Hizmet Şartları (ToS) kapsamında kısıtlayabilir. Ticari dağıtımda bu riskin açıkça kullanıcıya bildirilmesi ve Google Takeout / Yerel Dosya Sistemi (`src/backends/`) gibi tamamen platform-bağımsız arka uçların önceliklendirilmesi zorunludur.

### B. Yapay Zekâ (VLM / LLM / Kümeleme) Doğruluk Sınırları
- VLM etiketleri, kümeleme önerileri, coğrafi parantezleme ve hassas belge tespiti (`sensitive_shield.py`) **olasılıksaldır**; yanlış pozitif veya yanlış negatif üretebilir.
- Yazılım varsayılan olarak **Dry-Run** çalışır; nihai onay (`ui` incelemesi ve `execute --execute`) her zaman insan kullanıcıya (Human-in-the-Loop) aittir.
- `sensitive_shield.py` pasaport/kimlik/tıbbi belge tespitinde ek güvenlik katmanıdır; %100 kesin gizlilik kalkanı olarak garanti edilemez.

### C. Telif Hakları, Kişilik Hakları ve Üçüncü Kişi Fotoğrafları
- Kullanıcı, organize ettiği ve bulut VLM'e gönderdiği fotoğraflar üzerinde gerekli hak ve izinlere sahip olduğundan kendisi sorumludur.
- `export` ile üretilen XMP/GeoJSON/BagIt dosyalarının üçüncü kişilerle paylaşımında KVKK/GDPR ve telif yükümlülükleri kullanıcıya aittir.

---

## 2. UI, Doküman ve Pazarlama Metinlerinde Yasak vs. Güvenli İfadeler Sözlüğü

| Konu | YASAK İfade (Kullanma!) | GÜVENLİ ve Doğru İfade |
| :--- | :--- | :--- |
| **Google İlişkisi** | *"Resmî Google Photos AI eklentisi"* / *"Google onaylı"* | *"Google Fotoğraflar ile çalışan bağımsız, açık kaynaklı bir üçüncü parti araçtır (Google LLC ile ilişkisi yoktur)."* |
| **Veri Gizliliği** | *"Fotoğraflarınız asla cihazınızdan çıkmaz"* (Gemini açıkken) | *"Yerel-öncelikli çalışır. Tam çevrimdışı `ollama`/`local_tfidf` modunda veriler cihazdan çıkmaz; Gemini API seçilirse küçültülmüş analiz ızgaraları kendi API anahtarınızla Google AI Studio'ya gönderilir."* |
| **Veri Güvenliği** | *"Hesabınız %100 risk dışıdır, hiçbir sorun yaşanmaz"* | *"Kod seviyesinde fotoğraf silme/arşivleme RPC'leri engellidir (`src/safety.py`), varsayılan olarak Dry-Run çalışır ve yazma öncesi yerel SQLite yedeği alınır."* |
| **AI Doğruluğu** | *"Kusursuz, %100 hatasız albümleme ve kimlik/belge engelleme"* | *"Olasılıksal yapay zekâ önerileri sunar; tüm değişiklikler uygulanmadan önce yerel Web Kontrol Panelinde insan onayına sunulur."* |
| **Hukuki Uyum** | *"KVKK ve GDPR %100 uyumludur / yasal garanti"* | *"Gizlilik odaklı teknik önlemler (anonim kişi kodları, PII redaksiyonu, veri taşınabilirliği) içerir; kurumsal uyum için hukuki değerlendirme gerekir."* |

---

## 3. Zorunlu Sorumluluk Reddi (Disclaimer) Yerleşim Kuralları

1. **README / Kurulum Ekranı:** Bağımsızlık bildirimi (Google LLC ile bağlantısızlık), MIT "AS IS" sorumluluk reddi ve bulut Gemini vs. yerel Ollama veri akışı açıklaması.
2. **Web Kontrol Paneli (`execute --execute` Onayı):** İşlemin yalnızca yeni albüm oluşturup fotoğraf ekleyeceğini (silmeyeceğini), geri alma için Google Fotoğraflar'da albüm düzenlemesi gerekeceğini ve son onayın kullanıcıya ait olduğunu net gösteren onay metni.
3. **Hukuki Dokümanlar:** Her belgenin üstünde *"Avukat/mali müşavir onayına sunulacak operasyonel uyum çerçevesidir"* uyarısı.
