---
id: "K-XXX"
title: "[Kaynak veya Konu Başlığı]"
tier: "tier-2-peer-reviewed" # tier-1-regulatory | tier-2-peer-reviewed | tier-3-market
domain: "[NN-alan-adi]"
category: "makaleler" # makaleler | dokumanlar | notlar | benchmarklar
status: "inceleniyor" # planlandı | inceleniyor | uygulandı | reddedildi | arşiv
verified_at: "YYYY-AA-GG"
related_modules: ["src/..."]
primary_url: "https://..."
---

# [K-XXX] — [Kaynak veya Konu Başlığı]

## TL;DR (AI Hızlı Özet)
[En fazla 4–5 satırda kaynağın temel bulgusu, bu projeye somut etkisi ve uygulanabilir kararı.]

**Bağımlı/İlgili Dosyalar:** [kaynakca/README.md](../README.md) · [kaynakca/KATALOG.md](../KATALOG.md) · [kaynakca/06-citations-and-bibliography/primary-sources.md](../06-citations-and-bibliography/primary-sources.md)

---

## 1. Kaynak Künyesi ve Güvenilirlik
- **Yazar / Kurum & Yıl:** [Yazarlar / Kurum (YYYY)]
- **Yayın Türü & Güvenilirlik:** `[tier-1-regulatory | tier-2-peer-reviewed | tier-3-market]`
- **Doğrulanmış Birincil Bağlantı:** `[Başlık](https://...)`

## 2. Temel Teknik Bulgular
- [Doğrudan birincil kaynaktan çıkarılmış madde 1]
- [Madde 2]

## 3. Mevcut Kod Tabanımızla Bağlantı
- **Etkilenen Modüller:** `src/...`, `tests/...`
- **Proje Kurallarıyla Uyum:** Yıkıcı-olmayan garanti (`src/safety.py`), tarih yasağı, gizlilik (`send_person_names_to_llm: false`), çevrimdışı test edilebilirlik.

## 4. Uygulanabilir Geliştirme Önerileri (`GO-XXX`)
- **Öneri:** [Öncelik `P0`/`P1`/`P2` — kısa uygulama özeti ve ölçüm metriği]
- **Riskler ve Ödünleşimler:** [Bellek, gecikme, karmaşıklık veya bakım riski]
