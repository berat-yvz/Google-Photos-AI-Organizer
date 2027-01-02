# RC3 masaüstü paketleri

## TL;DR (AI Hızlı Özet)
Windows x64, Apple Silicon (macOS 14+) ve Ubuntu x64 aynı CLIP, DINO, tokenizer ve FFmpeg akışını kullanır. Standart CI çıktıları test paketleridir.

**Bağımlı/İlgili Dosyalar:** [İş akışı](../../.github/workflows/desktop.yml) · [Derleme](../../tools/windows_candidate.py) · [İmzalama](../../tools/publisher.py) · [Dizin](scene-review.md#index)

## Çevrimdışı doğrulama

Derleme ağ gerektirir. Dört model dosyası sabit kaynak sürümleri ve SHA-256 ile kontrol edilir. Yerel derlemede [tanımlı dosyalar](../../tools/model_assets.py) `.cache/video-runtime` altında olmalıdır. Model çalışma zamanı bağımlılıklarını iş akışındaki sürümlerle kurup Python 3.11.4 veya daha yeni bir 3.11 yama sürümünde `python -m tools.windows_candidate` çalıştırın. Windows için PowerShell 7 gerekir.

Arşivden çıkarılmış program ayrı profilde scikit-learn çiçek fotoğrafını ve üç saniyelik test videosunu işler. İlk turda beş vektör, ikinci turda beş önbellek isabeti, üçüncü turda tek yeni vektör beklenir. Panelin ana sayfası ve üç API yanıtı kontrol edilir. İkinci makinelerde arşiv özeti ve artımlı çıkarım yeniden sınanır. Bu kontroller albüm doğruluğunu veya tüm tarayıcı etkileşimlerini ölçmez.

## Paket kaynağı

Temiz makine kontrollerinin ardından yalnızca imzalı kaynak kaydı üreten işe OIDC yetkisi verilir. GitHub CLI ile her iç arşivi doğrulayın. Beklenen commit ve dalı ayrıca kontrol edin.

```sh
gh attestation verify "$ARCHIVE" --repo berat-yvz/Google-Photos-AI-Organizer --signer-workflow berat-yvz/Google-Photos-AI-Organizer/.github/workflows/desktop.yml --source-digest "$COMMIT"
```

## Yayıncı imzası

Ayrı ve güvenli bir derleme makinesinde incelenmiş kaynakla `python -m tools.windows_candidate --publisher` çalıştırılır. Kimlik bilgileri işletim sistemi deposunda kalır. Komut standart CI içinde otomatik çalışmaz. Kimlik veya doğrulama hatasında işlem durur.

- Windows için Windows SDK SignTool ve geçerli kod imzalama sertifikası gerekir. `ORGANIZER_WIN_THUMBPRINT` kullanıcı deposundaki sertifikanın 40 haneli parmak izidir. SHA-256 imza ve RFC 3161 zaman damgası sonrasında Authenticode ilkesiyle doğrulanır.
- Apple için `ORGANIZER_MAC_IDENTITY` anahtar zincirindeki tam Developer ID Application kimliği, `ORGANIZER_NOTARY_PROFILE` önceden kaydedilmiş notarytool profilidir. Komut Mach-O dosyalarını imzalar ve yalnızca uygulama dizinini ZIP olarak Apple noter hizmetine gönderir. Kabul ve Gatekeeper kontrolü gerekir. Tar arşivine noter bileti iliştirilmez. İlk açılış ağ gerektirebilir.
- Ubuntu için `ORGANIZER_GPG_FINGERPRINT` yerel GPG anahtarının 40 haneli büyük harfli parmak izidir. Arşivin yanında ayrık `.asc` imzası üretilir. Güvenilir kanaldan teyit edilmiş açık anahtarla `gpg --verify paket.tar.gz.asc paket.tar.gz` çalıştırın.

Yayıncı anahtarlarını, parolaları ve özel sertifika dosyalarını depoya eklemeyin. Test sertifikasını güvenilen köklere yüklemeyin.
