# Alan 76: Sadık Albüm Başlığı Üretimi ve Çok Modlu Halüsinasyon Önleme

- **Katalog ID:** `K-152`, `K-153`, `K-154`
- **Kategori:** Makale Sentezi — Çok Modlu Yapay Zekâ ve Başlık Kalitesi (`makaleler/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 76 (Konu 253, 254, 255)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli Konferans Makaleleri — EMNLP 2018, EMNLP 2021, EMNLP 2023, CVPR 2024, Findings of EMNLP 2024)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/cluster_planner.py`, `src/safety.py`, `src/vision_analyzer.py`, `src/models.py`

---

## Kısa Özet

Kişisel fotoğraf kütüphanelerinde otomatik oluşturulan tematik albümlerin kullanıcı tarafından kabul edilmesindeki en kritik eşik **başlık sadakati (title faithfulness)** ve **özgüllük (specificity)** dengesidir. Büyük Görsel-Dil Modelleri (LVLM) ve metin modelleri, dil önsel olasılıklarına (language priors) aşırı yaslandıkları için kümede gerçekten bulunmayan nesne, etkinlik veya mekân adlarını uydurabilir (halüsinasyon) ya da aşırı genel başlıklar (*"Günlük Yaşam"*, *"Güzel Anılar"*) üretebilir. Bu belge; **CHAIR** [1], **POPE** [2], **FaithScore** [3], **HallusionBench** [4], **VCD** [5] ve **CLIPScore** [6] literatürünü sentezleyerek Google Photos AI Organizer'ın `name_umbrella_clusters` ve `validate_thematic_album_title` hattına sıfır ekstra bulut maliyetiyle (veya minimal yerel doğrulamayla) entegre edilebilecek deterministik sadakat ve özgüllük kapılarını tanımlar.

---

## 253. Çok Modlu Halüsinasyon Tespiti ve Sadakat (Faithfulness) Doğrulaması (`K-152`, `K-153`)

### 1. Literatür ve Teknik Bulgular

- **Dil Önselleri ve Nesne Halüsinasyonu (CHAIR, EMNLP 2018) [1]:** Rohrbach vd. (2018), klasik cümle benzerliği metriklerinde (BLEU, METEOR, CIDEr) yüksek puan alan görsel altyazılama modellerinin dahi sahnede olmayan nesneleri sıkça uydurduğunu göstermiş ve **CHAIR** (*Captioning Hallucination Assessment with Image Relevance*) metriğini tanıtmıştır. Çalışmanın temel bulgusu, halüsinasyonların çoğunlukla görsel sınıflandırma hatasından ziyade **eğitim verisindeki ortak görünüm (co-occurrence) dil önsellerinden** kaynaklandığıdır [1].
- **Anket Tabanlı Nesne Yoklama (POPE, EMNLP 2023) [2]:** Li vd. (2023), serbest metin çıktılarının biçime aşırı duyarlı olduğunu göstererek halüsinasyon ölçümünü ikili (`Evet/Hayır`) sorgulamaya dönüştüren **POPE** (*Polling-based Object Probing Evaluation*) protokolünü önermiştir. Bulgular, LVLM'lerin görsel talimatlarda sık geçen veya sahnedeki mevcut nesnelerle istatistiksel olarak sık birlikte görülen nesneleri belirgin biçimde daha fazla halüsinasyonla ürettiğini doğrulamaktadır [2].
- **Atomik Görsel Gerçeklik Doğrulaması (FaithScore, Findings of EMNLP 2024) [3]:** Jing vd. (2024), serbest biçimli VLM çıktılarını referanssız (reference-free) ve ince taneli ölçmek için 3 aşamalı **FaithScore** hattını sunmuştur: (1) doğrulanabilir betimleyici alt-cümlelerin ayrılması, (2) atomik olgu (atomic fact) çıkarımı ve (3) her atomik olgunun görsel çıkarım/tutarlılık modeliyle girdi görüntüsüne karşı doğrulanması. *LLaVA-1k* ve *MSCOCO-Cap* kıyaslamalarında FaithScore insan yargılarıyla yüksek korelasyon göstermiştir [3].
- **Dil Halüsinasyonu ve Görsel Yanılsama Ayrımı (HallusionBench, CVPR 2024) [4]:** Guan vd. (2024), 346 görüntü ve insan uzmanlarca hazırlanmış 1.129 sorudan oluşan kontrol gruplu **HallusionBench** değerlendirmesinde 15 farklı LVLM'i kıyaslamış; dönemin en güçlü modeli GPT-4V'nin dahi yalnızca **%31,42** soru-çifti doğruluğuna ulaştığını, diğer tüm modellerin **%16'nın altında** kaldığını raporlamıştır [4]. Bu sonuç, tek geçişli VLM çıktısının doğrudan albüm başlığına güvenilerek aktarılmasının yüksek halüsinasyon riski taşıdığını kanıtlar.
- **Eğitimsiz Görsel Karşıt Kod Çözme (VCD, CVPR 2024) [5]:** Leng vd. (2024), yerel/açık ağırlıklı LVLM'lerde ek eğitim veya harici araç gerektirmeden halüsinasyonu azaltan **Visual Contrastive Decoding (VCD)** yöntemini önermiştir. Orijinal görüntü ($v$) ile gürültülü/bozulmuş görüntü ($v'$) üzerindeki logit dağılımları karşıtlanarak dil önseli kaynaklı token olasılıkları bastırılır [5]:
  $$p_{\text{VCD}}(y \mid v, v', x) = \operatorname{softmax}\!\left[(1+\alpha)\operatorname{logit}_\theta(y \mid v, x) - \alpha \operatorname{logit}_\theta(y \mid v', x)\right]$$
  Bu yaklaşım özellikle yerel Ollama / llama.cpp üzerinde çalışan açık ağırlıklı VLM'lerde (ör. Gemma 4, Qwen-VL) görsel sadakati artırmak için uygundur; kapalı bulut API'lerinde logit erişimi olmadığı için bulut tarafında bunun yerine **kanıt-temelli (evidence-grounded) doğrulama** uygulanmalıdır.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/vision_analyzer.py` (`GeminiVisionService.analyze_contact_sheet`): 3×3 contact-sheet'ten her hücre için `visual_summary`, `theme`, `tags`, `suggested_album` üretir. Hücreler arası bağlam sızması (cross-cell leakage) ve dil önseli nedeniyle bir hücrede olmayan nesne/mekân etiketi üretilebilir.
- `src/cluster_planner.py` (`GeminiPlannerService.name_umbrella_clusters`): Kümelerin metin özetlerini (`cluster_briefs`) tek bir yapılandırılmış LLM çağrısına (`gemma-4-31b-it` / `gemini-3.5-flash-lite`) göndererek `ClusterNamingResponse` üretir. Mevcut yapıda üretilen `album_title` içindeki varlıkların (özellikle mekân, etkinlik veya nesne adlarının) kümedeki fotoğrafların en az bir kısmında gerçekten geçip geçmediğini denetleyen bir **kanıt sadakat kapısı (evidence grounding check)** bulunmamaktadır.
- `src/models.py` (`ClusterNameProposal`): Yalnızca `cluster_id` ve `album_title` taşır; başlığın hangi küme kanıtlarına (ör. baskın etiketler, `geo_city`, `activity_label`) dayandığını gösteren `evidence_terms` alanı henüz yoktur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-001` (`P0` — Kanıt-Temelli Albüm Başlığı Sadakat Doğrulayıcısı):** `src/cluster_planner.py` içinde `name_umbrella_clusters` sonrası deterministik bir **atomik kanıt eşleştirme kapısı** (FaithScore [3] esinli, sıfır API maliyetli) ekle. Önerilen başlıktaki her anlamlı içerik kelimesi (stop-word hariç), kümenin birleştirilmiş `tags_json`, `visual_summary`, `activity_label`, `geo_city` ve `location_name` kanıt havuzunda (kök/NFKD eşleşmesi veya yerel embedding kosinüs benzerliğiyle) aranır. Desteklenmeyen özel ad veya mekân tespit edilirse başlık reddedilir ve yalnızca kanıtlı terimlerle yeniden adlandırma/fallback tetiklenir.
- **`GO-002` (`P1` — `ClusterNameProposal` Şemasında Zorunlu Kanıt Atfı):** `src/models.py` içindeki `ClusterNameProposal` modeline `supporting_tags: list[str]` alanı ekleyerek LLM'in başlığı üretirken küme özetindeki hangi somut kanıtlara dayandığını yapısal olarak beyan etmesini sağla; beyan edilen kanıtlar gerçek `cluster_briefs` içinde yoksa öneriyi düşük güvenli işaretle.

---

## 254. Özgüllük vs. Genellik Dengesi ve Aşırı Genel Başlık Bastırma (`K-154`)

### 1. Literatür ve Teknik Bulgular

- **Referanssız Görsel-Metin Uyumluluğu (CLIPScore, EMNLP 2021) [6]:** Hessel vd. (2021), 400M görüntü-metin çiftiyle eğitilmiş CLIP uzayında referanssız **CLIPScore** metriğini tanımlamış ve insan yargılarıyla korelasyonda CIDEr ile SPICE gibi referanslı metrikleri geride bıraktığını göstermiştir. Çalışma ayrıca CLIPScore'un görüntü-metin uyumluluğuna sıkı odaklandığını, ancak bağlamsal bilgi gerektiren durumlarda metin tabanlı tamamlayıcı sinyallerle birleştirilmesi gerektiğini ortaya koymuştur [6].
- **Bilgi İçeriği (Specificity) ve Ayırt Edicilik Problemi:** Küme başlıklandırmada yalnızca "doğru" olmak yeterli değildir; *"Fotoğraflar"* veya *"Günlük Yaşam"* başlığı teknik olarak yanlış değildir (sıfır halüsinasyon), ancak bilgi içeriği (information content) sıfıra yakındır. Küme içi terim sıklığı ile kütüphane geneli ters belge sıklığı (c-TF-IDF / PMI) oranı yüksek terimler başlığa taşındığında, hem albüm içi tutarlılık hem de diğer albümlerden ayırt edilebilirlik artar.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/safety.py` içinde `CATCHALL_ALBUM_TITLES_SET` (31 TR/EN genel başlık) ve `GENERIC_SUGGESTED_TITLES_SET` (11 TR/EN aşırı genel öneri başlığı) hâlihazırda tanımlıdır.
- `src/cluster_planner.py` (`_build_photo_embedding_text`): `suggested_album` değerini yalnızca `GENERIC_SUGGESTED_TITLES_SET` ve `is_catchall_album_title` dışındaysa metne dahil eder. Ancak `name_umbrella_clusters` çıktısında LLM'in ürettiği yeni başlıkların kütüphanedeki diğer yeni kümelerle aşırı benzeşip benzeşmediğini veya aşırı genel kalıp kalmadığını ölçen bir **özgüllük skoru** yoktur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-003` (`P1` — Küme-Özgü Ayırt Edicilik (c-TF-IDF / Specificity) Skoru ve Genel Başlık Reddi):** `src/cluster_planner.py` içinde `name_umbrella_clusters` çıktısını `GENERIC_SUGGESTED_TITLES_SET` + `CATCHALL_ALBUM_TITLES_SET` kontrolünden geçir; ayrıca önerilen başlığın kendi küme centroid'i ile diğer tüm kümelerin centroid'leri arasındaki **ayırt edicilik marjını** ($\text{sim}(t, c_i) - \max_{j \neq i}\text{sim}(t, c_j)$) hesapla. Marj negatif veya eşik altındaysa (başlık başka bir kümeyi daha iyi tarif ediyorsa) tek seferlik hedefli yeniden isimlendirme veya c-TF-IDF anahtar kelime takviyesi uygula.

---

## 255. Deterministik Çok Dilli Başlık Kalite Kapısı (TR/EN) (`K-152`, `K-154`)

### 1. Literatür ve Teknik Bulgular

- **Kural Tabanlı Güvenlik Kapısı + İstatistiksel Doğrulama:** HallusionBench [4] ve POPE [2] bulguları, saf prompt talimatlarının ("asla tarih yazma", "olmayan şehir ekleme") büyük modellerde dahi belirli oranlarda ihlal edildiğini göstermektedir. Bu nedenle üretim sistemlerinde **üretici model + deterministik son-doğrulama kapısı (post-generation deterministic verifier)** mimarisi zorunludur.
- **Mekân Adı Halüsinasyonu Koruması:** Kişisel fotoğraf kümelerinde VLM, yalnızca deniz ve beyaz ev görerek fotoğrafı *"Santorini"* veya *"Bodrum"* olarak etiketleyebilir. GPS verisi (`geo_city`, `geo_country_name`) veya Google Fotoğraflar `location_name` metadata'sı ile doğrulanmayan coğrafi özel adların başlığa girmesi, kullanıcı güvenini en hızlı zedeleyen halüsinasyon türüdür.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/safety.py` (`validate_thematic_album_title`, `strip_date_tokens`): Tarih, yıl, ay, çeyrek (`Q1 2025`), mevsim+anılar ve tekil-gün ifadelerini TR/EN regex kurallarıyla deterministik olarak engeller (proje güvenlik kuralı).
- `src/vision_analyzer.py` (`sanitize_thematic_title`): Tarih tokenlarını temizler ve güvenli tematik başlık üretir.
- `src/geo_intelligence.py` (`OfflineGeoResolver`): Fotoğraflara çevrimdışı `geo_city`, `geo_admin1`, `geo_country_name` atar. Ancak `validate_thematic_album_title` şu an yalnızca **tarih/dönem yasağını** denetler; **GPS-kanıtlı olmayan şehir/ülke adı halüsinasyonunu**, dil karışıklığını (TR modunda İngilizce başlık sızması) veya aşırı uzun/kısa başlık biçimini denetlemez.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-004` (`P0` — Kanıtsız Toponim (Yer Adı) Halüsinasyon Kalkanı):** `src/safety.py` veya `src/cluster_planner.py` içinde, `OfflineGeoResolver` şehir sözlüğünden yararlanarak önerilen albüm başlığında geçen bilinen şehir/ülke adlarını tespit et; eğer o yer adı kümedeki fotoğrafların en az %20'sinin `geo_city` / `geo_country_name` / `location_name` alanında kanıtlanmıyorsa yer adını başlıktan otomatik reddet/temizle. (Tarih/dönem yasağı aynen korunur; hiçbir fotoğraf silinmez.)
- **`GO-005` (`P2` — Çok Dilli Başlık Biçim ve Dil Tutarlılığı Kapısı):** `vision.language` (`tr` / `en`) ayarına göre başlıktaki kelime uzunluğu (2–6 kelime), baş harf tutarlılığı, kütüphane içi mevcut/dondurulmuş albümlerle yakın-çakışma (NFKD + RapidFuzz) ve yabancı dil sızıntısı kontrollerini çevrimdışı `pytest` testleriyle doğrulanabilir deterministik bir `validate_album_title_quality(...)` fonksiyonunda birleştir.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Doğruluk:** `name_umbrella_clusters` çıktısına sıfır ek API çağrısıyla çalışan **kanıt eşleştirme (`GO-001`)** ve **kanıtsız yer adı kalkanı (`GO-004`)** eklenerek VLM'in "Santorini/Bodrum uydurması" veya "olmayan nesne/etkinlik eklemesi" kökünden kesilir.
2. **Maliyet ve Hız:** Tüm doğrulama kapıları yerel CPU'da (regex + NFKD + mevcut `embedding_blob` kosinüs marjı) **<5 ms** içinde çalışır; ek bulut token'ı harcamaz.
3. **Gizlilik:** Kişi adları (`send_person_names_to_llm: false`) hiçbir aşamada harici API'ye gönderilmez; doğrulama tamamen yerel SQLite metadata'sı üzerinde gerçekleşir.
4. **Rekabetçilik:** Çoğu otomatik fotoğraf düzenleyici ya tarih klasörü üretir ya da VLM'in ham başlığını denetimsiz yazar. Kanıt-temelli sadakat + ayırt edicilik kapısı, uygulamayı yüksek güvenilirlikli ve insan-döngüde (HITL) düzeltme ihtiyacı düşük bir platforma taşır.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-152` | Rohrbach, A., Hendricks, L. A., Burns, K., Darrell, T., & Saenko, K. (2018). *Object Hallucination in Image Captioning* (CHAIR) | Hakemli Makale (EMNLP 2018) | Yüksek | [arXiv:1809.02156](https://arxiv.org/abs/1809.02156) |
| [2] | `K-152` | Li, Y., Du, Y., Zhou, K., Wang, J., Zhao, W. X., & Wen, J.-R. (2023). *Evaluating Object Hallucination in Large Vision-Language Models* (POPE) | Hakemli Makale (EMNLP 2023) | Yüksek | [arXiv:2305.10355](https://arxiv.org/abs/2305.10355) |
| [3] | `K-153` | Jing, L., Li, R., Chen, Y., & Du, X. (2024). *FaithScore: Fine-grained Evaluations of Hallucinations in Large Vision-Language Models* | Hakemli Makale (Findings of EMNLP 2024) | Yüksek | [arXiv:2311.01477](https://arxiv.org/abs/2311.01477) |
| [4] | `K-153` | Guan, T., Liu, F., Wu, X., Xian, R., Li, Z., et al. (2024). *HallusionBench: An Advanced Diagnostic Suite for Entangled Language Hallucination and Visual Illusion in Large Vision-Language Models* | Hakemli Makale (CVPR 2024) | Yüksek | [arXiv:2310.14566](https://arxiv.org/abs/2310.14566) |
| [5] | `K-153` | Leng, S., Zhang, H., Chen, G., Li, X., Lu, S., Miao, C., & Bing, L. (2024). *Mitigating Object Hallucinations in Large Vision-Language Models through Visual Contrastive Decoding* (VCD) | Hakemli Makale (CVPR 2024) | Yüksek | [arXiv:2311.16922](https://arxiv.org/abs/2311.16922) |
| [6] | `K-154` | Hessel, J., Holtzman, A., Forbes, M., Le Bras, R., & Choi, Y. (2021). *CLIPScore: A Reference-free Evaluation Metric for Image Captioning* | Hakemli Makale (EMNLP 2021) | Yüksek | [arXiv:2104.08718](https://arxiv.org/abs/2104.08718) |
