# Kaynakça ve RAG/LLM Araştırma Bilgi Veritabanı (`kaynakca/`)

## TL;DR (AI Hızlı Özet)
Bu klasör **Google Photos AI Organizer** projesinin birleşik RAG/LLM uyumlu araştırma bilgi havuzudur: **87 ana alan**, **288 alt konu**, **`K-001`–`K-187`** ve **60 önceliklendirilmiş mühendislik önerisi (`GO-001`–`GO-060`)** içerir.
Çifte klasör oluşturulmaz (`knowledge-base/` ayrı açılmaz); tüm kaynaklar 3 kademeli güvenilirlik etiketi (`tier-1-regulatory`, `tier-2-peer-reviewed`, `tier-3-market`), zorunlu YAML frontmatter ve açık erişim birincil atıf standardıyla yönetilir.
Yeni bilgi kartları `kaynakca/_templates/` altındaki şablonlardan türetilir.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](../AGENTS.md) · [docs/README.md](../docs/README.md) · [07_KNOWLEDGE_CURATOR_AGENT.md](../docs/00-agents/07_KNOWLEDGE_CURATOR_AGENT.md) · [KATALOG.md](KATALOG.md) · [KAYNAK_ENVANTERI.md](KAYNAK_ENVANTERI.md) · [GELISTIRME_ONERILERI.md](GELISTIRME_ONERILERI.md) · [06-citations-and-bibliography/primary-sources.md](06-citations-and-bibliography/primary-sources.md)

---

## 1. 3 Kademeli Kaynak Güvenilirlik Standardı (RAG / LLM Trust Tiers)

Bilgi havuzuna eklenen her kaynak aşağıdaki üç güvenilirlik etiketinden biriyle sınıflandırılır:

| Etiket (`tier`) | Kapsam | `KAYNAK_ENVANTERI.md` Karşılığı | Kullanım Kuralı |
| :--- | :--- | :--- | :--- |
| **`tier-1-regulatory`** | Resmî standartlar (W3C SKOS, IPTC/ISO 16684, RFC 7946/8493, OWASP), mevzuat (KVKK/GDPR/6502) ve resmî ürün/dil dokümantasyonları (SQLite, Python, scikit-learn, SciPy, Google GenAI) | Derece 3–4 | Güvenlik, hukuk, protokol ve veri standardı kararlarında bağlayıcı referans |
| **`tier-2-peer-reviewed`** | Hakemli akademik makale ve derlemeler (CVPR, EMNLP, ICLR, ICCV, CHI, WWW, KDD, JMLR, JASA, AAAI, FnTML) | Derece 1 | Algoritmik tasarım (ABTT, CSLS, PhotoTOC, FINCH, V-Measure, CHAIR/POPE, PELT vb.) |
| **`tier-3-market`** | arXiv teknik ön baskıları, uzman UX/endüstri yayınları (NN/g vb.), pazar/rakip/donanım kıyaslamaları | Derece 5–6 | Prototip, UX deneyi ve pazar konumlandırması (bağlayıcı kanıt olarak tek başına kullanılmaz) |

*(Forum/blog ve doğrulanmamış ikincil alıntılar bilgi havuzuna **kabul edilmez**.)*

---

## 2. Zorunlu YAML Frontmatter ve Atıf Standardı (Yeni Kartlar İçin)

`_templates/` altından açılan her yeni kart, RAG indeksleyici ve LLM ajanlarının düşük tokenla filtreleme yapabilmesi için aşağıdaki YAML başlığını ve hemen altında `## TL;DR (AI Hızlı Özet)` bölümünü taşımalıdır:

```yaml
---
id: "K-188"
title: "Kısa ve açıklayıcı başlık"
tier: "tier-2-peer-reviewed"   # tier-1-regulatory | tier-2-peer-reviewed | tier-3-market
domain: "88-alan-adi"
category: "makaleler"          # makaleler | dokumanlar | notlar | benchmarklar
status: "inceleniyor"          # planlandı | inceleniyor | uygulandı | reddedildi | arşiv
verified_at: "2026-12-15"
related_modules: ["src/cluster_planner.py"]
primary_url: "https://..."
---
```

---

## 3. Klasör Yapısı (87 Ana Alan / 288 Alt Konu / `K-001`–`K-187`)

```text
kaynakca/
├── README.md                          # Bu kılavuz: RAG/YAML standardı, 3 kademeli güvenilirlik ve iş akışı
├── KATALOG.md                         # Tüm araştırma dosyalarının ve kaynakların merkezi indeksi (K-001–K-187)
├── ARASTIRMA_KONULARI.md              # 288 araştırma konusunun haritası (Alan 01–87)
├── ARASTIRMA_DURUMU.md                # Alan bazlı ilerleme takip çizelgesi ve sonraki kapsam önerileri
├── GELISTIRME_ONERILERI.md            # Önceliklendirilmiş öneri kayıtları (GO-001–GO-060) ve kod senkronu
├── KAYNAK_ENVANTERI.md                # Doğrulanmış birincil kaynak envanteri ve güven derecesi dağılımı
├── SABLON_KAYNAK.md                   # Klasik tek-sayfa kaynak şablonu (geriye dönük uyumlu)
├── _templates/                        # RAG/YAML uyumlu uzman bilgi kartı şablonları
│   ├── _TEMPLATE_ENTRY.md             # Genel bilgi kartı şablonu
│   ├── _TEMPLATE_ALGORITHM_CARD.md    # Kümeleme / embedding / segmentasyon algoritma kartı
│   ├── _TEMPLATE_MODEL_BENCHMARK.md   # VLM / LLM / donanım benchmark ve maliyet kartı
│   └── _TEMPLATE_PRIVACY_REGULATION.md # KVKK / GDPR / C2PA / güvenlik regülasyon kartı
├── 06-citations-and-bibliography/
│   └── primary-sources.md             # 3 kademeli güvenilirlik sınıflı birincil kaynakça köprüsü
├── makaleler/                         # 27 akademik makale sentezi (02..85)
├── dokumanlar/                        # 31 protokol, DB, güvenlik, SDK, CLI ve mimari belgesi (08..87)
├── notlar/                            # 18 VLM, coğrafi zekâ, gizlilik, XAI ve UX tasarım notu (01..84)
└── benchmarklar/                      # 11 değerlendirme metriği, güvenlik, kaos ve eval belgesi (10..81)
```

---

## 4. Yeni Kaynak Ekleme İş Akışı

1. **Uygun Alt Klasör ve Şablonu Seçin:**
   - Akademik makale / algoritma → `makaleler/` + [_TEMPLATE_ALGORITHM_CARD.md](_templates/_TEMPLATE_ALGORITHM_CARD.md)
   - Resmî API / protokol / standart / hukuk → `dokumanlar/` + [_TEMPLATE_PRIVACY_REGULATION.md](_templates/_TEMPLATE_PRIVACY_REGULATION.md) veya [_TEMPLATE_ENTRY.md](_templates/_TEMPLATE_ENTRY.md)
   - Model / donanım / eval kıyaslaması → `benchmarklar/` + [_TEMPLATE_MODEL_BENCHMARK.md](_templates/_TEMPLATE_MODEL_BENCHMARK.md)
   - Uygulamalı tasarım analizi → `notlar/` + [_TEMPLATE_ENTRY.md](_templates/_TEMPLATE_ENTRY.md)
2. **Standart Dosya Adı:** Küçük harf, ASCII ve tire ile `NN-konu-adi.md`.
3. **Doğrulama ve İndeksleme:** Birincil URL'yi açıp doğrulayın, `tier` etiketini atayın, yeni `K-XXX` kimliğini [KATALOG.md](KATALOG.md), [KAYNAK_ENVANTERI.md](KAYNAK_ENVANTERI.md) ve [06-citations-and-bibliography/primary-sources.md](06-citations-and-bibliography/primary-sources.md) dosyalarına işleyin.
4. **Gizlilik ve Repo Hijyeni:** Kişisel fotoğraf metaverileri, API anahtarları veya yerel mutlak dosya yolları yerine yalnızca göreli depo yolları ve açık erişim HTTPS bağlantıları saklayın.
