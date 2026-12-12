# Alan 68: Yerel Ağ (LAN) Mobil Triyaj ve QR Kod Eşleştirme

*Katalog ID:* **K-136**, **K-137** · *Durum:* `inceleniyor` · *İlgili Modüller:* `src/preview_report.py`, `src/templates/preview.html`, `src/templates/preview.js`, `main.py`

---

## 1. Araştırma Özeti ve Temel Bulgular

### 1.1 Sıfır-Bulut LAN Mobil Triyaj ve QR Kod + Geçici Bearer Token (**K-136**)
Masaüstü Web Kontrol Merkezi'nde (`ui` komutu) 500+ fotoğrafı tek tek incelemek yerine, kullanıcının koltuğundan telefonuyla aynı yerel ağ (`192.168.x.x`) üzerinden **hızlı kaydırma (swipe triage)** yapabilmesi büyük ergonomik avantaj sağlar.
- **QR Kod Eşleştirme Yükü:** Masaüstü arayüzü `http://<local-ip>:<port>/mobile?token=<ephemeral_token>` adresini yerel olarak QR koda dönüştürür; telefon kamerasıyla tarandığında buluta hiç çıkmadan doğrudan yerel sunucuya bağlanır.
- **Kısa Ömürlü (Ephemeral) Bearer Token:** Statik parola yerine yalnızca o oturum süresince geçerli, tek kullanımlık veya 30 dakika TTL'li kriptografik rastgele token (`secrets.token_urlsafe(32)`) kullanılır; sunucu kapandığında token geçersiz olur.

### 1.2 Dokunmatik Odaklı 60 FPS Kaydırma Jestleri (**K-137**)
- **Swipe Triage Deseni:** Sağ kaydırma = albüme onayla, sol kaydırma = `unassigned_review` / reddet, yukarı kaydırma = kapak adayı yap. CSS `transform: translateX()` ve `touch-action: pan-y` ile sıfır bağımlılıklı 60 fps akıcı kart geçişi sağlanır ve kararlar anında `/api/feedback` üzerinden `user_feedback` tablosuna yazılır.

---

## 2. Kod Tabanı Eşleştirmesi ve P0 / P1 / P2 Önerileri

| Öncelik | Hedef Modül | Somut Öneri |
| :--- | :--- | :--- |
| **P0** | `src/preview_report.py` | Varsayılan `127.0.0.1` bağlamasını koruyup yalnızca açıkça `--lan-mobile` bayrağı verildiğinde `0.0.0.0` + zorunlu `ephemeral_bearer_token` doğrulaması aç. |
| **P1** | `src/templates/preview.html`, `src/templates/preview.js` | Mobil ekranlar için dokunmatik kaydırma (`swipe left/right`) triyaj kartı görünümü ve masaüstünde QR kod eşleştirme modalı ekle. |
| **P2** | `src/job_runner.py` | Mobil oturumdan gelen `user_feedback` kararlarını masaüstü Web UI'a SSE üzerinden anlık yansıt. |

---

## 3. Kaynaklar
- **K-136:** Local-First LAN QR Code Pairing & Ephemeral Bearer Token Security Patterns
- **K-137:** Touch-First Mobile Web UI Swipe Triage & CSS `translateX` 60fps Gesture Patterns
