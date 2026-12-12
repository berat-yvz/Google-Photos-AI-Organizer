# Alan 63: Çoklu Dil ve Kültürel Takvim, Tatil ve Dini Etkinlik Zekâsı

*Katalog ID:* **K-126**, **K-127** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/event_segmenter.py`, `src/cluster_planner.py`, `src/vision_analyzer.py`, `config.yaml`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Gregoryen, Hicri ve Ay-Güneş Takvimlerinde Hareketli Tatil Tespiti (**K-126**)
Kişisel fotoğraf arşivlerindeki en önemli albümlerin başında kültürel ve dini bayramlar (Ramazan Bayramı, Kurban Bayramı, Nevruz, Noel, Şükran Günü, Ay Yeni Yılı) gelir. Ancak Gregoryen takvimde sabit olmayan bu günler her yıl 10–11 gün kayar:
- **`holidays` + `hijridate` + `lunardate` Füzyonu:** Python `holidays` kütüphanesi ülke bazlı resmi tatilleri (`TR`, `US`, `DE` vb.) üretirken, Hicri takvim günleri (Ramazan 1, Şevval 1, Zilhicce 10) için `hijridate` (*Umm al-Qura* algoritması) ve Doğu Asya ay-güneş takvimi için `lunardate` kullanılır.
- **Gözlemsel $\pm 1$ Gün Toleransı ve Çok Günlü Pencere:** Hilal gözlemi farkları nedeniyle dini bayramlarda $\pm 1$ gün esneklik ve 3–4 günlük çok günlü etkinlik penceresi tanımlanmalıdır.

### 1.2 Yanlış Pozitif Önleme ve Bölgesel Okul Tatili Bağlamı (**K-127**)
Tatil gününde çekilen her fotoğraf bayram/tatil albümüne ait değildir (ör. tatil sabahı çekilen bir market fişi veya ekran görüntüsü):
- **Üçlü Sinyal Füzyonu:** Kültürel tatil etiketi yalnızca `calendar_hit AND (person_count >= 2 OR scene_type in {'celebration', 'gathering', 'dining', 'travel'})` koşulu sağlandığında `event_hint` olarak VLM/küme isimlendiriciye verilmelidir.
- **Bölgesel Okul Tatilleri:** Sömestr ve yaz tatili pencereleri, `event_segmenter.py` içindeki çok günlük gezi birleştirme eşiklerini destekleyici bağlam olarak kullanılabilir.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/event_segmenter.py` | İsteğe bağlı `holidays` / `hijridate` tabanlı çevrimdışı kültürel takvim bağlamı ekleyerek olay segmentlerine `cultural_event_hint` (tarih yasağını ihlal etmeden, yalnızca tema ipucu olarak) sağla. |
| **P1** | `src/cluster_planner.py` | Tatil günü ipucunu kişi sayısı / sosyal bağlam sinyaliyle birleştirerek tekil fiş/ekran görüntülerinin yanlışlıkla bayram albümüne dönüşmesini engelle. |
| **P2** | `config.yaml` | `clustering.cultural_calendar_country: "TR"` ve `enable_cultural_holidays: true` yapılandırma seçeneklerini ekle. |

---

## 3. Kaynaklar
- **K-126:** Python `holidays` Library, `hijridate` (Umm al-Qura Hijri-Gregorian Converter) & `lunardate`
- **K-127:** Multi-Day Cultural Event Windowing & Observational $\pm 1$-Day Lunar Tolerance Patterns
