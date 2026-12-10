# 06 — Kişi, Sosyal Bağlam ve Gizlilik Modellemesi (People, Social Context & Privacy Modeling)

> **Alan Kapsamı:** Anonim kişi eş-görünüm (`PERSON_01`, `PERSON_02`, `PET_01`, ...) graflarından topluluk tespiti ile sosyal çevre keşfi (Ego-Network Social Circles, Louvain/Leiden/CPM, oturum-ağırlıklı eş-görünüm), harici LLM/VLM API'lerine karşı gizlilik korumalı prompting ve PII kalkanı (geri döndürülebilir takma adlandırma, Presidio, regex/NER, OWASP LLM02, EDPB/GDPR, gizlilik hijyeni test paketleri), evcil hayvan ve kişi albümü arketipleri ile seyahat/etkinlik albümleri arasındaki örtüşen taksonomi ve öncelik çözümlemesi.

---

## 1. Anonim Kişi Eş-Görünüm Graflarından Sosyal Çevre Keşfi

### 1.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf arşivlerinde yüz kümeleri (`PERSON_01`, `PERSON_02`, ...) gerçek adları bilinmese dahi zengin bir **ego-merkezli sosyal ağ (ego network)** oluşturur. Fotoğraf sahibi ağın merkezindeki *ego* düğümüdür; her fotoğraf karesi ise o anda aynı fiziksel ve sosyal bağlamı paylaşan kişiler arasında bir **hiper-kenar (hyperedge)** tanımlar. Akademik literatür bu yapıdan hem sosyal çevrelerin (çekirdek aile, yakın arkadaşlar, okul/iş çevresi) hem de ikili ilişkilerin (çift, ebeveyn-çocuk) güvenilir biçimde çıkarılabileceğini göstermiştir:

1. **Ego-Ağlarında Sosyal Çevre Keşfi (Ego-Network Social Circles):**
   - **McAuley & Leskovec (NeurIPS 2012; ACM TKDD 2014)** kişisel sosyal ağların (ego networks) düzensiz yapısını otomatik olarak **örtüşen sosyal çevrelere (overlapping social circles)** ayırmayı modellemiştir. Temel bulguları, bir kişinin aynı anda birden fazla çevreye ait olabilmesi (ör. hem üniversite arkadaşı hem iş arkadaşı) ve hem **ağ topolojisinin** (kim kimle birlikte görünüyor) hem de **düğüm özniteliklerinin** (nerede, hangi bağlamda görünüyor) birlikte kullanılmasının çevre doğruluğunu belirgin biçimde artırdığıdır.
   - Fotoğraf arşivlerinde düğüm öznitelikleri gerçek profil verisi yerine tamamen **anonim davranışsal özniteliklerden** türetilebilir: ev üssünde (`home_base`) görünme oranı, hafta içi gündüz vs hafta sonu/akşam dağılımı, seyahatlerde eşlik etme sıklığı ve evcil hayvan (`PET_XX`) ile ortak görünüm oranı.

2. **Topluluk Tespiti: Newman Modülerliği, Louvain ve Leiden Algoritması:**
   - **Blondel, Guillaume, Lambiotte & Lefebvre (2008)** tarafından önerilen **Louvain** algoritması, Newman-Girvan modülerliğini ($Q$) açgözlü (greedy) ve çok-ölçekli olarak maksimize ederek sosyal ağlarda standart hâline gelmiştir.
   - Ancak **Traag, Waltman & van Eck (Scientific Reports, 2019)** Louvain algoritmasının kritik bir yapısal kusurunu kanıtlamıştır: Louvain, bir düğümü başka bir topluluğa taşırken eski topluluğun iç bağlantısını koparabilir ve **kendi içinde bağlantısız (disconnected) veya zayıf bağlantılı** topluluklar üretebilir.
   - **Leiden algoritması** (Traag vd., 2019), her iterasyona bir **iyileştirme (refinement) fazı** ekleyerek tüm toplulukların içten bağlantılı (*well-connected*) olmasını matematiksel olarak garanti eder, daha hızlı yakınsar ve **Constant Potts Model (CPM)** kalite fonksiyonu ile birlikte kullanıldığında klasik modülerliğin **çözünürlük sınırını (resolution limit)** aşarak küçük ama sıkı çevreleri (ör. 3–4 kişilik çekirdek aile veya yakın arkadaş grubu) büyük kalabalık kümelerin içinde eritmeden korur.

3. **Fotoğraf Koleksiyonlarından Sosyal Graf ve Yakınlık Modellemesi:**
   - **Wu vd. (ACM Multimedia 2009 — *Close & Closer*)**, kişisel fotoğraf koleksiyonlarından ağırlıklı yönsüz sosyal graf kurmak için iki kritik kural ortaya koymuştur: (i) aynı karede bulunan kişi sayısı arttıkça ($|P_k|$) iki kişi arasındaki ikili yakınlık katkısı **ters orantılı olarak azalmalıdır** (2 kişilik bir özçekim, 15 kişilik bir mezuniyet toplu fotoğrafından çok daha güçlü sosyal bağ taşır); (ii) yüzler arası uzamsal yakınlık ve farklı olaylara yayılım sosyal yakınlığı güçlendirir.
   - **Chen, Hsu & Liao (ACM Multimedia 2012 — *Discovering Informative Social Subgraphs*)**, grup fotoğraflarındaki yüzleri bağlayan alt graflardan (*Bag-of-Face-subGraphs*, BoFG) yola çıkarak hem aile fotoğraflarını yüksek başarımla ayırt etmiş hem de ikili ilişkileri (ör. bir çocukla sık eş-görünen iki yetişkinin ebeveyn/çift olması) tahmin etmiştir.
   - **Dai vd. (IEEE WACV 2015 — *Family Member Identification from Photo Collections*)**, gözetimsiz biçimde bir fotoğraf koleksiyonundaki aile büyüklüğünü ve aile üyelerinin sosyal rollerini yalnızca görsel görünüm ve eş-görünüm örüntülerinden çıkarmıştır.
   - **Stone, Zickler & Darrell (2008)** ise fotoğraf eş-görünüm grafının ürettiği sosyal bağlamın, görsel belirsizlik içeren karelerde bile kişi ve grup tanıma doğruluğunu ciddi ölçüde iyileştirdiğini göstermiştir.

4. **Oturum/Zaman-Ağırlıklı Eş-Görünüm (Session-Weighted Co-occurrence) Formülasyonu:**
   - Ham fotoğraf sayısıyla kurulan eş-görünüm grafları **patlama yanlılığına (burst bias)** açıktır: tek bir düğünde aynı masada 120 kare çekilen iki uzak akraba, yıl boyunca 18 farklı günde 2'şer kare çekilen çekirdek aile üyelerinden daha yüksek ham kenar ağırlığı alır.
   - Bunu önlemek için kenar ağırlığı fotoğraf düzeyinde değil, **mikro-oturum (moment) veya takvim günü düzeyinde** hesaplanmalı ve grup boyutuyla normalize edilmelidir:

   $$w(u, v) = \sum_{m \in \mathcal{M}(u,v)} \frac{1}{\max(1, |P_m| - 1)} \cdot \alpha_{\text{context}}(m)$$

   Burada $\mathcal{M}(u,v)$, $u$ ve $v$ kişilerinin birlikte göründüğü **tekil mikro-oturumlar** kümesi; $|P_m|$ ilgili oturumdaki tekil kişi sayısı; $\alpha_{\text{context}}(m)$ ise oturumun bağlam ağırlığıdır (ör. ev içi/seyahat oturumları için yüksek, büyük kalabalık törenler için düşük). Ayrıca kenarın **zamansal yayılımı** (farklı ay sayısı veya zaman aralığı entropisi) kalıcı sosyal çevreyi tek seferlik etkinlik tanışıklıklarından ayırır.

| Sosyal Çevre Tipi | Tipik Topolojik & Zamansal Sinyal (İsimsiz) | Olası Albüm / Bağlam Çıkarımı |
| :--- | :--- | :--- |
| **Çekirdek Aile / Partner** (`nuclear_family` / `couple`) | Yüksek farklı gün/ay yayılımı, yüksek `home_base` oranı, `PET_XX` ile güçlü ortak görünüm, küçük grup boyutu ($|P_m| \le 4$), seyahat eşliği | `people_pets` birincil adayı, seyahatlerde güçlü birliktelik |
| **Yakın Arkadaş Çevresi** (`close_friends`) | Orta-yüksek yoğunluklu klik (clique), hafta sonu/akşam ağırlığı, kafe/restoran/gezi mekanları, orta grup boyutu ($3 \le |P_m| \le 8$) | Sosyal buluşma & grup gezisi albümleri |
| **Okul / İş Çevresi** (`work_school`) | Hafta içi gündüz yoğunluğu, belirli tekil yerleşke/ofis lokasyonu, belirli yıllarla sınırlı aktiflik penceresi, büyük grup boyutu | Kampüs / iş etkinlikleri, mezuniyet |
| **Tekil Etkinlik Kalabalığı** (`episodic_crowd`) | Tek 1–3 günlük pencere, yüksek $|P_m| \ge 8$, düşük farklı ay sayısı (1 ay) | Sosyal çevre değil, `event_celebration` (düğün, parti, konferans) |

### 1.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut mimaride kişi ve evcil hayvan katmanı dört modüle yayılmıştır:

- **`src/auth_and_scraper.py`** (`parse_people_links`, `discover_people_clusters`, `_sync_people_with_client`, `run_sync_people`): `photos.google.com/people` sayfasından yüz kümelerini salt-okunur keşfeder, `privacy.pet_cluster_names` listesiyle evcil hayvanları `is_pet=True` olarak işaretler ve `EzkLib` RPC'si ile her kümenin `dedup_key` fotoğraflarını çeker.
- **`src/database.py`** (`upsert_people_clusters`, `replace_person_cluster_photos`, `get_people_map_for_dedup_keys`): Her `cluster_id` için deterministik ve yeniden senkronizasyonda korunumlu anonim kodlar (`PERSON_01`, `PERSON_02`, `PET_01`) üretir ve `people_clusters` / `photo_people` tablolarında saklar.
- **`src/clustering.py`** (`build_multiview_similarity_matrix`, satır 269–289): Fotoğraf çiftleri arasında `compute_people_jaccard(p_sets[ia], p_sets[ib]) * multiview_people_boost` (varsayılan `config.yaml`: `clustering.multiview_people_boost: 0.10`) ekleyerek kişi ortaklığını çok-görünümlü benzerlik matrisine yansıtır.
- **`src/event_segmenter.py`** (`infer_cluster_archetype`, satır 249–289) ve **`src/cluster_planner.py`** (satır 620–658, 973–986, 1455–1483): Küme brifinginde `people_aliases` alanına en sık 4 alias'ı yazar ve arketip çıkarımında yalnızca en baskın *tek* kişi veya evcil hayvanın oranına (`top_person_cnt / n >= 0.70`) bakar.

**Mevcut uygulamanın güçlü yönleri:**
- Ters indeksli (*inverted-index*) seyrek çift üretimi sayesinde `build_multiview_similarity_matrix` içinde $O(N^2)$ gereksiz Jaccard hesabından kaçınır.
- `PERSON_XX` / `PET_XX` kodlarının veritabanında kararlı tutulması, zaman içinde artımlı (incremental) graf güncellemesine zemin hazırlar.

**Mevcut uygulamanın sınırlılıkları:**
1. **1-Hop Jaccard Körlüğü:** Aynı arkadaş grubuna ait iki fotoğraftan birinde `{PERSON_01, PERSON_02}`, diğerinde `{PERSON_02, PERSON_03}` varsa Jaccard yalnızca $1/3$'tür; birinde `{PERSON_01, PERSON_02}`, diğerinde `{PERSON_03, PERSON_04}` varsa (aynı tatildeki aynı arkadaş grubu) Jaccard `0.0` olur. Kişiler arası eş-görünüm grafı kurulmadığı için sistem bu dört kişinin aynı sosyal çevreye ait olduğunu bilmez.
2. **Grup Boyutu ve Patlama Yanlılığı Yoksayılıyor:** `photo_people` tablosundaki her kayıt eşit ağırlıklıdır; 15 kişilik bir konferans fotoğrafı ile 2 kişilik bir aile portresi aynı yapısal ağırlıkla değerlendirilir.
3. **Çevre-Düzeyi Arketip ve Prompt Zenginleştirmesi Yok:** LLM'e yalnızca düz bir alias listesi (`Kişiler: PERSON_01, PERSON_02`) verilir; bu kişilerin "çekirdek aile" mi yoksa "tek seferlik düğün kalabalığı" mı olduğu aktarılmaz.

### 1.3 Uygulanabilir Geliştirme Önerileri

1. **`src/social_graph.py` Modülü (Oturum-Ağırlıklı Anonim Eş-Görünüm Grafı):**
   - `photo_people` tablosunu `segment_photo_moments` çıktılarıyla birleştirerek yalnızca **tekil mikro-oturumlar** üzerinden kişi-kişi ağırlıklı grafı ($G = (V, E, W)$) oluşturmak; kenar ağırlığını $1 / \max(1, |P_m| - 1)$ ile normalize etmek ve `distinct_months >= 2` koşuluyla tek seferlik kalabalık kenarlarını filtrelemek.
2. **Leiden / CPM Topluluk Tespiti (Hafif Fallback ile):**
   - Opsiyonel `leidenalg` + `igraph` (veya `scipy.sparse` / saf Python Louvain-refinement fallback) ile grafı `CIRCLE_01`, `CIRCLE_02`, ... sosyal çevrelerine ayırmak. Örtüşen üyelikler için her düğümün komşularının çevre dağılımından yumuşak üyelik (*soft membership*) skoru üretmek.
3. **İsimsiz Çevre Rol Sınıflandırıcısı:**
   - Her `CIRCLE_XX` için `home_base_ratio`, `pet_cooccurrence_ratio`, `distinct_months`, `median_group_size` ve `weekend_evening_ratio` özniteliklerini hesaplayarak `nuclear_family`, `close_friends`, `work_school`, `episodic_group` şeklinde anonim etiket üretmek; bu etiketi `ClusterNaming` ve `VisionAnalyzer` bağlamına **gerçek isim göndermeden** eklemek.
4. **Çok-Görünümlü Graf İçin Çevre-Düzeyi Boost:**
   - `build_multiview_similarity_matrix` içinde kişi-düzeyi `multiview_people_boost` (`0.10`) yanında, aynı sosyal çevreden gelen ancak farklı bireyleri içeren fotoğraf çiftlerine küçük bir `multiview_circle_boost` (örn. `0.05`) uygulamak.

---

## 2. Gizlilik Korumalı Prompting & PII Kalkanı / Redaksiyon

### 2.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf kütüphaneleri, son kullanıcı açısından en yüksek hassasiyete sahip veri türlerinden biridir: yalnızca yüzler değil; fotoğraf açıklamaları, dosya adları, GPS'ten türetilmiş ev adresleri, fiş/kimlik/plaka içeren kareler ve albüm başlıkları doğrudan **Kişisel Tanımlayıcı Bilgi (PII)** barındırır. Bu verilerin harici bulut LLM/VLM/Embedding API'lerine (ör. Gemini API) gönderilmesi ciddi gizlilik ve uyumluluk riskleri doğurur:

1. **OWASP Top 10 for LLM Applications — LLM02:2025 (Sensitive Information Disclosure):**
   - OWASP LLM02, PII, finansal kayıtlar, kimlik bilgileri ve özel bağlam verilerinin istemler, araç/API çağrıları, loglar veya model çıktıları aracılığıyla istenmeden dışa sızmasını en kritik ikinci LLM güvenlik riski olarak tanımlar.
   - Bu sızıntı çoğu zaman kötü niyetli bir saldırıdan değil, **aşırı kapsamlı bağlam enjeksiyonundan** (ör. temizlenmemiş dosya adı, açıklama veya albüm adının prompt şablonuna doğrudan eklenmesi) kaynaklanır.

2. **GDPR Madde 4(5) ve EDPB Guidelines 01/2025 on Pseudonymisation:**
   - Avrupa Veri Koruma Kurulu'nun (EDPB) **01/2025 Takma Adlandırma Rehberi**, takma adlandırmanın (*pseudonymisation*) basit bir metin değiştirme işleminden ibaret olmadığını vurgular.
   - Hukuki ve teknik olarak geçerli bir takma adlandırma için üç koşul şarttır: (i) doğrudan tanımlayıcıların dönüştürülmesi, (ii) geri dönüştürmeyi sağlayan **ek bilginin (mapping table)** ayrı bir **takma adlandırma alanında (*pseudonymisation domain*)** tutulması (bizim mimarimizde yalnızca yerel `data/organizer.db`), (iii) dolaylı tanımlayıcıların (*quasi-identifiers*: tam ev adresi + tarih + özgül mekan adı) dış alıcı tarafından yeniden kimliklendirme (*re-identification*) yapmasını önleyecek şekilde sınırlandırılması.

3. **Geri Döndürülebilir Takma Adlandırma vs Yıkıcı Redaksiyon (LLM Performans Etkisi):**
   - **On the Impact of Anonymization on the Performance of Large Language Models (arXiv:2609.11335)** çalışması, LLM'lere gönderilen metinlerde **yıkıcı redaksiyon** (`[REDACTED]`, `***`) kullanımının varlık tekilliğini ve referans zincirini yok ettiği için model doğruluğunu belirgin şekilde düşürdüğünü; buna karşılık varlık tutarlılığını koruyan **geri döndürülebilir takma adlandırmanın** (`PERSON_01`, `PERSON_02`) model performansını neredeyse kayıpsız koruduğunu göstermiştir.
   - **Veil-Then-Reveal (arXiv:2610.22800)** ve **Reversible Pseudonymisation of Documents Sent to External LLMs (arXiv:2610.34012)**, sıfır-güven (*zero-trust*) kullanıcı–LLM etkileşiminde istemin çıkışta (*egress*) deterministik veya oturum-bazlı takma adlara çevrilip, model yanıtı döndüğünde yalnızca yerel istemcide geri açıldığı (*de-anonymize / reveal*) çift yönlü proxy mimarisini standartlaştırmıştır.

4. **Katmanlı PII Tespit Mimarisi ve Microsoft Presidio:**
   - Üretim düzeyindeki LLM gizlilik kalkanları (ör. **Microsoft Presidio** ve **PII Shield** proxy mimarisi) tek bir yönteme güvenmez; hız ve yakalama oranı (*recall*) dengesi için **üç katmanlı bir tespit yığını (Tiered Detection Stack)** kullanır:
     - **Katman 1 — Deterministik Regex & Sağlama Toplamı (Sub-milisaniye):** Sabit biçimli ve yüksek riskli kimlikler. Türkiye bağlamında:
       - T.C. Kimlik Numarası (11 hane + 10. ve 11. hane mod-10/mod-11 doğrulaması — rastgele 11 haneli sayılarda yanlış pozitifi sıfırlar),
       - Türk araç plakası (`\b(0[1-9]|[1-7][0-9]|8[01])\s?[A-ZÇĞİÖŞÜ]{1,3}\s?\d{2,4}\b`),
       - IBAN (`TR\d{2}\s?(\d{4}\s?){5}\d{2}`), telefon (`(?:\+90|0)\s?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}`), e-posta, kredi kartı (Luhn kontrolü).
     - **Katman 2 — Bilinen Değerler / Dinamik Deny-List (Presidio `PatternRecognizer` / `deny_list`):** Kullanıcının kendi veritabanında zaten bilinen gerçek kişi adları, evcil hayvan adları ve tanımlı ev adresi kelimeleri. Türkçe sondan eklemeli bir dil olduğu için tam kelime eşleşmesi yerine **kök + Türkçe kesme/ek sınırı** (ör. `Ahmet`, `Ahmet'le`, `Ahmetler`) dikkate alınmalıdır.
     - **Katman 3 — Yerel NLP / NER Motoru (Presidio `AnalyzerEngine` + spaCy / GLiNER):** Sabit biçimi olmayan serbest metin kişi adları, kurumlar ve sokak/mahalle adreslerini yerel olarak yakalar; dış API'ye asla ham metin çıkarmaz.

5. **Gizlilik Hijyeni Test Paketleri (Privacy Hygiene Test Suites):**
   - Bir PII kalkanı yalnızca birim testlerle değil, **kanarya belirteç (canary-token) tabanlı uçtan uca çıkış (egress) testleriyle** doğrulanmalıdır: test veritabanına sentetik gerçek isim, TCKN, plaka, telefon, ev sokak adresi ve kişi isimli mevcut albüm enjekte edilir; mock LLM/Embedding istemcisinin yakaladığı *tüm* giden istek gövdelerinde (`contents`, `system_instruction`), üretilen `plan.json` ve `plan_preview.html` dosyalarında ve uygulama loglarında bu kanarya dizgelerinin **sıfır kez** geçtiği otomatik olarak doğrulanır.

| Katman | Yöntem | Yakaladığı PII Türleri | Gecikme / Maliyet | Yanlış Pozitif Riski |
| :--- | :--- | :--- | :--- | :--- |
| **Katman 1** | Regex + Checksum | TCKN, TR Plaka, IBAN, Telefon, E-posta, Kredi Kartı, GPS koordinatı | < 0.5 ms / metin | Çok düşük (checksum ile) |
| **Katman 2** | Dinamik DB Deny-List | `people_clusters.display_name`, bilinen ev sokak/mahalle adları | < 1 ms / metin | Düşük (ek/sınır kuralı ile) |
| **Katman 3** | Yerel NER (Presidio / GLiNER) | Bilinmeyen kişi adları, serbest metin adresleri, kurum adları | 10–50 ms / metin | Orta (güven skoru eşiği ile ayarlanır) |
| **Katman 4** | Görsel / Ön-Filtre Kalkanı | Kimlik/belge/ekran görüntüsü karelerinin VLM'e gitmeden elenmesi | Yerel (OpenCV/pHash) | Düşük (`receipt_doc`, `screenshot` ön-filtresi) |

### 2.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanı **privacy-by-default** ilkesini kişi etiketleri için doğru biçimde başlatmıştır:
- `config.yaml` (satır 114–116): `privacy.send_person_names_to_llm: false` varsayılan olarak kapalıdır.
- `src/database.py` (`get_people_map_for_dedup_keys`, satır 1492–1525): `send_names=False` olduğunda gerçek `display_name` değerini dışarı vermeyip `alias_code` (`PERSON_01`, `PET_01`) döndürür.
- `tests/test_phase3_people_and_privacy.py` (satır 46–86, 138–147): `send_names=False` iken gerçek isimlerin (`Alice Example`, `Mırmır`) `label` alanında yer almadığını ve yeniden senkronizasyonda alias kodlarının sabit kaldığını test eder.

Ancak kod tabanının **tüm dış API çıkış yüzeyleri** incelendiğinde **dört kritik gizlilik kör noktası (leakage surface)** tespit edilmiştir:

1. **Fotoğraf İpucu Metinleri (`src/vision_analyzer.py`, `_format_photo_hint`, satır 388–420):**
   - `description` (`not={desc[:80]}`), `file_name` (`dosya_ipucu={fname[:50]}`) ve `location_name` (`mekan={loc}`) alanları yalnızca tarih/biçim temizliği yapan `sanitize_hint_text` fonksiyonundan geçerek doğrudan Gemini VLM prompt'una eklenir.
   - Kullanıcının fotoğraf açıklamasına yazdığı gerçek isimler, telefon/TCKN notları, `IMG_Ahmet_Kimlik.jpg` gibi dosya adları veya `home_base` içindeki tam sokak/site adı `send_person_names_to_llm: false` olsa dahi dış API'ye sızabilir.
2. **Mevcut Albüm Başlıkları ve Özetleri (`src/vision_analyzer.py`, `_format_existing_albums_prompt`, satır 375–385; `src/cluster_planner.py`, `_parse_album_enrichment_texts`, satır 218–245):**
   - Kullanıcının Google Fotoğraflar'da daha önceden oluşturduğu albümler kişi adı içeriyorsa (ör. *"Ayşe ile Yaz"*, *"Mehmet'in Doğum Günü"*), bu başlıklar hem Phase 2 VLM prompt'una hem Phase 3 embedding ve `BorderlineJudge` / `ClusterNaming` LLM çağrılarına maskelenmeden gider.
3. **VLM Çıktılarının Phase 3'e Zincirleme Sızıntısı (`src/cluster_planner.py`, `_build_photo_semantic_text`, satır 168–215):**
   - Phase 2'de VLM'in bir araç fotoğrafından veya belgeden okuyup `visual_summary` / `tags_json` içine yazdığı plaka, isim veya adres metni, Phase 3'te tekrar `embed_texts` ve `ClusterNaming` API'sine gönderilir.
4. **Kapsamlı Çıkış (Egress) Hijyen Testinin Eksikliği:**
   - `tests/test_phase3_people_and_privacy.py` yalnızca `Database.get_people_map_for_dedup_keys` ve `format_people_hint` birimlerini doğrular; `vision_analyzer` ve `cluster_planner` katmanlarından dış API'ye giden tam prompt/embedding metinlerini tarayan uçtan uca bir PII sızıntı testi henüz yoktur.

### 2.3 Uygulanabilir Geliştirme Önerileri

1. **Merkezi `src/privacy_shield.py` Egress Middleware Katmanı:**
   - Dış API'ye (Gemini VLM, Gemini Embedding, LLM Naming/Judge) giden **tüm** metin yükleri için tek bir zorunlu kapı (`PiiShield.scrub_text(text, mapping=...)` ve isteğe bağlı yerel `PiiShield.restore_text(text)`) oluşturmak:
     - **Katman 1 (Yerleşik, sıfır bağımlılık):** TCKN (mod-10/11 doğrulamalı), TR araç plakası, IBAN, telefon, e-posta ve kredi kartı regex redaktörleri (`[TCKN_REDACTED]`, `[PLATE_REDACTED]`, `[PHONE_REDACTED]`).
     - **Katman 2 (Dinamik Kişi/Evcil Hayvan Kalkanı):** `send_person_names_to_llm: false` iken `people_clusters.display_name` listesindeki tüm adları (Türkçe ek toleranslı regex sınırlarıyla) otomatik olarak kendi kararlı kodlarına (`PERSON_01`, `PET_01`) dönüştürmek — böylece `description`, `file_name` ve `existing_albums` başlıklarındaki gerçek isimler tutarlı biçimde takma adlandırılır ve LLM'in eşleştirme doğruluğu bozulmaz.
     - **Katman 3 (Opsiyonel Presidio Eklentisi):** `config.yaml` altında `privacy.enable_presidio_ner: false` (opsiyonel `pip install presidio-analyzer presidio-anonymizer`) seçeneği ile serbest metinlerdeki bilinmeyen kişi ve sokak adlarını yakalamak.
2. **Ev Üssü (`home_base`) Konum Maskelemesi:**
   - `_format_photo_hint` ve `_build_photo_semantic_text` içinde `mobility_state == "home_base"` olan fotoğrafların `location_name` alanı sokak/mahalle/apartman içeriyorsa dış API'ye göndermemek (yalnızca seyahat ve bilinen kamusal POI'ler için mekan adı geçmek).
3. **VLM Sistem Talimatına Gizlilik Kuralı Ekleme:**
   - Phase 2 VLM sistem talimatına açık bir kural eklemek: *"Görselde görünen araç plakalarını, kimlik/pasaport/kart numaralarını, telefon numaralarını ve özel şahıs isimlerini ASLA `visual_summary` veya `tags` alanlarına birebir kopyalama; bunun yerine genel tür belirt (ör. 'kimlik kartı', 'araç plakası')."*
4. **Otomatik Gizlilik Hijyeni Test Paketi (`tests/test_privacy_hygiene.py`):**
   - Kanarya PII seti (gerçek isim, Türkçe ekli isim, TCKN, TR plaka, telefon, ev adresi, kişi isimli mevcut albüm) ile `vision_analyzer` ve `cluster_planner` mock API çağrılarını uçtan uca çalıştırıp giden her `contents` payload'ında sıfır sızıntı doğrulayan CI testleri eklemek.

---

## 3. Evcil Hayvan & Kişi Albümü Arketipleri vs. Seyahat/Etkinlik Albümü Öncelik Çözümlemesi

### 3.1 Literatür ve Teknik Bulgular

Kişisel fotoğraf arşivlerinde bir fotoğraf aynı anda birden fazla doğal taksonomiye ait olabilir: Kapadokya gezisinde çekilen köpek fotoğrafı hem **seyahat** hem **evcil hayvan** kategorisindedir; bir düğünde çekilen aile portreleri hem **kutlama/etkinlik** hem **aile/kişiler** kategorisindedir. Bu örtüşmenin nasıl çözüleceği, hem insan-bilgisayar etkileşimi (HCI) hem de bilgisayarla görü (CV) literatüründe kapsamlı biçimde incelenmiştir:

1. **Kullanıcıların Zihinsel Modeli: Olay-Baskın (Event-First) Organizasyon:**
   - **Rodden & Wood (ACM CHI 2003 — *How Do People Manage Their Digital Photographs?*)**, kullanıcıların dijital fotoğraflarını öncelikle **olaylar ve geziler (events & trips)** etrafında organize ettiğini, çünkü anıların zamansal/episodik olarak hatırlandığını göstermiştir. Buna karşın kullanıcılar belirli favori kişiler, çocuklar veya evcil hayvanlar için olaylar-üstü (*cross-event*) tematik seçkiler de arzu etmektedir.
   - **Kirk, Sellen, Rother & Wood (ACM CHI 2006 — *Understanding Photowork*)**, kullanıcıların çekim sonrası düzenleme (*photowork*) süreçlerinde katı tek-klasörlü ağaç yapılarının sürtünme yarattığını; olay bazlı gruplamanın birincil eksen, kişi/konu bazlı taramanın ise paralel bir keşif ekseni olduğunu ortaya koymuştur.
   - **Whittaker, Bergman & Clough (2010 — *Easy on that Trigger Dad*)**, uzun vadeli aile fotoğrafı erişiminde **episodik bağlamın** (tatil, bayram, düğün) hatırlamayı en güçlü tetikleyen unsur olduğunu, ancak saf kronolojik yığınlar büyüdükçe kişi ve özel tema filtrelerinin kritik hâle geldiğini bulgulamıştır.

2. **Tek-Etiketli (Single-Label) Kısıtın Yetersizliği ve Çok-Etiketli (Multi-Label) Albüm Taksonomisi:**
   - **Wang vd. (BMVC 2017 — *Recognizing and Curating Photo Albums via Event-Specific Image Importance*)**, mevcut tek-etiketli albüm veri setlerinin (CUFED) gerçek dünya albümlerini temsil etmekte yetersiz kaldığını göstererek çok-etiketli **ML-CUFED** veri setini oluşturmuştur. Çalışmada açıkça gösterildiği üzere, *"Birthday"* ve *"Casual Family/Friends Gathering"* veya *"Urban Trip"* ve *"Architecture"* etiketleri **birbirini dışlamaz (*not mutually exclusive*)**; bir albümün zorla tek bir etikete sıkıştırılması anlamsal bilgi kaybına yol açar.
   - **Hierarchical Event and Scene Models (CRF)** ve **PETA (Glaser vd., ICPR 2022)**, koleksiyon düzeyindeki olay bağlamı (*collection-level event*, örn. düğün veya doğa yürüyüşü gezisi) ile tekil kare düzeyindeki sahne/özne (*image-level subject*, örn. evcil hayvan veya aile portresi) arasındaki iki katmanlı ilişkiyi modeller.

3. **Çatışma Çözümleme Stratejileri: Birincil Episodik Çatı + Kontrollü İkincil Katman:**
   - Fiziksel dosya sistemlerinde (klasörlerde) bir fotoğraf yalnızca tek bir klasörde bulunabildiği için **katı tek-etiketli öncelik kuralı** zorunludur. Oysa **Google Fotoğraflar'da albümler fiziksel klasör değil, sanal koleksiyon/referans (DAG / multi-label) yapısındadır** — aynı fotoğraf kopyalanmadan birden fazla albümde yer alabilir.
   - Buna rağmen kontrolsüz çoklu atama (bir fotoğrafın 4–5 albüme birden girmesi) kullanıcı deneyimini bozar. Literatür ve ürün tasarımı pratikleri şu **iki katmanlı çözümleme mimarisini** önerir:
     1. **Birincil Arketip Öncelik Hiyerarşisi (Özgüllük İlkesi):** Zaman ve mekân açısından sınırlı, yüksek ayırt ediciliğe sahip **episodik arketipler** (`travel_destination` ve belirgin `event_celebration`), süreğen kimlik/tema arketiplerine (`people_pets`, `ongoing_theme`) göre birincil albüm olarak öncelikli olmalıdır. Çünkü bir düğündeki aile fotoğraflarını genel "Aile" albümüne koymak düğün bütünlüğünü parçalar; buna karşın düğün albümü kendi başına eksiksiz bir episoddur.
     2. **Kontrollü İkincil Atama (Primary + At-Most-One Secondary Overlay):** Bir fotoğraf birincil olarak bir seyahat veya etkinlik albümüne atansa dahi, eğer yüksek güvenle bir **evcil hayvan (`PET_XX`)** veya kullanıcının özellikle takip ettiği bir **öncelikli kişi kümesi** içeriyorsa, kullanıcı tercihi doğrultusunda ilgili `people_pets` albümüne de *ikincil* olarak eklenebilir (en fazla 1 ikincil albüm sınırı ile şişme engellenir).

| Çatışma Senaryosu | Katı Tek-Etiketli Çözüm (Öncelik Sırası) | Kontrollü Çok-Etiketli Çözüm (Primary + Secondary) |
| :--- | :--- | :--- |
| **Tatilde Çekilen Evcil Hayvan Fotoğrafı** | Birincil: `travel_destination` (Gezi bütünlüğü korunur, ancak evcil hayvan albümü eksik kalır) | Birincil: `travel_destination` + İkincil (opt-in): `people_pets` (`PET_01`) |
| **Düğünde Aile Grup Fotoğrafları** | Birincil: `event_celebration` (Tören/kutlama bağlamı korunmalı; genel aile albümü düğünü yutmamalı) | Birincil: `event_celebration` (Aile bireyleri zaten düğünün doğal parçası olduğundan ikincil kopya gerekmez) |
| **Evde / Günlük Yaşamda Evcil Hayvan veya Partner** | Birincil: `people_pets` (Episodik gezi veya tören yok) | Birincil: `people_pets` |
| **Aynı Arkadaş Grubuyla Tek Günlük Doğa Yürüyüşü** | Birincil: `event_celebration` veya `travel_destination` (günübirlik/gezi durumuna göre) | Birincil: `travel_destination` / `event_celebration`; grup sürekli tekrarlıyorsa `ongoing_theme` |

### 3.2 Mevcut Kod Tabanımızla Bağlantı

Mevcut arketip karar mekanizması `src/event_segmenter.py` içindeki `infer_cluster_archetype()` (satır 190–314) fonksiyonunda ve `src/cluster_planner.py` (satır 1455–1545) içindeki boyutlandırma mantığında yer almaktadır:

- **Mevcut Katı `if / return` Kaskadı (`src/event_segmenter.py`, satır 259–314):**
  1. `travel_destination`: `(trip_count / n) >= 0.60`
  2. `people_pets`: `(top_pet_cnt / n) >= 0.70` **veya** `(pet_hits / n) >= 0.70` **veya** `((top_person_cnt / n) >= 0.70 and (social_family_hits / n) >= 0.40)`
  3. `event_celebration`: `(celebration_hits / n) >= 0.50` **veya** `(n >= 6 and span_days <= 3.0 and (not moment_counts or top2_moment_cov >= 0.60))`
  4. `ongoing_theme`: varsayılan geri dönüş.
- **Arketipe Bağlı Minimum Albüm Boyutu (`src/cluster_planner.py`, satır 1517–1526 & `config.yaml`, satır 80–85):**
  - `travel_destination`: `min_trip_album_size: 12`
  - `event_celebration`: `min_event_album_size: 12`
  - `people_pets`: `min_people_album_size: 15`
  - `ongoing_theme`: `min_album_size: 35`

**Kod tabanında tespit edilen yapısal çatışmalar:**
1. **Düğün / Doğum Günü vs. Aile Sıralama Hatası:** `people_pets` kontrolü (2. sıra), `event_celebration` kontrolünden (3. sıra) **önce** gelmektedir. Bir düğünde veya doğum gününde aynı kişi (`PERSON_01`, örn. gelin/damat veya doğum günü sahibi) karelerin %70'inde ve `social_context in {"couple", "family_gathering"}` %40'ında göründüğünde, küme %90 `celebration` etiketi taşısa bile `event_celebration` dalına hiç ulaşamadan `people_pets` olarak etiketlenir. Bu durum hem yanlış albüm başlığına hem de `min_people_album_size` (15) eşiği yüzünden 12–14 karelik bir kutlama kümesinin elenmesine yol açabilir.
2. **Seyahat `cannot-link` Kısıtının Evcil Hayvan Koleksiyonlarını Bölmesi:** `src/clustering.py` (`build_multiview_similarity_matrix`, satır 293–335) `enable_cannot_link_trips: true` iken farklı şehir/ülkelerdeki tatil fotoğrafları arasına kesin `sim = -1.0` bariyeri koyar. Bu seyahat albümlerinin karışmaması için mükemmeldir; ancak köpeğini yanında 3 farklı şehre götüren kullanıcının tüm köpek fotoğrafları tek bir evcil hayvan albümünde toplanamaz.
3. **Tek-Hedefli Plan Modeli:** `PlanActionItem` her `media_key` için tek bir birincil hedef albüm üretir; Google Fotoğraflar'ın çoklu albüm üyeliğini destekleyen kontrollü bir ikincil atama katmanı henüz yoktur.
4. **Sabit Kodlanmış Öncelik ve Şeffaflık Eksikliği:** Kullanıcı evcil hayvan albümünü seyahatten daha önemli görse bile (veya tam tersi), `infer_cluster_archetype` içinde yapılandırılabilir bir öncelik sırası (`archetype_priority`) yoktur ve elenen ikincil arketip skorları plan raporuna yansıtılmaz.

### 3.3 Uygulanabilir Geliştirme Önerileri

1. **Belirgin Kutlama (`explicit_celebration`) Önceliğinin Düzeltilmesi:**
   - `infer_cluster_archetype` içindeki sıralamayı episodik özgüllük ilkesine göre güncellemek:
     1. `travel_destination` (`trip_ratio >= 0.60`),
     2. `event_celebration` — **açık kutlama sinyali** (`celebration_ratio >= 0.50` — düğün, mezuniyet, doğum günü),
     3. `people_pets` (evcil hayvan veya baskın kişi + aile/çift bağlamı),
     4. `event_celebration` — **yalnızca zamansal patlama** (`span_days <= 3.0` ve `top2_moment_cov >= 0.60`),
     5. `ongoing_theme`.
   - Böylece bir düğün/doğum günü asla genel `people_pets` tarafından yutulmazken, 2 gün içinde evde çekilmiş 15 kedi fotoğrafı da yanlışlıkla zamansal `event_celebration` sayılmaz.
2. **Yapılandırılabilir Kullanıcı Tercih Hiyerarşisi (`config.yaml`):**
   - `clustering.archetype_priority: ["travel_destination", "event_celebration", "people_pets", "ongoing_theme"]` ayarı eklemek ve `infer_cluster_archetype` fonksiyonunun tüm 4 arketip için `[0, 1]` aralığında güven skoru (`archetype_scores`) ile `secondary_archetype` bilgisini döndürmesini sağlamak.
3. **Opt-In İkincil Evcil Hayvan / Öncelikli Kişi Katmanı (Controlled Multi-Label Overlay):**
   - `albums.enable_secondary_pet_overlay: false` (ve opsiyonel `albums.secondary_overlay_aliases: []`, örn. `["PET_01"]`) ayarı eklemek.
   - Ana planlama tamamlandıktan sonra, birincil olarak `travel_destination` veya `event_celebration` albümüne atanmış ancak `PET_XX` (veya seçili alias) içeren fotoğraflar için mevcut/yeni evcil hayvan albümüne **en fazla 1 ek referans (`secondary_add`)** üretmek. Bu sayede `cannot-link` seyahat koruması bozulmadan, kullanıcının evcil hayvan albümü tatil karelerini de eksiksiz kapsar.
4. **Önizleme Raporunda Arketip Çatışma Görünürlüğü:**
   - `plan_preview.html` içinde bir kümenin hem birincil hem ikincil arketip eşleşmesi yüksekse (ör. `travel_destination: 0.85`, `people_pets: 0.78`), kullanıcıya karar gerekçesini gösteren küçük bir rozet eklemek.

---

## 4. Kaynaklar ve Referanslar

| # | Kaynak / Makale / Standart | Yazar / Kurum & Yıl | Konu Alanı | URL |
| :--- | :--- | :--- | :--- | :--- |
| 1 | *Learning to Discover Social Circles in Ego Networks* | J. McAuley, J. Leskovec (NeurIPS 2012) | Ego-ağları, örtüşen sosyal çevreler | https://proceedings.neurips.cc/paper/2012/file/7a614fd06c325499f1680b9896beedeb-Paper.pdf |
| 2 | *Discovering Social Circles in Ego Networks* | J. McAuley, J. Leskovec (ACM TKDD 2014) | Ego-ağları, topoloji + öznitelik modelleme | https://www-cs.stanford.edu/~jure/pubs/circles-tkdd14.pdf |
| 3 | *Fast unfolding of communities in large networks* | V. D. Blondel, J.-L. Guillaume, R. Lambiotte, E. Lefebvre (J. Stat. Mech. 2008) | Louvain algoritması, modülerlik optimizasyonu | https://research.dial.uclouvain.be/entities/publication/18449700-2340-48c7-866c-37686912bcd2 |
| 4 | *From Louvain to Leiden: guaranteeing well-connected communities* | V. A. Traag, L. Waltman, N. J. van Eck (Scientific Reports 2019) | Leiden algoritması, CPM, bağlı topluluk garantisi | https://pmc.ncbi.nlm.nih.gov/articles/PMC6435756 |
| 5 | *Close & Closer: Social Cluster and Closeness from Photo Collections* | L. Wu vd. (ACM Multimedia 2009) | Fotoğraf eş-görünüm grafı, grup-boyutu ağırlığı | https://dl.acm.org/doi/pdf/10.1145/1631272.1631394 |
| 6 | *Discovering Informative Social Subgraphs and Predicting Pairwise Relationships from Group Photos* | Y.-Y. Chen, W. H. Hsu, H.-Y. M. Liao (ACM Multimedia 2012) | Yüz alt-grafları (BoFG), aile & ikili ilişki tahmini | https://www.csie.ntu.edu.tw/~winston/papers/chen12discovering.pdf |
| 7 | *Family Member Identification from Photo Collections* | Q. Dai vd. (IEEE WACV 2015) | Gözetimsiz aile üyesi & sosyal rol keşfi | http://dhoiem.cs.illinois.edu/publications/dai_disney_wacv2015.pdf |
| 8 | *Autotagging Facebook: Social Network Context Improves Photo Annotation* | Z. Stone, T. Zickler, T. Darrell (CVPRW 2008) | Sosyal ağ bağlamının fotoğraf etiketlemeye katkısı | https://dash.harvard.edu/bitstreams/7312037c-595f-6bd4-e053-0100007fdf3b/download |
| 9 | *Presidio Anonymizer Python API Reference* | Microsoft Presidio | Açık kaynak PII tespit, anonimleştirme & geri açma | https://microsoft.github.io/presidio/api/anonymizer_python |
| 10 | *Anonymizing Known Values (Deny-List & Ad-Hoc Recognizers)* | Microsoft Presidio | Dinamik deny-list ve bağlamsal PII maskeleme | https://microsoft.github.io/presidio/samples/python/Anonymizing%20known%20values |
| 11 | *Introducing PII Shield: A Privacy Proxy for Every LLM Call* | Microsoft Community Hub | LLM çağrıları için çift yönlü PII proxy mimarisi | https://techcommunity.microsoft.com/blog/azuredevcommunityblog/introducing-pii-shield-a-privacy-proxy-for-every-llm-call/4514726 |
| 12 | *Veil-Then-Reveal: Protecting PII Privacy via Reversible Pseudo-Anonymization in Zero-Trust User–LLM Interaction* | arXiv:2610.22800 | Sıfır-güven LLM etkileşiminde geri döndürülebilir takma adlandırma | https://arxiv.org/html/2610.22800v2 |
| 13 | *On the Impact of Anonymization on the Performance of Large Language Models* | arXiv:2609.11335 | Takma adlandırma vs yıkıcı redaksiyon performans kıyası | https://arxiv.org/pdf/2609.11335 |
| 14 | *Reversible Pseudonymisation of Documents Sent to External LLMs: An Open Bilingual Benchmark and an Engine* | arXiv:2610.34012 | Harici LLM'lere giden belgelerde çok dilli PII motoru | https://arxiv.org/html/2610.34012v1 |
| 15 | *OWASP Top 10 for LLM Applications — Sensitive Information Disclosure (LLM02)* | OWASP / Promptfoo | LLM02 hassas bilgi sızıntısı ve red-team/test çerçevesi | https://www.promptfoo.dev/docs/red-team/owasp-llm-top-10 |
| 16 | *EDPB Guidelines 01/2025 on Pseudonymisation (GDPR Article 4(5))* | EDPB / NHIMG Explainer (2025) | Takma adlandırma alanı (*pseudonymisation domain*) | https://nhimg.org/edpb-pseudonymisation-guidelines-guide |
| 17 | *How Do People Manage Their Digital Photographs?* | K. Rodden, K. R. Wood (ACM CHI 2003) | Kişisel fotoğraf organizasyonu ve olay-odaklı erişim | https://kerryrodden.com/publications/chi2003.pdf |
| 18 | *Understanding Photowork* | D. S. Kirk, A. J. Sellen, C. Rother, K. R. Wood (ACM CHI 2006) | Photowork pratiği, göz atma vs arama eksenleri | https://www.microsoft.com/en-us/research/wp-content/uploads/2006/04/paper_chi06_photowork.pdf |
| 19 | *Easy on that Trigger Dad: A Study of Long Term Family Photo Retrieval* | S. Whittaker, O. Bergman, P. Clough (PUC 2010) | Uzun vadeli aile fotoğraf arşivinde erişim & taksonomi | https://eprints.whiterose.ac.uk/id/eprint/10334/1/Clough_10334.pdf |
| 20 | *Recognizing and Curating Photo Albums via Event-Specific Image Importance (ML-CUFED)* | Y. Wang vd. (BMVC 2017) | Çok-etiketli (multi-label) fotoğraf albümü taksonomisi | https://cseweb.ucsd.edu/~gary/pubs/BMVC-2017-camera-ready.pdf |
| 21 | *PETA: Photo Albums Event Recognition using Transformers Attention* | T. Glaser vd. (ICPR 2022) | Albüm düzeyinde olay ve gezi sınıfı tanıma | https://www.computer.org/csdl/proceedings-article/icpr/2022/09956129/1IHqryWdQis |
| 22 | *Hierarchical Event and Scene Models for Personal Photo Collections* | Univ. of Virginia (CRF Model) | Koleksiyon-olay ve kare-sahne hiyerarşik modellemesi | https://www.cs.virginia.edu/~rmw7my/papers/personal-image.pdf |
