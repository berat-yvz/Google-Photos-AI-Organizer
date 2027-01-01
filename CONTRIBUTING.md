# CONTRIBUTING.md — Katkı ve Geliştirme Kılavuzu

## TL;DR (AI Hızlı Özet)
Katkılar MIT lisansı altında kabul edilir; her PR öncesi `ruff check src tests main.py` ve `pytest -v` (263 çevrimdışı test) sıfır hatayla geçmelidir.
Yıkıcı Google Photos RPC'si eklenmesi, tarih bazlı albüm üretimi, gizlilik varsayılanlarının zayıflatılması veya canlı API/hesap gerektiren test yazılması kesinlikle kabul edilmez.
Yeni özellik veya mimari karar eklerken ilgili `docs/` dosyalarını, [STATUS.md](STATUS.md) ve [CHANGELOG.md](CHANGELOG.md) kayıtlarını güncelleyin.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](AGENTS.md) · [SECURITY.md](SECURITY.md) · [docs/04-ai-context/DEVELOPMENT-RULES.md](docs/04-ai-context/DEVELOPMENT-RULES.md) · [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md)

---

## 1. Geliştirme Ortamı Kurulumu

```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```

```bash
# macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

> **Not:** Geliştirme ve testlerin tamamı çevrimdışı çalışır; `pytest` çalıştırmak için geçerli bir `GEMINI_API_KEY` veya Google Chrome oturumu gerekmez.

---

## 2. Zorunlu Kod Kalitesi ve Güvenlik Kapıları

1. **Ruff Linter (`pyproject.toml` kuralları: `E, F, W, I, UP, B, SIM`):**
   ```powershell
   .\.venv\Scripts\ruff.exe check src tests main.py
   ```
2. **Çevrimdışı Test Paketi (`pytest` + `pytest-asyncio`):**
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
3. **Değişmez Ürün Güvenlik Kuralları:**
   - [src/safety.py](src/safety.py) içindeki `FORBIDDEN_RPC_IDS` veya `READ_RPC_IDS` / `WRITE_RPC_IDS` politikasını zayıflatmayın.
   - `validate_thematic_album_title` tarih/dönem yasağını atlatan hiçbir yol eklemeyin.
   - Yeni Web UI API ucu ekliyorsanız `127.0.0.1` loopback, `Host` allowlist, CSRF (`X-CSRF-Token`, `Sec-Fetch-Site`, `Origin`) ve OWASP başlıklarını koruyun.
   - Yeni CLI iş aksiyonu ekliyorsanız [src/job_runner.py](src/job_runner.py) allowlist kurallarına uygun tanımlayın; asla `shell=True` kullanmayın.

---

## 3. Commit ve Pull Request Standartları

- **Conventional Commits** biçimi kullanılır:
  - `feat(planner): ...`, `fix(ui): ...`, `docs(architecture): ...`, `test(safety): ...`, `refactor(db): ...`, `chore(deps): ...`
- PR açarken [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md) kontrol listesini eksiksiz doldurun.
- Dokümantasyon güncelliyorsanız her aktif `.md` dosyasının üstünde `## TL;DR (AI Hızlı Özet)` ve `**Bağımlı/İlgili Dosyalar:**` bölümünün bulunduğundan emin olun.
- `.env`, `data/`, gerçek fotoğraf metaverisi, kişisel kimlik verisi veya yerel mutlak kullanıcı yollarını (`C:\Users\...`) asla commit etmeyin.

---

## 4. Hata Bildirimi ve Özellik İsteği

- Hata bildirimi için: [.github/ISSUE_TEMPLATE/bug_report.md](.github/ISSUE_TEMPLATE/bug_report.md)
- Yeni özellik önerisi için: [.github/ISSUE_TEMPLATE/feature_request.md](.github/ISSUE_TEMPLATE/feature_request.md)
- Güvenlik açığı bildirimi için public issue açmayın; [SECURITY.md](SECURITY.md) sürecini izleyin.
