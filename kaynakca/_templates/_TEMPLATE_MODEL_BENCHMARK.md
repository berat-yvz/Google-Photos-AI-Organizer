---
id: "K-XXX"
title: "[Model / Donanım Benchmark Başlığı]"
tier: "tier-3-market" # Hakemli benchmark ise tier-2-peer-reviewed
domain: "[NN-alan-adi]"
category: "benchmarklar"
status: "inceleniyor"
verified_at: "YYYY-AA-GG"
related_modules: ["src/vision_analyzer.py", "src/local_vlm.py", "src/embeddings.py"]
primary_url: "https://..."
---

# [K-XXX] — Model & Maliyet Benchmark Kartı: [Model / Test Adı]

## TL;DR (AI Hızlı Özet)
[Kıyaslanan VLM/LLM/embedding modellerinin 3×3 contact-sheet doğruluğu, JSON şema uyumu, Free Tier RPM/RPD limiti veya yerel RAM/VRAM gereksinimi özeti.]

**Bağımlı/İlgili Dosyalar:** [kaynakca/README.md](../README.md) · [config.yaml](../../config.yaml) · [docs/02-architecture/pipelines-and-automation.md](../../docs/02-architecture/pipelines-and-automation.md)

---

## 1. Test Koşulları ve Metodoloji
- **Model(ler) & Sürüm:** [Örn: `gemini-3.5-flash-lite` vs `gemma-4-31b-it` vs `gemma4:e4b`]
- **Veri Seti / Örneklem:** [Sentetik altın-set / 3×3 contact-sheet çözünürlüğü]
- **Donanım / Ortam:** [CPU/RAM veya bulut API katmanı]

## 2. Ölçüm Tablosu

| Model | Girdi Maliyeti / Kota (RPD/RPM) | Ortalama Gecikme | Şema Uyumu | Başlık Sadakati / Kalite |
| :--- | :--- | :---: | :---: | :---: |
| `[Model A]` | `[Değer]` | `[ms]` | `[%]` | `[Skor]` |
| `[Model B]` | `[Değer]` | `[ms]` | `[%]` | `[Skor]` |

## 3. Yönlendirme ve `config.yaml` Kararı
- **Birincil / Yedek / Yerel Rolü:** [Hangi aşamada kullanılacak?]
- **Riskler:** [Model kullanımdan kalkma (deprecation), 429 kota, halüsinasyon veya VRAM taşması]
