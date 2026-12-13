# Alan 81: Çevrimdışı Altın-Set Değerlendirme ve Regresyon Kapıları

- **Katalog ID:** `K-167`, `K-168`, `K-169`
- **Kategori:** Kıyaslama (Benchmark) ve Sürekli Entegrasyon Kalite Kapıları (`benchmarklar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 81 (Konu 268, 269, 270)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli Makaleler ve Resmî Kütüphane Dokümantasyonu — EMNLP-CoNLL 2007, JMLR 2010, Foundations and Trends in ML 2010, scikit-learn)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `tests/test_phase6_benchmark_and_hygiene.py`, `src/maintenance.py`, `src/clustering.py`, `src/cluster_planner.py`, `.github/workflows/ci.yml`

---

## Kısa Özet

Google Photos AI Organizer'da `config.yaml` eşikleri (`abtt_top_components`, `csls_auto_match_threshold`, `min_cluster_cohesion_abtt`), çok görünümlü ağırlıklar veya kümeleme algoritması (`agglomerative` / `hdbscan` / `finch`) değiştirildiğinde, kalitenin artıp artmadığını canlı Google Fotoğraflar ve Gemini API'si çağırmadan nesnel olarak ölçmek şarttır. Mevcut `tests/test_phase6_benchmark_and_hygiene.py` yalnızca 30 fotoğraflık, 5 dengeli kümeden oluşan küçük bir sentetik test içerir ve şans-düzeltmesiz `NMI` kullanır. Bu belge; **Rosenberg & Hirschberg (EMNLP-CoNLL 2007)** [1], **Vinh, Epps & Bailey (JMLR 2010)** [2], **scikit-learn §2.3.11** [3] ve **von Luxburg (2010)** [4] temelleriyle **sıfır canlı API'li çok-senaryolu altın-set (golden-set) değerlendirme hattı**, **küme kararlılığı (stability) ölçümü** ve **CI regresyon kapıları** tasarlar.

---

## 268. Şans-Düzeltmeli ve Hata-Ayrıştırıcı Kümeleme Metrik Paketi (`K-167`)

### 1. Literatür ve Teknik Bulgular

- **Şans Düzeltmesi Zorunluluğu — AMI & ARI (Vinh, Epps & Bailey, JMLR 2010; scikit-learn §2.3.11) [2][3]:** Vinh vd. (2010), bilgi-kuramsal metriklerin özellikle veri boyutu küme sayısına göre küçük veya orta ölçekliyken **şansa göre düzeltilmesinin (correction for chance)** zorunlu olduğunu kanıtlamıştır [2]. `scikit-learn` dokümantasyonu da rastgele etiketlemenin `NMI` ve `V-Measure` üzerinde 0'dan belirgin yüksek değerler üretebildiğini; bu nedenle `ARI` ($[-0.5, 1]$) ve `AMI` ($[0, 1]$, rastgelede $\approx 0$) metriklerinin birincil kıyaslama skoru olarak kullanılmasını önerir [3]:
  $$\text{ARI} = \frac{\text{RI} - \mathbb{E}[\text{RI}]}{\max(\text{RI}) - \mathbb{E}[\text{RI}]}, \qquad \text{AMI} = \frac{\text{MI}(U, V) - \mathbb{E}[\text{MI}]}{\operatorname{mean}(H(U), H(V)) - \mathbb{E}[\text{MI}]}$$
- **Homogeneity, Completeness ve V-Measure ile Hata Teşhisi (Rosenberg & Hirschberg, EMNLP-CoNLL 2007) [1][3]:** Tek bir birleşik skor (ARI/AMI) hatanın yönünü söylemez. **Homogeneity** ($h = 1 - H(C|K)/H(C)$) her albümün tek bir konudan oluşup oluşmadığını (saflık/karışma hatası), **Completeness** ($c = 1 - H(K|C)/H(K)$) ise aynı konunun gereksiz yere birden fazla albüme bölünüp bölünmediğini (parçalanma hatası) ölçer [1][3]. Albüm düzenlemede yanlış fotoğrafları karıştırmak (düşük $h$), bir geziyi ikiye bölmekten (düşük $c$) kullanıcı için daha rahatsız edicidir; bu nedenle $\beta < 1$ (ör. `beta=0.5`) ağırlıklı V-Measure homojenliğe öncelik verir [3].
- **Fowlkes-Mallows İndeksi (FMI) [3]:** $\text{FMI} = \text{TP} / \sqrt{(\text{TP}+\text{FP})(\text{TP}+\text{FN})}$, çift-bazlı kesinlik ve duyarlılığın geometrik ortalaması olarak rastgele atamada $\approx 0$ verir ve büyük/küçük küme karışımlarında ek doğrulama sunar [3].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `tests/test_phase6_benchmark_and_hygiene.py` (satır 26–173): `_build_synthetic_library()` 30 fotoğraf, 5 eşit küme (6'şar kare), 5 boyutlu birim vektör oluşturur ve yalnızca `adjusted_rand_score` (ARI) ile `normalized_mutual_info_score` (NMI) hesaplar.
- **Eksikler:** (1) `AMI`, `homogeneity`, `completeness`, `v_measure(beta=0.5)`, `FMI` ve `coverage_ratio` (`1 - unassigned/N`) raporlanmamaktadır; (2) gerçek kütüphanelerdeki **uzun-kuyruk dengesizliği** (ör. 100 fotoluk gezi + 5 fotoluk mikro-anı + %15 gürültü/aykırı kare), **yüksek boyutlu anizotropik gömme uzayı** (768d) ve **eksik GPS** senaryoları test edilmemektedir.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-026` (`P0` — Çok-Senaryolu Çevrimdışı Altın-Set Kıyaslama Paketi):** `tests/` altında deterministik tohumlu (`seed=42`) en az 4 farklı fotoğraf kütüphanesi profili üreten çevrimdışı değerlendirme paketi ekle: (a) *Dengeli 4-Arketip*, (b) *Uzun-Kuyruk Dengesiz + %15 Aykırı Kare*, (c) *Anizotropik 768d Gömme + Yakın Şehir Gezileri*, (d) *Eksik GPS + Çoklu Kişi Çakışması*. Her senaryoda `ARI`, `AMI`, `Homogeneity`, `Completeness`, `V-Measure(beta=0.5)`, `FMI` ve `Coverage` metriklerini `agglomerative`, `hdbscan` ve `finch` için ayrı ayrı ölç.

---

## 269. Pertürbasyon ve Artımlı Küme Kararlılığı (Clustering Stability) (`K-168`)

### 1. Literatür ve Teknik Bulgular

- **Kümeleme Kararlılığı Kuramı (von Luxburg, 2010) [4]:** Ulrike von Luxburg'un kapsamlı taraması, bir kümeleme algoritmasının farklı alt-örneklemler veya küçük veri pertürbasyonları altında tutarlı bölünmeler üretmesini (**clustering stability**) model/hiperparametre seçimi ve güvenilirlik denetimi için temel bir ölçüt olarak inceler [4].
- **Fotoğraf Kütüphanesinde Pratik Kararlılık Testleri:** Gerçek kullanımda kütüphaneye her hafta yeni 50–200 fotoğraf eklenir. İki kritik kararlılık özelliği çevrimdışı test edilebilir:
  1. **Sıra Değişmezliği (Order Invariance):** Fotoğrafların veritabanından okunma sırası karıştırıldığında (`shuffle`) üretilen iki plan arasındaki simetrik $\text{ARI}(P_1, P_2) \ge 0.95$ olmalıdır.
  2. **Artımlı Kararlılık (Incremental Stability):** Altın-setin %90'ı ile üretilen plan ($P_{90}$) ile %100'ü ile üretilen plan ($P_{100}$) arasındaki ortak fotoğraflar üzerindeki albüm atama tutarlılığı (**churn rate**) düşük kalmalıdır (`ARI >= 0.85`).

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/maintenance.py` (`compare_plan_files`): İki `plan.json` dosyası arasındaki albüm ve fotoğraf farklarını çevrimdışı karşılaştırır. Ancak iki plan arasındaki **ortak fotoğraf atama kararlılığını (`stability_ari`, `reassignment_churn_rate`)** hesaplayan bir metrik çıktı vermez.
- `src/clustering.py` (`finch_cluster`, `apply_cohesion_guard`): Girdi satır sırasına veya eşik salınımlarına karşı kararlılık testi henüz CI'da yoktur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-027` (`P1` — `compare-plans` İçinde Kararlılık (Stability ARI) ve Churn Metriği):** `src/maintenance.py` içindeki `compare_plan_files` fonksiyonuna ortak `media_key` kümesi üzerinde `stability_ari` (iki plan arası küme uyumu) ve `reassignment_rate` (albümü değişen fotoğraf oranı) metriklerini ekle; kullanıcı yeni `config.yaml` ayarlarının mevcut planı ne kadar sarstığını tek komutta görebilsin.
- **`GO-028` (`P1` — Çevrimdışı Sıra-Değişmezlik ve %90→%100 Artımlı Kararlılık CI Testi):** `tests/` altında altın-set üzerinde satır karıştırma (`order_invariance_ari >= 0.95`) ve %90→%100 artımlı ekleme (`incremental_stability_ari >= 0.85`) testlerini çevrimdışı `pytest` kapısı olarak ekle.

---

## 270. Sıfır Canlı API'li CI Regresyon Kapıları ve `eval-offline` Komutu (`K-169`)

### 1. Literatür ve Teknik Bulgular

- **Deterministik Regresyon Kapısı Tasarımı:** Makine öğrenmesi boru hatlarında tek bir metrikte (ör. `coverage`) artış, başka bir metrikte (ör. `homogeneity` veya `safety`) sessiz bozulmaya yol açabilir. Çok-metrikli **Pareto / alt-sınır kapısı (metric floor gate)**:
  - Güvenlik değişmezleri (tarih yasağı, RPC allowlist, PII sızıntısı): **%100 katı geçer/kalır** (sıfır tolerans).
  - Kümeleme kalitesi (`ARI`, `AMI`, `Homogeneity`, `Coverage`): Kayıtlı taban çizgisinden (`baseline_metrics.json`) en fazla $\Delta = -0.02$ sapmaya izin verir; iyileşme olduğunda taban çizgisi bilinçli commit ile güncellenir.
  - Performans bütçesi: 5.000 sentetik vektörde `build_multiview_similarity_matrix` + `finch_cluster` süresi ve tepe RAM kullanımı (RSS) üst sınırla izlenir.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `.github/workflows/ci.yml`: Python 3.11 & 3.13 üzerinde `ruff check` ve `pytest` çalıştırır (sıfır canlı API).
- `main.py` ve `src/maintenance.py`: `doctor`, `estimate`, `compare-plans` komutları vardır; ancak geliştiricinin yerel değişiklik sonrası tüm çevrimdışı değerlendirme senaryolarını tek komutta çalıştırıp JSON/tablo raporu alabileceği bir `eval-offline` (veya `pytest -m benchmark`) akışı henüz standartlaştırılmamıştır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-029` (`P1` — `baseline_metrics.json` Tabanlı CI Kalite Regresyon Kapısı):** `tests/` altında çok-senaryolu altın-set metriklerini (`ARI`, `AMI`, `Homogeneity`, `Completeness`, `Coverage`) sabit bir `baseline_metrics.json` eşiğiyle kıyaslayan ve $\Delta > 0.02$ kalite düşüşünde CI'ı durduran deterministik regresyon testi ekle. (Sıfır canlı API, <3 sn çalışma süresi.)
- **`GO-030` (`P2` — `doctor --eval-offline` veya `scripts/eval_offline.py` Özet Raporu):** Geliştiricilerin yeni eşik veya algoritma denemelerini `agglomerative` / `hdbscan` / `finch` bazında yan yana karşılaştırmasını sağlayan salt-okunur, çevrimdışı Markdown/JSON kıyaslama çıktısı üret.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Mühendislik Hızı ve Güven:** Bundan sonra `GO-001`–`GO-025` gibi algoritmik öneriler kodlanırken "gerçekten iyileşti mi, yoksa başka bir profilde bozuldu mu?" sorusu 3 saniyelik çevrimdışı `pytest` kapısıyla (`GO-026`, `GO-028`, `GO-029`) anında yanıtlanır.
2. **Kullanıcı Güveni:** `compare-plans` içine eklenen `stability_ari` ve `reassignment_rate` (`GO-027`), kullanıcıya ayar değişikliğinin mevcut planı ne kadar değiştirdiğini rakamla gösterir.
3. **Sıfır Maliyet / %100 CI Uyumu:** Hiçbir test canlı Google Fotoğraflar oturumu veya Gemini API anahtarı gerektirmez; `scikit-learn` metrikleri halihazırda `requirements.txt` içinde mevcuttur (sıfır yeni bağımlılık).

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-167` | Rosenberg, A., & Hirschberg, J. (2007). *V-Measure: A Conditional Entropy-Based External Cluster Evaluation Measure* | Hakemli Makale (EMNLP-CoNLL 2007) | Yüksek | [ACL Anthology D07-1043](https://aclanthology.org/D07-1043/) |
| [2] | `K-167` | Vinh, N. X., Epps, J., & Bailey, J. (2010). *Information Theoretic Measures for Clusterings Comparison: Variants, Properties, Normalization and Correction for Chance* | Hakemli Makale (JMLR 2010) | Yüksek | [JMLR v11/vinh10a](https://jmlr.org/papers/v11/vinh10a.html) |
| [3] | `K-167`, `K-169` | scikit-learn Developers — *2.3.11. Clustering Performance Evaluation* (ARI, AMI, Homogeneity/Completeness/V-Measure, FMI) | Resmî Kütüphane Dokümantasyonu | Yüksek | [scikit-learn Eval](https://scikit-learn.org/stable/modules/clustering.html#clustering-performance-evaluation) |
| [4] | `K-168` | von Luxburg, U. (2010). *Clustering Stability: An Overview* | Hakemli Derleme (Foundations and Trends in ML, Vol. 2, No. 3) | Yüksek | [arXiv:1007.1075](https://arxiv.org/abs/1007.1075) |
