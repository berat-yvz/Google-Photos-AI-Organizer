# Alan 84: Karar Yorgunluğu ve Progresif Açıklama Triyaj UX

- **Katalog ID:** `K-176`, `K-177`, `K-178`
- **Kategori:** İnsan-Bilgisayar Etkileşimi (HCI) ve Ürün Tasarımı Notu (`notlar/`)
- **Araştırma ID(leri):** `ARASTIRMA_KONULARI.md` Alan 84 (Konu 277, 278, 279)
- **Durum:** `inceleniyor`
- **Kanıt Güven Derecesi:** Yüksek (Hakemli HCI Makalesi ve Uzman UX Araştırma Kaynakları — ACM CHI 2019 Honorable Mention, Nielsen Norman Group)
- **Son Doğrulama Tarihi:** 2026-12-13
- **İlgili Modüller (`src/`):** `src/templates/preview.html`, `src/templates/preview.js`, `src/templates/preview.css`, `src/preview_report.py`

---

## Kısa Özet

Google Photos AI Organizer'ın insan-döngüde (HITL) güvenlik modelinde kullanıcı, `execute --execute` öncesinde Web Kontrol Paneli'nde (`127.0.0.1:8765`) planı inceler ve düzenler. Ancak 500–2.000 fotoğraflık bir parti açıldığında tüm albümler ve tüm fotoğraflar aynı görsel öncelikle sunulursa, kullanıcıda **bilişsel aşırı yük (cognitive overload)** ve **karar yorgunluğu (decision fatigue)** oluşur; kullanıcı ya incelemeyi yarıda bırakır ya da düşük güvenli hatalı atamaları gözden kaçırarak körlemesine onaylar. Bu belge; **Progressive & Staged Disclosure (NN/g)** [1], **Simplicity vs. Abundance of Choice (NN/g)** [2], **Minimize Cognitive Load (NN/g)** [3] ve **Guidelines for Human-AI Interaction (Amershi vd., ACM CHI 2019)** [4] ilkelerini `src/templates/preview.html` / `preview.js` kod tabanına uyarlar.

---

## 277. İçsel vs. Dışsal Bilişsel Yük ve Seçim Aşırı Yükü (`K-176`)

### 1. Literatür ve Teknik Bulgular

- **İçsel (Intrinsic) vs. Dışsal (Extraneous) Bilişsel Yük (NN/g) [3]:** Çalışma belleği sınırlıdır. **İçsel bilişsel yük** kullanıcının temel hedefiyle (ör. "Bu fotoğraf doğru albümde mi?") ilgilidir ve tamamen yok edilemez; **dışsal bilişsel yük** ise arayüz kalabalığı, gereksiz metinler veya aynı anda sunulan fazla kontrollerden kaynaklanır ve en aza indirilmelidir. NN/g üç temel strateji önerir: (1) görsel karmaşadan kaçınmak, (2) mevcut zihinsel modellere yaslanmak ve (3) **görev devretme (offloading) + akıllı varsayılanlar (smart defaults)** ile kullanıcının yalnızca gerçekten gerekli kararlara odaklanmasını sağlamak [3].
- **Seçenek Fazlalığı ve Karar Yorgunluğu (NN/g) [2]:** Seçenek sayısı arttıkça bilgi toplama ve karşılaştırma çabası hızla büyür; aşırı seçenek zihinsel yorgunluğa, hatalı seçimlere (slips/mistakes) ve süreci tamamen terk etmeye yol açar [2]. Fotoğraf triyajında her fotoğraf için 40 albümlük düz bir açılır liste (dropdown) göstermek klasik bir seçim aşırı yüküdür.

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/templates/preview.html` (satır 80–130): Üst araç çubuğunda 6 segmentli filtre (`Tümü`, `Mevcut`, `Yeni`, `Gürültü`, `İnceleme`, `Atlanan`) ve "Görünüm" popover'ında sıralama, kart boyutu, 5 kategori ve 4 hızlı filtre çipi bulunmaktadır. `preview.html`, ikincil kontrolleri `more-filters-popover` içine alarak 2 seviyeli progresif açıklama konusunda iyi bir temel atmıştır.
- **Boşluk:** Albüm taşıma menüsünde (dropdown/modal) tüm mevcut ve yeni albümler aynı sırada listelendiğinde 30+ albümlü kütüphanelerde hedef albümü bulmak zorlaşır; ayrıca kullanıcının kaç kritik/düşük güvenli kararı kaldığını gösteren bir **triyaj ilerleme sayacı** yoktur.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-041` (`P1` — Top-3 Semantik Öneri + Arama Odaklı Albüm Taşıma Seçicisi):** `src/templates/preview.js` içinde bir fotoğrafı başka albüme taşırken tüm albüm listesini düz göstermek yerine üstte en yakın **Top-3 aday albümü** (mevcut `plan.json` benzerlik/aday bilgisinden) tek tıkla sun, kalan albümleri arama kutusu arkasına gizle (seçenek aşırı yükünü [2] azaltır).
- **`GO-042` (`P2` — Akıllı Varsayılanlar ve Dışsal Yük Temizliği):** Fotoğraf kartlarında varsayılan görünümde yalnızca görsel, albüm durumu ve düşük-güven uyarı rozeti gösterilsin; teknik metrikler (`similarity_score`, `primary_domain`, `media_key`) yalnızca Lightbox veya hover detayına ertelensin (NN/g 2-seviyeli kural [1][3]).

---

## 278. Progresif ve Aşamalı Açıklama (Progressive vs. Staged Disclosure) (`K-177`)

### 1. Literatür ve Teknik Bulgular

- **2-Seviye Sınırı (NN/g Progressive Disclosure) [1]:** Progresif açıklama, sık kullanılan çekirdek seçenekleri ilk ekranda gösterip ileri/nadir seçenekleri ikincil ekrana erteler; bu sayede öğrenilebilirlik, kullanım verimliliği ve hata oranı iyileşir. NN/g araştırmaları **2 seviyeyi aşan (3+ katmanlı) progresif açıklamanın kullanılabilirliği düşürdüğünü** (kullanıcıların katmanlar arasında kaybolduğunu) göstermektedir [1].
- **Aşamalı Açıklama (Staged Disclosure) [1]:** Bir görev belirgin, az etkileşimli adımlara bölünebiliyorsa (ör. Keşif/Triyaj → Onay/Uygulama), kullanıcıya yalnızca mevcut adıma ait kontrollerin sunulması her adımı sadeleştirir ve hata riskini azaltır [1].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/templates/preview.html` (satır 34–40): `Albümler` ve `İşlemler` sekmeleri temiz bir görev ayrımı sunar. Ancak `Albümler` sekmesi açıldığında yüksek güvenli (%95+) eşleşmeler, yeni çatı albümleri, gürültü albümleri ve `unassigned_review` kareleri tek bir büyük akışta başlar.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-043` (`P0` — "Hızlı Triyaj" (Staged Focus) Modu: Önce Düşük Güven & Yeni Albüm Başlıkları):** `src/templates/preview.html` ve `preview.js` içine tek tıkla açılan 3 adımlı **Odaklı İnceleme (Guided Triage)** akışı ekle:
  1. *Adım 1 — Yeni Albüm Başlıklarını Onayla/Düzenle* (genellikle 3–10 başlık, 15 saniye).
  2. *Adım 2 — Yalnızca Sınırda / Düşük Güvenli Kareleri İncele* (`toggle-low-sim` + `unassigned_review`, toplam fotoğrafların yalnızca %10–20'si).
  3. *Adım 3 — Özeti Onayla ve Kaydet* (yüksek güvenli %80+ eşleşmeler akıllı varsayılan olarak seçili kalır, isteyen detayına girer).
  Böylece 500 fotoğraflık bir planın inceleme süresi dakikalardan ~1–2 dakikaya iner.

---

## 279. İnsan–Yapay Zekâ Etkileşim İlkeleri (ACM CHI 2019) (`K-178`)

### 1. Literatür ve Teknik Bulgular

- **18 İnsan–YZ Etkileşim İlkesi (Amershi vd., Microsoft Research, ACM CHI 2019 Honorable Mention) [4]:** 49 tasarım uygulayıcısı ve 20 yapay zekâ ürünü üzerinde doğrulanan 18 ilke dört evreye ayrılır (*Başlangıçta*, *Etkileşim Sırasında*, *Yanlış Olduğunda*, *Zaman İçinde*). Fotoğraf albümleme triyajında en kritik ilkeler:
  - *Sistemin ne kadar iyi yapabildiğini net göster* (belirsizlik/güven rozeti),
  - *Yanlış olduğunda verimli düzeltme ve kolay geri alma sağla* (tek tuşla reddet/taşı + `Ctrl+Z` Undo),
  - *Kullanıcı eylemlerinden zaman içinde öğren ve öğrendiğini hissettir* (`user_feedback` → sonraki `plan` turunda iyileşme bildirimi) [4].

### 2. Mevcut Kod Tabanımızla Bağlantı

- `src/templates/preview.html` (satır 44) & `src/preview_report.py` (satır 284–295): `Geri Al (Ctrl+Z)` butonu ve `user_feedback` (`prefer_album`, `reject_album`) kaydı zaten mevcuttur!
- **Eksik:** Kullanıcı bir düzeltme yapıp "Kaydet" dediğinde, bu geri bildirimin bir sonraki `plan` çalıştırmasını nasıl etkilediği (ör. *"3 düzeltme yerel hafızaya kaydedildi; sonraki planlamada dikkate alınacak"*) açık bir geri bildirim mesajıyla görünür kılınmamaktadır.

### 3. Uygulanabilir Geliştirme Önerileri

- **`GO-044` (`P1` — `user_feedback` Öğrenme Geri Bildirim Bandı ve Hızlı Klavye Triyajı):** `src/templates/preview.js` içinde "Kaydet" sonrasında kaydedilen `prefer_album`/`reject_album` sayısını gösteren net bir başarı mesajı ekle; Lightbox içinde tek tuşla hızlı triyaj (`A` Onayla, `X` Çıkar, `M` Taşı, `→` Sonraki Belirsiz Kare) kısayollarını standartlaştır.
- **`GO-045` (`P2` — Karar Yorgunluğu ve Oturum Sürekliliği (Auto-Draft Save)):** Kullanıcı 1.000+ fotoğraflık bir planı yarıda bırakıp sekmesini kapatırsa yaptığı düzenlemelerin kaybolmaması için `localStorage` (yalnızca `127.0.0.1` kökeninde, `plan_run_id` anahtarlı) üzerinde otomatik taslak kaydı ve geri yükleme banner'ı ekle.

---

## Google Photos AI Organizer'a Nasıl Entegre Edebiliriz?

1. **Kullanıcı Verimliliği ve Doğruluk:** 3 adımlı Odaklı İnceleme (`GO-043`) ve Top-3 albüm seçicisi (`GO-041`), kullanıcının zihinsel enerjisini yüksek güvenli %80 fotoğraf yerine gerçekten karar gerektiren %10–20 belirsiz kareye yönlendirir.
2. **Sıfır Yeni Bağımlılık:** Tüm iyileştirmeler saf vanilla HTML/CSS/JS (`src/templates/preview.*`) ile uygulanır; loopback (`127.0.0.1`) güvenlik sınırını ve çevrimdışı `pytest` uyumluluğunu korur.
3. **İnsan-Döngüde (HITL) Güven:** Microsoft CHI 2019 ilkeleriyle uyumlu öğrenme bildirimi (`GO-044`) ve otomatik taslak kurtarma (`GO-045`), kullanıcıya kontrolün tamamen kendisinde olduğunu hissettirir.

---

## Kaynaklar ve Referanslar

| No | Katalog ID | Yazar / Kurum ve Eser | Tür / Yayın | Kanıt Güven Derecesi | Bağlantı |
| :---: | :---: | :--- | :--- | :---: | :--- |
| [1] | `K-177` | Nielsen Norman Group (NN/g) — *Progressive Disclosure* (Progressive vs. Staged Disclosure & 2-Level Limit) | Uzman UX Araştırma Yayını | Orta-Yüksek | [NN/g Progressive Disclosure](https://www.nngroup.com/articles/progressive-disclosure/) |
| [2] | `K-176` | Nielsen Norman Group (NN/g) — *Simplicity Wins over Abundance of Choice* | Uzman UX Araştırma Yayını | Orta-Yüksek | [NN/g Simplicity vs Choice](https://www.nngroup.com/articles/simplicity-vs-choice/) |
| [3] | `K-176` | Nielsen Norman Group (NN/g) — *Minimize Cognitive Load to Maximize Usability* (Intrinsic vs. Extraneous Load) | Uzman UX Araştırma Yayını | Orta-Yüksek | [NN/g Minimize Cognitive Load](https://www.nngroup.com/articles/minimize-cognitive-load/) |
| [4] | `K-178` | Amershi, S., Weld, D., Vorvoreanu, M., Fourney, A., Nushi, B., et al. (2019). *Guidelines for Human-AI Interaction* (18 Guidelines) | Hakemli Makale (ACM CHI 2019 Honorable Mention) | Yüksek | [Microsoft Research CHI 2019](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) |
