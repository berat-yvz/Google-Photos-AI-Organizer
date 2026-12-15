# Pull Request Şablonu

## TL;DR (AI Hızlı Özet)
Her PR değişikliği özetini, ilgili issue/öneri kimliğini (`GO-XXX` / `ADR-XXX`), güvenlik etkisi kontrolünü ve çevrimdışı `ruff` + `pytest` sonuçlarını içermelidir.

**Bağımlı/İlgili Dosyalar:** [CONTRIBUTING.md](../CONTRIBUTING.md) · [AGENTS.md](../AGENTS.md) · [SECURITY.md](../SECURITY.md)

---

## Değişiklik Özeti

- **Ne değişti?** (Kısa, teknik özet)
- **Neden gerekli?** (İlgili Issue / `GO-XXX` / `ADR-XXX` bağlantısı)
- **Etkilenen Modüller:** (`src/...`, `tests/...`, `docs/...`)

## Güvenlik ve Mimari Kontrol Listesi

- [ ] `src/safety.py` yıkıcı RPC engelleri ve tarih bazlı albüm yasağı korundu.
- [ ] `privacy.send_person_names_to_llm: false` varsayılanı ve PII redaksiyonu korundu.
- [ ] Web UI değişikliği varsa `127.0.0.1` loopback, CSRF ve OWASP başlıkları doğrulandı.
- [ ] `.env`, API anahtarı, çerez veya kişisel fotoğraf verisi commit edilmedi.
- [ ] İlgili dokümantasyon (`STATUS.md`, `CHANGELOG.md`, `docs/...`) güncellendi ve yeni/güncel `.md` dosyaları `## TL;DR (AI Hızlı Özet)` içeriyor.

## Doğrulama Çıktıları

- [ ] `ruff check src tests main.py` — **0 hata**
- [ ] `pytest -v` — **tüm çevrimdışı testler geçti**
- [ ] Yeni davranış için çevrimdışı birim/entegrasyon testi eklendi (canlı API çağrısı yok)
