# Alan 69: Kütüphane Sağlık Skoru ve Kalite Borcu (Quality Debt) Denetimi

*Katalog ID:* **K-138**, **K-139** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/maintenance.py`, `src/db_schema.py`, `src/album_auditor.py`, `src/preview_report.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Bileşik Kütüphane Sağlık Skoru (*Composite Data Health Index*) (**K-138**)
Tekil metrikler (ör. yalnızca bulanık kare sayısı veya yalnızca albümsüz fotoğraf oranı) kullanıcının kütüphane durumunu bütünsel görmesini zorlaştırır. Veri mühendisliğindeki **Composite Data Quality Index (DQI)** yaklaşımıyla 0–100 arası tek bir **Kütüphane Sağlık Skoru** hesaplanabilir:
$$\text{HealthScore} = 100 - \sum_{i} w_i \cdot P_i$$
- **Bileşenler:** Albümsüz (`unassigned`) oranı, bulanık/seri çekim tekrar oranı, EXIF/GPS eksikliği oranı, `album_auditor` çapraz-dil çakışma oranı ve gürültü/ekran görüntüsü oranı.

### 1.2 Zaman Serisi Trend Takibi ve Eyleme Dönüştürülebilir Bakım Reçeteleri (**K-139**)
- **Kalite Borcu (Quality Debt) İzleme:** Her `scan` ve `plan` çalıştırması sonrasında hesaplanan sağlık skoru `library_health_snapshots` tablosuna kaydedilir; böylece kütüphane zaman içinde iyileşiyor mu yoksa "yavaş sızıntı" (gradual decay) mı yaşıyor izlenir.
- **Öncelikli Bakım Reçeteleri (`doctor --health-report`):** Kullanıcıya ham sayılar yerine etki sıralı 3 somut adım sunulur (ör. *"420 seri çekim grubunu temizle → +8 puan"*, *"12 çakışan albüm başlığını birleştir → +5 puan"*).

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/maintenance.py` | `doctor` komutuna 0–100 arası bileşik `Library Health Score` hesaplaması ve en yüksek etkili 3 bakım önerisi çıktısı ekle. |
| **P1** | `src/db_schema.py`, `src/database.py` | `library_health_snapshots` tablosuyla her `scan`/`plan` sonrası sağlık skoru trendini kaydet. |
| **P2** | `src/preview_report.py` | Web Kontrol Paneli üst şeridine `Sağlık Skoru: 84/100 (+6)` rozeti ve trend grafiği ekle. |

---

## 3. Kaynaklar
- **K-138:** Composite Data Quality Index (DQI) & Weighted Penalty Health Scoring Frameworks
- **K-139:** Time-Series Data Technical Debt Auditing & Actionable Remediation Dashboards
