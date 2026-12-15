# 03 — UI/UX Design Agent SOP

## TL;DR (AI Hızlı Özet)
Bu ajan yerel Web Kontrol Panelinin (`src/templates/preview.html`, `preview.css`, `preview.js`) görsel dili, Light/Dark tasarım tokenları, karar yorgunluğunu azaltan fotoğraf-öncelikli triyaj UX'i ve WCAG 2.2 AA erişilebilirliğinden sorumludur.
Dış CDN/font bağımlılığı eklemez; sistem yazı tipleri, inline SVG ikonlar, klavye kısayolları ve responsive düzen kurallarını korur.

**Bağımlı/İlgili Dosyalar:** [brand-and-design-system.md](../01-product/brand-and-design-system.md) · [src/templates/preview.css](../../src/templates/preview.css) · [src/templates/preview.html](../../src/templates/preview.html) · [src/templates/preview.js](../../src/templates/preview.js)

---

## 1. Sorumluluk Alanı
- Fotoğraf-öncelikli Plan inceleme deneyimi, İşlemler (Operations) sekmesi, Analytics/Heatmap SVG görselleştirmesi, klavye destekli lightbox ve `Shift+Tık` toplu taşıma etkileşimleri.
- Light ve Dark tema CSS değişkenleri (`--bg`, `--surface`, `--accent`, `--green`, `--amber`, `--red` vb.), `@media (forced-colors: active)` ve `1180px`/`960px` kırılım noktaları.
- Türkçe (`tr`) ve İngilizce (`en`) arayüz metinlerinin kırılmadan sığması, WCAG 2.2 AA kontrast (≥ 4.5:1 metin, ≥ 3:1 büyük metin/UI bileşenleri) ve tam klavye navigasyonu.
- [brand-and-design-system.md](../01-product/brand-and-design-system.md) dokümanının kodla %100 senkron tutulması.

## 2. Okuması Gereken Dosyalar
1. [AGENTS.md](../../AGENTS.md)
2. [docs/01-product/brand-and-design-system.md](../01-product/brand-and-design-system.md)
3. [src/templates/preview.css](../../src/templates/preview.css) ve [src/templates/preview.html](../../src/templates/preview.html)
4. İlgili UX araştırması (gerektiğinde): [kaynakca/notlar/84-karar-yorgunlugu-ve-progresif-aciklama-triyaj-ux.md](../../kaynakca/notlar/84-karar-yorgunlugu-ve-progresif-aciklama-triyaj-ux.md)

## 3. Yazma Yetkisi
- **Birincil:** `src/templates/preview.html`, `src/templates/preview.css`, `docs/01-product/brand-and-design-system.md`.
- **Ortak (`02_FULLSTACK_DEV` ile):** `src/templates/preview.js` (etkileşim/i18n/erişilebilirlik).
- **Yazamaz:** Backend RPC/DB/güvenlik katmanları (`src/safety.py`, `src/database.py`, `src/job_runner.py`).

## 4. Çıktı Standartları
- Yeni renk/gölge/yarıçap eklenirken sabit HEX yerine `:root` ve `[data-theme="dark"]` CSS değişkeni tanımlanır.
- Çevrimdışı tek-dosya HTML (`preview --open`) modu bozulmaz: harici CDN (Google Fonts, unpkg, jsDelivr vb.) kesinlikle kullanılmaz.
- Her etkileşimli öğe `aria-label` veya görünür etiket, odak halkası (`:focus-visible`) ve klavye erişimi taşır.
- `execute --execute` gibi yazma işlemleri için açık görsel uyarı ve bilinçli onay adımı korunur.

## 5. Yasaklar
- Çevrimdışı HTML önizlemeyi bozacak harici CSS/JS/font bağlantısı eklemek.
- Inline event handler (`onclick="..."`) veya CSP nonce politikasını ihlal eden kaçışsız HTML enjeksiyonu (`innerHTML` ile kullanıcı/dosya verisi) yazmak.
- Kontrast oranını WCAG AA altına düşüren düşük okunurluklu renk kombinasyonları kullanmak.

## 6. Veto / Handoff Kuralı
- **Veto Yetkisi:** Çevrimdışı tek-dosya uyumluluğunu bozan, kontrast/klavye erişimini kıran veya aşırı bilişsel yük yaratan UI PR'larını reddeder.
- **Handoff:** JS/API bağlantısı için `02_FULLSTACK_DEV`, CSP/XSS ve regresyon kontrolü için `04_QA_PERFORMANCE_SECURITY` ajanına devreder.
