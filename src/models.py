"""Typed domain, RPC, Vision LLM, and Action Plan models."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

NoiseType = Literal[
    "none",
    "screenshot",
    "receipt_doc",
    "slide_board",
    "blurry",
    "product_label",
    "meme_graphic",
]
ActionType = Literal[
    "add_to_existing",
    "create_and_add",
    "noise_album",
    "unassigned_review",
    "skip",
]
PhotoStatus = Literal[
    "pending",
    "skipped_in_album",
    "skipped_video",
    "analyzed",
    "planned",
    "organized",
    "skipped",
    "error",
]
PrimaryDomain = Literal[
    "travel",
    "nature",
    "campus_work",
    "social_family",
    "celebration",
    "food_cafe",
    "pet_wildlife",
    "hobby_tech",
    "architecture_art",
    "home_daily",
    "portrait_selfie",
    "utility_noise",
    "other",
]
SocialContext = Literal[
    "none",
    "selfie",
    "solo_portrait",
    "couple",
    "friends_group",
    "family_gathering",
    "ceremony_crowd",
    "pet",
]
AlbumArchetype = Literal[
    "travel_destination",
    "event_celebration",
    "people_pets",
    "ongoing_theme",
    "noise",
    "existing",
]


class WizGlobalData(BaseModel):
    """Live Google Photos page tokens extracted from window.WIZ_global_data."""

    at: str
    f_sid: str
    bl: str
    path: str = "/_/PhotosUi/"
    account: str = ""
    rapt: str | None = None


class RpcAlbum(BaseModel):
    """Album entry parsed from Z5xsfc."""

    album_media_key: str
    title: str
    item_count: int = 0
    is_shared: bool = False
    cover_thumb_url: str | None = None
    owner_actor_id: str | None = None
    auth_key: str | None = None
    creation_ts_ms: int | None = None
    modified_ts_ms: int | None = None
    start_ts_ms: int | None = None
    end_ts_ms: int | None = None

    @property
    def url(self) -> str:
        return f"https://photos.google.com/album/{self.album_media_key}"


class RpcAlbumItem(BaseModel):
    """Album-scoped item parsed from snAcKc."""

    album_item_media_key: str
    dedup_key: str
    thumb_url: str | None = None
    timestamp: int | None = None
    timezone_offset: int | None = None
    creation_timestamp: int | None = None


class RpcLibraryItem(BaseModel):
    """Library timeline item parsed from lcxiM."""

    media_key: str
    dedup_key: str
    thumbnail_url: str
    res_width: int | None = None
    res_height: int | None = None
    timestamp: int | None = None
    creation_timestamp: int | None = None
    timezone_offset: int | None = None
    is_archived: bool = False
    is_favorite: bool = False
    is_owned: bool = True
    video_duration: int | None = None
    description_short: str | None = None
    is_live_photo: bool = False
    location_name: str | None = None
    location_coords: list[float] | None = None

    @property
    def url(self) -> str:
        return f"https://photos.google.com/photo/{self.media_key}"


class RpcBulkMediaInfo(BaseModel):
    """Extended item info parsed from EWgK9e."""

    media_key: str
    file_name: str | None = None
    description_full: str | None = None
    size_bytes: int | None = None
    timestamp: int | None = None
    timezone_offset: int | None = None
    creation_timestamp: int | None = None


class RpcPersonCluster(BaseModel):
    """Google Photos People & Pets face cluster reference."""

    cluster_id: str
    search_query: str
    display_name: str = ""
    is_pet: bool = False
    cover_thumb_url: str | None = None


class GridCellAnalysis(BaseModel):
    """Single cell classification returned by Gemini Vision."""

    cell: str = Field(description="Grid cell label such as A1..C3, or SINGLE")
    visual_summary: str = Field(description="5-12 word factual visual description before classifying")
    primary_domain: PrimaryDomain = Field(
        default="other",
        description="Canonical primary domain category for this specific cell",
    )
    social_context: SocialContext = Field(
        default="none",
        description="Social/people composition observed in this cell",
    )
    activity_label: str = Field(
        default="",
        description="Concrete 2-4 word activity or subject without dates",
    )
    theme: str = Field(description="Broad thematic context without dates or generic catch-all names")
    tags: list[str] = Field(default_factory=list)
    suggested_album: str = Field(description="Natural thematic album title (NO dates/years/months)")
    matched_existing_album: str = Field(
        default="",
        description="Exact title from existing albums catalog if strongly matching, else empty string",
    )
    is_noise: bool = False
    noise_type: NoiseType = "none"
    confidence: float = Field(ge=0.0, le=1.0)


class ContactSheetResponse(BaseModel):
    """Structured batch output for a 3x3 contact sheet."""

    grid_evaluations: list[GridCellAnalysis]


class AlbumRowEnrichment(BaseModel):
    """Enriched thematic profile for an existing album row from its sample thumbnails."""

    row_id: str = Field(description="Row identifier such as R1, R2, R3")
    visual_themes: list[str] = Field(default_factory=list)
    sample_summaries: list[str] = Field(
        default_factory=list,
        description="Brief visual summary for each sample photo shown in this row",
    )
    enriched_summary: str = Field(
        description="Concise Turkish thematic description of what belongs in this album (NO dates/years)"
    )


class AlbumEnrichmentBatchResponse(BaseModel):
    """Structured batch output for up to 3 existing albums."""

    albums: list[AlbumRowEnrichment]


class PlanActionItem(BaseModel):
    """Planned assignment for one media item."""

    media_key: str
    dedup_key: str
    action_type: ActionType
    target_album_title: str | None = None
    target_album_key: str | None = None
    similarity_score: float | None = None
    reason: str | None = None
    archetype: str | None = None
    sub_domain: str | None = None
    ontology_concept_id: str | None = None
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    candidate_albums: list[dict[str, Any]] = Field(default_factory=list)


class UnassignedClusterSummary(BaseModel):
    """Small cluster below merge_min_similarity reported for human review."""

    cluster_id: str
    suggested_title: str
    photo_count: int
    best_candidate_album: str | None = None
    best_similarity: float = 0.0
    archetype: str | None = None
    cover_media_key: str | None = None
    media_keys: list[str] = Field(default_factory=list)


class PlanDocument(BaseModel):
    """Serialized plan.json schema produced by Phase 3 and consumed by Phase 4."""

    plan_run_id: str
    generated_at: str
    total_photos: int
    actions: list[PlanActionItem] = Field(default_factory=list)
    unassigned_review: list[UnassignedClusterSummary] = Field(default_factory=list)


class ClusterNameProposal(BaseModel):
    """LLM-proposed umbrella album title for a semantic cluster."""

    cluster_id: str
    album_title: str = Field(
        description="Natural Turkish thematic umbrella album title (NO dates, years, or months)"
    )
    supporting_tags: list[str] = Field(
        default_factory=list,
        description="Evidence tags, locations, or activities from the cluster brief supporting this title",
    )


class ClusterNamingResponse(BaseModel):
    """Structured response naming all large thematic clusters."""

    proposals: list[ClusterNameProposal]


class BorderlineMatchDecision(BaseModel):
    """LLM verification result for a borderline photo-to-album candidate pair."""

    pair_id: str
    approved: bool
    reason: str = Field(
        default="",
        description="Kısa Türkçe gerekçe (neden uyumlu veya neden elendi)",
    )


class BorderlineJudgeResponse(BaseModel):
    """Structured batch verdict for borderline existing-album matches."""

    decisions: list[BorderlineMatchDecision] = Field(default_factory=list)


class TaxonomyBackfillItem(BaseModel):
    """Structured taxonomy classification backfilled from existing text metadata."""

    media_key: str
    primary_domain: PrimaryDomain = "other"
    social_context: SocialContext = "none"
    activity_label: str = Field(
        default="",
        description="Concise 2-4 word concrete activity or subject without dates",
    )


class TaxonomyBackfillResponse(BaseModel):
    """Batch structured taxonomy backfill response."""

    items: list[TaxonomyBackfillItem] = Field(default_factory=list)
