"""Pydantic-validated configuration loader for Google Photos AI Organizer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field


class BrowserConfig(BaseModel):
    profile_dir: str = "data/.browser_profile"
    channel: str = "chrome"
    headless: bool = False
    cdp_url: str | None = None
    rpc_timeout_ms: int = Field(default=60000, ge=5000, le=300000)
    thumbnail_concurrency: int = Field(default=8, ge=1, le=32)
    thumbnail_size_param: str = "w512-h512-no"


class ScanConfig(BaseModel):
    library_source: Literal["library", "archive", "both"] = "library"
    page_size: int = Field(default=500, ge=10, le=1000)
    skip_in_albums: bool = True
    skip_videos: bool = True
    album_sample_count: int = Field(default=5, ge=1, le=20)
    burst_hamming_threshold: int = Field(default=5, ge=0, le=64)
    burst_max_gap_seconds: int = Field(default=180, ge=0, le=86400)
    enable_server_noise_index: bool = True
    server_noise_max_pages: int = Field(default=6, ge=1, le=50)
    enable_temporal_geo_propagation: bool = True
    geo_propagation_max_gap_minutes: int = Field(default=60, ge=1, le=720)
    geo_propagation_max_distance_meters: float = Field(default=2000.0, ge=50.0, le=50000.0)
    enable_geo_intelligence: bool = True
    auto_download_geonames: bool = True
    home_base_radius_km: float = Field(default=50.0, ge=5.0, le=500.0)
    day_trip_max_km: float = Field(default=120.0, ge=20.0, le=1000.0)
    trip_geo_bracket_max_hours: float = Field(default=12.0, ge=1.0, le=72.0)
    home_base_coords: list[float] | None = None
    enable_people_sync: bool = False
    people_sync_max_clusters: int = Field(default=40, ge=1, le=200)
    people_sync_max_pages: int = Field(default=5, ge=1, le=30)


class AlbumsConfig(BaseModel):
    allow_shared_album_writes: bool = False
    exclude_dated_existing_albums: bool = True
    exclude_catchall_existing_albums: bool = True
    allowlist_existing_albums: list[str] = Field(default_factory=list)
    blocklist_existing_albums: list[str] = Field(default_factory=list)
    exclude_narrow_event_albums: bool = True
    narrow_event_max_span_days: float = Field(default=4.0, ge=0.5, le=30.0)
    narrow_event_min_age_days: float = Field(default=30.0, ge=1.0, le=3650.0)
    narrow_event_min_items: int = Field(default=10, ge=2, le=1000)
    canonical_album_map: dict[str, str] = Field(default_factory=dict)
    album_item_limit: int = Field(default=20000, ge=1, le=20000)
    write_batch_size: int = Field(default=250, ge=1, le=500)


class VisionConfig(BaseModel):
    sensitive_shield: bool = True
    language: Literal["tr", "en"] = "tr"
    provider: Literal["gemini", "ollama", "openai_compat"] = "gemini"
    model: str = "gemini-3.5-flash-lite"
    local_vlm_base_url: str = "http://127.0.0.1:11434"
    local_vlm_model: str = "gemma4:e4b"
    local_vlm_num_ctx: int = Field(default=4096, ge=1024, le=32768)
    fallback_model: str | None = "gemma-4-31b-it"
    fallback_models: list[str] = Field(default_factory=list)
    text_model: str | None = "gemma-4-31b-it"
    embedding_provider: Literal["gemini", "ollama", "local_tfidf"] = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_output_dim: int | None = Field(default=None, ge=128, le=3072)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_embedding_model: str = "bge-m3"
    mode: Literal["contact_sheet", "multi_image"] = "contact_sheet"
    grid_rows: int = Field(default=3, ge=1, le=6)
    grid_cols: int = Field(default=3, ge=1, le=6)
    contact_sheet_resolution: Literal["LOW", "MEDIUM", "HIGH"] = "HIGH"
    single_image_resolution: Literal["LOW", "MEDIUM", "HIGH"] = "LOW"
    low_confidence_threshold: float = Field(default=0.65, ge=0.0, le=1.0)
    skip_in_albums: bool = True
    skip_videos: bool = True
    enable_filename_prefilter: bool = True
    enable_screen_aspect_prefilter: bool = True
    screen_aspect_ui_flatness_threshold: float = Field(default=0.22, ge=0.05, le=0.95)
    enable_blur_prefilter: bool = True
    blur_laplacian_threshold: float = Field(default=28.0, ge=0.0, le=500.0)
    enable_blur_block_guard: bool = True
    blur_block_threshold: float = Field(default=60.0, ge=0.0, le=2000.0)
    enrich_existing_albums: bool = True
    auto_clean_contact_sheets: bool = True
    max_retries: int = Field(default=5, ge=1, le=10)
    request_delay_sec: float = Field(default=0.0, ge=0.0, le=30.0)
    noise_policy: Literal["skip", "separate_albums"] = "separate_albums"
    hybrid_router_threshold: float = Field(default=0.92, ge=0.5, le=1.0)
    enable_llm_decision_cache: bool = True


class ClusteringConfig(BaseModel):
    algorithm: Literal["agglomerative", "hdbscan", "finch"] = "agglomerative"
    hdbscan_min_cluster_size: int = Field(default=5, ge=2, le=200)
    hdbscan_min_samples: int = Field(default=3, ge=1, le=100)
    min_album_size: int = Field(default=35, ge=1)
    enable_multiview_graph: bool = True
    enable_archetype_sizing: bool = True
    min_trip_album_size: int = Field(default=12, ge=1)
    min_event_album_size: int = Field(default=12, ge=1)
    min_people_album_size: int = Field(default=15, ge=1)
    tail_aware_min_album_size: int = Field(default=18, ge=2)
    tail_aware_cohesion_bonus: float = Field(default=0.12, ge=0.0, le=0.5)
    enable_micro_cluster_consolidation: bool = True
    hysteresis_csls_margin: float = Field(default=0.04, ge=0.0, le=0.5)
    enable_pending_micro_buffer: bool = True
    sparse_clustering_threshold: int = Field(default=5000, ge=50)
    multiview_moment_boost: float = Field(default=0.08, ge=0.0, le=0.5)
    multiview_trip_boost: float = Field(default=0.12, ge=0.0, le=0.5)
    multiview_people_boost: float = Field(default=0.10, ge=0.0, le=0.5)
    enable_cannot_link_trips: bool = True
    existing_album_min_similarity: float = Field(default=0.89, ge=0.0, le=1.0)
    merge_min_similarity: float = Field(default=0.86, ge=0.0, le=1.0)
    enable_cohesion_guard: bool = True
    min_cluster_cohesion_abtt: float = Field(default=0.32, ge=0.0, le=1.0)
    min_cluster_cohesion_raw: float = Field(default=0.78, ge=0.0, le=1.0)
    min_member_centroid_sim_abtt: float = Field(default=0.18, ge=-1.0, le=1.0)
    min_member_centroid_sim_raw: float = Field(default=0.72, ge=0.0, le=1.0)
    enable_abtt_csls: bool = True
    abtt_top_components: int = Field(default=1, ge=0, le=8)
    abtt_min_samples: int = Field(default=12, ge=4)
    csls_k_albums: int = Field(default=5, ge=1, le=20)
    csls_k_photos: int = Field(default=10, ge=1, le=50)
    csls_auto_match_threshold: float = Field(default=0.16, ge=-1.0, le=2.0)
    csls_vision_confirm_threshold: float = Field(default=0.06, ge=-1.0, le=2.0)
    csls_borderline_threshold: float = Field(default=0.04, ge=-1.0, le=2.0)
    csls_top2_margin_min: float = Field(default=0.04, ge=0.0, le=1.0)
    enable_rocchio_tip_feedback: bool = True
    abtt_cluster_min_similarity: float = Field(default=0.25, ge=0.0, le=1.0)
    enable_borderline_judge: bool = True
    borderline_judge_batch_size: int = Field(default=25, ge=1, le=100)
    enable_session_smoothing: bool = True
    session_max_gap_minutes: int = Field(default=45, ge=1, le=720)
    session_max_distance_meters: float = Field(default=500.0, ge=10.0, le=50000.0)
    session_min_size: int = Field(default=3, ge=2, le=50)
    session_majority_ratio: float = Field(default=0.70, ge=0.5, le=1.0)


class PathsConfig(BaseModel):
    db_path: str = "data/organizer.db"
    thumbnails_dir: str = "data/.cache/thumbnails"
    album_samples_dir: str = "data/.cache/album_samples"
    contact_sheets_dir: str = "data/.cache/contact_sheets"
    plan_path: str = "data/plan.json"
    plan_preview_path: str = "data/plan_preview.html"
    logs_dir: str = "data/logs"
    thumbnail_cache_max_mb: int = Field(default=2048, ge=0)


class PrivacyConfig(BaseModel):
    send_person_names_to_llm: bool = False
    pet_cluster_names: list[str] = Field(default_factory=list)


class AppConfig(BaseModel):
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    scan: ScanConfig = Field(default_factory=ScanConfig)
    albums: AlbumsConfig = Field(default_factory=AlbumsConfig)
    vision: VisionConfig = Field(default_factory=VisionConfig)
    clustering: ClusteringConfig = Field(default_factory=ClusteringConfig)
    privacy: PrivacyConfig = Field(default_factory=PrivacyConfig)
    paths: PathsConfig = Field(default_factory=PathsConfig)

    def resolve_path(self, relative_or_abs: str, base_dir: Path | None = None) -> Path:
        """Resolve a configured path relative to the project root."""
        p = Path(relative_or_abs)
        if p.is_absolute():
            return p
        root = base_dir if base_dir is not None else Path.cwd()
        return (root / p).resolve()

    def ensure_directories(self, base_dir: Path | None = None) -> None:
        """Create required runtime cache, profile, and log directories."""
        dirs = [
            self.resolve_path(self.browser.profile_dir, base_dir),
            self.resolve_path(self.paths.thumbnails_dir, base_dir),
            self.resolve_path(self.paths.album_samples_dir, base_dir),
            self.resolve_path(self.paths.contact_sheets_dir, base_dir),
            self.resolve_path(self.paths.logs_dir, base_dir),
            self.resolve_path(self.paths.db_path, base_dir).parent,
            self.resolve_path(self.paths.plan_path, base_dir).parent,
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)


_PROFILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")


def apply_profile_isolation(config: AppConfig, profile: str | None) -> AppConfig:
    """
    Re-root all mutable state paths (`db_path`, caches, `plan.json`, logs, Chrome profile)
    under `data/profiles/<profile>/` to guarantee zero cross-account state leakage (WP-4.5).
    """
    if not profile or not profile.strip():
        return config
    clean = profile.strip()
    if not _PROFILE_NAME_RE.match(clean):
        raise ValueError(
            f"Geçersiz profil adı '{clean}'. Yalnızca harf, rakam, '-' ve '_' kullanın (1-32 karakter)."
        )
    root = f"data/profiles/{clean}"
    cloned = config.model_copy(deep=True)
    cloned.browser.profile_dir = f"{root}/.browser_profile"
    cloned.paths.db_path = f"{root}/organizer.db"
    cloned.paths.thumbnails_dir = f"{root}/.cache/thumbnails"
    cloned.paths.album_samples_dir = f"{root}/.cache/album_samples"
    cloned.paths.contact_sheets_dir = f"{root}/.cache/contact_sheets"
    cloned.paths.plan_path = f"{root}/plan.json"
    cloned.paths.plan_preview_path = f"{root}/plan_preview.html"
    cloned.paths.logs_dir = f"{root}/logs"
    return cloned


def load_config(
    path: Path | str = Path("config.yaml"),
    *,
    profile: str | None = None,
) -> AppConfig:
    """Load and validate configuration from a YAML file, falling back to defaults if absent."""
    cfg_path = Path(path)
    if not cfg_path.exists():
        cfg = AppConfig()
    else:
        with cfg_path.open("r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        cfg = AppConfig.model_validate(raw)
    return apply_profile_isolation(cfg, profile)
