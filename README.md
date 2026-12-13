# Google Photos AI Organizer

[![Offline CI Tests](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml/badge.svg)](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Dil / Language:** Türkçe | [English](README.en.md)

Google Fotoğraflar kütüphanenizi **"Ocak 2026"** gibi tarih klasörleri yerine **konu, mekân, seyahat, kişi ve etkinlik odaklı tematik albümlere** ayıran, kaldığı yerden devam edebilen (resumable), tamamen yerel bilgisayarınızda çalışan Python + Web Kontrol Paneli aracıdır.

Google Photos Library API'nin 31 Mart 2025 sonrası `photoslibrary.readonly` kısıtlamasına takılmaz; kendi Chrome oturumunuz ve ücretsiz Google AI Studio (Gemini / Gemma) API anahtarınızla (veya yerel Ollama / çevrimdışı `local_tfidf` embedding ile) çalışır.

> **Başlamadan Önce — Hızlı Özet**
> - **Gereksinimler:** Python 3.11+ (3.13 önerilir), masaüstü Google Chrome ve ücretsiz bir Gemini API anahtarı.
> - **Donanım:** GPU, PyTorch veya ağır yerel yapay zekâ modelleri gerekmez. Standart 4–8 GB RAM'li Windows, macOS ve Linux bilgisayarlarda çalışır.
> - **Arayüz:** Hem tam kapsamlı **CLI** hem de tarayıcıdan tüm pipeline adımlarını yönetip fotoğrafları görsel olarak düzenleyebileceğiniz yerel **Web Kontrol Paneli (`.\gphotos.cmd ui`)** içerir.
> - **Güvenlik:** Varsayılan olarak hiçbir şey değiştirmez (Dry-Run). Önce görsel arayüzde planı inceler ve düzenlersiniz; `--execute` öncesi otomatik SQLite yedeği alınır; fotoğraf silme, arşivleme veya albümden çıkarma **hiçbir zaman** yapılmaz.
> - **Dil:** Türkçe (`vision.language: "tr"`) ve İngilizce (`vision.language: "en"`) albüm isimlendirme ve arayüz desteği vardır.

---

## İçindekiler

- [Adım Adım Kurulum](#adım-adım-kurulum)
- [İlk Çalıştırma Rehberi (Adım Adım)](#i%CC%87lk-%C3%A7al%C4%B1%C5%9Ft%C4%B1rma-rehberi-ad%C4%B1m-ad%C4%B1m)
- [Web Kontrol Paneli ve İnteraktif Önizleme (`ui`)](#web-kontrol-paneli-ve-i%CC%87nteraktif-önizleme-ui)
- [Büyük Kütüphaneler ve Günlük Kota Yönetimi](#büyük-kütüphaneler-ve-günlük-kota-yönetimi)
- [Albüm Denetimi ve Birleştirme (`audit-albums`)](#albüm-denetimi-ve-birleştirme-audit-albums)
- [CLI Komut Referansı](#cli-komut-referans%C4%B1)
- [Sık Kullanılan Ayarlar (`config.yaml`)](#s%C4%B1k-kullan%C4%B1lan-ayarlar-configyaml)
- [Güvenlik Garantileri](#güvenlik-garantileri)
- [Sorun Giderme](#sorun-giderme)
- [Teknik Mimari ve Özellikler](#teknik-mimari-ve-özellikler)
- [Kaynakça ve Araştırma Bilgi Veritabanı (`kaynakca/`)](#kaynakça-ve-araştırma-bilgi-veritabanı-kaynakca)
- [Testler, Lisans ve Atıflar](#testler-lisans-ve-at%C4%B1flar)

---

## Adım Adım Kurulum

### 1. Projeyi İndirin

```bash
git clone https://github.com/berat-yvz/Google-Photos-AI-Organizer.git
cd Google-Photos-AI-Organizer
```

### 2. Sanal Ortam Oluşturun ve Paketleri Kurun

#### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```

#### Windows (Komut İstemi / CMD)

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
```

> **Windows İpucu:** Kurulumdan sonra sanal ortamı her seferinde aktive etmeniz gerekmez. Hem PowerShell'de hem CMD'de tüm komutları doğrudan `.\gphotos.cmd ...` ile çalıştırabilirsiniz.

#### macOS / Linux (Bash / Zsh)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

> **macOS / Linux İpucu:** Komutları sanal ortam aktifken (`source .venv/bin/activate`) `.\gphotos.cmd` yerine `python main.py ...` şeklinde çalıştırın.

### 3. Ücretsiz Gemini API Anahtarı Alın ve Kurulumu Tamamlayın

1. [Google AI Studio API Key](https://aistudio.google.com/apikey) sayfasına gidin ve **Create API key** butonuna tıklayın.
2. **Önemli:** Free Tier (ücretsiz katman) kotasını kullanabilmek için faturalandırma bağlı olmayan / bakiyesi bitmemiş bir proje seçin (aksi halde `402 RESOURCE_EXHAUSTED` hatası alabilirsiniz).
3. **Hızlı Kurulum Sihirbazı (Önerilen):** `.env` anahtarını, dili (`tr`/`en`), video politikasını ve embedding sağlayıcısını tek adımda ayarlamak için:
   ```cmd
   .\gphotos.cmd setup
   ```
4. **Alternatif (Manuel `.env` Düzenleme):** Anahtarı **`.env.example` dosyasına değil**, kendi oluşturduğunuz **`.env`** dosyasına kaydedin (`.env` dosyası `.gitignore` altındadır, paylaşılmaz):
   ```env
   GEMINI_API_KEY=BURAYA_KENDI_ANAHTARINIZI_YAZIN
   ```
   - **Terminal geçmişine düşürmeden eklemek için (Windows PowerShell):**
     ```powershell
     $sec = Read-Host 'GEMINI_API_KEY (gizli)' -AsSecureString
     $key = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
     Set-Content -Path '.\.env' -Value "GEMINI_API_KEY=$key"
     ```
   - **macOS / Linux:**
     ```bash
     read -rsp "GEMINI_API_KEY (gizli): " key && echo && printf "GEMINI_API_KEY=%s\n" "$key" > .env
     ```

### 4. (İsteğe Bağlı) Kurulumu Doğrulayın

```cmd
.\gphotos.cmd doctor
```

[config.yaml](config.yaml) içinde varsayılan çıktı dili Türkçe'dir (`vision.language: "tr"`). İngilizce albüm başlıkları ve İngilizce yardımcı albümler (`Screenshots`, `Documents and Receipts` vb.) için `vision.language: "en"` yapabilirsiniz.

---

## İlk Çalıştırma Rehberi (Adım Adım)

İki şekilde çalışabilirsiniz:
- **Görsel Kontrol Paneli ile (Önerilen):** `.\gphotos.cmd ui` komutunu çalıştırıp tarayıcıdaki **İşlemler** sekmesinden tüm adımları tek tıkla yönetebilirsiniz.
- **Terminal / CLI ile:** Aşağıdaki komutları sırayla (veya tek seferde güvenli dry-run için `.\gphotos.cmd run --limit 200 --open`) çalıştırabilirsiniz.

İlk denemeyi **200 fotoğraflık küçük bir parti** ile yapmanız önerilir; böylece tüm akışı dakikalar içinde görüp doğrulayabilirsiniz.

*(macOS/Linux kullanıyorsanız `.\gphotos.cmd` yerine `python main.py` yazın. Windows CMD kullanıyorsanız komutları `#` yorum satırı olmadan kopyalayın.)*

### Adım 1 — Google Fotoğraflar Oturumu Açın (Tek Seferlik)

Görünür bir Chrome penceresi açılır. Google hesabınıza giriş yapıp Google Fotoğraflar'ın yüklenmesini bekleyin; oturum bilgileri yerel `data/.browser_profile` klasöründe saklanır.

```cmd
.\gphotos.cmd init-login
```

> Google giriş ekranında *"Bu tarayıcı veya uygulama güvenli olmayabilir"* uyarısı görürseniz `.\gphotos.cmd init-login --cdp` komutunu kullanın.

### Adım 2 — (Önerilen) Mevcut Albümlerinizi Senkronize Edin ve Denetleyin

Bu iki komut, kütüphanenizdeki mevcut albümleri tarar ve tarihli/eski etkinlik albümlerini otomatik **dondurulmuş (salt-okunur)** olarak işaretler. Ayrıca aynı konuya ait bölünmüş albümler varsa birleştirme önerisi sunar.

```cmd
.\gphotos.cmd sync-albums
.\gphotos.cmd audit-albums
```

### Adım 3 — İlk 200 Fotoğrafı Tarayın

Kütüphanenizi 200'erli partiler halinde tarar, thumbnail'leri yerelde önbelleğe alır, seri çekim (burst) gruplarını tespit eder ve çevrimdışı konum zekâsını çalıştırır. `--resume` bayrağı sayesinde sonraki çalıştırmalarda kaldığı sayfadan devam eder.

```cmd
.\gphotos.cmd scan --limit 200 --resume
```

### Adım 4 — (İsteğe Bağlı) API Maliyetini Tahmin Edin ve Fotoğrafları Analiz Edin

Analiz öncesi kaç API isteği gideceğini görmek için `estimate` kullanabilirsiniz; ardından `analyze` yerel ön filtreleri (ekran görüntüsü, fiş, bulanık kare) API kotası harcamadan ayırır ve kalan kareleri 3×3 contact-sheet halinde Vision modeliyle etiketler:

```cmd
.\gphotos.cmd estimate
.\gphotos.cmd analyze
```

### Adım 5 — Düzenleme Planı Oluşturun (Dry-Run)

Analiz edilen fotoğrafları mevcut aktif albümlerinizle eşleştirir ve yeni albüm önerilerini kümeler. Bu adım Google Fotoğraflar'da henüz hiçbir değişiklik yapmaz.

```cmd
.\gphotos.cmd plan --cluster-algo hdbscan
```

*(Varsayılan `agglomerative` algoritması veya parametresiz `finch` için `--cluster-algo` değerini değiştirebilir ya da parametresiz `.\gphotos.cmd plan` çalıştırabilirsiniz.)*

### Adım 6 — Web Kontrol Panelinde Planı İnceleyin ve Düzenleyin

Yerel kontrol panelini başlatın (`http://127.0.0.1:8765`):

```cmd
.\gphotos.cmd ui
```

Buradan fotoğrafları albüm bazında inceleyebilir, istemediklerinizin işaretini kaldırabilir, `Shift+Tık` ile toplu taşıma yapabilir, `unassigned_review` karelerini atayabilir, yeni albüm adlarını düzenleyip **"Planı Doğrudan Kaydet"** ile `data/plan.json` ve SQLite `user_feedback` hafızasına anında kaydedebilirsiniz.

*(Sunucu başlatmadan tek dosyalık çevrimdışı HTML üretmek isterseniz `.\gphotos.cmd preview --open` kullanabilirsiniz.)*

### Adım 7 — Özeti Kontrol Edin ve Google Fotoğraflar'a Uygulayın

Önce `--execute` olmadan çalıştırıp kaç yeni albüm açılacağını ve kaç fotoğraf ekleneceğini son kez görün:

```cmd
.\gphotos.cmd execute
```

Her şey doğru görünüyorsa `--execute` bayrağıyla (otomatik SQLite yedeği alarak) Google Fotoğraflar hesabınıza uygulayın (yalnızca belirli albümleri uygulamak için `--only-album "Albüm Adı"` ekleyebilirsiniz):

```cmd
.\gphotos.cmd execute --execute
```

### Adım 8 — İstediğiniz Zaman İlerlemeyi ve API Kullanımını Kontrol Edin

Kaç fotoğrafın tarandığını, analiz edildiğini, organize edildiğini, son 24 saatlik API kullanımını ve tarama imlecinin durumunu özetler:

```cmd
.\gphotos.cmd status
```

---

## Web Kontrol Paneli ve İnteraktif Önizleme (`ui`)

`.\gphotos.cmd ui` (veya `.\gphotos.cmd preview --serve --open`) komutu, yalnızca `127.0.0.1` loopback arayüzünde çalışan fotoğraf-öncelikli bir yerel web kontrol paneli başlatır:

- **Plan Sekmesi (Fotoğraf Odaklı İnceleme):**
  - Albüm gezgini kenar çubuğu, sabit (sticky) albüm başlıkları, arketip/sıralama/yoğunluk filtreleri ve sayfalama.
  - Klavye destekli tam ekran lightbox, `Shift+Tık` aralık seçimiyle toplu albüm taşıma, tek tıkla geri alma (Undo) ve açık/koyu tema geçişi.
  - **"Planı Doğrudan Kaydet"** işlemi `data/plan.json` dosyasını günceller ve yaptığınız düzeltmeleri sonraki `plan` turlarını iyileştirmek üzere SQLite `user_feedback` tablosuna kaydeder.
- **İşlemler (Operations) Sekmesi (Pipeline Kontrol Merkezi):**
  - Kütüphane durumuna göre **önerilen sonraki adım** göstergesi ve kılavuzlu ilerleme metrikleri.
  - `scan`, `analyze`, `plan` (kümeleme algoritması + embedding sağlayıcı seçici ve `--only-cached-embeddings` seçeneğiyle) ve onay kutusu korumalı `execute --execute` komutlarını canlı ilerleme ve UTF-8 log akışıyla doğrudan tarayıcıdan çalıştırma.
  - Dengeli **4×2 yardımcı araçlar ızgarası:** `init-login`, `sync-albums`, `audit-albums`, `geo-enrich`, `estimate`, `doctor`, `backfill-metadata`, `cleanup`.
  - Arka plan iş koşucu ([src/job_runner.py](src/job_runner.py)), yalnızca sıkı allowlist içindeki CLI aksiyonlarına izin verir; keyfi kabuk komutu çalıştırmaz.

---

## Büyük Kütüphaneler ve Günlük Kota Yönetimi

Binlerce fotoğrafı ücretsiz Google AI Studio kotasıyla organize ederken **parti parti (`scan` → `analyze` → `plan` → `execute --execute`)** veya güvenli dry-run orkestratörüyle (`.\gphotos.cmd run --limit 200 --open`) ilerlemek en sağlıklı yöntemdir:

1. Her turda sıradaki fotoğrafları tarayın ve analiz edin:
   ```cmd
   .\gphotos.cmd scan --limit 200 --resume
   .\gphotos.cmd analyze
   ```
2. **Günlük Embedding Kotası (`RPD`) Dolarsa Ne Yapmalı?**
   - `plan` komutu varsayılan olarak `gemini-embedding-001` kullanır ve Free Tier günlük kotası dolduğunda durabilir.
   - O ana kadar hesaplanan tüm vektörler SQLite veritabanına (`data/organizer.db`) **otomatik kaydedilir** — hiçbir işlem boşa gitmez.
   - Ertesi günü beklemeden, o ana kadar vektörü hazır olan ve gürültü olarak işaretlenen fotoğrafları hemen planlayıp uygulamak için `--only-cached-embeddings` kullanabilirsiniz:
     ```cmd
     .\gphotos.cmd plan --cluster-algo hdbscan --only-cached-embeddings
     .\gphotos.cmd ui
     .\gphotos.cmd execute --execute
     ```
   - Sıfır API kotasıyla tamamen yerel embedding için `--embedding-provider ollama` (`bge-m3`) veya `--embedding-provider local_tfidf` seçeneklerini de kullanabilirsiniz.
   - Kota yenilendiğinde `.\gphotos.cmd plan --cluster-algo hdbscan` komutunu tekrar çalıştırdığınızda yalnızca kalan fotoğraflar için embedding hesaplanır.

### Free Tier Kota ve Model Yönlendirmesi

| Görev | Birincil Model | Otomatik Yedek / Not |
| :--- | :--- | :--- |
| **3×3 Contact-Sheet & Tekil Görsel Analizi** | `gemini-3.5-flash-lite` | Günlük 429 kotası dolduğunda otomatik `vision.fallback_model` (`gemma-4-31b-it` multimodal) devralır; `response_schema` desteklemeyen modellerde şemayı prompt içine ekler. |
| **Sınırda Eşleşme Doğrulaması & Küme İsimlendirme** | `gemma-4-31b-it` (`vision.text_model`) | Free Tier'da **14.400 RPD** sunar; `gemini-3.5-flash-lite` kotasını harcamaz. Hata durumunda `vision.model` yedeğine geçer. |
| **Semantik Vektör (Embedding)** | `gemini-embedding-001` | SQLite `embedding_blob` ve `centroid_blob` içinde önbelleklenir; tekrar `plan` çalıştırmada önbellekteki öğeler için API çağrısı yapılmaz. Yerel `ollama` (`bge-m3`) ve çevrimdışı `local_tfidf` desteklenir. |

---

## Albüm Denetimi ve Birleştirme (`audit-albums`)

Birçok Google Fotoğraflar kütüphanesinde aynı konu için zamanla birden fazla albüm birikmiş olur (ör. `"Viyana Seçmeler"` ve `"viyana vlog"`, ya da `"Bosna Hersek Gezisi"` ve `"Bosnia🇧🇦"`).

`audit-albums` komutu API anahtarı veya tarayıcı açmadan yerel SQLite veritabanınızı okur; dondurulmuş albümleri nedenleriyle listeler, başlık ve ABTT vektör örtüşmesine göre benzer albüm gruplarını bulur ve [config.yaml](config.yaml) dosyanıza ekleyebileceğiniz hazır bir YAML bloğu önerir (`--apply` ile `.bak` yedeği alarak doğrudan uygulayabilir):

```yaml
albums:
  blocklist_existing_albums:
    - "viyana vlog"
  canonical_album_map:
    "viyana vlog": "Viyana Seçmeler"
```

* `blocklist_existing_albums`: Eski/ikincil albüme doğrudan yeni fotoğraf eklenmesini durdurur.
* `canonical_album_map`: Vision veya kümeleme aşamasında ikincil başlığa eşleşen tüm kareleri otomatik olarak ana albüme (`"Viyana Seçmeler"`) yönlendirir.

---

## CLI Komut Referansı

| Komut | Açıklama | Önemli Seçenekler |
| :--- | :--- | :--- |
| `ui` | Tarama, analiz, planlama, görsel inceleme ve uygulama işlemlerini tek ekrandan yöneten yerel web kontrol panelini başlatır. | `--port` (vars. 8765), `--no-open`, `--config` |
| `setup` | İlk kurulum sihirbazı: `.env` API anahtarı, dil, video politikası ve embedding sağlayıcısını ayarlar. | `--api-key`, `--language`, `--embedding-provider`, `--skip-videos`, `--non-interactive` |
| `init-login` | Görünür Chrome penceresinde Google Fotoğraflar oturumunu açar ve `WIZ_global_data` tokenlarını doğrular. | `--cdp`, `--cdp-url`, `--config` |
| `sync-albums` | Kütüphaneyi taramadan yalnızca mevcut albümleri delta kontrollü senkronize eder, başlık değişimlerini ve tematik uygunluğu günceller. | `--force-full`, `--config` |
| `audit-albums` | Yerel DB'deki albümleri çevrimdışı denetler; dondurulmuş albümleri, gürültü hedeflerini ve örtüşen albüm gruplarını raporlar (`--apply` ile yedekleyip yazar). | `--apply`, `--config` |
| `scan` | Faz 1: Albümleri delta senkronize eder, kütüphaneyi tarar, `EzkLib` sunucu gürültü ipuçlarını çeker, videoları varsayılan olarak atlar (`skip_videos: true`), `=w512-h512-no` thumbnail + konum tamamlama + kayan pencereli dHash burst + çevrimdışı konum zekâsı çalıştırır. | `--limit / -n` (vars. 200), `--resume`, `--reset-cursor`, `--skip-in-albums / --no-skip-in-albums`, `--skip-videos / --no-skip-videos`, `--skip-album-sync`, `--force-full-album-sync` |
| `geo-enrich` | Faz 1b: Çevrimdışı GeoNames + `cKDTree` ile ev/gezi (`home_base`, `day_trip`, `domestic_trip`, `international_trip`) sınıflandırması ve eksik GPS'li gezi karelerine şehir parantezleme uygular. | `--no-download`, `--config` |
| `sync-people` | Faz 1c: Google Fotoğraflar Kişiler/Evcil Hayvanlar küme ilişkilerini salt-okunur indeksler (anonim `PERSON_XX` / `PET_XX`). | `--max-clusters`, `--max-pages`, `--config` |
| `analyze` | Faz 2: Yerel ön filtreler + albüm profilleme + kronolojik contact-sheet ve tekil doğrulamayla görselleri analiz eder. | `--limit / -n`, `--batch-size` (vars. 9), `--mode` (`contact_sheet` / `multi_image`), `--skip-in-albums / --no-skip-in-albums`, `--skip-videos / --no-skip-videos`, `--enrich-albums / --no-enrich-albums` |
| `plan` | Faz 3: ABTT+CSLS, Gemma 4 doğrulama, PhotoTOC olay segmentasyonu, `Agglomerative`/`HDBSCAN`/`FINCH`, medoid+çeşitlilik isimlendirmesi, 4 albüm arketipi, cohesion guard, geri bildirim hafızası ve oturum düzeltmesiyle `plan.json` + `plan_preview.html` üretir (Dry-Run). | `--min-album-size`, `--merge-min-similarity`, `--cluster-algo` (`agglomerative` / `hdbscan` / `finch`), `--embedding-provider` (`gemini` / `ollama` / `local_tfidf`), `--abtt / --no-abtt`, `--judge / --no-judge`, `--session-smoothing / --no-session-smoothing`, `--skip-in-albums / --no-skip-in-albums`, `--skip-videos / --no-skip-videos`, `--only-cached-embeddings`, `--output / -o` |
| `preview` | Mevcut `plan.json` dosyasından interaktif HTML önizlemeyi (`plan_preview.html`) üretir veya `--serve` ile düzenlemeleri doğrudan diske ve DB'ye kaydeden yerel sunucuyu başlatır. | `--plan`, `--output / -o`, `--open`, `--serve`, `--port` (vars. 8765), `--config` |
| `execute` | Faz 4: `plan.json` işlemlerini önizler; `--execute` verildiğinde otomatik SQLite yedeği alıp Google Fotoğraflar'a uygular (`--only-album` ile seçili albümler uygulanabilir). | `--plan`, `--execute`, `--limit-actions`, `--only-album`, `--config` |
| `run` | Uçtan uca güvenli dry-run orkestratörü: sırasıyla `scan -> analyze -> plan -> preview` çalıştırır (`execute` çağırmaz). | `--limit / -n`, `--resume / --no-resume`, `--cluster-algo`, `--embedding-provider`, `--auto-cached-fallback`, `--open`, `--config` |
| `estimate` | API çağrısı yapmadan bekleyen Vision, Embedding ve Taxonomy istek sayısını tahmin eder. | `--skip-in-albums`, `--skip-videos`, `--embedding-provider`, `--config` |
| `compare-plans` | İki farklı `plan.json` dosyasını kapsam, inceleme adedi ve benzerlik açısından yan yana kıyaslar. | `PLAN_A`, `PLAN_B` |
| `backfill-metadata` | Eski DB kayıtlarında dosya adından `taken_at_ms` ve `source_hint` alanlarını çevrimdışı kurtarır. | `--config` |
| `backfill-taxonomy` | Eski `vision_analyses` kayıtlarının `primary_domain`, `social_context` ve `activity_label` alanlarını metin modeliyle doldurur (0 Vision kotası). | `--limit / -n`, `--batch-size`, `--config` |
| `cleanup` | Geçici `contact_sheets/` görsellerini ve isteğe bağlı tamamlanmış/atlanmış thumbnail önbelleğini temizler (varsayılan: dry-run). | `--execute`, `--include-thumbs`, `--no-contact-sheets`, `--config` |
| `doctor` | Yapılandırma, `.env`, Chrome profili, SQLite `PRAGMA quick_check` bütünlüğü ve bekleyen kuyruk sağlığını denetler. | `--config` |
| `status` | Albüm indeksi, tarama imleci durumu, pipeline metrikleri, son plan geçmişi ve son 24 saatlik API kullanımını özetler. | `--config` |

---

## Sık Kullanılan Ayarlar (`config.yaml`)

Çoğu kullanıcı için [config.yaml](config.yaml) varsayılan ayarlarla hazır gelir. En sık değiştirilen ayarlar şunlardır:

| Ayar | Varsayılan | Ne İşe Yarar? |
| :--- | :--- | :--- |
| `vision.language` | `"tr"` | Üretilen albüm adları ve yardımcı albüm isimlerinin dili (`"tr"` veya `"en"`). |
| `vision.skip_videos` / `scan.skip_videos` | `true` | Videoları albümlemeden ve token tüketiminden hariç tutar (`--no-skip-videos` ile geçersiz kılınabilir). |
| `vision.embedding_provider` | `"gemini"` | Semantik vektör sağlayıcısı: `"gemini"`, yerel `"ollama"` (`bge-m3`) veya sıfır kotalı çevrimdışı `"local_tfidf"`. |
| `vision.noise_policy` | `"separate_albums"` | Ekran görüntüsü/fiş/bulanık karelerin ayrı yardımcı albümlere alınıp alınmayacağı (`"separate_albums"` veya `"skip"`). |
| `clustering.algorithm` | `"agglomerative"` | Yeni albüm kümeleme yöntemi (`"agglomerative"`, `"hdbscan"` veya `"finch"`). |
| `clustering.min_album_size` | `35` | Genel yeni albüm açmak için gereken minimum fotoğraf sayısı (gezi/etkinlik arketipleri için `12`, kişi/evcil hayvan için `15`). |
| `albums.blocklist_existing_albums` / `canonical_album_map` | `[]` / `{}` | `audit-albums` çıktısıyla örtüşen veya birleştirilecek albümleri yönetir. |
| `scan.enable_people_sync` | `false` | `true` yapılırsa veya `sync-people` çalıştırılırsa kişi/evcil hayvan kümelerini anonim `PERSON_XX` / `PET_XX` etiketleriyle planlamaya dahil eder. |

<details>
<summary>Tüm config.yaml parametrelerini görüntüle</summary>

* **`browser`**:
  - `profile_dir`, `channel: "chrome"`, `headless: false`, `cdp_url`, `rpc_timeout_ms: 60000`, `thumbnail_concurrency: 8`, `thumbnail_size_param: "w512-h512-no"`.
* **`scan`**:
  - `library_source: "library"` (`"library"` | `"archive"` | `"both"`), `page_size: 500`, `skip_in_albums: true`, `skip_videos: true`, `album_sample_count: 5`, `burst_hamming_threshold: 5`, `burst_max_gap_seconds: 180`.
  - `enable_server_noise_index: true`, `server_noise_max_pages: 6`.
  - `enable_temporal_geo_propagation: true`, `geo_propagation_max_gap_minutes: 60`, `geo_propagation_max_distance_meters: 2000.0`.
  - `enable_geo_intelligence: true`, `auto_download_geonames: true`, `home_base_radius_km: 50.0`, `day_trip_max_km: 120.0`, `trip_geo_bracket_max_hours: 12.0`, `home_base_coords: null`.
  - `enable_people_sync: false`, `people_sync_max_clusters: 40`, `people_sync_max_pages: 5`.
* **`albums`**:
  - `allow_shared_album_writes: false`, `exclude_dated_existing_albums: true`, `exclude_catchall_existing_albums: true`, `allowlist_existing_albums: []`, `blocklist_existing_albums: []`.
  - `exclude_narrow_event_albums: true`, `narrow_event_max_span_days: 4.0`, `narrow_event_min_age_days: 30.0`, `narrow_event_min_items: 10`.
  - `canonical_album_map: {}`, `album_item_limit: 20000`, `write_batch_size: 250`.
* **`vision`**:
  - `language: "tr"` (`"tr"` | `"en"`), `skip_videos: true`.
  - `model: "gemini-3.5-flash-lite"`, `fallback_model: "gemma-4-31b-it"`, `text_model: "gemma-4-31b-it"`, `embedding_provider: "gemini"` (`"gemini"` | `"ollama"` | `"local_tfidf"`), `embedding_model: "gemini-embedding-001"`, `embedding_output_dim: null`, `ollama_base_url: "http://127.0.0.1:11434"`, `ollama_embedding_model: "bge-m3"`.
  - `mode: "contact_sheet"`, `grid_rows: 3`, `grid_cols: 3`, `contact_sheet_resolution: "HIGH"`, `single_image_resolution: "LOW"`, `low_confidence_threshold: 0.65`, `skip_in_albums: true`.
  - `enable_filename_prefilter: true`, `enable_screen_aspect_prefilter: true`, `screen_aspect_ui_flatness_threshold: 0.22`, `enable_blur_prefilter: true`, `blur_laplacian_threshold: 28.0`, `enable_blur_block_guard: true`, `blur_block_threshold: 60.0`.
  - `enrich_existing_albums: true`, `auto_clean_contact_sheets: true`, `max_retries: 5`, `request_delay_sec: 0.0`, `noise_policy: "separate_albums"` (`"separate_albums"` | `"skip"`).
* **`clustering`**:
  - `algorithm: "agglomerative"` (`"agglomerative"` | `"hdbscan"` | `"finch"`), `hdbscan_min_cluster_size: 5`, `hdbscan_min_samples: 3`.
  - `min_album_size: 35`, `enable_archetype_sizing: true`, `min_trip_album_size: 12`, `min_event_album_size: 12`, `min_people_album_size: 15`.
  - `enable_multiview_graph: true`, `multiview_moment_boost: 0.08`, `multiview_trip_boost: 0.12`, `multiview_people_boost: 0.10`, `enable_cannot_link_trips: true`.
  - `existing_album_min_similarity: 0.89`, `merge_min_similarity: 0.86`.
  - `enable_cohesion_guard: true`, `min_cluster_cohesion_abtt: 0.32`, `min_cluster_cohesion_raw: 0.78`, `min_member_centroid_sim_abtt: 0.18`, `min_member_centroid_sim_raw: 0.72`.
  - `enable_abtt_csls: true`, `abtt_top_components: 1`, `abtt_min_samples: 12`, `csls_k_albums: 5`, `csls_k_photos: 10`, `csls_auto_match_threshold: 0.16`, `csls_vision_confirm_threshold: 0.06`, `csls_borderline_threshold: 0.04`, `abtt_cluster_min_similarity: 0.25`.
  - `enable_borderline_judge: true`, `borderline_judge_batch_size: 25`.
  - `enable_session_smoothing: true`, `session_max_gap_minutes: 45`, `session_max_distance_meters: 500.0`, `session_min_size: 3`, `session_majority_ratio: 0.70`.
* **`privacy`**:
  - `send_person_names_to_llm: false`, `pet_cluster_names: []`.
* **`paths`**:
  - `db_path`, `thumbnails_dir`, `album_samples_dir`, `contact_sheets_dir`, `plan_path`, `plan_preview_path`, `logs_dir`.

</details>

---

## Güvenlik Garantileri

Tüm kritik korumalar [src/safety.py](src/safety.py) içinde kod seviyesinde zorunlu tutulur:

### 1. Sıkı RPC Allowlist

| Kategori | RPC ID | Durum |
| :--- | :--- | :--- |
| Okuma (İzinli) | `lcxiM`, `EzkLib`, `EWgK9e`, `Z5xsfc`, `snAcKc` | Her zaman izinli |
| Yazma (İzinli) | `OXvT9d` (Yeni albüm), `E1Cajb` (Albüme ekle) | Yalnızca `execute --execute` modunda |
| Paylaşılan Albüm Yazma | `laUYf` | Varsayılan olarak **kapalı** (`allow_shared_album_writes: false`) |
| Yıkıcı / Değiştirici | `XwAOJf` (Çöp), `ycV3Nd` / `LjmOue` (Albümden çıkar), `w7TP3c` (Arşiv), `StLnCe` / `Pp2Xxe` (Kilitli klasör), `EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd` | **Kalıcı olarak engelli (`SafetyViolationError`)** |

### 2. Tarih/Etkinlik Yasağı & Albüm Uygunluk Koruması

* `validate_thematic_album_title`: Türkçe ve İngilizce ay isimleri (`Ocak..Aralık`, `January..December`), yıllar (`1990–2039`), sayısal tarihler (`14.05.2024`, `2025-07`), çeyrek yıl (`Q2 2025`), dönemsel ifadeler (`Yaz 2024`, `Geçen Yıl`, `Bahar Anıları`) ve kutlama istisnaları dışındaki tekil gün/hafta başlıkları (`... Günü`, `... Haftası`, `... Hafta Sonu`, `Summer Day`, `Weekend Trip`) hem planlama hem uygulama aşamasında reddedilir.
* `is_existing_album_eligible` + Faz 4 `SafetyViolationError` kontrolü: Dondurulmuş (`is_thematic_eligible = 0`), dar zaman aralıklı eski etkinlik (`exclude_narrow_event_albums`) veya `blocklist_existing_albums` içindeki mevcut albümlere eski bir `plan.json` üzerinden dahi yazma girişimi uygulama aşamasında durdurulur.
* **Otomatik Yedekleme & Loopback Güvenliği:** `execute --execute` çalışmadan önce SQLite veritabanının zaman damgalı yedeğini alır; yerel web arayüzü yalnızca `127.0.0.1` üzerinde dinler ve arka plan komutları sıkı allowlist ile sınırlandırılır.

---

## Sorun Giderme

* **`Gemini embedding günlük API kotası (RPD) doldu` hatası:** O ana kadar hesaplanan embedding vektörleri SQLite veritabanına kaydedilmiştir. Kota yenilenmesini beklemeden, hazır vektörlü fotoğrafları ve gürültü öğelerini hemen planlamak için `.\gphotos.cmd plan --cluster-algo hdbscan --only-cached-embeddings` komutunu çalıştırın (veya yerel `ollama` / `local_tfidf` sağlayıcısına geçin).
* **`execute --execute` çalıştırdım ama `0` yeni öğe eklendi:** Bir önceki `plan` komutu günlük embedding kotasına takılıp yarıda kesildiyse yeni `plan.json` üretilmemiştir ve `execute` bir önceki tamamlanmış planı okumuştur (`Önceden Tamamlanmış (Atlandı)` olarak görünür). Önce `--only-cached-embeddings` ile yeni bir plan üretip sonra `execute --execute` çalıştırın.
* **Google giriş ekranında *"Bu tarayıcı veya uygulama güvenli olmayabilir"* uyarısı:** `.\gphotos.cmd init-login --cdp` ile otomasyon bayrağı olmadan doğrudan masaüstü Chrome üzerinden bağlanın.
* **Gemini `402 RESOURCE_EXHAUSTED (Your prepayment credits are depleted)`:** Kullandığınız API anahtarı bakiyesi tükenmiş ön ödemeli bir Google Cloud/AI Studio projesine bağlıdır. Free Tier kotasını kullanmak için Google AI Studio'da faturalandırma bağlı olmayan yeni bir projeden API anahtarı oluşturup `.env` dosyasına kaydedin.
* **Free Tier RPM/RPD sınırına takılma:** Görsel analiz birincil modelde günlük 429 kotasına ulaşırsa otomatik `vision.fallback_model` (`gemma-4-31b-it`) devralır; embedding ve doğrulama çağrıları ise HTTP 429 `retryDelay` süresini otomatik bekler. İsterseniz [config.yaml](config.yaml) içinde `vision.request_delay_sec` değerini (ör. `2.0` veya `4.0`) artırabilirsiniz.
* **`python main.py ...` çalıştırıldığında `ModuleNotFoundError: No module named 'typer'`:** Global Python yerine sanal ortamı aktive edin veya Windows'ta `.\gphotos.cmd` kısayolunu kullanın (`.\gphotos.cmd status`).
* **Windows CMD'de `'#' is not recognized as an internal or external command` uyarısı:** Windows Komut İstemi (CMD), `#` ile başlayan satırları yorum olarak algılamaz. Komutları `#` açıklamaları olmadan yapıştırın.
* **Plan önizlemede hedef albümü değiştirmek veya tüm adımları tek ekrandan yönetmek istiyorsunuz:** `.\gphotos.cmd ui` ile yerel web kontrol panelini açın. **İşlemler** sekmesinden pipeline ve bakım komutlarını doğrudan çalıştırabilir, **Plan** sekmesinde `Shift+Tık` ile toplu seçim yapıp **"Planı Doğrudan Kaydet"** butonuyla değişiklikleri doğrudan `data/plan.json` ve SQLite `user_feedback` hafızasına kaydedebilirsiniz.

---

## Teknik Mimari ve Özellikler

### Temel Özellikler

1. **Tarih Bazlı Albüm Oluşturmaz:** `"Ocak 2026"`, `"14 Mayıs"`, `"Yaz 2024"` gibi zamana dayalı yeni albümler üretilmez. Gruplama yalnızca içerik, mekân, etkinlik, proje, okul, seyahat, hobi ve sosyal çevre üzerinden yapılır.
2. **Aktif Tematik vs. Dondurulmuş Albüm Ayrımı (`is_thematic_eligible`):** Başlığında tarih, yıl, mevsim veya tekil gün/hafta ifadesi geçen ya da `Z5xsfc` zaman aralığı dar olan eski etkinlik albümleri (`exclude_narrow_event_albums: true`, varsayılan: ≤ 4 gün aralık, ≥ 30 gün önce, ≥ 10 öğe) otomatik **dondurulmuş (salt-okunur)** işaretlenir. `"Doğum Günü"`, `"Anneler Günü"`, `"Mezuniyet Günü"`, `"Birthday"`, `"Wedding Day"` gibi kutlama temaları muaftır. Yardımcı/gürültü ve torba albümler (`"Arşiv albümüm"`, `"Karışık"`, `"Misc"`) eşleştirme havuzundan izole tutulur.
3. **Yerel Ön Filtreleme (API Maliyetsiz):** Sunucu indeksi (`EzkLib`), çok dilli dosya adı filtresi, WhatsApp/Telegram/Signal ve `.png` karelerde ekran oranı + UI düzlük ölçümü (`compute_ui_flatness_ratio`) ve kırpılmamış `=w512-h512-no` thumbnail'ler üzerinde Laplacian bulanıklık tespitiyle 6 sınıflı yardımcı kategorizasyon (`screenshot`, `receipt_doc`, `slide_board`, `blurry`, `product_label`, `meme_graphic`) yapar.
4. **Çevrimdışı Konum Zekâsı, E7 Normalizasyonu & Kişi Bağlamı:** Google Fotoğraflar E7 mikro-derece koordinatlarını WGS84'e otomatik normalize eder; `scan` sırasında ±60 dk / 2.000 m komşu kare konum tamamlama, çevrimdışı `GeoNames` + `SciPy cKDTree` ile `home_base` / `day_trip` / `domestic_trip` / `international_trip` sınıflandırması, isteğe bağlı anonim `PERSON_XX` / `PET_XX` kişi bağlamı (`privacy.send_person_names_to_llm: false`) ve çekim zamanına göre sıralı 3×3 contact-sheet gruplama uygular.
5. **ABTT + CSLS + Çok Görünümlü Graf + Medoid İsimlendirme & Geri Bildirim Döngüsü:** Anizotropi giderme (`ABTT`), hub önleyici yerel ölçekleme (`CSLS`), PhotoTOC adaptif log-gap + 2 km sıçramalı olay/gezi segmentasyonu (`MOM_*`, `TRIP_*`), uzak şehirler arası `cannot-link`, `Agglomerative` / `HDBSCAN` / `FINCH`, medoid + çeşitlilik örneklemesiyle küme isimlendirme, 4 albüm arketipi (`travel_destination`, `event_celebration`, `people_pets`, `ongoing_theme`), `Cohesion Guard`, **45 dk / 500 m** oturum düzeltmesi (`apply_session_smoothing`) ve Web UI düzeltmelerinden beslenen `user_feedback` hafızası uygular.
6. **Fotoğraf-Öncelikli Yerel Web Kontrol Paneli:** `.\gphotos.cmd ui` ile tüm kararları görsel olarak inceleyebilir, toplu taşıyabilir ve pipeline komutlarını canlı loglarla yönetebilirsiniz.

### 4 Aşamalı Pipeline Mimarisi

Kırılgan DOM kaydırma ve tıklama otomasyonu yerine, açık Patchright Chrome oturumu içinden `fetch(..., { credentials: 'include' })` ile doğrudan Google Fotoğraflar'ın `batchexecute` RPC endpoint'ine istek atılır.

```text
[0. Oturum Açma: init-login]
  Patchright (Kalıcı Chrome Profili / CDP) ──► script[data-id="_gd"] -> SNlM0e & FdrFJe

[1. İndeksleme, Delta Senkron & Denetim: scan / sync-albums / audit-albums / geo-enrich / sync-people]
  (Salt-Okunur RPC: Z5xsfc, snAcKc, lcxiM, EWgK9e, EzkLib)
  ├── Artımlı (Delta) senkron: item_count, örnekler ve modified_ts_ms değişmeyenlerde snAcKc atlanır
  ├── Z5xsfc start_ts_ms/end_ts_ms ile dar aralıklı eski etkinlik albümleri otomatik dondurulur
  ├── Gürültü albümleri örnekleme havuzundan izole edilir; aktif tematik albümlerden 5'er örnek alınır
  ├── scan --resume imleciyle 500'lü sayfalarla tarar; EzkLib ile sunucu Screenshots/Receipts ipuçlarını alır
  └── =w512-h512-no thumbnail, kayan pencereli 64-bit dHash burst, E7->WGS84 konum ve GeoNames çözümlemesi kaydedilir

[2. Görsel Analiz: analyze]  (Yerel Ön Filtreler + Çoklu Model VLM)
  ├── Yerel ön filtre: EzkLib sunucu ipucu + çok dilli dosya adı + ekran oranı/UI düzlük + Laplacian bulanıklık
  ├── Yalnızca aktif tematik (is_thematic_eligible=1, gürültü dışı) albümleri R1..R3 şeritleriyle profiller
  ├── Temsilcileri kronolojik sırayla 3x3 (A1..C3) contact-sheet ile analiz eder (429 kotada fallback_model'e geçer)
  ├── Güven < 0.65 veya eksik hücreleri tekil (MEDIA_RESOLUTION_LOW) yeniden doğrular
  └── Analiz sonuçlarını seri çekim (burst) kopyalarına tekrar API çağrısı yapmadan aktarır

[3. Planlama & Web Kontrol Paneli: plan / ui / preview]
  ├── Hedef albüm centroid vektörlerini hesaplar (SQLite'ta cache'lenir); canonical_album_map ve user_feedback uygular
  ├── ABTT + CSLS ile mevcut albümlere eşleştirir; sınırda kalanları Gemma 4 LLM ile doğrular (14.400 RPD)
  ├── Kalanları çok görünümlü graf + Agglomerative / HDBSCAN / FINCH ile kümeler; Cohesion Guard ile dağınık kümeleri ayırır
  ├── Medoid + çeşitlilik örneklemesi ve Gemma 4 ile albüm başlıkları üretir; Tarih Yasağı + Oturum Düzeltmesi uygular
  └── data/plan.json + etkileşimli Web Kontrol Paneli / plan_preview.html dosyasını üretir

[4. Uygulama: execute --execute]  (Allowlist Yazma RPC: OXvT9d, E1Cajb)
  ├── --execute verilmeden tarayıcı açmaz ve değişiklik yapmaz; uygulama öncesi otomatik SQLite yedeği alır
  ├── Dondurulmuş (is_thematic_eligible=0) veya paylaşılan albümlere yazmayı engeller
  ├── Yeni albümleri OXvT9d ile oluşturur (20.000 öğe sınırında otomatik böler)
  └── 250'şerli partiler + apply_with_bisection hata izolasyonu + jitter ile ekleyip checkpoint yazar
```

<details>
<summary>Proje Yapısı ve SQLite WAL Veritabanı Şeması</summary>

### Proje Yapısı

```text
Google-Photos-AI-Organizer/
├── main.py                      # Typer + Rich CLI giriş noktası (20 komut)
├── gphotos.cmd                  # Windows için .venv kısayol çalıştırıcısı
├── config.yaml                  # Model, dil, ön filtre, ABTT/CSLS, HDBSCAN ve oturum ayarları
├── pyproject.toml               # Pytest + Ruff linter yapılandırması
├── LICENSE                      # MIT Lisansı
├── .github/workflows/ci.yml     # Python 3.11 & 3.13 çevrimdışı Ruff + Pytest CI
├── requirements.txt             # Bağımlılıklar (patchright, google-genai, scikit-learn, scipy, ruff vb.)
├── .env.example                 # GEMINI_API_KEY şablonu (gerçek anahtar .env içinde tutulur)
├── .gitignore                   # .venv/, data/, .env ve geçici dosyaları hariç tutar
├── kaynakca/                    # Araştırma ve kaynakça bilgi veritabanı
│   ├── README.md                # Kaynakça kullanım kılavuzu ve iş akışı
│   ├── KATALOG.md               # Tüm makale/doküman kaynaklarının merkezi indeksi
│   ├── ARASTIRMA_KONULARI.md    # Projeyle ilgili 252 araştırma konusunun sistematik haritası
│   ├── SABLON_KAYNAK.md         # Yeni kaynak ekleme şablonu
│   ├── makaleler/               # Akademik makale özetleri
│   ├── dokumanlar/              # API, model ve kütüphane dokümantasyon notları
│   ├── notlar/                  # Literatür taramaları ve mimari tasarım notları
│   └── benchmarklar/            # Deney günlükleri ve metrik karşılaştırmaları
├── src/
│   ├── __init__.py
│   ├── config.py                # Pydantic tabanlı config.yaml yükleyici ve doğrulayıcı
│   ├── db_schema.py             # SQLite WAL tablo tanımları (10 tablo) ve idempotent şema/E7 göçleri
│   ├── database.py              # SQLite WAL bağlantısı, geri bildirim hafızası, API günlüğü, konum tamamlama ve checkpoint
│   ├── models.py                # RPC, Structured Output (Vision, Judge, Naming) ve PlanDocument şemaları
│   ├── safety.py                # RPC allowlist, tarih/tekil etkinlik yasağı ve albüm uygunluk kontrolleri
│   ├── gphotos_rpc.py           # Sayfa içi batchexecute RPC istemcisi (EzkLib dahil) + bisection hata izolasyonu
│   ├── contact_sheet.py         # =w512-h512-no URL, dHash burst, Laplacian keskinlik, UI düzlük, A1..C3 & R1..R3
│   ├── metadata_utils.py        # Çok dilli başlık/tarih ve dosya adı yardımcıları
│   ├── geo_intelligence.py      # Çevrimdışı GeoNames + cKDTree ev üssü / gezi çözümleyici ve E7 normalizasyonu
│   ├── event_segmenter.py       # PhotoTOC olay/gezi segmentasyonu ve albüm arketip yardımcıları
│   ├── embeddings.py            # ABTT (randomized_svd), CSLS ve Gemini/Ollama/local_tfidf sağlayıcıları
│   ├── clustering.py            # Vektörize multi-view graf, FINCH, HDBSCAN (precomputed), cohesion guard ve smoothing
│   ├── auth_and_scraper.py      # Faz 1: Kalıcı Chrome/CDP oturumu, delta senkron, video eleme ve scan --resume
│   ├── vision_analyzer.py       # Faz 2: Yerel ön filtreler, albüm profilleme, VLM + fallback + backfill-taxonomy
│   ├── cluster_planner.py       # Faz 3: Dry-run albüm eşleştirme, kümeleme, medoid isimlendirme ve plan üretici
│   ├── job_runner.py            # Web Kontrol Paneli için allowlist korumalı arka plan CLI iş koşucu
│   ├── preview_report.py        # Faz 3b: İnteraktif HTML önizleme üretici + loopback Web Kontrol Paneli sunucusu
│   ├── templates/               # Modüler HTML/CSS/JS arayüz şablonları (tr/en I18N, SVG ikonlar, İşlemler sekmesi)
│   │   ├── preview.html
│   │   ├── preview.css
│   │   └── preview.js
│   ├── album_auditor.py         # Çevrimdışı albüm denetimi ve config.yaml --apply birleştirici
│   ├── maintenance.py           # Çevrimdışı setup, estimate, compare-plans, doctor, cleanup ve backfill-metadata
│   └── executor.py              # Faz 4: --execute kilitli, otomatik yedekli, allowlist korumalı, checkpoint'li yürütücü
├── tests/                       # Çevrimdışı pytest test paketi (143 test, 26 dosya)
└── data/                        # Yerel çalışma verileri (.gitignore'da)
    ├── organizer.db             # SQLite WAL durum veritabanı
    ├── plan.json                # Faz 3'te üretilen dry-run aksiyon planı
    ├── plan_preview.html        # İnteraktif HTML önizleme
    ├── logs/                    # Faz 4 çalışma günlükleri (execute_*.log)
    ├── .browser_profile/        # Patchright kalıcı Chrome profili
    └── .cache/
        ├── thumbnails/          # =w512-h512-no fotoğraf thumbnail cache'i
        ├── album_samples/       # Mevcut albümlerden 5'er örnek thumbnail
        ├── contact_sheets/      # Geçici A1..C3 ve R1..R3 analiz ızgaraları
        └── geo/                 # Çevrimdışı GeoNames cities15000 önbelleği
```

### SQLite WAL Veritabanı Şeması

`data/organizer.db` veritabanı `PRAGMA journal_mode=WAL;` ile çalışır ve otomatik idempotent şema/veri göçleriyle yönetilen **10 tablo** içerir:

* **`albums`**: Kişisel ve paylaşılan albümler (`album_media_key`, `title`, `url`, `item_count`, `is_shared`, `is_thematic_eligible`, `auth_key`, `source`, `description_enriched`, `centroid_blob`, `embedding_model`, `embedding_dim`, `start_ts_ms`, `end_ts_ms`, `modified_ts_ms`). Başlık değiştiğinde `centroid_blob` sıfırlanır.
* **`album_photos`**: Tüm albümlerdeki öğelerin `dedup_key` indeksi ve aktif tematik albümler için seçilen en fazla 5 örnek (`is_sample`, `sample_thumb_path`, `taken_at_ms`).
* **`photos`**: Taranan kütüphane öğeleri (`media_key` ve `dedup_key` ayrı sütunlarda; `thumb_path`, `phash`, `burst_group_id`, `is_burst_rep`, `file_name`, `description`, `location_name`, `taken_at_ms`, `timezone_offset_ms`, `filename_parsed_ts_ms`, `geo_lat`, `geo_lon`, `geo_city`, `geo_admin1`, `geo_country_code`, `geo_country_name`, `distance_from_home_km`, `mobility_state`, `res_width`, `res_height`, `is_video`, `video_duration_ms`, `sharpness_score`, `source_hint`, `in_existing_album`, `server_noise_hint`, `status`). Yeniden taramalarda `analyzed` / `planned` / `organized` durumları korunur; videolar `skipped_video` işaretlenir.
* **`vision_analyses`**: Faz 2 görsel analiz çıktıları (`visual_summary`, `primary_domain`, `social_context`, `activity_label`, `theme`, `tags_json`, `suggested_album`, `matched_existing_album`, `is_noise`, `noise_type`, `confidence`, `embedding_blob`, `embedding_model`, `embedding_dim`, `model_used`).
* **`plan_actions`**: Faz 3'te üretilen ve Faz 4'te adım adım `completed` / `failed` olarak işaretlenen işlem ve geçmiş kayıtları (`plan_run_id`, `executed_at`).
* **`scan_state`**: Son tarama/senkronizasyon zamanı ve kaldığı yerden devam eden `library_scan_cursor:<source>` imleci.
* **`people_clusters`** & **`photo_people`**: `sync-people` ile salt-okunur indekslenen anonim kişi/evcil hayvan kümeleri (`alias_code`: `PERSON_XX` / `PET_XX`) ve fotoğraf eşleşmeleri.
* **`user_feedback`**: Web Kontrol Paneli'nde kullanıcının yaptığı albüm taşıma/reddetme düzeltmelerini saklayan geri bildirim hafızası.
* **`api_usage_log`**: Faz, işlem ve model bazında API istek/öğe/fallback kullanım kayıtları (`status` çıktısında son 24 saat özetlenir).

> **Neden hem `media_key` hem `dedup_key`?** Google Fotoğraflar'da aynı fotoğrafın ana kütüphanedeki `media_key` değeri ile bir albüm içindeki `album_item_media_key` değeri farklıdır; iki tarafı eşleştiren ortak kimlik `dedup_key`'dir. Albüme ekleme (`E1Cajb`) RPC çağrısı ise ana kütüphane `media_key` değerini bekler.

</details>

---

## Kaynakça ve Araştırma Bilgi Veritabanı (`kaynakca/`)

Projenin algoritmik ve mimari gelişimini sistematik olarak desteklemek için depo içinde [kaynakca/](kaynakca/README.md) bilgi veritabanı bulunur:

- [kaynakca/README.md](kaynakca/README.md): Yeni kaynak ekleme, dosya adlandırma ve durum takibi (`planlandı` → `inceleniyor` → `uygulandı`) kılavuzu.
- [kaynakca/KATALOG.md](kaynakca/KATALOG.md): Kod tabanında halihazırda uygulanan (PhotoTOC, FINCH, ABTT, CSLS, HDBSCAN, GeoNames, dHash, Laplacian vb.) ve araştırılacak aday kaynakların merkezi indeksi.
- [kaynakca/ARASTIRMA_KONULARI.md](kaynakca/ARASTIRMA_KONULARI.md): VLM maliyet optimizasyonundan çok görünümlü kümelemeye, kişisel çok modlu bellek (RAG), GraphRAG, MCP sunucusu, medya türleri, HTR fiziksel arşiv, sıfır-bilgi şifreleme/CRDT, AIFR/Re-ID, yerel ses/ASR, WCAG 2.2 ortak kürasyon, HDR/kodekler, 360°/derinlik, kaos/regresyon testleri, dijital bit-rot koruması, QR/filigran adli analizi, vektör göçü, kavram kayması, açık kelime nesne tespiti, geri basınçlı I/O, XAI, akıllı kırpma, semantik önbellek, eklenti mimarisi, ikili kuantizasyon/DiskANN, çoklu kamera saat onarımı, ThumbHash, çapraz dilli başlık kanonikleştirme, HMM gezi birleştirme, SBOM/SLSA, CLI ergonomisi, sadık başlık üretimi/halüsinasyon önleme, uzun-kuyruk mikro-küme konsolidasyonu, yerel Web Kontrol Paneli güvenliği, SQLite 200K+ optimizasyonu, çok modlu görsel prompt enjeksiyonu, çevrimdışı altın-set değerlendirme hattı, tekrarlayan yaşam olayları, küçük VLM damıtma/hibrit yönlendirme ve karar yorgunluğu triyaj UX'ine kadar **84 ana alanda 279 araştırma konusunun** haritası.
- [kaynakca/GELISTIRME_ONERILERI.md](kaynakca/GELISTIRME_ONERILERI.md): Araştırmalardan türetilen önceliklendirilmiş (`P0`/`P1`/`P2`) geliştirme önerileri ve doküman–kod tutarsızlık takibi.
- [kaynakca/SABLON_KAYNAK.md](kaynakca/SABLON_KAYNAK.md): Edindiğimiz yeni makale, dokümantasyon ve benchmark notlarını standart biçimde eklemek için şablon.

---

## Testler, Lisans ve Atıflar

### Çevrimdışı Test Paketi & CI

Projedeki tüm fazları kapsayan **143 birim ve entegrasyon testi** (`pytest`, 26 test dosyası) ve `ruff check` kontrolleri Google hesabına veya canlı Gemini API anahtarına ihtiyaç duymadan tamamen çevrimdışı çalışır ve [.github/workflows/ci.yml](.github/workflows/ci.yml) üzerinden Python 3.11 & 3.13 ortamlarında otomatik doğrulanır:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Lisans ve Atıflar

Bu proje [MIT Lisansı](LICENSE) altında açık kaynaklı olarak lisanslanmıştır.

* **Konum Veri Seti:** Çevrimdışı ters coğrafi kodlama önbelleği isteğe bağlı olarak [GeoNames](https://www.geonames.org/) (`cities15000.zip`) verilerini indirir (**CC BY 4.0** lisansı altında sunulmaktadır).
* **Algoritmik Referanslar:** Zaman/mekân tabanlı fotoğraf anı segmentasyonu Platt'ın *PhotoTOC* uyarlanabilir eşik yaklaşımından; parametresiz graf kümeleme Sarfraz vd. *FINCH* (*First Integer Neighbor Clustering Hierarchy*) algoritmasından; embedding anizotropi ve hubness giderme *ABTT* ve *CSLS* yöntemlerinden esinlenmiştir. Detaylı kaynakça için [kaynakca/KATALOG.md](kaynakca/KATALOG.md) dosyasına bakabilirsiniz.
