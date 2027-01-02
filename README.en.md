# Google Photos AI Organizer

[![Offline CI Tests](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml/badge.svg)](https://github.com/berat-yvz/Google-Photos-AI-Organizer/actions/workflows/ci.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Language / Dil:** [Türkçe](README.md) | English

## TL;DR (AI Quick Summary)
Local-first, non-destructive Python CLI (**25 commands**) + loopback Web Control Center (**14 HTTP API routes**) + read-only MCP server (**3 tools**) that organizes Google Photos into subject-, trip-, event-, and people-based thematic albums instead of date folders.
Runs without a GPU on 4–8 GB RAM using SQLite WAL (**14 tables + FTS5**), allowlist-guarded `batchexecute` RPCs (`src/safety.py`), ABTT+CSLS+PhotoTOC+HITL planning, and **291 offline tests** (53 files).
Independent MIT open-source tool; not affiliated with or endorsed by Google LLC.

**Related Files:** [AGENTS.md](AGENTS.md) · [STATUS.md](STATUS.md) · [docs/README.md](docs/README.md) · [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [CHANGELOG.md](CHANGELOG.md) · [kaynakca/README.md](kaynakca/README.md)

[Synthetic archives](docs/02-architecture/scale-validation.md) · [SQLite and the 100K dashboard](docs/02-architecture/round2.md) · [Local pilot and Windows build](docs/02-architecture/round3.md)

## Local scene review

Use [offline CLIP review](docs/02-architecture/scene-review.md) to classify photos or four frames per video and generate a read-only HTML gallery.

RC3 builds for Windows x64, macOS 14+ Apple Silicon and Ubuntu x64 include DINO, CLIP and FFmpeg. The [vector index](docs/02-architecture/scene-review.md#index) updates during scan, analysis and local import. Use `--no-skip-videos` to include videos.

With a prepared local vector index, run `python main.py plan --fusion` or use **Actions → Refresh suggestions**. Open a photo under **Suggestions** to inspect the evidence, add it to the plan, choose another album or dismiss the match. Save the plan to reuse your choices during the next refresh. [Input format and learning](docs/02-architecture/scene-review.md#fusion).

## 1.2.0rc3 release candidate

Open a photo in **Priority Review** to compare up to three closer albums. The gain measures cosine similarity, not probability. Choosing a suggestion edits the plan only. Save the plan in the local server dashboard to retain preferences for future planning. Standalone HTML cannot write to SQLite.

`clustering.adaptive_cluster_thresholds` raises membership and small-to-large merge thresholds by up to 0.08 for themes with eight or more members. Set it to `false` for fixed thresholds. Rocchio can also use up to 512 eligible previously organized examples with matching models and dimensions. Local TF-IDF skips historical vectors because its vocabulary can change between runs.

On Windows with PyInstaller and PowerShell 7, run `python -m tools.windows_candidate`. The [workflow](.github/workflows/desktop.yml) combines the project version with a build number. TEST archives carry a temporary untrusted signature. No trust root is installed. Production distribution requires a publisher signature.

---

A resumable, **local-first** Python automation tool that organizes your Google Photos library into **thematic, subject- and event-based albums instead of date folders** like `"January 2026"`.

It bypasses the Google Photos Library API restrictions (following the March 31, 2025 removal of `photoslibrary.readonly`) by running through your own desktop Chrome session and a free Google AI Studio (Gemini / Gemma) API key.

> **Before You Start — Quick Summary**
> - **Requirements:** Python 3.11+ (3.13 recommended), desktop Google Chrome, and a free Gemini API key.
> - **Hardware:** No GPU, PyTorch, or local ML weights needed. Runs smoothly on standard 4–8 GB RAM Windows, macOS, and Linux machines.
> - **Safety:** Dry-run by default. You inspect and adjust everything in an offline Interactive HTML Preview first—the tool **never** deletes, archives, or removes photos from existing albums.
> - **Languages:** Supports both English (`vision.language: "en"`) and Turkish (`vision.language: "tr"`) album naming and utility categories.

---

## Table of Contents

- [Step-by-Step Installation](#step-by-step-installation)
- [Quick-Start Workflow (Step by Step)](#quick-start-workflow-step-by-step)
- [Large Libraries & Free-Tier Quota Tips](#large-libraries--free-tier-quota-tips)
- [Existing Album Audit & Consolidation (`audit-albums`)](#existing-album-audit--consolidation-audit-albums)
- [CLI Command Reference](#cli-command-reference)
- [Common Settings (`config.yaml`)](#common-settings-configyaml)
- [Safety Guards](#safety-guards)
- [Troubleshooting](#troubleshooting)
- [Technical Architecture & Features](#technical-architecture--features)
- [Tests, License & Attribution](#tests-license--attribution)

---

## Step-by-Step Installation

### 1. Clone the Repository

```bash
git clone https://github.com/berat-yvz/Google-Photos-AI-Organizer.git
cd Google-Photos-AI-Organizer
```

### 2. Create a Virtual Environment & Install Dependencies

#### macOS / Linux (Bash / Zsh)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

> **macOS / Linux Tip:** Keep `.venv` activated (`source .venv/bin/activate`) and run commands with `python main.py ...`.

#### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
```

#### Windows (Command Prompt / CMD)

```cmd
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
```

> **Windows Tip:** After setup, you do not need to activate `.venv` every time—you can run any command directly with `.\gphotos.cmd ...` in both PowerShell and CMD.

### 3. Get a Free Gemini API Key & Save It in `.env`

1. Go to [Google AI Studio API Key](https://aistudio.google.com/apikey) and click **Create API key**.
2. **Important:** Choose a project **without billing attached** (or with active credits) to use the Free Tier quota—otherwise you may hit `402 RESOURCE_EXHAUSTED`.
3. Save the key in your local **`.env`** file (**never** in `.env.example` or git; `.env` is gitignored):
   - **Easiest method:** Open `.env` in any text editor (e.g., Notepad) and replace `your_api_key_here` with your key:
     ```env
     GEMINI_API_KEY=PASTE_YOUR_API_KEY_HERE
     ```
   - **Alternative (without saving the key in shell history):**

     **macOS / Linux:**
     ```bash
     read -rsp "GEMINI_API_KEY (hidden): " key && echo && printf "GEMINI_API_KEY=%s\n" "$key" > .env
     ```

     **Windows (PowerShell):**
     ```powershell
     $sec = Read-Host 'GEMINI_API_KEY (hidden)' -AsSecureString
     $key = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
     Set-Content -Path '.\.env' -Value "GEMINI_API_KEY=$key"
     ```

### 4. (Optional) Set Output Language to English

Open [config.yaml](config.yaml) and change `vision.language: "tr"` to:

```yaml
vision:
  language: "en"
```

This switches generated album names, utility/noise album titles (`Screenshots`, `Documents and Receipts`, etc.), and LLM naming prompts to English.

---

## Quick-Start Workflow (Step by Step)

Run the steps below in order. Starting with a **200-photo batch** lets you test and verify the whole pipeline in a few minutes.

*(The examples below use `python main.py`. On Windows, replace `python main.py` with `.\gphotos.cmd`—and avoid pasting `#` comment lines into Windows CMD.)*

### Step 1 — Sign In to Google Photos (One-Time)

Opens a visible Chrome window so you can sign in to your Google account. Your session stays cached locally under `data/.browser_profile`.

```bash
python main.py init-login
```

> If Google shows *"This browser or app may not be secure"*, run `python main.py init-login --cdp` instead.

### Step 2 — (Recommended) Sync & Audit Existing Albums

Syncs your existing albums and marks dated or narrow single-event albums as **frozen (read-only)** so new photos are not added to old event archives. It also detects overlapping albums you may want to consolidate.

```bash
python main.py sync-albums
```

```bash
python main.py audit-albums
```

### Step 3 — Scan Your First 200 Photos

Scans your library in 200-item batches, caches local thumbnails, and groups burst shots. Passing `--resume` picks up right where the previous scan left off on future runs.

```bash
python main.py scan --limit 200 --resume
```

### Step 4 — Analyze Photos

First separates screenshots, receipts, and blurry shots locally at zero API cost, then labels remaining representatives via 3×3 contact sheets using Gemini Vision (with automatic Gemma 4 fallback).

```bash
python main.py analyze
```

### Step 5 — Generate a Dry-Run Plan

Matches analyzed photos to your active thematic albums and clusters the rest into new album proposals. Nothing is modified in Google Photos yet.

```bash
python main.py plan --cluster-algo hdbscan
```

*(You can also omit `--cluster-algo` to use the default `agglomerative` clustering, or pass `--cluster-algo finch`.)*

### Step 6 — Inspect & Edit in the Interactive HTML Preview

Opens an offline gallery (`data/plan_preview.html`) in your browser where you can:
- Uncheck items you want to skip,
- Move individual cards or whole groups to another existing or new album,
- Assign `unassigned_review` items,
- Rename proposed albums.

```bash
python main.py preview --open
```

If you make changes, click the export button in the preview (`Güncel plan.json İndir`) and save the downloaded file over `data/plan.json`.

### Step 7 — Review Summary & Apply to Google Photos

First run `execute` without flags to see the exact dry-run action counts:

```bash
python main.py execute
```

When you are ready to apply the changes to Google Photos, add `--execute`:

```bash
python main.py execute --execute
```

### Step 8 — Check Progress Anytime

Displays album counts, scan cursor status, pipeline stage totals, and recent execution runs:

```bash
python main.py status
```

---

## Large Libraries & Free-Tier Quota Tips

When organizing thousands of photos on the Google AI Studio Free Tier, run the pipeline in **batches (`scan` → `analyze` → `plan` → `execute --execute`)**:

1. Scan and analyze the next batch:
   ```bash
   python main.py scan --limit 200 --resume
   python main.py analyze
   ```
2. **What if the Daily Embedding Quota (`RPD`) Runs Out During `plan`?**
   - `plan` uses `gemini-embedding-001` and may stop if your Free Tier daily embedding quota is reached.
   - Every vector computed up to that point is **automatically saved** in SQLite (`data/organizer.db`)—nothing is lost.
   - You do **not** have to wait 24 hours to organize the photos already embedded. Run:
     ```bash
     python main.py plan --cluster-algo hdbscan --only-cached-embeddings
     python main.py preview --open
     python main.py execute --execute
     ```
   - Once the daily quota resets, re-run `python main.py plan --cluster-algo hdbscan` to embed only the remaining photos.

### Free-Tier Quota & Model Routing

| Task | Primary Model | Automatic Fallback / Notes |
| :--- | :--- | :--- |
| **3×3 Contact-Sheet & Single Vision Analysis** | `gemini-3.5-flash-lite` | Automatically switches to `vision.fallback_model` (`gemma-4-31b-it` multimodal) upon 429/quota exhaustion, with JSON-schema-in-prompt fallback when `response_schema` is unsupported. |
| **Borderline Judge & Cluster Naming** | `gemma-4-31b-it` (`vision.text_model`) | Provides **14,400 RPD** on AI Studio Free Tier without consuming `gemini-3.5-flash-lite` quota; falls back to `vision.model` if unavailable. |
| **Semantic Embeddings** | `gemini-embedding-001` | Cached in SQLite (`embedding_blob` and `centroid_blob`); re-running `plan` uses 0 embedding calls for cached items. |

---

## Existing Album Audit & Consolidation (`audit-albums`)

Over time, many Google Photos libraries accumulate overlapping albums for the same topic (e.g., `"Vienna Highlights"` and `"vienna vlog"`).

`audit-albums` inspects your local SQLite database without requiring an API key or browser, reports why older albums were frozen, detects overlapping album groups via title roots and ABTT centroid similarity, and prints a copy-paste YAML snippet for [config.yaml](config.yaml):

```yaml
albums:
  blocklist_existing_albums:
    - "vienna vlog"
  canonical_album_map:
    "vienna vlog": "Vienna Highlights"
```

* `blocklist_existing_albums`: Prevents new photos from being added directly to secondary/legacy albums.
* `canonical_album_map`: Redirects items matched to a secondary album automatically to the canonical album (`"Vienna Highlights"`).

---

## Desktop and local archives

On Windows double-click [Organizer.cmd](Organizer.cmd). Running from source requires Python 3.11+ and internet for the initial dependency install. The [bundle workflow](.github/workflows/desktop.yml) builds folders with Python for Windows, macOS and Linux. Extract the entire archive and open Organizer. Close the console to stop the panel. The desktop profile is GooglePhotosAIOrganizer under local app data on Windows or the home directory elsewhere. Run CLI commands from that folder to share its catalog.

Local analysis requires Ollama with the configured vision model. The provider flag applies to one invocation. Set `vision.provider: ollama` for persistence. The default Gemini provider sends data to the cloud. Local vision defaults to TF-IDF planning and skips cloud naming.

```shell
gphotos run --backend local --root ./Photos --provider ollama --limit 500
gphotos import-takeout ./Takeout --no-skip-videos
gphotos analyze --provider ollama --no-skip-videos
gphotos plan --provider ollama --no-skip-videos
gphotos smart-albums rule.json -o selection.json
```

`rule.json`

```json
{"album_title":"Forest trails","predicate":{"field":"theme","op":"contains","value":"forest"}}
```

Use **Open smart album** to load selection.json and filter the current plan. Local and Takeout items cannot be written to Google. Reimport skips existing paths. MP4/MOV frame extraction requires system ffmpeg. Default screening checks filenames and descriptions without image OCR. Protect the offline HTML as personal data because it includes thumbnails.

## CLI Command Reference

| Command | Description | Key Options |
| :--- | :--- | :--- |
| `init-login` | Opens visible Chrome once to sign in and verify `WIZ_global_data` session tokens. | `--cdp`, `--cdp-url`, `--config` |
| `sync-albums` | Incrementally syncs album list, renames, deletions, and thematic eligibility without scanning photos. | `--force-full`, `--config` |
| `audit-albums` | Audits local SQLite albums offline; lists frozen reasons, noise albums, and overlapping sprawl groups (`--apply` creates a `.bak` backup and merges hints). | `--apply`, `--config` |
| `scan` | Phase 1: Delta-syncs albums, scans library via RPC, excludes videos by default (`skip_videos: true`), fetches `EzkLib` server noise hints, caches `=w512-h512-no` thumbnails, runs temporal geo-propagation, dHash burst grouping, and offline geo enrichment. | `--limit / -n` (default 200), `--resume`, `--reset-cursor`, `--skip-in-albums / --no-skip-in-albums`, `--skip-videos / --no-skip-videos`, `--skip-album-sync`, `--force-full-album-sync` |
| `geo-enrich` | Phase 1b: Runs offline GeoNames + `cKDTree` home-base/trip classification (`home_base`, `domestic_trip`, `international_trip`) and bracketed city propagation for GPS-less frames. | `--no-download`, `--config` |
| `sync-people` | Phase 1c: Read-only indexing of Google Photos People & Pets clusters with anonymized aliases (`PERSON_XX` / `PET_XX`). | `--max-clusters`, `--max-pages`, `--config` |
| `analyze` | Phase 2: Runs local pre-filters, profiles active albums, and classifies chronological contact sheets + low-confidence single re-verification. | `--limit / -n`, `--batch-size` (default 9), `--mode` (`contact_sheet` / `multi_image`), `--skip-in-albums / --no-skip-in-albums`, `--skip-videos / --no-skip-videos`, `--enrich-albums / --no-enrich-albums` |
| `plan` | Phase 3: Runs ABTT+CSLS, Gemma 4 Judge, PhotoTOC event segmentation, `Agglomerative`/`HDBSCAN`/`FINCH`, 4 album archetypes, cohesion guard, and session smoothing to generate `plan.json` + `plan_preview.html` (Dry-Run). | `--min-album-size`, `--merge-min-similarity`, `--cluster-algo` (`agglomerative` / `hdbscan` / `finch`), `--embedding-provider` (`gemini` / `ollama` / `local_tfidf`), `--abtt / --no-abtt`, `--judge / --no-judge`, `--session-smoothing / --no-session-smoothing`, `--skip-in-albums / --no-skip-in-albums`, `--skip-videos / --no-skip-videos`, `--only-cached-embeddings`, `--output / -o` |
| `preview` | Builds the interactive HTML Preview (`plan_preview.html`) from `plan.json`, or starts a local server (`--serve`) to save edits directly back to disk & SQLite. | `--plan`, `--output / -o`, `--open`, `--serve`, `--port` (default 8765), `--config` |
| `ui` | Launches the local loopback Web Control Center (`127.0.0.1:8765`) for Plan review, Operations, FTS5 search, Rebalancer, and Analytics. | `--port` (default 8765), `--no-open`, `--config` |
| `execute` | Phase 4: Shows dry-run action counts or creates a rolling SQLite backup and applies approved `plan.json` writes (`--only-album` supports selective apply). | `--plan`, `--execute`, `--limit-actions`, `--only-album`, `--config` |
| `setup` | First-time setup wizard for `.env` API key, language, video policy, and embedding provider. | `--api-key`, `--language`, `--embedding-provider`, `--skip-videos`, `--non-interactive` |
| `estimate` | Estimates pending Vision, Embedding, and Taxonomy API requests offline before running. | `--skip-in-albums`, `--skip-videos`, `--embedding-provider`, `--config` |
| `export` | Exports PII-scrubbed metadata to ISO 16684-1 `.xmp` sidecars, RFC 7946 `.geojson`, RFC 8493 BagIt archive, or SQLite `VACUUM INTO`. | `--format`, `--output / -o`, `--config` |
| `verify-archive` | Verifies SHA-256 integrity of an exported RFC 8493 BagIt archive offline. | `ARCHIVE_DIR` |
| `mcp` | Starts the read-only local JSON-RPC MCP server (`search_photos`, `list_albums`, `get_library_stats`). | `--config` |
| `compare-plans` | Compares two `plan.json` files side-by-side (album coverage, review counts, similarity). | `PLAN_A`, `PLAN_B` |
| `run` | Safe end-to-end dry-run orchestrator: executes `scan -> analyze -> plan -> preview` sequentially (never calls `execute`). | `--limit / -n`, `--resume / --no-resume`, `--cluster-algo`, `--embedding-provider`, `--auto-cached-fallback`, `--open`, `--config` |
| `backfill-metadata` | Recovers missing `taken_at_ms` from filenames and backfills `source_hint` offline in SQLite. | `--config` |
| `backfill-taxonomy` | Populates `primary_domain`, `social_context`, and `activity_label` on legacy `vision_analyses` rows via text model (0 Vision quota). | `--limit / -n`, `--batch-size`, `--config` |
| `cleanup` | Prunes temporary `contact_sheets/` JPEGs and optionally cleans thumbnails for organized/skipped items (dry-run by default). | `--execute`, `--include-thumbs`, `--no-contact-sheets`, `--config` |
| `doctor` | Checks config, `.env`, Chrome profile, SQLite `PRAGMA quick_check` integrity, and pending queue backlog offline. | `--config` |
| `status` | Displays album index counts, scan cursor state, pipeline progress, and recent execution history. | `--config` |

---

## Common Settings (`config.yaml`)

Default settings in [config.yaml](config.yaml) work out of the box. The options users tweak most often are:

| Setting | Default | Purpose |
| :--- | :--- | :--- |
| `vision.language` | `"tr"` | Language for generated album names, utility/noise albums, and LLM prompts (`"en"` or `"tr"`). |
| `vision.skip_videos` / `scan.skip_videos` | `true` | Excludes videos from albumization and token usage (`--no-skip-videos` overrides per run). |
| `vision.embedding_provider` | `"gemini"` | Embedding backend: `"gemini"`, local `"ollama"` (`bge-m3`), or zero-quota `"local_tfidf"`. |
| `vision.noise_policy` | `"separate_albums"` | Whether screenshots/receipts/blurry shots go into dedicated utility albums (`"separate_albums"`) or are skipped (`"skip"`). |
| `clustering.algorithm` | `"agglomerative"` | Clustering algorithm for new album proposals (`"agglomerative"`, `"hdbscan"`, or `"finch"`). |
| `clustering.min_album_size` | `35` | Minimum photos required for a general new album (archetype overrides: `12` for trips/events, `15` for people/pets). |
| `albums.blocklist_existing_albums` / `canonical_album_map` | `[]` / `{}` | Consolidates overlapping albums using snippets generated by `audit-albums`. |
| `scan.enable_people_sync` | `false` | When `true` (or via `sync-people`), indexes people/pet clusters locally using anonymized `PERSON_XX` / `PET_XX` labels. |

<details>
<summary>View full config.yaml reference</summary>

* **`browser`**: `profile_dir`, `channel: "chrome"`, `headless: false`, `cdp_url`, `rpc_timeout_ms: 60000`, `thumbnail_concurrency: 8`, `thumbnail_size_param: "w512-h512-no"`.
* **`scan`**: `library_source` (`"library"` | `"archive"` | `"both"`), `page_size: 500`, `skip_in_albums: true`, `skip_videos: true`, `album_sample_count: 5`, `burst_hamming_threshold: 5`, `burst_max_gap_seconds: 180`, `enable_server_noise_index: true`, `server_noise_max_pages: 6`, `enable_temporal_geo_propagation: true`, `geo_propagation_max_gap_minutes: 60`, `geo_propagation_max_distance_meters: 2000.0`, `enable_geo_intelligence: true`, `auto_download_geonames: true`, `home_base_radius_km: 50.0`, `day_trip_max_km: 120.0`, `trip_geo_bracket_max_hours: 12.0`, `home_base_coords: null`, `enable_people_sync: false`, `people_sync_max_clusters: 40`, `people_sync_max_pages: 5`.
* **`albums`**: `allow_shared_album_writes: false`, `exclude_dated_existing_albums: true`, `exclude_catchall_existing_albums: true`, `allowlist_existing_albums: []`, `blocklist_existing_albums: []`, `exclude_narrow_event_albums: true`, `narrow_event_max_span_days: 4.0`, `narrow_event_min_age_days: 30.0`, `narrow_event_min_items: 10`, `canonical_album_map: {}`, `album_item_limit: 20000`, `write_batch_size: 250`.
* **`vision`**: `language: "tr"` (`"tr"` | `"en"`), `skip_videos: true`, `model: "gemini-3.5-flash-lite"`, `fallback_model: "gemma-4-31b-it"`, `text_model: "gemma-4-31b-it"`, `embedding_provider: "gemini"` (`"gemini"` | `"ollama"` | `"local_tfidf"`), `embedding_model: "gemini-embedding-001"`, `embedding_output_dim: 768`, `ollama_base_url: "http://127.0.0.1:11434"`, `ollama_embedding_model: "bge-m3"`, `mode: "contact_sheet"`, `grid_rows: 3`, `grid_cols: 3`, `contact_sheet_resolution: "HIGH"`, `single_image_resolution: "LOW"`, `low_confidence_threshold: 0.65`, `skip_in_albums: true`, `enable_filename_prefilter: true`, `enable_screen_aspect_prefilter: true`, `screen_aspect_ui_flatness_threshold: 0.22`, `enable_blur_prefilter: true`, `blur_laplacian_threshold: 28.0`, `enable_blur_block_guard: true`, `blur_block_threshold: 60.0`, `enrich_existing_albums: true`, `max_retries: 5`, `request_delay_sec: 0.0`, `noise_policy: "separate_albums"` (`"separate_albums"` | `"skip"`).
* **`clustering`**: `algorithm: "agglomerative"` (`"agglomerative"` | `"hdbscan"` | `"finch"`), `hdbscan_min_cluster_size: 5`, `hdbscan_min_samples: 3`, `min_album_size: 35`, `enable_archetype_sizing: true`, `min_trip_album_size: 12`, `min_event_album_size: 12`, `min_people_album_size: 15`, `enable_multiview_graph: true`, `multiview_moment_boost: 0.08`, `multiview_trip_boost: 0.12`, `multiview_people_boost: 0.10`, `enable_cannot_link_trips: true`, `existing_album_min_similarity: 0.89`, `merge_min_similarity: 0.86`, `enable_cohesion_guard: true`, `min_cluster_cohesion_abtt: 0.32`, `min_cluster_cohesion_raw: 0.78`, `min_member_centroid_sim_abtt: 0.18`, `min_member_centroid_sim_raw: 0.72`, `enable_abtt_csls: true`, `abtt_top_components: 1`, `abtt_min_samples: 12`, `csls_k_albums: 5`, `csls_k_photos: 10`, `csls_auto_match_threshold: 0.16`, `csls_vision_confirm_threshold: 0.06`, `csls_borderline_threshold: 0.04`, `abtt_cluster_min_similarity: 0.25`, `enable_borderline_judge: true`, `borderline_judge_batch_size: 25`, `enable_session_smoothing: true`, `session_max_gap_minutes: 45`, `session_max_distance_meters: 500.0`, `session_min_size: 3`, `session_majority_ratio: 0.70`.
* **`privacy`**: `send_person_names_to_llm: false`, `pet_cluster_names: []`.
* **`paths`**: `db_path`, `thumbnails_dir`, `album_samples_dir`, `contact_sheets_dir`, `plan_path`, `plan_preview_path`, `logs_dir`.

</details>

---

## Safety Guards

All hard safety policies are enforced in code inside [src/safety.py](src/safety.py):

| Category | RPC ID | Policy |
| :--- | :--- | :--- |
| Read-Only | `lcxiM`, `EzkLib`, `EWgK9e`, `Z5xsfc`, `snAcKc` | Always allowed |
| Allowed Writes | `OXvT9d` (Create album), `E1Cajb` (Add to album) | Only under `execute --execute` |
| Shared Album Writes | `laUYf` | Disabled by default (`allow_shared_album_writes: false`) |
| Destructive / Mutating | `XwAOJf` (Trash), `ycV3Nd` / `LjmOue` (Remove from album), `w7TP3c` (Archive), `StLnCe` / `Pp2Xxe` (Locked Folder), `EtUHOe`, `DaSgWe`, `Ftfh0`, `AQNOFd` | **Permanently blocked (`SafetyViolationError`)** |

* **Date-Ban & Album Eligibility Guards:** Date-driven titles (months, years, numeric dates, seasons, or non-celebration single-day/week labels) are rejected at both planning and execution time. Writes to frozen (`is_thematic_eligible = 0`), narrow past-event, or blocklisted albums are hard-blocked even if referenced by an older `plan.json`.

---

## Troubleshooting

* **`Gemini embedding daily quota (RPD) reached`:** All embeddings computed up to that point are already saved in SQLite. Run `python main.py plan --cluster-algo hdbscan --only-cached-embeddings` to plan cached + noise photos immediately without waiting 24 hours.
* **`execute --execute` added `0` new items:** If the previous `plan` run stopped early on daily embedding quota, a new `plan.json` was not written, so `execute` read the previously completed `plan.json` (`Skipped as already completed`). Re-run `plan` with `--only-cached-embeddings` first, then run `execute --execute`.
* **Google sign-in shows *"This browser or app may not be secure"*:** Run `init-login --cdp` to connect over CDP to a clean desktop Chrome instance without automation flags.
* **Gemini `402 RESOURCE_EXHAUSTED`:** Your API key belongs to a prepaid project with depleted balance. Create a new project without billing attached in Google AI Studio for Free Tier quota.
* **Free-tier RPM/RPD limits:** Vision analysis automatically falls back to `vision.fallback_model` (`gemma-4-31b-it`) on 429 quota exhaustion; embeddings and judge calls honor HTTP 429 `retryDelay`. You can also set `vision.request_delay_sec` (e.g., `2.0`) in [config.yaml](config.yaml).
* **`ModuleNotFoundError: No module named 'typer'`:** Activate `.venv` first (`source .venv/bin/activate`), or on Windows run `.\gphotos.cmd ...`.
* **Windows CMD `'#' is not recognized as an internal or external command`:** Windows CMD does not treat `#` lines as comments. Paste commands without `#` comment lines.

---

## Technical Architecture & Features

### Key Features

1. **No Date-Based Grouping:** Date-driven albums such as `"January 2026"`, `"14 May"`, or `"Summer 2024"` are never created. Photos are grouped strictly by subject, location, event, project, school, travel, hobby, and social context.
2. **Active Thematic vs. Frozen Dated/Single-Event Albums (`is_thematic_eligible`):** Albums with dates, seasons, or single-day/week labels in their titles—as well as narrow-span past event albums detected via `Z5xsfc` timestamps (`exclude_narrow_event_albums: true`, default: ≤ 4-day span, ≥ 30 days old, ≥ 10 items)—are automatically marked **frozen (read-only)**. Universal celebration themes (`"Birthday"`, `"Wedding Day"`, `"Graduation Day"`, etc.) are exempted. Utility/noise and catch-all albums (`"Misc"`, `"My Archive"`) are isolated from memory-album matching.
3. **Local Pre-Filtering (Zero API Cost):** Combines `EzkLib` server-side search indexes (`Screenshots`, `Receipts`), multilingual filename detection across 8 languages, mobile screen-aspect + UI flatness detection (`compute_ui_flatness_ratio`), and inner-80% Laplacian sharpness scoring on uncropped `=w512-h512-no` thumbnails into a 6-class utility taxonomy (`screenshot`, `receipt_doc`, `slide_board`, `blurry`, `product_label`, `meme_graphic`).
4. **Offline Geo-Intelligence, Privacy-Safe People Context & Chronological Contact Sheets:** Propagates location within ±60 min / 2,000 m during `scan`, infers `home_base` / `day_trip` / `domestic_trip` / `international_trip` via offline `GeoNames` + `SciPy cKDTree`, keeps person names strictly local (`PERSON_01` / `PET_01` aliases when `privacy.send_person_names_to_llm: false`), and sorts pending frames chronologically before 3×3 contact-sheet batching.
5. **ABTT + CSLS + FINCH/HDBSCAN/Agglomerative + PhotoTOC Event Segmentation & 4 Album Archetypes:** Applies anisotropy removal (`ABTT`), hub-suppressing scaling (`CSLS`), adaptive log-gap + >2 km jump moment/trip segmentation (`MOM_*`, `TRIP_*`), cross-city `cannot-link` constraints, 4 album archetypes (`travel_destination`, `event_celebration`, `people_pets`, `ongoing_theme`), `Cohesion Guard`, and **45-min / 500-m** micro-session smoothing (`apply_session_smoothing`).
6. **Interactive HTML Preview & Non-Destructive Execution:** Inspect, reassign, rename, and save an updated `plan.json` offline in `data/plan_preview.html` or live via `ui`.

### 4-Phase Pipeline Architecture

Instead of brittle DOM scrolling and button clicks, the pipeline runs `fetch(..., { credentials: 'include' })` inside an active Patchright Chrome page directly against Google Photos' `batchexecute` RPC endpoint.

```text
[0. Sign-In: init-login]
  Patchright (Persistent Chrome Profile / CDP) ──► script[data-id="_gd"] -> SNlM0e & FdrFJe

[1. Indexing, Delta Sync & Audit: scan / sync-albums / audit-albums]
  (Read-Only RPCs: Z5xsfc, snAcKc, lcxiM, EWgK9e, EzkLib)
  ├── Incremental album sync: skips snAcKc when item_count, samples, and modified_ts_ms are unchanged
  ├── Automatically freezes old narrow-span event albums using Z5xsfc start_ts_ms/end_ts_ms
  ├── Excludes noise albums from sampling; fetches 5 evenly spaced samples for active thematic albums
  ├── Resumable library scan (500/page) + EzkLib server hints for Screenshots/Receipts
  └── Caches =w512-h512-no thumbnails, 64-bit dHash burst groups, and ±60m temporal geo propagation

[2. Visual Analysis: analyze]  (Local Pre-Filters + Multi-Model VLM)
  ├── Local pre-filter: EzkLib hints + multilingual filenames + screen-aspect/UI flatness + Laplacian blur
  ├── Profiles active thematic owned albums (is_thematic_eligible=1, non-noise) using R1..R3 sheets
  ├── Analyzes chronological 3x3 (A1..C3) contact sheets (auto-switches to fallback_model on 429)
  ├── Re-verifies confidence < 0.65 or missing cells individually at MEDIA_RESOLUTION_LOW
  └── Propagates representative analyses to burst duplicates at zero API cost

[3. Consolidation & HTML Preview: plan / preview]
  ├── Computes & caches multi-sample album centroids; applies canonical_album_map aliases
  ├── Matches existing albums via ABTT + CSLS; verifies borderline pairs with Gemma 4 Judge (14,400 RPD)
  ├── Clusters remaining items (Agglomerative, HDBSCAN, or FINCH) + Cohesion Guard + Gemma 4 naming
  ├── Enforces Date-Ban guard + Temporal/Geo Micro-Session Smoothing (45 min / 500 m)
  └── Generates data/plan.json + offline interactive data/plan_preview.html

[4. Execution: execute --execute]  (Allowlisted Write RPCs: OXvT9d, E1Cajb)
  ├── Without --execute, prints a dry-run preview without opening the browser or mutating Google Photos
  ├── Hard-blocks writes to frozen (is_thematic_eligible=0) or shared albums
  ├── Creates new albums via OXvT9d (automatically splits at Google's 20,000-item album cap)
  └── Adds items in 250-item batches with apply_with_bisection fault isolation, jitter, and SQLite checkpoints
```

<details>
<summary>Project Structure & SQLite WAL Database Schema</summary>

### Project Structure

```text
Google-Photos-AI-Organizer/
├── main.py                      # Typer + Rich CLI entrypoint
├── gphotos.cmd                  # Windows .venv launcher helper
├── config.yaml                  # Language, model, pre-filter, ABTT/CSLS, HDBSCAN, and cohesion settings
├── pyproject.toml               # Pytest + Ruff configuration
├── LICENSE                      # MIT License
├── .github/workflows/ci.yml     # GitHub Actions offline CI workflow (Ruff + Pytest on Python 3.11 & 3.13)
├── requirements.txt             # Dependencies (patchright, google-genai, scikit-learn, ruff, etc.)
├── .env.example                 # GEMINI_API_KEY template (store your real key in .env)
├── .gitignore                   # Excludes .venv/, data/, .env, and caches
├── src/
│   ├── __init__.py
│   ├── config.py                # Pydantic config.yaml loader & validator
│   ├── db_schema.py             # SQLite WAL schema definitions (SCHEMA_SQL) and idempotent migrations
│   ├── database.py              # SQLite WAL repository, user feedback memory, geo propagation, checkpoints
│   ├── models.py                # Typed RPC, Structured Output (Vision, Judge, Taxonomy), and PlanDocument schemas
│   ├── safety.py                # Strict RPC allowlist, date/single-event ban, and album eligibility guard
│   ├── gphotos_rpc.py           # In-page batchexecute RPC client (including EzkLib search) + bisection
│   ├── contact_sheet.py         # =w512-h512-no URLs, dHash bursts, Laplacian sharpness, UI flatness, grids
│   ├── metadata_utils.py        # Multilingual title/date and filename helpers
│   ├── geo_intelligence.py      # Offline GeoNames + cKDTree home-base / trip resolver
│   ├── event_segmenter.py       # PhotoTOC event/trip segmentation and album archetype helpers
│   ├── embeddings.py            # ABTT (randomized_svd), CSLS, and Gemini/Ollama/local_tfidf providers
│   ├── clustering.py            # Vectorized multi-view graph, FINCH, HDBSCAN (precomputed), cohesion guard & smoothing
│   ├── auth_and_scraper.py      # Phase 1: Persistent Chrome/CDP session, modified_ts_ms delta sync, video skip, scan
│   ├── vision_analyzer.py       # Phase 2: Local pre-filters, album profiling, VLM + fallback + backfill-taxonomy
│   ├── cluster_planner.py       # Phase 3: ABTT+CSLS, Gemma 4 judge, HDBSCAN/Agglomerative/FINCH, cohesion guard
│   ├── job_runner.py            # Allowlist-guarded background CLI job runner for the Web Control Center
│   ├── preview_report.py        # Phase 3b: Offline interactive HTML Preview + loopback /api/save-plan server
│   ├── templates/               # Modular HTML/CSS/JS preview templates (tr/en I18N, Shift+Click multi-select)
│   │   ├── preview.html
│   │   ├── preview.css
│   │   └── preview.js
│   ├── album_auditor.py         # Offline existing-album auditor & config.yaml --apply merger
│   ├── atomic_io.py             # Cross-process .pipeline.lock and fsync-backed atomic file writers
│   ├── logging_utils.py         # Stdlib JSONL logger, PrivacyRedactionFilter, and rotating gzip logs
│   ├── privacy_shield.py        # Outbound PII egress scrubber and diagnostic export redactor
│   ├── offline_eval.py          # Deterministic 4-profile offline golden-set clustering benchmark
│   ├── maintenance.py           # Offline doctor, cleanup, and backfill-metadata helpers
│   └── executor.py              # Phase 4: --execute-locked, safety-guarded, checkpointed RPC executor
├── tests/                       # Offline pytest test suite (291 unit and integration tests across 53 files)
└── data/                        # Local runtime artifacts (gitignored)
    ├── organizer.db
    ├── plan.json
    ├── plan_preview.html
    ├── logs/
    ├── .browser_profile/
    └── .cache/
```

### SQLite WAL Database Schema

`data/organizer.db` runs in `PRAGMA journal_mode=WAL;` (Schema v4, `PRAGMA user_version`) with **14 automatically migrated tables**, 11 indexes, and 3 FTS5 triggers:
`albums`, `album_photos`, `photos`, `vision_analyses`, `plan_actions`, `scan_state`, `people_clusters`, `photo_people`, `user_feedback`, `api_usage_log`, `llm_decision_cache`, `pending_micro_clusters`, `library_health_snapshots`, and `vision_fts` (external-content FTS5 search index with Turkish character folding).

> **Full Architecture & Documentation Hub:** [docs/README.md](docs/README.md) · [AGENTS.md](AGENTS.md) · [STATUS.md](STATUS.md) · [docs/02-architecture/system-architecture.md](docs/02-architecture/system-architecture.md)

</details>

---

## Tests, License & Attribution

### Offline Test Suite & CI

All **291 unit and integration tests** (`pytest`, 53 files) and `ruff check` checks run completely offline without a Google account or live Gemini API key, and are verified automatically via [.github/workflows/ci.yml](.github/workflows/ci.yml) on Ubuntu & Windows (Python 3.11 & 3.13):

```bash
pytest -v
```

### License & Attribution

This project is licensed under the [MIT License](LICENSE).

* **Location Dataset:** The optional offline reverse-geocoding cache uses [GeoNames](https://www.geonames.org/) (`cities15000.zip`), licensed under **CC BY 4.0**.
* **Algorithmic References:** Time/space moment segmentation draws on Platt's *PhotoTOC* adaptive threshold approach; parameter-free hierarchical clustering draws on Sarfraz et al.'s *FINCH* (*First Integer Neighbor Clustering Hierarchy*).
