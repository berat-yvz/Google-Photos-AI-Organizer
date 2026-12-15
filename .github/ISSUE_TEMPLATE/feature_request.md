---
name: Özellik İsteği (Feature Request)
about: Yeni bir özellik, algoritma veya UX iyileştirmesi önerin
title: "[FEAT] "
labels: enhancement
assignees: ""
---

## TL;DR (AI Hızlı Özet)
Önerilen özelliğin çözdüğü problemi, yıkıcı-olmayan/tarih-yasaklı/gizlilik-öncelikli ilkelerle uyumunu ve varsa ilgili `kaynakca/` referansını belirtin.

**Bağımlı/İlgili Dosyalar:** [CONTRIBUTING.md](../../CONTRIBUTING.md) · [docs/01-product/project-overview.md](../../docs/01-product/project-overview.md) · [kaynakca/GELISTIRME_ONERILERI.md](../../kaynakca/GELISTIRME_ONERILERI.md)

---

## Çözdüğü Problem
Kullanıcı veya geliştirici açısından hangi ihtiyacı/darboğazı çözüyor?

## Önerilen Çözüm
- Beklenen CLI komutu / Web UI akışı / `config.yaml` parametresi:
- Etkilenecek modüller (biliniyorsa):

## Proje İlkeleriyle Uyum
- [ ] Fotoğraf silme, arşivleme veya albümden çıkarma gerektirmiyor (yıkıcı-olmayan garanti).
- [ ] Tarih bazlı albüm oluşturmuyor (tematik albüm ilkesi).
- [ ] Varsayılan gizliliği (`send_person_names_to_llm: false`, loopback Web UI) koruyor.
- [ ] Çevrimdışı `pytest` ile test edilebilir.
