# Domain 59: Bağımlılık Tedarik Zinciri Güvenliği, SBOM ve Tekrarlanabilir Derleme

**Kapsam:** Python ML + tarayıcı otomasyonu yığınlarında hash-sabitli tekrarlanabilir kilit dosyaları (`uv.lock`, `pip-compile --generate-hashes`, `pip install --require-hashes`, PEP 751 `pylock.toml`), otomatik zafiyet denetimi ve tedarik zinciri hijyeni (`pip-audit`, Google `OSV-Scanner`, OpenSSF Scorecard, Dependabot/CodeQL), SBOM üretimi (CycloneDX / SPDX, `cyclonedx-py`) ve açık kaynak masaüstü sürümleri için SLSA v1.0 derleme kökeni (GitHub Artifact Attestations).

---

## 1. Literatür ve Teknik Bulgular

### 1.1 Python Ekosisteminde Tedarik Zinciri Tehditleri (Ampirik Bulgular)

Açık kaynak Python projelerinde `requirements.txt` içinde alt sınır (`>=`) ile gevşek bırakılan bağımlılıklar, yalnızca derleme tekrarlanabilirliğini (reproducibility) bozmakla kalmaz; doğrudan yazılım tedarik zinciri saldırılarına açık bir yüzey oluşturur:

- **PyPI Kötü Amaçlı Paket Yaşam Döngüsü:** Guo ve ark. (*An Empirical Study of Malicious Code in PyPI Ecosystem*, ASE 2023 / arXiv:2309.11021), 4.600'den fazla kötü amaçlı paket dosyasını inceleyerek bunların %50'sinden fazlasının çoklu davranış (bilgi hırsızlığı + uzaktan komut çalıştırma) sergilediğini ve yaklaşık **%74,8'inin doğrudan kaynak dağıtımı (`sdist`) kurulumu sırasında** sisteme sızdığını ortaya koymuştur. Ayrıca yansı (mirror) sunucuların, paket PyPI'dan silindikten sonra bile kötü amaçlı sürümleri barındırmaya devam edebildiği gösterilmiştir.
- **Paket Karışıklığı ve Yazım Hatası Saldırıları (Typosquatting / Package Confusion):** Neupane ve ark. (*Beyond Typosquatting: An In-depth Look at Package Confusion*, USENIX Security '23), basit klavye hatalarının ötesinde geliştiricileri yanıltan 13 farklı sözdizimsel ve anlamsal paket karışıklığı mekanizmasını sınıflandırmıştır.
- **İçe Aktarma (Import) Anında Kod Çalıştırma:** Chen & Li (*Python Import as an Execution Boundary*, arXiv:2609.14791), Python'da `import` ifadesinin modül düzeyindeki kodu otomatik tetiklemesinin, tedarik zinciri yüklerinin aktivasyonu için doğal bir yürütme sınırı oluşturduğunu belgelemiştir.

### 1.2 Hash-Sabitli Tekrarlanabilir Kilit Dosyaları vs. Sabitlenmemiş `requirements.txt`

| Yaklaşım | Sürüm Sabitleme | Geçişli (Transitive) Bağımlılıklar | Kriptografik Bütünlük (SHA-256) | Araç Bağımsızlığı | `sdist` Kod Çalıştırma Riski |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`requirements.txt` (`>=`)** | Yok (her kurulumda en yeni sürüm) | Çözümlenmemiş / değişken | Yok | `pip` | Yüksek (`--only-binary` yoksa) |
| **`pip-compile --generate-hashes` + `pip install --require-hashes`** | Tam (`==`) | Tamamı kilitli | Var (`--hash=sha256:...`) | `pip` / `pip-tools` | `--only-binary :all:` ile engellenebilir |
| **`uv.lock`** | Tam | Çapraz platform tam graf | Var (wheel + sdist hash'leri) | `uv` yerel formatı | `uv` ile yönetilir |
| **PEP 751 `pylock.toml`** | Tam | Tamamı kilitli + marker'lar | Zorunlu (hash doğrulama) | **Standart (araçtan bağımsız)** | Yalnızca dağıtım/kurulum odaklı |

**Temel Teknik İlkeler:**
1. **PyPA Hash-Checking Mode (`pip install --require-hashes`):** `pip`, varsayılan olarak yalnızca sürüm numarasını kontrol eder; bir ayna/vekil sunucu veya ele geçirilmiş depo aynı sürüm etiketi altında farklı bir arşiv sunarsa sessizce kurar. `--require-hashes` (veya dosyada tek bir `--hash` bulunması) **ya hep ya hiç** kuralını uygular: tüm doğrudan ve geçişli paketlerin `==` ile sabitlenmiş olması ve her biri için geçerli `sha256` özetinin bulunması zorunludur; aksi halde kurulum derhal durdurulur.
2. **Sdist Derleme Boşluğu ve `--only-binary :all:`:** Bir paket `.whl` yerine `.tar.gz` (`sdist`) olarak indirilirse `pip`, yerel makinede derleme arka ucunu (`pyproject.toml` / `setup.py`) çalıştırır ve bu aşamada keyfi kod yürütülmesi riski doğar. Güvenlik açısından kritik CI ve sürüm boru hatlarında `pip install --require-hashes --only-binary :all: -r requirements.lock.txt` kullanılması önerilir.
3. **PEP 751 (`pylock.toml`) ve `uv.lock` Birlikteliği:** Brett Cannon tarafından yazılan ve kabul edilen **PEP 751**, Python için araçtan bağımsız, TOML tabanlı, diff gürültüsünü en aza indiren ve kriptografik hash'leri yerleşik olarak zorunlu kılan resmi kilit dosyası standardıdır (`pylock.toml` veya `pylock.<name>.toml`). `uv`, çalışma alanı ve geliştirme durumu için kendi `uv.lock` formatını birincil doğruluk kaynağı olarak korurken, `uv export --format pylock.toml -o pylock.toml` komutuyla PEP 751 uyumlu dışa aktarım ve `uv sync pylock.toml` / `uv pip install -r pylock.toml` ile doğrudan kurulum desteği sunar.
4. **PEP 735 Bağımlılık Grupları (`[dependency-groups]`):** Çalışma zamanı bağımlılıkları ile test/lint (`pytest`, `ruff`) araçlarını `requirements.txt` içinde karıştırmak yerine `pyproject.toml` içinde PEP 735 `[dependency-groups]` (`dev`, `test`, `security`) altında ayırmak, üretim dağıtım yüzeyini ve SBOM gürültüsünü küçültür.

### 1.3 Otomatik Zafiyet Denetimi ve Tedarik Zinciri Hijyeni

#### `pip-audit` vs. Google `OSV-Scanner`

| Özellik | `pip-audit` (PyPA) | Google `OSV-Scanner` |
| :--- | :--- | :--- |
| **Ekosistem Kapsamı** | Yalnızca Python (PyPI) | Çoklu ekosistem (Python, GitHub Actions, Go, npm, Docker vb.) |
| **Veri Kaynağı** | PyPA Advisory DB (PyPI API; `-s osv` ile OSV'ye geçilebilir) | Doğrudan **OSV.dev** (PyPA + GHSA + CVE birleşimi) |
| **Yerel Kilit Dosyası Desteği** | `requirements.txt`, `pyproject.toml` (`uv.lock` / `poetry.lock` için önce export gerekir) | `uv.lock`, `poetry.lock`, `Pipfile.lock`, `pdm.lock`, `requirements.txt`, SBOM'lar |
| **Çalışma Modeli** | Girdi türüne göre çözümleme/kurulum gerektirebilir | **Salt statik analiz** (kod çalıştırmaz, Python kurulumu gerektirmez) |
| **Otomatik Düzeltme** | `--fix` bayrağı ve CycloneDX SBOM çıktısı desteği | Salt tanısal (yüksek hız, çoklu dil standardizasyonu) |

#### OpenSSF Scorecard, GitHub Actions SHA Sabitleme, Dependabot ve CodeQL
- **OpenSSF Scorecard (`ossf/scorecard-action`):** Depoyu 0–10 arası puanlar. Python CI iş akışlarında en sık puan kaybettiren kontroller:
  - *Pinned-Dependencies:* Üçüncü parti GitHub Actions'ların `@v4` gibi değiştirilebilir etiketler yerine tam commit SHA'sına sabitlenmesi (`uses: actions/checkout@<40-char-sha> # v4.2.2`).
  - *Token-Permissions:* İş akışı düzeyinde en az ayrıcalık (`permissions: contents: read`) tanımlanması.
  - *Dependency-Update-Tool:* `.github/dependabot.yml` içinde hem `pip` (veya `uv`) hem de `github-actions` ekosistemlerinin haftalık güncellenmesi; Dependabot, SHA sabitli Action'ların sürüm güncellemelerini otomatik olarak yeni commit SHA'sı ile açar.
  - *SAST:* Python için **CodeQL** (`github/codeql-action/init` ve `analyze`, `languages: ['python']`) çalıştırılması; özellikle ML veri işleme (`numpy`, `scipy`, `pillow`) ve tarayıcı otomasyonu (`patchright`) katmanlarındaki güvensiz seri hale getirme, yol geçişi (path traversal) ve enjeksiyon risklerini statik olarak yakalar.

### 1.4 SBOM Üretimi (`cyclonedx-py`) ve SLSA v1.0 Derleme Kökeni (GitHub Artifact Attestations)

#### CycloneDX vs. SPDX ve Düzenleyici Çerçeve
- **CycloneDX (`cyclonedx-py` / Ecma-424):** OWASP tarafından geliştirilen, uygulama güvenliği, CVE/VEX (Vulnerability Exploitability Exchange) ve Dependency-Track entegrasyonu odaklı SBOM standardıdır. Python ortamlarında `cyclonedx-py requirements` veya `cyclonedx-py environment` ile doğrudan `bom.json` üretir ve lisans alanı için SPDX lisans ifadelerini (`MIT`, `Apache-2.0`) kullanır.
- **SPDX (ISO/IEC 5962):** Linux Foundation tarafından yönetilen, yasal uyumluluk, telif hakkı ve dosya düzeyi lisans soy kütüğü odaklı standarttır.
- **NTIA/CISA Minimum Elements ve AB Siber Dayanıklılık Yasası (EU CRA - Regulation (EU) 2024/2847):** NTIA/CISA asgari öğeleri (sağlayıcı, bileşen adı, sürüm, PURL/CPE benzersiz tanımlayıcısı, bağımlılık ilişkisi, SBOM yazarı ve zaman damgası) küresel temel standardı belirler. AB CRA (Ek I, Bölüm II), piyasaya sunulan dijital ürünlerde makine tarafından okunabilir SBOM zorunluluğu getirir; ticari olmayan saf topluluk açık kaynak projeleri muaf olsa da ticari dağıtım veya paketleme yapan masaüstü uygulamaları için derin geçişli bağımlılıkların takibi fiili zorunluluktur.

#### SLSA v1.0 Build Track ve GitHub Artifact Attestations
- **SLSA v1.0 Build Track Seviyeleri:**
  - **Build L1:** Derleme platformu imzasız da olsa köken (provenance) metaverisi üretir.
  - **Build L2:** Barındırılan (hosted) CI platformu (örn. GitHub Actions) `in-toto` formatında (`https://slsa.dev/provenance/v1`) kriptografik olarak imzalanmış köken üretir; derleme sonrası kurcalamaya karşı korur.
  - **Build L3:** Güçlü yalıtım (isolated runners / reusable workflows) ve derleme betiğinin kendi imzalama anahtarına erişemediği sahteciliğe dayanıklı (unforgeable) köken sağlar.
- **GitHub Artifact Attestations (`actions/attest-build-provenance` / `actions/attest@v4` ve `actions/attest-sbom`):** Sigstore OIDC kısa ömürlü sertifikaları ile anahtar yönetimi yükü olmadan **kutudan çıktığı haliyle SLSA Build L2** kökeni üretir (`permissions: id-token: write, contents: read, attestations: write`). Son kullanıcılar masaüstü sürümünü indirdikten sonra tek komutla doğrulayabilir:
  - Köken doğrulama: `gh attestation verify <ARTIFACT> -R <OWNER>/<REPO>`
  - SBOM doğrulama: `gh attestation verify <ARTIFACT> --predicate-type https://cyclonedx.org/bom -R <OWNER>/<REPO>`

---

## 2. Mevcut Kod Tabanımızla Bağlantı

Depomuzdaki `requirements.txt`, `pyproject.toml` ve `.github/workflows/ci.yml` dosyaları incelendiğinde aşağıdaki somut tedarik zinciri ve tekrarlanabilirlik açıkları tespit edilmiştir:

1. **Sabitlenmemiş `requirements.txt` (`>=` alt sınırları):**
   - `requirements.txt` toplam 16 paketi yalnızca alt sınır (`>=`) ile tanımlar: tarayıcı otomasyonu (`patchright>=1.64.0`), LLM SDK (`google-genai>=1.0.0`), doğrulama/serileştirme (`pydantic>=2.9.0`, `pyyaml>=6.0.2`), görüntü işleme ve bilimsel ML yığını (`pillow>=10.4.0`, `imagehash>=4.3.1`, `numpy>=2.0.0`, `scipy>=1.14.0`, `scikit-learn>=1.5.0`), CLI/yardımcılar (`typer>=0.12.5`, `rich>=13.9.0`, `tenacity>=9.0.0`, `python-dotenv>=1.0.1`) ve geliştirme/test araçları (`pytest>=8.3.0`, `pytest-asyncio>=0.24.0`, `ruff>=0.8.0`).
   - **Riskler:** Hiçbir kilit dosyası (`uv.lock` veya `pylock.toml`) ve SHA-256 hash doğrulaması yoktur. Özellikle `numpy`, `scipy`, `scikit-learn`, `pillow` ve `patchright` gibi ikili (native) uzantı/tarayıcı ikilisi indiren ağır paketlerde geçişli bağımlılık kaymaları hem sessiz davranış değişikliklerine hem de ayna/PyPI tedarik zinciri risklerine yol açabilir.
   - Ayrıca `pytest`, `pytest-asyncio` ve `ruff` gibi geliştirme araçlarının çalışma zamanı bağımlılıklarıyla aynı `requirements.txt` içinde yer alması, üretim SBOM'unu ve saldırı yüzeyini gereksiz yere büyütmektedir.

2. **`pyproject.toml` Eksikliği:**
   - Mevcut `pyproject.toml` yalnızca `[tool.pytest.ini_options]` ve `[tool.ruff]` bölümlerini içermektedir. `[project]` meta verisi, çalışma zamanı `dependencies` listesi ve PEP 735 `[dependency-groups]` (`dev`) ayrımı tanımlı değildir.

3. **`.github/workflows/ci.yml` Güvenlik ve Sürüm Hijyeni Eksiklikleri:**
   - `actions/checkout@v4` ve `actions/setup-python@v5` commit SHA yerine değiştirilebilir sürüm etiketleriyle (`@v4`, `@v5`) çağrılmaktadır.
   - Workflow düzeyinde açık `permissions:` bloğu tanımlanmamıştır (en az ayrıcalık ilkesi ihlali).
   - `pip install --upgrade pip` ve `pip install -r requirements.txt` komutları `--require-hashes` veya `--only-binary :all:` olmadan çalışmaktadır.
   - CI boru hattında `pip-audit`, `osv-scanner`, OpenSSF Scorecard, Dependabot (`.github/dependabot.yml`), CodeQL, CycloneDX SBOM üretimi ve SLSA derleme kökeni imzalaması henüz bulunmamaktadır.

---

## 3. Önceliklendirilmiş Aksiyon Önerileri (P0 / P1 / P2)

### P0 — Acil ve Yüksek Etkili Temel Önlemler
1. **Çalışma Zamanı ve Geliştirme Bağımlılıklarını Ayırma + Hash-Sabitli Kilit Dosyası:**
   - `pyproject.toml` içine `[project.dependencies]` ve PEP 735 `[dependency-groups]` (`dev = ["pytest>=8.3.0", "pytest-asyncio>=0.24.0", "ruff>=0.8.0"]`) ekleyin.
   - `uv lock` ile `uv.lock` üretin ve CI uyumluluğu için `uv export --format pylock.toml -o pylock.toml` (veya `uv pip compile --generate-hashes pyproject.toml -o requirements.lock.txt`) ile SHA-256 hash'li kilit dosyası oluşturun.
   - `.github/workflows/ci.yml` içinde kurulumu `pip install --require-hashes --only-binary :all: -r requirements.lock.txt` (veya `uv sync --locked`) ile kilitleyin.
2. **CI İş Akışında Zafiyet Taraması (`osv-scanner` / `pip-audit`) ve GitHub Actions SHA Sabitleme:**
   - `.github/workflows/ci.yml` içindeki `actions/checkout` ve `actions/setup-python` adımlarını tam 40 karakterlik commit SHA'larına sabitleyin ve üst düzeye `permissions: contents: read` ekleyin.
   - PR ve push tetikleyicilerine `google/osv-scanner-action` (veya `pip-audit -r requirements.lock.txt --desc`) adımı ekleyerek bilinen CVE'lerde derlemeyi durdurun.

### P1 — Otomasyon ve Sürekli Hijyen
3. **Dependabot Yapılandırması (`.github/dependabot.yml`):**
   - Hem `github-actions` (SHA sabitli Action güncellemeleri için) hem de `pip` / `uv` ekosistemi için haftalık otomatik PR açacak şekilde `.github/dependabot.yml` ekleyin.
4. **CodeQL SAST ve OpenSSF Scorecard Entegrasyonu:**
   - Python için haftalık ve PR tabanlı `.github/workflows/codeql.yml` ekleyin.
   - `ossf/scorecard-action` ile depo güvenlik skorunu düzenli ölçün ve GitHub Security sekmesine SARIF olarak raporlayın.

### P2 — Sürüm Dağıtımı, SBOM ve SLSA Köken Doğrulaması
5. **CycloneDX SBOM Üretimi (`cyclonedx-py`):**
   - Sürüm (release) iş akışında `cyclonedx-py environment --of json -o sbom-cyclonedx.json` (veya kilit dosyasından) çalıştırarak NTIA/CISA asgari öğelerini ve PURL tanımlayıcılarını içeren SBOM artefaktını GitHub Release varlıklarına ekleyin.
6. **SLSA Build L2+ Köken ve SBOM İmzalaması (GitHub Artifact Attestations):**
   - Sürüm iş akışında `permissions: { id-token: write, contents: read, attestations: write }` ile `actions/attest-build-provenance` (veya `actions/attest@v4`) ve `actions/attest-sbom` çalıştırın.
   - README / sürüm notlarında kullanıcıların indirilen masaüstü paketini `gh attestation verify` ile nasıl doğrulayabileceğini belgeleyin.

---

## 4. Kaynaklar ve Referanslar

| Başlık / Kaynak | Tür | Odak Konu | URL |
| :--- | :--- | :--- | :--- |
| **PEP 751 – A file format to record Python installations** | Resmi PEP Standardı | `pylock.toml` standardı ve hash zorunluluğu | https://peps.python.org/pep-0751/ |
| **PEP 735 – Dependency Groups in pyproject.toml** | Resmi PEP Standardı | Çalışma zamanı ve dev bağımlılık ayrımı | https://peps.python.org/pep-0735/ |
| **Python Packaging User Guide – Dependency Groups** | Resmi Dokümantasyon | `[dependency-groups]` kullanımı | https://packaging.python.org/en/latest/specifications/dependency-groups/ |
| **pip Documentation – Secure Installs (Hash-checking Mode)** | Resmi Dokümantasyon | `--require-hashes` ve `--only-binary` | https://pip.pypa.io/en/stable/topics/secure-installs/#hash-checking-mode |
| **Astral `uv` Docs – Locking and Syncing** | Resmi Dokümantasyon | `uv.lock`, `uv sync`, `pylock.toml` export | https://docs.astral.sh/uv/concepts/projects/syncing/ |
| **PyPA `pip-audit` (GitHub / PyPI)** | Açık Kaynak Araç | Python CVE/PyPA zafiyet denetimi | https://github.com/pypa/pip-audit |
| **Google `OSV-Scanner` Documentation** | Resmi Dokümantasyon | Çoklu ekosistem statik kilit dosyası taraması | https://google.github.io/osv-scanner/ |
| **OpenSSF Scorecard (GitHub)** | Açık Kaynak Araç | Otomatik tedarik zinciri hijyeni puanlaması | https://github.com/ossf/scorecard |
| **OWASP CycloneDX Standard** | Standart | Uygulama güvenliği ve VEX odaklı SBOM | https://cyclonedx.org/ |
| **CycloneDX Python (`cyclonedx-python`)** | Açık Kaynak Araç | Python için CycloneDX SBOM üreticisi | https://github.com/CycloneDX/cyclonedx-python |
| **SLSA Specification v1.0** | Güvenlik Standardı | Build Track L1–L3 ve `in-toto` köken modeli | https://slsa.dev/spec/v1.0/ |
| **GitHub `actions/attest-build-provenance`** | Resmi GitHub Action | Sigstore tabanlı SLSA Build L2+ imzalama | https://github.com/actions/attest-build-provenance |
| **Guo et al. – An Empirical Study of Malicious Code in PyPI Ecosystem** | Akademik Makale (arXiv:2309.11021) | 4.600+ PyPI kötü amaçlı paket analizi | https://arxiv.org/abs/2309.11021 |
| **Neupane et al. – Beyond Typosquatting: Package Confusion** | Akademik Makale (USENIX Sec '23) | 13 paket karışıklığı saldırı mekanizması | https://www.usenix.org/conference/usenixsecurity23/presentation/neupane |
| **Chen & Li – Python Import as an Execution Boundary** | Akademik Makale (arXiv:2609.14791) | `import` anında kod çalıştırma ve açıklar | https://arxiv.org/abs/2609.14791 |
