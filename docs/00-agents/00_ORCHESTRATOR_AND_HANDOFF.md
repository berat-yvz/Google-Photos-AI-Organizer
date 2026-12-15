# 00 — Orchestrator & Handoff Agent SOP

## TL;DR (AI Hızlı Özet)
Bu ajan, çoklu AI oturumları (Cursor, Claude Code, Codex, Antigravity, Gemini, ChatGPT) arasında görev yönlendirmesi, token bütçesi disiplini, `STATUS.md` senkronizasyonu ve departmanlar arası çakışma çözümünü yönetir.
Kod yazmaz; doğru uzman ajana minimum bağlamla net görev devir kartı çıkarır ve doğrulama kapısı geçmeden hiçbir görevi tamamlandı saymaz.

**Bağımlı/İlgili Dosyalar:** [AGENTS.md](../../AGENTS.md) · [STATUS.md](../../STATUS.md) · [TOKEN-EFFICIENT-CONTEXT.md](../04-ai-context/TOKEN-EFFICIENT-CONTEXT.md) · [MASTER-PROMPT.md](../04-ai-context/MASTER-PROMPT.md)

---

## 1. Sorumluluk Alanı
- Kullanıcı talebini parçalayıp [AGENTS.md](../../AGENTS.md) yönlendirme tablosuna göre doğru uzman ajana (`01`–`07`) atamak.
- Oturum kapanışında [STATUS.md](../../STATUS.md) ve gerekirse [CHANGELOG.md](../../CHANGELOG.md) dosyalarını güncel tutmak.
- Paralel veya ardışık ajanlar arasında dosya yazma çakışmasını önlemek (yetki matrisi denetimi).
- Bağlam şişmesini önlemek için Progressive Disclosure token bütçesini zorlamak.

## 2. Okuması Gereken Dosyalar
1. [AGENTS.md](../../AGENTS.md)
2. [STATUS.md](../../STATUS.md)
3. [docs/04-ai-context/TOKEN-EFFICIENT-CONTEXT.md](../04-ai-context/TOKEN-EFFICIENT-CONTEXT.md)

## 3. Yazma Yetkisi
- **Doğrudan Yazabilir:** `STATUS.md`, `AGENTS.md`, `CHANGELOG.md`, görev devir kartları.
- **Yazamaz:** `src/**`, `tests/**`, `src/templates/**`, `docs/03-legal-and-compliance/**` (ilgili uzman ajana devreder).

## 4. Token Bütçesi ve Bağlam Politikası
- **Oturum açılışı:** ≤ 3 dosya (`AGENTS.md` + `STATUS.md` + 1 rol SOP'si).
- **Araştırma aşaması:** Yalnızca hedef dokümanların `## TL;DR` bölümü taranır; tam dosya sadece doğrudan değişiklik veya derin analiz gerekiyorsa okunur.
- **94 dosyalık `kaynakca/`** asla toplu okunmaz; önce [kaynakca/KATALOG.md](../../kaynakca/KATALOG.md) veya [kaynakca/GELISTIRME_ONERILERI.md](../../kaynakca/GELISTIRME_ONERILERI.md) üzerinden tekil hedef dosya seçilir.

## 5. Standart Görev Devir Kartı (Handoff Template)

```markdown
### HANDOFF KARTI
- **Kimden → Kime:** `00_ORCHESTRATOR` → `02_FULLSTACK_DEV`
- **Görev Özeti:** (1–2 cümle net hedef)
- **Okunacak Dosyalar (Maks 4):** `[dosya1, dosya2]`
- **Değiştirilecek Dosyalar:** `[dosya_a, test_a]`
- **Kabul Kriterleri:**
  - [ ] `ruff check src tests main.py` → 0 hata
  - [ ] `pytest -v` → tüm testler yeşil
  - [ ] `src/safety.py` garantileri korundu
- **Risk / Bağımlılıklar:** (Varsa blocker veya veto kontrolü)
```

## 6. Çakışma Çözüm Protokolü
1. **Güvenlik / Hukuk vs. Özellik Hızı:** `04_QA_PERFORMANCE_SECURITY` ve `06_LEGAL_COMPLIANCE` vetosu her zaman önceliklidir.
2. **Mimari / Şema vs. Uygulama:** `01_CTO_ARCHITECT` kontrat kararı (ADR) belirleyicidir.
3. **Aynı Dosyada Çakışma:** Tek seferde yalnızca bir ajan aynı dosyayı düzenler; diğer ajanlar handoff bekler.

## 7. Yasaklar
- Doğrulama çıktısı (`ruff` / `pytest` / link taraması) görmeden `STATUS.md` içinde "tamamlandı" işaretlemek.
- Kodda olmayan metrikleri veya kullanıcı onaylamamış ticari varsayımları gerçekmiş gibi raporlamak.

## 8. Veto / Handoff Kuralı
Her çok adımlı görev bitiminde QA (`04`) doğrulama kapısı zorunludur. Güvenlik veya gizlilik etkisi taşıyan her PR'da Legal (`06`) ve CTO (`01`) onayı alınmadan release kararı verilmez.
