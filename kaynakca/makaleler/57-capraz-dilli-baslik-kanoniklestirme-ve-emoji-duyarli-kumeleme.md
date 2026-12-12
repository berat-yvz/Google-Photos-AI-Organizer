# Domain 57: Çapraz Dilli Başlık Kanonikleştirme ve Emoji Duyarlı Kümeleme

Bu belge; Google Photos albüm başlıklarındaki çok dilli yazım çeşitliliğini, emojileri, Türkçe özel karakter ve ek yapılarını, coğrafi endonim/ekzonim farklarını (*"Bosnia🇧🇦"* ↔ *"Bosna Hersek"*, *"Viyana"* ↔ *"Vienna"*) tek bir kanonik çatı altında birleştirmek ve `audit-albums` aşamasında gürültüsüz, zincirleme hatasından arınmış başlık kümelemesi gerçekleştirmek için gereken Unicode standartlarını, bulanık/sözlüksel eşleme yöntemlerini ve varlık çözümleme (*Entity Resolution*) literatürünü özetler.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Unicode Grafem Kümesi Tabanlı Emoji Temizleme ve Normalleştirme (`UAX #29` ve `UTS #51`)

Albüm başlıklarında kullanılan emojiler görsel olarak tek bir karakter gibi görünse de Unicode kod noktası düzeyinde karmaşık çoklu bayt dizilerinden oluşur. Yanlış uygulanan emoji temizleme yöntemleri görünmez artık karakterler bırakarak metin eşleştirmeyi sessizce bozar.

* **UAX #29 (*Unicode Text Segmentation*) — Genişletilmiş Grafem Kümeleri:** Kullanıcının tek bir karakter olarak algıladığı birim (*Extended Grapheme Cluster*), bir taban karakter ve ona bağlı birleştirici işaretlerden (*combining marks*), değiştiricilerden oluşur. UAX #29 sınır kuralları, bir taban karakter ile ona bağlı ekler arasına bölme sınırı konulmamasını zorunlu kılar.
* **UTS #51 (*Unicode Emoji*) — Bileşik Emoji Dizileri:** Modern emojiler tek bir kod noktası değildir; UAX #29 ile bütünleşik olarak tek bir grafem kümesi kabul edilen üç ana çoklu kod noktası yapısına sahiptir:
  1. **ZWJ (*Zero-Width Joiner*, `U+200D`) Dizileri:** Birden fazla emojinin görünmez `U+200D` bağlayıcısı ile tek glifte birleştirilmesi (örn. `👨‍👩‍👧‍👦`).
  2. **Bölgesel Gösterge Çiftleri (*Regional Indicator Pairs*):** Bayrak emojileri, iki adet `Regional_Indicator` kod noktasının yan yana gelmesiyle oluşur (örn. `🇧🇦` = `U+1F1E7` + `U+1F1E6`).
  3. **Cilt Tonu Değiştiricileri ve Varyasyon Seçiciler:** `Emoji_Modifier` (Fitzpatrick cilt tonları) ve `U+FE0F` (*Variation Selector-16*, renkli emoji sunumunu zorlar).
* **Neden `unicodedata.category(c) == "So"` Yetersiz Kalır?**
  * Python standart kütüphanesindeki `unicodedata.category()`, yalnızca tekil kod noktalarına bakar. `U+FE0F` karakteri `Mn` (*Nonspacing_Mark*), `U+200D` (ZWJ) ise `Cf` (*Format*) kategorisindedir. Yalnızca `So` (*Symbol, Other*) kategorisini silmek, metnin içinde görünmez `U+FE0F` veya `U+200D` artıkları bırakır.
  * Ayrıca `So` kategorisi matematiksel semboller veya kutu çizim karakterleri gibi emoji olmayan işaretleri de içerirken, cilt tonu değiştiricileri (`Sk`) gibi bazı emoji bileşenlerini kaçırabilir.
* **Doğru Yaklaşım (`carpedm20/emoji` vs `regex \X` / `uniseg`):**
  * **Sadece Emoji Temizleme (`emoji.replace_emoji`):** `carpedm20/emoji` kütüphanesi UTS #51 kurallarını doğrudan uygular; ZWJ dizilerini, bayrak çiftlerini ve `U+FE0F` seçicilerini tek atomik birim olarak tanıyıp kalıntı bırakmadan temizler. Örn. `"Bosnia🇧🇦"` → `"Bosnia"`.
  * **Grafem Kümesi Bilinçli Ayrıştırma (`regex` modülü `\X` veya `uniseg`):** Standart `re` modülünün aksine üçüncü parti `regex` kütüphanesi `\X` (genişletilmiş grafem kümesi) ve `\p{Regional_Indicator}{2}` / `\p{Extended_Pictographic}` Unicode özelliklerini destekler. Emoji silindikten sonra bitişik kelime sınırlarının korunması için emojinin boşluk (`" "`) ile değiştirilip ardından çoklu boşlukların daraltılması önerilir (örn. `"Bosnia🇧🇦Gezisi"` → `"Bosnia Gezisi"`).

---

### 1.2. Çapraz Dilli Bulanık (*Fuzzy*), Fonetik ve Sözlüksel Başlık Eşleme

Farklı dillerdeki veya Türkçe ek almış albüm başlıklarının eşleştirilmesi dört katmanlı bir normalleştirme ve benzerlik boru hattı gerektirir:

1. **Türkçe Noktalı/Noktasız I Tuzağı ve Diyakritik Katlama (*Diacritic Folding*):**
   * Unicode standardı (`SpecialCasing.txt`), dil yerel ayarından (*locale*) bağımsızdır. Python'da `"İZMİR".lower()` veya `"İ".casefold()` çağrıldığında `İ` (`U+0130`) karakteri tek bir `i` yerine iki kod noktasına ayrışır: `i` (`U+0069`) + *Combining Dot Above* (`U+0307`). Bu durum `len("İ".lower()) == 2` olmasına ve dize eşleşmelerinin bozulmasına yol açar.
   * Benzer şekilde ASCII büyük `I` (`U+0049`) Türkçe metinde `ı` (`U+0131`) ile eşleşmelidir.
   * **Güvenli Boru Hattı:** Önce açık Türkçe dönüşüm tablosu (`İ → i`, `I → ı` veya arama/eşleme için doğrudan ASCII katlama `İ/I/ı → i`, `ç→c, ğ→g, ö→o, ş→s, ü→u`), ardından `.casefold()`, ardından `unicodedata.normalize("NFD", ...)` ve `unicodedata.combining(c) == 0` süzgeci ile tüm birleştirici aksanların temizlenmesi gerekir.
2. **Türkçe Kesme İşareti (`'`) ve Ek Soyma (*Suffix Stripping / Stemming*):**
   * Türkçe sondan eklemeli (*agglutinative*) bir dil olduğu için özel isimler albüm başlıklarında sıkça kesme işareti ve durum eki alır (*"Viyana'da"*, *"Bosna'dan"*, *"İstanbul'un"*).
   * **Snowball Türkçe Kök Bulucu (*Stemmer*):** Evren Kapusuz Çilden tarafından geliştirilen Snowball algoritması, ön işleme adımında sözcük içinde en az iki karakterden sonra gelen ilk kesme işaretinden (`'`) sonrasını doğrudan keserek (*truncation*) özel isim gövdesini kurtarır (*"Türkiye'dir"* → *"Türkiye"*), ardından en uzun ekten başlayarak çekim eklerini soyar.
   * **Zemberek NLP:** Sözlük ve Sonlu Durum Makineleri (FSM) kullanarak kök bulma ve ünsüz yumuşaması çözümlemesi yapar (*"kitabı"* → *"kitap"*); bilgi erişiminde (IR) yüksek doğruluk sağlasa da albüm başlığı gibi kısa dizelerde kesme işareti soyma + hafif kök bulma (Snowball) çok daha düşük maliyetlidir.
3. **RapidFuzz ile Yüksek Hızlı Bulanık Eşleme:**
   * Python standart kütüphanesindeki `difflib.SequenceMatcher` saf Python olup büyük albüm listelerinde yavaştır ve kelime sırası değişimlerine duyarsız değildir.
   * C++ ve SIMD destekli **RapidFuzz** kütüphanesi:
     * `fuzz.token_set_ratio`: Dizeleri kelimelere böler, kesişim (*intersection*) ve kalan (*remainder*) kümelerini çıkarır. Kelime sırası değişse veya bir başlıkta fazladan tanımlayıcı sözcükler bulunsa bile (örn. `"Bosnia"` vs `"Bosnia Trip Memories"`) alt küme eşleşmesinde `100.0` skoru üretir.
     * `fuzz.WRatio` (*Weighted Ratio*): Dize uzunluk farklarına göre `ratio`, `partial_ratio`, `token_sort_ratio` ve `token_set_ratio` skorlarını ağırlıklı olarak birleştiren genel amaçlı meta-skorlayıcıdır.
     * `score_cutoff` parametresi ile eşik altındaki adaylar erken elenir; ayrıca **RapidFuzz 3.0+** sürümlerinde otomatik ön temizleme varsayılan olarak kapalıdır, bu nedenle `processor=utils.default_process` veya özel Türkçe/emoji normalleştirici açıkça verilmelidir.
4. **Çapraz Dilli Toponim Eşleme ve İki Dilli Sözlükler (*Gazetteers*):**
   * Bulanık karakter benzerliği ve **Beider-Morse Fonetik Eşleme (BMPM)** gibi fonetik algoritmalar yazım farklarını yakalasa da, **ekzonim–endonim** çiftlerinde (ör. Türkçe *"Viyana"* ↔ İngilizce *"Vienna"* ↔ Almanca *"Wien"*; *"Bosna Hersek"* ↔ *"Bosnia and Herzegovina"*) karakter örtüşmesi düşük kalabilir.
   * **GeoNames `alternateNamesV2`:** GeoNames coğrafi sözlüğü, her coğrafi varlığı (`geonameid`) ISO 639-3 dil kodlarıyla (`tr`, `en`, `de` vb.) tüm yerel endonim ve uluslararası ekzonim adlarına bağlar (`alternateName`, `isPreferredName`, `isShortName`, `isHistoric`).
   * **Santos vd. (2018) (*Toponym Matching*):** GeoNames tabanlı çapraz dilli yer adı eşleme çalışmalarında, salt tek bir düzenleme mesafesi yerine çoklu dize benzerliği metriklerinin birleştirilmesi veya çevrimdışı küçük bir iki dilli gazetteer (ülke/başkent/turistik bölge eşleme tablosu) ile kanonik `geonameid` normalleştirmesinin en yüksek geri çağrımı (*recall*) sağladığı gösterilmiştir.

---

### 1.3. Kanonik Başlık Seçimi ve Gürültüsüz Başlık Kümeleme (`audit-albums`)

Benzer başlıklar tespit edildikten sonra iki kritik karar gerekir: (1) hangi başlıkların aynı kümeye düşeceği, (2) küme içinden hangi başlığın **kanonik (*Golden Record*)** seçileceği.

* **Geçişli Kapanım (*Transitive Closure*) ve Zincirleme (*Chaining*) Tuzağı:**
  * İkili benzerlik kenarları üzerinde doğrudan **Bağlı Bileşenler (*Connected Components* / Union-Find)** çalıştırmak tek bir yanlış pozitif kenar yüzünden tamamen alakasız iki büyük grubu birleştiren **"kartopu / dev bileşen (*megacluster*)"** hatasına yol açar. Örneğin *"Viyana Gezisi"* ~ *"Avrupa Gezisi"* ve *"Avrupa Gezisi"* ~ *"Roma Gezisi"* kenarları, *"Viyana"* ile *"Roma"* başlıklarını aynı kümeye zincirleyebilir.
  * **Çözüm Yaklaşımları:**
    * **Star Clustering (Merkez Tabanlı Kümeleme):** Yüksek güvenilirlikli bir merkez düğüm seçip yalnızca onun doğrudan komşularını kümeye alarak uzun zincir oluşumunu engeller.
    * **Correlation Clustering (Bansal, Blum, Chawla, 2004):** Kenarlara hem pozitif (*benzer*) hem negatif (*farklı*) ağırlıklar vererek küme içi uyumu maksimize / uyumsuzluğu minimize eden bölümlemeyi arar; küme sayısını ($k$) önceden bilmeyi gerektirmez ve çapraz kenar çelişkilerini cezalandırarak zincirlemeyi kırar. Pratikte tam optimizasyon NP-zor olduğundan Pivot yaklaşımı veya küme çapı/yoğunluğu (*complete-linkage* / ortalama benzerlik eşiği) kısıtları kullanılır.
* **Kanonik Temsilci Seçimi (*Survivorship Rules / Golden Record*):**
  * Veri tekilleştirme ve MDM (*Master Data Management*) literatüründe bir kümeden tek bir ana kayıt seçilirken çok ölçütlü **hayatta kalma kuralları (*survivorship rules*)** uygulanır:
    1. **Uygunluk ve Kaynak Önceliği (*Source Priority / Validity*):** Tarih içermeyen, torba (*catch-all*) olmayan ve hedef olarak kullanılabilir (`eligible == True`) başlıklar her zaman önceliklidir.
    2. **Başlık Temizliği (*Cleanliness*):** Emoji içermeyen, sayısal tarih/yıl/ay barındırmayan, gereksiz parantez veya jenerik dolgu kelimesi (*"seçmeler"*, *"vlog"*, *"arşivi"*) taşımayan başlıklar tercih edilir.
    3. **Yazım Biçimi ve Bilgi Yoğunluğu (*Casing & Completeness*):** Tamamı büyük harf (*ALL CAPS*) veya tamamı küçük harf yerine düzgün *Title Case* biçimindeki, ancak gürültüsüz ve özlü başlıklar (ne tek harfli kısaltma ne de aşırı uzun cümle) yüksek skor alır.
    4. **Kullanım Yoğunluğu / Çoğunluk (*Popularity / Item Count*):** Eşit temizlikteki adaylar arasında daha fazla fotoğraf barındıran (`item_count`) albüm, mevcut düzenin bozulmasını en aza indirmek için kanonik ana albüm seçilir.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımız (`src/album_auditor.py`, `src/safety.py`, `src/metadata_utils.py`) incelendiğinde bu alandaki mevcut durum ve açıklar net biçimde görülmektedir:

1. **ASCII Katlama ve Türkçe `İ` İşlemi (`src/album_auditor.py`):**
   * `_TR_FOLD_MAP` (`ç, ğ, ı, İ, ö, ş, ü` → `c, g, i, i, o, s, u`) ve `_fold_ascii()` fonksiyonu, `.translate(_TR_FOLD_MAP).lower()` sırasını izlediği için `İ` karakterinin Python `.lower()` sırasında `i + \u0307` üretmesi tuzağını büyük ölçüde engellemektedir; ardından `NFKD` + `not unicodedata.combining(ch)` ile aksanlar temizlenir.
   * **Açık:** `_meaningful_tokens()` içindeki `re.findall(r"[a-z0-9]{2,}", ascii_text)` ifadesi emojileri doğrudan yok sayar; ancak `Bosnia🇧🇦` gibi bitişik yazımlarda sorun çıkarmasa da emojiler temizlenmediği için `norm_a == norm_b` tam eşleşmesinde (`"Bosnia🇧🇦"` vs `"Bosnia"`) farklı sonuç üretir ve `safety.py` içindeki `.casefold()` kontrolleri emoji taşıyan başlıklarda birebir eşleşmeyi kaçırabilir. Ayrıca Türkçe kesme işareti (`Viyana'da` → `['viyana', 'da']`) iki ayrı parçaya bölünür; `"da"` stopword listesinde olduğu için tesadüfen elense de `"viyana'nın"` veya `"viyana'ya"` gibi eklerde `"nin"` / `"ya"` parçaları stopword listesinde yoksa gürültü token olarak kalır.
2. **İkili Başlık Örtüşmesi ve Eksik Çapraz Dilli Sözlük (`src/album_auditor.py`):**
   * `_tokens_match()`, 4+ karakterli sözcüklerde ilk 4 karakter önek eşleşmesi veya `difflib.SequenceMatcher >= 0.82` kullanır. Bu sayede `"Bosnia"` ↔ `"Bosna"` eşleşebilir; ancak `"Viyana"` ↔ `"Vienna"` (`SequenceMatcher` ~0.50, ilk 4 karakter farklı) veya `"Münih"` ↔ `"Munich"`, `"Kudüs"` ↔ `"Jerusalem"` gibi ekzonim–endonim çiftleri **yalnızca ABTT vektör benzerliğine** muhtaç kalır.
   * Ayrıca `difflib.SequenceMatcher` yerine `RapidFuzz` (`WRatio` / `token_set_ratio`) kullanılmamaktadır.
3. **Union-Find Geçişli Kapanım Riski (`src/album_auditor.py`):**
   * `audit_existing_albums()` içinde `_find` / `_union` (Disjoint-Set / Union-Find) ile doğrudan bağlı bileşenler çıkarılmaktadır. Bu yapı, ABTT vektör benzerliği veya ortak tekil kök üzerinden dolaylı zincirleme (*chaining*) oluştuğunda ilgisiz albümleri tek bir `overlap_group` içinde toplama riski taşır.
4. **Kanonik Başlık Seçim Sırası (`src/album_auditor.py`):**
   * Mevcut seçim anahtarı: `key=lambda a: (not a["eligible"], -a["item_count"], a["title"].lower())`.
   * **Açık:** Eğer 150 öğeli albümün adı `"viyana vlog 2023 🇦🇹"` (eligible=False ise elenir ama tarih yoksa `"viyana vlog 🇦🇹"` eligible=True olur) ve 40 öğeli albümün adı `"Viyana"` ise, mevcut kod `-a["item_count"]` nedeniyle emojili ve dolgu kelimeli `"viyana vlog 🇦🇹"` başlığını kanonik ana albüm olarak önerir!
5. **Güvenlik ve Tarih Desenleri (`src/safety.py` ve `src/metadata_utils.py`):**
   * `src/safety.py` içindeki `validate_thematic_album_title()` ve `strip_date_tokens()`, başlıklardaki yıl, ay, sayısal tarih ve mevsim etiketlerini yakalar; `is_noise_album_title()` ve `is_catchall_album_title()` ise gürültü/torba başlıkları ayırır. Ancak bu fonksiyonlar `.strip().casefold()` kullanırken metindeki emojileri veya Türkçe `İ` kaynaklı `U+0307` ayrışmasını önceden temizlemez.
   * `src/metadata_utils.py` dosya adlarından tarih/kaynak çıkarımı yaparken çok dilli ekran görüntüsü desenlerini (`_SCREENSHOT_FILENAME_RE`) tanır; benzer çok dilli/tarih temizleme yaklaşımı albüm başlığı kanonikleştirme puanlamasında da temel alınabilir.

---

## 3. Önceliklendirilmiş İyileştirme Önerileri (P0 / P1 / P2)

### P0 — Kritik ve Hemen Uygulanabilir İyileştirmeler
1. **Emoji & Grafem Duyarlı Ön Normalleştirici (`normalize_album_title_for_match`):**
   * `emoji.replace_emoji(title, replace=" ")` (veya `regex` modülü ile `\p{Regional_Indicator}{2}` + `\p{Extended_Pictographic}` + `ZWJ`/`FE0F` temizliği) eklenerek `"Bosnia🇧🇦"` ve `"Bosnia"` başlıklarının hem `_titles_overlap()` hem de `safety.py` kontrollerinde birebir aynı normalize forma indirgenmesi.
   * Türkçe `İ`/`I`/`ı` katlama (`_TR_FOLD_MAP`) ile birlikte kesme işareti sonrası eklerin (`r"['’][a-zçğıöşü]+"`) tokenizasyon öncesinde temizlenmesi (`"Viyana'nın"` → `"viyana"`).
2. **Temizlik Duyarlı Kanonik Başlık Puanlaması (`audit_existing_albums`):**
   * Mevcut `(not eligible, -item_count, title.lower())` sıralaması yerine bir **Kanonik Kalite Skoru** tanımlanması:
     * `eligible == True` (zorunlu birincil öncelik)
     * Emoji içermemesi (`not has_emoji`)
     * Tarih / sayısal etiket içermemesi (`validate_thematic_album_title` geçerli)
     * Jenerik dolgu/stopword oranı düşük, temiz *Title Case* biçimi
     * Eşitlik hâlinde yüksek `item_count`

### P1 — Orta Vadeli Mimari Güçlendirmeler
3. **RapidFuzz Entegrasyonu ve Çapraz Dilli Gazetteer:**
   * `_tokens_match()` ve `_titles_overlap()` içinde `difflib.SequenceMatcher` yerine `rapidfuzz.fuzz.token_set_ratio` ve `WRatio` (`score_cutoff=82`) kullanılması.
   * Yaygın ülke/şehir adları için hafif, çevrimdışı bir iki dilli **ekzonim–endonim sözlüğü** (GeoNames `alternateNamesV2` `tr`/`en`/yerel adlardan türetilmiş kompakt JSON/dict: `{"viyana": "vienna", "bosna hersek": "bosnia", "munih": "munich", ...}`) eklenerek vektör benzerliği olmasa bile çapraz dilli başlıkların kesin eşlenmesi.
4. **Zincirleme Korumalı Kümeleme (*Bounded-Diameter / Star Clustering*):**
   * `audit_existing_albums()` içindeki saf Union-Find yerine, küme içine eklenecek her aday düğümün küme merkeziyle (veya küme üyelerinin çoğunluğuyla) doğrudan başlık/vektör benzerliği eşiğini sağlamasını zorunlu kılan **Star Clustering** veya ortalama bağlantı (*average-linkage*) denetimi eklenmesi.

### P2 — Uzun Vadeli Geliştirmeler
5. **Snowball / Hafif Türkçe Kök Bulma ve Fonetik Geri Dönüş:**
   * Stopword listesiyle çözülemeyen çekimli albüm başlıkları için Snowball Türkçe kök bulucu opsiyonunun eklenmesi ve bilinmeyen yabancı yer adları için çok dilli fonetik eşleme katmanının değerlendirilmesi.

---

## 4. Kaynaklar ve Referanslar

| Kaynak / Çalışma | Tür | Kapsam ve Katkı | Bağlantı |
| :--- | :--- | :--- | :--- |
| **Unicode UAX #29** | Standart | Genişletilmiş grafem kümesi (*Extended Grapheme Cluster*) sınır kuralları | https://unicode.org/reports/tr29/ |
| **Unicode UTS #51** | Standart | Emoji dizileri, ZWJ (`U+200D`), Bölgesel Gösterge bayrak çiftleri ve `FE0F` | https://unicode.org/reports/tr51/ |
| **carpedm20/emoji** | Kütüphane | UTS #51 uyumlu Python emoji tespiti ve `replace_emoji()` | https://github.com/carpedm20/emoji/ |
| **mrab-regex (`regex`)** | Kütüphane | `\X` grafem kümesi ve `\p{...}` Unicode özellik destekli regex motoru | https://pypi.org/project/regex/ |
| **RapidFuzz** | Kütüphane | C++/SIMD tabanlı `WRatio`, `token_set_ratio`, `Indel` ve `default_process` | https://github.com/rapidfuzz/RapidFuzz |
| **Snowball Turkish Stemmer** | Algoritma | Türkçe kesme işareti kesme ve ek soyma algoritması (E. K. Çilden) | https://snowballstem.org/algorithms/turkish/stemmer.html |
| **Zemberek NLP** | Kütüphane | Türkçe FSM tabanlı morfolojik analiz ve lemmatizasyon (A. A. Akın) | https://github.com/ahmetaa/zemberek-nlp |
| **GeoNames `alternateNamesV2`** | Veri Seti | ISO 639-3 dil kodlu çok dilli toponim (endonim/ekzonim) sözlüğü | https://download.geonames.org/export/dump/readme.txt |
| **Santos vd. (2018)** | Makale | GeoNames üzerinde derin/çoklu metrikli çapraz dilli toponim eşleme (*IJGIS*) | https://doi.org/10.1080/13658816.2017.1390119 |
| **Toponym-Matching (Santos)** | Kod/Benchmark | Çapraz dilli yer adı eşleme kıyaslama veri seti ve modelleri | https://github.com/ruipds/Toponym-Matching |
| **Bansal, Blum & Chawla (2004)** | Makale | *Correlation Clustering* — pozitif/negatif kenarlarla zincirleme önleyici kümeleme | https://link.springer.com/article/10.1023/B:MACH.0000033116.57574.95 |
