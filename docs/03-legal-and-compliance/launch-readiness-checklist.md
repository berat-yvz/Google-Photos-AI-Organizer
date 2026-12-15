# Go-Live ve Ticari Çıkış Hazırlık Kontrol Listesi (`launch-readiness-checklist.md`)

## TL;DR (AI Hızlı Özet)
Bu dosya projenin (Faz A) Açık Kaynak v1.x Yayını ve (Faz B) Ticari / Yatırımcı Hazırlığı için teknik, güvenlik, hukuki, ödeme ve operasyonel Go-Live maddelerini işaretlenebilir kontrol listesi olarak birleştirir.
Teknik çekirdek ve çevrimdışı test kapısı büyük ölçüde tamamlanmıştır; ticari lansman ve şirketleşme maddeleri açık `[TODO]` blocker'larıdır.

**Bağımlı/İlgili Dosyalar:** [STATUS.md](../../STATUS.md) · [commercial-launch-guide.md](commercial-launch-guide.md) · [data-privacy-and-kvkk.md](data-privacy-and-kvkk.md) · [consumer-payment-and-contracts.md](consumer-payment-and-contracts.md)

---

## Faz A — Açık Kaynak v1.x Yayın Hazırlığı (GitHub / Topluluk)

### Teknik & Kalite
- [x] `ruff check src tests main.py` sıfır hatayla geçiyor.
- [x] `pytest -v` (230 çevrimdışı test / 47 dosya) sıfır canlı API ile geçiyor.
- [x] Altın-set değerlendirme regresyon kapısı (`tests/fixtures/baseline_metrics.json`) CI'da aktif.
- [x] Tüm aktif `.md` dokümanlarında 0 kırık iç link, 0 eksik `## TL;DR`, 0 gizli anahtar sızıntısı.
- [ ] Çalışma ağacındaki bekleyen değişikliklerin temiz commit'lerle `main` dalına alınması ve GitHub Actions CI'ın (Win + Ubuntu, Py 3.11/3.13) yeşil doğrulanması.
- [ ] WP-4.3/WP-4.4 modüllerinin (`local_vlm`, `sensitive_shield`, `smart_albums`, `video_keyframes`, `backends`) `main.py` CLI'a bağlanması.

### Güvenlik & Açık Kaynak Hijyeni
- [x] `src/safety.py` yıkıcı RPC engelleri ve tarih yasağı testlerle kilitli.
- [x] Loopback `127.0.0.1`, Host allowlist, 4 katmanlı CSRF, 120s execute nonce ve OWASP başlıkları aktif.
- [x] `.env` ve `data/` `.gitignore` altında; `git ls-files` içinde 0 kişisel veri veya gizli anahtar.
- [x] `SECURITY.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` (MIT) ve GeoNames CC BY 4.0 atfı mevcut.
- [ ] `[TODO]` `SECURITY.md` içine resmi güvenlik iletişim e-postasının eklenmesi.

---

## Faz B — Ticari Lansman & Yatırımcı Due Diligence (Ücretli Sürüm / SaaS Açılırsa)

### Hukuk, Marka & Gizlilik
- [ ] `[TODO]` Google markasını içermeyen özgün ticari marka adı seçimi ve TÜRKPATENT / WIPO marka araştırması.
- [ ] `[TODO]` Google Photos `batchexecute` vs. Takeout/Local-FS ticari dağıtım riskinin avukat tarafından yazılı değerlendirilmesi.
- [ ] `[TODO]` Avukat onaylı KVKK/GDPR Aydınlatma Metni, Açık Rıza metni (yurt dışı AI aktarımı + biyometrik kişi eşleme), Kullanım Koşulları, Ön Bilgilendirme ve Mesafeli Satış Sözleşmesi.
- [ ] `[TODO]` İlk kurulumda (`setup` / Web UI) aydınlatma + veri aktarım onay kaydı ve tek komutlu yerel veri imha (`cleanup --purge-all-local-data`) geliştirilmesi.
- [ ] `[TODO]` Merkezi sunucu açılırsa 72 saat veri ihlali müdahale SOP'si ve DPO / İrtibat Kişisi ataması.

### Şirketleşme, Vergi & Ödeme
- [ ] `[TODO]` Şirket kuruluşu (Ltd. / A.Ş.), MERSİS, VKN, KEP ve e-Fatura/e-Arşiv entegrasyonu.
- [ ] `[TODO]` Yurt dışı bulut/AI harcamaları için KDV-2 ve stopaj konusunda mali müşavir yazılı görüşü.
- [ ] `[TODO]` ETBİS ve (pazarlama e-postası varsa) İYS kayıtları.
- [ ] `[TODO]` Ödeme kuruluşu (PayTR / iyzico veya global MoR: Paddle / Lemon Squeezy) canlı aktivasyonu ve PCI-DSS hosted checkout doğrulaması.

### Operasyon & Ürün Ölçümü
- [ ] `[TODO]` Tek-tık masaüstü kurucu / imzalı dağıtım paketi (Windows/macOS).
- [ ] `[TODO]` 100K–200K fotoğraf sentetik yük testi ve performans benchmark raporu.
- [ ] `[TODO]` Canlı kullanıcı destek kanalı, gizlilik-temiz sürüm bildirim akışı ve ölçüm panosu (MRR/dönüşüm/destek SLA).
