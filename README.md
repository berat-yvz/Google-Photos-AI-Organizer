# Google Photos AI Organizer

[![Offline CI Tests](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml/badge.svg)](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Dil / Language:** Türkçe | [English](README.en.md)

Google Photos Library API'nin mevcut kütüphanelere erişim kısıtlamalarını (31 Mart 2025 sonrası `photoslibrary.readonly` kapsamının kaldırılması) aşarak, Google Fotoğraflar kütüphanenizi **tarih/zaman odaklı değil, tamamen tematik ve kapsamlı çatı albümler** halinde düzenleyen modüler, kaldığı yerden devam edebilir (resumable), **%100 yerel-öncelikli ve ücretsiz katman dostu** Python otomasyon sistemi.

Sistem; **Patchright** (anti-bot sızıntısız kalıcı Chrome oturumu), Google Fotoğraflar'ın dahili **`batchexecute` RPC** protokolü, yerel **SQLite WAL** durum yönetimi, **çoklu-model ücretsiz kota yönlendiricisi (`gemini-3.5-flash-lite` + `gemma-4-31b-it`)**, **`gemini-embedding-001`**, **ABTT + CSLS + HDBSCAN/Agglomerative + Küme Tutarlılık Kilidi** ve **Etkileşimli Önizleme 2.0** katmanlarını birleştirir.

> **Düşük Donanım Dostu Tasarım:** Tüm yerel ön filtreler, kümeleme ve konum yayılımı yalnızca hafif `Pillow`, `NumPy` ve `scikit-learn` ile çalışır. GPU, PyTorch veya gigabaytlarca yerel ML ağırlığı gerektirmez; standart 4–8 GB RAM'li Windows, macOS ve Linux bilgisayarlarda akıcı çalışır.

---

## İçindekiler

- [Öne Çıkan Özellikler](#öne-çıkan-özellikler)
- [Sistem Mimarisi ve 4 Fazlı Boru Hattı](#sistem-mimarisi-ve-4-fazlı-boru-hattı)
- [Ücretsiz Kota & Model Yönlendirme Stratejisi](#ücretsiz-kota--model-yönlendirme-stratejisi)
- [Klasör ve Modül Yapısı](#klasör-ve-modül-yapısı)
- [SQLite WAL Veritabanı Şeması](#sqlite-wal-veritabanı-şeması)
- [Kurulum ve API Anahtarı Güvenliği](#kurulum-ve-api-anahtarı-güvenliği)
- [CLI Komut Referansı](#cli-komut-referansı)
- [Mevcut Albüm Denetimi ve Çatı Birleştirme (`audit-albums`)](#mevcut-albüm-denetimi-ve-çatı-birleştirme-audit-albums)
- [Yapılandırma (`config.yaml`)](#yapılandırma-configyaml)
- [Güvenlik Kuralları ve Korumalar](#güvenlik-kuralları-ve-korumalar)
- [Testler ve Sorun Giderme](#testler-ve-sorun-giderme)
- [Lisans](#lisans)

---

## Öne Çıkan Özellikler

1. **Tarih Odaklı Gruplama Yasak:** `"Ocak 2026"`, `"14 Mayıs"`, `"Yaz 2024"` gibi zamana dayalı yeni albümler asla üretilmez. Yalnızca içerik, mekan, etkinlik, proje, okul, seyahat, hobi ve sosyal çevre bağlamlarına göre gruplanır.
2. **Yaşayan Tematik vs Dondurulan Tarihli/Tekil Etkinlik Albüm Ayrımı (`is_thematic_eligible`):**
   - Başlığında tarih/yıl/dönem veya tekil etkinlik günü/haftası (`... Günü`, `... Haftası`, `... Hafta Sonu`) içeren eski albümler (`exclude_dated_existing_albums: true`) **dondurulmuş (salt-okunur)** işaretlenir; içine otomatik yeni fotoğraf eklenmez.
   - `"Doğum Günü"`, `"Anneler Günü"`, `"Babalar Günü"`, `"Sevgililer Günü"`, `"Mezuniyet Günü"`, `"Düğün Günü"`, `"Birthday"`, `"Wedding Day"` gibi evrensel kutlama temaları bu kuraldan istisna tutulur.
   - `Z5xsfc` zaman aralığı (`start_ts_ms` / `end_ts_ms`) üzerinden tespit edilen dar aralıklı eski etkinlik albümleri (`exclude_narrow_event_albums: true`, varsayılan: ≤ 4 gün aralık, ≥ 30 gün önce, ≥ 10 öğe) de otomatik dondurulur.
   - `allowlist_existing_albums` / `blocklist_existing_albums` ile tam kullanıcı kontrolü sağlanır; `--skip-in-albums` koruması dondurulmuş ve paylaşılan albümlerdeki fotoğrafları da kapsamaya devam eder.
   - Araç tarafından oluşturulan teknik gürültü albümleri (`Ekran Görüntüleri`, `Belgeler ve Fişler` vb.) semantik anı kataloğundan izole edilir.
3. **Sıfır-Token Gürültü Kalkanı 2.0:**
   - **Sunucu İndeksi (`EzkLib`):** Google Fotoğraflar'ın kendi sunucu tarafı arama indeksinden `"Screenshots"` ve `"Receipts"` sonuçlarını sıfır LLM kotasıyla çeker.
   - **Çok Dilli Dosya Adı Ön Filtresi:** Türkçe, İngilizce, Almanca, Fransızca, İspanyolca/Portekizce, İtalyanca, Felemenkçe ve Lehçe ekran görüntüsü/ekran kaydı adlarını anında ayırır.
   - **Ekran Oranı + UI Düzlük Ölçümü (`enable_screen_aspect_prefilter`):** WhatsApp/Telegram/Signal dosya adları (`IMG-*-WA*`, `photo_*`, `signal-*`) veya `.png` dosyalarında telefon ekran oranı (`2.04–2.42`) + GPS yokluğu + komşu piksel düzlük ölçümü (`compute_ui_flatness_ratio`) ile sohbet ekran görüntülerini yakalarken gerçek dokulu kamera fotoğraflarını korur.
   - **Kırpılmamış Keskinlik Filtresi:** `=w512-h512-no` (en-boy oranını koruyan ve video oynatma filigranı içermeyen) thumbnail'lerin iç %80 penceresi üzerinde Laplacian varyansıyla bulanık kareleri (`blur_laplacian_threshold: 28.0`) ayırır.
   - **6 Sınıflı Yardımcı Taksonomisi:** `screenshot`, `receipt_doc`, `slide_board`, `blurry`, `product_label` (*"Ürün ve Alışveriş Referansları"*) ve `meme_graphic` (*"İndirilen Görseller ve Afişler"*).
4. **Zaman-Komşusu Konum Mirası & Kronolojik Contact-Sheet:**
   - `scan` sırasında GPS/konum bilgisi eksik kareler ±60 dk / 2.000 m penceresindeki en yakın komşudan mekan adını ve eksik GPS koordinatlarını miras alır (`enable_temporal_geo_propagation`).
   - Faz 2'de bekleyen kareler çekim zamanına göre (`COALESCE(taken_at_ms, 0) ASC`) sıralanarak aynı etkinlikteki karelerin aynı 3×3 contact-sheet'e girmesi sağlanır; böylece komşu hücre bağlam sızıntısı azalır.
5. **ABTT + CSLS + HDBSCAN/Agglomerative + Küme Saflığı & Oturum Tutarlılığı:**
   - **ABTT (All-but-the-Top)** ortalama merkezleme ve baskın bileşen çıkarma ile embedding anizotropisini (koni sıkışmasını) giderir.
   - **CSLS (Cross-Domain Similarity Local Scaling)** (`2 * cos(p, a) - r_A(p) - r_P(a)`) ile çok konulu "torba/hub" albümlerin ilgisiz kareleri yutmasını önler.
   - **Kümeleme ve Tutarlılık Kilidi (`enable_cohesion_guard`):** `AgglomerativeClustering` veya yoğunluk tabanlı `--cluster-algo hdbscan` (`allow_single_cluster=True`) desteklenir. Büyük küme adaylarından aykırı üyeler kırpılır; iç tutarlılığı düşük dağınık kümeler yapay "torba albüm" açmak yerine `unassigned_review` havuzuna yönlendirilir.
   - **Mikro-Oturum Tutarlılığı (`apply_session_smoothing`):** Aynı **45 dk / 500 m** çekim penceresindeki fotoğrafların `>= %70`'i aynı tematik albüme gidiyorsa aradaki kararsız kareler o tematik albüme yumuşatılır.
6. **Etkileşimli Önizleme 2.0 & Sıfır Yıkıcı İşlem:**
   - [data/plan_preview.html](data/plan_preview.html) çevrimdışı tek dosyalık bir galeri üretir. Kullanıcı kartların işaretini kaldırabilir, kart veya grup bazında hedef albümü değiştirebilir, `unassigned_review` karelerini mevcut ya da `+ Yeni albüm oluştur...` ile yeni albüme atayabilir, yeni çatı albüm başlıklarını yeniden adlandırabilir ve güncellenmiş `plan.json` dosyasını dışa aktarabilir.
   - Sistem hiçbir koşulda fotoğraf silmez, arşivlemez, albümden çıkarmaz veya mevcut albümleri silmez.

---

## Sistem Mimarisi ve 4 Fazlı Boru Hattı

Kırılgan DOM kaydırma ve buton tıklama otomasyonu yerine, aktif Patchright Chrome sayfasının içinden `fetch(..., { credentials: 'include' })` ile doğrudan Google Fotoğraflar'ın `batchexecute` RPC uç noktası kullanılır.

```text
[0. Oturum Açma: init-login]
  Patchright (Gerçek Chrome Profili / CDP) ──► script[data-id="_gd"] -> SNlM0e & FdrFJe

[1. İndeksleme, Delta Senkron & Denetim: scan / sync-albums / audit-albums]
  (Salt-Okunur RPC: Z5xsfc, snAcKc, lcxiM, EWgK9e, EzkLib)
  ├── Artımlı (Delta) albüm senkronu: item_count, örnekler ve modified_ts_ms değişmeyenlerde snAcKc atlanır
  ├── Z5xsfc start_ts_ms/end_ts_ms ile dar aralıklı eski etkinlik albümleri otomatik dondurulur
  ├── Gürültü albümleri semantik örnekleme dışında tutulur; yaşayan tematik albümlerden 5'er örnek alınır
  ├── scan --resume imleciyle 500'lü sayfalarla tarar; EzkLib ile sunucu Screenshots/Receipts ipuçlarını alır
  └── =w512-h512-no thumbnail, 64-bit dHash burst grupları ve ±60dk konum mirası (geo propagation) kaydedilir

[2. Görsel Analiz: analyze]  (Sıfır-Token Kalkanı 2.0 + Çoklu-Model VLM)
  ├── Sıfır-token ön filtre: EzkLib sunucu ipucu + çok dilli dosya adı + ekran oranı/UI düzlük + Laplacian bulanıklık
  ├── Yalnızca yaşayan tematik (is_thematic_eligible=1, gürültü dışı) albümleri R1..R3 şeritleriyle zenginleştirir
  ├── Temsilcileri kronolojik sırayla 3x3 (A1..C3) contact-sheet ile analiz eder (429 kotada fallback_model'e geçer)
  ├── Güven < 0.65 veya eksik hücreleri tekil (MEDIA_RESOLUTION_LOW) yeniden doğrular
  └── Analiz sonuçlarını seri çekim (burst) kopyalarına ücretsiz miras bırakır

[3. Konsolidasyon & Etkileşimli Önizleme 2.0: plan / preview]
  ├── Hedef albüm centroid vektörlerini hesaplar (SQLite'ta önbelleklenir); canonical_album_map eşlemesini uygular
  ├── ABTT + CSLS ile mevcut albümlere eşleştirir; gri bölgedekileri Gemma 4 LLM Hakemine (14.400 RPD) doğrulatır
  ├── Kalanları Agglomerative veya HDBSCAN ile kümeler; Cohesion Guard ile yapay torba kümeleri eler
  ├── Gemma 4 ile Türkçe çatı başlıkları üretir; Tarih Yasağı + Mikro-Oturum Tutarlılığı (45 dk / 500 m) uygular
  └── data/plan.json + etkileşimli data/plan_preview.html (albüm taşıma/atama/yeniden adlandırma) üretir

[4. Uygulama: execute --execute]  (Allowlist Yazma RPC: OXvT9d, E1Cajb)
  ├── --execute olmadan tarayıcı açmaz ve değişiklik yapmaz
  ├── Dondurulmuş / engelli (is_thematic_eligible=0) veya paylaşılan albümlere yazmayı engeller
  ├── Yeni albümleri OXvT9d ile oluşturur (20.000 öğe sınırında otomatik böler)
  └── 250'şerli partiler + apply_with_bisection hata izolasyonu + jitter ile ekleyip checkpoint yazar
```

---

## Ücretsiz Kota & Model Yönlendirme Stratejisi

Google AI Studio ücretsiz katmanında günlük istek sınırlarını (`RPD`) aşmadan büyük kütüphaneleri işleyebilmek için görevler model ailelerine ayrılmıştır:

| Görev | Birincil Model | Otomatik Yedek / Not |
| :--- | :--- | :--- |
| **Görsel 3×3 Contact-Sheet & Tekil Analiz** | `gemini-3.5-flash-lite` | Günlük 429 kotası dolduğunda otomatik `vision.fallback_model` (`gemma-4-31b-it` multimodal) devralır; `response_schema` desteklemeyen uçlarda JSON şemasını prompt'a gömer. |
| **Sınırda Eşleşme Hakemi (`Borderline Judge`) & Küme İsimlendirme** | `gemma-4-31b-it` (`vision.text_model`) | AI Studio ücretsiz katmanda **14.400 RPD** sunar; `gemini-3.5-flash-lite` kotasını harcamaz. Hata/eksik durumunda `vision.model` yedeğine düşer. |
| **Semantik Vektör (Embedding)** | `gemini-embedding-001` | SQLite `embedding_blob` ve `centroid_blob` içinde önbelleklenir; tekrar planlamada 0 çağrı yapar. |

---

## Klasör ve Modül Yapısı

```text
Google-Photos-AI-Organizer/
├── main.py                      # Merkezi Typer + Rich CLI giriş noktası
├── gphotos.cmd                  # Windows için .venv Python kısayol çalıştırıcısı
├── config.yaml                  # Model, dil, ön filtre, ABTT/CSLS, HDBSCAN, cohesion ve oturum ayarları
├── pyproject.toml               # Pytest yapılandırması (asyncio fixture loop scope)
├── LICENSE                      # MIT Lisansı
├── .github/workflows/ci.yml     # Python 3.11 & 3.13 çevrimdışı GitHub Actions CI iş akışı
├── requirements.txt             # Hafif bağımlılıklar (patchright, google-genai, scikit-learn, pillow, numpy, vb.)
├── .env.example                 # GEMINI_API_KEY şablonu (gerçek anahtar .env içinde tutulur)
├── .gitignore                   # .venv/, data/, .env ve önbellekleri hariç tutar
├── src/
│   ├── __init__.py
│   ├── config.py                # Pydantic tabanlı config.yaml doğrulayıcı
│   ├── database.py              # SQLite WAL bağlantı, şema göçleri, konum mirası ve CRUD/checkpoint katmanı
│   ├── models.py                # RPC, Gemini Structured Output (Vision, Judge) ve PlanDocument modelleri
│   ├── safety.py                # Sert RPC allowlist, tarih/tekil etkinlik yasağı ve albüm uygunluk denetçisi
│   ├── gphotos_rpc.py           # Sayfa içi batchexecute RPC istemcisi (EzkLib arama dahil) + bisection izolasyonu
│   ├── contact_sheet.py         # =w512-h512-no URL, dHash burst, Laplacian keskinlik, UI düzlük, A1..C3 & R1..R3
│   ├── auth_and_scraper.py      # Faz 1: Kalıcı Chrome/CDP oturumu, modified_ts_ms delta senkronu, scan --resume
│   ├── vision_analyzer.py       # Faz 2: Sıfır-token kalkanı 2.0, albüm zenginleştirme, VLM + fallback yönlendirici
│   ├── cluster_planner.py       # Faz 3: ABTT+CSLS, Gemma 4 hakem, HDBSCAN/Agglomerative, cohesion guard, smoothing
│   ├── preview_report.py        # Faz 3b: Çevrimdışı etkileşimli HTML Önizleme 2.0 (plan_preview.html)
│   ├── album_auditor.py         # Çevrimdışı mevcut albüm denetimi & parçalanma (sprawl) YAML önericisi
│   └── executor.py              # Faz 4: --execute kilitli, uygunluk korumalı, checkpoint destekli yürütücü
├── tests/                       # Çevrimdışı pytest test paketi (75 test, 13 dosya)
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
    ├── plan.json                # Faz 3'te üretilen onaylanacak aksiyon planı
    ├── plan_preview.html        # Etkileşimli Önizleme 2.0 galerisi
    ├── logs/                    # Faz 4 çalışma günlükleri (execute_*.log)
    ├── .browser_profile/        # Patchright kalıcı Chrome profili
    └── .cache/
        ├── thumbnails/          # =w512-h512-no fotoğraf thumbnail önbelleği
        ├── album_samples/       # Mevcut albümlerin 5'er örnek thumbnail'i
        └── contact_sheets/      # Geçici A1..C3 ve R1..R3 analiz ızgaraları
```

---

## SQLite WAL Veritabanı Şeması

`data/organizer.db` veritabanı `PRAGMA journal_mode=WAL;` ile çalışır ve otomatik şema göçleriyle güncel tutulan 6 tablodan oluşur:

* **`albums`**: Mevcut ve araç tarafından oluşturulan albümler (`album_media_key`, `title`, `url`, `item_count`, `is_shared`, `is_thematic_eligible`, `auth_key`, `source`, `description_enriched`, `centroid_blob`, `start_ts_ms`, `end_ts_ms`, `modified_ts_ms`). Başlık değiştiğinde `centroid_blob` sıfırlanır.
* **`album_photos`**: Tüm albümlerdeki öğelerin `dedup_key` indeksi ve yaşayan tematik albümler için albüm başına seçilen en fazla 5 örnek (`is_sample`, `sample_thumb_path`).
* **`photos`**: Taranan kütüphane öğeleri (`media_key` ve `dedup_key` ayrı sütunlarda; `thumb_path`, `phash`, `burst_group_id`, `is_burst_rep`, `file_name`, `description`, `location_name`, `taken_at_ms`, `geo_lat`, `geo_lon`, `res_width`, `res_height`, `in_existing_album`, `server_noise_hint`, `status`). Yeniden taramalarda `analyzed` / `planned` / `organized` durumları korunur.
* **`vision_analyses`**: Faz 2 görsel analiz çıktıları (`visual_summary`, `theme`, `tags_json`, `suggested_album`, `matched_existing_album`, `is_noise`, `noise_type`, `confidence`, `embedding_blob`, `model_used`).
* **`plan_actions`**: Faz 3'ün ürettiği ve Faz 4'ün adım adım `completed` / `failed` olarak işaretlediği aksiyon ve çalışma geçmişi kayıtları (`plan_run_id`, `executed_at`).
* **`scan_state`**: Son tarama/senkronizasyon zamanı ve kaldığı yerden devam eden `library_scan_cursor:<source>` imleci.

> **Neden hem `media_key` hem `dedup_key`?** Google Fotoğraflar'da aynı fotoğrafın ana kütüphanedeki `media_key` değeri ile bir albüm içindeki `album_item_media_key` değeri farklıdır; iki tarafı birbirine bağlayan tekil kimlik `dedup_key`'dir. Albüme ekleme (`E1Cajb`) çağrısı ise kütüphane `media_key`'ini bekler.

---

## Kurulum ve API Anahtarı Güvenliği

### 1. Sistem Gereksinimleri
* **Python 3.11+** (**Python 3.13** önerilir)
* **Google Chrome** (masaüstü sürümü)
* **Ücretsiz Gemini API Anahtarı** (Google AI Studio)

### 2. Sanal Ortam ve Paketler

#### Windows (PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```
> İpucu: Windows'ta ortamı her seferinde aktive etmemek için tüm komutları doğrudan `.\gphotos.cmd ...` ile çalıştırabilirsiniz.

#### macOS / Linux (Bash / Zsh)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```
> macOS/Linux'ta `.\gphotos.cmd` yerine sanal ortam aktifken `python main.py ...` komutunu kullanın.

### 3. Gemini API Anahtarı (`.env`)

* Anahtarınızı **kesinlikle `.env.example` dosyasına yazmayın veya commit etmeyin**; uygulama anahtarı `.gitignore` altındaki **`.env`** dosyasından (veya `~/.env`) okur.
* Ücretsiz katmanlı (faturalandırmaya bağlı olmayan) bir anahtarı Google AI Studio'dan alın: `https://aistudio.google.com/apikey`
* Anahtarı ekrana yazdırmadan güvenli biçimde `.env` dosyasına kaydetmek için:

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

## CLI Komut Referansı

| Komut | Açıklama | Önemli Seçenekler |
| :--- | :--- | :--- |
| `init-login` | Görünür Chrome penceresinde Google Fotoğraflar oturumunu bir kez açar ve `WIZ_global_data` tokenlarını doğrular. | `--cdp`, `--cdp-url`, `--config` |
| `sync-albums` | Kütüphaneyi taramadan yalnızca mevcut albümleri delta kontrollü senkronize eder, silinen/değişen başlıkları ve tematik uygunluğu günceller. | `--force-full`, `--config` |
| `audit-albums` | Yerel DB'deki albümleri çevrimdışı denetler; dondurulan albümleri, gürültü hedeflerini ve örtüşen/parçalanmış albüm gruplarını raporlar. | `--config` |
| `scan` | Faz 1: Mevcut albümleri delta senkronize eder, kütüphaneyi RPC ile tarar, `EzkLib` sunucu gürültü ipuçlarını çeker, `=w512-h512-no` thumbnail + konum mirası + dHash burst çıkarır. | `--limit / -n` (vars. 200), `--resume`, `--reset-cursor`, `--skip-in-albums / --no-skip-in-albums`, `--skip-album-sync`, `--force-full-album-sync` |
| `analyze` | Faz 2: Sıfır-token kalkanı 2.0 + albüm zenginleştirme + kronolojik contact-sheet ve tekil doğrulamayla görselleri analiz eder. | `--limit / -n`, `--batch-size` (vars. 9), `--mode` (`contact_sheet` / `multi_image`), `--skip-in-albums / --no-skip-in-albums`, `--enrich-albums / --no-enrich-albums` |
| `plan` | Faz 3: ABTT+CSLS, Gemma 4 hakem, `Agglomerative`/`HDBSCAN`, cohesion guard ve oturum tutarlılığı ile `plan.json` + `plan_preview.html` üretir (Dry-Run). | `--min-album-size`, `--merge-min-similarity`, `--cluster-algo` (`agglomerative` / `hdbscan`), `--abtt / --no-abtt`, `--judge / --no-judge`, `--session-smoothing / --no-session-smoothing`, `--skip-in-albums / --no-skip-in-albums`, `--output / -o` |
| `preview` | Mevcut `plan.json` dosyasından çevrimdışı etkileşimli Önizleme 2.0 galerisini (`plan_preview.html`) üretir veya tarayıcıda açar. | `--plan`, `--output / -o`, `--open`, `--config` |
| `execute` | Faz 4: `plan.json` aksiyonlarını önizler veya `--execute` verildiğinde Google Fotoğraflar'da uygular. | `--plan`, `--execute`, `--limit-actions` |
| `status` | Yaşayan/dondurulan albüm sayıları, tarama imleci durumu, boru hattı metrikleri ve son plan geçmişini özetler. | `--config` |

### Örnek Uçtan Uca Çalıştırma Akışı

```powershell
# 0. İlk oturum (tek seferlik)
.\gphotos.cmd init-login

# 0.5 (Önerilen) Mevcut albümleri senkronize et ve parçalanmış/dondurulmuş albümleri denetle
.\gphotos.cmd sync-albums
.\gphotos.cmd audit-albums

# 1. Sıradaki 200 yeni fotoğrafı kaldığı sayfadan tara
.\gphotos.cmd scan --limit 200 --resume

# 2. Sıfır-token ön filtreler + Gemini Vision / Gemma 4 fallback ile görselleri analiz et
.\gphotos.cmd analyze

# 3. Kümeleme + ABTT/CSLS + Hakem + Cohesion Guard + Oturum Tutarlılığı ile Dry-Run plan üret
.\gphotos.cmd plan
# Alternatif olarak yoğunluk tabanlı HDBSCAN ile plan üretmek için:
.\gphotos.cmd plan --cluster-algo hdbscan

# 3.5 Etkileşimli Önizleme 2.0 galerisini aç (kart/grup taşı, başlık düzenle, güncel plan.json indir)
.\gphotos.cmd preview --open

# 4. Önce plan önizlemesini gör, onaylıyorsan --execute ile uygula
.\gphotos.cmd execute
.\gphotos.cmd execute --execute

# Anlık durum ve plan geçmişi kontrolü
.\gphotos.cmd status
```

---

## Mevcut Albüm Denetimi ve Çatı Birleştirme (`audit-albums`)

Birçok Google Fotoğraflar kütüphanesinde aynı tema için zamanla birden fazla albüm açılmış olur (ör. `"Viyana Seçmeler"` ve `"viyana vlog"`, ya da `"Bosna Hersek Gezisi"` ve `"Bosnia🇧🇦"`).

`audit-albums` komutu API anahtarı veya tarayıcı açmadan yerel SQLite veritabanınızı tarar; dondurulan albümleri nedenleriyle listeler, başlık ve ABTT vektör örtüşmesine göre parçalanmış albüm gruplarını bulur ve [config.yaml](config.yaml) dosyanıza ekleyebileceğiniz hazır bir YAML bloğu önerir:

```yaml
albums:
  blocklist_existing_albums:
    - "viyana vlog"
  canonical_album_map:
    "viyana vlog": "Viyana Seçmeler"
```

* `blocklist_existing_albums`: Eski/ikincil albüme doğrudan yeni fotoğraf eklenmesini durdurur.
* `canonical_album_map`: Vision veya kümeleme aşamasında ikincil başlığa yönelen tüm kareleri otomatik olarak ana çatı albüme (`"Viyana Seçmeler"`) birleştirir.

---

## Yapılandırma (`config.yaml`)

Tüm davranış eşikleri [config.yaml](config.yaml) üzerinden kod değiştirmeden ayarlanabilir:

* **`browser`**:
  - `profile_dir`, `channel: "chrome"`, `headless: false`, `cdp_url`, `rpc_timeout_ms: 60000`, `thumbnail_concurrency: 8`, `thumbnail_size_param: "w512-h512-no"`.
* **`scan`**:
  - `library_source: "library"` (`"library"` | `"archive"` | `"both"`), `page_size: 500`, `skip_in_albums: true`, `album_sample_count: 5`, `burst_hamming_threshold: 5`.
  - `enable_server_noise_index: true`, `server_noise_max_pages: 6`.
  - `enable_temporal_geo_propagation: true`, `geo_propagation_max_gap_minutes: 60`, `geo_propagation_max_distance_meters: 2000.0`.
* **`albums`**:
  - `allow_shared_album_writes: false`, `exclude_dated_existing_albums: true`, `allowlist_existing_albums: []`, `blocklist_existing_albums: []`.
  - `exclude_narrow_event_albums: true`, `narrow_event_max_span_days: 4.0`, `narrow_event_min_age_days: 30.0`, `narrow_event_min_items: 10`.
  - `canonical_album_map: {}`, `album_item_limit: 20000`, `write_batch_size: 250`.
* **`vision`**:
  - `language: "tr"` (`"tr"` | `"en"`, üretilen albüm başlıkları, gürültü albümleri ve LLM sistem talimatlarının dili).
  - `model: "gemini-3.5-flash-lite"`, `fallback_model: "gemma-4-31b-it"`, `text_model: "gemma-4-31b-it"`, `embedding_model: "gemini-embedding-001"`.
  - `mode: "contact_sheet"`, `grid_rows: 3`, `grid_cols: 3`, `contact_sheet_resolution: "HIGH"`, `single_image_resolution: "LOW"`, `low_confidence_threshold: 0.65`, `skip_in_albums: true`.
  - `enable_filename_prefilter: true`, `enable_screen_aspect_prefilter: true`, `screen_aspect_ui_flatness_threshold: 0.22`, `enable_blur_prefilter: true`, `blur_laplacian_threshold: 28.0`.
  - `enrich_existing_albums: true`, `max_retries: 5`, `request_delay_sec: 0.0`, `noise_policy: "separate_albums"` (`"separate_albums"` | `"skip"`).
* **`clustering`**:
  - `algorithm: "agglomerative"` (`"agglomerative"` | `"hdbscan"`), `hdbscan_min_cluster_size: 5`, `hdbscan_min_samples: 3`.
  - `min_album_size: 35`, `existing_album_min_similarity: 0.89`, `merge_min_similarity: 0.86`.
  - `enable_cohesion_guard: true`, `min_cluster_cohesion_abtt: 0.32`, `min_cluster_cohesion_raw: 0.78`, `min_member_centroid_sim_abtt: 0.18`, `min_member_centroid_sim_raw: 0.72`.
  - `enable_abtt_csls: true`, `abtt_top_components: 1`, `abtt_min_samples: 12`, `csls_k_albums: 5`, `csls_k_photos: 10`, `csls_auto_match_threshold: 0.16`, `csls_vision_confirm_threshold: 0.06`, `csls_borderline_threshold: 0.04`, `abtt_cluster_min_similarity: 0.25`.
  - `enable_borderline_judge: true`, `borderline_judge_batch_size: 25`.
  - `enable_session_smoothing: true`, `session_max_gap_minutes: 45`, `session_max_distance_meters: 500.0`, `session_min_size: 3`, `session_majority_ratio: 0.70`.
* **`paths`**:
  - `db_path`, `thumbnails_dir`, `album_samples_dir`, `contact_sheets_dir`, `plan_path`, `plan_preview_path`, `logs_dir`.

---

## Güvenlik Kuralları ve Korumalar

Tüm kritik korumalar [src/safety.py](src/safety.py) içinde kod seviyesinde zorunlu tutulur:

### 1. Sıkı RPC İzin Listesi (Allowlist)

| Kategori | RPC ID | Durum |
| :--- | :--- | :--- |
| Okuma (İzinli) | `lcxiM`, `EzkLib`, `EWgK9e`, `Z5xsfc`, `snAcKc` | Her zaman izinli |
| Yazma (İzinli) | `OXvT9d` (Yeni albüm), `E1Cajb` (Albüme ekle) | Yalnızca `execute --execute` modunda |
| Paylaşılan Albüm Yazma | `laUYf` | Varsayılan olarak **kapalı** (`allow_shared_album_writes: false`) |
| Yıkıcı / Değiştirici | `XwAOJf` (Çöp), `ycV3Nd` / `LjmOue` (Albümden çıkar), `w7TP3c` (Arşiv), `StLnCe` / `Pp2Xxe` (Kilitli klasör), `EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd` | **Kalıcı olarak engelli (`SafetyViolationError`)** |

### 2. Tarih/Etkinlik Yasağı & Mevcut Albüm Uygunluk Koruması

* `validate_thematic_album_title`: Türkçe ve İngilizce ay isimleri (`Ocak..Aralık`, `January..December`), yıllar (`1990–2039`), sayısal tarihler (`14.05.2024`, `2025-07`), çeyrek yıl (`Q2 2025`), dönemsel ifadeler (`Yaz 2024`, `Geçen Yıl`, `Bahar Anıları`) ve kutlama istisnaları dışındaki tekil etkinlik günü/haftası başlıkları (`... Günü`, `... Haftası`, `... Hafta Sonu`, `Summer Day`, `Weekend Trip`) hem planlama hem uygulama aşamasında engellenir.
* `is_existing_album_eligible` + Faz 4 `SafetyViolationError` kilidi: Dondurulmuş (`is_thematic_eligible = 0`), dar zaman aralıklı eski etkinlik (`exclude_narrow_event_albums`) veya `blocklist_existing_albums` içindeki mevcut albümlere eski bir `plan.json` ile dahi yazma girişimi uygulama aşamasında durdurulur.

---

## Testler ve Sorun Giderme

### Çevrimdışı Test Paketi & CI

Projedeki tüm fazları kapsayan **78 birim ve entegrasyon testi** (`pytest`) Google hesabına veya canlı Gemini API anahtarına ihtiyaç duymadan tamamen çevrimdışı çalışır ve [.github/workflows/ci.yml](.github/workflows/ci.yml) üzerinden Python 3.11 & 3.13 ortamlarında otomatik doğrulanır:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Sık Karşılaşılan Durumlar

* **`python main.py ...` çalıştırıldığında `ModuleNotFoundError: No module named 'typer'`:** Global Python yerine sanal ortamı veya Windows'ta `.\gphotos.cmd` sarmalayıcısını kullanın (`.\gphotos.cmd status`).
* **Google giriş ekranında "Bu tarayıcı veya uygulama güvenli olmayabilir" uyarısı:** `.\gphotos.cmd init-login --cdp` ile otomasyon bayrağı olmadan doğrudan masaüstü Chrome üzerinden bağlanın.
* **Gemini `402 RESOURCE_EXHAUSTED (Your prepayment credits are depleted)`:** Kullandığınız API anahtarı bakiyesi tükenmiş ön ödemeli bir Google Cloud/AI Studio projesine bağlıdır. Ücretsiz katman (Free Tier) kotası kullanmak için Google AI Studio'da faturalandırma bağlı olmayan yeni bir projeden API anahtarı oluşturup `.env` dosyasına kaydedin.
* **Ücretsiz Katman RPM/RPD Sınırına Takılma:** Görsel analiz birincil modelde günlük 429 kotasına ulaşırsa otomatik `vision.fallback_model` (`gemma-4-31b-it`) devralır; embedding ve hakem çağrıları ise HTTP 429 `retryDelay` süresini otomatik bekler. İsterseniz `config.yaml` içinde `vision.request_delay_sec` değerini (ör. `2.0` veya `4.0`) artırarak istekler arasına sabit bekleme ekleyebilirsiniz.
* **Plan Önizlemede Hedef Albümü Beğenmediniz veya İnceleme Karesi Kaldı:** `.\gphotos.cmd preview --open` ile açılan galeriden ilgili kartların hedef albümünü değiştirin, yeni albüm adını düzenleyin, istemediklerinizin işaretini kaldırıp **"Güncel plan.json İndir"** butonuna basın ve indirilen dosyayı `data/plan.json` üzerine kaydederek `.\gphotos.cmd execute --execute` çalıştırın.

---

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında açık kaynaklı olarak lisanslanmıştır.
