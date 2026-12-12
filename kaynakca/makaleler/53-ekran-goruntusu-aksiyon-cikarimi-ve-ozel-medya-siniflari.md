# Domain 53: Ekran Görüntüsü Aksiyon Çıkarımı ve Özel Medya Sınıfları

Bu belge; ekran görüntülerinin (`screenshot`), ürün/barkod/kitap/plak referanslarının (`product_label`) ve indirilen grafik/afiş/meme görsellerinin (`meme_graphic`) tek bir düz "gürültü" torbasına atılmak yerine **aksiyon odaklı alt türlere** ayrılması, çok modlu (multimodal) tanıma boru hatlarıyla zenginleştirilmesi ve kişisel anı akışlarından (`ongoing_theme`, kronolojik zaman çizelgesi) kesin biçimde izole edilmesi konularındaki güncel endüstri pratiklerini ve akademik literatürü özetler.

---

## 1. Literatür ve Teknik Bulgular

### 1.1. Ekran Görüntülerinin ve Kaydedilen Grafiklerin Aksiyon Odaklı Alt Sınıflandırılması

Geleneksel fotoğraf yönetim sistemleri, ekran görüntülerini kamera fotoğraflarıyla aynı düz klasörde saklayarak yüksek bilişsel yük ve "dijital çekmece dağınıklığı" üretir. Hem tüketici ürünlerinde hem de akademik araştırmalarda ekran görüntülerinin **niyete ve aksiyona göre alt sınıflandırılması** standart hâle gelmektedir:

* **Google Pixel Screenshots (Gemini Nano Multimodal):** Cihaz içi (*on-device*) Gemini Nano modeliyle ekran görüntüsünün piksel içeriğini, OCR metnini ve kaynak uygulama/URL bağlamını analiz eder. Yalnızca düz görsel saklamak yerine:
  * **Yapay Zekâ Başlık ve Özetleri:** Ekran görüntüsünün amacını özetleyen kısa başlık ve açıklama üretir.
  * **Akıllı Aksiyon Çipleri (*Smart Action Chips*):** Restoran ekran görüntüsünden Google Haritalar/arama kısayolu, etkinlik afişi veya uçuş onayından Google Takvim ekleme önerisi, kupon/yapılacaklar listesinden tarihli hatırlatıcı (*Reminder*) oluşturur.
  * **Koleksiyonlar (*Collections*):** Ekran görüntülerini *Hediye Fikirleri (Gift Ideas)*, *Tarifler (Recipes)*, *Ziyaret Edilecek Yerler (Places to Visit)* ve *Fişler (Receipts)* gibi aksiyon odaklı gruplara otomatik önerir.
* **Google Photos "Documents & Screenshots" Kategorizasyonu:** Arama sekmesi altında metin yoğun görselleri ve ekran görüntülerini otomatik alt kategorilere ayırır: *Screenshots*, *Identity (IDs)*, *Receipts & Payment Methods*, *Event Information* (takvim/hatırlatıcı entegrasyonlu), *Notes*, *Recipes & Menus*, *Books & Magazines* ve *Social*. Ayrıca ardışık benzer kareleri *Photo Stacks* ile tek kapak altında toplar.
* **Apple iOS 18 Photos "Utilities" ve Görünüm İzolasyonu:** Apple, Fotoğraflar uygulamasını yeniden tasarlayarak *Utilities* (Araçlar) bölümünde *Receipts*, *Documents*, *Handwriting*, *Illustrations* ve *QR Codes* alt koleksiyonlarını otomatik oluşturur. *Visual Look Up* ile kitap, plak, bitki ve ürün tanıma sunar.
* **Akademik UI Anlama ve Ekran Sınıflandırma Modelleri:**
  * **Rico (Deka vd., UIST 2017):** 72 binden fazla Android uygulama ekranı, görünüm hiyerarşisi (*view hierarchy*) ve etkileşim izini içeren temel veri setidir.
  * **UIBert (Bai vd., EMNLP 2021):** Görsel, metin ve yapısal düzen (*layout*) özelliklerini birlikte işleyen çok modlu Transformer ön-eğitim mimarisidir.
  * **Screen2Words (Wang vd., UIST 2021):** Rico veri seti üzerinde ~22 bin benzersiz mobil ekran için 112 binden fazla insan etiketli özet sunarak ekranın işlevini ve içeriğini tek cümlede özetleme (*Mobile UI Summarization*) görevini tanımlamıştır.
  * **ScreenAI (Baechler vd., Google DeepMind / IJCAI 2024):** PaLI mimarisi ve Pix2Struct esnek yama (*patching*) stratejisi üzerine kurulu, **yalnızca pikselden** çalışan bir Görme-Dil Modelidir (VLM). XML/JSON görünüm hiyerarşisine ihtiyaç duymadan hem mobil/web arayüzlerini hem de infografikleri (grafikler, haritalar, diyagramlar) anlayarak özetleme, soru-cevap (ScreenQA) ve sınıflandırma yapar. Bu yaklaşım, elinde yalnızca ham görsel pikselleri bulunan fotoğraf düzenleyici boru hatları için doğrudan uygulanabilir modeldir.

Bu literatür ışığında düz bir `screenshot` sınıfı yerine şu **aksiyon odaklı alt türler** önerilir:
1. `recipe_food` (Tarifler, menüler, malzeme listeleri)
2. `reading_book` (Kitap önerileri, okuma listeleri, alıntılar)
3. `shopping_wishlist` (Ürün sayfaları, sepet/fiyat karşılaştırmaları, hediye fikirleri)
4. `music_media` (Spotify/Apple Music ekranları, podcast, film/dizi önerileri)
5. `code_tech_note` (Kod parçacıkları, terminal çıktıları, teknik diyagramlar)
6. `travel_booking` (Uçuş/otel onayları, biniş kartları, harita/rota ekranları)
7. `chat_social_ephemeral` (Sohbet ekranları, geçici doğrulama kodları, sosyal medya gönderileri)

---

### 1.2. Kitap Kapağı, ISBN, Plak/Poster ve Ürün Referansı Tanıma (`product_label` ve `meme_graphic`)

Kullanıcıların fiziksel dünyada veya dijital akışta görüp kaydettiği "sonra bakarım / alırım / okurum" referansları genellikle `product_label` veya `meme_graphic` sınıflarına düşer. Literatürde bu iki sınıfın ham gürültü olarak bırakılmayıp yapılandırılmış koleksiyonlara dönüştürülmesi şu boru hatlarıyla çözülür:

* **Kitap Kapağı ve ISBN Boru Hattı:**
  1. **Nesne Yerelleştirme:** Görüntü içindeki kitap kapağı veya sırtının tespiti (YOLOv8 vb. veya doğrudan VLM odaklama).
  2. **OCR + Barkod Çözümleme:** Kapak üzerindeki başlık, yazar ve yayınevi bilgisinin OCR ile çıkarılması; arka kapaklarda EAN-13 / ISBN barkodlarının `pyzbar` veya ZXing ile okunması.
  3. **Yapılandırılmış Çıkarım ve Katalog Eşleme:** Çıkarılan metnin VLM/LLM ile `{title, author, isbn}` JSON şemasına dönüştürülüp **Google Books API** veya **Open Library API** üzerinden kesin edisyon/meta veri eşlemesinin yapılması.
* **Çok Modlu Ürün, Plak ve Poster Erişimi (*Google Lens* Mimarisi):**
  * Yalnızca OCR'a güvenmek yerine **çift yollu erişim (*dual-path retrieval*)** kullanılır: (1) CLIP, SigLIP veya DINOv2 gibi görsel gömme (*embedding*) uzaylarında kapak tasarımı, tipografi ve renk düzenine göre benzerlik araması; (2) eş zamanlı OCR ile marka, model, albüm adı veya sanatçı metninin Bilgi Grafiği (*Knowledge Graph*) ve ürün kataloglarıyla çapraz doğrulanması.
  * Bu sayede barkodsuz bir **plak kapağı (vinyl)**, **konser/film posteri** veya **kozmetik/takviye şişesi** doğru alt koleksiyona (*Okuma Listesi*, *Müzik & Plak Koleksiyonu*, *Alışveriş İstek Listesi*, *İlaç & Takviye Dolabı*) yönlendirilebilir.
* **`meme_graphic` Alt Sınıflandırması:**
  * Akademik literatür (*A Multimodal Memes Classification: A Survey and Open Research Issues*, `arXiv:2009.08395`; *MemeCLIP*, `arXiv:2409.14703`), görsel-metin hizalaması (CLIP tabanlı çok modlu modeller) kullanarak internetten indirilen görsellerin ayrıştırılabileceğini gösterir.
  * Pratikte `meme_graphic` sınıfı en az 4 farklı niyeti barındırır: (a) **Mizah / Meme / Çıkartma**, (b) **Bilgi Grafiği / İnfografik / Alıntı**, (c) **Etkinlik Afişi / Konser Posteri** (tarih/mekân aksiyonu içerir), (d) **QR Kod / Geçici Grafik**.

---

### 1.3. Aksiyon Odaklı Referans Koleksiyonlarını Kişisel Anı Akışlarından Ayırma (UX ve Taksonomi)

Kişisel Bilgi Yönetimi (PIM) ve İnsan-Bilgisayar Etkileşimi (HCI) araştırmaları, ekran görüntüsü ve referans görsellerinin fotoğraf galerilerinde yarattığı temel gerilimi **"görev yönetimi ile anı yönetiminin çarpışması"** olarak tanımlar:

* **"Understanding Photowork" (Kirk, Sellen, Rother & Wood, CHI 2006):** Dijital fotoğraflarla yakalama sonrası yapılan düzenleme, eleme ve dosyalama emeğini *"photowork"* olarak tanımlar. Kullanıcıların karmaşık veritabanı sorguları yerine **bağlam odaklı görsel gezinmeye (*context-driven browsing*)** dayandığını gösterir; galeriye sızan teknik/aksiyon görselleri bu gezinme deneyimini bozar.
* **"Why do people take Screenshots on their Smartphones?" (Mottelson, ACM DIS 2023):** Ampirik kullanıcı çalışmasıyla ekran görüntülerinin sanıldığı gibi ağırlıklı olarak sosyal paylaşım için değil, **kişisel fayda, bilişsel yük boşaltma (*cognitive offloading*) ve ileriye dönük bellek protezi (*prospective memory*)** amacıyla (yer imi, alışveriş, tarif, rota, geçici UI durumu) çekildiğini kanıtlar. İşletim sistemleri bunları normal kamera fotoğraflarıyla aynı akışa attığı için fotoğraf galerisi bir "dijital çöp çekmecesine" dönüşür.
* **İki Katmanlı Mimari (*Dual-Stream Taxonomy*):**
  1. **Kişisel Anı Akışı (*Personal Memory Stream*):** Kronolojik yaşam zaman çizelgesi ve `ongoing_theme` / `travel_destination` gibi anı albümleri. Sadece `is_noise == false` olan gerçek yaşam anılarını içerir.
  2. **Aksiyon ve Referans Katmanı (*Actionable Reference & Utility Layer*):** Kişisel anı akışından kesin olarak izole edilmiş, niyet temelli referans albümleri (*Tarifler*, *Okuma Listesi*, *Alışveriş Referansları*, *Seyahat Belgeleri*) ile geçici/silinebilir öğeleri (*OTP kodları*, *bulanık kareler*, *tek kullanımlık QR*) ayıran yaşam döngüsü (*lifecycle*) yönetimi.
* **Apple iOS 18 Deseni:** Ana galeri görünümünde *View Options -> Screenshots* filtresiyle ekran görüntülerinin zaman çizelgesinden tek tıkla gizlenebilmesi, ancak *Collections > Utilities* altında kategorize edilmiş biçimde erişilebilir kalması bu iki katmanlı ayrımın güncel UX standardıdır.

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Mevcut kod tabanımız incelendiğinde iki katmanlı ayrımın **kaba düzeyde (coarse-grained)** hâlihazırda kurulduğu, ancak **aksiyon odaklı alt sınıflandırma** açısından önemli fırsatlar barındırdığı görülmektedir:

1. **6 Düz Gürültü Sınıfı (`src/vision_analyzer.py`):**
   * Sistem talimatlarında (`_VISION_SYSTEM_INSTRUCTION` ve `_VISION_SYSTEM_INSTRUCTION_EN`) `is_noise: true` için tam 6 sabit `noise_type` tanımlıdır: `screenshot`, `receipt_doc`, `slide_board`, `blurry`, `product_label`, `meme_graphic`.
   * Bu sınıflar anı albümlerine karışmayı başarıyla engeller; ancak örneğin bir yemek tarifi ekran görüntüsü ile bir banka dekontu veya kod terminali ekran görüntüsü aynı `screenshot` torbasına düşer. Benzer şekilde bir kitap kapağı veya plak fotoğrafı `product_label` ya da `meme_graphic` içine hapsolur.
2. **Sıfır Token Dosya Adı Ön Filtresi (`src/vision_analyzer.py`):**
   * `is_unambiguous_screenshot_filename()` (`_SCREENSHOT_FILENAME_RE`), dosya adında `screenshot`, `screencapture` vb. geçen görselleri VLM'e hiç göndermeden (`API: 0`) doğrudan `noise_type = "screenshot"` olarak işaretler (`screenshot_prefilter_count`).
   * **Kritik Kısıt:** Maliyet açısından çok verimli olan bu ön filtre, VLM'e gitmediği için ekran görüntüsünün *Tarif*, *Okuma Listesi*, *Alışveriş* veya *Seyahat Onayı* olup olmadığını bilmeden hepsini tek `"Ekran Görüntüleri"` / `"Screenshots"` albümüne yönlendirir.
3. **Gürültü Albümü Eşleme ve Anı İzolasyonu (`src/cluster_planner.py`):**
   * `get_noise_album_title()` ve `NOISE_ALBUM_TITLES` / `NOISE_ALBUM_TITLES_EN` sözlükleri, 6 gürültü sınıfını 6 sabit teknik albüm başlığına (*"Ekran Görüntüleri"*, *"Belgeler ve Fişler"*, *"Tahta ve Slayt Notları"*, *"Bulanık ve Hatalı Çekimler"*, *"Ürün ve Alışveriş Referansları"*, *"İndirilen Görseller ve Afişler"*) eşler.
   * Planlayıcı döngüsünde `if row["is_noise"]:` dalı (`noise_policy == "skip"` veya ayrı albüme ekleme) ile bu öğeler `non_noise_rows` listesinden tamamen ayrılır. Dolayısıyla `ongoing_theme` veya `travel_destination` anı albümlerinin gürültüyle kirlenmesi **mevcut mimaride zaten engellenmiştir**. Geliştirme alanı, izole edilen bu `is_noise` havuzunun kendi içinde **aksiyon ve referans alt albümlerine** bölünmesidir.

---

## 3. Uygulama Önerileri (P0 / P1 / P2)

| Öncelik | Öneri | Kapsam ve Beklenen Etki |
| :--- | :--- | :--- |
| **P0** | **İzolasyon Sözleşmesini Koru ve Genişlet (`noise_subtype` şeması)** | `src/vision_analyzer.py` çıktı şemasına opsiyonel `noise_subtype` (veya `actionable_category`) alanı ekle. `is_noise == true` öğelerin `non_noise_rows` ve `ongoing_theme` albümlerine sızmasını yasaklayan mevcut `src/cluster_planner.py` izolasyonunu koru; yalnızca gürültü havuzu içinde alt albüm yönlendirmesi yap. |
| **P0** | **İki Aşamalı Maliyet-Duyarlı Ekran Görüntüsü Yönlendirmesi** | `is_unambiguous_screenshot_filename` sıfır token ön filtresini koru; ancak kullanıcı `"actionable_subtyping"` modunu açtığında yalnızca `noise_type == "screenshot"` olarak işaretlenen kareleri hafif/hızlı bir alt-sınıflandırma çağrısına (contact-sheet veya yerel OCR + küçük VLM) göndererek *Tarifler*, *Okuma Listesi*, *Alışveriş İstek Listesi*, *Seyahat & Rezervasyon*, *Kod & Teknik Notlar* alt albümlerine ayır. |
| **P1** | **`product_label` ve `meme_graphic` İçin Alt Tür ve Yapılandırılmış Çıkarım** | VLM promptuna `product_label` için alt etiketler (*Kitap/Dergi*, *Müzik/Plak*, *Alışveriş Ürünü*, *İlaç/Takviye*) ve `meme_graphic` için alt etiketler (*Etkinlik Afişi*, *İnfografik/Alıntı*, *Meme/Çıkartma*, *QR Kod*) ekle. Etkinlik afişleri ve kitap kapakları için kısa özet/başlık çıkarımı (`visual_summary` içinde kitap/sanatçı adı) iste. |
| **P1** | **`get_noise_album_title` Alt Albüm Desteği (`src/cluster_planner.py`)** | `get_noise_album_title(noise_type, language, noise_subtype=None)` imzasını genişleterek, örneğin `screenshot` + `recipe_food` için *"Kaydedilen Tarifler"* / *"Saved Recipes"*, `product_label` + `reading_book` için *"Okuma Listesi ve Kitaplar"* / *"Books and Reading List"* albümlerini döndür; eşik altı kalanları ana çatı albümde (*"Ekran Görüntüleri"*) tut. |
| **P2** | **Yerel OCR / Barkod (ISBN) + Harici Katalog Zenginleştirme** | Kitap kapağı veya ürün etiketi olarak işaretlenen karelerde yerel barkod okuyucu (`pyzbar`/ZXing) veya OCR ile ISBN/EAN yakalayıp Open Library / Google Books API ile albüm açıklamasına otomatik kitap adı, yazar ve edisyon bilgisi ekleyen opsiyonel bir zenginleştirme adımı kur. |
| **P2** | **Geçici (Ephemeral) vs. Kalıcı Referans Yaşam Döngüsü** | Geçici doğrulama kodları, tek kullanımlık QR kodları, eski biniş kartları ve `blurry` kareleri *"Geçici / Temizlenebilir"* etiketine ayırarak kullanıcıya periyodik arşivleme/silme önerisi sunan bir PIM temizlik raporu üret. |

---

## 4. Kaynaklar ve Referanslar

| Başlık / Sistem | Yazar / Kurum / Yayın Yeri | Bağlantı |
| :--- | :--- | :--- |
| **Pixel Screenshots — AI Collections & Gemini Nano** | Google Official Blog / Pixel Support | https://blog.google/products/pixel/ |
| **Google Photos — Photo Stacks & Documents Categorization** | Google Official Blog | https://blog.google/products/photos/ |
| **Apple iOS Photos — Hide Screenshots & Utilities (Receipts, Documents, QR)** | Apple Support Documentation | https://support.apple.com/guide/iphone/welcome/ios |
| **ScreenAI: A Vision-Language Model for UI and Infographics Understanding** | Baechler vd. (Google DeepMind / IJCAI 2024) | https://arxiv.org/abs/2402.04615 |
| **Screen2Words: Automatic Mobile UI Summarization with Multimodal Learning** | Wang vd. (UIST 2021) | https://arxiv.org/abs/2108.03353 |
| **UIBert: Learning Generic Multimodal Representations for UI Understanding** | Bai vd. (EMNLP 2021) | https://arxiv.org/abs/2107.13731 |
| **Rico: A Mobile App Dataset for Building Data-Driven Design Applications** | Deka vd. (ACM UIST 2017) | https://doi.org/10.1145/3126594.3126651 |
| **Why do people take Screenshots on their Smartphones?** | Aske Mottelson (ACM DIS 2023) | https://doi.org/10.1145/3563657.3596067 |
| **Understanding Photowork** | Kirk, Sellen, Rother & Wood (ACM CHI 2006) | https://doi.org/10.1145/1124772.1124885 |
| **MemeCLIP: Leveraging CLIP Representations for Multimodal Meme Classification** | arXiv (2024) | https://arxiv.org/abs/2409.14703 |
| **A Multimodal Memes Classification: A Survey and Open Research Issues** | arXiv (2020) | https://arxiv.org/abs/2009.08395 |
