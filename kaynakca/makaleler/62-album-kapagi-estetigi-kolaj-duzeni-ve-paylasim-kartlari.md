# Alan 62: Otomatik Albüm Kapağı Estetiği, Kolaj Düzeni ve Paylaşım Kartları

*Katalog ID:* **K-124**, **K-125** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/cluster_planner.py`, `src/preview_report.py`, `src/templates/preview.html`, `src/templates/preview.css`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Yüz-Farkındalıklı ve Odak-Noktalı Albüm Kapağı Seçimi (**K-124**)
Bir albümün kapağı (`cover_media_key`), yalnızca küme merkezine (medoid) en yakın kare olduğunda, grup fotoğraflarında veya dikey çekimlerde 16:9 / 1:1 kırpma sırasında yüzler kesilebilir.
- **Saliency + Face Bounding Box Optimizasyonu:** *Shen et al.* ("Automatic Image Cropping using Visual Composition, Boundary Simplicity and Content Preservation Models") ve *Yan et al.* ("Learning the Change for Automatic Image Cropping") çalışmalarında, hedef en-boy oranına (ör. `16:9` veya `1:1`) göre **yüz sınırlayıcı kutularını (face bounding boxes)** ve yüksek belirginlik (saliency) bölgelerini tamamen kapsayan pencere seçimi önerilir.
- **VLM Tabanlı Kırpma (*Cropper*, Google Research):** *Lee et al.* ("Cropper: Vision-Language Model for Image Cropping through In-Context Learning") çalışması, en-boy oranı farkındalıklı kırpma penceresi seçimini VLM bağlam içi öğrenmeyle dinamik hale getirir.
- **Pratik Kapak Puanı:** `cover_score = 0.4 * aesthetic_sharpness + 0.35 * face_inclusion_ratio + 0.25 * aspect_fit_score`.

### 1.2 Otomatik Çoklu Kare Kolaj, Bento Izgara ve Paylaşım Kartları (**K-125**)
Web Kontrol Merkezi'nde (`src/templates/preview.html`) veya dışa aktarılan statik HTML galerilerde albümleri tek bir küçük resim yerine 3–6 temsilci kareden oluşan **Bento ızgara / kolaj** ile göstermek, kullanıcının albüm içeriğini tek bakışta anlamasını hızlandırır:
- **En-Boy Oranı Koruyan Paketleme:** Yatay (`4:3`, `16:9`) ve dikey (`3:4`, `9:16`) kareleri tek bir `16:9` Open Graph (`og:image`) veya albüm kartı içinde bozmadan yerleştirmek için 2-sütunlu / 3-slotlu asimetrik Bento şablonları kullanılır.
- **CSS `object-position` Odak Noktası:** Yüz veya belirginlik merkezi biliniyorsa `object-position: X% Y%` ile tarayıcıda sıfır ek dosya maliyetiyle akıllı kırpma sağlanır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/cluster_planner.py` | Albüm temsilcisi/kapağı seçerken yalnızca medoid uzaklığına değil, keskinlik (`compute_laplacian_sharpness`) + yüz kapsama + yatay/dikey oran uyumuna göre deterministik `cover_media_key` puanlaması yap. |
| **P1** | `src/templates/preview.html`, `src/templates/preview.css` | Albüm kartlarında ilk 3–4 temsilci kareyi en-boy oranına duyarlı mini Bento kolaj ızgarası olarak göster. |
| **P2** | `src/preview_report.py` | Statik HTML dışa aktarımında albüm başlığı, tarih aralığı ve 3 kareli kolajdan oluşan yerel `og:image` / paylaşım özet kartı üret. |

---

## 3. Kaynaklar
- **K-124:** Shen et al. — *Automatic Image Cropping using Visual Composition, Boundary Simplicity and Content Preservation Models* & Lee et al. (Google Research) — *Cropper: Vision-Language Model for Image Cropping*
- **K-125:** Yan et al. — *Learning the Change for Automatic Image Cropping* & CSS `object-position` / Bento Grid Aspect-Ratio Packing Patterns
