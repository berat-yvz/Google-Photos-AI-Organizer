# Veri Gizliliği, KVKK ve GDPR Uyum Çerçevesi (`data-privacy-and-kvkk.md`)

## TL;DR (AI Hızlı Özet)
Uygulama yerel-öncelikli çalışır; ancak fotoğraf görselleri, EXIF/GPS koordinatları, yüz/kişi kümeleri (`people_clusters`) ve bulut Gemini API'ye gönderilen 3×3 contact-sheet'ler KVKK (6698) ve GDPR kapsamında kişisel (ve belirli durumlarda özel nitelikli) veri içerir.
Kod tabanı anonim `PERSON_XX`, `PrivacyRedactionFilter`, `sensitive_shield.py` ve `export` ile güçlü teknik koruma sunar; ticari dağıtım öncesi rıza kayıt tablosu, Aydınlatma Metni ve tek komutlu tam yerel veri imha (`purge`) akışı tamamlanmalıdır.
**Not:** Operasyonel taslak çerçevedir; avukat onayı gerektirir.

**Bağımlı/İlgili Dosyalar:** [SECURITY.md](../../SECURITY.md) · [src/privacy_shield.py](../../src/privacy_shield.py) · [src/sensitive_shield.py](../../src/sensitive_shield.py) · [launch-readiness-checklist.md](launch-readiness-checklist.md)

---

## 1. Canlı Kod Tabanından Çıkarılmış Kişisel Veri Envanteri

| Veri Kategorisi | Kodda Saklandığı Yer | Dışa Aktarım (Bulut) | KVKK / GDPR Niteliği |
| :--- | :--- | :--- | :--- |
| **Google Oturum Çerezleri / Token** | `data/.browser_profile/` (yalnızca yerel disk) | Yalnızca Google Photos `batchexecute` RPC | Kimlik doğrulama verisi (gizli) |
| **Fotoğraf Thumbnail & Contact-Sheet** | `data/.cache/thumbnails/`, `data/.cache/contact_sheets/` | **Gemini modunda:** 3×3 contact-sheet Google AI Studio'ya gider. **Ollama/TF-IDF modunda:** Çıkmaz. | Kişisel veri; kimlik/sağlık/yüz içeriyorsa özel nitelikli veri riski |
| **GPS & Konum Geçmişi (`home_base`)** | `photos` (`geo_lat`, `geo_lon`, `geo_city`, `mobility_state`) | Konum çözümleme çevrimdışı GeoNames ile yapılır; metin ipucu Gemini/Gemma'ya özet olarak gidebilir | Hassas konum & alışkanlık verisi |
| **Kişi / Evcil Hayvan Kümeleri** | `people_clusters`, `photo_people` (`sync-people` vars. **kapalı**) | `privacy.send_person_names_to_llm: false` (LLM'e yalnızca `PERSON_XX` / `PET_XX` gider) | Yüz/biyometrik ilişkilendirme verisi |
| **Dosya Adı, Açıklama & Analiz Özeti** | `photos`, `vision_analyses`, `vision_fts` | `spotlight_untrusted_block` ile Gemini/Gemma'ya gider (bulut modunda) | Kişisel veri |
| **API Kullanım & Yürütme Günlükleri** | `api_usage_log`, `data/logs/execute.jsonl` | Dışa gönderilmez; `PrivacyRedactionFilter` ile PII/token maskelenir | Operasyonel teknik log |

---

## 2. Özel Nitelikli Veri (KVKK m. 6) ve Yurt Dışına Aktarım (KVKK m. 9 / GDPR)

1. **Kişisel Kullanım (Ev İçi İstisna) vs. Ticari Veri Sorumluluğu:**
   - Mevcut yerel CLI aracını kişinin yalnızca kendi bilgisayarı ve kendi API anahtarıyla kişisel arşivi için kullanması, tipik olarak kişisel/ev içi faaliyet kapsamındadır (ancak aile üyeleri veya 3. kişilerin fotoğrafları konusunda kullanıcı sorumluluğu sürer).
   - Proje ticari bir SaaS veya merkezi bulut hizmeti sunarsa şirket **Veri Sorumlusu / Veri İşleyen** sıfatı kazanır; KVKK m. 6 (biyometrik yüz kümeleri, sağlık/kimlik fotoğrafları) ve 2024 değişiklikli KVKK m. 9 (yurt dışına aktarım: yeterlilik kararı, standart sözleşme veya istisnai açık rıza) hükümleri doğrudan uygulanır.
2. **Yurt Dışına Veri Aktarımı (Gemini / Google AI Studio):**
   - `vision.provider: "gemini"` veya `vision.embedding_provider: "gemini"` seçildiğinde görsel contact-sheet ve metin özetleri kullanıcının API anahtarıyla Google sunucularına (ABD/AB) iletilir.
   - Kullanıcıya ilk kurulumda (`setup` / Web UI) açıkça **Bulut Modu (Gemini)** vs. **Tam Yerel Mod (Ollama + `local_tfidf`)** seçimi ve aktarım bilgilendirmesi sunulmalıdır.
3. **Önerilen Rıza İspat Tablosu Tasarımı (Ticari/Cloud Sürüm İçin — Kodda Henüz Yok):**
   ```sql
   -- [TODO: Ticari/çok-kullanıcılı sürümde eklenecek]
   CREATE TABLE consent_records (
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       subject_id TEXT NOT NULL,
       consent_type TEXT NOT NULL,      -- 'cloud_vlm_transfer', 'people_sync', 'terms_v1'
       policy_version TEXT NOT NULL,
       granted INTEGER NOT NULL,
       ip_hash TEXT,
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
   );
   ```

---

## 3. İlgili Kişi Hakları: Dışa Aktarma, Silme ve Kod Boşluk Analizi

| Hak / Gereksinim | Mevcut Kod Tabanı Durumu | Kod Boşluğu / Aksiyon |
| :--- | :--- | :--- |
| **Veri Taşınabilirliği (GDPR m. 20)** | **MEVCUT:** `export` (ISO XMP, GeoJSON, BagIt, SQLite `VACUUM INTO`) + `privacy_shield.py` PII temizliği | Üretimde aktif |
| **Bulut Öncesi Hassas Belge Karantinası** | **KISMİ:** `src/sensitive_shield.py` (MRZ/TCKN/Luhn/IBAN/sağlık anahtar kelimeleri) yazıldı ve test edildi | `vision_analyzer.py` + `main.py` CLI bağlantısı tamamlanacak |
| **Unutulma / Yerel Veri İmhası (KVKK m. 7)** | **KISMİ:** `cleanup` yalnızca contact-sheet ve thumbnail temizler; tam DB/profil imhası manuel `data/` silme gerektirir | `cleanup --purge-all-local-data --confirm` (DB + profil + loglar + önbellek güvenli imha) eklenmesi önerilir |
| **Aydınlatma Metni & Rıza Onay Akışı** | **YOK:** CLI `setup` içinde hukuki aydınlatma/aktarım onayı sorulmaz | Ticari çıkış öncesi ilk kurulum ve Web UI açılışında gösterilecek (`[TODO: Avukat onaylı metin]`) |
| **72 Saat Veri İhlali Prosedürü** | **YOK (Yerel Araç):** Merkezi sunucu olmadığı için şirkette kullanıcı verisi tutulmaz | Merkezi sunucu/SaaS açılırsa KVKK Kurumu'na (72 saat) ve ilgili kişilere bildirim SOP'si zorunludur (`[TODO: DPO / İrtibat Kişisi ataması]`) |

---

## 4. Saklama ve İmha Politikası (Yerel Varsayılanlar)

- **Contact-Sheet Görselleri:** Analiz bitiminde otomatik silinir (`vision.auto_clean_contact_sheets: true`).
- **Thumbnail Önbelleği:** 2 GB üst sınır (`paths.thumbnail_cache_max_mb: 2048`); kullanıcı `cleanup --include-thumbs --execute` ile silebilir.
- **SQLite Veritabanı & Yedekler:** Kullanıcı silene kadar yalnızca kendi cihazında saklanır (`data/organizer.db`, `data/backups/`).
- **Ticari SaaS Saklama Süreleri:** `[TODO: Hesap kapatma sonrası 30 gün / yasal fatura kayıtları VUK 5 yıl — mali müşavir ve avukatla kesinleştirilecek]`.
