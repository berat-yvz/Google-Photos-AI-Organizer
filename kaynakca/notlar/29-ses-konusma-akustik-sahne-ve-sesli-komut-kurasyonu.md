# Ses, Konuşma, Akustik Sahne Tanıma ve Sesli Komut Kürasyonu

Bu doküman, **Google-Photos-AI-Organizer** projesinin mevcut görsel/zaman-mekân analiz hattını (`config.yaml` içindeki `skip_videos: true`, `src/db_schema.py` içindeki `is_video` / `video_duration_ms` alanları ve `src/preview_report.py` yerel web arayüzü) **işitsel istihbarat (audio intelligence)** ve **eller serbest sesli etkileşim (hands-free voice UI)** katmanlarıyla genişletmek için akademik literatürü ve güncel yerel çıkarım (local inference) araçlarını derler.

Amaç üç temel problemi yerel, gizlilik odaklı (local-first) ve düşük maliyetli biçimde çözmektir:
1. **Kişisel video kliplerde konuşma indeksleme (Local ASR + VAD):** Videolardaki Türkçe/İngilizce konuşmaları halüsinasyonsuz transkribe ederek albüm kümeleme ve arama için metin sinyali üretmek.
2. **Çevresel akustik sahne sınıflandırması (AudioSet / PANNs / AST / CLAP):** Görsel olarak belirsiz sahneleri (konser vs. kalabalık sokak, doğum günü pastası vs. "İyi ki Doğdun" şarkısı, sahil fotoğrafı vs. dalga sesi) ses iziyle doğrulamak.
3. **Sesli not ekleme ve sesli komutla eller serbest triyaj (Voice-Note & Voice-Command Triage):** `src/preview_report.py` ve `src/templates/preview.js` üzerindeki inceleme/onay sürecini mikrofon üzerinden sesli notlarla zenginleştirmek ve klavye/fare gerektirmeden yönetmek.

---

## 1. Yerel Otomatik Konuşma Tanıma (Local ASR) ve Silero VAD Ön Filtreleme

Kişisel Google Photos video klipleri (genellikle 3–60 saniye arası, rüzgar/kalabalık gürültülü, çok dilli TR/EN veya sessiz sahneler içeren kayıtlar), bulut API maliyetine girmeden yerel CPU/GPU üzerinde işlenmelidir.

### 1.1. Yerel ASR Motorlarının Karşılaştırması

| Motor / Model | Mimari & Runtime | Türkçe (TR) Desteği | Çok Dilli Doğruluk (WER) | Hız / Gecikme (CPU & GPU) | Bellek / Boyut | Temel Güçlü & Zayıf Yönler |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- |
| **`faster-whisper`** (SYSTRAN) | Whisper + CTranslate2 (FP16 / INT8) | **Tam (99+ dil)** | `large-v3`: Common Voice `tr` **%12.04** (LID ile); `small` EN ~%2.5–3.4 WER | 13 dk ses (RTX 3070 Ti): `large-v2` FP16 **1m03s**, `batch_size=8` INT8 **16s**. CPU (i7-12700K, `small` INT8): **1m42s** (`batch_size=8`: **51s**) | `small` INT8: ~1.48 GB RAM; `large-v2` INT8: ~2.9 GB VRAM | Toplu video indeksleme için en dengeli hız/doğruluk oranı; yerleşik `vad_filter=True` (Silero VAD) desteği. |
| **`whisper.cpp`** (ggml-org) | Saf C/C++ (GGML/GGUF, AVX, Metal/CoreML) | **Tam (99+ dil)** | `faster-whisper` ile aynı OpenAI Whisper ağırlıkları (aynı WER) | CPU (i7-12700K, `small` FP32): **2m05s** (OpenVINO: **1m45s**); GPU Flash Attention `large-v2`: **1m05s** | `small` FP32: ~1.05 GB RAM; `base.en` ~142 MB | Python/PyTorch bağımlılığı yok; düşük RAM ayak izi; `--vad --vad-model` ile yerel Silero VAD entegrasyonu. |
| **`SenseVoice`** (Alibaba FunAudioLLM) | `SenseVoice-Small`: Non-Autoregressive (SAN-M); `Large`: AED | **`Small`: Yok** (zh, yue, en, ja, ko); **`Large`: Var (50+ dil)** | `SenseVoice-Large` Common Voice `tr`: **%11.09** (LID ile). `Small` EN LibriSpeech clean: %3.15 | `SenseVoice-Small` (A800): 10s ses **70ms** (`Whisper-Small`: 518ms, `Large-V3`: 1281ms). CPU 8-thread: **~20× gerçek zaman** | `Small`: ~449 MB (FP16) / 234M param | `Small` ultra hızlı ve **Duygu (SER) + Ses Olayı (AED)** etiketleri üretir, ancak açık kaynaklı `Small` checkpoint'i **Türkçe desteklemez**. |
| **`Moonshine`** (Useful Sensors) | Değişken uzunluklu Encoder-Decoder + RoPE (30s zero-padding yok) | **Yok** (EN, ES, ZH, JA, KO, AR, DE, VI, TL, UK) | `Medium Streaming` (245M): Open ASR ort. **%6.65** WER (`Whisper large-v3`: %7.44); `Tiny` (26M): LibriSpeech clean %4.52 | MacBook Pro: `Tiny Streaming` **34ms**, `Medium Streaming` **107ms** (`Whisper large-v3`: 11,286ms). CPU RTF ~0.136 (`tiny`) | `Tiny`: 26M–34M param (~40–58 MB); `Medium`: 245M | Kısa (1–10s) canlı sesli komutlarda 5×–35× daha az hesaplama; ancak **Türkçe model yok** ve 30s üstü kayıtlarda chunking gerekir. |

> [!IMPORTANT]
> **Türkçe Video İndeksleme Kararı:** Kişisel arşivimiz ağırlıklı olarak Türkçe ve İngilizce (`config.yaml` -> `vision.language: "tr"`) içerdiğinden, açık kaynaklı `SenseVoiceSmall` ve `Moonshine` modelleri Türkçe video transkripsiyonu için uygun değildir. Video arşivinin arka planda toplu (batch) işlenmesi için **`faster-whisper` (`small` veya `large-v3-turbo`, `compute_type="int8"`)** en verimli ve doğru seçenektir.

### 1.2. Silero VAD Ön Filtreleme ve Whisper Halüsinasyonlarının Önlenmesi

Kişisel videolarda sıkça rastlanan rüzgar, müzik, sessizlik veya arka plan uğultusu, Whisper decoder'ının boşlukları uydurma metinlerle (*"İzlediğiniz için teşekkürler"*, *"Altyazı M.K."*, tekrar döngüleri) doldurmasına yol açar.

- **Silero VAD (`snakers4/silero-vad`):** ~2 MB boyutunda (JIT/ONNX), 8 kHz ve 16 kHz örnekleme destekli, 6000+ dil üzerinde eğitilmiş ve tek CPU çekirdeğinde 30 ms'lik bir pencereyi **< 1 ms** sürede işleyen bir ses etkinliği algılayıcıdır.
- **Ölçülen Etki:**
  - Barański et al. (2025) çalışmasında sessizlikle doldurulmuş konuşma kayıtlarında yalnızca **Silero VAD** kullanımı WER'i **%104.8'den %8.0'a**, tekrar kırıcı (delooping) ve yasaklı kalıp filtresiyle birlikte **%6.5'e** düşürmüştür.
  - 500 boş/sessiz klip üzerinde yapılan deneysel testte: varsayılan Whisper ayarları **74 halüsinasyon** üretirken, `vad_filter=True` bunu **5'e**, `no_speech_prob > 0.6` ve kısa kalıp kara listesi (`BLOCKLIST`) eklenmesi ise **0'a** indirmiştir (gerçek kısa yanıtlardaki kaçırma oranını düşürmek için VAD eşiği `0.5` yerine `0.35` olarak ayarlanabilmektedir).
- **Önerilen 3 Katmanlı Savunma Hattı:**
  1. **Ön Filtre (VAD):** `faster-whisper` içinde `vad_filter=True` ve `vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 400}` kullanımı. (Not: Hoparlörden çalınan boğuk sesler için VAD çok az segment dönerse, otomatik olarak VAD'sız veya daha düşük eşikli `0.35` geri dönüş mekanizması eklenebilir.)
  2. **Decoder Koruması:** `condition_on_previous_text=False` parametresiyle bir segmentteki halüsinasyonun sonraki 30 saniyelik pencereye sıçraması engellenir.
  3. **Son Filtre (Post-Filter):** `no_speech_prob > 0.6` olan ve 1.5 saniyeden kısa olup bilinen altyazı/kapanış kalıplarına uyan segmentlerin elenmesi.

---

## 2. Çevresel Akustik Sahne Sınıflandırması (Acoustic Scene Classification)

Görsel modeller (ör. `gemini-3.5-flash-lite` veya kontakt sayfa kareleri) tek bir karede "kalabalık bir oda" ile "doğum günü kutlaması"nı ya da "gece sahnesi" ile "canlı rock konseri"ni ayırt etmekte zorlanabilir. Videonun ses izi, sahnenin semantik doğasını kesinleştiren güçlü bir ikinci modalitedir.

### 2.1. Temel Modeller ve AudioSet Benchmarkları

| Model / Veri Seti | Yaklaşım / Mimari | AudioSet mAP (Full) | Sıfır-Atış (Zero-Shot) Yeteneği | Diğer Benchmarklar | Proje Kullanım Senaryosu |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **AudioSet** (Gemmeke et al., ICASSP 2017) | 632 sınıflı hiyerarşik ontoloji (527 değerlendirme sınıfı), 2.08M 10s YouTube klibi | Google Baseline: `0.314` | — | — | Standart ses olayı taksonomisi (`Music`, `Applause`, `Cheering`, `Ocean`, `Bark`, `Singing`). |
| **PANNs (`CNN14` / `Wavegram-Logmel-CNN`)** (Kong et al., TASLP 2020) | CNN + Log-Mel Spektrogram / Dalga Formu | **`0.439`** (Balanced: `0.278`) | Yok (527 sabit AudioSet sınıfı) | 6 ses örüntü tanıma görevinde transfer öğrenme | Çok hızlı CPU/GPU çıkarımı; sabit 527 sınıf (`Applause`, `Crowd`, `Waterfall`, `Dog`) için hafif etiketleyici. |
| **AST (Audio Spectrogram Transformer)** (Gong et al., Interspeech 2021) | Convolution-free saf Self-Attention (ImageNet ViT transferi) | **`0.459`** (tekil WA) / **`0.485`** (6-model ensemble) | Yok (kapalı küme ince ayar) | ESC-50: **%95.6**, Speech Commands V2: **%98.1** | Yüksek doğruluklu kapalı küme ses olayı sınıflandırması. |
| **CLAP** (Microsoft 2022 / LAION-CLAP ICASSP 2023) | Çift Kodlayıcı (HTSAT ses + RoBERTa metin) + Kontrastlı Öğrenme (LAION-Audio-630K) | `~0.463` (ses etiketleme) | **Var (Doğal dil sorgusu ile)** | LAION-CLAP Zero-Shot: ESC-50 **%91.0**, UrbanSound8K **%77.0**, VGGSound **%46.2** | **En Esnek Seçenek:** Önceden tanımlı sınıf listesine bağlı kalmadan doğrudan albüm teması/metni ile ses eşleştirme. |

### 2.2. Kişisel Fotoğraf/Video Arşivi İçin Akustik Doğrulama Akışı

CLAP'ın **zero-shot (sıfır-atış)** metin-ses eşleştirme yeteneği, projemizdeki mevcut albüm ve aktivite etiketleme (`vision_analyses.activity_label`, `primary_domain`) yapısıyla doğrudan örtüşür:
1. **Olay Doğrulama (Event Verification):** Görsel analiz `concert` veya `birthday` şüphesi taşıdığında, videodan `ffmpeg` ile çıkarılan 10 saniyelik 48 kHz mono ses kesiti CLAP ses kodlayıcısından geçirilir.
2. **Anlamsal Prompt Havuzu (Acoustic Prompts):**
   - Konser / Festival: `"live concert music with cheering crowd and applause"`
   - Doğum Günü: `"people singing happy birthday song and clapping"`
   - Doğa / Sahil: `"ocean waves crashing on the beach and wind"`
   - Spor Müsabakası: `"stadium crowd cheering, referee whistle, sports game"`
   - Evcil Hayvan: `"dog barking playfully"` / `"cat purring and meowing"`
3. **Gürültü / Sessizlik Elemesi:** PANNs veya CLAP çıktısı yalnızca `"silence"`, `"white noise"` veya `"pocket rustle"` yüksek skor verirse video albüm önerisinde düşük öncelikli işaretlenir.

---

## 3. Sesli Not Ekleme ve Yerel Web Arayüzünde Eller Serbest Triyaj

Mevcut `src/preview_report.py` yerel bir `ThreadingHTTPServer` (`127.0.0.1`) ayağa kaldırır ve `src/templates/preview.js` üzerinden kullanıcıya klavye kısayolları (`ArrowLeft`/`ArrowRight`, `Space` ile `it.included` aç/kapa, `Ctrl+Z` ile `undoLastAction()`, `/` ile arama) sunar. Bu yapıya sesli etkileşim iki modda eklenebilir.

### 3.1. Tarayıcı Web Speech API vs. Yerel Whisper (HTTP / WebSocket)

| Kriter | Tarayıcı `Web Speech API` (`SpeechRecognition`) | Yerel Whisper (`MediaRecorder` + HTTP `POST`) | Yerel Whisper (`AudioWorklet` + WebSocket) |
| :--- | :--- | :--- | :--- |
| **Gizlilik & Çevrimdışı Çalışma** | **Zayıf:** Varsayılan mod sesi tarayıcı üreticisinin bulut sunucusuna gönderir; internetsiz çalışmaz (`e.error === 'network'`). *(Chrome 139+ / Edge 150+ `processLocally = true` yerel paket ister.)* | **Tam Yerel (%100 Gizli):** Ses yalnızca `127.0.0.1` üzerindeki Python sunucusuna gider; tamamen çevrimdışı çalışır. | **Tam Yerel (%100 Gizli):** Ses akışı yalnızca yerel loopback soketinden geçer. |
| **Tarayıcı Uyumluluğu** | Chrome/Edge destekler, Safari önekli (`webkitSpeechRecognition`), Firefox desteği sınırlı/geç (v160+). | **Evrensel:** `MediaRecorder` (`audio/webm;codecs=opus` veya `audio/mp4`) tüm modern tarayıcılarda çalışır. | **Evrensel:** `AudioWorklet` (16 kHz Int16 PCM) tüm modern tarayıcılarda çalışır. |
| **Türkçe Doğruluğu & Kontrol** | Model seçilemez; özel kelime dağarcığı (`SpeechGrammarList`) kullanımdan kaldırılmıştır. | Tam kontrol: `faster-whisper` seçilir, `initial_prompt` ile albüm isimleri önceliklendirilebilir. | Tam kontrol + kısmi (interim) akış geri bildirimi. |
| **Gecikme & Kullanım Alanı** | Anlık akış; ancak sessizlikte `continuous = true` olsa bile oturumu kendi kendine sonlandırır. | Kayıt bitince transkribe eder (1–2s bekleme). **Sesli not (Voice-Note)** için idealdir. | ~150–400 ms gecikme ile **eller serbest canlı triyaj komutları** için idealdir. |

### 3.2. `preview_report.py` ve `preview.js` İçin Sesli Komut Niyet Eşleme (Intent Mapping)

Kullanıcı Lightbox (`openLightbox` / `renderLightboxCurrent`) açıkken klavye veya fareye dokunmadan şu sesli komutları verebilir:

| Türkçe / İngilizce Sesli İfade | Niyet (Intent) | `src/templates/preview.js` Hedef Aksiyonu |
| :--- | :--- | :--- |
| *"Dahil et"*, *"Onayla"*, *"Include"*, *"Keep"* | `INCLUDE_ITEM` | `it.included = true; pushUndoSnapshot(); renderAll(); renderLightboxCurrent();` |
| *"Çıkar"*, *"Hariç tut"*, *"Reddet"*, *"Exclude"*, *"Skip"* | `EXCLUDE_ITEM` | `it.included = false; pushUndoSnapshot(); renderAll(); renderLightboxCurrent();` |
| *"Sonraki"*, *"İleri"*, *"Next"* | `NEXT_ITEM` | `if (lbIndex < lbGroupItems.length - 1) { lbIndex++; renderLightboxCurrent(); }` |
| *"Önceki"*, *"Geri"*, *"Previous"* | `PREV_ITEM` | `if (lbIndex > 0) { lbIndex--; renderLightboxCurrent(); }` |
| *"Geri al"*, *"Undo"* | `UNDO_ACTION` | `undoLastAction();` |
| *"Albüme taşı: [Albüm Adı]"*, *"Move to [Album]"* | `MOVE_TO_ALBUM` | `available_albums_payload` üzerinde bulanık eşleştirme (fuzzy match) -> `assignItemToAlbum(it, targetTitle)` |
| *"Kaydet"*, *"Planı kaydet"*, *"Save"* | `SAVE_PLAN` | `POST /api/save-plan` çağrısını tetikler |
| *"Not ekle: [Serbest metin]"* | `ATTACH_VOICE_NOTE` | Metni ilgili `media_key` için `POST /api/voice-note` ucuna kaydeder |

> [!TIP]
> **Kısa Komutlarda Hız Optimizasyonu:** `preview.js` tarafında bas-konuş (Push-to-Talk, ör. `V` tuşu veya mikrofon butonu) ile `MediaRecorder` (`audio/webm;codecs=opus`, 32 kbps mono) üzerinden 1–3 saniyelik kısa komut kaydedip `POST /api/voice-command` ucuna göndermek, tam çift yönlü WebSocket sunucusu yazmaktan çok daha basittir ve `ThreadingHTTPServer` mimarimizle doğrudan uyumludur.

---

## 4. Kod Tabanı Eşleştirmesi (Codebase Mapping)

| Dosya / Bileşen | Mevcut Durum | Ses & Akustik Entegrasyon Noktası |
| :--- | :--- | :--- |
| `config.yaml` | `scan.skip_videos: true`, `vision.skip_videos: true`, `vision.language: "tr"` | `audio:` bölümü eklenmeli (`enable_video_asr: false`, `asr_model: "small"`, `asr_compute_type: "int8"`, `enable_vad: true`, `enable_acoustic_scene: false`, `acoustic_model: "clap"`). |
| `src/db_schema.py` | `photos` tablosunda `is_video`, `video_duration_ms`, `is_live_photo`, `description`; `vision_analyses` tablosunda `visual_summary`, `activity_label`, `tags_json` | Yeni `audio_analyses` tablosu (`media_key`, `transcript_text`, `detected_lang`, `acoustic_tags_json`, `clap_top_label`, `clap_score`, `has_speech`) ve `voice_notes` tablosu (`id`, `media_key`, `note_text`, `audio_path`, `created_at`). |
| `src/preview_report.py` | `PreviewRequestHandler` (`GET /api/status`, `/api/jobs`, `POST /api/save-plan`, `/api/jobs/run`), `items_payload` içinde `"is_video"` alanı | `POST /api/voice-command` (kısa komut sesini `faster-whisper` ile metne çevirip intent döndürür) ve `POST /api/voice-note` (sesli notu transkribe edip SQLite'a yazar) uç noktaları. |
| `src/templates/preview.js` | `openLightbox`, `renderLightboxCurrent`, `assignItemToAlbum`, `undoLastAction`, klavye dinleyicisi | Lightbox araç çubuğuna **Mikrofon / Bas-Konuş** ve **Sesli Not Ekle** düğmeleri; yerel endpoint yanıtına göre komut yönlendirici (`dispatchVoiceIntent`). |

---

## 5. Önceliklendirilmiş Uygulama Yol Haritası (P0 / P1 / P2)

### P0 — Temel Video Ses İndeksleme ve Güvenli VAD Hattı
- `ffmpeg` ile `is_video = 1` (ve opsiyonel `is_live_photo = 1`) öğelerinden 16 kHz mono WAV ses izi çıkarımı.
- `faster-whisper` (`small` veya `large-v3-turbo`, `int8`) + **Silero VAD** (`vad_filter=True`, `condition_on_previous_text=False`, `no_speech_prob > 0.6` filtresi) ile Türkçe/İngilizce konuşma transkripsiyonu.
- Çıkan `transcript_text` bilgisinin `vision_analyses` metin embedding'ine (`gemini-embedding-001` veya `bge-m3`) eklenmesi.

### P1 — Çevresel Akustik Sahne Doğrulama (CLAP / PANNs)
- Konuşma içermeyen veya düşük konuşma oranlı videolarda **LAION-CLAP** (zero-shot) veya **PANNs CNN14** çalıştırılarak sahne etiketlerinin (`concert`, `ocean_waves`, `birthday_singing`, `sports_crowd`) `audio_analyses` tablosuna yazılması.
- Kümeleme ve albüm adlandırma aşamasında görsel sinyalle akustik sinyalin çapraz doğrulanması (multimodal fusion).

### P2 — Yerel Web Arayüzünde Sesli Not ve Eller Serbest Triyaj
- `src/preview_report.py` içine `POST /api/voice-note` ve `POST /api/voice-command` uç noktalarının eklenmesi (yalnızca `127.0.0.1` yerel çalışma, buluta ses gönderilmez).
- `src/templates/preview.js` Lightbox görünümünde `MediaRecorder` tabanlı bas-konuş triyaj komutları ve fotoğraf/video kartlarına sesli not bağlama arayüzü.

---

## 6. Kaynaklar ve Referanslar

| Kaynak / Başlık | Tür / Kurum | Bağlantı (URL) |
| :--- | :--- | :--- |
| **Faster-Whisper (CTranslate2) & Benchmarks** | GitHub / SYSTRAN | https://github.com/SYSTRAN/faster-whisper |
| **whisper.cpp (C/C++ & Silero VAD)** | GitHub / ggml-org | https://github.com/ggml-org/whisper.cpp |
| **Silero VAD: Pre-trained Enterprise-Grade VAD** | GitHub / Silero Team | https://github.com/snakers4/silero-vad |
| **FunAudioLLM / SenseVoice (arXiv:2407.04051)** | Akademik Makale / Alibaba | https://arxiv.org/abs/2407.04051 |
| **Moonshine: Speech Recognition for Live Transcription (arXiv:2410.15608)** | Akademik Makale / Useful Sensors | https://arxiv.org/abs/2410.15608 |
| **Audio Set: An Ontology and Human-Labeled Dataset (ICASSP 2017)** | Akademik Makale / Google | https://research.google/pubs/audio-set-an-ontology-and-human-labeled-dataset-for-audio-events |
| **PANNs: Large-Scale Pretrained Audio Neural Networks (arXiv:1912.10211)** | Akademik Makale / IEEE TASLP | https://arxiv.org/abs/1912.10211 |
| **AST: Audio Spectrogram Transformer (arXiv:2104.01778)** | Akademik Makale / MIT CSAIL | https://arxiv.org/abs/2104.01778 |
| **CLAP: Learning Audio Concepts From Natural Language Supervision (arXiv:2206.04769)** | Akademik Makale / Microsoft | https://arxiv.org/abs/2206.04769 |
| **LAION-CLAP: Feature Fusion & Keyword-to-Caption (arXiv:2211.06687)** | Akademik Makale / ICASSP 2023 | https://arxiv.org/abs/2211.06687 |
| **Using the Web Speech API (On-device & Privacy)** | Teknik Dokümantasyon / MDN | https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API |
| **Offline Speech Recognition with Whisper in Browser & Node.js** | Mühendislik Rehberi / AssemblyAI | https://www.assemblyai.com/blog/offline-speech-recognition-whisper-browser-node-js |
