# Alan 77: Uzun-Kuyruk Dağılımı ve Mikro-Küme Konsolidasyonu

- **Katalog ID:** `K-155`, `K-156`, `K-157`
- **Kategori:** Makale Sentezi — Açık Dünya Kümeleme ve Dağılım Dengesizliği (`makaleler/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 77 (Konu 256, 257, 258)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli Konferans Makaleleri ve Resmî Kütüphane Dokümantasyonu — CVPR 2019 Oral, CVPR 2022, ICLR 2024, scikit-learn)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/cluster_planner.py`, `src/clustering.py`, `src/event_segmenter.py`, `src/db_schema.py`, `config.yaml`

---

## Kısa Özet

Gerçek kullanıcıların kişisel fotoğraf arşivleri dengeli (uniform) değil, **açık-dünya uzun-kuyruk (open-world long-tailed)** bir dağılım izler: az sayıda baş (head) albüm yüzlerce fotoğraf barındırırken, çok sayıda kuyruk (tail) olayı ve teması 3–14 fotoğraflık mikro-kümeler halinde kalır. Mevcut `config.yaml` eşikleri (`min_album_size: 35`, `min_trip_album_size: 12`, `min_event_album_size: 12`, `min_people_album_size: 15`) albüm kirliliğini önlese de, uzun kuyruktaki meşru anıların büyük bir bölümünü `unassigned_review` havuzuna itebilir. Bu belge; **OLTR** [1], **GCD** [2], **P²OT** [3], **ROLSSL** [4] ve **BIRCH CF-Tree** [5] literatürünü sentezleyerek saflıktan (purity) ödün vermeden mikro-kümelerin kontrollü çatı konsolidasyonunu ve artımlı birikimle (accumulation buffer) albüm mezuniyetini tasarlar.

---

## 256. Kişisel Fotoğraf Arşivlerinde Uzun-Kuyruk (Long-Tail) Dağılımı (`K-155`)

### 1. Literatür ve Teknik Bulgular

- **Açık Dünya Uzun-Kuyruk Tanıma (OLTR, CVPR 2019 Oral) [1]:** Liu vd. (2019), gerçek dünya görsel verilerinin eşzamanlı olarak hem ağır sınıf dengesizliği (head/tail) hem de daha önce görülmemiş açık-küme (open-set) yenilikleri içerdiğini tanımlamıştır. Çalışma, temel zorluğun baş ve kuyruk sınıfları arasında görsel bilgi paylaşımı kurmak ve **kuyruk (az örnekli bilinen) sınıflar ile açık-dünya (yeni) sınıflar arasındaki karışıklığı azaltmak** olduğunu göstermiştir [1].
- **Genelleştirilmiş Kategori Keşfi (GCD, CVPR 2022) [2]:** Vaze vd. (2022), etiketlenmemiş görsel havuzunun hem bilinen (mevcut albümler) hem de tamamen yeni (yeni tematik albümler) kategorilerin bilinmeyen bir karışımından oluştuğu gerçekçi **Generalized Category Discovery (GCD)** problemini formüle etmiş; yarı-denetimli $k$-means ile bilinen sınıf örneklerini mevcut çapalara sabitlerken yeni sınıfları otomatik keşfetmiştir [2]. Bu problem tanımı Google Photos AI Organizer'ın Faz 3 (`run_plan`) mimarisiyle birebir örtüşmektedir.
- **Dengesiz Kümeleme İçin Aşamalı Kısmi Optimal Taşıma (P²OT, ICLR 2024) [3]:** Zhang vd. (2024), klasik derin kümeleme algoritmalarının dengeli (uniform) küme boyutu varsayımı nedeniyle uzun-kuyruk dağılımlarda başarısız olduğunu göstermiş; **Progressive Partial Optimal Transport (P²OT)** ile örnekleri öncelikli dağılım kısıtları altında dengesiz kümelere aşamalı olarak atayan (yüksek güvenli örneklerden başlayarak) bir çerçeve sunmuştur [3].
- **Gerçekçi Açık-Dünya Uzun-Kuyruk Yarı-Denetimli Öğrenme (ROLSSL, 2024) [4]:** He & Li (2024), bilinen ve yeni sınıfların dağılımlarının aynı olduğu varsayımını kaldırarak **iki aşamalı son-işlem logit ayarlaması (dual-stage post-hoc logit adjustment)** önermiş; CIFAR100 ve ImageNet100 üzerinde %50,1'e varan başarım artışı raporlamıştır [4].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/cluster_planner.py` (`run_plan`): Mevcut aktif albümlerle CSLS eşleşmesi yapıp kalan fotoğrafları `agglomerative`, `hdbscan` veya `finch_cluster` ile kümeler; ardından `_cluster_min_size_for(arch)` ile `large_clusters` (`U1`, `U2`...) ve `micro_clusters` (`M1`, `M2`...) ayrımı yapar.
- `src/event_segmenter.py` (`infer_cluster_archetype`): Kümeleri `travel_destination`, `event_celebration`, `people_pets` ve `ongoing_theme` olmak üzere 4 arketipe ayırır. Ancak uzun kuyruktaki bir `ongoing_theme` kümesi 20–34 fotoğrafa sahip olsa dahi `min_album_size: 35` duvarına takılarak `micro_clusters` içine düşer; mevcut albüm veya büyük çatı kümesiyle eşleşemezse `unassigned_review` havuzuna gider.
- `src/clustering.py` (`apply_cohesion_guard`): Dağınık kümelerden ayıklanan (`rejected`) üyeler tekil `M*` mikro-kümelerine dönüştürülür ve `evicted_from_by_cid` ile geldikleri kümeye geri dönmeleri engellenir.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-006` (`P1` — Kuyruk-Farkındalıklı (Tail-Aware) Dinamik Minimum Albüm Boyutu):** `src/cluster_planner.py` içinde `_cluster_min_size_for` fonksiyonunu kütüphane ölçeğine ve küme iç tutarlılığına (cohesion) duyarlı hâle getir. Çok yüksek iç tutarlılığa sahip (`cohesion >= min_cohesion + 0.12`) ve tekil bir `primary_domain` + `activity_label` etrafında sıkı toplanmış kuyruk kümeleri için `ongoing_theme` alt sınırını kademeli olarak düşür (ör. 35 → 18, yapılandırılabilir `config.yaml` eşiğiyle); düşük tutarlılıklı dağınık kümelerde sıkı 35 eşiğini koru.
- **`GO-007` (`P2` — Aşamalı Yüksek-Güven Atama — P²OT Esinli İki Geçişli Planlama):** `src/cluster_planner.py` içinde mevcut albüm eşleştirme ve yeni küme oluşturma adımında önce yalnızca yüksek güvenli (`csls >= csls_auto_match_threshold`) çekirdek örneklerle albüm/küme centroid'lerini sabitle, ikinci geçişte uzun-kuyruk sınır örneklerini sınıf büyüklüğü sapması (frequency bias) düzeltilmiş skorla yeniden değerlendir.

---

## 257. Hiyerarşik Çatı (Umbrella) Konsolidasyonu ve Semantik Birleştirme (`K-156`)

### 1. Literatür ve Teknik Bulgular

- **Ağaç Tabanlı Mikro-Küme Sıkıştırma ve İki Aşamalı Birleştirme (BIRCH, SIGMOD 1996 / scikit-learn) [5]:** BIRCH algoritması, ham noktaları önce düşük yarıçaplı **Clustering Feature (CF)** yaprak alt-kümelerine $(N, \vec{LS}, SS)$ sıkıştırır ve yalnızca bu mikro-kümeler üzerinde ikinci aşama küresel (agglomerative) birleştirme uygular. `scikit-learn` `Birch` dokümantasyonu, `threshold` (alt-küme maksimum yarıçapı) ve `branching_factor` parametreleriyle aykırı değerleri izole ederken çok sayıda küçük alt-kümeyi bellek dostu biçimde üst kümelere birleştirmenin standart akışını tanımlar [5].
- **Mikro-Küme ↔ Mikro-Küme Çatı Birleştirme Koşulu:** Kişisel fotoğraf kütüphanelerinde 8 fotoğraflık *"Espressolab Kahve"*, 7 fotoğraflık *"Karaköy Pastane"* ve 10 fotoğraflık *"Pazar Kahvaltısı"* mikro-kümelerinin her biri tek başına `min_album_size: 35` altındadır. Bu mikro-kümeler mevcut albümlerle veya `U*` kümeleriyle eşleşmediğinde, aralarında ortak `primary_domain` (ör. `food_dining`) ve yüksek ABTT kosinüs benzerliği (`>= merge_min_similarity`) varsa bir **çatı (umbrella) konsolidasyon grafı** üzerinden birleştirilerek anlamlı ve yüksek saflıklı tek bir albüme dönüşebilir.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/cluster_planner.py` (satır 1586–1640+): `micro_clusters` yalnızca `existing` albümlere ve halihazırda `>= cluster_min_size` olan `large_clusters` (`U*`) kümelerine karşı test edilir. **Mikro-kümelerin kendi aralarında (`M_i ↔ M_j`) birleşip yeni bir çatı albümüne terfi etmesi** için ikincil birleştirme adımı bulunmamaktadır.
- `config.yaml`: `clustering.merge_min_similarity: 0.86` ve `clustering.enable_cannot_link_trips: true` parametreleri hâlihazırda tanımlıdır; ancak mikro-kümeler arası konsolidasyonda farklı şehir gezilerinin (`cannot_link`) yanlışlıkla birleşmesini önleyen aynı güvenlik kuralı korunmalıdır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-008` (`P0` — Kısıtlı Mikro-Küme → Çatı (Umbrella) Konsolidasyon Katmanı):** `src/cluster_planner.py` içinde mevcut albüm ve `U*` eşleşmesinden sonra hâlâ yetim kalan `micro_clusters` üzerinde ikincil bir **kısıtlı agglomerative birleştirme** çalıştır:
  1. Yalnızca aynı `primary_domain` (veya uyumlu arketip) paylaşan ve aralarında `cannot_link` (farklı şehir gezisi) bulunmayan `M_i, M_j` çiftleri birleştirilebilir.
  2. Birleştirme sonrası oluşan aday çatı kümesi, `apply_cohesion_guard` filtresinden geçip `cluster_min_size` eşiğine ulaşırsa yeni bir `U*` albümü olarak terfi ettirilir; geçemezse tekrar `unassigned_review` havuzunda bırakılır. (Tarih/dönem yasağı ve yıkıcı-olmayan garanti aynen korunur.)

---

## 258. Artımlı Birikim (Accumulation Buffer) ve Gecikmeli Albüm Mezuniyeti (`K-157`)

### 1. Literatür ve Teknik Bulgular

- **Artımlı `partial_fit` ve Kalıcı CF Özeti (BIRCH) [5]:** `scikit-learn` `Birch` kılavuzunda önerilen artımlı akış (`n_clusters=None` → çoklu `partial_fit(batch)` çağrıları → son küresel birleştirme), yeni veri partileri geldikçe küçük alt-kümelerin tüm geçmişi yeniden işlemeden büyümesine olanak tanır [5].
- **Parti Parti (`scan --limit 200 --resume`) Kullanım Gerçeği:** Google Photos AI Organizer kullanıcıları ücretsiz API kotası nedeniyle kütüphanelerini 200'erli veya 500'erli partiler halinde tarar. İlk 200 fotoğrafta yalnızca 5 fotoğrafı bulunan bir *"Doğa Yürüyüşü"* veya *"Kedi"* mikro-kümesi, 3. ve 4. tarama turundan sonra 20+ fotoğrafa ulaşır. Eğer mikro-küme durumu kalıcı izlenmezse kullanıcı ilk turda gereksiz yere `unassigned_review` içinde onlarca fotoğraf görür ve her turda aynı yetim fotoğrafları yeniden gözden geçirmek zorunda kalır.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/db_schema.py`: Mevcut 10 tabloda (`albums`, `photos`, `vision_analyses`, `plan_actions`, `user_feedback` vb.) henüz `unassigned_review` havuzunda bekleyen mikro-kümelerin kalıcı özetini (centroid, üye sayısı, ilk görülme turu) tutan bir tablo yoktur.
- `src/cluster_planner.py`: Her `plan` çalıştırmasında `unassigned_review` sıfırdan hesaplanır; önceki turda "birikmeye devam ediyor (4/12 fotoğraf)" olarak bekleyen bir mikro-kümenin yeni turda "mezun oldu (13/12 fotoğraf)" bilgisi Web Kontrol Paneli'nde gösterilemez.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-009` (`P1` — `pending_micro_clusters` Birikim Tamponu ve Mezuniyet Durumu):** `src/db_schema.py` şemasına (idempotent migrasyonla) hafif bir `pending_micro_clusters` tablosu (veya `plan.json` içinde `accumulating_micro_clusters` özeti) ekle: her mikro-küme için `(cluster_sig, archetype, member_count, target_min_size, centroid_blob, last_updated_run_id)` saklansın. Yeni `scan` + `plan` turlarında bir mikro-küme eşiğe ulaştığında otomatik olarak önerilen yeni albüme "mezun" edilsin.
- **`GO-010` (`P2` — Web Kontrol Paneli'nde "Biriken Anılar" (Accumulating) Sekmesi/Rozeti):** `src/preview_report.py` ve `src/templates/preview.js` içinde `unassigned_review` havuzunu ikiye ayır: (a) gerçek tekil/dağınık aykırı kareler, (b) *"Eşiğe Yaklaşan Mikro-Kümeler (ör. 9/12 foto)"*. Kullanıcı isterse eşiği beklemeden tek tıkla "Şimdi Albüm Yap" kararıyla `user_feedback` üzerinden onaylayabilsin.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Kapsama Oranı (Coverage) ve Doğruluk:** Kısıtlı mikro-küme çatı konsolidasyonu (`GO-008`) ve kuyruk-farkındalıklı eşik (`GO-006`) sayesinde, özellikle 1.000–20.000 fotoğraflık gerçek kütüphanelerde `unassigned_review` yığılması azalır; ancak `cannot_link` ve `apply_cohesion_guard` korunduğu için albüm saflığı (purity) düşmez.
2. **Maliyet ve Hız:** Tüm adımlar mevcut `embedding_blob` vektörleri ve SQLite metadata'sı üzerinde yerel CPU'da çalışır; **sıfır ekstra VLM veya Embedding API çağrısı** gerektirir.
3. **Kullanıcı Deneyimi (HITL):** Parti parti (`scan --limit 200 --resume`) ilerleyen kullanıcılar, "biriken mikro-kümeler" (`GO-009`, `GO-010`) sayesinde 5–10 fotoğraflık yeni gezilerinin kaybolmadığını, bir sonraki taramada otomatik albüme dönüşeceğini şeffaf biçimde görür.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-155` | Liu, Z., Miao, Z., Zhan, X., Wang, J., Gong, B., & Yu, S. X. (2019). *Large-Scale Long-Tailed Recognition in an Open World* (OLTR) | Hakemli Makale (CVPR 2019 Oral) | Yüksek | [arXiv:1904.05160](https://arxiv.org/abs/1904.05160) |
| [2] | `K-155` | Vaze, S., Han, K., Vedaldi, A., & Zisserman, A. (2022). *Generalized Category Discovery* (GCD) | Hakemli Makale (CVPR 2022) | Yüksek | [arXiv:2201.02609](https://arxiv.org/abs/2201.02609) |
| [3] | `K-155` | Zhang, C., Ren, H., & He, X. (2024). *P²OT: Progressive Partial Optimal Transport for Deep Imbalanced Clustering* | Hakemli Makale (ICLR 2024) | Yüksek | [arXiv:2401.09266](https://arxiv.org/abs/2401.09266) |
| [4] | `K-156` | He, Y., & Li, L. (2024). *Towards Realistic Long-tailed Semi-supervised Learning in an Open World* (ROLSSL) | Ön Baskı / Teknik Makale (arXiv 2024) | Orta-Yüksek | [arXiv:2405.14516](https://arxiv.org/abs/2405.14516) |
| [5] | `K-157` | scikit-learn Developers — *2.3.10. BIRCH (Clustering Feature Tree & `partial_fit`)* (Zhang, Ramakrishnan & Livny, ACM SIGMOD 1996 uygulaması) | Resmî Kütüphane Dokümantasyonu | Yüksek | [scikit-learn BIRCH](https://scikit-learn.org/stable/modules/clustering.html#birch) |
