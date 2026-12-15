# SECURITY.md — Güvenlik Politikası ve Tehdit Modeli

## TL;DR (AI Hızlı Özet)
Google Photos AI Organizer yerel-öncelikli çalışır: fotoğraf silme/arşivleme RPC'leri kod seviyesinde kalıcı engellidir (`src/safety.py`), Web Kontrol Paneli yalnızca `127.0.0.1` üzerinde dinler ve 4 katmanlı CSRF + OWASP başlıklarıyla korunur.
API anahtarları yalnızca `.gitignore` altındaki `.env` dosyasında tutulur; günlükler `PrivacyRedactionFilter` ile PII/token maskelemesinden geçer.
Güvenlik açıklarını public issue yerine özel kanaldan sorumlu bildirimle iletin.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](AGENTS.md) · [src/safety.py](src/safety.py) · [docs/03-legal-and-compliance/data-privacy-and-kvkk.md](docs/03-legal-and-compliance/data-privacy-and-kvkk.md) · [docs/02-architecture/system-architecture.md](docs/02-architecture/system-architecture.md)

---

## 1. Desteklenen Sürümler

| Sürüm | Güvenlik Güncellemesi Desteği |
| :--- | :---: |
| `1.0.x` (`main` dalı) | Destekleniyor |
| `< 1.0.0` | Desteklenmiyor |

---

## 2. Güvenlik Açığı Bildirimi (Responsible Disclosure)

Bir güvenlik açığı tespit ederseniz **public GitHub Issue açmayın**:

- **GitHub Private Security Advisory:** `https://github.com/berat-yvz/Google-Photos-AI-Organizer/security/advisories/new`
- **Doğrudan Güvenlik İletişimi:** `[TODO: Resmi güvenlik iletişim e-postası — ör. security@domain.tld]`
- **Hedeflenen Yanıt Süreleri:** İlk teyit 72 saat içinde, kritik güvenlik yaması hedefi 7 iş günü (`[TODO: Kurumsal SLA onaylanınca kesinleştirilecek]`).

Bildiriminizde yeniden üretme adımlarını, etkilenen modülü (`src/...`), etki değerlendirmesini ve mümkünse kişisel veriden arındırılmış PoC bilgisini paylaşın.

---

## 3. Kod Seviyesinde Zorunlu Güvenlik Mimarisi

| Güvenlik Katmanı | Uygulama Modülü | Sağlanan Koruma |
| :--- | :--- | :--- |
| **RPC Allowlist & Yıkıcı Engel** | [src/safety.py](src/safety.py), [src/gphotos_rpc.py](src/gphotos_rpc.py) | Yalnızca 5 okuma (`lcxiM`, `EzkLib`, `EWgK9e`, `Z5xsfc`, `snAcKc`) ve `--execute` modunda 2 yazma (`OXvT9d`, `E1Cajb`) RPC'sine izin verilir; çöp/çıkarma/arşiv/kilitli klasör RPC'leri `SafetyViolationError` ile durdurulur. |
| **Loopback & DNS Rebinding Koruması** | [src/preview_report.py](src/preview_report.py) | Sunucu yalnızca `127.0.0.1` arayüzüne bağlanır; katı `Host` başlığı allowlist'i uygulanır. |
| **CSRF & Execute Onay Jetonu** | [src/preview_report.py](src/preview_report.py) | `Sec-Fetch-Site`, `Origin`, `Content-Type` ve `X-CSRF-Token` doğrulaması; `execute --execute` için 120 saniye ömürlü tek kullanımlık nonce gerekir. |
| **OWASP Başlıkları & XSS Kaçışı** | [src/preview_report.py](src/preview_report.py) | CSP nonce, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `CORP: same-origin` ve `_safe_json_for_script` kaçışı. |
| **Allowlist Subprocess Koşucu** | [src/job_runner.py](src/job_runner.py) | Yalnızca tanımlı CLI aksiyonları argüman listesiyle çalıştırılır; keyfi shell yürütme engellidir. |
| **Prompt Injection Savunması** | [src/vision_analyzer.py](src/vision_analyzer.py), [tests/test_prompt_injection_defenses.py](tests/test_prompt_injection_defenses.py) | Güvenilmeyen dosya adı/açıklama/OCR metinleri `spotlight_untrusted_block` ile sınırlandırılır; `matched_existing_album` kapalı liste doğrulamasından geçer. |
| **PII Redaksiyonu & Yerel Karantina** | [src/logging_utils.py](src/logging_utils.py), [src/privacy_shield.py](src/privacy_shield.py), [src/sensitive_shield.py](src/sensitive_shield.py) | API anahtarları, tokenlar, TCKN/Luhn kart numaraları ve e-postalar günlüklerden maskelenir; ICAO MRZ pasaport/kimlik ve hassas belgeler bulut öncesi yerel karantinaya alınabilir. |
| **Veri Bütünlüğü & Eşzamanlılık** | [src/atomic_io.py](src/atomic_io.py), [src/database.py](src/database.py) | `flush` + `os.fsync` + `os.replace` atomik dosya yazımı, süreçler arası `data/.pipeline.lock`, `execute --execute` öncesi otomatik SQLite yedeği. |

---

## 4. Kullanıcı Sorumlulukları

- `.env` dosyasını ve `data/.browser_profile/` klasörünü (aktif Chrome oturum çerezlerini içerir) asla paylaşmayın veya yedekleme bulutlarına şifresiz yüklemeyin.
- Yalnızca kendi bilgisayarınızdan `127.0.0.1` üzerinden erişin; yerel Web Kontrol Panelini ters vekil (reverse proxy) ile internete açmayın.
- Çevrimdışı tam gizlilik gerekiyorsa `vision.embedding_provider: "local_tfidf"` veya yerel `ollama` profilini tercih edin.
