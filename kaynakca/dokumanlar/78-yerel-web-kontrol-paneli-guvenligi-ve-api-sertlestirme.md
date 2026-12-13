# Alan 78: Yerel Web Kontrol Paneli Güvenliği ve API Sertleştirme

- **Katalog ID:** `K-158`, `K-159`, `K-160`
- **Kategori:** Güvenlik Standardı ve Mimari Dokümantasyon — Loopback Web Uygulama Güvenliği (`dokumanlar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 78 (Konu 259, 260, 261)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Resmî Web Standartları ve Güvenlik Rehberleri — OWASP Cheat Sheet Series, W3C/WICG Private Network Access, W3C Fetch Metadata / MDN)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/preview_report.py`, `src/job_runner.py`, `src/templates/preview.js`, `src/templates/preview.html`, `src/db_schema.py`

---

## Kısa Özet

Google Photos AI Organizer'ın Web Kontrol Paneli (`src/preview_report.py`), `ThreadingHTTPServer(("127.0.0.1", port))` ile yalnızca yerel geri-döngü (loopback) arayüzüne bağlanır ve dış ağa açılmaz. Ancak yalnızca `127.0.0.1` üzerinde dinlemek tek başına **DNS Rebinding** ve **Simple Request Cross-Site Request Forgery (CSRF)** saldırılarını engellemez: kullanıcının aynı tarayıcıda ziyaret ettiği harici bir zararlı web sayfası, CORS preflight tetiklemeden (`Content-Type: text/plain`, `mode: "no-cors"`) `http://127.0.0.1:8765/api/jobs/run` veya `/api/save-plan` uç noktasına `POST` isteği gönderebilir. Bu belge; **WICG Private Network Access** [1], **OWASP CSRF Prevention Cheat Sheet** [2], **MDN / W3C Fetch Metadata (`Sec-Fetch-Site`)** [3] ve **OWASP HTTP Security Response Headers** [4] rehberlerini esas alarak yerel kontrol panelini derinlemesine savunma (defense-in-depth) ilkeleriyle sertleştirme mimarisini tanımlar.

---

## 259. Loopback (`127.0.0.1`) Sunucularda DNS Rebinding ve `Host` Başlığı Doğrulaması (`K-158`)

### 1. Literatür ve Teknik Bulgular

- **Özel Ağ ve Loopback Saldırı Yüzeyi (WICG Private Network Access, §1.1 & §5.3–5.4) [1]:** WICG *Private Network Access* (PNA) belirtimi, standart CORS politikasının `CORS-safelisted` yöntem ve başlıklarla yapılan isteklerde preflight tetiklemediğini; saldırganın yanıtı okumaya ihtiyaç duymadan yalnızca isteğin yan etkisiyle yerel/özel servislere CSRF saldırısı düzenleyebildiğini vurgular [1].
- **DNS Rebinding Vektörü ve Sunucu Sorumluluğu (§5.3–5.4) [1]:** Bir saldırgan kendi kontrolündeki bir alan adını (ör. `evil.example`) kısa TTL ile önce kendi IP'sine, ardından `127.0.0.1` adresine çözümletirse, tarayıcı `evil.example:8765` kökeninden aynı köken (same-origin) gibi yerel sunucuya hem okuma (`GET /api/status`) hem yazma (`POST /api/jobs/run`) yapabilir. PNA belirtimi (§5.4) tarayıcı katmanındaki korumaların tek başına yeterli olmadığını, **yerel web servislerinin kendi CSRF ve `Host` doğrulamasını uygulamak zorunda olduğunu** açıkça belirtir [1].
- **Katı `Host` Allowlist Savunması:** Yerel HTTP sunucusu her istekte `Host` başlığını yalnızca gerçekte bağlandığı loopback uç noktalarıyla (`127.0.0.1:<bound_port>`, `localhost:<bound_port>`) birebir (case-insensitive) eşleştirmeli; `evil.example:8765` gibi tüm diğer `Host` değerlerini `403 Forbidden` ile reddetmelidir.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/preview_report.py` (`create_preview_http_server`, `PreviewRequestHandler`): Sunucu `("127.0.0.1", int(port))` üzerinde açılır (dış ağa kapalıdır — proje kuralıyla uyumlu). Ancak `do_GET` ve `do_POST` yöntemlerinde **`Host` başlığı denetimi yoktur**. Bu nedenle DNS Rebinding ile `Host: attacker.tld:8765` üzerinden gelen bir istek `GET /api/status`, `GET /api/jobs` ve `POST /api/jobs/run` uç noktalarına erişebilir.
- `src/preview_report.py` (satır 371–374): Statik dosya sunumunda `candidate.is_relative_to(asset_root)` ile dizin geçişi (path traversal) koruması mevcuttur; `Host` doğrulaması bu korumayı ağ/köken katmanında tamamlar.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-011` (`P0` — Katı Loopback `Host` Başlığı Allowlist Kapısı):** `src/preview_report.py` içindeki `PreviewRequestHandler` sınıfına tüm `GET`/`POST` isteklerinin en başında çalışan `_validate_loopback_host()` metodu ekle. Yalnızca `f"127.0.0.1:{bound_port}"`, `f"localhost:{bound_port}"` (ve IPv6 gerekirse `[::1]:{bound_port}`) kabul edilsin; uyumsuz `Host` başlıkları `403 Forbidden` ile reddedilsin. Çevrimdışı `pytest` testleriyle (`create_preview_http_server(port=0)`) sahte `Host` başlığı reddi doğrulansın.

---

## 260. Oturum-İçi CSRF Token, `Sec-Fetch-Site` ve `/api/jobs/run` Yetki Koruması (`K-159`)

### 1. Literatür ve Teknik Bulgular

- **Fetch Metadata (`Sec-Fetch-Site`) ile Hafif CSRF Engelleme [2][3]:** OWASP CSRF Prevention Cheat Sheet [2] ve MDN `Sec-Fetch-Site` dokümantasyonu [3], Mart 2023'ten bu yana tüm modern tarayıcılarda (%98+ küresel kapsama) desteklenen `Sec-Fetch-Site` başlığının (`same-origin`, `same-site`, `cross-site`, `none`) yasaklı istek başlığı (*Forbidden request header*, JavaScript ile taklit edilemez) olduğunu belirtir. Kritik ayrıntı: W3C *Secure Contexts* uyarınca **`localhost` ve `127.0.0.0/8` "potansiyel olarak güvenilir (potentially trustworthy)" URL sayıldığı için tarayıcılar `Sec-Fetch-Site` başlığını yerel `http://127.0.0.1:<port>` sunucusuna da gönderir** [2].
- **Basit İstekleri (Simple Requests) Yasaklama ve Özel Başlık Zorunluluğu [2]:** OWASP rehberi, JSON API'lerin `Content-Type: application/json` dışındaki basit içerik türlerini (`text/plain`, `application/x-www-form-urlencoded`, `multipart/form-data`) reddetmesini ve özel bir istek başlığı (ör. `X-CSRF-Token`) zorunlu kılmasını önerir [2]. Özel başlık tarayıcıda CORS preflight (`OPTIONS`) tetikler; sunucu `Access-Control-Allow-Origin` vermediği için harici sitelerin isteği tarayıcı tarafından engellenir.
- **Hassas İşlemler İçin Oturum-İçi Senkronizasyon Jetonu (Synchronizer Token) [2]:** Sunucu başlatıldığında `secrets.token_urlsafe(32)` ile bellekte tek oturumluk rastgele bir `csrf_token` üretilip yalnızca `index.html` içine gömülür (`meta` veya JS sabiti); tüm durum değiştiren `POST` istekleri (`/api/save-plan`, `/api/jobs/run`, `/api/jobs/cancel`) `hmac.compare_digest` ile `X-CSRF-Token` başlığını doğrulamak zorundadır.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/preview_report.py` (`PreviewRequestHandler.do_POST`, satır 397–450): Şu an `/api/jobs/run`, `/api/jobs/cancel` ve `/api/save-plan` uç noktalarında **ne `Content-Type: application/json` kontrolü, ne `Sec-Fetch-Site` / `Origin` kontrolü, ne de `X-CSRF-Token` doğrulaması vardır**.
- `src/job_runner.py` (`build_allowlisted_cli_args`, satır 68–74 & 97–98): İş koşucu keyfi kabuk komutu çalıştırmaz (güçlü allowlist mevcuttur), ancak `action="execute"` (`options={"confirmed": True}`) veya `action="cleanup"` JSON gövdesiyle `POST /api/jobs/run` üzerinden tetiklenebilir. `Content-Type` ve CSRF kontrolü olmadığında, aynı tarayıcıdaki kötü niyetli bir sekme `mode: "no-cors"` + `Content-Type: text/plain` JSON gövdesiyle `execute --execute` veya `cleanup --execute` işlemini kullanıcının haberi olmadan başlatabilir!

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-012` (`P0` — Çok Katmanlı CSRF Kalkanı: `Sec-Fetch-Site` + `Origin` + `Content-Type` + `X-CSRF-Token`):** `src/preview_report.py` içindeki tüm `POST` uç noktalarında (`/api/save-plan`, `/api/jobs/run`, `/api/jobs/cancel`) şu 4 denetimi zorunlu kıl:
  1. `Sec-Fetch-Site` başlığı mevcutsa yalnızca `same-origin` kabul et (`cross-site` / `same-site` → `403`).
  2. `Origin` başlığı mevcutsa yalnızca `http://127.0.0.1:<bound_port>` veya `http://localhost:<bound_port>` kabul et (`403`).
  3. Gövde alan uç noktalarda `Content-Type` başlığının `application/json` ile başlamasını zorunlu kıl (`415 Unsupported Media Type`).
  4. Sunucu oturumunda `secrets.token_urlsafe(32)` ile üretilen `X-CSRF-Token` başlığını `hmac.compare_digest` ile doğrula (`src/templates/preview.js` tüm `fetch(..., {method: 'POST'})` çağrılarına bu başlığı otomatik eklesin).
- **`GO-013` (`P1` — `execute --execute` İçin Kısa Ömürlü Tek-Kullanımlık Onay Jetonu):** `src/job_runner.py` ve `src/preview_report.py` içinde yalnızca `options.confirmed = true` boole değeri yerine, `plan_run_id` + zaman damgası bağlı tek-kullanımlık bir onay anahtarıyla `execute` çağrısını yetkilendir; böylece yanlışlıkla veya tekrar oynatılan (replay) isteklerle Google Fotoğraflar'a yazma tetiklenemesin.

---

## 261. Yerel Sunucu Güvenlik Başlıkları ve Yürütme Denetim İzi (`K-160`)

### 1. Literatür ve Teknik Bulgular

- **OWASP HTTP Güvenlik Yanıt Başlıkları [4]:** OWASP *HTTP Security Response Headers Cheat Sheet*, tarayıcı tabanlı saldırıları (clickjacking, MIME sniffing, XSS, cross-origin kaynak sızıntısı) önlemek için her HTTP yanıtında şu başlıkların gönderilmesini önerir [4]:
  - `Content-Security-Policy`: `default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'` (inline betikler için per-request `nonce` veya SHA-256 hash).
  - `X-Frame-Options: DENY` (CSP `frame-ancestors 'none'` ile birlikte geriye dönük clickjacking koruması) [4].
  - `X-Content-Type-Options: nosniff` (thumbnail veya JSON yanıtlarının tarayıcı tarafından HTML/JS olarak yorumlanmasını engeller) [4].
  - `Cross-Origin-Resource-Policy: same-origin` (harici sitelerin yerel `http://127.0.0.1:8765/.cache/thumbnails/...` fotoğraf önizlemelerini `<img>` ile yüklemesini veya Spectre benzeri yan-kanallarla okumasını engeller) [4].
  - `Referrer-Policy: no-referrer` ve `Vary: Sec-Fetch-Site, Origin` (API yanıtları için) [2][4].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/preview_report.py` (satır 330–383): `_send_json` yalnızca `Content-Type`, `Content-Length` ve `Cache-Control: no-store` gönderir; `do_GET` HTML ve statik dosya (thumbnail) yanıtlarında `X-Content-Type-Options`, `X-Frame-Options`, `Content-Security-Policy`, `Cross-Origin-Resource-Policy` ve `Referrer-Policy` başlıkları eksiktir.
- `src/job_runner.py` (`JobRecord`, `BackgroundJobManager`): Arka plan iş kayıtları yalnızca bellekte (`deque`) tutulur; sunucu kapandığında hangi işin ne zaman başlatıldığı ve çıkış kodu kaybolur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-014` (`P0` — Merkezi Güvenlik Başlıkları Yardımcı Metodu):** `src/preview_report.py` içindeki `PreviewRequestHandler` sınıfına tüm yanıtlara ortak güvenlik başlıklarını (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Resource-Policy: same-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`) ve HTML yanıtına nonce/hash tabanlı `Content-Security-Policy` ekleyen `_send_security_headers()` metodu ekle. (Loopback `127.0.0.1` dışına asla bağlanılmaz.)
- **`GO-015` (`P2` — Kalıcı `ui_audit_log` Denetim İzi):** `src/job_runner.py` üzerinden başlatılan her işin (`job_id`, `action`, `sanitized_args`, `started_at`, `finished_at`, `exit_code`) ve her `/api/save-plan` kaydının yerel SQLite `ui_audit_log` tablosuna (PII ve token içermeden) yazılmasını sağla; `doctor` komutuyla son denetim kayıtları incelenebilsin.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Güvenlik ve Gizlilik:** `GO-011` (`Host` allowlist), `GO-012` (4 katmanlı CSRF kalkanı) ve `GO-014` (OWASP güvenlik başlıkları) toplam ~60–80 satır saf Python standart kütüphane koduyla (`secrets`, `hmac`) sıfır yeni dış bağımlılık ekleyerek yerel Web Kontrol Paneli'ni DNS Rebinding, cross-site thumbnail sızıntısı ve Simple Request CSRF saldırılarına karşı tam zırhlı hâle getirir.
2. **Test Edilebilirlik:** Tüm güvenlik kuralları `tests/` altında `create_preview_http_server(port=0)` ile tamamen çevrimdışı (`pytest`, `NO_PROXY=127.0.0.1,localhost`) doğrulanabilir.
3. **Sıfır Performans Maliyeti:** Başlık doğrulamaları ve `hmac.compare_digest` istek başına **<0,1 ms** sürer; kullanıcı arayüzü hızını etkilemez.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-158` | WICG (Web Incubator Community Group) — *Private Network Access Specification* (§1.1, §5.3 DNS Rebinding, §5.4 Scope of Mitigation) | Resmî Web Standardı Taslağı (WICG) | Yüksek | [WICG PNA Spec](https://wicg.github.io/private-network-access/) |
| [2] | `K-159` | OWASP Foundation — *Cross-Site Request Forgery Prevention Cheat Sheet* (Fetch Metadata, Simple Requests, Synchronizer Token) | Resmî Güvenlik Standardı Rehberi (OWASP) | Yüksek | [OWASP CSRF Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) |
| [3] | `K-159` | MDN Web Docs / W3C — *`Sec-Fetch-Site` Fetch Metadata Request Header* | Resmî Standart Dokümantasyonu (W3C / MDN) | Yüksek | [MDN Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site) |
| [4] | `K-160` | OWASP Foundation — *HTTP Security Response Headers Cheat Sheet* (CSP, `X-Frame-Options`, `X-Content-Type-Options`, CORP) | Resmî Güvenlik Standardı Rehberi (OWASP) | Yüksek | [OWASP HTTP Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html) |
