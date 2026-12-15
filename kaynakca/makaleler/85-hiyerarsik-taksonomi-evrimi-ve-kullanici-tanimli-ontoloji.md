# Alan 85: Hiyerarşik Taksonomi Evrimi ve Kullanıcı-Tanımlı Ontoloji

- **Katalog ID:** `K-179`, `K-180`, `K-181`
- **Kategori:** Makale Sentezi ve Standartlar — Bilgi Organizasyonu ve Taksonomi Genişletme (`makaleler/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 85 (Konu 280, 281, 282)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli Makaleler ve Resmî Standartlar — W3C SKOS Recommendation, IPTC Photo Metadata 2025.1, Microsoft Research / KDD, UIUC / WWW)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/models.py`, `src/vision_analyzer.py`, `src/cluster_planner.py`, `src/config.py`, `config.yaml`

---

## Kısa Özet

Google Photos AI Organizer'ın görsel sınıflandırma şeması (`src/models.py`) 13 sabit `PrimaryDomain` kategorisine dayanır (`travel`, `nature`, `campus_work`, `social_family`, `celebration`, `food_cafe`, `pet_wildlife`, `hobby_tech`, `architecture_art`, `home_daily`, `portrait_selfie`, `utility_noise`, `other`). Sabit üst taksonomi yüksek kararlılık ve düşük JSON şema hatası sağlasa da, bir kullanıcının kişisel hobileri ve uzmanlık alanları (ör. *motosiklet turları*, *3D baskı*, *makro botanik*, *sahne fotoğrafçılığı*) büyüdükçe tümü `hobby_tech` veya `other` altında yığılır. Bu belge; **TaxoExpan** [1], **TnT-LLM** [2], **W3C SKOS** [3] ve **IPTC Photo Metadata 2025.1** [4] standartlarını sentezleyerek çekirdek 13 `PrimaryDomain` sözlüğünü bozmadan **hiyerarşik, kullanıcı-tanımlı ve evrimleşen kişisel alt-taksonomi** mimarisini tanımlar.

---

## 280. Öz-Denetimli Taksonomi Genişletme ve LLM Tabanlı Taksonomi Üretimi (`K-179`)

### 1. Literatür ve Teknik Bulgular

- **TaxoExpan (Shen vd., 2020) [1]:** Mevcut bir taksonominin yeni ortaya çıkan kavramlarla dinamik olarak genişletilmesi problemini çözen **TaxoExpan**, mevcut taksonomiden otomatik olarak `<sorgu kavramı, çapa kavram>` çiftleri üreterek öz-denetimli (self-supervised) biçimde bir yeni kavramın hangi üst kavramın doğrudan alt-kavramı (hyponym) olduğunu tahmin eder [1].
- **TnT-LLM: İki Aşamalı LLM Taksonomi Üretimi ve Hafif Sınıflandırıcı (Wan vd., Microsoft Research, 2024) [2]:** Etiket uzayının baştan tam bilinmediği açık-alan veri kümelerinde, **TnT-LLM** iki aşamalı bir hat sunar: (1) sıfır-atışlı, çok aşamalı akıl yürütmeyle metin/özet örneklerinden yinelemeli olarak bir **etiket taksonomisi** üretir ve inceltir; (2) üretilen taksonomiyle sözde-etiketler (pseudo-labels) oluşturup ölçekte çalışacak **hafif denetimli sınıflandırıcılar** eğitir [2]. Bu yaklaşım, `vision_analyses` içindeki `other` ve `hobby_tech` özetlerinden kullanıcının kişisel alt-temalarını tek bir düşük maliyetli LLM çağrısıyla keşfetmek için idealdir.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/models.py` (satır 35–49): `PrimaryDomain` katı bir `Literal[...]` tipidir (13 değer). Bu katılık VLM JSON şema doğruluğu için değerlidir ve değiştirilmemelidir; ancak `GridCellAnalysis` içinde serbest metin `activity_label` dışında hiyerarşik bir `sub_domain` veya `ontology_concept_id` alanı bulunmamaktadır.
- `src/vision_analyzer.py` (`run_backfill_taxonomy`): Eski kayıtlara `primary_domain`, `social_context`, `activity_label` geriye dönük doldurma yapar; gelecekte kullanıcı-tanımlı alt-kavramların geriye dönük etiketlenmesi için doğal uzantı noktasıdır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-046` (`P1` — `other` / `hobby_tech` Yığılması İçin TnT-LLM İki Aşamalı Alt-Taksonomi Keşfi):** Kütüphanede `primary_domain IN ('other', 'hobby_tech')` altında 50+ fotoğraf biriktiğinde, `gemma-4-31b-it` (`text_model`, 14.400 RPD) üzerinde yalnızca `visual_summary` + `tags_json` özetleriyle tek çağrıda 3–8 kişiye özgü **alt-kavram önerisi** (ör. `hobby_tech/3d_printing`, `hobby_tech/cycling`) üret ve kullanıcı onayına sun. (Tarih/dönem yasağı ve `send_person_names_to_llm: false` korunur.)

---

## 281. W3C SKOS Veri Modeli ile Kullanıcı-Tanımlı Kişisel Ontoloji (`K-180`)

### 1. Literatür ve Teknik Bulgular

- **W3C SKOS (*Simple Knowledge Organization System*) [3]:** W3C SKOS standardı, taksonomi ve konu başlığı sistemleri için hafif ve taşınabilir bir veri modeli tanımlar:
  - `skos:Concept` ve `skos:ConceptScheme`: Her kategori benzersiz bir kavram düğümüdür.
  - **Sözcüksel Etiketler (§5):** `skos:prefLabel` (dil etiketi başına tek tercihli ad, ör. `"Doğa Yürüyüşü"@tr`, `"Hiking"@en`), `skos:altLabel` (eş anlamlılar: `"trekking"`, `"dağ yürüyüşü"`) ve `skos:hiddenLabel` (yazım hataları/kısaltmalar) — bütünlük koşulu S14 uyarınca dil başına yalnızca bir `prefLabel` bulunur [3].
  - **Anlamsal İlişkiler (§8):** `skos:broader` / `skos:narrower` (üst/alt kavram hiyerarşisi) ve `skos:related` (ilişkili kavramlar) [3].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `config.yaml` (`albums.canonical_album_map`): Şu an yalnızca düz bir *"eski albüm başlığı → kanonik başlık"* eşlemesi sunar; çok dilli eş anlamlıları (`altLabel`) ve üst-alt hiyerarşiyi (`broader`/`narrower`) ifade etmez.
- `src/safety.py` & `src/album_auditor.py`: Albüm tekilleştirme ve uygunluk denetimleri düz başlık eşleşmesine dayanır; kullanıcı kendi kavram hiyerarşisini (`taxonomy.yaml`) tanımlayamaz.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-047` (`P1` — SKOS-Uyumlu İsteğe Bağlı `taxonomy.yaml` Kullanıcı Ontolojisi):** `config.yaml` yanında isteğe bağlı bir yerel `taxonomy.yaml` profilini destekle: her kavram `id`, `broader` (13 `PrimaryDomain`'den biri), `pref_label` (`tr`/`en`), `alt_labels` (eş anlamlılar) ve `hidden_labels` (arama/eşleştirme kısaltmaları) taşısın. Çekirdek `PrimaryDomain` bozulmadan kullanıcı hobileri birinci sınıf kategoriye yükselsin.
- **`GO-048` (`P2` — `altLabel` ve `broader` Destekli Semantik Eşleştirme & Denetim):** `src/album_auditor.py` ve `src/cluster_planner.py` içinde kullanıcı ontolojisindeki `alt_labels` ve `broader` ilişkilerini albüm eşleştirme ipuçlarına ve `audit-albums` tekilleştirme önerilerine bağla.

---

## 282. IPTC Photo Metadata 2025.1 Kontrollü Sözlük Taşınabilirliği (`K-181`)

### 1. Literatür ve Teknik Bulgular

- **IPTC Photo Metadata Standardı (2025.1 TechReference) [4]:** IPTC Core & Extension (Adobe XMP / ISO 16684 üzerinde) fotoğraf açıklamaları için küresel standarttır. Özellikle **CV-Term About Image** (kontrollü sözlük terimi: çok dilli ad + terim kimliği), **Genre** ve makine-okunabilir YAML/JSON *TechReference 2025.1* (`iptc-pmd-techreference_2025.1.yml`) [4] özellikleri, yerel albüm taksonomisinin Lightroom, DigiKam, Immich ve PhotoPrism gibi araçlara kayıpsız aktarılmasını sağlar.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/database.py` (`vision_analyses.primary_domain`, `tags_json`): Şu an proje-içi etiketler yalnızca `data/organizer.db` içinde yaşar; dışa aktarım sırasında IPTC `CV-Term` veya XMP `lr:hierarchicalSubject` eşlemesi henüz yoktur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-049` (`P2` — 13 `PrimaryDomain` → IPTC `CV-Term` / XMP Hiyerarşik Eşleme Tablosu):** Salt-okunur dışa aktarım ve XMP sidecar üretiminde her `PrimaryDomain` ve kullanıcı `taxonomy.yaml` alt-kavramını standart `skos:broader` yoluna (`hobby_tech|3d_printing`) ve IPTC `CV-Term` yapısına eşleyen deterministik harita ekle.
- **`GO-050` (`P2` — Çevrimdışı SKOS Bütünlük Doğrulayıcısı (`doctor` + `pytest`)):** Kullanıcı `taxonomy.yaml` dosyasında döngüsel `broader` referanslarını, dil başına çift `prefLabel` ihlalini (SKOS S14) ve tarihli etiket girişlerini (`validate_thematic_album_title`) çevrimdışı doğrulayan şema testi ekle.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Kişiselleştirme ve Doğruluk:** `GO-046` (TnT-LLM alt-taksonomi keşfi) ve `GO-047` (SKOS `taxonomy.yaml`), genel-amaçlı 13 kategoriyi bozmadan fotoğrafçının kendi yaşam tarzına (hobi, meslek, spor) uyarlanabilir 2. seviye yapı kazandırır.
2. **Taşınabilirlik:** IPTC 2025.1 + SKOS uyumu (`GO-049`), kullanıcının Google Fotoğraflar dışına çıktığında da tüm kategori emeğini kaybetmemesini sağlar.
3. **Sıfır Kırılma Riski:** Çekirdek `PrimaryDomain` `Literal` şeması korunur; `taxonomy.yaml` tamamen isteğe bağlıdır.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-179` | Shen, J., Shen, Z., Xiong, C., Wang, C., Wang, K., & Han, J. (2020). *TaxoExpan: Self-supervised Taxonomy Expansion with Position-Enhanced Graph Neural Network* | Hakemli Makale (WWW 2020 / arXiv) | Yüksek | [arXiv:2001.09522](https://arxiv.org/abs/2001.09522) |
| [2] | `K-179` | Wan, M., Safavi, T., Jauhar, S. K., Kim, Y., Counts, S., et al. (2024). *TnT-LLM: Text Mining at Scale with Large Language Models* | Hakemli Makale (Microsoft Research / KDD 2024, arXiv) | Yüksek | [arXiv:2403.12173](https://arxiv.org/abs/2403.12173) |
| [3] | `K-180` | W3C — *SKOS Simple Knowledge Organization System Reference* (§5 Lexical Labels, §8 Semantic Relations, Integrity S13–S14) | Resmî Standart (W3C Recommendation) | Yüksek | [W3C SKOS Reference](https://www.w3.org/TR/skos-reference/) |
| [4] | `K-181` | IPTC — *Photo Metadata Standard (Core & Extension 2025.1 TechReference & CV-Term About Image)* | Resmî Endüstri Standardı (IPTC / ISO 16684 XMP) | Yüksek | [IPTC Photo Metadata](https://iptc.org/standards/photo-metadata/iptc-standard/) |
