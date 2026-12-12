# Alan 67: Koleksiyon Boşluk Analizi ve Hikâye Tamamlama

*Katalog ID:* **K-134**, **K-135** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/cluster_planner.py`, `src/event_segmenter.py`, `src/preview_report.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Olay/Gezi Hikâyesi Eksik Aşama Tespiti (*Story Arc Completeness*) (**K-134**)
Modern fotoğraf albümü özetleme araştırmaları (CUFED ve multimodal hikâyeleme hatları), bir albümün yalnızca yüksek estetik puanlı kareleri kronolojik dizmekle kalmayıp **olayın alt-aşamalarını (sub-event coverage)** da kapsamasını hedefler.
- **Kapsamlılık vs. Özlülük Dengesi:** Örneğin bir gezi veya doğum günü albümünde hazırlık, ana etkinlik, yemek ve grup fotoğrafı aşamalarından biri tamamen dışarıda kalmışsa (`unassigned_review` havuzuna düşmüşse), kullanıcıya "Bu gezinin 2. günü / akşam yemeği kareleri dışarıda kaldı" uyarısı verilebilir.

### 1.2 Kişi ve Aile Albümlerinde Temsil Adaleti (*Representation Fairness*) ve Yıllık Özet (**K-135**)
- **Algoritmik Önyargı Riski:** Salt estetik ve gülümseme skoruna göre kapak/öne çıkan kare seçen algoritmalar, bazı aile üyelerini veya sessiz anları sistematik olarak dışlayabilir.
- **Temsil Dengesi Kısıtı:** Alt-modüler çeşitlilik seçiminde (`submodular_diversity`), etkinlikte yer alan her anonim kişi kimliğinin (`PERSON_XX`) en az 1 temsilci kareyle albüm özetinde yer alması sağlanır.
- **Yıllık Özet Şablonu (`Year-in-Review`):** 12 aya dengeli dağılmış, tekrar etmeyen ve yüksek estetik skorlu yıllık özet albümü üretimi.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/cluster_planner.py` | Temsilci kare seçiminde anonim kişi kapsama oranını (`person_coverage_ratio`) çeşitlilik puanına dahil ederek bazı aile üyelerinin tamamen dışlanmasını önle. |
| **P1** | `src/event_segmenter.py` | Çok günlük gezilerde `unassigned_review` havuzuna düşen gün/alt-olay boşluklarını tespit edip kullanıcıya öneri olarak sun. |
| **P2** | `main.py`, `src/cluster_planner.py` | 12 aya dengeli dağılımlı `plan --year-in-review <yıl>` özet albümü şablonu ekle. |

---

## 3. Kaynaklar
- **K-134:** Photo Album Storytelling, Sub-Event Completeness & *CUFED* Summarization Benchmarks
- **K-135:** Representation Fairness in Automated Photo Curation & Year-in-Review Submodular Selection
