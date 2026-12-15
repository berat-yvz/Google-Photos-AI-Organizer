# Marka ve Tasarım Sistemi (`brand-and-design-system.md`)

## TL;DR (AI Hızlı Özet)
Bu belge [src/templates/preview.css](../../src/templates/preview.css) ve [src/preview_report.py](../../src/preview_report.py) dosyalarından birebir çıkarılmış Light/Dark renk paletini (HEX/RGBA), tipografi yığınını, gölge/yarıçap sistemini, aktivite heatmap SVG renklerini ve WCAG 2.2 AA kurallarını tanımlar.
Tasarım dili fotoğraf-öncelikli, sıfır harici CDN'li (tamamen çevrimdışı çalışan) ve karar yorgunluğunu azaltan progresif açıklama (progressive disclosure) ilkelerine dayanır.

**Bağımlı/İlgili Dosyalar:** [03_UI_UX_DESIGN_AGENT.md](../00-agents/03_UI_UX_DESIGN_AGENT.md) · [src/templates/preview.css](../../src/templates/preview.css) · [src/templates/preview.html](../../src/templates/preview.html) · [src/templates/preview.js](../../src/templates/preview.js)

---

## 1. Tasarım İlkeleri

1. **Fotoğraf-Öncelikli Hiyerarşi:** Arayüz kromu nötr yüzeylerde (`#f6f7f9` / `#0f1115`) geri planda kalır; fotoğraf kareleri ve albüm başlıkları odak noktasıdır.
2. **Sıfır Harici Ağ Bağımlılığı:** `plan_preview.html` tek dosya olarak çevrimdışı açılabilmelidir. Tüm ikonlar satır içi (inline) SVG'dir; sistem fontları kullanılır; dış CDN yasaktır.
3. **Karar Yorgunluğunu Azaltma:** Sabit (sticky) albüm başlıkları, arketip/yoğunluk filtreleri, önerilen sonraki adım kartı, `Shift+Tık` toplu seçim, tek tıkla geri alma (Undo) ve bilinçli onay korumalı `execute --execute`.

---

## 2. Doğrulanmış Renk Paleti (Koddan Birebir Çıkarılmıştır)

### A. Light Tema (`:root` — `src/templates/preview.css`)
| Token | Değer (HEX / RGBA) | Kullanım Alanı |
| :--- | :--- | :--- |
| `--bg` | `#f6f7f9` | Sayfa ana arka planı |
| `--surface` | `#ffffff` | Kartlar, kenar çubuğu, modallar |
| `--surface-subtle` | `#f1f3f6` | İkincil paneller, girdi alanları, rozet zemini |
| `--surface-hover` | `#eaeef4` | Hover durumları |
| `--border` / `--border-strong` | `#e5e7eb` / `#d1d5db` | İnce ayırıcılar ve vurgulu kenarlıklar |
| `--text` | `#111827` | Birincil metin |
| `--text-secondary` | `#4b5563` | İkincil açıklama metni |
| `--muted` | `#6b7280` | Meta bilgi, zaman damgası, pasif etiket |
| `--accent` / `--accent-hover` | `#1a73e8` / `#155ec0` | Birincil eylem, aktif sekme, seçili öğe |
| `--accent-soft` | `rgba(26, 115, 232, 0.1)` | Seçili alan dolgusu, bilgi rozeti |
| `--green` / `--green-hover` | `#16a34a` / `#15803d` | Başarılı durum, onaylı plan, kaydetme |
| `--green-soft` | `rgba(22, 163, 74, 0.12)` | Başarı rozeti zemini |
| `--amber` / `--amber-soft` | `#d97706` / `rgba(217, 119, 6, 0.12)` | Uyarı, sınırda eşleşme, inceleme gerektirir |
| `--red` / `--red-soft` | `#dc2626` / `rgba(220, 38, 38, 0.1)` | Hata, reddedilen/engelli eylem, kritik uyarı |

### B. Dark Tema (`[data-theme="dark"]` — `src/templates/preview.css`)
| Token | Değer (HEX / RGBA) |
| :--- | :--- |
| `--bg` / `--surface` | `#0f1115` / `#171a21` |
| `--surface-subtle` / `--surface-hover` | `#1e222b` / `#262b36` |
| `--border` / `--border-strong` | `#272c38` / `#374151` |
| `--text` / `--text-secondary` / `--muted` | `#f3f4f6` / `#cbd5e1` / `#9ca3af` |
| `--accent` / `--accent-hover` / `--accent-soft` | `#60a5fa` / `#3b82f6` / `rgba(96, 165, 250, 0.14)` |
| `--green` / `--green-hover` / `--green-soft` | `#22c55e` / `#16a34a` / `rgba(34, 197, 94, 0.14)` |
| `--amber` / `--amber-soft` | `#f59e0b` / `rgba(245, 158, 11, 0.15)` |
| `--red` / `--red-soft` | `#f87171` / `rgba(248, 113, 113, 0.14)` |

### C. Aktivite Heatmap SVG Paleti (`src/preview_report.py` — `build_heatmap_svg`)
5 seviyeli aktivite skalası: `#1e293b` (0) → `#155e75` (1) → `#0891b2` (2) → `#06b6d4` (3) → `#22d3ee` (4).

---

## 3. Tipografi, Yarıçap, Gölgeler ve Gradyanlar

- **Ana Yazı Tipi (Sans):** `-apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", Roboto, sans-serif`
- **Kod / Log / Komut Yazı Tipi (Mono):** `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`
- **Köşe Yarıçapları:** `--radius-sm: 8px` · `--radius-md: 12px` · `--radius-lg: 16px`
- **Izgara Minimum Kart Genişliği:** `--card-min: 210px`
- **Gölgeler:**
  - Light: `--shadow-sm: 0 1px 2px rgba(16, 24, 40, 0.05)` · `--shadow-md: 0 10px 28px rgba(16, 24, 40, 0.12)` · `--shadow-lg: 0 24px 56px rgba(16, 24, 40, 0.22)`
  - Dark: `--shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.35)` · `--shadow-md: 0 12px 28px rgba(0, 0, 0, 0.45)` · `--shadow-lg: 0 24px 60px rgba(0, 0, 0, 0.65)`
- **Gradyanlar:**
  - Önerilen adım / vurgu yüzeyi: `linear-gradient(135deg, color-mix(in srgb, var(--accent) ...))`
  - Üst vurgu çizgisi: `linear-gradient(90deg, transparent, #60a5fa, transparent)`

---

## 4. Responsive Kırılımlar ve WCAG 2.2 AA Erişilebilirlik Kuralları

- **Kırılım Noktaları (`src/templates/preview.css`):**
  - `@media (max-width: 1180px)`: Kenar çubuğu / üst araç çubuğu kompakt yerleşim.
  - `@media (max-width: 960px)`: Tek sütun / mobil uyumlu ızgara ve operasyon kartları.
  - `@media (forced-colors: active)`: Windows Yüksek Kontrast modu desteği.
- **Zorunlu UI & Erişilebilirlik Kuralları:**
  1. Tüm metin kontrastları WCAG 2.2 AA (≥ 4.5:1 normal metin, ≥ 3:1 büyük başlık ve UI kontrol kenarlığı) hedefini korumalıdır.
  2. Lightbox, albüm listesi ve toplu taşıma kontrolleri tam klavye navigasyonu ve görünür odak halkasıyla çalışmalıdır.
  3. Durum bilgisi yalnızca renkle verilmez (ikon + metin etiketi birlikte kullanılır).
  4. Türkçe (`tr`) ve İngilizce (`en`) etiketler buton taşması yaratmayacak uzunlukta tutulur.
  5. Kullanıcı kaynaklı dosya adları ve albüm başlıkları asla kaçışsız `innerHTML` ile basılmaz.

## Albüm seçkisi

[Panel](../../src/templates/preview.js) açılışta her gruptan en fazla üç kare gösterir. Seçili karelere öncelik verir ve ardışık çekimlerin kapağı doldurmaması için grup boyunca eşit aralıklarla örnekler. Kapak seçildiğinde düzenleme araçları görünür. Mobilde albüm çekmecesi kapalı başlar. [Rapor üreticisi](../../src/preview_report.py) çevrimdışı sürüme JPEG önizlemeleri gömer. Büyük planlarda önizleme boyutu 384 pikselden 48 piksele kadar düşebilir.
