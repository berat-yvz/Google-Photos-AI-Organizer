# Domain 44: Açıklanabilir Yapay Zeka (XAI), Çoklu-Görünüm Skor Ayrıştırması ve Albüm Atama Gerekçelendirme

**Kapsam:** Bu doküman, Google Photos AI Organizer projesinde fotoğrafların neden belirli bir albüme atandığını, neden `unassigned_review` havuzuna düştüğünü ve model güven/belirsizlik sinyallerinin fotoğraf odaklı (photo-first) web önizleme arayüzünde görsel karmaşa yaratmadan nasıl sunulacağını ele alan akademik literatür sentezini, mevcut kod tabanı analizini ve P0/P1/P2 mühendislik önerilerini içerir.

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Çoklu-Görünüm Skor Ayrıştırması ve Özellik Katkı Analizi (Multi-View Score Decomposition & Feature Attribution)

Modern fotoğraf albümü kümeleme sistemleri tek bir gömme (embedding) uzayına değil; anlamsal/görsel benzerlik, zamansal yakınlık, coğrafi konum ve kişi eş-oluşumu (co-occurrence) gibi birden fazla görünümden (multi-view) üretilen hibrit benzerlik graflarına dayanır. Kullanıcıya yalnızca tek bir skaler benzerlik değeri (ör. `0.78`) göstermek, kararın arkasındaki gerekçeyi gizler.

* **SHAP ve Toplamsal Özellik Katkısı (Additive Feature Attribution):** Lundberg ve Lee (2017), karmaşık model çıktılarını yerel olarak doğrusal ve toplamsal bir açıklama modeliyle ifade eden **SHAP (SHapley Additive exPlanations)** çerçevesini tanımlamıştır:
  $$g(z') = \phi_0 + \sum_{i=1}^{M} \phi_i z'_i$$
  Bu formülasyon, kooperatif oyun teorisindeki Shapley değerlerini temel alarak üç aksiyomu garanti eder: **Yerel Doğruluk (Local Accuracy)** ($\sum \phi_i = f(x) - E[f(x)]$), **Tutarlılık (Consistency)** ve **Eksiklik (Missingness)**. Hibrit benzerlik graflarında her bir görünüm (anlamsal kosinüs benzerliği, zamansal an/oturum artışı, gezi bölümü artışı, kişi Jaccard katkısı) zaten doğrusal/toplamsal bir bileşen olarak kurgulandığında, kesin (exact) katkı ayrıştırması $O(1)$ ek maliyetle elde edilebilir.
* **Çoklu-Görünüm Konsensüs Grafından Kullanıcıya Açıklama:** Çoklu-görünüm kümelemede her görünüm ayrı bir benzerlik matrisi veya kenar ağırlığı üretir ve bunlar bir konsensüs grafında birleştirilir. Açıklanabilirlik katmanı, bir fotoğrafın $A$ albümüne atanma skorunu bileşenlerine ayırarak (ör. *Anlamsal +0.52, Gezi Bağlamı +0.12, An Yakınlığı +0.08, Kişi Eşleşmesi +0.06*) kullanıcının "sistem görselden mi yoksa sadece aynı kişi/konumdan mı eşleştirdi?" sorusuna doğrudan yanıt verir.
* **Açıklanabilir Kümeleme Maliyeti ve Yapısal Şeffaflık:** Dasgupta ve ark. (2020), küme atamalarının eksen-hizalı eşik karar ağaçlarıyla (threshold decision trees) açıklanabilir kılınmasının teorik sınırlarını incelemiş ve tam açıklanabilirliğin kümeleme maliyetinde en az $\Omega(\log k)$ yaklaşım bedeli doğurduğunu göstermiştir. Bu nedenle pratik sistemlerde (özellikle yüksek boyutlu CLIP/SigLIP/metin gömmelerinde) kümelemeyi kısıtlamak yerine, hibrit benzerlik grafındaki görünüm katkılarının ve eşik kurallarının **post-hoc toplamsal ayrıştırması** hem küme kalitesini korur hem de tam şeffaflık sağlar.

### 1.2 İnsan Döngüsünde Triyajda Karşı-Olgusal ve Kural-İzi Açıklamaları (Counterfactual & Rule-Trace Explanations)

Fotoğraf triyajında kullanıcılar genellikle "sistem neden çalıştı?" sorusundan ziyade **"bu fotoğraf neden X albümüne değil de İnceleme Bekleyenler (`unassigned_review`) grubuna düştü?"** sorusunu sorar.

* **Karşıtsal (Contrastive) ve Seçici Açıklamalar (Miller, 2019):** Tim Miller'ın sosyal bilimler temelli XAI derlemesi (*Artificial Intelligence*, 2019), insan açıklamalarının dört temel özelliğini vurgular:
  1. **Karşıtsallık (Contrastive):** İnsanlar "Neden $P$?" yerine "Neden $Q$ yerine $P$?" (*foil* / beklenti karşıtlığı) sorusunu sorar.
  2. **Seçicilik (Selectivity):** Tüm nedensel zinciri veya 20 farklı parametreyi dökmek bilişsel yük yaratır; insanlar 1 veya 2 belirleyici nedeni tercih eder.
  3. **Sosyal/Diyalogsal Yapı:** Açıklama, kullanıcının zihinsel modeliyle uyumlu doğal dilde sunulmalıdır.
  4. **Olasılıktan Çok Nedensellik:** "Skor %31" demek yerine "Eşik değer olan 0.32'nin altında kaldığı için ayrıldı" demek çok daha yüksek kavranabilirlik sunar.
* **Karşı-Olgusal Açıklamalar (Wachter ve ark., 2017):** Kara kutu modellerin iç matematiğini açmadan hesap verebilirlik sağlayan **karşı-olgusal (counterfactual) açıklamalar**, sonucu değiştirecek en küçük eylemi veya koşul değişimini tarif eder (*"Eğer X koşulu sağlansaydı karar Y olurdu"*). Triyaj arayüzünde karşı-olgusal ve **kural-izi (rule-trace)** açıklamalarının birleşimi şu biçimde çalışır:
  * *Kural-İzi:* "Küme içi tutarlılık eşik altında (`cohesion = 0.29 < 0.32`) olduğu için `unassigned_review` olarak işaretlendi."
  * *Karşı-Olgusal:* "En yakın aday albüm *Kapadokya Gezisi* (`sim = 0.34`); atama eşiği `0.38` olsaydı veya aynı 45 dk / 500 m çekim oturumundaki fotoğrafların en az %70'i bu albümde olsaydı otomatik atanacaktı."
* **Aşırı Güven Tuzağı (Bansal ve ark., CHI 2021):** Bansal ve ark., açıklamaların her zaman insan-YZ takım performansını artırmadığını; aksine iyi sunulan açıklamaların kullanıcıda **kör uyumu (blind compliance / overreliance)** tetikleyebildiğini göstermiştir. Kullanıcılar YZ yanlış olduğunda bile açıklamaya ikna olup hatayı onaylayabilmektedir. Bu bulgu, triyaj arayüzünde açıklamaların "ikna edici" değil **doğrulanabilir ve karşıtsal** (ör. neden reddedildiğini veya sınırda kaldığını açıkça gösteren) biçimde tasarlanmasını zorunlu kılar.

### 1.3 Web Galerilerinde Güven Kalibrasyonu ve Belirsizlik Görselleştirmesi

Ham kosinüs benzerlikleri veya LLM/VLM güven puanları doğrudan olasılık olarak yorumlanmamalıdır; çünkü modern derin ağlar sistematik olarak **aşırı güvenli (overconfident)** olma eğilimindedir.

* **Platt Scaling ve Temperature Scaling (Guo ve ark., ICML 2017):** Platt (1999), SVM karar değerlerini lojistik regresyonla kalibre etmeyi önermiştir. Guo ve ark. (2017), modern derin sinir ağlarında tek parametreli **Temperature Scaling** ($\hat{q}_i = \max_p \sigma(z / T)$) yönteminin doğruluk sıralamasını (`argmax`) hiç bozmadan Beklenen Kalibrasyon Hatasını (ECE) en düşük overfitting riskiyle azalttığını kanıtlamıştır. Benzerlik skorlarının (`similarity_score`) kullanıcıya güven bandı olarak sunulmadan önce tarihsel onay/ret (approve/exclude) verisi üzerinde kalibre edilmesi gerekir.
* **Konformal Tahmin Kümeleri (Conformal Prediction Sets):** Angelopoulos ve Bates (2021), dağılımdan bağımsız (distribution-free) ve sonlu örneklem garantili belirsizlik ölçümü sağlayan konformal tahmin çerçevesini sistemleştirmiştir. Belirsiz veya sınırda kalan bir örnek için tek bir tahmin yerine $1 - \alpha$ kapsama garantili **aday kümesi** (ör. `{Kapadokya, Göreme, Belirsiz}`) üretilir. Cresswell ve ark. (ICML 2024), ön-kayıtlı kontrollü bir kullanıcı çalışmasında konformal tahmin kümelerinin sabit boyutlu top-$k$ önerilere kıyasla insan karar doğruluğunu istatistiksel olarak anlamlı biçimde artırdığını göstermiştir.
* **Güven Kalibrasyonu ve Tamamlayıcı Bilgi (Zhang ve ark., FAT* 2020):** Zhang, Liao ve Bellamy (2020), güven skoru göstermenin insan güvenini kalibre etmede yerel özellik açıklamalarından daha etkili olduğunu, ancak güven kalibrasyonunun tek başına doğruluğu artırmadığını; kullanıcının hatayı düzeltebilmesi için **tamamlayıcı bağlama** (fotoğrafın kendisi, çekim zamanı, konum, alternatif aday albümler) erişebilmesi gerektiğini ortaya koymuştur.
* **Görsel Karmaşa Olmadan Belirsizlik Sunumu (Amershi ve ark., CHI 2019):** Microsoft İnsan-YZ Etkileşim İlkeleri'nden **G2** (*Sistemin ne kadar iyi yapabildiğini netleştir*), **G10** (*Şüphe durumunda kapsamı daralt / kullanıcıya sor*) ve **G11** (*Sistemin neden bunu yaptığını açıkla*), fotoğraf galerisi gibi görsel yoğun arayüzlerde **Aşamalı Açıklama (Progressive Disclosure)** ilkesiyle uygulanmalıdır:
  * **1. Katman (Kart Grid — Sıfır/Minimal Karmaşa):** Yalnızca istisnai/belirsiz durumlarda (ör. düşük güven bandı veya oturum düzeltmesi) küçük, anlamsal renkli bir nokta/rozet (`Düşük Güven`, `Oturum Eşlemesi`); yüksek güvenli atamalarda fotoğrafı kapatan rozetlerden kaçınılır.
  * **2. Katman (Hover / Tooltip veya Lightbox Özet Şeridi):** Tek satırlık karşıtsal özet (*"Benzerlik 0.68 · Anlamsal + Kişi eşleşmesi"*).
  * **3. Katman (Lightbox Detay Paneli — İsteğe Bağlı):** Çoklu-görünüm skor ayrıştırma çubuğu, kural-izi/karşı-olgusal açıklama ve konformal alternatif aday albüm listesi.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımızda açıklanabilirlik altyapısının temel veri alanları halihazırda mevcuttur, ancak hem bileşen ayrıştırması hem de arayüz sunumu açısından önemli boşluklar bulunmaktadır:

1. **Veri Modelleri (`src/models.py`):**
   * `PlanActionItem` sınıfı `similarity_score: float | None = None`, `reason: str | None = None` ve `archetype: str | None = None` alanlarını taşır. Ancak çoklu-görünüm katkılarını (anlamsal, an, gezi, kişi) veya kalibre edilmiş güven bandını/konformal alternatif adayları taşıyan yapısal bir alan (ör. `score_breakdown` veya `candidate_alternatives`) henüz yoktur.
   * `UnassignedClusterSummary` sınıfı `best_candidate_album: str | None` ve `best_similarity: float` alanlarını tutsa da, reddedilme eşiğiyle olan farkı (karşı-olgusal marj) veya kural-izini yapısal olarak saklamaz.

2. **Çoklu-Görünüm Benzerlik ve Kurallar (`src/clustering.py` & `src/cluster_planner.py`):**
   * `build_multiview_similarity_matrix` (`src/clustering.py`), ABTT/kosinüs anlamsal benzerliği üzerine doğrusal olarak `moment_boost` (varsayılan `0.08`), `trip_boost` (varsayılan `0.12`) ve kişi Jaccard ağırlıklı `people_boost` (varsayılan `0.10`) ekler; ayrıca farklı gezi şehirleri arasında `cannot_link` uygular. Yani **toplamsal (additive) skor yapısı kodda zaten vardır**, ancak `PlanActionItem` üretilirken bu alt bileşenler kaydedilmemektedir.
   * `apply_cohesion_guard` (`src/clustering.py`), `min_member_sim` ve `min_cohesion` eşiklerinin altında kalan kümeleri eler; `src/cluster_planner.py` bunları `reason=f"Küme içi tutarlılık eşik altında (cohesion={cohesion_val:.2f})"` metniyle `unassigned_review` grubuna yönlendirir. Benzer şekilde boyut/eşik dışı kalan mikro kümeler `reason=f"Küme ({len(members)}<{m_min_size}) eşik ({stage3_merge_threshold:.2f}) altında kaldı"` metnini alır.
   * `apply_session_smoothing` (`src/clustering.py`), `max_gap_minutes=45`, `max_distance_meters=500.0`, `min_session_size=3` ve `majority_ratio=0.70` parametreleriyle `unassigned_review` karelerini baskın oturum albümüne çeker. Bu kural geçersiz kılması (override) kullanıcıya açık bir kural-izi ve geri alma bağlamıyla sunulabilir.

3. **Web Önizleme Arayüzü (`src/templates/preview.js` & `preview.html` & `preview.css`):**
   * `preview.js` içinde `it.similarity_score` sıralama ve `"Low Confidence"` (`onlyLowSim`) filtresinde, `it.reason` ise `onlyJudgeApproved` filtresinde ve `plan.json` dışa aktarımında kullanılmaktadır.
   * Ancak `#lb-meta` (Lightbox meta listesi) şu anda yalnızca `Albüm`, `Özet`, `Konum` ve `Dosya` satırlarını göstermekte; **`it.reason` metnini, `similarity_score` değerini veya skor ayrıştırmasını kullanıcıya hiç göstermemektedir.**

---

## 3. P0 / P1 / P2 Önerileri

### P0 — Hemen Uygulanabilir (Düşük Maliyet, Yüksek Etki)
1. **Lightbox İçinde `reason` ve Eşik Bağlamını Göster (`src/templates/preview.js`):**
   * `#lb-meta` listesine `Gerekçe` (`it.reason`) ve `Güven / Benzerlik` (`it.similarity_score`) satırlarını ekleyin. Böylece mevcut `cluster_planner.py` tarafından halihazırda üretilen kural-izi mesajları (`cohesion=...`, `eşik altında kaldı`, `Vision + ABTT+CSLS`, `Oturum düzeltmesi`) kullanıcıya görünür hale gelir.
2. **Fotoğraf Odaklı Triyaj İçin Tekil Belirsizlik Rozeti (`preview.js` + `preview.css`):**
   * Kart gridinde tüm fotoğraflara rozet basmak yerine, yalnızca `action_type === "unassigned_review"` veya `similarity_score < threshold` olan kartlarda sağ üst/alt köşede sade bir güven bandı göstergesi (ör. `Sınırda`) kullanın (Amershi G10 + görsel hijyen).
3. **Karşıtsal / Karşı-Olgusal `unassigned_review` Mesajları (`src/cluster_planner.py`):**
   * `unassigned_review` gerekçe metinlerini Miller (2019) ilkelerine göre karşıtsal hale getirin: *"En yakın aday: 'Kapadokya' (0.34), ancak atama eşiği 0.38 olduğu için incelemeye ayrıldı."*

### P1 — Kısa Vadeli Mimari İyileştirme
4. **Çoklu-Görünüm Skor Ayrıştırması (`score_breakdown`) Kaydı (`src/models.py`, `src/clustering.py`, `src/cluster_planner.py`):**
   * `PlanActionItem` modeline `score_breakdown: dict[str, float] | None = None` (ör. `{"semantic": 0.54, "moment": 0.08, "trip": 0.12, "people": 0.06}`) alanı ekleyin.
   * `build_multiview_similarity_matrix` ve Stage 3 centroid/medoid eşleştirme aşamalarında bu toplamsal bileşenleri saklayıp Lightbox'ta ince, yatay bir **yığılmış katkı çubuğu (stacked attribution bar)** olarak görselleştirin.
5. **Kural-İzi ve Oturum Düzeltmesi Şeffaflığı (`apply_session_smoothing`):**
   * `apply_session_smoothing` tarafından kurtarılan öğelerin `reason` alanına oturum parametrelerini ve baskın oranı yazın (ör. *"45 dk / 500 m oturumunda %80 çoğunlukla 'Sahil Yürüyüşü' albümüne eklendi"*).

### P2 — Orta/Uzun Vadeli Kalibrasyon ve Konformal Triyaj
6. **Kullanıcı Geri Bildirimiyle Temperature Scaling Kalibrasyonu:**
   * `preview.js` üzerinden gelen kullanıcı onay/ret (`included`, manuel albüm taşıma) sinyallerini veritabanında toplayarak ham `similarity_score` değerlerini tek parametreli Temperature Scaling ($T$) ile kalibre edin; arayüzde ham kosinüs yerine kalibre edilmiş güven bandı (`Yüksek ≥ %85`, `Orta %60–84`, `Düşük < %60`) sunun (Guo ve ark., 2017; Zhang ve ark., 2020).
7. **Sınırda Öğeler İçin Konformal Aday Kümesi (Conformal Candidate Set):**
   * `unassigned_review` veya düşük güvenli `add_to_existing` öğeleri için tek bir `best_candidate_album` yerine, kapsama garantili ilk 2–3 aday albümü Lightbox'ta tek tıkla atanabilir haplar (chips) olarak sunun (Angelopoulos & Bates, 2021; Cresswell ve ark., 2024).

---

## 4. Kaynaklar ve Referanslar

| Yazar / Kurum | Yıl | Başlık / Konu | Yayın / Platform | Bağlantı |
| :--- | :--- | :--- | :--- | :--- |
| Lundberg, S. M. & Lee, S.-I. | 2017 | *A Unified Approach to Interpreting Model Predictions* (SHAP & Toplamsal Özellik Katkısı) | NeurIPS 2017 / arXiv:1705.07874 | https://arxiv.org/abs/1705.07874 |
| Dasgupta, S., Frost, N., Moshkovitz, M. & Rashtchian, C. | 2020 | *Explainable k-Means and k-Medians Clustering* | ICML 2020 / arXiv:2002.12538 | https://arxiv.org/abs/2002.12538 |
| Miller, T. | 2019 | *Explanation in Artificial Intelligence: Insights from the Social Sciences* (Karşıtsal & Seçici Açıklamalar) | Artificial Intelligence / arXiv:1706.07269 | https://arxiv.org/abs/1706.07269 |
| Wachter, S., Mittelstadt, B. & Russell, C. | 2017 | *Counterfactual Explanations without Opening the Black Box: Automated Decisions and the GDPR* | Harvard JOLT / arXiv:1711.00399 | https://arxiv.org/abs/1711.00399 |
| Bansal, G. et al. | 2021 | *Does the Whole Exceed its Parts? The Effect of AI Explanations on Complementary Team Performance* | ACM CHI 2021 / arXiv:2006.14779 | https://arxiv.org/abs/2006.14779 |
| Guo, C., Pleiss, G., Sun, Y. & Weinberger, K. Q. | 2017 | *On Calibration of Modern Neural Networks* (Temperature Scaling) | ICML 2017 / arXiv:1706.04599 | https://arxiv.org/abs/1706.04599 |
| Angelopoulos, A. N. & Bates, S. | 2021 | *A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty Quantification* | Foundations and Trends / arXiv:2107.07511 | https://arxiv.org/abs/2107.07511 |
| Cresswell, J. C., Sui, Y., Kumar, B. & Vouitsis, N. | 2024 | *Conformal Prediction Sets Improve Human Decision Making* | ICML 2024 / arXiv:2401.13744 | https://arxiv.org/abs/2401.13744 |
| Zhang, Y., Liao, Q. V. & Bellamy, R. K. E. | 2020 | *Effect of Confidence and Explanation on Accuracy and Trust Calibration in AI-Assisted Decision Making* | ACM FAT* 2020 / arXiv:2001.02114 | https://arxiv.org/abs/2001.02114 |
| Amershi, S. et al. | 2019 | *Guidelines for Human-AI Interaction* (G2, G10, G11 & Aşamalı Açıklama) | ACM CHI 2019 | https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/ |
