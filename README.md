# Google Photos AI Organizer

[![Offline CI Tests](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml/badge.svg)](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Dil / Language:** Türkçe | [English](README.en.md)

Google Photos Library API'deki 31 Mart 2025 sonrası `photoslibrary.readonly` kısıtlamasına takılmadan, Google Fotoğraflar kütüphanenizi **tarih bazlı klasörler yerine konu ve etkinlik odaklı tematik albümlere** ayıran, kaldığı yerden devam edebilen (resumable), yerel çalışan ve Free Tier kotasına uygun Python otomasyon aracı.

Araç; **Patchright** (kalıcı Chrome oturumu), Google Fotoğraflar'ın dahili **`batchexecute` RPC** arayüzü, yerel **SQLite WAL** durum takibi, **çoklu model kota yönlendirmesi (`gemini-3.5-flash-lite` + `gemma-4-31b-it`)**, **`gemini-embedding-001`**, çevrimdışı **`GeoNames` + `cKDTree` konum/ev-gezi zekâsı**, salt-okunur **kişi/evcil hayvan anonimizasyonu (`PERSON_XX` / `PET_XX`)**, **ABTT + CSLS + FINCH/HDBSCAN/Agglomerative + PhotoTOC olay segmentasyonu + 4 albüm arketipi + Cohesion Guard** ve çevrimdışı **İnteraktif HTML Önizleme** katmanlarından oluşur.

> **Düşük Donanım Gereksinimi:** Yerel ön filtreler, vektör/graf kümeleme (`FINCH`/`HDBSCAN`/`Agglomerative`), olay segmentasyonu ve konum çözümleme yalnızca `Pillow`, `NumPy`, `SciPy` ve `scikit-learn` ile çalışır. GPU, PyTorch veya yerel model ağırlığı gerektirmez; 4–8 GB RAM'li standart Windows, macOS ve Linux sistemlerde sorunsuz çalışır.

---

## İçindekiler

- [Temel Özellikler](#temel-özellikler)
- [Mimari ve 4 Aşamalı Pipeline](#mimari-ve-4-aşamal%C4%B1-pipeline)
- [Free Tier Kota ve Model Yönlendirmesi](#free-tier-kota-ve-model-yönlendirmesi)
- [Proje Yapısı](#proje-yapısı)
- [SQLite WAL Veritabanı Şeması](#sqlite-wal-veritaban%C4%B1-%C5%9Femas%C4%B1)
- [Kurulum ve API Anahtarı](#kurulum-ve-api-anahtar%C4%B1)
- [CLI Komutları](#cli-komutlar%C4%B1)
- [Albüm Denetimi ve Birleştirme (`audit-albums`)](#albüm-denetimi-ve-birleştirme-audit-albums)
- [Yapılandırma (`config.yaml`)](#yapılandırma-configyaml)
- [Güvenlik Kuralları](#güvenlik-kuralları)
- [Testler ve Sorun Giderme](#testler-ve-sorun-giderme)
- [Lisans ve Atıflar](#lisans-ve-at%C4%B1flar)

---

## Temel Özellikler

1. **Tarih Bazlı Albüm Oluşturmaz:** `"Ocak 2026"`, `"14 Mayıs"`, `"Yaz 2024"` gibi zamana dayalı yeni albümler üretilmez. Gruplama yalnızca içerik, mekan, etkinlik, proje, okul, seyahat, hobi ve sosyal çevre üzerinden yapılır.
2. **Aktif Tematik vs. Dondurulmuş Albüm Ayrımı (`is_thematic_eligible`):**
   - Başlığında tarih, yıl, mevsim veya tekil gün/hafta ifadesi (`... Günü`, `... Haftası`, `... Hafta Sonu`) geçen mevcut albümler (`exclude_dated_existing_albums: true`) otomatik **dondurulmuş (salt-okunur)** işaretlenir; içine yeni fotoğraf eklenmez.
   - `"Doğum Günü"`, `"Anneler Günü"`, `"Babalar Günü"`, `"Sevgililer Günü"`, `"Mezuniyet Günü"`, `"Düğün Günü"`, `"Birthday"`, `"Wedding Day"` gibi kutlama temaları bu kuraldan muaftır.
   - `Z5xsfc` zaman aralığı (`start_ts_ms` / `end_ts_ms`) üzerinden tespit edilen dar aralıklı eski etkinlik albümleri (`exclude_narrow_event_albums: true`, varsayılan: ≤ 4 gün aralık, ≥ 30 gün önce, ≥ 10 öğe) de otomatik dondurulur.
   - `allowlist_existing_albums` ve `blocklist_existing_albums` ile istisnalar tanımlanabilir; `--skip-in-albums` seçeneği dondurulmuş veya paylaşılan albümlerdeki fotoğrafları da korumaya devam eder.
   - Araç tarafından açılan yardımcı/gürültü albümleri (`Ekran Görüntüleri`, `Belgeler ve Fişler` vb.) ve genel torba albümler (`exclude_catchall_existing_albums: true` — `"Arşiv albümüm"`, `"Karışık"`, `"Misc"` vb.), anı albümü eşleştirme havuzundan otomatik izole tutulur.
3. **Yerel Ön Filtreleme (API Maliyetsiz):**
   - **Sunucu İndeksi (`EzkLib`):** Google Fotoğraflar'ın kendi arama indeksinden `"Screenshots"` ve `"Receipts"` sonuçlarını sıfır LLM kotasıyla çeker.
   - **Çok Dilli Dosya Adı Filtresi:** Türkçe, İngilizce, Almanca, Fransızca, İspanyolca/Portekizce, İtalyanca, Felemenkçe ve Lehçe ekran görüntüsü/ekran kaydı adlarını ayırır.
   - **Ekran Oranı + UI Düzlük Ölçümü (`enable_screen_aspect_prefilter`):** WhatsApp/Telegram/Signal dosyaları (`IMG-*-WA*`, `photo_*`, `signal-*`) veya `.png` görsellerde telefon ekran oranı (`2.04–2.42`), GPS yokluğu ve komşu piksel düzlük oranıyla (`compute_ui_flatness_ratio`) sohbet ekran görüntülerini yakalar, normal kamera çekimlerini ayırmaz.
   - **Kırpılmamış Keskinlik Filtresi:** En-boy oranını koruyan ve video oynatma ikonu içermeyen `=w512-h512-no` thumbnail'lerin iç %80 alanı üzerinde Laplacian varyansıyla bulanık kareleri (`blur_laplacian_threshold: 28.0`) ayırır.
   - **6 Sınıflı Yardımcı Kategorizasyonu:** `screenshot`, `receipt_doc`, `slide_board`, `blurry`, `product_label` (*"Ürün ve Alışveriş Referansları"*) ve `meme_graphic` (*"İndirilen Görseller ve Afişler"*).
4. **Çevrimdışı Konum Zekâsı, Kişi/Evcil Hayvan Bağlamı & Kronolojik Contact-Sheet:**
   - `scan` sırasında GPS/konum bilgisi eksik kareler, ±60 dk / 2.000 m penceresindeki en yakın komşu kareden mekan adını ve eksik koordinatları alır (`enable_temporal_geo_propagation`).
   - Çevrimdışı `GeoNames` + `SciPy cKDTree` çözümleyici (`geo-enrich`), yerel takvim günü dağılımından ev üssünü (`home_base`) çıkarır, kareleri `home_base` / `day_trip` / `domestic_trip` / `international_trip` olarak etiketler ve WhatsApp gibi GPS-siz gezi karelerine güvenli şehir parantezleme uygular.
   - İsteğe bağlı `sync-people` komutu yüz küme adlarını yalnızca yerel DB'de tutar; Gemini/Gemma katmanlarına kişisel isim yerine anonim `PERSON_01` / `PET_01` takma adları gönderilir (`privacy.send_person_names_to_llm: false`).
   - Faz 2'de bekleyen kareler çekim zamanına göre (`COALESCE(taken_at_ms, 0) ASC`) sıralanır; böylece aynı etkinlikteki kareler aynı 3×3 contact-sheet içine düşer.
5. **ABTT + CSLS + FINCH/HDBSCAN/Agglomerative + PhotoTOC Olay Segmentasyonu & 4 Albüm Arketipi:**
   - **ABTT (All-but-the-Top):** Ortalama merkezleme ve baskın bileşen çıkarma ile embedding vektörlerindeki yön yığılmasını (anizotropi) düzeltir.
   - **CSLS (Cross-Domain Similarity Local Scaling):** `2 * cos(p, a) - r_A(p) - r_P(a)` metriğiyle geniş kapsamlı hub albümlerin ilgisiz kareleri çekmesini engeller.
   - **PhotoTOC Olay & Gezi Segmentasyonu + Çoklu-Görünümlü Graf (`FINCH`/`HDBSCAN`/`Agglomerative`):** Adaptif log-gap ve 2 km sıçrama eşiğiyle fotoğraf anlarını (`MOM_*`) ve çok günlük gezi epizotlarını (`TRIP_*`) çıkarır. Aynı an/gezi/kişi bağlarını güçlendirirken farklı uzak gezi şehirlerini `cannot-link` ile ayırır; ardından 4 albüm arketipine (`travel_destination`, `event_celebration`, `people_pets`, `ongoing_theme`) göre uyarlanmış minimum albüm boyutları ve `Cohesion Guard` uygular.
   - **Oturum Düzeltmesi (`apply_session_smoothing`):** Aynı **45 dk / 500 m** çekim penceresindeki fotoğrafların `>= %70`'i aynı albüme gidiyorsa aradaki kararsız kareler de o albüme eklenir.
6. **İnteraktif HTML Önizleme & Geri Dönülemez İşlem Yok:**
   - [data/plan_preview.html](data/plan_preview.html) çevrimdışı tek dosyalık bir inceleme arayüzüdür. Kartların işaretini kaldırabilir, kart veya grup bazında hedef albümü değiştirebilir, `unassigned_review` karelerini mevcut ya da `+ Yeni albüm oluştur...` ile yeni bir albüme atayabilir, albüm başlıklarını düzenleyebilir ve güncellenmiş `plan.json` dosyasını dışa aktarabilirsiniz.
   - Araç hiçbir koşulda fotoğraf silmez, arşivlemez, albümden çıkarmaz veya mevcut albümleri silmez.

---

## Mimari ve 4 Aşamalı Pipeline

Kırılgan DOM kaydırma ve tıklama otomasyonu yerine, açık Patchright Chrome oturumu içinden `fetch(..., { credentials: 'include' })` ile doğrudan Google Fotoğraflar'ın `batchexecute` RPC endpoint'ine istek atılır.

```text
[0. Oturum Açma: init-login]
  Patchright (Kalıcı Chrome Profili / CDP) ──► script[data-id="_gd"] -> SNlM0e & FdrFJe

[1. İndeksleme, Delta Senkron & Denetim: scan / sync-albums / audit-albums]
  (Salt-Okunur RPC: Z5xsfc, snAcKc, lcxiM, EWgK9e, EzkLib)
  ├── Artımlı (Delta) senkron: item_count, örnekler ve modified_ts_ms değişmeyenlerde snAcKc atlanır
  ├── Z5xsfc start_ts_ms/end_ts_ms ile dar aralıklı eski etkinlik albümleri otomatik dondurulur
  ├── Gürültü albümleri örnekleme havuzundan izole edilir; aktif tematik albümlerden 5'er örnek alınır
  ├── scan --resume imleciyle 500'lü sayfalarla tarar; EzkLib ile sunucu Screenshots/Receipts ipuçlarını alır
  └── =w512-h512-no thumbnail, 64-bit dHash burst grupları ve ±60dk konum tamamlama kaydedilir

[2. Görsel Analiz: analyze]  (Yerel Ön Filtreler + Çoklu Model VLM)
  ├── Yerel ön filtre: EzkLib sunucu ipucu + çok dilli dosya adı + ekran oranı/UI düzlük + Laplacian bulanıklık
  ├── Yalnızca aktif tematik (is_thematic_eligible=1, gürültü dışı) albümleri R1..R3 şeritleriyle profiller
  ├── Temsilcileri kronolojik sırayla 3x3 (A1..C3) contact-sheet ile analiz eder (429 kotada fallback_model'e geçer)
  ├── Güven < 0.65 veya eksik hücreleri tekil (MEDIA_RESOLUTION_LOW) yeniden doğrular
  └── Analiz sonuçlarını seri çekim (burst) kopyalarına tekrar API çağrısı yapmadan aktarır

[3. Planlama & HTML Önizleme: plan / preview]
  ├── Hedef albüm centroid vektörlerini hesaplar (SQLite'ta cache'lenir); canonical_album_map eşlemesini uygular
  ├── ABTT + CSLS ile mevcut albümlere eşleştirir; sınırda kalanları Gemma 4 LLM ile doğrular (14.400 RPD)
  ├── Kalanları Agglomerative veya HDBSCAN ile kümeler; Cohesion Guard ile dağınık kümeleri ayırır
  ├── Gemma 4 ile Türkçe albüm başlıkları üretir; Tarih Yasağı + Oturum Düzeltmesi (45 dk / 500 m) uygular
  └── data/plan.json + çevrimdışı interaktif data/plan_preview.html dosyasını üretir

[4. Uygulama: execute --execute]  (Allowlist Yazma RPC: OXvT9d, E1Cajb)
  ├── --execute verilmeden tarayıcı açmaz ve değişiklik yapmaz
  ├── Dondurulmuş (is_thematic_eligible=0) veya paylaşılan albümlere yazmayı engeller
  ├── Yeni albümleri OXvT9d ile oluşturur (20.000 öğe sınırında otomatik böler)
  └── 250'şerli partiler + apply_with_bisection hata izolasyonu + jitter ile ekleyip checkpoint yazar
```

---

## Free Tier Kota ve Model Yönlendirmesi

Google AI Studio ücretsiz katmanında günlük istek sınırlarını (`RPD`) aşmadan büyük kütüphaneleri işleyebilmek için görevler model ailelerine ayrılmıştır:

| Görev | Birincil Model | Otomatik Yedek / Not |
| :--- | :--- | :--- |
| **3×3 Contact-Sheet & Tekil Görsel Analizi** | `gemini-3.5-flash-lite` | Günlük 429 kotası dolduğunda otomatik `vision.fallback_model` (`gemma-4-31b-it` multimodal) devralır; `response_schema` desteklemeyen modellerde şemayı prompt içine ekler. |
| **Sınırda Eşleşme Doğrulaması & Küme İsimlendirme** | `gemma-4-31b-it` (`vision.text_model`) | Free Tier'da **14.400 RPD** sunar; `gemini-3.5-flash-lite` kotasını harcamaz. Hata durumunda `vision.model` yedeğine geçer. |
| **Semantik Vektör (Embedding)** | `gemini-embedding-001` | SQLite `embedding_blob` ve `centroid_blob` içinde cache'lenir; tekrar `plan` çalıştırmada API çağrısı yapılmaz. |

---

## Proje Yapısı

```text
Google-Photos-AI-Organizer/
├── main.py                      # Typer + Rich CLI giriş noktası
├── gphotos.cmd                  # Windows için .venv kısayol çalıştırıcısı
├── config.yaml                  # Model, dil, ön filtre, ABTT/CSLS, HDBSCAN ve oturum ayarları
├── pyproject.toml               # Pytest yapılandırması (asyncio fixture loop scope)
├── LICENSE                      # MIT Lisansı
├── .github/workflows/ci.yml     # Python 3.11 & 3.13 çevrimdışı GitHub Actions CI
├── requirements.txt             # Bağımlılıklar (patchright, google-genai, scikit-learn, pillow, numpy, vb.)
├── .env.example                 # GEMINI_API_KEY şablonu (gerçek anahtar .env içinde tutulur)
├── .gitignore                   # .venv/, data/, .env ve geçici dosyaları hariç tutar
├── src/
│   ├── __init__.py
│   ├── config.py                # Pydantic tabanlı config.yaml yükleyici ve doğrulayıcı
│   ├── database.py              # SQLite WAL bağlantısı, şema güncellemeleri, konum tamamlama ve checkpoint katmanı
│   ├── models.py                # RPC, Structured Output (Vision, Judge) ve PlanDocument şemaları
│   ├── safety.py                # RPC allowlist, tarih/tekil etkinlik yasağı ve albüm uygunluk kontrolleri
│   ├── gphotos_rpc.py           # Sayfa içi batchexecute RPC istemcisi (EzkLib dahil) + bisection hata izolasyonu
│   ├── contact_sheet.py         # =w512-h512-no URL, dHash burst, Laplacian keskinlik, UI düzlük, A1..C3 & R1..R3
│   ├── auth_and_scraper.py      # Faz 1: Kalıcı Chrome/CDP oturumu, delta senkron, scan --resume
│   ├── vision_analyzer.py       # Faz 2: Yerel ön filtreler, albüm profilleme, VLM + fallback yönlendirici
│   ├── cluster_planner.py       # Faz 3: ABTT+CSLS, Gemma 4 doğrulama, HDBSCAN/Agglomerative, cohesion guard
│   ├── preview_report.py        # Faz 3b: Çevrimdışı interaktif HTML önizleme (plan_preview.html)
│   ├── album_auditor.py         # Çevrimdışı albüm denetimi ve config.yaml birleştirme önerisi
│   └── executor.py              # Faz 4: --execute kilitli, allowlist korumalı, checkpoint destekli yürütücü
├── tests/                       # Çevrimdışı pytest test paketi (80 test, 14 dosya)
│   ├── test_safety.py
│   ├── test_rpc_parser.py
│   ├── test_database_and_burst.py
│   ├── test_contact_sheet_and_vision.py
│   ├── test_cluster_planner.py
│   ├── test_executor.py
│   ├── test_album_eligibility.py
│   ├── test_abtt_csls_and_judge.py
│   ├── test_katman1_session_and_noise.py
│   ├── test_preview_report.py
│   ├── test_katman3_resume_and_delta.py
│   ├── test_phase_a_public_upgrades.py
│   ├── test_phase_bd_intelligence_and_preview.py
│   └── test_i18n_and_public_packaging.py
└── data/                        # Yerel çalışma verileri (.gitignore'da)
    ├── organizer.db             # SQLite WAL durum veritabanı
    ├── plan.json                # Faz 3'te üretilen dry-run aksiyon planı
    ├── plan_preview.html        # İnteraktif HTML önizleme
    ├── logs/                    # Faz 4 çalışma günlükleri (execute_*.log)
    ├── .browser_profile/        # Patchright kalıcı Chrome profili
    └── .cache/
        ├── thumbnails/          # =w512-h512-no fotoğraf thumbnail cache'i
        ├── album_samples/       # Mevcut albümlerden 5'er örnek thumbnail
        └── contact_sheets/      # Geçici A1..C3 ve R1..R3 analiz ızgaraları
```

---

## SQLite WAL Veritabanı Şeması

`data/organizer.db` veritabanı `PRAGMA journal_mode=WAL;` ile çalışır ve otomatik şema güncellemeleriyle yönetilen 6 tablo içerir:

* **`albums`**: Kişisel ve paylaşılan albümler (`album_media_key`, `title`, `url`, `item_count`, `is_shared`, `is_thematic_eligible`, `auth_key`, `source`, `description_enriched`, `centroid_blob`, `start_ts_ms`, `end_ts_ms`, `modified_ts_ms`). Başlık değiştiğinde `centroid_blob` sıfırlanır.
* **`album_photos`**: Tüm albümlerdeki öğelerin `dedup_key` indeksi ve aktif tematik albümler için seçilen en fazla 5 örnek (`is_sample`, `sample_thumb_path`).
* **`photos`**: Taranan kütüphane öğeleri (`media_key` ve `dedup_key` ayrı sütunlarda; `thumb_path`, `phash`, `burst_group_id`, `is_burst_rep`, `file_name`, `description`, `location_name`, `taken_at_ms`, `geo_lat`, `geo_lon`, `res_width`, `res_height`, `in_existing_album`, `server_noise_hint`, `status`). Yeniden taramalarda `analyzed` / `planned` / `organized` durumları korunur.
* **`vision_analyses`**: Faz 2 görsel analiz çıktıları (`visual_summary`, `theme`, `tags_json`, `suggested_album`, `matched_existing_album`, `is_noise`, `noise_type`, `confidence`, `embedding_blob`, `model_used`).
* **`plan_actions`**: Faz 3'te üretilen ve Faz 4'te adım adım `completed` / `failed` olarak işaretlenen işlem ve geçmiş kayıtları (`plan_run_id`, `executed_at`).
* **`scan_state`**: Son tarama/senkronizasyon zamanı ve kaldığı yerden devam eden `library_scan_cursor:<source>` imleci.

> **Neden hem `media_key` hem `dedup_key`?** Google Fotoğraflar'da aynı fotoğrafın ana kütüphanedeki `media_key` değeri ile bir albüm içindeki `album_item_media_key` değeri farklıdır; iki tarafı eşleştiren ortak kimlik `dedup_key`'dir. Albüme ekleme (`E1Cajb`) RPC çağrısı ise ana kütüphane `media_key` değerini bekler.

---

## Kurulum ve API Anahtarı

### 1. Gereksinimler
* **Python 3.11+** (**Python 3.13** önerilir)
* **Google Chrome** (masaüstü sürümü)
* **Ücretsiz Gemini API Anahtarı** (Google AI Studio)

### 2. Sanal Ortam ve Bağımlılıklar

#### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```
> Not: Windows'ta her seferinde `.venv` aktive etmeden komutları doğrudan `.\gphotos.cmd ...` ile çalıştırabilirsiniz.

#### macOS / Linux (Bash / Zsh)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```
> macOS/Linux'ta `.\gphotos.cmd` yerine sanal ortam aktifken `python main.py ...` kullanın.

### 3. Gemini API Anahtarı (`.env`)

* Anahtarınızı **kesinlikle `.env.example` dosyasına yazmayın veya commit etmeyin**; uygulama anahtarı `.gitignore` altındaki **`.env`** dosyasından (veya `~/.env`) okur.
* Faturalandırmaya bağlı olmayan ücretsiz bir anahtarı Google AI Studio'dan oluşturun: `https://aistudio.google.com/apikey`
* Anahtarı terminal geçmişine düşürmeden `.env` dosyasına eklemek için:

**Windows (PowerShell):**
```powershell
$sec = Read-Host 'GEMINI_API_KEY (gizli)' -AsSecureString
$key = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
Add-Content -Path '.\.env' -Value "GEMINI_API_KEY=$key"
```

**macOS / Linux:**
```bash
read -rsp "GEMINI_API_KEY (gizli): " key && echo && printf "GEMINI_API_KEY=%s\n" "$key" >> .env
```

---

## CLI Komutları

| Komut | Açıklama | Önemli Seçenekler |
| :--- | :--- | :--- |
| `init-login` | Görünür Chrome penceresinde Google Fotoğraflar oturumunu açar ve `WIZ_global_data` tokenlarını doğrular. | `--cdp`, `--cdp-url`, `--config` |
| `sync-albums` | Kütüphaneyi taramadan yalnızca mevcut albümleri delta kontrollü senkronize eder, başlık değişimlerini ve tematik uygunluğu günceller. | `--force-full`, `--config` |
| `audit-albums` | Yerel DB'deki albümleri çevrimdışı denetler; dondurulmuş albümleri, gürültü hedeflerini ve örtüşen albüm gruplarını raporlar. | `--config` |
| `scan` | Faz 1: Albümleri delta senkronize eder, kütüphaneyi tarar, `EzkLib` sunucu gürültü ipuçlarını çeker, `=w512-h512-no` thumbnail + konum tamamlama + zaman/kalite odaklı dHash burst + çevrimdışı konum zekâsı çalıştırır. | `--limit / -n` (vars. 200), `--resume`, `--reset-cursor`, `--skip-in-albums / --no-skip-in-albums`, `--skip-album-sync`, `--force-full-album-sync` |
| `geo-enrich` | Faz 1b: Çevrimdışı GeoNames + `cKDTree` ile ev/gezi (`home_base`, `domestic_trip`, `international_trip`) sınıflandırması ve eksik GPS'li gezi karelerine şehir parantezleme uygular. | `--auto-download / --no-auto-download`, `--config` |
| `sync-people` | Faz 1c: Google Fotoğraflar Kişiler/Evcil Hayvanlar küme ilişkilerini salt-okunur indeksler (anonim `PERSON_XX` / `PET_XX`). | `--max-clusters`, `--max-pages`, `--config` |
| `analyze` | Faz 2: Yerel ön filtreler + albüm profilleme + kronolojik contact-sheet ve tekil doğrulamayla görselleri analiz eder. | `--limit / -n`, `--batch-size` (vars. 9), `--mode` (`contact_sheet` / `multi_image`), `--skip-in-albums / --no-skip-in-albums`, `--enrich-albums / --no-enrich-albums` |
| `plan` | Faz 3: ABTT+CSLS, Gemma 4 doğrulama, PhotoTOC olay segmentasyonu, `Agglomerative`/`HDBSCAN`/`FINCH`, 4 albüm arketipi, cohesion guard ve oturum düzeltmesiyle `plan.json` + `plan_preview.html` üretir (Dry-Run). | `--min-album-size`, `--merge-min-similarity`, `--cluster-algo` (`agglomerative` / `hdbscan` / `finch`), `--abtt / --no-abtt`, `--judge / --no-judge`, `--session-smoothing / --no-session-smoothing`, `--skip-in-albums / --no-skip-in-albums`, `--output / -o` |
| `preview` | Mevcut `plan.json` dosyasından çevrimdışı interaktif HTML önizlemeyi (`plan_preview.html`) üretir veya tarayıcıda açar. | `--plan`, `--output / -o`, `--open`, `--config` |
| `execute` | Faz 4: `plan.json` işlemlerini önizler veya `--execute` verildiğinde Google Fotoğraflar'da uygular. | `--plan`, `--execute`, `--limit-actions` |
| `status` | Albüm indeksi, tarama imleci durumu, pipeline metrikleri ve son plan geçmişini özetler. | `--config` |

### Örnek Çalıştırma Akışı

```powershell
# 0. İlk oturum (tek seferlik)
.\gphotos.cmd init-login

# 0.5 (Önerilen) Mevcut albümleri senkronize et ve örtüşen/dondurulmuş albümleri denetle
.\gphotos.cmd sync-albums
.\gphotos.cmd audit-albums

# 1. Sıradaki 200 yeni fotoğrafı kaldığı sayfadan tara
.\gphotos.cmd scan --limit 200 --resume

# 2. Yerel ön filtreler + Gemini Vision / Gemma 4 fallback ile görselleri analiz et
.\gphotos.cmd analyze

# 3. Kümeleme + ABTT/CSLS + LLM Doğrulama + Cohesion Guard ile Dry-Run plan üret
.\gphotos.cmd plan
# Yoğunluk tabanlı HDBSCAN ile plan üretmek için:
.\gphotos.cmd plan --cluster-algo hdbscan

# 3.5 İnteraktif HTML önizlemeyi aç (kart/grup taşı, başlık düzenle, güncel plan.json indir)
.\gphotos.cmd preview --open

# 4. Önce dry-run özetini kontrol et, onaylıyorsan --execute ile uygula
.\gphotos.cmd execute
.\gphotos.cmd execute --execute

# Durum ve plan geçmişi kontrolü
.\gphotos.cmd status
```

---

## Albüm Denetimi ve Birleştirme (`audit-albums`)

Birçok Google Fotoğraflar kütüphanesinde aynı konu için zamanla birden fazla albüm birikmiş olur (ör. `"Viyana Seçmeler"` ve `"viyana vlog"`, ya da `"Bosna Hersek Gezisi"` ve `"Bosnia🇧🇦"`).

`audit-albums` komutu API anahtarı veya tarayıcı açmadan yerel SQLite veritabanınızı okur; dondurulmuş albümleri nedenleriyle listeler, başlık ve ABTT vektör örtüşmesine göre benzer albüm gruplarını bulur ve [config.yaml](config.yaml) dosyanıza ekleyebileceğiniz hazır bir YAML bloğu önerir:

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

## Yapılandırma (`config.yaml`)

Tüm davranış eşikleri [config.yaml](config.yaml) üzerinden kod değiştirmeden ayarlanabilir:

* **`browser`**:
  - `profile_dir`, `channel: "chrome"`, `headless: false`, `cdp_url`, `rpc_timeout_ms: 60000`, `thumbnail_concurrency: 8`, `thumbnail_size_param: "w512-h512-no"`.
* **`scan`**:
  - `library_source: "library"` (`"library"` | `"archive"` | `"both"`), `page_size: 500`, `skip_in_albums: true`, `album_sample_count: 5`, `burst_hamming_threshold: 5`, `burst_max_gap_seconds: 180`.
  - `enable_server_noise_index: true`, `server_noise_max_pages: 6`.
  - `enable_temporal_geo_propagation: true`, `geo_propagation_max_gap_minutes: 60`, `geo_propagation_max_distance_meters: 2000.0`.
  - `enable_geo_intelligence: true`, `auto_download_geonames: true`, `home_base_radius_km: 50.0`, `day_trip_max_km: 120.0`, `trip_geo_bracket_max_hours: 12.0`, `home_base_coords: null`.
  - `enable_people_sync: false`, `people_sync_max_clusters: 40`, `people_sync_max_pages: 5`.
* **`albums`**:
  - `allow_shared_album_writes: false`, `exclude_dated_existing_albums: true`, `exclude_catchall_existing_albums: true`, `allowlist_existing_albums: []`, `blocklist_existing_albums: []`.
  - `exclude_narrow_event_albums: true`, `narrow_event_max_span_days: 4.0`, `narrow_event_min_age_days: 30.0`, `narrow_event_min_items: 10`.
  - `canonical_album_map: {}`, `album_item_limit: 20000`, `write_batch_size: 250`.
* **`vision`**:
  - `language: "tr"` (`"tr"` | `"en"`, üretilen albüm başlıkları, gürültü albümleri ve LLM talimatlarının dili).
  - `model: "gemini-3.5-flash-lite"`, `fallback_model: "gemma-4-31b-it"`, `text_model: "gemma-4-31b-it"`, `embedding_model: "gemini-embedding-001"`, `embedding_output_dim: null`.
  - `mode: "contact_sheet"`, `grid_rows: 3`, `grid_cols: 3`, `contact_sheet_resolution: "HIGH"`, `single_image_resolution: "LOW"`, `low_confidence_threshold: 0.65`, `skip_in_albums: true`.
  - `enable_filename_prefilter: true`, `enable_screen_aspect_prefilter: true`, `screen_aspect_ui_flatness_threshold: 0.22`, `enable_blur_prefilter: true`, `blur_laplacian_threshold: 28.0`.
  - `enrich_existing_albums: true`, `max_retries: 5`, `request_delay_sec: 0.0`, `noise_policy: "separate_albums"` (`"separate_albums"` | `"skip"`).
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

---

## Güvenlik Kuralları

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

---

## Testler ve Sorun Giderme

### Çevrimdışı Test Paketi & CI

Projedeki tüm fazları kapsayan **111 birim ve entegrasyon testi** (`pytest`) Google hesabına veya canlı Gemini API anahtarına ihtiyaç duymadan tamamen çevrimdışı çalışır ve [.github/workflows/ci.yml](.github/workflows/ci.yml) üzerinden Python 3.11 & 3.13 ortamlarında otomatik doğrulanır:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Sık Karşılaşılan Durumlar

* **`python main.py ...` çalıştırıldığında `ModuleNotFoundError: No module named 'typer'`:** Global Python yerine sanal ortamı veya Windows'ta `.\gphotos.cmd` kısayolunu kullanın (`.\gphotos.cmd status`).
* **Google giriş ekranında "Bu tarayıcı veya uygulama güvenli olmayabilir" uyarısı:** `.\gphotos.cmd init-login --cdp` ile otomasyon bayrağı olmadan doğrudan masaüstü Chrome üzerinden bağlanın.
* **Gemini `402 RESOURCE_EXHAUSTED (Your prepayment credits are depleted)`:** Kullandığınız API anahtarı bakiyesi tükenmiş ön ödemeli bir Google Cloud/AI Studio projesine bağlıdır. Free Tier kotasını kullanmak için Google AI Studio'da faturalandırma bağlı olmayan yeni bir projeden API anahtarı oluşturup `.env` dosyasına kaydedin.
* **Free Tier RPM/RPD Sınırına Takılma:** Görsel analiz birincil modelde günlük 429 kotasına ulaşırsa otomatik `vision.fallback_model` (`gemma-4-31b-it`) devralır; embedding ve doğrulama çağrıları ise HTTP 429 `retryDelay` süresini otomatik bekler. İsterseniz `config.yaml` içinde `vision.request_delay_sec` değerini (ör. `2.0` veya `4.0`) artırarak istekler arasına sabit bekleme ekleyebilirsiniz.
* **Plan Önizlemede Hedef Albümü Beğenmediniz veya İnceleme Karesi Kaldı:** `.\gphotos.cmd preview --open` ile açılan arayüzden ilgili kartların hedef albümünü değiştirin, yeni albüm adını düzenleyin, istemediklerinizin işaretini kaldırıp **"Güncel plan.json İndir"** butonuna basın ve indirilen dosyayı `data/plan.json` üzerine kaydederek `.\gphotos.cmd execute --execute` çalıştırın.

---

## Lisans ve Atıflar

Bu proje [MIT Lisansı](LICENSE) altında açık kaynaklı olarak lisanslanmıştır.

* **Konum Veri Seti:** Çevrimdışı ters coğrafi kodlama önbelleği isteğe bağlı olarak [GeoNames](https://www.geonames.org/) (`cities15000.zip`) verilerini indirir (**CC BY 4.0** lisansı altında sunulmaktadır).
* **Algoritmik Referanslar:** Zaman/mekân tabanlı fotoğraf anı segmentasyonu Platt'ın *PhotoTOC* uyarlanabilir eşik yaklaşımından; parametresiz graf kümeleme ise Sarfraz vd. *FINCH* (*First Integer Neighbor Clustering Hierarchy*) algoritmasından esinlenmiştir.
