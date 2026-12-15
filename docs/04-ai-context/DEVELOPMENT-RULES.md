# DEVELOPMENT-RULES.md — Değişmez Mühendislik Kuralları ve Anti-Pattern Tablosu

## TL;DR (AI Hızlı Özet)
Bu belge, projede kod veya şablon yazan tüm geliştiricilerin ve AI ajanlarının uyması gereken mimari, güvenlik, SQLite, i18n (`tr`/`en`), UI/UX ve kalite kurallarını tanımlar.
Her kural doğrudan canlı kod tabanındaki gerçek savunma mekanizmalarına (`src/safety.py`, `src/atomic_io.py`, `src/db_schema.py`, `src/preview_report.py`) bağlanır.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](../../AGENTS.md) · [02_FULLSTACK_DEV_AGENT.md](../00-agents/02_FULLSTACK_DEV_AGENT.md) · [src/safety.py](../../src/safety.py) · [pyproject.toml](../../pyproject.toml)

---

## 1. Altın Mühendislik Kuralları

### A. Güvenlik ve Gizlilik
1. **RPC Allowlist Dokunulmazlığı:** Tüm Google Photos RPC çağrıları `src/safety.py` kapısından geçer. `FORBIDDEN_RPC_IDS` listesindeki hiçbir ID kod içinde çağrılmaz.
2. **Tarih Yasağı Zorunluluğu:** Yeni albüm başlığı üreten veya yeniden adlandıran her yol (LLM, kullanıcı düzenlemesi, Smart Album DSL, rebalance) `validate_thematic_album_title` doğrulamasından geçer.
3. **Prompt Injection Spotlighting:** Dosya adı, açıklama, konum veya OCR metni gibi kullanıcı/dış kaynak verileri LLM promptlarına doğrudan enjekte edilmez; `spotlight_untrusted_block` ve kapalı-liste (`closed-set`) doğrulaması kullanılır.
4. **Loopback & CSRF:** Yerel Web Kontrol Paneli yalnızca `127.0.0.1` üzerinde başlar; tüm `POST` mutasyon uçları `Host`, `Sec-Fetch-Site`, `Origin`, `Content-Type` ve `X-CSRF-Token` doğrular; `execute` için ek 120s tek kullanımlık nonce gerekir.
5. **PII Redaksiyonu:** Loglara API anahtarı, cookie/token, e-posta, TCKN, kart numarası veya gerçek kişi adı yazılmaz (`src/logging_utils.py`, `src/privacy_shield.py`).

### B. Veri Bütünlüğü ve SQLite
6. **Sürüm Kapılı Göçler:** Şema değişiklikleri `src/db_schema.py` içinde `CURRENT_SCHEMA_VERSION` artırılarak idempotent yazılır; her bağlantıda tam tablo taraması yapılmaz.
7. **Parametreli SQL:** Tüm SQLite sorguları `?` yer tutucuları kullanır; dinamik sorgu üreteçleri (`src/smart_albums.py`) yalnızca sıkı sütun/operatör allowlist'i ile çalışır.
8. **Atomik Yazma ve Kilit:** `plan.json`, `config.yaml` ve kritik çıktılar `src/atomic_io.py` (`atomic_write_text`) ile yazılır; eşzamanlı pipeline yazmaları `data/.pipeline.lock` ile korunur.
9. **`sqlite3.Row` Güvenli Erişimi:** `"col" in row` ifadesi `sqlite3.Row` üzerinde sütun adı değil **değer** arar! Her zaman `dict(row).get("col")` veya `row["col"]` kullanın.

### C. Kod Kalitesi, Çok Dillilik ve UI
10. **Python 3.11+ & Tip Güvenliği:** Her Python modülü `from __future__ import annotations` ile başlar; config ve LLM çıktıları Pydantic v2 modelleriyle doğrulanır.
11. **UTF-8 & Windows Uyumluluğu:** Tüm dosya okuma/yazma ve subprocess çağrıları açıkça `encoding="utf-8"` belirtir (`cp1254` `UnicodeEncodeError` önlemi).
12. **Çift Dil (`tr`/`en`) Tutarlılığı:** Yeni yardımcı albüm, prompt veya Web UI etiketi eklendiğinde hem Türkçe hem İngilizce karşılığı tanımlanır.
13. **Sıfır Harici CDN (Offline-First UI):** `src/templates/preview.{html,css,js}` dosyaları tek-dosyalık çevrimdışı HTML üretimini desteklemelidir; harici font/CSS/JS CDN eklenmez.
14. **Çevrimdışı Test & Ruff Kapısı:** `ruff check src tests main.py` (0 hata) ve `pytest -v` (0 canlı ağ çağrısı, %100 yeşil) geçmeden iş bitmiş sayılmaz.

---

## 2. Anti-Pattern Tablosu (Yasak vs. Doğru Yaklaşım)

| Anti-Pattern (ASLA YAPMA) | Neden Tehlikeli / Hatalı? | Doğru Yaklaşım |
| :--- | :--- | :--- |
| `if "file_name" in sqlite_row:` | `sqlite3.Row` üzerinde `in` operatörü sütun adlarını değil sütun değerlerini tarar (sessiz bug). | `dict(sqlite_row).get("file_name")` |
| `subprocess.Popen(cmd, shell=True)` | Komut enjeksiyonu açığı; Windows/Linux kaçış tutarsızlığı. | `src/job_runner.py` allowlist argüman listesi (`shell=False`) |
| `f"WHERE {col} = '{user_val}'"` | SQL enjeksiyonu riski. | Parametreli sorgu (`WHERE col = ?`, `[user_val]`) + sütun allowlist |
| `Path("data/plan.json").write_text(...)` | Kesinti anında yarı yazılmış/bozuk JSON riski; Windows dosya kilidi hatası. | `atomic_write_text(path, content)` (`flush` + `fsync` + `os.replace` retry) |
| `element.innerHTML = photo.file_name` | Kötü niyetli dosya adından XSS tetiklenebilir. | `textContent` veya kaçışlı DOM API + `_safe_json_for_script` |
| `<link href="https://fonts.googleapis.com/...">` | Çevrimdışı `plan_preview.html` görünümünü bozar ve dış ağ sızıntısı oluşturur. | Sistem font yığını (`-apple-system, BlinkMacSystemFont, "Segoe UI", "Inter", Roboto, sans-serif`) |
| Test içinde gerçek `GEMINI_API_KEY` veya ağ çağrısı | CI ortamında başarısız olur, kota harcar, deterministik değildir. | `SimpleNamespace` / sahte `genai_client` ve `tmp_path` SQLite fixture |
| `"Mart 2026 Anıları"` albüm önerisine izin vermek | Projenin temel tematik albüm ilkesini ve `safety.py` testlerini kırar. | `validate_thematic_album_title` ile reddet veya `strip_date_tokens` uygula |
| `open(path, "w")` (encoding belirtmeden) | Türkçe Windows sistemlerde (`cp1254`) emoji veya özel karakterde çöker. | `open(path, "w", encoding="utf-8")` |
