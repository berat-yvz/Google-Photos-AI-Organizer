# Google Photos AI Organizer

Google Fotoğraflar kütüphanesini **tarih/zaman odaklı değil, tamamen tematik ve kapsamlı çatı albümler** halinde düzenlemek için geliştirilen modüler Python otomasyon sistemi.

## Mimari Özeti

* **Oturum ve İletişim Katmanı:** Gerçek Chrome profiliyle `patchright` kalıcı oturumu ve doğrudan sayfa içi (`fetch`) `batchexecute` RPC istemcisi (`src/gphotos_rpc.py`).
* **Yerel Durum Yönetimi:** Kaldığı yerden devam edebilir (resumable) SQLite WAL veritabanı (`src/database.py`).
* **4 Fazlı Boru Hattı:**
  1. `auth_and_scraper.py` (Faz 1): Mevcut albüm ve kütüphane indeksleme, `=w384-h384-c` thumbnail önbellekleme, 64-bit `dHash` seri çekim (burst) gruplama.
  2. `vision_analyzer.py` (Faz 2 - Planlandı): 3×3 (`A1..C3`) contact-sheet + Gemini Vision toplu görsel analizi.
  3. `cluster_planner.py` (Faz 3 - Planlandı): `gemini-embedding-001` vektör kümeleme, mevcut albüm önceliklendirme ve Dry-Run `plan.json` üretimi.
  4. `executor.py` (Faz 4 - Planlandı): Onaylanmış planı toplu RPC (`OXvT9d`, `E1Cajb`) ve bisection hata izolasyonu ile uygulama.

## Güvenlik Kuralları

* **Yıkıcı İşlem Yasağı:** Çöp kutusuna taşıma (`XwAOJf`), arşivleme (`w7TP3c`), albümden çıkarma (`ycV3Nd`, `LjmOue`) ve medya silme RPC'leri kod seviyesinde kalıcı olarak engellenmiştir (`src/safety.py`).
* **Tarih-Bazlı Albüm Yasağı:** Ay, yıl veya dönemsel tarih içeren albüm başlıkları doğrulayıcı tarafından otomatik reddedilir.
* **Paylaşılan Albüm Koruması:** v1'de paylaşılan albümlere yazma varsayılan olarak kapalıdır (`allow_shared_album_writes: false`).

## Kurulum

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```

`.env` dosyasına `GEMINI_API_KEY` değerini ekleyin.

## CLI Komutları

```powershell
.\gphotos.cmd init-login
.\gphotos.cmd scan --limit 200
.\gphotos.cmd status
.\gphotos.cmd analyze
.\gphotos.cmd plan
.\gphotos.cmd execute --plan data/plan.json --execute
```
