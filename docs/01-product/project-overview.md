# Ürün Genel Bakışı ve Değerleme Tezi (`project-overview.md`)

## TL;DR (AI Hızlı Özet)
Google Photos AI Organizer (`v1.0.0`, MIT), binlerce fotoğrafı tarih klasörleri yerine konu, mekân, seyahat, etkinlik ve kişi/evcil hayvan temalı albümlere ayıran yerel-öncelikli (local-first) Python + Web Kontrol Paneli + MCP platformudur.
31 Mart 2025 Google Photos Library API kısıtını aşan yıkıcı-olmayan RPC mimarisi, 3×3 contact-sheet ile ~9× VLM maliyet düşüşü ve ABTT+CSLS+PhotoTOC+HITL algoritmik hendeği ürünün temel farklılaştırıcılarıdır.
WP-4.3/4.4 modülleri CLI ve yerel akışa bağlandı. 265 çevrimdışı test geçiyor. Windows paketi için temiz ortam doğrulaması ve imzalama bekliyor.

**Bağımlı/İlgili Dosyalar:** [README.md](../../README.md) · [STATUS.md](../../STATUS.md) · [target-audience-and-market.md](target-audience-and-market.md) · [system-architecture.md](../02-architecture/system-architecture.md)

---

## 1. Ürün Tanımı ve Çözdüğü Problem

Kişisel fotoğraf arşivleri (10.000–200.000+ öğe) zamanla ekran görüntüleri, fişler, bulanık çekimler ve dağınık geziler arasında yönetilemez hale gelir. Mevcut çözümlerin üç yapısal açığı vardır:

1. **Google Photos Library API Kısıtı (31 Mart 2025):** Google, üçüncü parti uygulamaların kullanıcının tüm fotoğraf kütüphanesini okumasına izin veren `photoslibrary.readonly` kapsamını kaldırdı; klasik API tabanlı düzenleyiciler çalışamaz hale geldi.
2. **Tarih Klasörü Tuzağı:** Çoğu araç fotoğrafları yalnızca *"Ocak 2026"* gibi kronolojik klasörlere böler; kullanıcı *"Viyana Gezisi"*, *"Doğa Yürüyüşleri"* veya *"Belgeler ve Fişler"* gibi tematik bütünlük elde edemez.
3. **Gizlilik ve Maliyet Bariyeri:** Fotoğrafları tek tek ticari bulut SaaS servislerine yüklemek hem yüksek VLM maliyeti doğurur hem de özel fotoğraf/yüz/konum verileri açısından ağır gizlilik riski taşır.

**Çözüm:** Google Photos AI Organizer, standart 4–8 GB RAM'li kullanıcı bilgisayarında (GPU/PyTorch gerekmeden) çalışır; fotoğrafları asla silmeden/arşivlemeden yerel olarak ön-filtreler, 3×3 contact-sheet ve hibrit embedding (Gemini / Ollama / `local_tfidf`) ile tematik albümler önerir ve yerel Web Kontrol Panelinde insan onayından (`HITL`) geçirdikten sonra uygular.

---

## 2. Vizyon ve Savunulabilir Hendekler (Moat)

- **Vizyon:** `[TODO: Proje sahibi tarafından teyit edilecek uzun vadeli ticari/açık kaynak vizyonu — ör. açık kaynak kişisel fotoğraf zekâsı standardı + çoklu arka uçlu (Google Photos / Takeout / Local FS / Immich) yerel-öncelikli kürasyon platformu]`
- **Teknik ve Ürün Hendekleri (Kod Tabanından Doğrulanmış):**
  1. **Kod Seviyesinde Yıkıcı-Olmayan Güvenlik:** `src/safety.py` yıkıcı RPC'leri (`XwAOJf`, `ycV3Nd`, `LjmOue`, `w7TP3c` vb.) kalıcı olarak engeller; tüm planlama varsayılan olarak Dry-Run'dır ve `--execute` öncesi otomatik SQLite yedeği alınır.
  2. **Akademik Temelli Algoritmik Boru Hattı:** 87 ana alanda 288 konuluk [kaynakca/](../../kaynakca/README.md) araştırma havuzuna dayanan PhotoTOC olay segmentasyonu, ABTT + CSLS hubness giderme, Rocchio/Tip-Adapter kullanıcı geri bildirim öğrenmesi, FINCH/HDBSCAN/Agglomerative kümeleme, kanıtsız toponim halüsinasyon kalkanı ve oturum düzeltmesi.
  3. **Sıfır-GPU ve Free-Tier Ekonomisi:** 3×3 contact-sheet birleştirme, dHash burst kopya yayılımı, yerel ön filtreler (`EzkLib` + UI düzlük + Laplacian), MRL `768` vektör sıkıştırma ve `llm_decision_cache` ile yüksek kütüphanelerde bile düşük API tüketimi; isteğe bağlı tamamen çevrimdışı `ollama`/`local_tfidf` modu.
  4. **Standartlara Dayalı Kilitlenmeme (No Vendor Lock-in):** ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt ve SQLite `VACUUM INTO` dışa aktarımı + salt-okunur MCP sunucusu + `src/backends/` (Local FS, Google Takeout).

---

## 3. Canlı Kod Doğrulamalı Durum Karnesi

| Bileşen | Canlı Durum | Doğrulanan Kapsam |
| :--- | :---: | :--- |
| **CLI Uygulaması (`main.py`)** | Üretime Hazır | 25 Typer + Rich komutu, Windows `gphotos.cmd` kısayolu |
| **Faz 0–4 Çekirdek Pipeline** | Üretime Hazır | Oturum, delta tarama, GeoNames, VLM analiz, ABTT+CSLS planlama, bisection yürütme |
| **Yerel Web Kontrol Paneli (`ui`)** | Üretime Hazır | 14 loopback API ucu, Light/Dark tema, İşlemler sekmesi, FTS5 arama, Rebalancer, Heatmap |
| **Veritabanı (`src/db_schema.py`)** | Üretime Hazır | SQLite WAL Şema v4: 14 tablo, 11 indeks, `vision_fts` (3 trigger + TR katlama) |
| **Veri Taşınabilirliği & MCP** | Üretime Hazır | `export` (XMP/GeoJSON/BagIt/SQLite), `verify-archive`, `mcp` (3 salt-okunur araç) |
| **WP-4.3 / WP-4.4 Modülleri** | CLI bağlantısı tamamlandı | `local_vlm.py`, `sensitive_shield.py`, `smart_albums.py`, `video_keyframes.py`, `backends/` |
| **Çevrimdışı Test & CI** | Yeşil | 265 test / 49 dosya (`pytest`), Ruff linter, GitHub Actions (Win + Ubuntu, Py 3.11/3.13) |
| **Ticarileşme / Ödeme / Hukuk** | Taslak (`[TODO]`) | Ödeme, şirketleşme, sözleşme ve canlı analitik kodda yoktur; uyum çerçevesi `docs/03-legal-and-compliance/` altındadır |

---

## 4. Bugüne Kadar Tamamlanan Başlıca Aşamalar

- **Temel Çekirdek (Faz 1–4):** Patchright `batchexecute` RPC motoru, `EzkLib` sunucu gürültü sinyalleri, dHash burst, çevrimdışı GeoNames + `cKDTree`, 3×3 contact-sheet VLM ve allowlist korumalı yürütücü.
- **Zekâ ve Ölçek İyileştirmeleri:** ABTT + CSLS, MRL 768, Rocchio/Tip-Adapter geri bildirimi, mikro-küme konsolidasyonu, `pending_micro_clusters`, sadık başlık & toponim kalkanı, prompt-injection spotlighting, FTS5 hibrit arama, çevrimdışı altın-set eval kapısı (`baseline_metrics.json`).
- **Web Kontrol Paneli & Kurumsal Altyapı:** Fotoğraf-öncelikli sıfırdan Web UI, 4 katmanlı CSRF + OWASP sertleştirme, JSONL PII-temiz günlükleme, süreçler arası kilit, atomik yazma ve AI-Native kurumsal dokümantasyon mimarisi.
