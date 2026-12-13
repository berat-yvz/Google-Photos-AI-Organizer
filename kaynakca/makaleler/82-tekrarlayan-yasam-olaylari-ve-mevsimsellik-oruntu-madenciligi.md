# Alan 82: Tekrarlayan Yaşam Olayları ve Mevsimsellik Örüntü Madenciliği

- **Katalog ID:** `K-170`, `K-171`, `K-172`
- **Kategori:** Makale Sentezi — Zaman Serisi, Dairesel İstatistik ve Kişisel Olay Madenciliği (`makaleler/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 82 (Konu 271, 272, 273)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli Dergi/Konferans Makaleleri ve Resmî Kütüphane Dokümantasyonu — JASA 2012, ICCV 2013, Signal Processing / arXiv 2018, SciPy)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/event_segmenter.py`, `src/cluster_planner.py`, `src/clustering.py`, `src/safety.py`

---

## Kısa Özet

Çok yıllık (3–15 yıl) kişisel fotoğraf kütüphanelerinde pek çok anı tek seferlik değil, **döngüsel ve tekrarlayan (recurring)** bir yapı gösterir: her yıl aynı haftada kutlanan aile doğum günleri, her yaz gidilen sahil tatili, her kış yapılan kayak veya her hafta sonu tekrarlanan spor/doğa yürüyüşleri. Mevcut `src/event_segmenter.py` yalnızca ardışık fotoğraflar arasındaki yerel zaman boşluğuna (*PhotoTOC* `MOM_*`) ve kısa süreli gezi sürekliliğine (`TRIP_*`, `max_gap_hours=36`) bakar; yıllar arası döngüsel örüntüleri modellemez. Bu belge; **Stopwatch HMM (Bossard vd., ICCV 2013)** [1], **PELT doğrusal zamanlı değişim noktası tespiti (Killick vd., JASA 2012)** [2], **çevrimdışı değişim noktası derlemesi (Truong vd., 2018)** [3] ve **dairesel Von Mises istatistiği (`scipy.stats.vonmises`)** [4] temelleriyle **tarih/dönem yasağını (`validate_thematic_album_title`) kesinlikle bozmadan** tekrarlayan yaşam olaylarının tematik albüm birleştirmede nasıl kullanılacağını tanımlar.

---

## 271. Seyrek ve Patlamalı (Burst) Fotoğraf Akışlarında Olay Modellemesi (`K-170`)

### 1. Literatür ve Teknik Bulgular

- **Stopwatch Hidden Markov Model — SHMM (Bossard, Guillaumin & Van Gool, ICCV 2013) [1]:** Yazarlar, 61.000'den fazla görüntü ve 807 koleksiyon içeren, 14 sosyal olay sınıfıyla etiketlenmiş *Personal Photo Collections (PEC)* veri setini tanıtmış; kişisel fotoğrafların videolardan farklı olarak zaman içinde **seyrek ve patlamalar (bursts) halinde** çekildiğini göstermiştir. Önerilen **Stopwatch HMM**, gizli alt-olay durumları arasındaki geçiş olasılıklarını ardışık iki fotoğraf arasındaki zaman boşluğunun ($\Delta t$) fonksiyonu olarak parametreleştirir [1].
- **Doğrusal Maliyetli Değişim Noktası Tespiti — PELT (Killick, Fearnhead & Eckley, JASA 2012) [2][3]:** Çok yıllık bir fotoğraf zaman çizelgesinde çekim temposu veya baskın yaşam evresi (ör. üniversite → iş hayatı → ebeveynlik) değiştiğinde, cezalandırılmış olabilirlik (penalized likelihood / MDL) maliyetini $O(N^2)$ yerine ılımlı koşullar altında **doğrusal $O(N)$ maliyetle** tam çözen **PELT** (*Pruned Exact Linear Time*) algoritması, ikili bölümlemeye (Binary Segmentation) kıyasla anlamlı ölçüde daha doğru sınırlar bulur [2]. Truong vd. (2018) çevrimdışı değişim noktası yöntemlerinin maliyet fonksiyonu ve arama stratejisi taksonomisini sistematik olarak sunmuştur [3].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/event_segmenter.py` (`segment_photo_moments`, satır 20–98): PhotoTOC adaptif log-gap eşiği (`k_factor=17.0`, `half_window=10`, `min_split_seconds=900`, `max_keep_seconds=21600`) ve 2 km mekânsal sıçramayla anı (`MOM_*`) sınırları çıkarır.
- `src/event_segmenter.py` (`segment_trip_episodes`, satır 101–187): Şehir dışı fotoğrafları `max_gap_hours=36.0` ve `max_city_jump_km=150.0` ile `TRIP_*` bölümlerine bağlar.
- **Boşluk:** Bir fotoğraf kümesinin *tek seferlik dar bir olay mı* (ör. 1 günlük düğün) yoksa *yıllar boyu tekrarlanan döngüsel bir tema mı* (ör. 5 farklı yılın doğum günleri veya 4 farklı yılın doğa yürüyüşleri) olduğu yalnızca ham `span_days` ile ayırt edilmeye çalışılır; çok yıllı tekrarlama frekansı modellenmez.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-031` (`P1` — `infer_cluster_archetype` İçinde Çok-Yıllı Tekrarlama (Recurrence) Özelliği):** `src/event_segmenter.py` içindeki `infer_cluster_archetype` fonksiyonuna kümenin kaç farklı takvim yılında ve kaç ayrı `MOM_*` anısında görüldüğünü ölçen `distinct_years` ve `distinct_moments` metriklerini ekle. Tek bir yılda 1–3 günde çekilen yüksek yoğunluklu kümeler `event_celebration` olarak dar kalırken, ≥2 farklı yılda benzer tarih/kişi/mekânda tekrarlanan kümeler *"tekrarlayan tematik çatı"* (`ongoing_theme` veya tekrarlayan kutlama) olarak sınıflandırılsın — **albüm başlığı daima tarihsiz kalır** (`validate_thematic_album_title`).

---

## 272. Dairesel İstatistik (Von Mises) ile Mevsimsellik ve Yıllık Döngü Tespiti (`K-171`)

### 1. Literatür ve Teknik Bulgular

- **Dairesel (Circular) Zaman Temsili — Von Mises Dağılımı (`scipy.stats.vonmises`) [4]:** Yılın günü ($d \in [1, 365]$) veya haftanın günü doğrusal değil **dairesel** bir değişkendir (31 Aralık ile 1 Ocak doğrusal eksende 364 gün uzak görünse de dairesel olarak 1 gün uzaktır). Her fotoğrafın yıllık açısı $\theta_i = 2\pi \cdot \text{doy}_i / 365.25$ olarak kodlandığında, **Von Mises** dağılımının ortalama açısı ($\mu = \text{loc}$) ve **yoğunlaşma parametresi ($\kappa = \text{kappa}$)** [4] ile ortalama bileşke vektör uzunluğu ($\bar{R} \in [0, 1]$):
  $$\bar{R} = \frac{1}{n}\sqrt{\left(\sum_{i=1}^n \cos \theta_i\right)^2 + \left(\sum_{i=1}^n \sin \theta_i\right)^2}$$
  bir kümenin yılın belirli bir döneminde yoğunlaşıp yoğunlaşmadığını (ör. yüksek $\bar{R} > 0.75$ → yıllık doğum günü / kış kayağı / yaz tatili) veya yılın tamamına homojen dağıldığını ($\bar{R} < 0.25$ → evcil hayvan / günlük yemek) tek bir $O(n)$ hesapla ayırt eder.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/clustering.py` (`build_multiview_similarity_matrix`): Şu an yalnızca doğrusal zaman yakınlığını (`MOM_*`, `TRIP_*`) ödüllendirir; aynı kişi veya mekânla **her yıl aynı takvim haftasında** (±7 gün, $\cos(\theta_i - \theta_j) \approx 1$) tekrarlanan kutlamalar arasında hiçbir zaman-döngüsü bağı kurmaz.
- `src/safety.py` (`validate_thematic_album_title`): Başlıklarda yıl, ay, sayısal tarih veya *"Yaz Anıları"* / *"Kış 2025"* gibi dönemsel etiketleri kesin olarak yasaklar. Dairesel istatistik çıktısı (`seasonal_concentration_R`) bu yüzden **asla başlık metnine mevsim/ay olarak yazılmaz**; yalnızca kümeleme skoru ve arketip sınıflandırması için iç sinyal olarak kullanılır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-032` (`P1` — Yıllık Dairesel Yoğunlaşma ($\bar{R}$) Sinyali ve Doğum Günü / Geleneksel Etkinlik Birleştirme):** `src/event_segmenter.py` içinde `scipy` / `math` ile dairesel bileşke uzunluğu $\bar{R}$ ve dairesel yayılımı hesapla. Aynı `PERSON_XX` grubunu ve `celebration` alanını paylaşan, farklı yıllarda ancak $\Delta\theta \le \pm 7\text{ gün}$ içinde tekrarlanan kutlama anılarına `build_multiview_similarity_matrix` içinde hafif bir döngüsel bağ artışı (`recurring_event_boost`, ör. `+0.06`) uygula.
- **`GO-033` (`P2` — `exclude_narrow_event_albums` Kuralında Çok-Yıllı Koruma):** `src/safety.py` (`explain_existing_album_eligibility`) mevcut albümleri `narrow_event_max_span_days: 4.0` ile dondururken, dairesel analizle her yıl güncellenen geleneksel albümlerin (ör. "Aile Doğum Günleri" gibi çok yıllı albümlerin) yanlışlıkla tek-olay sanılıp dondurulmasını önleyen `distinct_years >= 2` korumasını doğrula ve belgele.

---

## 273. Yaşam Dönemi Sınırları (PELT) ve Tarihsiz Tematik Çatı Dengesi (`K-172`)

### 1. Literatür ve Teknik Bulgular

- **Yaşam Çizelgesi Değişim Noktaları (PELT) [2][3]:** Kullanıcının çekim sıklığı, baskın `geo_city` veya baskın `PERSON_XX` bileşimi zaman içinde ani kaymalar gösterir (taşınma, mezuniyet, yeni evcil hayvan). Aylık fotoğraf yoğunluğu + baskın şehir/kişi dağılımı üzerinde $O(N)$ PELT değişim noktası tespiti [2], bu geçişleri yerel CPU'da milisaniyeler içinde çıkarabilir.
- **Tarih Yasağı ile Uyumlu Kullanım:** Tespit edilen dönem sınırları *"2021–2023 Dönemi"* gibi tarihli albüm üretmek için değil, **aynı mekân/tema içindeki farklı yaşam bağlamlarının** (ör. "Evcil Hayvan" albümünde eski vs yeni dost veya "Kampüs Hayatı" vs "İş Seyahatleri") ayrım kalitesini artırmak için kullanılır.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/geo_intelligence.py` (`infer_home_bases`): Ev üssü tespiti yapar; ancak taşınma dönemlerini PELT ile bölerek iki ayrı dönem ev üssünü zaman çizelgesinde keskinleştirebilir.
- `src/cluster_planner.py` (`name_umbrella_clusters`): Küme özetlerini (`cluster_briefs`) LLM'e gönderirken tarih tokenlarını `strip_date_tokens` ile temizler.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-034` (`P2` — Aylık Kütüphane Profilinde PELT Değişim Noktası Özeti):** `src/geo_intelligence.py` veya `src/event_segmenter.py` içinde yalnızca yerel SQLite `taken_at_ms` + `geo_city` zaman serisi üzerinde hafif değişim noktası tespitiyle kullanıcının taşınma/seyahat evrelerini çıkar ve `home_base` ayrımını keskinleştir.
- **`GO-035` (`P2` — Tarihsiz Tekrarlayan Tema Regresyon Testi):** `tests/` altında 3 farklı yıla yayılmış aynı haftadaki doğum günü ve yaz tatili sentetik verisiyle, (a) doğru birleştirmeyi ve (b) üretilen başlığın `validate_thematic_album_title` kuralından %100 tarihsiz geçtiğini çevrimdışı `pytest` ile doğrula.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Doğruluk:** Çok yıllık arşivlerde her yıl tekrarlanan aile/kutlama/tatil anıları parçalanmadan doğru tematik çatı altında toplanır (`GO-031`, `GO-032`).
2. **Sıfır API Maliyeti ve Hız:** Dairesel $\bar{R}$ hesabı (`math.sin`/`cos` veya `scipy.stats.vonmises`) ve $O(N)$ PELT tamamen yerel CPU'da `<5 ms` içinde çalışır.
3. **Proje Kurallarına Tam Uyum:** Tarih/dönem yasağı (`validate_thematic_album_title`), gizlilik (`send_person_names_to_llm: false` — yalnızca `PERSON_XX`) ve yıkıcı-olmayan garanti harfiyen korunur.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-170` | Bossard, L., Guillaumin, M., & Van Gool, L. (2013). *Event Recognition in Photo Collections with a Stopwatch HMM* (PEC Dataset, 61K+ images) | Hakemli Makale (IEEE ICCV 2013) | Yüksek | [CVF Open Access ICCV 2013](https://openaccess.thecvf.com/content_iccv_2013/html/Bossard_Event_Recognition_in_2013_ICCV_paper.html) |
| [2] | `K-172` | Killick, R., Fearnhead, P., & Eckley, I. A. (2012). *Optimal Detection of Changepoints with a Linear Computational Cost* (PELT) | Hakemli Makale (JASA Vol. 107, No. 500) | Yüksek | [arXiv:1101.1438](https://arxiv.org/abs/1101.1438) |
| [3] | `K-172` | Truong, C., Oudre, L., & Vayatis, N. (2018). *Selective Review of Offline Change Point Detection Methods* | Hakemli Derleme (Signal Processing / arXiv) | Yüksek | [arXiv:1801.00718](https://arxiv.org/abs/1801.00718) |
| [4] | `K-171` | SciPy Developers — *`scipy.stats.vonmises` Circular Distribution Reference* | Resmî Kütüphane Dokümantasyonu | Yüksek | [SciPy vonmises](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.vonmises.html) |
