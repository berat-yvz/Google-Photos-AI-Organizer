# Alan 83: Küçük VLM Damıtma ve Hibrit Bulut–Yerel Yönlendirme

- **Katalog ID:** `K-173`, `K-174`, `K-175`
- **Kategori:** Mimari Tasarım ve Model Yönlendirme Notu (`notlar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 83 (Konu 274, 275, 276)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli Konferans Makaleleri ve Araştırma Raporları — ICLR 2024, CVPR 2024, Hugging Face 2025, Google Brain 2015)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/vision_analyzer.py`, `src/embeddings.py`, `src/cluster_planner.py`, `config.yaml`

---

## Kısa Özet

Google Photos AI Organizer, 4–8 GB RAM'li standart bilgisayarlarda GPU gerektirmeden çalışmayı hedeflerken ücretsiz Gemini Free Tier (`gemini-3.5-flash-lite` → `gemma-4-31b-it`) kotasından en yüksek verimi almak zorundadır. Kütüphanedeki pek çok fotoğraf (ör. açıkça köpek/kedi, yemek tabağı, plaj, belge/ekran görüntüsü) aslında yüksek kapasiteli bir bulut VLM'ine gitmeden çok küçük yerel modellerle veya kullanıcı kütüphanesinden **damıtılmış (distilled)** hafif prototip/doğrusal sınıflandırıcılarla yüksek güvenle ayrılabilir. Bu belge; **SmolVLM** [1], **MobileCLIP** [2], **Hybrid LLM Query Routing** [3] ve **Knowledge Distillation** [4] literatürünü sentezleyerek bulut API çağrılarını %30–40 azaltan kalite-farkındalıklı hibrit bulut–yerel yönlendirme mimarisini tanımlar.

---

## 274. Ultra-Hafif Çok Modlu Modeller: `SmolVLM` ve `MobileCLIP` (`K-173`)

### 1. Literatür ve Teknik Bulgular

- **SmolVLM (Marafioti vd., Hugging Face, 2025) [1]:** Büyük VLM'lerin aşırı görsel token üretimi nedeniyle uç cihazlarda yüksek bellek tükettiğini gösteren çalışma, kaynak-verimli tokenizasyon ve veri kürasyonuyla kompakt **SmolVLM** ailesini sunmuştur. En küçük model olan **SmolVLM-256M**, çıkarım sırasında **1 GB'ın altında bellek** tüketerek kendisinden 300 kat büyük *Idefics-80B* modelini geride bırakmakta; 2,2B parametreli en büyük sürüm ise iki kat bellek tüketen VLM'lerle yarışmaktadır [1].
- **MobileCLIP (Vasu vd., Apple, CVPR 2024) [2]:** Çok modlu pekiştirmeli eğitim (multi-modal reinforced training) ile eğitilen **MobileCLIP-S2** modeli, önceki en iyi `ViT-B/16` tabanlı CLIP modeline kıyasla **2,3× daha hızlı** ve sıfır-atış (zero-shot) sınıflandırma/getirimde daha yüksek doğruluk sunmaktadır [2]. ONNX Runtime ile CPU üzerinde dahi düşük gecikmeli sıfır-token görsel ön-sınıflandırma ve görsel gömme üretimi için uygundur.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py` (`detect_zero_token_noise`): Şu an yalnızca dosya adı regex'i, ekran en-boy oranı + UI düzlüğü (`compute_ui_flatness_ratio`) ve Laplacian/blok bulanıklık (`compute_laplacian_sharpness`) ile sıfır-token eleme yapar.
- `config.yaml`: `vision.model: "gemini-3.5-flash-lite"`, `vision.fallback_model: "gemma-4-31b-it"`, `vision.embedding_provider: "gemini" | "ollama" | "local_tfidf"`. İsteğe bağlı (opsiyonel) bir yerel `MobileCLIP` / `SmolVLM` ön-yönlendirici katmanı henüz yoktur (varsayılan kurulum hafif kalmaya devam etmeli; yalnızca kullanıcı opt-in ettiğinde aktif olmalıdır).

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-036` (`P1` — İsteğe Bağlı `MobileCLIP` ONNX Sıfır-Token Ön-Sınıflandırıcı Eklentisi):** Temel `requirements.txt` hafifliğini bozmadan isteğe bağlı (`optional extra`) bir `MobileCLIP-S2` ONNX ön-sınıflandırıcı katmanı tasarla: yüksek güvenli (`margin >= 0.15`) teknik gürültü (ekran görüntüsü, belge/fiş, meme, tahta/slayt) karelerini bulut VLM'e hiç göndermeden yerel olarak ayır.
- **`GO-037` (`P2` — Tam Çevrimdışı Kişisel Gizlilik Modu İçin `SmolVLM-256M/500M` Adaptörü):** `vision.provider: "local_vlm"` (Ollama / llama.cpp veya ONNX) seçildiğinde, 4–8 GB RAM'li makinelerde dahi `<1 GB` bellek ayak iziyle çalışabilen `SmolVLM` ile temel `primary_domain`, `is_noise` ve kısa İngilizce/Türkçe özet üretimini destekle.

---

## 275. Kalite-Farkındalıklı Hibrit Bulut–Yerel Yönlendirme (Hybrid Routing) (`K-174`)

### 1. Literatür ve Teknik Bulgular

- **Hybrid LLM: Maliyet-Verimli ve Kalite-Farkındalıklı Yönlendirme (Ding vd., ICLR 2024) [3]:** Yazarlar, küçük (uç/yerel) ve büyük (bulut) modeller arasında sorgunun öngörülen zorluğuna ve hedeflenen kalite eşiğine göre dinamik seçim yapan bir yönlendirici (router) önermiştir. Test zamanında tek bir kalite eşiğiyle maliyet–kalite dengesi ayarlanabilmekte; deneylerde **yanıt kalitesinde hiç düşüş olmadan büyük modele yapılan çağrılar %40'a kadar azaltılmaktadır** [3].
- **Fotoğraf Analizinde Zorluk Sinyalleri:** Bir fotoğrafın "kolay" (yerel modelle çözülebilir) mı yoksa "zor" (bulut VLM'e yönlendirilmeli) mi olduğu şu sıfır-maliyetli sinyallerle kestirilebilir: (1) mevcut aktif bir albüm centroid'ine veya yerel sınıf prototipine çok yüksek kosinüs marjı, (2) tekil baskın kişi/evcil hayvan (`PET_01`) + ev üssü, (3) buna karşılık düşük marj / çoklu karmaşık sahne / yabancı seyahat şehri → doğrudan bulut 3×3 contact-sheet'e yönlendirme.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py` (`GeminiVisionService`, satır 452–490): Şu an yalnızca **hata/429 kota bazlı** yedekleme (`model` → `fallback_model`) ve düşük güven (`low_confidence_threshold: 0.65`) sonrası tekil yeniden doğrulama yapar; **örnek zorluğu bazlı ön-yönlendirme (pre-inference routing)** yapmaz.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-038` (`P1` — Eşik-Ayarlanabilir Hibrit Yönlendirici (`vision.hybrid_router_threshold`)):** `src/vision_analyzer.py` içinde yerel ön-sınıflandırıcı/prototip marjı `hybrid_router_threshold` üzerinde olan "kolay" fotoğrafları yerel etiketle kapatıp yalnızca belirsiz/karmaşık kareleri 3×3 bulut contact-sheet'ine gönderen yönlendirme katmanı tasarla (`api_usage_log` içinde `routed_local_count` telemetrisiyle).

---

## 276. Kullanıcı Kütüphanesine Özgü Yerel Bilgi Damıtma (Personal Distillation) (`K-175`)

### 1. Literatür ve Teknik Bulgular

- **Bilgi Damıtma — Knowledge Distillation (Hinton, Vinyals & Dean, 2015) [4]:** Büyük öğretmen (teacher) modelin ürettiği zengin çıktılardan (yumuşak etiketler / sınıf dağılımları) çok daha küçük bir öğrenci (student) uzman model eğitilmesi, hem hızlı hem de düşük kaynaklı çıkarım sağlar; uzman modeller paralel ve çok hızlı eğitilebilir [4].
- **Kişisel Fotoğraf Kütüphanesinde Sıfır-GPU Damıtma:** Kullanıcı ilk 1.000–2.000 fotoğrafını bulut VLM (`gemini-3.5-flash-lite`) ile analiz edip SQLite `vision_analyses` + `user_feedback` tablolarına kaydettiğinde, elinde kendi hayatına özgü **yüksek kaliteli öğretmen etiketleri** birikir. Bu etiketler üzerinde ağır sinir ağı eğitmek yerine, hafif yerel görsel özellikler (ör. `MobileCLIP` veya `dHash`/renk/EXIF/kişi/GPS öznitelikleri) üzerine `scikit-learn` `LogisticRegression` / `RidgeClassifier` / $k$-NN prototip öğrenci modeli eğitmek CPU'da **<2 saniye** sürer ve kullanıcının tekrarlayan temalarını (kendi kedisi, kendi iş ortamı, kendi sık gittiği kafe/park) sıfır API kotasıyla tanıyabilir!

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/database.py` (`vision_analyses`, `user_feedback`, `photo_people`): Öğretmen (bulut VLM) çıktıları ve insan düzeltmeleri (`user_feedback`) halihazırda yapısal olarak SQLite içinde birikmektedir.
- `requirements.txt`: `scikit-learn` zaten kurulu olduğundan ek derin öğrenme çerçevesi (PyTorch) eklemeden doğrusal/prototip öğrenci damıtması tamamen CPU'da çalıştırılabilir.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-039` (`P1` — `vision_analyses` + `user_feedback` Tabanlı CPU Öğrenci Sınıflandırıcı Damıtması):** Kütüphanede `>= 500` analiz edilmiş fotoğraf biriktiğinde, mevcut bulut VLM etiketlerini (`primary_domain`, `is_noise`, `noise_type`, `matched_existing_album`) öğretmen olarak kullanarak yerel `scikit-learn` L2-düzenli doğrusal/prototip öğrenci modeli eğit; yüksek kalibre olasılıklı (`p >= 0.92`) yeni fotoğrafları bulut VLM kotası harcamadan sınıflandır (isteğe bağlı mod, varsayılan kapalı).
- **`GO-040` (`P2` — Damıtılmış Öğrenci Doğruluk Denetimi (Holdout Shadow Eval)):** Yerel öğrenci modelin devreye alınmadan önce mevcut `vision_analyses` kayıtlarının %20'lik ayrılmış (holdout) diliminde `precision >= 0.95` sağlamasını zorunlu kıl; eşik sağlanmazsa otomatik olarak bulut VLM'e geri düş.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Kota ve Maliyet:** Büyük kütüphanelerde (10K–100K fotoğraf) hibrit yönlendirme (`GO-038`) ve kişisel CPU damıtması (`GO-039`), Free Tier günlük API çağrılarını **%30–40** azaltarak tarama/analiz gün sayısını kısaltır.
2. **Gizlilik:** Hassas veya tamamen çevrimdışı çalışmak isteyen kullanıcılar `SmolVLM` (`GO-037`) ve yerel damıtmayla buluta hiç görsel göndermeden düzenleme yapabilir (`send_person_names_to_llm: false` korunur).
3. **Hafiflik Garantisi:** Temel kurulum PyTorch/GPU gerektirmez; `GO-039` halihazırda kurulu `scikit-learn` ile CPU'da çalışır, `MobileCLIP`/`SmolVLM` ise opsiyonel eklenti olarak sunulur.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-173` | Marafioti, A., Zohar, O., Farré, M., Noyan, M., et al. (2025). *SmolVLM: Redefining Small and Efficient Multimodal Models* | Teknik Rapor / Makale (Hugging Face, arXiv) | Orta-Yüksek | [arXiv:2504.05299](https://arxiv.org/abs/2504.05299) |
| [2] | `K-173` | Vasu, P. K. A., Pouransari, H., Faghri, F., Vemulapalli, R., & Tuzel, O. (2024). *MobileCLIP: Fast Image-Text Models through Multi-Modal Reinforced Training* | Hakemli Makale (CVPR 2024) | Yüksek | [arXiv:2311.17049](https://arxiv.org/abs/2311.17049) |
| [3] | `K-174` | Ding, D., Mallick, A., Wang, C., Sim, R., Mukherjee, S., et al. (2024). *Hybrid LLM: Cost-Efficient and Quality-Aware Query Routing* | Hakemli Makale (ICLR 2024) | Yüksek | [arXiv:2404.14618](https://arxiv.org/abs/2404.14618) |
| [4] | `K-175` | Hinton, G., Vinyals, O., & Dean, J. (2015). *Distilling the Knowledge in a Neural Network* | Temel Araştırma Makalesi (Google Brain, arXiv) | Yüksek | [arXiv:1503.02531](https://arxiv.org/abs/1503.02531) |
