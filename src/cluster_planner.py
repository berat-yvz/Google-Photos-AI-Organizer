"""Phase 3: Global vector + LLM thematic consolidation and Dry-Run plan generator."""

from __future__ import annotations

import json
import logging
import math
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from google import genai
from google.genai import types
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.cluster import HDBSCAN, AgglomerativeClustering
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential_jitter

from src.config import AppConfig
from src.database import Database
from src.event_segmenter import (
    infer_cluster_archetype,
    segment_photo_moments,
    segment_trip_episodes,
)
from src.geo_intelligence import haversine_km
from src.metadata_utils import compute_people_jaccard
from src.models import (
    BorderlineJudgeResponse,
    ClusterNamingResponse,
    PlanActionItem,
    PlanDocument,
    UnassignedClusterSummary,
)
from src.preview_report import generate_plan_preview_html
from src.safety import (
    GENERIC_SUGGESTED_TITLES_SET,
    is_catchall_album_title,
    strip_date_tokens,
    validate_thematic_album_title,
)
from src.vision_analyzer import (
    DailyQuotaExhaustedError,
    _is_retryable_api_error,
    _is_schema_unsupported_error,
    _row_get,
    extract_json_object,
    extract_raw_retry_delay_seconds,
    extract_retry_delay_seconds,
    is_daily_quota_error,
    resolve_gemini_api_key,
    sanitize_thematic_title,
)

logger = logging.getLogger(__name__)
console = Console()

NOISE_ALBUM_TITLES: dict[str, str] = {
    "screenshot": "Ekran Görüntüleri",
    "receipt_doc": "Belgeler ve Fişler",
    "slide_board": "Tahta ve Slayt Notları",
    "blurry": "Bulanık ve Hatalı Çekimler",
    "product_label": "Ürün ve Alışveriş Referansları",
    "meme_graphic": "İndirilen Görseller ve Afişler",
}
NOISE_ALBUM_TITLES_EN: dict[str, str] = {
    "screenshot": "Screenshots",
    "receipt_doc": "Documents and Receipts",
    "slide_board": "Slides and Whiteboards",
    "blurry": "Blurry and Accidental Shots",
    "product_label": "Product and Shopping References",
    "meme_graphic": "Downloaded Images and Graphics",
}


def get_noise_album_title(noise_type: str | None, language: str = "tr") -> str:
    """Return localized technical/noise album title for the configured output language."""
    key = noise_type or "screenshot"
    if (language or "tr").strip().lower() == "en":
        return NOISE_ALBUM_TITLES_EN.get(key, "Screenshots")
    return NOISE_ALBUM_TITLES.get(key, "Ekran Görüntüleri")


_NAMING_SYSTEM_INSTRUCTION = """Sen bir Google Fotoğraflar Tematik Albüm İsimlendirme Uzmanısın.
Sana küme özetleri (arketip, baskın alanlar, aktiviteler, gezi şehri ve görsel özetler) ve mevcut albüm isimleri verilecek. Her küme için doğal, özgül ve kapsayıcı bir Türkçe çatı albüm başlığı üret.

KESİN KURALLAR:
1. Başlıklarda ASLA tarih, ay adı (Ocak..Aralık, Jan..Dec), yıl (2024, 2026 vb.) veya dönemsel tarih etiketi (Yaz 2024, Geçen Yıl) kullanma.
2. Başlıklar 2-5 kelimelik doğal Türkçe ifadeler olmalı. "Seyahat ve Geziler", "Genel Anılar", "Hobiler ve Projeler", "Tematik Koleksiyon" veya "Karışık" gibi aşırı genel torba başlıklar YASAKTIR.
3. Kümenin arketipi `travel_destination` ise başlık mutlaka baskın şehir/bölge adını içermeli (ör. "Kapadokya Keşifleri", "Viyana ve Saray Meydanları").
4. Verilen `existing_titles` listesiyle birebir aynı başlık üretme; kendi içinde de her kümeye benzersiz bir başlık ver."""

_NAMING_SYSTEM_INSTRUCTION_EN = """You are a Google Photos Thematic Umbrella Album Naming Expert.
You will be given cluster summaries (archetype, dominant domains, activities, trip city, and visual summaries) and existing album titles. Produce a natural, concise, and inclusive English umbrella album title for each cluster.

STRICT RULES:
1. NEVER include dates, month names (January..December, Ocak..Aralik), years (e.g., 2024, 2026), or seasonal/single-event labels (Summer 2024, Last Year, Weekend Trip, Campus Day).
2. Titles must be natural 2-5 word English phrases. Avoid generic catch-all titles such as "Travel and Sightseeing", "General Memories", "Hobbies and Projects", or "Thematic Collection".
3. When the cluster archetype is `travel_destination`, anchor the title to the dominant destination city/region (e.g., "Vienna Historic Streets", "Cappadocia Valley Walks").
4. Do NOT duplicate any title from `existing_titles`, and ensure every cluster receives a unique title."""

_BORDERLINE_JUDGE_SYSTEM_INSTRUCTION = """Sen bir Google Fotoğraflar Tematik Eşleştirme Hakemisin.
Sana sınırda kalmış (belirsiz) `fotoğraf özeti ↔ aday mevcut albüm` çiftleri verilecek.
Her `pair_id` için fotoğrafın görsel özeti, teması, etiketleri ve mekan bilgisinin aday albümün başlığı ve kapsamıyla GERÇEKTEN uyuşup uyuşmadığını sıkı şekilde değerlendir.

KURALLAR:
1. Sadece fotoğrafın ana konusu veya bağlamı aday albümle doğrudan ve güçlü şekilde örtüşüyorsa `approved: true` ver.
2. Genel/torba albüm çekimi, zayıf/dolaylı bağlantı (ör. yalnızca arka planda benzer renk/ortam olması, ilgisiz yemek veya rastgele nesne) varsa KESİNLİKLE `approved: false` ver.
3. Her çift için kısa ve net bir Türkçe gerekçe (`reason`) yaz."""

_BORDERLINE_JUDGE_SYSTEM_INSTRUCTION_EN = """You are a strict Google Photos Thematic Match Judge.
You will be given borderline `photo summary ↔ candidate existing album` pairs.
For each `pair_id`, strictly evaluate whether the photo's visual summary, theme, tags, and location genuinely belong in the candidate album.

RULES:
1. Return `approved: true` ONLY when the photo's primary subject or context strongly and directly aligns with the candidate album.
2. Return `approved: false` for weak/incidental matches (e.g., similar background colors, generic grab-bag albums, or unrelated objects).
3. Write a concise English `reason` for every pair."""


def normalize_vector(vec: np.ndarray) -> np.ndarray:
    """Return L2-normalized float32 vector."""
    arr = np.asarray(vec, dtype=np.float32).reshape(-1)
    norm = float(np.linalg.norm(arr))
    if norm <= 1e-12:
        return arr
    return (arr / norm).astype(np.float32)


def pack_vector(vec: np.ndarray) -> bytes:
    """Serialize float32 vector to raw bytes for SQLite BLOB storage."""
    return np.asarray(vec, dtype=np.float32).tobytes()


def unpack_vector(blob: bytes) -> np.ndarray:
    """Deserialize float32 vector from SQLite BLOB."""
    return np.frombuffer(blob, dtype=np.float32).copy()


def _l2_normalize_rows(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return (matrix / np.maximum(norms, 1e-12)).astype(np.float32)


def apply_abtt(
    photo_matrix: np.ndarray,
    album_matrix: np.ndarray | None = None,
    *,
    n_components: int = 1,
) -> tuple[np.ndarray, np.ndarray | None]:
    """Apply All-but-the-Top (mean-centering + top-PC removal) over stacked vectors."""
    p_mat = np.asarray(photo_matrix, dtype=np.float32)
    a_mat = np.asarray(album_matrix, dtype=np.float32) if album_matrix is not None else None

    if p_mat.ndim != 2 or p_mat.shape[0] == 0:
        return p_mat, a_mat

    has_albums = a_mat is not None and a_mat.ndim == 2 and a_mat.shape[0] > 0
    all_vecs = np.vstack([p_mat, a_mat]) if has_albums else p_mat

    mu = all_vecs.mean(axis=0, keepdims=True)
    p_centered = p_mat - mu
    a_centered = (a_mat - mu) if has_albums and a_mat is not None else a_mat

    if n_components > 0 and min(all_vecs.shape) > 1:
        max_remove = min(int(n_components), min(all_vecs.shape) - 1)
        if max_remove > 0:
            _, _, vt = np.linalg.svd(all_vecs - mu, full_matrices=False)
            u_top = vt[:max_remove]
            p_centered = p_centered - (p_centered @ u_top.T) @ u_top
            if has_albums and a_centered is not None:
                a_centered = a_centered - (a_centered @ u_top.T) @ u_top

    p_out = _l2_normalize_rows(p_centered)
    a_out = _l2_normalize_rows(a_centered) if has_albums and a_centered is not None else a_centered
    return p_out, a_out


def compute_csls(
    sim_matrix: np.ndarray,
    *,
    k_albums: int = 5,
    k_photos: int = 10,
) -> np.ndarray:
    """Compute Cross-Domain Similarity Local Scaling: 2*cos(p, a) - r_A(p) - r_P(a)."""
    sims = np.asarray(sim_matrix, dtype=np.float32)
    if sims.ndim != 2 or sims.shape[0] == 0 or sims.shape[1] == 0:
        return sims
    ka = max(1, min(int(k_albums), sims.shape[1]))
    kp = max(1, min(int(k_photos), sims.shape[0]))
    r_a = np.sort(sims, axis=1)[:, -ka:].mean(axis=1, keepdims=True)
    r_p = np.sort(sims, axis=0)[-kp:, :].mean(axis=0, keepdims=True)
    return (2.0 * sims - r_a - r_p).astype(np.float32)


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in meters between two WGS84 coordinates."""
    radius = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    return 2.0 * radius * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def apply_session_smoothing(
    actions: list[PlanActionItem],
    photo_rows_by_key: dict[str, Any],
    *,
    max_gap_minutes: int = 45,
    max_distance_meters: float = 500.0,
    min_session_size: int = 3,
    majority_ratio: float = 0.70,
    rejected_album_by_media: dict[str, set[str]] | None = None,
) -> tuple[list[PlanActionItem], set[str]]:
    """
    Smooth `unassigned_review` strays into their shooting session's dominant thematic album
    when photos captured within the same temporal/spatial window overwhelmingly agree.
    """
    rejected_map = rejected_album_by_media or {}
    eligible_types = {"add_to_existing", "create_and_add", "unassigned_review"}
    timeline: list[tuple[int, str, float | None, float | None, int]] = []

    for idx, act in enumerate(actions):
        if act.action_type not in eligible_types:
            continue
        row = photo_rows_by_key.get(act.media_key)
        if row is None or row["taken_at_ms"] is None:
            continue
        ts = int(row["taken_at_ms"])
        lat = float(row["geo_lat"]) if row["geo_lat"] is not None else None
        lon = float(row["geo_lon"]) if row["geo_lon"] is not None else None
        timeline.append((ts, act.media_key, lat, lon, idx))

    if len(timeline) < min_session_size:
        return actions, set()

    timeline.sort(key=lambda item: (item[0], item[1]))
    max_gap_ms = max(1, int(max_gap_minutes)) * 60_000

    sessions: list[list[tuple[int, str, float | None, float | None, int]]] = [[timeline[0]]]
    for entry in timeline[1:]:
        prev = sessions[-1][-1]
        time_gap = entry[0] - prev[0]
        split = time_gap > max_gap_ms
        if (
            not split
            and prev[2] is not None
            and prev[3] is not None
            and entry[2] is not None
            and entry[3] is not None
        ):
            if haversine_meters(prev[2], prev[3], entry[2], entry[3]) > max_distance_meters:
                split = True
        if split:
            sessions.append([entry])
        else:
            sessions[-1].append(entry)

    updated = list(actions)
    smoothed_keys: set[str] = set()

    for session in sessions:
        if len(session) < min_session_size:
            continue

        target_counts: Counter[tuple[str, str | None, str]] = Counter()
        for _, _, _, _, act_idx in session:
            act = updated[act_idx]
            if act.action_type in {"add_to_existing", "create_and_add"} and act.target_album_title:
                target_counts[(act.action_type, act.target_album_key, act.target_album_title)] += 1

        if not target_counts:
            continue

        (dom_type, dom_key, dom_title), dom_count = target_counts.most_common(1)[0]
        if dom_count < 2 or (dom_count / len(session)) < majority_ratio:
            continue

        span_min = max(1, round((session[-1][0] - session[0][0]) / 60_000))
        for _, mkey, _, _, act_idx in session:
            act = updated[act_idx]
            if act.action_type != "unassigned_review":
                continue
            if dom_key is not None and dom_key in rejected_map.get(mkey, ()):
                continue
            updated[act_idx] = act.model_copy(
                update={
                    "action_type": dom_type,
                    "target_album_key": dom_key,
                    "target_album_title": dom_title,
                    "reason": (
                        f"Mikro-oturum tutarlılığı ({dom_count}/{len(session)} kare, "
                        f"{span_min} dk pencere)"
                    ),
                }
            )
            smoothed_keys.add(mkey)

    return updated, smoothed_keys


def _build_photo_semantic_text(row: Any, *, people_labels: list[str] | None = None) -> str:
    tags: list[str] = []
    try:
        tags = json.loads(_row_get(row, "tags_json") or "[]")
    except Exception:
        tags = []

    theme = strip_date_tokens(str(_row_get(row, "theme") or ""))
    suggested = strip_date_tokens(str(_row_get(row, "suggested_album") or ""))
    summary = strip_date_tokens(str(_row_get(row, "visual_summary") or ""))
    location = strip_date_tokens(str(_row_get(row, "location_name") or ""))
    activity = strip_date_tokens(str(_row_get(row, "activity_label") or ""))
    primary_domain = str(_row_get(row, "primary_domain") or "").strip()
    social_context = str(_row_get(row, "social_context") or "").strip()
    mobility_state = str(_row_get(row, "mobility_state") or "").strip()
    geo_city = strip_date_tokens(str(_row_get(row, "geo_city") or ""))
    geo_country = strip_date_tokens(str(_row_get(row, "geo_country_name") or ""))
    clean_tags = [strip_date_tokens(str(t)) for t in tags if strip_date_tokens(str(t))]

    loc_part = ""
    if mobility_state in {"domestic_trip", "international_trip"} and geo_city:
        loc_part = f"Gezi: {geo_city} {geo_country}".strip()
        if location and location.casefold() != geo_city.casefold():
            loc_part += f" ({location})"
    elif location and not (
        mobility_state == "home_base" and geo_city and location.casefold() == geo_city.casefold()
    ):
        loc_part = f"Mekan: {location}"

    include_suggested = bool(
        suggested
        and suggested.casefold() not in GENERIC_SUGGESTED_TITLES_SET
        and not is_catchall_album_title(suggested)
    )

    parts = [
        f"Özet: {summary}" if summary else "",
        f"Aktivite: {activity}" if activity else "",
        f"Alan: {primary_domain}" if primary_domain and primary_domain != "other" else "",
        f"Sosyal: {social_context}" if social_context and social_context != "none" else "",
        f"Etiketler: {', '.join(clean_tags)}" if clean_tags else "",
        loc_part,
        f"Kişiler: {', '.join(people_labels)}" if people_labels else "",
        f"Tema: {theme}" if theme else "",
        f"Öneri: {suggested}" if include_suggested else "",
    ]
    text = " | ".join(p for p in parts if p)
    return text or "Genel Fotoğraf"


def _parse_album_enrichment_texts(title: str, raw_enriched: str | None) -> list[str]:
    clean_title = strip_date_tokens(title) or title.strip()
    if not raw_enriched:
        return [f"Albüm: {clean_title}"]

    try:
        data = json.loads(raw_enriched)
    except Exception:
        cleaned = strip_date_tokens(str(raw_enriched))
        return [f"Albüm: {clean_title} | {cleaned}".strip(" |")]

    summary = strip_date_tokens(str(data.get("summary") or ""))
    themes = [strip_date_tokens(str(t)) for t in (data.get("themes") or []) if strip_date_tokens(str(t))]
    sample_summaries = [
        strip_date_tokens(str(s))
        for s in (data.get("sample_summaries") or [])
        if strip_date_tokens(str(s))
    ]

    header_parts = [f"Albüm: {clean_title}"]
    if summary and summary.lower() != clean_title.lower():
        header_parts.append(summary)
    if themes:
        header_parts.append(f"Temalar: {', '.join(themes)}")

    texts = [" | ".join(header_parts)]
    texts.extend(sample_summaries)
    return texts


class GeminiPlannerService:
    """Gemini Embedding & Umbrella Cluster Naming client."""

    def __init__(
        self,
        config: AppConfig,
        *,
        api_key: str | None = None,
        genai_client: Any | None = None,
    ) -> None:
        self.config = config
        if genai_client is not None:
            self.client = genai_client
        else:
            resolved_key = api_key or resolve_gemini_api_key()
            self.client = genai.Client(api_key=resolved_key)

    def embed_texts(self, texts: list[str], *, batch_size: int = 40) -> list[np.ndarray]:
        """Compute L2-normalized embeddings using gemini-embedding-001, honoring 429 retryDelay."""
        if not texts:
            return []

        max_attempts = max(self.config.vision.max_retries, 6)

        embed_kwargs: dict[str, Any] = {}
        if not self.config.vision.embedding_model.startswith("gemini-embedding-2"):
            embed_kwargs["task_type"] = "CLUSTERING"
        if self.config.vision.embedding_output_dim is not None:
            embed_kwargs["output_dimensionality"] = self.config.vision.embedding_output_dim
        embed_cfg = types.EmbedContentConfig(**embed_kwargs)

        def _embed_chunk(chunk: list[str]) -> list[np.ndarray]:
            last_exc: Exception | None = None
            for attempt in range(max_attempts):
                try:
                    resp = self.client.models.embed_content(
                        model=self.config.vision.embedding_model,
                        contents=chunk,
                        config=embed_cfg,
                    )
                    if self.config.vision.request_delay_sec > 0:
                        time.sleep(self.config.vision.request_delay_sec)
                    return [normalize_vector(np.array(emb.values, dtype=np.float32)) for emb in resp.embeddings]
                except Exception as exc:
                    if is_daily_quota_error(exc):
                        raw_delay = extract_raw_retry_delay_seconds(exc)
                        wait_hint = ""
                        if raw_delay is not None:
                            total_mins = max(1, int(round(raw_delay / 60.0)))
                            hours, mins = divmod(total_mins, 60)
                            wait_hint = (
                                f" (yenilenme yaklaşık {hours} sa {mins} dk)"
                                if hours > 0
                                else f" (yenilenme yaklaşık {mins} dk)"
                            )
                        raise DailyQuotaExhaustedError(
                            f"Gemini embedding günlük API kotası (RPD) doldu{wait_hint}."
                        ) from exc
                    if not _is_retryable_api_error(exc):
                        raise
                    last_exc = exc
                    if attempt + 1 >= max_attempts:
                        raise
                    parsed_delay = extract_retry_delay_seconds(exc)
                    if parsed_delay is not None:
                        console.print(
                            f"[yellow]Embedding Free Tier RPM kotası doldu — {parsed_delay:.0f} sn bekleniyor...[/yellow]"
                        )
                        time.sleep(parsed_delay)
                    else:
                        time.sleep(min(45.0, 2.0 * (2**attempt)))
            assert last_exc is not None
            raise last_exc

        vectors: list[np.ndarray] = []
        for idx in range(0, len(texts), batch_size):
            chunk = texts[idx : idx + batch_size]
            vectors.extend(_embed_chunk(chunk))
        return vectors

    def _generate_structured_text(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_schema: type[Any],
        quota_label: str = "LLM",
    ) -> Any:
        primary_text = (self.config.vision.text_model or "").strip() or self.config.vision.model
        fallback_model = self.config.vision.model
        candidates = [primary_text]
        if fallback_model and fallback_model != primary_text:
            candidates.append(fallback_model)

        max_attempts = max(self.config.vision.max_retries, 6)
        last_exc: Exception | None = None

        for model_name in candidates:
            use_schema = True
            for attempt in range(max_attempts):
                try:
                    if use_schema:
                        cfg = types.GenerateContentConfig(
                            temperature=0.0,
                            system_instruction=system_instruction,
                            response_mime_type="application/json",
                            response_schema=response_schema,
                        )
                        req_prompt = prompt
                    else:
                        schema_hint = json.dumps(response_schema.model_json_schema(), ensure_ascii=False)
                        req_prompt = (
                            f"{prompt}\n\n"
                            "Yanıtını SADECE aşağıdaki JSON şemasına tam uyan geçerli bir JSON nesnesi "
                            f"olarak ver (açıklama veya ek metin yazma):\n{schema_hint}"
                        )
                        cfg = types.GenerateContentConfig(
                            temperature=0.0,
                            system_instruction=system_instruction,
                        )

                    resp = self.client.models.generate_content(
                        model=model_name,
                        contents=[req_prompt],
                        config=cfg,
                    )
                    if self.config.vision.request_delay_sec > 0:
                        time.sleep(self.config.vision.request_delay_sec)
                    if getattr(resp, "parsed", None) is not None:
                        return resp.parsed
                    raw_text = extract_json_object(getattr(resp, "text", None) or "")
                    return response_schema.model_validate_json(raw_text)
                except Exception as exc:
                    if use_schema and _is_schema_unsupported_error(exc):
                        use_schema = False
                        continue
                    if not _is_retryable_api_error(exc):
                        if model_name != candidates[-1]:
                            last_exc = exc
                            break
                        raise
                    last_exc = exc
                    if attempt + 1 >= max_attempts:
                        break
                    parsed_delay = extract_retry_delay_seconds(exc)
                    if parsed_delay is not None:
                        console.print(
                            f"[yellow]{quota_label} Free Tier kotası doldu — {parsed_delay:.0f} sn bekleniyor...[/yellow]"
                        )
                        time.sleep(parsed_delay)
                    else:
                        time.sleep(min(45.0, 2.0 * (2**attempt)))

            if model_name != candidates[-1]:
                logger.warning(
                    "Text model '%s' failed (%s); falling back to '%s'.",
                    model_name,
                    last_exc,
                    candidates[-1],
                )

        assert last_exc is not None
        raise last_exc

    def name_umbrella_clusters(
        self,
        cluster_briefs: list[dict[str, Any]],
        existing_titles: list[str],
    ) -> dict[str, str]:
        """Use a single text-only LLM call to standardize umbrella album titles."""
        if not cluster_briefs:
            return {}

        is_en = (self.config.vision.language or "tr").strip().lower() == "en"
        sys_inst = _NAMING_SYSTEM_INSTRUCTION_EN if is_en else _NAMING_SYSTEM_INSTRUCTION
        prompt = (
            f"Existing Album Titles (do not duplicate): {json.dumps(existing_titles, ensure_ascii=False)}\n\n"
            "Clusters to Name:\n"
            f"{json.dumps(cluster_briefs, ensure_ascii=False, indent=2)}\n\n"
            "Return thematic English umbrella album titles mapped to each `cluster_id`."
            if is_en
            else f"Mevcut Albüm Başlıkları (Bunlarla çakışma): {json.dumps(existing_titles, ensure_ascii=False)}\n\n"
            "Adlandırılacak Kümeler:\n"
            f"{json.dumps(cluster_briefs, ensure_ascii=False, indent=2)}\n\n"
            "Her küme için `cluster_id` ile eşleşen tematik Türkçe çatı albüm başlıklarını döndür."
        )
        parsed: ClusterNamingResponse = self._generate_structured_text(
            prompt=prompt,
            system_instruction=sys_inst,
            response_schema=ClusterNamingResponse,
            quota_label="Albüm İsimlendirme",
        )
        return {p.cluster_id: p.album_title for p in parsed.proposals}

    def judge_borderline_matches(
        self,
        pairs: list[dict[str, Any]],
        *,
        batch_size: int = 25,
    ) -> dict[str, tuple[bool, str]]:
        """Batch-verify borderline photo-to-album assignments via structured LLM judge."""
        if not pairs:
            return {}

        effective_batch = max(1, int(batch_size))
        verdicts: dict[str, tuple[bool, str]] = {}

        is_en = (self.config.vision.language or "tr").strip().lower() == "en"
        sys_inst = _BORDERLINE_JUDGE_SYSTEM_INSTRUCTION_EN if is_en else _BORDERLINE_JUDGE_SYSTEM_INSTRUCTION

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            console=console,
        ) as progress:
            task_id = progress.add_task(
                "Sınırda eşleşmeler LLM ile doğrulanıyor...",
                total=len(pairs),
            )
            for idx in range(0, len(pairs), effective_batch):
                chunk = pairs[idx : idx + effective_batch]
                prompt = (
                    f"Evaluate each borderline photo ↔ candidate album pair and return a verdict per `pair_id`:\n"
                    f"{json.dumps(chunk, ensure_ascii=False, indent=2)}"
                    if is_en
                    else f"Aşağıdaki sınırda kalmış fotoğraf ↔ aday albüm eşleşmelerini denetle ve her `pair_id` için karar ver:\n"
                    f"{json.dumps(chunk, ensure_ascii=False, indent=2)}"
                )
                resp: BorderlineJudgeResponse = self._generate_structured_text(
                    prompt=prompt,
                    system_instruction=sys_inst,
                    response_schema=BorderlineJudgeResponse,
                    quota_label="Hakem LLM",
                )
                for d in resp.decisions:
                    verdicts[d.pair_id] = (bool(d.approved), d.reason.strip())
                progress.advance(task_id, advance=len(chunk))

        return verdicts


def _ensure_unique_thematic_title(
    base_title: str,
    used_titles_lower: set[str],
    *,
    qualifier: str | None = None,
) -> str:
    candidate = base_title.strip()
    if candidate.lower() not in used_titles_lower:
        used_titles_lower.add(candidate.lower())
        return candidate

    if qualifier:
        clean_q = strip_date_tokens(qualifier).strip()
        if clean_q and clean_q.lower() not in candidate.lower():
            qualified = f"{candidate} — {clean_q}"
            if qualified.lower() not in used_titles_lower:
                ok, _ = validate_thematic_album_title(qualified)
                if ok:
                    used_titles_lower.add(qualified.lower())
                    return qualified

    suffix = 2
    while True:
        numbered = f"{candidate} ({suffix})"
        if numbered.lower() not in used_titles_lower:
            ok, _ = validate_thematic_album_title(numbered)
            if ok:
                used_titles_lower.add(numbered.lower())
                return numbered
        suffix += 1


def _build_cluster_brief(
    cluster_id: str,
    member_rows: list[Any],
    *,
    archetype: str | None = None,
    arch_meta: dict[str, Any] | None = None,
    people_map: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    themes = Counter(
        strip_date_tokens(str(_row_get(r, "theme") or ""))
        for r in member_rows
        if _row_get(r, "theme")
    )
    suggested = Counter(
        strip_date_tokens(str(_row_get(r, "suggested_album") or ""))
        for r in member_rows
        if _row_get(r, "suggested_album")
    )
    locations = Counter(
        strip_date_tokens(str(_row_get(r, "location_name") or ""))
        for r in member_rows
        if _row_get(r, "location_name")
    )
    domains = Counter(
        str(_row_get(r, "primary_domain") or "")
        for r in member_rows
        if _row_get(r, "primary_domain") and str(_row_get(r, "primary_domain")) != "other"
    )
    activities = Counter(
        strip_date_tokens(str(_row_get(r, "activity_label") or ""))
        for r in member_rows
        if _row_get(r, "activity_label")
    )
    tags: Counter[str] = Counter()
    people_counts: Counter[str] = Counter()
    p_map = people_map or {}
    for r in member_rows:
        try:
            for t in json.loads(_row_get(r, "tags_json") or "[]"):
                ct = strip_date_tokens(str(t))
                if ct:
                    tags[ct] += 1
        except Exception:
            pass
        dkey = str(_row_get(r, "dedup_key") or "")
        for p in p_map.get(dkey, ()):
            lbl = str(p.get("label") or "").strip()
            if lbl:
                people_counts[lbl] += 1

    brief: dict[str, Any] = {
        "cluster_id": cluster_id,
        "photo_count": len(member_rows),
        "top_themes": [k for k, _ in themes.most_common(4)],
        "top_suggested_albums": [k for k, _ in suggested.most_common(4)],
        "top_tags": [k for k, _ in tags.most_common(8)],
        "top_locations": [k for k, _ in locations.most_common(4)],
        "sample_summaries": [str(_row_get(r, "visual_summary") or "") for r in member_rows[:4]],
    }
    if archetype:
        brief["archetype"] = archetype
    if domains:
        brief["dominant_domains"] = [k for k, _ in domains.most_common(3)]
    if activities:
        brief["dominant_activities"] = [k for k, _ in activities.most_common(4)]
    if arch_meta and arch_meta.get("dominant_trip_city"):
        brief["dominant_trip_city"] = arch_meta["dominant_trip_city"]
    if people_counts:
        brief["people_aliases"] = [k for k, _ in people_counts.most_common(4)]
    return brief


def finch_cluster(
    vectors: np.ndarray,
    *,
    sim_matrix: np.ndarray | None = None,
    min_cohesion: float = 0.25,
    max_levels: int = 8,
) -> np.ndarray:
    """
    Parameter-free FINCH (First Integer Neighbor Clustering Hierarchy) over unit vectors
    or a precomputed similarity matrix, respecting cannot-link entries (sim <= -0.99)
    and stopping before merging clusters below `min_cohesion`.
    """
    n = len(vectors)
    if n <= 1:
        return np.zeros(n, dtype=int)

    base_sim = (
        np.asarray(sim_matrix, dtype=np.float32)
        if sim_matrix is not None
        else np.clip(vectors @ vectors.T, -1.0, 1.0).astype(np.float32)
    )
    cannot_link = base_sim <= -0.99
    labels = np.arange(n, dtype=int)

    for _ in range(max_levels):
        unique_ids = np.unique(labels)
        k = len(unique_ids)
        if k <= 1:
            break

        # Build cluster-level similarity matrix
        if k == n:
            c_sim = base_sim.copy()
        else:
            centroids = np.stack(
                [normalize_vector(np.mean(vectors[labels == cid], axis=0)) for cid in unique_ids]
            )
            c_sim = np.clip(centroids @ centroids.T, -1.0, 1.0).astype(np.float32)
            # Propagate cannot-link constraints across clusters
            if np.any(cannot_link):
                for a_idx, cid_a in enumerate(unique_ids):
                    mask_a = labels == cid_a
                    for b_idx in range(a_idx + 1, k):
                        mask_b = labels == unique_ids[b_idx]
                        if np.any(cannot_link[np.ix_(mask_a, mask_b)]):
                            c_sim[a_idx, b_idx] = -1.0
                            c_sim[b_idx, a_idx] = -1.0

        np.fill_diagonal(c_sim, -np.inf)
        nn = np.argmax(c_sim, axis=1)
        nn_sims = c_sim[np.arange(k), nn]

        rows_idx: list[int] = []
        cols_idx: list[int] = []
        for i in range(k):
            j = int(nn[i])
            if float(nn_sims[i]) >= min_cohesion:
                rows_idx.extend((i, j))
                cols_idx.extend((j, i))

        # Shared 1st-neighbor links
        by_nn: dict[int, list[int]] = {}
        for i in range(k):
            if float(nn_sims[i]) >= min_cohesion:
                by_nn.setdefault(int(nn[i]), []).append(i)
        for group in by_nn.values():
            if len(group) < 2:
                continue
            anchor = group[0]
            for other in group[1:]:
                if float(c_sim[anchor, other]) >= min_cohesion:
                    rows_idx.extend((anchor, other))
                    cols_idx.extend((other, anchor))

        if not rows_idx:
            break

        adj = csr_matrix(
            (np.ones(len(rows_idx), dtype=np.int8), (rows_idx, cols_idx)),
            shape=(k, k),
        )
        n_comp, comp_labels = connected_components(adj, directed=False)
        if n_comp >= k:
            break

        # Map old cluster ids -> new merged cluster ids
        remap = {int(cid): int(comp_labels[idx]) for idx, cid in enumerate(unique_ids)}
        labels = np.array([remap[int(lbl)] for lbl in labels], dtype=int)

    return labels


def build_multiview_similarity_matrix(
    vectors: np.ndarray,
    rows: list[Any],
    *,
    moment_id_by_media: dict[str, str],
    trip_id_by_media: dict[str, str],
    people_sets_by_media: dict[str, set[str]],
    moment_boost: float = 0.08,
    trip_boost: float = 0.12,
    people_boost: float = 0.10,
    enable_cannot_link_trips: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build a constrained multi-view similarity matrix combining ABTT/cosine semantic
    similarity with PhotoTOC moments, trip episodes, people co-occurrence Jaccard,
    and hard cannot-link separation across distinct away-from-home cities.
    """
    n = len(rows)
    sim = np.clip(vectors @ vectors.T, -1.0, 1.0).astype(np.float32)
    cannot_link = np.zeros((n, n), dtype=bool)
    if n <= 1:
        np.fill_diagonal(sim, 1.0)
        return sim, cannot_link

    mkeys = [str(_row_get(r, "media_key") or "") for r in rows]
    moments = [moment_id_by_media.get(mk, "") for mk in mkeys]
    trips = [trip_id_by_media.get(mk, "") for mk in mkeys]
    p_sets = [people_sets_by_media.get(mk, set()) for mk in mkeys]
    mstates = [str(_row_get(r, "mobility_state") or "") for r in rows]
    cities = [str(_row_get(r, "geo_city") or "").strip().casefold() for r in rows]
    countries = [str(_row_get(r, "geo_country_code") or "").strip().casefold() for r in rows]
    lats = [_row_get(r, "geo_lat") for r in rows]
    lons = [_row_get(r, "geo_lon") for r in rows]

    for i in range(n):
        for j in range(i + 1, n):
            is_trip_i = mstates[i] in {"domestic_trip", "international_trip"}
            is_trip_j = mstates[j] in {"domestic_trip", "international_trip"}
            if (
                enable_cannot_link_trips
                and is_trip_i
                and is_trip_j
                and cities[i]
                and cities[j]
                and cities[i] != cities[j]
            ):
                diff_country = bool(countries[i] and countries[j] and countries[i] != countries[j])
                far_apart = False
                if (
                    not diff_country
                    and lats[i] is not None
                    and lons[i] is not None
                    and lats[j] is not None
                    and lons[j] is not None
                ):
                    far_apart = (
                        haversine_km(float(lats[i]), float(lons[i]), float(lats[j]), float(lons[j]))
                        > 150.0
                    )
                if diff_country or far_apart:
                    cannot_link[i, j] = True
                    cannot_link[j, i] = True
                    sim[i, j] = -1.0
                    sim[j, i] = -1.0
                    continue

            boost = 0.0
            if moments[i] and moments[i] == moments[j]:
                boost += moment_boost
            if trips[i] and trips[i] == trips[j]:
                boost += trip_boost
            if p_sets[i] and p_sets[j]:
                boost += people_boost * compute_people_jaccard(p_sets[i], p_sets[j])

            if boost > 0.0:
                val = min(1.0, float(sim[i, j]) + boost)
                sim[i, j] = val
                sim[j, i] = val

    np.fill_diagonal(sim, 1.0)
    return sim, cannot_link


def _split_clusters_on_cannot_link(
    labels: np.ndarray,
    rows: list[Any],
    cannot_link: np.ndarray | None,
) -> np.ndarray:
    """Ensure no cluster mixes items separated by a hard cannot-link constraint."""
    if cannot_link is None or not np.any(cannot_link):
        return labels
    out = np.asarray(labels, dtype=int).copy()
    next_lbl = int(np.max(out)) + 1 if len(out) else 0
    for lbl in np.unique(out):
        idxs = np.where(out == lbl)[0]
        if len(idxs) <= 1:
            continue
        sub_cl = cannot_link[np.ix_(idxs, idxs)]
        if not np.any(sub_cl):
            continue
        by_city: dict[str, list[int]] = {}
        for idx in idxs:
            city = str(_row_get(rows[int(idx)], "geo_city") or "").strip().casefold() or "_unknown"
            by_city.setdefault(city, []).append(int(idx))
        if len(by_city) > 1:
            for c_pos, group_idxs in enumerate(by_city.values()):
                if c_pos == 0:
                    continue
                for g_idx in group_idxs:
                    out[g_idx] = next_lbl
                next_lbl += 1
    return out


def _has_trip_cannot_link_conflict(
    rows_a: list[Any],
    rows_b: list[Any],
    *,
    enabled: bool = True,
) -> bool:
    """Return True if two groups contain away-from-home trip photos from distant cities."""
    if not enabled or not rows_a or not rows_b:
        return False

    trip_states = {"domestic_trip", "international_trip"}

    def _extract_trip_pts(rows: list[Any]) -> list[tuple[str, str, float | None, float | None]]:
        pts: list[tuple[str, str, float | None, float | None]] = []
        for r in rows:
            mstate = str(_row_get(r, "mobility_state") or "")
            city = str(_row_get(r, "geo_city") or "").strip().casefold()
            if mstate not in trip_states or not city:
                continue
            cc = str(_row_get(r, "geo_country_code") or "").strip().casefold()
            lat = _row_get(r, "geo_lat")
            lon = _row_get(r, "geo_lon")
            pts.append(
                (
                    city,
                    cc,
                    float(lat) if lat is not None else None,
                    float(lon) if lon is not None else None,
                )
            )
        return pts

    pts_a = _extract_trip_pts(rows_a)
    if not pts_a:
        return False
    pts_b = _extract_trip_pts(rows_b)
    if not pts_b:
        return False

    for c_a, cc_a, lat_a, lon_a in pts_a:
        for c_b, cc_b, lat_b, lon_b in pts_b:
            if c_a == c_b:
                continue
            if cc_a and cc_b and cc_a != cc_b:
                return True
            if (
                lat_a is not None
                and lon_a is not None
                and lat_b is not None
                and lon_b is not None
                and haversine_km(lat_a, lon_a, lat_b, lon_b) > 150.0
            ):
                return True
    return False


def _cluster_unmatched_vectors(
    unmatched_mat: np.ndarray,
    *,
    algorithm: str = "agglomerative",
    distance_threshold: float = 0.14,
    hdbscan_min_cluster_size: int = 5,
    hdbscan_min_samples: int = 3,
    sim_matrix: np.ndarray | None = None,
    rows: list[Any] | None = None,
    cannot_link: np.ndarray | None = None,
) -> np.ndarray:
    """Cluster unmatched photo embeddings using AgglomerativeClustering, HDBSCAN, or FINCH."""
    n_samples = len(unmatched_mat)
    if n_samples <= 1:
        return np.zeros(n_samples, dtype=int)

    algo = (algorithm or "agglomerative").strip().lower()
    if algo == "finch":
        min_coh = max(0.15, 1.0 - float(distance_threshold))
        labels = finch_cluster(unmatched_mat, sim_matrix=sim_matrix, min_cohesion=min_coh)
        return _split_clusters_on_cannot_link(labels, rows or [], cannot_link)

    if algo == "hdbscan" and n_samples >= max(hdbscan_min_cluster_size, 4):
        eff_min_samples = max(1, min(hdbscan_min_samples, hdbscan_min_cluster_size))
        clusterer = HDBSCAN(
            min_cluster_size=hdbscan_min_cluster_size,
            min_samples=eff_min_samples,
            metric="euclidean",
            allow_single_cluster=True,
            copy=True,
        )
        raw_labels = clusterer.fit_predict(unmatched_mat)
        # Convert HDBSCAN noise (-1) into isolated singleton labels so noise is never merged together
        next_label = int(np.max(raw_labels)) + 1 if np.any(raw_labels >= 0) else 0
        out = raw_labels.copy()
        for idx, lbl in enumerate(raw_labels):
            if int(lbl) < 0:
                out[idx] = next_label
                next_label += 1
        return _split_clusters_on_cannot_link(out, rows or [], cannot_link)

    if sim_matrix is not None:
        dist = np.clip(1.0 - np.asarray(sim_matrix, dtype=np.float64), 0.0, 2.0)
        np.fill_diagonal(dist, 0.0)
        clustering = AgglomerativeClustering(
            n_clusters=None,
            metric="precomputed",
            linkage="average",
            distance_threshold=max(0.01, float(distance_threshold)),
        )
        labels = clustering.fit_predict(dist)
        return _split_clusters_on_cannot_link(labels, rows or [], cannot_link)

    clustering = AgglomerativeClustering(
        n_clusters=None,
        metric="cosine",
        linkage="average",
        distance_threshold=max(0.01, float(distance_threshold)),
    )
    return clustering.fit_predict(unmatched_mat)


def apply_cohesion_guard(
    members: list[Any],
    vectors_by_key: dict[str, np.ndarray],
    *,
    min_album_size: int,
    min_cohesion: float,
    min_member_sim: float,
) -> tuple[list[Any], list[Any], float]:
    """
    Prune low-similarity outlier members from a candidate umbrella cluster and verify
    that the remaining cluster satisfies `min_cohesion` and `min_album_size`.

    Returns:
        (kept_members, rejected_members, cohesion_score)
        If the cluster fails cohesion or size after pruning, kept_members is [].
    """
    if not members:
        return [], [], 0.0

    mat = np.stack([vectors_by_key[r["media_key"]] for r in members])
    centroid = normalize_vector(np.mean(mat, axis=0))
    sims = mat @ centroid

    kept: list[Any] = []
    outliers: list[Any] = []
    for row, sim in zip(members, sims, strict=True):
        if float(sim) >= min_member_sim:
            kept.append(row)
        else:
            outliers.append(row)

    if len(kept) < min_album_size:
        return [], list(members), float(np.mean(sims))

    kept_mat = np.stack([vectors_by_key[r["media_key"]] for r in kept])
    kept_centroid = normalize_vector(np.mean(kept_mat, axis=0))
    kept_sims = kept_mat @ kept_centroid
    cohesion = float(np.mean(kept_sims))

    if cohesion < min_cohesion:
        return [], list(members), cohesion

    return kept, outliers, cohesion


def run_plan(
    config: AppConfig,
    *,
    min_album_size: int | None = None,
    merge_min_similarity: float | None = None,
    skip_in_albums: bool | None = None,
    enable_abtt_csls: bool | None = None,
    enable_borderline_judge: bool | None = None,
    enable_session_smoothing: bool | None = None,
    cluster_algorithm: str | None = None,
    only_cached_embeddings: bool = False,
    output_path: Path | None = None,
    genai_client: Any | None = None,
) -> PlanDocument:
    """
    Phase 3 Dry-Run planner:
    1. Computes multi-sample centroids for owned existing albums.
    2. Embeds analyzed non-noise photos (cached in SQLite) and optionally applies ABTT + CSLS.
    3. Prioritizes existing albums (with optional batched LLM judge for borderline matches),
       clusters remaining photos with AgglomerativeClustering, safely merges micro-clusters,
       and routes low-similarity micro-clusters to `unassigned_review`.
    4. Writes `plan.json` and `plan_actions` without touching Google Photos in the browser.
    """
    config.ensure_directories()
    effective_min_album_size = (
        min_album_size if min_album_size is not None else config.clustering.min_album_size
    )
    effective_merge_min_sim = (
        merge_min_similarity
        if merge_min_similarity is not None
        else config.clustering.merge_min_similarity
    )
    effective_existing_min_sim = max(
        effective_merge_min_sim,
        config.clustering.existing_album_min_similarity,
    )
    effective_skip_in_albums = (
        config.vision.skip_in_albums if skip_in_albums is None else skip_in_albums
    )
    effective_abtt = (
        config.clustering.enable_abtt_csls if enable_abtt_csls is None else enable_abtt_csls
    )
    effective_judge = (
        config.clustering.enable_borderline_judge
        if enable_borderline_judge is None
        else enable_borderline_judge
    )
    effective_session_smoothing = (
        config.clustering.enable_session_smoothing
        if enable_session_smoothing is None
        else enable_session_smoothing
    )
    effective_algorithm = (cluster_algorithm or config.clustering.algorithm).strip().lower()
    if effective_algorithm not in {"agglomerative", "hdbscan", "finch"}:
        raise ValueError(
            f"Geçersiz kümeleme algoritması: '{effective_algorithm}'. 'agglomerative', 'hdbscan' veya 'finch' kullanın."
        )
    target_plan_path = output_path or config.resolve_path(config.paths.plan_path)

    db_path = config.resolve_path(config.paths.db_path)
    plan_run_id = f"plan_{uuid.uuid4().hex[:10]}"
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with Database(db_path) as db:
        db.recompute_album_eligibility(
            exclude_dated=config.albums.exclude_dated_existing_albums,
            exclude_catchall=config.albums.exclude_catchall_existing_albums,
            allowlist=config.albums.allowlist_existing_albums,
            blocklist=config.albums.blocklist_existing_albums,
            exclude_narrow_event_albums=config.albums.exclude_narrow_event_albums,
            narrow_event_max_span_days=config.albums.narrow_event_max_span_days,
            narrow_event_min_age_days=config.albums.narrow_event_min_age_days,
            narrow_event_min_items=config.albums.narrow_event_min_items,
        )
        analyzed_rows = db.get_analyzed_photos_for_planning(
            skip_in_albums=effective_skip_in_albums
        )
        target_album_rows = db.get_target_albums_for_planning(
            include_shared=config.albums.allow_shared_album_writes,
            only_eligible=True,
        )

        if not analyzed_rows:
            doc = PlanDocument(
                plan_run_id=plan_run_id,
                generated_at=generated_at,
                total_photos=0,
                actions=[],
                unassigned_review=[],
            )
            target_plan_path.parent.mkdir(parents=True, exist_ok=True)
            target_plan_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
            console.print("[yellow]Planlanacak analiz edilmiş fotoğraf bulunamadı. Önce `analyze` çalıştırın.[/yellow]")
            return doc

        # Lazily instantiate GeminiPlannerService only if embeddings or cluster naming are needed
        service: GeminiPlannerService | None = None

        def _get_service() -> GeminiPlannerService:
            nonlocal service
            if service is None:
                service = GeminiPlannerService(config, genai_client=genai_client)
            return service

        # --- Prepare multi-sample centroids for owned existing albums ---
        is_en = (config.vision.language or "tr").strip().lower() == "en"
        canonical_map_lower = {
            k.strip().lower(): v.strip()
            for k, v in config.albums.canonical_album_map.items()
            if k and v and k.strip() and v.strip()
        }
        album_centroids: dict[str, np.ndarray] = {}
        album_title_by_key: dict[str, str] = {}
        album_summary_by_key: dict[str, str] = {}
        album_key_by_title_lower: dict[str, str] = {}
        albums_needing_embed: list[tuple[str, list[str]]] = []

        for alb in target_album_rows:
            akey = alb["album_media_key"]
            title = alb["title"]
            album_title_by_key[akey] = title
            album_key_by_title_lower.setdefault(title.lower(), akey)
            summary_text = title
            raw_desc = alb["description_enriched"]
            if raw_desc:
                try:
                    parsed_desc = json.loads(raw_desc)
                    summary_text = str(parsed_desc.get("summary") or title).strip() or title
                except Exception:
                    summary_text = str(raw_desc).strip() or title
            album_summary_by_key[akey] = strip_date_tokens(summary_text) or summary_text
            if alb["centroid_blob"]:
                album_centroids[akey] = normalize_vector(unpack_vector(alb["centroid_blob"]))
            else:
                texts = _parse_album_enrichment_texts(title, alb["description_enriched"])
                albums_needing_embed.append((akey, texts))

        def _resolve_canonical_album_key(akey: str) -> str:
            cur_key = akey
            seen_keys: set[str] = set()
            while cur_key not in seen_keys:
                seen_keys.add(cur_key)
                title_lc = album_title_by_key.get(cur_key, "").strip().lower()
                mapped_title = canonical_map_lower.get(title_lc)
                if not mapped_title:
                    break
                mapped_key = album_key_by_title_lower.get(mapped_title.lower())
                if not mapped_key or mapped_key == cur_key:
                    break
                cur_key = mapped_key
            return cur_key

        if albums_needing_embed:
            if only_cached_embeddings:
                console.print(
                    f"[yellow]--only-cached-embeddings etkin: Vektörü önbellekte olmayan {len(albums_needing_embed)} mevcut albüm centroid'i atlandı.[/yellow]"
                )
            else:
                embed_batch_limit = 40
                album_groups: list[list[tuple[str, list[str]]]] = []
                cur_group: list[tuple[str, list[str]]] = []
                cur_text_count = 0
                for entry in albums_needing_embed:
                    if cur_group and cur_text_count + len(entry[1]) > embed_batch_limit:
                        album_groups.append(cur_group)
                        cur_group = []
                        cur_text_count = 0
                    cur_group.append(entry)
                    cur_text_count += len(entry[1])
                if cur_group:
                    album_groups.append(cur_group)

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    BarColumn(),
                    TextColumn("{task.completed}/{task.total}"),
                    console=console,
                ) as progress:
                    task_id = progress.add_task(
                        "Mevcut albüm vektörleri (centroid) hesaplanıyor...",
                        total=len(albums_needing_embed),
                    )
                    for group in album_groups:
                        flat_texts: list[str] = []
                        slices: list[tuple[str, int, int]] = []
                        for akey, texts in group:
                            start = len(flat_texts)
                            flat_texts.extend(texts)
                            slices.append((akey, start, len(flat_texts)))

                        flat_vecs = _get_service().embed_texts(flat_texts, batch_size=embed_batch_limit)
                        for akey, start, end in slices:
                            centroid = normalize_vector(np.mean(np.stack(flat_vecs[start:end]), axis=0))
                            album_centroids[akey] = centroid
                            db.update_album_centroid(akey, pack_vector(centroid))
                            progress.advance(task_id)

        # --- Stage 1: Partition noise vs non-noise photos ---
        actions: list[PlanActionItem] = []
        non_noise_rows: list[Any] = []
        noise_album_cache: dict[str, tuple[str, str] | None] = {}

        for row in analyzed_rows:
            if row["is_noise"]:
                if config.vision.noise_policy == "skip":
                    actions.append(
                        PlanActionItem(
                            media_key=row["media_key"],
                            dedup_key=row["dedup_key"],
                            action_type="skip",
                            reason=f"Gürültü politikası=skip ({row['noise_type']})",
                        )
                    )
                else:
                    noise_title = get_noise_album_title(row["noise_type"], config.vision.language)
                    noise_key_lc = noise_title.lower()
                    if noise_key_lc not in noise_album_cache:
                        existing_row = db.get_album_by_title(
                            noise_title,
                            include_shared=config.albums.allow_shared_album_writes,
                        )
                        noise_album_cache[noise_key_lc] = (
                            (str(existing_row["album_media_key"]), str(existing_row["title"]))
                            if existing_row is not None
                            else None
                        )
                    cached_noise = noise_album_cache[noise_key_lc]
                    if cached_noise is not None:
                        existing_key, existing_title = cached_noise
                        actions.append(
                            PlanActionItem(
                                media_key=row["media_key"],
                                dedup_key=row["dedup_key"],
                                action_type="add_to_existing",
                                target_album_title=existing_title,
                                target_album_key=existing_key,
                                reason=f"Mevcut teknik gürültü albümü ({row['noise_type']})",
                                archetype="noise",
                            )
                        )
                    else:
                        actions.append(
                            PlanActionItem(
                                media_key=row["media_key"],
                                dedup_key=row["dedup_key"],
                                action_type="noise_album",
                                target_album_title=noise_title,
                                reason=f"Teknik gürültü ayrıştırma ({row['noise_type']})",
                                archetype="noise",
                            )
                        )
            else:
                non_noise_rows.append(row)

        # --- Embed non-noise photos missing cached embedding_blob ---
        people_map = db.get_people_map_for_dedup_keys(
            [str(r["dedup_key"]) for r in non_noise_rows],
            send_names=config.privacy.send_person_names_to_llm,
        )
        photo_vectors: dict[str, np.ndarray] = {}
        known_vec_by_text: dict[str, np.ndarray] = {}
        semantic_text_by_key: dict[str, str] = {}
        for row in non_noise_rows:
            p_labels = [
                str(e["label"])
                for e in people_map.get(str(_row_get(row, "dedup_key") or ""), [])
                if e.get("label")
            ]
            sem_text = _build_photo_semantic_text(row, people_labels=p_labels)
            semantic_text_by_key[row["media_key"]] = sem_text
            if row["embedding_blob"]:
                vec = normalize_vector(unpack_vector(row["embedding_blob"]))
                photo_vectors[row["media_key"]] = vec
                known_vec_by_text.setdefault(sem_text, vec)

        reused_blob_updates: list[tuple[bytes, str]] = []
        photos_needing_embed: list[tuple[str, str]] = []
        for row in non_noise_rows:
            mkey = row["media_key"]
            if mkey in photo_vectors:
                continue
            sem_text = semantic_text_by_key[mkey]
            cached_vec = known_vec_by_text.get(sem_text)
            if cached_vec is not None:
                photo_vectors[mkey] = cached_vec
                reused_blob_updates.append((pack_vector(cached_vec), mkey))
            else:
                photos_needing_embed.append((mkey, sem_text))

        if reused_blob_updates:
            db.update_photo_embeddings_batch(reused_blob_updates)

        if photos_needing_embed:
            if only_cached_embeddings:
                deferred_count = len(photos_needing_embed)
                non_noise_rows = [row for row in non_noise_rows if row["media_key"] in photo_vectors]
                console.print(
                    f"[yellow]--only-cached-embeddings etkin: Vektörü olmayan {deferred_count} normal fotoğraf ertelendi; "
                    f"önbellekteki {len(non_noise_rows)} normal + {len(actions)} gürültü fotoğrafı planlanıyor.[/yellow]"
                )
                if not non_noise_rows and not actions:
                    console.print(
                        "[yellow]--only-cached-embeddings: Planlanacak hazır vektörlü veya gürültü fotoğrafı bulunamadı; mevcut plan korunuyor.[/yellow]"
                    )
                    return PlanDocument(
                        plan_run_id=plan_run_id,
                        generated_at=generated_at,
                        total_photos=0,
                        actions=[],
                        unassigned_review=[],
                    )
            else:
                keys_by_text: dict[str, list[str]] = {}
                for mkey, sem_text in photos_needing_embed:
                    keys_by_text.setdefault(sem_text, []).append(mkey)
                unique_embed_items = list(keys_by_text.items())
                embed_batch_limit = 40
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    BarColumn(),
                    TextColumn("{task.completed}/{task.total}"),
                    console=console,
                ) as progress:
                    task_id = progress.add_task(
                        "Fotoğraf embedding vektörleri hesaplanıyor...",
                        total=len(photos_needing_embed),
                    )
                    for idx in range(0, len(unique_embed_items), embed_batch_limit):
                        chunk = unique_embed_items[idx : idx + embed_batch_limit]
                        vecs = _get_service().embed_texts(
                            [txt for txt, _ in chunk],
                            batch_size=embed_batch_limit,
                        )
                        blob_updates: list[tuple[bytes, str]] = []
                        chunk_photo_count = 0
                        for (_txt, mkeys), vec in zip(chunk, vecs, strict=True):
                            packed = pack_vector(vec)
                            for mkey in mkeys:
                                photo_vectors[mkey] = vec
                                blob_updates.append((packed, mkey))
                                chunk_photo_count += 1
                        db.update_photo_embeddings_batch(blob_updates)
                        progress.advance(task_id, advance=chunk_photo_count)

        # --- Stage 2: Priority matching to existing owned albums (ABTT + CSLS + LLM Judge) ---
        unmatched_rows: list[Any] = []
        album_keys_ordered = list(album_centroids.keys())
        album_idx_by_key = {k: idx for idx, k in enumerate(album_keys_ordered)}
        album_matrix = (
            np.stack([album_centroids[k] for k in album_keys_ordered])
            if album_keys_ordered
            else None
        )

        total_vec_samples = len(non_noise_rows) + len(album_keys_ordered)
        abtt_active = bool(
            effective_abtt
            and non_noise_rows
            and total_vec_samples >= config.clustering.abtt_min_samples
        )
        photo_abtt_vectors: dict[str, np.ndarray] = {}
        album_abtt_centroids: dict[str, np.ndarray] = {}
        csls_matrix: np.ndarray | None = None
        csls_r_p: np.ndarray | None = None

        if abtt_active:
            raw_photo_mat = np.stack([photo_vectors[r["media_key"]] for r in non_noise_rows])
            p_abtt_mat, a_abtt_mat = apply_abtt(
                raw_photo_mat,
                album_matrix,
                n_components=config.clustering.abtt_top_components,
            )
            photo_abtt_vectors = {
                r["media_key"]: p_abtt_mat[idx] for idx, r in enumerate(non_noise_rows)
            }
            if a_abtt_mat is not None and len(album_keys_ordered) > 0:
                album_abtt_centroids = {
                    akey: a_abtt_mat[idx] for idx, akey in enumerate(album_keys_ordered)
                }
                if len(album_keys_ordered) >= 2:
                    pa_abtt_sims = p_abtt_mat @ a_abtt_mat.T
                    kp = max(1, min(config.clustering.csls_k_photos, pa_abtt_sims.shape[0]))
                    csls_r_p = np.sort(pa_abtt_sims, axis=0)[-kp:, :].mean(axis=0)
                    csls_matrix = compute_csls(
                        pa_abtt_sims,
                        k_albums=config.clustering.csls_k_albums,
                        k_photos=config.clustering.csls_k_photos,
                    )

        borderline_candidates: list[tuple[str, Any, str, float, float]] = []
        for row_idx, row in enumerate(non_noise_rows):
            mkey = row["media_key"]
            pvec = photo_vectors[mkey]
            matched_key: str | None = None
            matched_sim: float = 0.0
            match_reason = "Mevcut albüm centroid eşleşmesi"
            queued_borderline = False

            if album_matrix is not None and len(album_keys_ordered) > 0:
                raw_sims = album_matrix @ pvec
                vision_match = (row["matched_existing_album"] or "").strip().lower()
                if vision_match in canonical_map_lower:
                    vision_match = canonical_map_lower[vision_match].lower()
                vision_key = album_key_by_title_lower.get(vision_match)
                vision_idx = album_idx_by_key.get(vision_key) if vision_key else None

                if abtt_active and csls_matrix is not None:
                    csls_row = csls_matrix[row_idx]
                    best_idx = int(np.argmax(csls_row))
                    best_key = album_keys_ordered[best_idx]
                    best_csls = float(csls_row[best_idx])
                    best_raw = float(raw_sims[best_idx])

                    if (
                        vision_idx is not None
                        and float(csls_row[vision_idx]) >= config.clustering.csls_vision_confirm_threshold
                        and float(raw_sims[vision_idx]) >= effective_merge_min_sim
                    ):
                        matched_key = vision_key
                        matched_sim = float(raw_sims[vision_idx])
                        match_reason = "Mevcut albüm eşleşmesi (Vision + ABTT+CSLS)"
                    elif (
                        best_csls >= config.clustering.csls_auto_match_threshold
                        and best_raw >= effective_merge_min_sim
                    ):
                        matched_key = best_key
                        matched_sim = best_raw
                        match_reason = "Mevcut albüm eşleşmesi (ABTT+CSLS yüksek güven)"
                    elif effective_judge:
                        if (
                            vision_idx is not None
                            and float(csls_row[vision_idx]) >= 0.0
                            and float(raw_sims[vision_idx]) >= effective_merge_min_sim - 0.02
                        ):
                            cand_key = _resolve_canonical_album_key(str(vision_key))
                            borderline_candidates.append(
                                (
                                    f"J{len(borderline_candidates) + 1}",
                                    row,
                                    cand_key,
                                    float(csls_row[vision_idx]),
                                    float(raw_sims[vision_idx]),
                                )
                            )
                            queued_borderline = True
                        elif (
                            best_csls >= config.clustering.csls_borderline_threshold
                            and best_raw >= effective_merge_min_sim - 0.02
                        ):
                            cand_key = _resolve_canonical_album_key(best_key)
                            borderline_candidates.append(
                                (
                                    f"J{len(borderline_candidates) + 1}",
                                    row,
                                    cand_key,
                                    best_csls,
                                    best_raw,
                                )
                            )
                            queued_borderline = True
                else:
                    best_idx = int(np.argmax(raw_sims))
                    best_key = album_keys_ordered[best_idx]
                    best_sim = float(raw_sims[best_idx])

                    if vision_idx is not None and float(raw_sims[vision_idx]) >= effective_merge_min_sim:
                        matched_key = vision_key
                        matched_sim = float(raw_sims[vision_idx])
                        match_reason = "Mevcut albüm centroid eşleşmesi"
                    elif best_sim >= effective_existing_min_sim:
                        matched_key = best_key
                        matched_sim = best_sim
                        match_reason = "Mevcut albüm centroid eşleşmesi"
                    elif effective_judge and effective_merge_min_sim <= best_sim < effective_existing_min_sim:
                        cand_key = _resolve_canonical_album_key(best_key)
                        borderline_candidates.append(
                            (
                                f"J{len(borderline_candidates) + 1}",
                                row,
                                cand_key,
                                best_sim,
                                best_sim,
                            )
                        )
                        queued_borderline = True

            if matched_key is not None:
                matched_key = _resolve_canonical_album_key(matched_key)
                actions.append(
                    PlanActionItem(
                        media_key=mkey,
                        dedup_key=row["dedup_key"],
                        action_type="add_to_existing",
                        target_album_title=album_title_by_key[matched_key],
                        target_album_key=matched_key,
                        similarity_score=round(matched_sim, 4),
                        reason=match_reason,
                    )
                )
            elif not queued_borderline:
                unmatched_rows.append(row)

        judge_total = len(borderline_candidates)
        judge_approved = 0
        judge_rejected = 0
        rejected_album_by_media: dict[str, set[str]] = {}
        if borderline_candidates:
            pair_briefs: list[dict[str, Any]] = []
            for pair_id, row, cand_key, _cand_score, _cand_raw in borderline_candidates:
                try:
                    raw_tags = json.loads(row["tags_json"] or "[]")
                except Exception:
                    raw_tags = []
                clean_tags = [
                    strip_date_tokens(str(t)) for t in raw_tags if strip_date_tokens(str(t))
                ][:6]
                pair_briefs.append(
                    {
                        "pair_id": pair_id,
                        "photo_summary": strip_date_tokens(str(row["visual_summary"] or ""))
                        or str(row["visual_summary"] or ""),
                        "photo_theme": strip_date_tokens(str(row["theme"] or "")),
                        "photo_tags": clean_tags,
                        "photo_location": strip_date_tokens(str(row["location_name"] or "")),
                        "candidate_album_title": album_title_by_key[cand_key],
                        "candidate_album_summary": album_summary_by_key.get(
                            cand_key, album_title_by_key[cand_key]
                        ),
                    }
                )
            decisions = _get_service().judge_borderline_matches(
                pair_briefs,
                batch_size=config.clustering.borderline_judge_batch_size,
            )
            for pair_id, row, cand_key, _cand_score, cand_raw_sim in borderline_candidates:
                approved, why = decisions.get(pair_id, (False, ""))
                if approved:
                    judge_approved += 1
                    reason_text = (
                        f"Mevcut albüm eşleşmesi (LLM Hakem onaylı: {why})"
                        if why
                        else "Mevcut albüm eşleşmesi (LLM Hakem onaylı)"
                    )
                    actions.append(
                        PlanActionItem(
                            media_key=row["media_key"],
                            dedup_key=row["dedup_key"],
                            action_type="add_to_existing",
                            target_album_title=album_title_by_key[cand_key],
                            target_album_key=cand_key,
                            similarity_score=round(cand_raw_sim, 4),
                            reason=reason_text,
                        )
                    )
                else:
                    judge_rejected += 1
                    rejected_album_by_media.setdefault(row["media_key"], set()).add(cand_key)
                    unmatched_rows.append(row)

        # --- Stage 3: Multi-View Constrained Clustering & Archetype-Aware Sizing ---
        unassigned_summaries: list[UnassignedClusterSummary] = []
        stage3_vectors = photo_abtt_vectors if abtt_active else photo_vectors
        stage3_album_centroids = album_abtt_centroids if abtt_active else album_centroids
        stage3_merge_threshold = (
            config.clustering.abtt_cluster_min_similarity if abtt_active else effective_merge_min_sim
        )
        moment_id_by_media = segment_photo_moments(non_noise_rows)
        trip_id_by_media, _ = segment_trip_episodes(non_noise_rows)
        people_sets_by_media = {
            str(r["media_key"]): {
                str(e["cluster_id"])
                for e in people_map.get(str(_row_get(r, "dedup_key") or ""), [])
                if e.get("cluster_id")
            }
            for r in non_noise_rows
        }

        if unmatched_rows:
            if len(unmatched_rows) == 1:
                labels = np.array([0], dtype=int)
            else:
                unmatched_mat = np.stack([stage3_vectors[r["media_key"]] for r in unmatched_rows])
                distance_threshold = max(0.01, 1.0 - stage3_merge_threshold)
                sim_mat = None
                cannot_link = None
                if config.clustering.enable_multiview_graph:
                    sim_mat, cannot_link = build_multiview_similarity_matrix(
                        unmatched_mat,
                        unmatched_rows,
                        moment_id_by_media=moment_id_by_media,
                        trip_id_by_media=trip_id_by_media,
                        people_sets_by_media=people_sets_by_media,
                        moment_boost=config.clustering.multiview_moment_boost,
                        trip_boost=config.clustering.multiview_trip_boost,
                        people_boost=config.clustering.multiview_people_boost,
                        enable_cannot_link_trips=config.clustering.enable_cannot_link_trips,
                    )
                labels = _cluster_unmatched_vectors(
                    unmatched_mat,
                    algorithm=effective_algorithm,
                    distance_threshold=distance_threshold,
                    hdbscan_min_cluster_size=config.clustering.hdbscan_min_cluster_size,
                    hdbscan_min_samples=config.clustering.hdbscan_min_samples,
                    sim_matrix=sim_mat,
                    rows=unmatched_rows,
                    cannot_link=cannot_link,
                )

            raw_clusters: dict[int, list[Any]] = {}
            for row, lbl in zip(unmatched_rows, labels, strict=True):
                raw_clusters.setdefault(int(lbl), []).append(row)

            large_clusters: dict[str, list[Any]] = {}
            large_centroids: dict[str, np.ndarray] = {}
            large_archetypes: dict[str, tuple[str, dict[str, Any]]] = {}
            micro_clusters: list[tuple[str, list[Any], np.ndarray, str, int]] = []
            cohesion_rejected_clusters: list[tuple[str, list[Any], float, str]] = []
            evicted_from_by_cid: dict[str, str] = {}

            min_cohesion = (
                config.clustering.min_cluster_cohesion_abtt
                if abtt_active
                else config.clustering.min_cluster_cohesion_raw
            )
            min_member_sim = (
                config.clustering.min_member_centroid_sim_abtt
                if abtt_active
                else config.clustering.min_member_centroid_sim_raw
            )

            def _cluster_min_size_for(arch: str) -> int:
                if not config.clustering.enable_archetype_sizing:
                    return effective_min_album_size
                if arch == "travel_destination":
                    return min(effective_min_album_size, config.clustering.min_trip_album_size)
                if arch == "event_celebration":
                    return min(effective_min_album_size, config.clustering.min_event_album_size)
                if arch == "people_pets":
                    return min(effective_min_album_size, config.clustering.min_people_album_size)
                return effective_min_album_size

            large_idx = 1
            micro_idx = 1
            for _, members in sorted(raw_clusters.items(), key=lambda kv: (-len(kv[1]), kv[0])):
                arch, arch_meta = infer_cluster_archetype(
                    members,
                    people_map=people_map,
                    trip_id_by_media=trip_id_by_media,
                    moment_id_by_media=moment_id_by_media,
                )
                cluster_min_size = _cluster_min_size_for(arch)
                if len(members) >= cluster_min_size:
                    target_u_cid = f"U{large_idx}"
                    if config.clustering.enable_cohesion_guard:
                        kept, rejected, cohesion_score = apply_cohesion_guard(
                            members,
                            stage3_vectors,
                            min_album_size=cluster_min_size,
                            min_cohesion=min_cohesion,
                            min_member_sim=min_member_sim,
                        )
                        if not kept:
                            cid = f"C{len(cohesion_rejected_clusters) + 1}"
                            cohesion_rejected_clusters.append((cid, rejected, cohesion_score, arch))
                            continue
                        members = kept
                        for out_row in rejected:
                            cid = f"M{micro_idx}"
                            micro_idx += 1
                            evicted_from_by_cid[cid] = target_u_cid
                            micro_clusters.append(
                                (cid, [out_row], stage3_vectors[out_row["media_key"]], arch, cluster_min_size)
                            )

                    cid = target_u_cid
                    large_idx += 1
                    centroid = normalize_vector(
                        np.mean(np.stack([stage3_vectors[r["media_key"]] for r in members]), axis=0)
                    )
                    large_clusters[cid] = members
                    large_centroids[cid] = centroid
                    large_archetypes[cid] = (arch, arch_meta)
                else:
                    centroid = normalize_vector(
                        np.mean(np.stack([stage3_vectors[r["media_key"]] for r in members]), axis=0)
                    )
                    cid = f"M{micro_idx}"
                    micro_idx += 1
                    micro_clusters.append((cid, members, centroid, arch, cluster_min_size))

            # Evaluate micro-clusters against existing albums AND large umbrella clusters
            for cid, members, m_centroid, m_arch, m_min_size in micro_clusters:
                best_target_type: str | None = None  # "existing" | "umbrella"
                best_target_id: str | None = None
                best_sim = -1.0
                raw_m_centroid = (
                    normalize_vector(
                        np.mean(np.stack([photo_vectors[r["media_key"]] for r in members]), axis=0)
                    )
                    if abtt_active and stage3_album_centroids
                    else None
                )

                m_csls: np.ndarray | None = None
                if abtt_active and csls_r_p is not None and album_keys_ordered:
                    m_abtt_sims = np.array(
                        [float(np.dot(m_centroid, album_abtt_centroids[k])) for k in album_keys_ordered],
                        dtype=np.float32,
                    )
                    ka = max(1, min(config.clustering.csls_k_albums, len(m_abtt_sims)))
                    r_m = float(np.sort(m_abtt_sims)[-ka:].mean())
                    m_csls = 2.0 * m_abtt_sims - r_m - csls_r_p

                for akey, a_centroid in stage3_album_centroids.items():
                    resolved_akey = _resolve_canonical_album_key(akey)
                    if any(
                        akey in rejected_album_by_media.get(r["media_key"], ())
                        or resolved_akey in rejected_album_by_media.get(r["media_key"], ())
                        for r in members
                    ):
                        continue
                    if (
                        abtt_active
                        and raw_m_centroid is not None
                        and float(np.dot(raw_m_centroid, album_centroids[akey]))
                        < effective_merge_min_sim - 0.02
                    ):
                        continue
                    if m_csls is not None:
                        aidx = album_idx_by_key[akey]
                        if float(m_csls[aidx]) < config.clustering.csls_auto_match_threshold:
                            continue
                    sim = float(np.dot(m_centroid, a_centroid))
                    if sim > best_sim:
                        best_sim = sim
                        best_target_type = "existing"
                        best_target_id = resolved_akey

                for u_id, u_centroid in large_centroids.items():
                    if evicted_from_by_cid.get(cid) == u_id:
                        continue
                    if _has_trip_cannot_link_conflict(
                        members,
                        large_clusters[u_id],
                        enabled=config.clustering.enable_cannot_link_trips,
                    ):
                        continue
                    sim = float(np.dot(m_centroid, u_centroid))
                    if sim > best_sim:
                        best_sim = sim
                        best_target_type = "umbrella"
                        best_target_id = u_id

                if best_target_id is not None and best_sim >= stage3_merge_threshold:
                    if best_target_type == "existing":
                        resolved_target_key = _resolve_canonical_album_key(best_target_id)
                        for r in members:
                            actions.append(
                                PlanActionItem(
                                    media_key=r["media_key"],
                                    dedup_key=r["dedup_key"],
                                    action_type="add_to_existing",
                                    target_album_title=album_title_by_key[resolved_target_key],
                                    target_album_key=resolved_target_key,
                                    similarity_score=round(best_sim, 4),
                                    reason=f"Mikro küme ({len(members)}) mevcut albümle birleştirildi",
                                    archetype="existing",
                                )
                            )
                    else:
                        large_clusters[best_target_id].extend(members)
                else:
                    # Below stage3_merge_threshold -> do NOT force-merge; mark as unassigned_review
                    best_cand_title: str | None = None
                    if best_target_id is not None:
                        if best_target_type == "existing":
                            best_cand_title = album_title_by_key[best_target_id]
                        else:
                            brief = _build_cluster_brief(best_target_id, large_clusters[best_target_id])
                            best_cand_title = (brief["top_suggested_albums"] or brief["top_themes"] or [best_target_id])[0]

                    brief = _build_cluster_brief(
                        cid, members, archetype=m_arch, people_map=people_map
                    )
                    default_unassigned = "Unclustered Shots" if is_en else "Ayrışmayan Kareler"
                    raw_sug = (brief["top_suggested_albums"] or brief["top_themes"] or [default_unassigned])[0]
                    clean_sug = sanitize_thematic_title(
                        raw_sug,
                        (brief["top_themes"] or [""])[0],
                        language=config.vision.language,
                    )
                    sim_val = round(max(0.0, best_sim), 4)

                    unassigned_summaries.append(
                        UnassignedClusterSummary(
                            cluster_id=cid,
                            suggested_title=clean_sug,
                            photo_count=len(members),
                            best_candidate_album=best_cand_title,
                            best_similarity=sim_val,
                            archetype=m_arch,
                            media_keys=[r["media_key"] for r in members],
                        )
                    )
                    for r in members:
                        actions.append(
                            PlanActionItem(
                                media_key=r["media_key"],
                                dedup_key=r["dedup_key"],
                                action_type="unassigned_review",
                                target_album_title=None,
                                target_album_key=None,
                                similarity_score=sim_val,
                                reason=f"Küme ({len(members)}<{m_min_size}) eşik ({stage3_merge_threshold:.2f}) altında kaldı",
                                archetype=m_arch,
                            )
                        )

            for cid, members, cohesion_score, c_arch in cohesion_rejected_clusters:
                brief = _build_cluster_brief(cid, members, archetype=c_arch, people_map=people_map)
                default_unassigned = "Unclustered Shots" if is_en else "Ayrışmayan Kareler"
                raw_sug = (brief["top_suggested_albums"] or brief["top_themes"] or [default_unassigned])[0]
                clean_sug = sanitize_thematic_title(
                    raw_sug,
                    (brief["top_themes"] or [""])[0],
                    language=config.vision.language,
                )
                cohesion_val = round(max(0.0, cohesion_score), 4)
                unassigned_summaries.append(
                    UnassignedClusterSummary(
                        cluster_id=cid,
                        suggested_title=clean_sug,
                        photo_count=len(members),
                        best_candidate_album=None,
                        best_similarity=cohesion_val,
                        archetype=c_arch,
                        media_keys=[r["media_key"] for r in members],
                    )
                )
                for r in members:
                    actions.append(
                        PlanActionItem(
                            media_key=r["media_key"],
                            dedup_key=r["dedup_key"],
                            action_type="unassigned_review",
                            target_album_title=None,
                            target_album_key=None,
                            similarity_score=cohesion_val,
                            reason=f"Küme içi tutarlılık eşik altında (cohesion={cohesion_val:.2f})",
                            archetype=c_arch,
                        )
                    )

            # --- Stage 4: Standardize Turkish umbrella titles via LLM + Date-Ban Guard ---
            if large_clusters:
                briefs = [
                    _build_cluster_brief(
                        cid,
                        members,
                        archetype=large_archetypes[cid][0],
                        arch_meta=large_archetypes[cid][1],
                        people_map=people_map,
                    )
                    for cid, members in large_clusters.items()
                ]
                existing_titles = list(album_title_by_key.values())
                proposed_map = _get_service().name_umbrella_clusters(briefs, existing_titles)

                used_titles_lower = {t.lower() for t in existing_titles}
                used_titles_lower.update(t.lower() for t in NOISE_ALBUM_TITLES.values())
                used_titles_lower.update(t.lower() for t in NOISE_ALBUM_TITLES_EN.values())

                for brief in briefs:
                    cid = brief["cluster_id"]
                    members = large_clusters[cid]
                    c_arch, c_arch_meta = large_archetypes[cid]
                    default_theme_title = "Thematic Collection" if is_en else "Tematik Koleksiyon"
                    fallback = (brief["top_suggested_albums"] or brief["top_themes"] or [default_theme_title])[0]
                    raw_title = proposed_map.get(cid) or fallback
                    mapped_canonical = canonical_map_lower.get(raw_title.strip().lower())
                    if mapped_canonical:
                        raw_title = mapped_canonical
                    safe_title = sanitize_thematic_title(
                        raw_title,
                        (brief["top_themes"] or [""])[0],
                        language=config.vision.language,
                    )
                    ok, reason = validate_thematic_album_title(safe_title)
                    if not ok:
                        raise RuntimeError(f"Date-ban validator rejected cluster title '{safe_title}': {reason}")
                    canonical_existing_key = album_key_by_title_lower.get(safe_title.lower())
                    if canonical_existing_key:
                        target_existing_title = album_title_by_key[canonical_existing_key]
                        for r in members:
                            actions.append(
                                PlanActionItem(
                                    media_key=r["media_key"],
                                    dedup_key=r["dedup_key"],
                                    action_type="add_to_existing",
                                    target_album_title=target_existing_title,
                                    target_album_key=canonical_existing_key,
                                    reason=f"Canonical albüm eşlemesi ({len(members)} öğe)",
                                    archetype="existing",
                                )
                            )
                        continue
                    qualifier = (
                        c_arch_meta.get("dominant_trip_city")
                        or (brief.get("top_locations") or [None])[0]
                        or (brief.get("dominant_activities") or [None])[0]
                    )
                    final_title = _ensure_unique_thematic_title(
                        safe_title, used_titles_lower, qualifier=qualifier
                    )

                    for r in members:
                        actions.append(
                            PlanActionItem(
                                media_key=r["media_key"],
                                dedup_key=r["dedup_key"],
                                action_type="create_and_add",
                                target_album_title=final_title,
                                target_album_key=None,
                                reason=f"Yeni tematik albüm ({len(members)} öğe · {c_arch})",
                                archetype=c_arch,
                            )
                        )

        # --- Stage 5: Temporal/Geo Micro-Session Smoothing (without Date Albums) ---
        smoothed_keys: set[str] = set()
        if effective_session_smoothing and actions:
            photo_rows_by_key = {r["media_key"]: r for r in analyzed_rows}
            actions, smoothed_keys = apply_session_smoothing(
                actions,
                photo_rows_by_key,
                max_gap_minutes=config.clustering.session_max_gap_minutes,
                max_distance_meters=config.clustering.session_max_distance_meters,
                min_session_size=config.clustering.session_min_size,
                majority_ratio=config.clustering.session_majority_ratio,
                rejected_album_by_media=rejected_album_by_media,
            )
            if smoothed_keys:
                reconciled_summaries: list[UnassignedClusterSummary] = []
                for summary in unassigned_summaries:
                    remaining_keys = [mk for mk in summary.media_keys if mk not in smoothed_keys]
                    if remaining_keys:
                        reconciled_summaries.append(
                            summary.model_copy(
                                update={
                                    "media_keys": remaining_keys,
                                    "photo_count": len(remaining_keys),
                                }
                            )
                        )
                unassigned_summaries = reconciled_summaries

        doc = PlanDocument(
            plan_run_id=plan_run_id,
            generated_at=generated_at,
            total_photos=len(actions),
            actions=actions,
            unassigned_review=unassigned_summaries,
        )
        target_plan_path.parent.mkdir(parents=True, exist_ok=True)
        target_plan_path.write_text(doc.model_dump_json(indent=2), encoding="utf-8")
        db.replace_plan_actions(plan_run_id, actions)
        preview_path = (
            target_plan_path.with_suffix(".html")
            if output_path is not None
            else config.resolve_path(config.paths.plan_preview_path)
        )
        generate_plan_preview_html(doc, db, preview_path)

    planner_meta = {
        "abtt_active": abtt_active,
        "judge_total": judge_total,
        "judge_approved": judge_approved,
        "judge_rejected": judge_rejected,
        "session_smoothed": len(smoothed_keys),
    }
    _render_plan_tables(
        doc,
        target_plan_path,
        preview_path=preview_path,
        planner_meta=planner_meta,
    )
    return doc


def _render_plan_tables(
    doc: PlanDocument,
    plan_path: Path,
    *,
    preview_path: Path | None = None,
    planner_meta: dict[str, Any] | None = None,
) -> None:
    if planner_meta is not None:
        abtt_label = "[green]Açık (ABTT + CSLS)[/green]" if planner_meta["abtt_active"] else "[yellow]Kapalı (Ham Kosinüs)[/yellow]"
        console.print(
            f"[cyan]Eşleştirme:[/cyan] {abtt_label} | "
            f"[cyan]LLM Doğrulama:[/cyan] {planner_meta['judge_total']} incelendi "
            f"([green]{planner_meta['judge_approved']} onay[/green], [red]{planner_meta['judge_rejected']} ret[/red]) | "
            f"[cyan]Oturum Düzeltmesi:[/cyan] {planner_meta.get('session_smoothed', 0)} kare eklendi"
        )
    counts = Counter(a.action_type for a in doc.actions)
    summary_table = Table(title=f"Faz 3 — Plan Özeti (Dry-Run · {doc.plan_run_id})")
    summary_table.add_column("Aksiyon Türü", style="cyan")
    summary_table.add_column("Fotoğraf Sayısı", style="bold green", justify="right")
    summary_table.add_row("Mevcut Albüme Ekleme (add_to_existing)", str(counts.get("add_to_existing", 0)))
    summary_table.add_row("Yeni Albüm Oluşturma (create_and_add)", str(counts.get("create_and_add", 0)))
    summary_table.add_row("Yardımcı / Gürültü Albümü (noise_album)", str(counts.get("noise_album", 0)))
    summary_table.add_row("Manuel İnceleme (unassigned_review)", str(counts.get("unassigned_review", 0)))
    summary_table.add_row("Atlanan (skip)", str(counts.get("skip", 0)))
    summary_table.add_row("Toplam", str(doc.total_photos))
    console.print(summary_table)

    album_groups: dict[tuple[str, str], int] = Counter()
    for a in doc.actions:
        if a.action_type in {"add_to_existing", "create_and_add", "noise_album"} and a.target_album_title:
            album_groups[(a.action_type, a.target_album_title)] += 1

    if album_groups:
        alb_table = Table(title="Hedef Albüm Dağılımı")
        alb_table.add_column("İşlem", style="magenta")
        alb_table.add_column("Hedef Albüm Başlığı", style="cyan")
        alb_table.add_column("Eklenecek Adet", style="bold green", justify="right")
        for (atype, title), cnt in sorted(album_groups.items(), key=lambda x: (-x[1], x[0][1])):
            alb_table.add_row(atype, title, str(cnt))
        console.print(alb_table)

    if doc.unassigned_review:
        rev_table = Table(title="Eşik Altı Kümeler (unassigned_review)")
        rev_table.add_column("Küme", style="yellow")
        rev_table.add_column("Önerilen Konu", style="cyan")
        rev_table.add_column("Adet", justify="right")
        rev_table.add_column("En Yakın Aday", style="white")
        rev_table.add_column("Benzerlik", style="red", justify="right")
        for u in doc.unassigned_review:
            rev_table.add_row(
                u.cluster_id,
                u.suggested_title,
                str(u.photo_count),
                u.best_candidate_album or "-",
                f"{u.best_similarity:.3f}",
            )
        console.print(rev_table)

    console.print(f"[bold green]Plan kaydedildi (Dry-Run — Google Fotoğraflar'da değişiklik yapılmadı):[/bold green] {plan_path}")
    if preview_path is not None:
        console.print(f"[bold cyan]HTML Önizleme:[/bold cyan] {preview_path}")
