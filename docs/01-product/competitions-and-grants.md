# Kilometre Taşları, Yarışmalar, Hibeler ve Data Room Sicili (`competitions-and-grants.md`)

## TL;DR (AI Hızlı Özet)
Bu belge projenin doğrulanmış mühendislik kilometre taşlarını, olası TÜBİTAK/KOSGEB/küresel hibe & yarışma başvurularını ve yatırımcı Due Diligence Data Room hazırlık sicilini tek yerde toplar.
Kod tabanında bulunmayan tüm kurumsal, finansal, ekip ve hibe/ödül bilgileri sıfır halüsinasyon ilkesi gereği `[TODO: ...]` olarak bırakılmıştır.

**Bağımlı/İlgili Dosyalar:** [project-overview.md](project-overview.md) · [STATUS.md](../../STATUS.md) · [commercial-launch-guide.md](../03-legal-and-compliance/commercial-launch-guide.md)

---

## 1. Doğrulanmış Mühendislik Kilometre Taşları (Git & Kod Tabanı Kanıtlı)

| Tarih | Kilometre Taşı | Doğrulanan Çıktı |
| :--- | :--- | :--- |
| **2026-12-06 – 2026-12-10** | Faz 0–4 Temel Pipeline & CI | Patchright `batchexecute` RPC, SQLite WAL, GeoNames, ABTT+CSLS, `safety.py`, offline CI |
| **2026-12-10 – 2026-12-12** | Fotoğraf-Öncelikli Yerel Web Kontrol Paneli | Sıfırdan Web UI (`preview.{html,css,js}`), İşlemler sekmesi, allowlist `job_runner.py`, UTF-8 akışı |
| **2026-12-12 – 2026-12-13** | 87 Alanlık Akademik Araştırma Havuzu (`kaynakca/`) | 288 alt konu, `K-001`–`K-187`, 49 doğrulanmış birincil kaynak envanteri, `GO-001`–`GO-060` |
| **2026-12-14** | WP-4.1–WP-4.4 Genişlemesi | 23 CLI komutu, 14 SQLite tablosu (FTS5), XMP/GeoJSON/BagIt dışa aktarımı, MCP sunucusu, altın-set eval, 230 çevrimdışı test |
| **2026-12-15** | Kurumsal Dokümantasyon & AI-Native İşletim Sistemi | Temizlik denetimi, `AGENTS.md`, 8 ajan SOP, tam teknik/hukuki/ürün dokümantasyonu |

---

## 2. Kurucu Ekip ve Kurumsal Kimlik Sicili

- **Proje / Marka Adı:** Google Photos AI Organizer (`[TODO: Ticari marka tescil adı farklı olacaksa belirtin]`)
- **Resmî Web Sitesi / Domain:** `[TODO: https://... — şu an yalnızca GitHub: https://github.com/berat-yvz/Google-Photos-AI-Organizer]`
- **Şirket Unvanı / Tüzel Kişilik:** `[TODO: Kurulmadıysa "Bireysel açık kaynak proje" veya şirket unvanı]`
- **Kurucu(lar) & Roller:** `[TODO: Kurucu adları, LinkedIn/GitHub bağlantıları ve görev dağılımı]`
- **İletişim E-postası:** `[TODO: Resmi kurucu/yatırımcı iletişim adresi]`

---

## 3. Yarışmalar, Hızlandırıcılar ve Hibe Programları Sicili

| Program / Yarışma | Kapsam / Uygunluk | Başvuru Durumu | Tutar / Ödül | Notlar |
| :--- | :--- | :---: | :---: | :--- |
| **TÜBİTAK 1512 (BiGG)** | Yenilikçi AI & gizlilik-öncelikli yazılım girişimi | `[TODO: Planlanıyor / Başvuruldu / N/A]` | `[TODO]` | Akademik temelli `kaynakca/` + çalışan MVP + 263 test güçlü teknik dosya sunar |
| **KOSGEB Ar-Ge / İnovasyon** | Yerel-öncelikli hibrit VLM & kişisel bellek yazılımı | `[TODO]` | `[TODO]` | `[TODO]` |
| **TEKNOFEST / Üniversite / Hackathon** | Yapay zekâ / kişisel verimlilik / gizlilik | `[TODO]` | `[TODO]` | `[TODO]` |
| **Global Hibe / Open-Source Sponsorluk (NLnet, GitHub Sponsors)** | Açık kaynak, veri taşınabilirliği (XMP/BagIt), gizlilik | `[TODO]` | `[TODO]` | MIT lisansı + standart ihracatçılar açık kaynak hibelerine uygundur |

---

## 4. Yatırımcı / Hibe Due Diligence Data Room Kontrol Listesi

- [x] **Teknik Mimari & ADR Dokümantasyonu:** [system-architecture.md](../02-architecture/system-architecture.md), [adr-log.md](../02-architecture/adr-log.md)
- [x] **Kod Kalitesi & Otomatik Test Kanıtı:** `ruff check` (0 hata), 263 çevrimdışı test, GitHub Actions CI
- [x] **Güvenlik & Gizlilik Çerçevesi:** [SECURITY.md](../../SECURITY.md), [data-privacy-and-kvkk.md](../03-legal-and-compliance/data-privacy-and-kvkk.md)
- [x] **Bilimsel / Teknik Literatür Kanıtı:** [kaynakca/KAYNAK_ENVANTERI.md](../../kaynakca/KAYNAK_ENVANTERI.md)
- [ ] **Pitch Deck & 3 Yıllık Finansal Projeksiyon:** `[TODO: Hazırlanacak]`
- [ ] **Şirket Kuruluş, Ortaklık (Cap Table) ve IP Devir Belgeleri:** `[TODO: Şirketleşme aşamasında]`
- [ ] **Google Photos Protokol Riski Hukuki Değerlendirmesi & Takeout/Local-FS Ürün Stratejisi:** `[TODO: Avukat incelemesi]`
