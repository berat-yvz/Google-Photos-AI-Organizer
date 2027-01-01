"""Phase 3: Global vector + LLM thematic consolidation and Dry-Run plan generator."""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import time
import uuid
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from google import genai
from google.genai import types
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from src.atomic_io import atomic_write_text
from src.clustering import (
    _cluster_unmatched_vectors as _cluster_unmatched_vectors,
)
from src.clustering import (
    _dominant_non_other_domain,
    cluster_large_scale_vectors,
    consolidate_micro_clusters,
    density_threshold,
)
from src.clustering import (
    _has_trip_cannot_link_conflict as _has_trip_cannot_link_conflict,
)
from src.clustering import (
    _split_clusters_on_cannot_link as _split_clusters_on_cannot_link,
)
from src.clustering import (
    apply_cohesion_guard as apply_cohesion_guard,
)
from src.clustering import (
    apply_session_smoothing as apply_session_smoothing,
)
from src.clustering import (
    build_multiview_similarity_matrix as build_multiview_similarity_matrix,
)
from src.clustering import (
    finch_cluster as finch_cluster,
)
from src.clustering import (
    haversine_meters as haversine_meters,
)
from src.clustering import (
    match_videos_by_session as match_videos_by_session,
)
from src.config import AppConfig
from src.database import Database
from src.embeddings import (
    _l2_normalize_rows as _l2_normalize_rows,
)
from src.embeddings import (
    apply_abtt as apply_abtt,
)
from src.embeddings import (
    apply_damped_rocchio_feedback,
    can_mrl_slice,
    compute_tip_adapter_residual,
    embed_texts_ollama,
    fit_transform_local_tfidf,
    resolve_adaptive_csls_k_photos,
    resolve_effective_embedding_spec,
    slice_mrl_vector,
)
from src.embeddings import (
    compute_csls as compute_csls,
)
from src.embeddings import (
    normalize_vector as normalize_vector,
)
from src.embeddings import (
    pack_vector as pack_vector,
)
from src.embeddings import (
    unpack_vector as unpack_vector,
)
from src.event_segmenter import (
    infer_cluster_archetype,
    segment_photo_moments,
    segment_trip_episodes,
)
from src.geo_intelligence import (
    _DEFAULT_KNOWN_TOPONYM_KEYS,
    expand_toponym_aliases,
)
from src.models import (
    BorderlineJudgeResponse,
    ClusterNameProposal,
    ClusterNamingResponse,
    PlanActionItem,
    PlanDocument,
    UnassignedClusterSummary,
)
from src.preview_report import generate_plan_preview_html
from src.safety import (
    GENERIC_SUGGESTED_TITLES_SET,
    detect_ungrounded_toponyms,
    is_catchall_album_title,
    normalize_tr_key,
    strip_date_tokens,
    validate_album_title_quality,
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
Sana küme özetleri (arketip, baskın alanlar, ayırt edici c-TF-IDF etiketleri, aktiviteler, gezi şehri ve görsel özetler) ve mevcut albüm isimleri verilecek. Her küme için doğal, özgül ve kanıta dayalı bir Türkçe çatı albüm başlığı üret.

KESİN KURALLAR:
1. Başlıklarda ASLA tarih, ay adı (Ocak..Aralık, Jan..Dec), yıl (2024, 2026 vb.) veya dönemsel tarih etiketi (Yaz 2024, Geçen Yıl) kullanma.
2. Başlıklar 2-5 kelimelik doğal Türkçe ifadeler olmalı. "Seyahat ve Geziler", "Genel Anılar", "Hobiler ve Projeler", "Tematik Koleksiyon" veya "Karışık" gibi aşırı genel torba başlıklar YASAKTIR.
3. Kümenin arketipi `travel_destination` ise başlık mutlaka baskın şehir/bölge adını içermeli (ör. "Kapadokya Keşifleri", "Viyana ve Saray Meydanları").
4. Küme kanıtında (`top_locations`, `dominant_trip_city`, `top_tags`, `sample_summaries`) geçmeyen hiçbir şehir, ülke veya mekan adını ASLA uydurma; her başlık için küme kanıtından 1-3 dayanak terimi `supporting_tags` listesinde döndür.
5. Verilen `existing_titles` listesiyle birebir aynı başlık üretme; kendi içinde de her kümeye benzersiz bir başlık ver."""

_NAMING_SYSTEM_INSTRUCTION_EN = """You are a Google Photos Thematic Umbrella Album Naming Expert.
You will be given cluster summaries (archetype, dominant domains, distinctive c-TF-IDF tags, activities, trip city, and visual summaries) and existing album titles. Produce a natural, concise, evidence-grounded English umbrella album title for each cluster.

STRICT RULES:
1. NEVER include dates, month names (January..December, Ocak..Aralik), years (e.g., 2024, 2026), or seasonal/single-event labels (Summer 2024, Last Year, Weekend Trip, Campus Day).
2. Titles must be natural 2-5 word English phrases. Avoid generic catch-all titles such as "Travel and Sightseeing", "General Memories", "Hobbies and Projects", or "Thematic Collection".
3. When the cluster archetype is `travel_destination`, anchor the title to the dominant destination city/region (e.g., "Vienna Historic Streets", "Cappadocia Valley Walks").
4. NEVER invent any city, country, or landmark not grounded in the cluster evidence (`top_locations`, `dominant_trip_city`, `top_tags`, `sample_summaries`); include 1-3 evidence terms from the cluster brief in `supporting_tags`.
5. Do NOT duplicate any title from `existing_titles`, and ensure every cluster receives a unique title."""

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
        *,
        batch_size: int = 15,
        db: Database | None = None,
    ) -> dict[str, str]:
        """Standardize umbrella album titles via deterministic chunked LLM calls (GO-002 + WP-3.3 cache)."""
        self.last_naming_proposals: dict[str, ClusterNameProposal] = {}
        if not cluster_briefs:
            return {}

        is_en = (self.config.vision.language or "tr").strip().lower() == "en"
        sys_inst = _NAMING_SYSTEM_INSTRUCTION_EN if is_en else _NAMING_SYSTEM_INSTRUCTION
        effective_batch = max(1, int(batch_size))
        sorted_existing = sorted({t for t in existing_titles if t})
        seen_titles = list(sorted_existing)
        result: dict[str, str] = {}
        use_cache = bool(db is not None and self.config.vision.enable_llm_decision_cache)
        model_tag = (self.config.vision.text_model or "").strip() or self.config.vision.model

        for start in range(0, len(cluster_briefs), effective_batch):
            chunk = cluster_briefs[start : start + effective_batch]
            chunk_json = json.dumps(chunk, ensure_ascii=False, indent=2, sort_keys=True)
            cache_key = hashlib.sha256(
                json.dumps(
                    {
                        "op": "name_clusters",
                        "lang": "en" if is_en else "tr",
                        "model": model_tag,
                        "existing": seen_titles,
                        "chunk": chunk,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ).encode("utf-8")
            ).hexdigest()

            parsed: ClusterNamingResponse | None = None
            if use_cache and db is not None:
                cached = db.get_llm_decision_cache(cache_key)
                if cached is not None:
                    try:
                        parsed = ClusterNamingResponse.model_validate(cached)
                    except Exception:
                        parsed = None

            if parsed is None:
                prompt = (
                    f"Existing Album Titles (do not duplicate): {json.dumps(seen_titles, ensure_ascii=False)}\n\n"
                    "Clusters to Name:\n"
                    f"{chunk_json}\n\n"
                    "Return thematic English umbrella album titles and `supporting_tags` mapped to each `cluster_id`."
                    if is_en
                    else f"Mevcut Albüm Başlıkları (Bunlarla çakışma): {json.dumps(seen_titles, ensure_ascii=False)}\n\n"
                    "Adlandırılacak Kümeler:\n"
                    f"{chunk_json}\n\n"
                    "Her küme için `cluster_id` ile eşleşen tematik Türkçe çatı albüm başlıklarını ve dayanak etiketlerini (`supporting_tags`) döndür."
                )
                t0 = time.monotonic()
                parsed = self._generate_structured_text(
                    prompt=prompt,
                    system_instruction=sys_inst,
                    response_schema=ClusterNamingResponse,
                    quota_label="Albüm İsimlendirme",
                )
                elapsed_ms = int(round((time.monotonic() - t0) * 1000.0))
                if db is not None:
                    db.log_api_usage(
                        phase="plan",
                        operation="name_clusters",
                        model_name=model_tag,
                        request_count=1,
                        item_count=len(chunk),
                        latency_ms=elapsed_ms,
                    )
                    if use_cache:
                        db.put_llm_decision_cache(
                            cache_key,
                            operation="name_clusters",
                            model_name=model_tag,
                            response_obj=parsed.model_dump(),
                        )
            elif db is not None:
                db.log_api_usage(
                    phase="plan",
                    operation="name_clusters_cache_hit",
                    model_name=model_tag,
                    request_count=0,
                    item_count=len(chunk),
                    saved_api_calls=1,
                )

            for p in parsed.proposals:
                result[p.cluster_id] = p.album_title
                self.last_naming_proposals[p.cluster_id] = p
                if p.album_title and p.album_title not in seen_titles:
                    seen_titles.append(p.album_title)

        return result

    def judge_borderline_matches(
        self,
        pairs: list[dict[str, Any]],
        *,
        batch_size: int = 25,
        db: Database | None = None,
    ) -> dict[str, tuple[bool, str]]:
        """Batch-verify borderline photo-to-album assignments via structured LLM judge + decision cache."""
        if not pairs:
            return {}

        effective_batch = max(1, int(batch_size))
        verdicts: dict[str, tuple[bool, str]] = {}

        is_en = (self.config.vision.language or "tr").strip().lower() == "en"
        sys_inst = _BORDERLINE_JUDGE_SYSTEM_INSTRUCTION_EN if is_en else _BORDERLINE_JUDGE_SYSTEM_INSTRUCTION
        use_cache = bool(db is not None and self.config.vision.enable_llm_decision_cache)
        model_tag = (self.config.vision.text_model or "").strip() or self.config.vision.model

        # Separate per-pair cache hits from uncached pairs to maximize incremental savings (60-85%)
        uncached_pairs: list[dict[str, Any]] = []
        pair_cache_keys: dict[str, str] = {}
        cache_hits = 0
        for p in pairs:
            pid = str(p.get("pair_id") or "")
            sig_payload = {k: v for k, v in p.items() if k != "pair_id"}
            ckey = hashlib.sha256(
                json.dumps(
                    {
                        "op": "judge_borderline",
                        "lang": "en" if is_en else "tr",
                        "model": model_tag,
                        "pair": sig_payload,
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ).encode("utf-8")
            ).hexdigest()
            pair_cache_keys[pid] = ckey
            if use_cache and db is not None:
                cached = db.get_llm_decision_cache(ckey)
                if cached is not None and "approved" in cached:
                    verdicts[pid] = (bool(cached["approved"]), str(cached.get("reason") or "").strip())
                    cache_hits += 1
                    continue
            uncached_pairs.append(p)

        if cache_hits and db is not None:
            db.log_api_usage(
                phase="plan",
                operation="judge_borderline_cache_hit",
                model_name=model_tag,
                request_count=0,
                item_count=cache_hits,
                saved_api_calls=1,
            )

        if not uncached_pairs:
            return verdicts

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            console=console,
        ) as progress:
            task_id = progress.add_task(
                "Sınırda eşleşmeler LLM ile doğrulanıyor...",
                total=len(uncached_pairs),
            )
            for idx in range(0, len(uncached_pairs), effective_batch):
                chunk = uncached_pairs[idx : idx + effective_batch]
                chunk_json = json.dumps(chunk, ensure_ascii=False, indent=2, sort_keys=True)
                prompt = (
                    f"Evaluate each borderline photo ↔ candidate album pair and return a verdict per `pair_id`:\n"
                    f"{chunk_json}"
                    if is_en
                    else f"Aşağıdaki sınırda kalmış fotoğraf ↔ aday albüm eşleşmelerini denetle ve her `pair_id` için karar ver:\n"
                    f"{chunk_json}"
                )
                t0 = time.monotonic()
                resp: BorderlineJudgeResponse = self._generate_structured_text(
                    prompt=prompt,
                    system_instruction=sys_inst,
                    response_schema=BorderlineJudgeResponse,
                    quota_label="Hakem LLM",
                )
                elapsed_ms = int(round((time.monotonic() - t0) * 1000.0))
                if db is not None:
                    db.log_api_usage(
                        phase="plan",
                        operation="judge_borderline",
                        model_name=model_tag,
                        request_count=1,
                        item_count=len(chunk),
                        latency_ms=elapsed_ms,
                    )
                for d in resp.decisions:
                    verdicts[d.pair_id] = (bool(d.approved), d.reason.strip())
                    if use_cache and db is not None and d.pair_id in pair_cache_keys:
                        db.put_llm_decision_cache(
                            pair_cache_keys[d.pair_id],
                            operation="judge_borderline",
                            model_name=model_tag,
                            response_obj={"approved": bool(d.approved), "reason": d.reason.strip()},
                        )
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


def _select_representative_summaries(
    member_rows: list[Any],
    *,
    vectors_by_key: dict[str, np.ndarray] | None = None,
    max_samples: int = 6,
    mmr_lambda: float = 0.65,
) -> list[str]:
    """Select medoid-anchored MMR (lambda=0.65) + temporally diverse visual summaries (K-027)."""
    if not member_rows:
        return []

    chosen_indices: list[int] = []
    seen_summaries: set[str] = set()

    def _add_idx(idx: int) -> bool:
        if idx in chosen_indices:
            return False
        summary = str(_row_get(member_rows[idx], "visual_summary") or "").strip()
        if not summary:
            return False
        norm_s = normalize_tr_key(summary)
        if norm_s in seen_summaries and len(chosen_indices) < len(member_rows):
            return False
        seen_summaries.add(norm_s)
        chosen_indices.append(idx)
        return True

    if vectors_by_key and len(member_rows) > 2:
        valid_pairs = [
            (idx, vectors_by_key[str(_row_get(r, "media_key") or "")])
            for idx, r in enumerate(member_rows)
            if str(_row_get(r, "media_key") or "") in vectors_by_key
            and str(_row_get(r, "visual_summary") or "").strip()
        ]
        if valid_pairs:
            mat = _l2_normalize_rows(np.stack([v for _, v in valid_pairs]).astype(np.float32))
            centroid = normalize_vector(np.mean(mat, axis=0))
            rel = mat @ centroid
            selected_pos: list[int] = []
            lam = max(0.0, min(1.0, float(mmr_lambda)))

            # Anchor on highest-relevance centroid medoid first
            first_pos = int(np.argmax(rel))
            if _add_idx(valid_pairs[first_pos][0]):
                selected_pos.append(first_pos)

            # Greedily add remaining MMR samples balancing relevance & diversity
            target_mmr = min(max_samples, len(valid_pairs))
            while len(chosen_indices) < target_mmr and len(selected_pos) < len(valid_pairs):
                best_pos: int | None = None
                best_score = -1e9
                sel_mat = mat[selected_pos]
                for pos in range(len(valid_pairs)):
                    if pos in selected_pos:
                        continue
                    orig_idx = valid_pairs[pos][0]
                    if orig_idx in chosen_indices:
                        continue
                    max_sim_to_selected = float(np.max(sel_mat @ mat[pos]))
                    mmr_score = lam * float(rel[pos]) - (1.0 - lam) * max_sim_to_selected
                    if mmr_score > best_score:
                        best_score = mmr_score
                        best_pos = pos
                if best_pos is None:
                    break
                selected_pos.append(best_pos)
                _add_idx(valid_pairs[best_pos][0])

    if len(chosen_indices) < max_samples:
        timed_order = sorted(
            range(len(member_rows)),
            key=lambda i: (
                _row_get(member_rows[i], "taken_at_ms") is None,
                int(_row_get(member_rows[i], "taken_at_ms") or 0),
                i,
            ),
        )
        if timed_order:
            for pick_pos in (0, len(timed_order) // 2, len(timed_order) - 1):
                if len(chosen_indices) >= max_samples:
                    break
                _add_idx(timed_order[pick_pos])

    for idx in range(len(member_rows)):
        if len(chosen_indices) >= max_samples:
            break
        _add_idx(idx)

    return [
        str(_row_get(member_rows[idx], "visual_summary") or "")
        for idx in chosen_indices[:max_samples]
    ]


_EVIDENCE_WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
_TITLE_STOPWORDS: frozenset[str] = frozenset(
    {
        # Turkish stopwords & generic glue words
        "ve",
        "ile",
        "için",
        "icin",
        "bir",
        "bu",
        "de",
        "da",
        "den",
        "dan",
        "anılar",
        "anıları",
        "anilari",
        "kareler",
        "kareleri",
        "fotoğraflar",
        "fotoğrafları",
        "albüm",
        "albümü",
        "koleksiyon",
        "koleksiyonu",
        "keşif",
        "keşifler",
        "keşifleri",
        "manzaralar",
        "manzaraları",
        "anlar",
        "anları",
        "günler",
        "günleri",
        "notlar",
        "notları",
        "gezisi",
        "gezileri",
        # English stopwords & generic glue words
        "and",
        "or",
        "of",
        "the",
        "in",
        "on",
        "at",
        "to",
        "for",
        "with",
        "from",
        "my",
        "our",
        "photos",
        "shots",
        "moments",
        "memories",
        "collection",
        "album",
        "views",
        "scenes",
        "walks",
        "highlights",
    }
)


def _extract_content_tokens(text: str) -> list[str]:
    """Extract normalized Turkish-safe content tokens (excluding short glue/stopwords)."""
    tokens: list[str] = []
    for raw in _EVIDENCE_WORD_RE.findall(text or ""):
        head = raw.split("'", 1)[0].split("’", 1)[0]
        tok = normalize_tr_key(head)
        if len(tok) >= 3 and tok not in _TITLE_STOPWORDS:
            tokens.append(tok)
    return tokens


def _tokens_evidence_match(title_tok: str, evidence_tokens: set[str]) -> bool:
    """Turkish-suffix-tolerant match between a normalized title token and evidence token set."""
    if title_tok in evidence_tokens:
        return True
    for alias in expand_toponym_aliases(title_tok):
        if alias in evidence_tokens:
            return True
    if len(title_tok) >= 4:
        for ev in evidence_tokens:
            if len(ev) < 4:
                continue
            prefix_len = min(len(title_tok), len(ev))
            if prefix_len >= 4 and (title_tok.startswith(ev[:4]) or ev.startswith(title_tok[:4])):
                # Require stronger overlap when words are longer to avoid collisions like portre/portekiz
                common = 0
                for a, b in zip(title_tok, ev, strict=False):
                    if a == b:
                        common += 1
                    else:
                        break
                min_needed = 4 if min(len(title_tok), len(ev)) <= 5 else 5
                if common >= min_needed:
                    return True
    return False


def attach_ctfidfs_to_briefs(
    briefs: list[dict[str, Any]],
    clusters_by_id: dict[str, list[Any]],
    *,
    top_k: int = 6,
) -> None:
    """
    Compute class-based TF-IDF (c-TF-IDF) across cluster briefs and attach `distinctive_tags`
    to each brief in place so the naming LLM focuses on cluster-specific descriptors (GO-003).
    """
    if not briefs:
        return

    cluster_term_counts: dict[str, Counter[str]] = {}
    display_by_norm: dict[str, str] = {}
    total_term_counts: Counter[str] = Counter()

    for brief in briefs:
        cid = str(brief.get("cluster_id") or "")
        members = clusters_by_id.get(cid, [])
        tf: Counter[str] = Counter()
        for r in members:
            for field in ("theme", "activity_label", "location_name", "geo_city"):
                val = strip_date_tokens(str(_row_get(r, field) or "")).strip()
                if val:
                    nk = normalize_tr_key(val)
                    if len(nk) >= 3 and nk not in _TITLE_STOPWORDS:
                        tf[nk] += 1
                        display_by_norm.setdefault(nk, val)
            try:
                for t in json.loads(_row_get(r, "tags_json") or "[]"):
                    ct = strip_date_tokens(str(t)).strip()
                    if ct:
                        nk = normalize_tr_key(ct)
                        if len(nk) >= 3 and nk not in _TITLE_STOPWORDS:
                            tf[nk] += 1
                            display_by_norm.setdefault(nk, ct)
            except Exception:
                pass
        # Fallback to brief fields if members had sparse raw columns
        if not tf:
            for list_field in ("top_tags", "top_themes", "dominant_activities", "top_locations"):
                for item in brief.get(list_field) or ():
                    ct = strip_date_tokens(str(item)).strip()
                    nk = normalize_tr_key(ct)
                    if len(nk) >= 3 and nk not in _TITLE_STOPWORDS:
                        tf[nk] += 1
                        display_by_norm.setdefault(nk, ct)
        cluster_term_counts[cid] = tf
        total_term_counts.update(tf)

    avg_words = (
        sum(sum(c.values()) for c in cluster_term_counts.values()) / max(1, len(cluster_term_counts))
    )
    avg_words = max(1.0, avg_words)

    for brief in briefs:
        cid = str(brief.get("cluster_id") or "")
        tf = cluster_term_counts.get(cid, Counter())
        scored: list[tuple[float, str]] = []
        for term_norm, freq in tf.items():
            global_freq = max(1, total_term_counts[term_norm])
            score = float(freq) * math.log(1.0 + avg_words / float(global_freq))
            scored.append((score, display_by_norm.get(term_norm, term_norm)))
        scored.sort(key=lambda x: (-x[0], x[1]))
        if scored:
            brief["distinctive_tags"] = [label for _, label in scored[:top_k]]


def build_grounded_fallback_title(
    brief: dict[str, Any],
    *,
    archetype: str | None = None,
    arch_meta: dict[str, Any] | None = None,
    language: str = "tr",
) -> str:
    """Build a deterministic, date-free, evidence-grounded album title from cluster metadata."""
    is_en = (language or "tr").strip().lower() == "en"
    meta = arch_meta or {}
    city = strip_date_tokens(str(meta.get("dominant_trip_city") or "")).strip()
    if archetype == "travel_destination" and city:
        candidate = f"{city} Exploration" if is_en else f"{city} Keşifleri"
        ok, _ = validate_album_title_quality(candidate, language=language)
        if ok:
            return candidate

    candidate_sources: list[str] = []
    for key in (
        "top_suggested_albums",
        "dominant_activities",
        "distinctive_tags",
        "top_locations",
        "top_themes",
        "top_tags",
    ):
        for val in brief.get(key) or ():
            s = strip_date_tokens(str(val)).strip()
            if s:
                candidate_sources.append(s)

    for raw in candidate_sources:
        cleaned = sanitize_thematic_title(raw, "", language=language)
        ok, _ = validate_album_title_quality(cleaned, language=language)
        if ok:
            return cleaned

    distinctive = [strip_date_tokens(str(t)).strip() for t in (brief.get("distinctive_tags") or []) if str(t).strip()]
    if len(distinctive) >= 2:
        combo = f"{distinctive[0]} & {distinctive[1]}" if is_en else f"{distinctive[0]} ve {distinctive[1]}"
        cleaned = sanitize_thematic_title(combo, "", language=language)
        ok, _ = validate_album_title_quality(cleaned, language=language)
        if ok:
            return cleaned

    return "Curated Moments" if is_en else "Seçilmiş Anlar"


def verify_cluster_title_faithfulness(
    proposed_title: str,
    member_rows: list[Any],
    brief: dict[str, Any],
    *,
    supporting_tags: list[str] | None = None,
    archetype: str | None = None,
    arch_meta: dict[str, Any] | None = None,
    known_toponyms: frozenset[str] | set[str] | None = None,
    language: str = "tr",
    min_toponym_ratio: float = 0.20,
) -> tuple[bool, str | None]:
    """
    Deterministic evidence-based title faithfulness gate (GO-001, GO-004, GO-005).

    Rejects:
    1. Date/period violations, generic catch-all titles, or invalid length (`validate_album_title_quality`).
    2. Hallucinated/ungrounded geographic toponyms lacking >= `min_toponym_ratio` cluster evidence.
    3. Titles whose content tokens have zero overlap with the cluster's textual/tag/geo evidence pool.
    """
    ok, quality_reason = validate_album_title_quality(proposed_title, language=language)
    if not ok:
        return False, quality_reason

    geo_counts: Counter[str] = Counter()
    evidence_tokens: set[str] = set()
    meta = arch_meta or {}

    for meta_key in ("dominant_trip_city", "dominant_trip_country"):
        dom_geo = str(meta.get(meta_key) or "").strip()
        if dom_geo:
            for tok in _extract_content_tokens(dom_geo):
                evidence_tokens.add(tok)
                for alias in expand_toponym_aliases(tok):
                    geo_counts[alias] = max(geo_counts[alias], len(member_rows))
            for alias in expand_toponym_aliases(dom_geo):
                geo_counts[alias] = max(geo_counts[alias], len(member_rows))

    for r in member_rows:
        member_geo_keys: set[str] = set()
        for gfield in ("geo_city", "geo_country_name", "location_name"):
            gval = str(_row_get(r, gfield) or "").strip()
            if gval:
                for alias in expand_toponym_aliases(gval):
                    member_geo_keys.add(alias)
                for tok in _extract_content_tokens(gval):
                    evidence_tokens.add(tok)
                    for alias in expand_toponym_aliases(tok):
                        member_geo_keys.add(alias)
        for gk in member_geo_keys:
            geo_counts[gk] += 1

        for tfield in ("theme", "suggested_album", "visual_summary", "activity_label", "primary_domain"):
            tval = str(_row_get(r, tfield) or "")
            if tval:
                evidence_tokens.update(_extract_content_tokens(tval))
        try:
            for tag in json.loads(_row_get(r, "tags_json") or "[]"):
                evidence_tokens.update(_extract_content_tokens(str(tag)))
        except Exception:
            pass

    for bfield in ("top_themes", "top_suggested_albums", "top_tags", "top_locations", "distinctive_tags", "dominant_activities"):
        for val in brief.get(bfield) or ():
            evidence_tokens.update(_extract_content_tokens(str(val)))

    # Toponym hallucination shield (GO-004)
    active_toponyms = known_toponyms if known_toponyms is not None else _DEFAULT_KNOWN_TOPONYM_KEYS
    ungrounded_places = detect_ungrounded_toponyms(
        proposed_title,
        dict(geo_counts),
        max(1, len(member_rows)),
        active_toponyms,
        min_ratio=min_toponym_ratio,
        alias_expander=expand_toponym_aliases,
    )
    if ungrounded_places:
        return (
            False,
            f"Kanıtsız yer/şehir adı tespit edildi ({', '.join(ungrounded_places)})",
        )

    # Evidence-token grounding check (GO-001)
    title_tokens = _extract_content_tokens(proposed_title)
    if title_tokens and len(evidence_tokens) >= 3:
        matched_title = any(_tokens_evidence_match(tok, evidence_tokens) for tok in title_tokens)
        matched_support = False
        if supporting_tags:
            for st in supporting_tags:
                st_tokens = _extract_content_tokens(str(st))
                if st_tokens and any(_tokens_evidence_match(tok, evidence_tokens) for tok in st_tokens):
                    matched_support = True
                    break
        if not matched_title and not matched_support:
            return (
                False,
                f"Önerilen başlık küme kanıtlarıyla örtüşmüyor: '{proposed_title}'",
            )

    return True, None


def select_album_cover(
    member_rows: list[Any],
    *,
    vectors_by_key: dict[str, np.ndarray] | None = None,
) -> str | None:
    """
    Select the best album cover photo media_key based on favorite status, camera provenance,
    sharpness, balanced landscape aspect ratio, non-video preference, and centroid centrality (WP-3.4).
    """
    if not member_rows:
        return None
    centroid: np.ndarray | None = None
    if vectors_by_key:
        vecs = [
            vectors_by_key[str(_row_get(r, "media_key") or "")]
            for r in member_rows
            if str(_row_get(r, "media_key") or "") in vectors_by_key
        ]
        if vecs:
            centroid = normalize_vector(np.mean(np.stack(vecs), axis=0))

    sharp_vals = [
        float(_row_get(r, "sharpness_score"))
        for r in member_rows
        if _row_get(r, "sharpness_score") is not None
    ]
    max_sharp = max(sharp_vals) if sharp_vals else 0.0

    best_key: str | None = None
    best_score = -1e9
    for r in member_rows:
        mk = str(_row_get(r, "media_key") or "")
        if not mk:
            continue
        score = 0.0
        if not _row_get(r, "is_video"):
            score += 1.0
        if _row_get(r, "is_favorite"):
            score += 1.5
        src = str(_row_get(r, "source_hint") or "").strip().lower()
        if src in {"camera", "live_camera", "camera_original"}:
            score += 0.8
        sh = _row_get(r, "sharpness_score")
        if sh is not None and max_sharp > 0:
            score += 0.8 * min(1.0, max(0.0, float(sh) / max_sharp))
        w = _row_get(r, "res_width")
        h = _row_get(r, "res_height")
        if w and h and int(h) > 0:
            ratio = float(w) / float(h)
            if 1.15 <= ratio <= 1.95:
                score += 0.6
        if centroid is not None and vectors_by_key and mk in vectors_by_key:
            score += 0.8 * max(0.0, float(np.dot(vectors_by_key[mk], centroid)))
        if score > best_score:
            best_score = score
            best_key = mk
    return best_key


def _build_cluster_brief(
    cluster_id: str,
    member_rows: list[Any],
    *,
    archetype: str | None = None,
    arch_meta: dict[str, Any] | None = None,
    people_map: dict[str, list[dict[str, Any]]] | None = None,
    vectors_by_key: dict[str, np.ndarray] | None = None,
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
        "sample_summaries": _select_representative_summaries(
            member_rows,
            vectors_by_key=vectors_by_key,
            max_samples=6,
        ),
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


def _is_cached_embedding_compatible(
    vec: np.ndarray,
    *,
    stored_model: str | None,
    stored_dim: int | None,
    eff_provider: str,
    eff_model: str,
    expected_dim: int | None = None,
) -> bool:
    """Validate whether a SQLite-cached embedding matches the active provider/model and its stored dim.

    When ``expected_dim`` is set (e.g. ``vision.embedding_output_dim`` for Gemini), cached vectors of a
    different dimension are rejected so they get re-embedded instead of silently mixing vector spaces.
    """
    actual_dim = int(vec.shape[0])
    if actual_dim <= 0:
        return False
    if stored_dim is not None and int(stored_dim) != actual_dim:
        return False
    if expected_dim is not None and int(expected_dim) != actual_dim:
        return False
    if stored_model is None:
        return eff_provider == "gemini"
    return str(stored_model) == eff_model


def run_plan(
    config: AppConfig,
    *,
    min_album_size: int | None = None,
    merge_min_similarity: float | None = None,
    skip_in_albums: bool | None = None,
    skip_videos: bool | None = None,
    embedding_provider: str | None = None,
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
    effective_skip_videos = (
        config.vision.skip_videos if skip_videos is None else skip_videos
    )
    local_vision = config.vision.provider != "gemini"
    if local_vision and embedding_provider is None and config.vision.embedding_provider == "gemini":
        embedding_provider = "local_tfidf"
    eff_provider, eff_emb_model, eff_expected_dim = resolve_effective_embedding_spec(
        config, embedding_provider=embedding_provider
    )
    effective_abtt = (
        config.clustering.enable_abtt_csls if enable_abtt_csls is None else enable_abtt_csls
    )
    effective_judge = not local_vision and (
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
    generated_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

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
            skip_in_albums=effective_skip_in_albums,
            skip_videos=effective_skip_videos,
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
            atomic_write_text(target_plan_path, doc.model_dump_json(indent=2), encoding="utf-8")
            console.print("[yellow]Planlanacak analiz edilmiş fotoğraf bulunamadı. Önce `analyze` çalıştırın.[/yellow]")
            return doc

        # Lazily instantiate GeminiPlannerService only if embeddings or cluster naming are needed
        service: GeminiPlannerService | None = None

        def _get_service() -> GeminiPlannerService:
            nonlocal service
            if service is None:
                service = GeminiPlannerService(config, genai_client=genai_client)
            return service

        def _embed_batch(texts: list[str], *, batch_size: int) -> list[np.ndarray]:
            if eff_provider == "ollama":
                return embed_texts_ollama(
                    texts,
                    base_url=config.vision.ollama_base_url,
                    model=config.vision.ollama_embedding_model,
                    batch_size=batch_size,
                )
            return _get_service().embed_texts(texts, batch_size=batch_size)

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
        album_texts_by_key: dict[str, list[str]] = {}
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
            texts = _parse_album_enrichment_texts(title, alb["description_enriched"])
            album_texts_by_key[akey] = texts
            if eff_provider != "local_tfidf" and alb["centroid_blob"]:
                vec = normalize_vector(unpack_vector(alb["centroid_blob"]))
                stored_m = _row_get(alb, "embedding_model")
                stored_d = _row_get(alb, "embedding_dim")
                if _is_cached_embedding_compatible(
                    vec,
                    stored_model=stored_m,
                    stored_dim=stored_d,
                    eff_provider=eff_provider,
                    eff_model=eff_emb_model,
                    expected_dim=eff_expected_dim,
                ):
                    album_centroids[akey] = vec
                elif can_mrl_slice(
                    vec,
                    stored_model=stored_m,
                    eff_provider=eff_provider,
                    eff_model=eff_emb_model,
                    expected_dim=eff_expected_dim,
                ):
                    sliced = slice_mrl_vector(vec, int(eff_expected_dim or 0))
                    if sliced is not None:
                        album_centroids[akey] = sliced
                        db.update_album_centroid(
                            akey,
                            pack_vector(sliced),
                            embedding_model=eff_emb_model,
                            embedding_dim=int(sliced.shape[0]),
                        )
                    else:
                        albums_needing_embed.append((akey, texts))
                else:
                    albums_needing_embed.append((akey, texts))
            elif eff_provider != "local_tfidf":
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
                embed_batch_limit = 100 if eff_provider == "gemini" else 32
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

                        flat_vecs = _embed_batch(flat_texts, batch_size=embed_batch_limit)
                        for akey, start, end in slices:
                            centroid = normalize_vector(np.mean(np.stack(flat_vecs[start:end]), axis=0))
                            album_centroids[akey] = centroid
                            db.update_album_centroid(
                                akey,
                                pack_vector(centroid),
                                embedding_model=eff_emb_model,
                                embedding_dim=int(centroid.shape[0]),
                            )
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
        mrl_sliced_photo_updates: list[tuple[bytes, str]] = []
        for row in non_noise_rows:
            p_labels = [
                str(e["label"])
                for e in people_map.get(str(_row_get(row, "dedup_key") or ""), [])
                if e.get("label")
            ]
            sem_text = _build_photo_semantic_text(row, people_labels=p_labels)
            semantic_text_by_key[row["media_key"]] = sem_text
            if eff_provider != "local_tfidf" and row["embedding_blob"]:
                vec = normalize_vector(unpack_vector(row["embedding_blob"]))
                stored_m = _row_get(row, "embedding_model")
                stored_d = _row_get(row, "embedding_dim")
                if _is_cached_embedding_compatible(
                    vec,
                    stored_model=stored_m,
                    stored_dim=stored_d,
                    eff_provider=eff_provider,
                    eff_model=eff_emb_model,
                    expected_dim=eff_expected_dim,
                ):
                    photo_vectors[row["media_key"]] = vec
                    known_vec_by_text.setdefault(sem_text, vec)
                elif can_mrl_slice(
                    vec,
                    stored_model=stored_m,
                    eff_provider=eff_provider,
                    eff_model=eff_emb_model,
                    expected_dim=eff_expected_dim,
                ):
                    sliced = slice_mrl_vector(vec, int(eff_expected_dim or 0))
                    if sliced is not None:
                        photo_vectors[row["media_key"]] = sliced
                        known_vec_by_text.setdefault(sem_text, sliced)
                        mrl_sliced_photo_updates.append((pack_vector(sliced), row["media_key"]))

        if mrl_sliced_photo_updates and eff_expected_dim is not None:
            db.update_photo_embeddings_batch(
                mrl_sliced_photo_updates,
                embedding_model=eff_emb_model,
                embedding_dim=int(eff_expected_dim),
            )

        if eff_provider == "local_tfidf":
            corpus_texts: list[str] = []
            album_slice_map: list[tuple[str, int, int]] = []
            for akey, texts in album_texts_by_key.items():
                if not texts:
                    continue
                start = len(corpus_texts)
                corpus_texts.extend(texts)
                album_slice_map.append((akey, start, len(corpus_texts)))
            photo_keys_by_text: dict[str, list[str]] = {}
            for row in non_noise_rows:
                mkey = row["media_key"]
                photo_keys_by_text.setdefault(semantic_text_by_key[mkey], []).append(mkey)
            photo_text_order = list(photo_keys_by_text.keys())
            photo_start = len(corpus_texts)
            corpus_texts.extend(photo_text_order)
            if corpus_texts:
                local_vecs = fit_transform_local_tfidf(corpus_texts)
                for akey, start, end in album_slice_map:
                    album_centroids[akey] = normalize_vector(
                        np.mean(np.stack(local_vecs[start:end]), axis=0)
                    )
                for offset, sem_txt in enumerate(photo_text_order):
                    pvec = local_vecs[photo_start + offset]
                    for mkey in photo_keys_by_text[sem_txt]:
                        photo_vectors[mkey] = pvec
        else:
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
                first_reused_dim = int(unpack_vector(reused_blob_updates[0][0]).shape[0])
                db.update_photo_embeddings_batch(
                    reused_blob_updates,
                    embedding_model=eff_emb_model,
                    embedding_dim=first_reused_dim,
                )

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
                    embed_batch_limit = 100 if eff_provider == "gemini" else 32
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
                            vecs = _embed_batch(
                                [txt for txt, _ in chunk],
                                batch_size=embed_batch_limit,
                            )
                            blob_updates: list[tuple[bytes, str]] = []
                            chunk_photo_count = 0
                            chunk_dim = int(vecs[0].shape[0]) if vecs else None
                            for (_txt, mkeys), vec in zip(chunk, vecs, strict=True):
                                packed = pack_vector(vec)
                                for mkey in mkeys:
                                    photo_vectors[mkey] = vec
                                    blob_updates.append((packed, mkey))
                                    chunk_photo_count += 1
                            db.update_photo_embeddings_batch(
                                blob_updates,
                                embedding_model=eff_emb_model,
                                embedding_dim=chunk_dim,
                            )
                            db.log_api_usage(
                                phase="plan",
                                operation="embed_photos",
                                model_name=eff_emb_model,
                                request_count=1,
                                item_count=len(chunk),
                            )
                            progress.advance(task_id, advance=chunk_photo_count)

            # Reconcile mixed dimensions across cached albums/photos if legacy dims differ
            all_dims = [int(v.shape[0]) for v in album_centroids.values()] + [
                int(v.shape[0]) for v in photo_vectors.values()
            ]
            if len(set(all_dims)) > 1:
                dominant_dim = Counter(all_dims).most_common(1)[0][0]
                stale_albums = [
                    (akey, album_texts_by_key[akey])
                    for akey, vec in list(album_centroids.items())
                    if int(vec.shape[0]) != dominant_dim
                ]
                for akey, _ in stale_albums:
                    album_centroids.pop(akey, None)
                stale_photo_rows = [
                    row for row in non_noise_rows
                    if row["media_key"] in photo_vectors
                    and int(photo_vectors[row["media_key"]].shape[0]) != dominant_dim
                ]
                for row in stale_photo_rows:
                    photo_vectors.pop(row["media_key"], None)
                if only_cached_embeddings:
                    non_noise_rows = [r for r in non_noise_rows if r["media_key"] in photo_vectors]
                else:
                    if stale_albums:
                        for akey, texts in stale_albums:
                            vecs = _embed_batch(texts, batch_size=40)
                            centroid = normalize_vector(np.mean(np.stack(vecs), axis=0))
                            album_centroids[akey] = centroid
                            db.update_album_centroid(
                                akey,
                                pack_vector(centroid),
                                embedding_model=eff_emb_model,
                                embedding_dim=int(centroid.shape[0]),
                            )
                    if stale_photo_rows:
                        re_texts = [semantic_text_by_key[r["media_key"]] for r in stale_photo_rows]
                        re_vecs = _embed_batch(re_texts, batch_size=40)
                        re_updates: list[tuple[bytes, str]] = []
                        for row, vec in zip(stale_photo_rows, re_vecs, strict=True):
                            mkey = row["media_key"]
                            photo_vectors[mkey] = vec
                            re_updates.append((pack_vector(vec), mkey))
                        db.update_photo_embeddings_batch(
                            re_updates,
                            embedding_model=eff_emb_model,
                            embedding_dim=int(re_vecs[0].shape[0]),
                        )

        # --- Stage 2: Priority matching to existing owned albums (ABTT + CSLS + Rocchio/Tip-Adapter + LLM Judge) ---
        preferred_by_media, rejected_titles_by_media, excluded_media_keys = (
            db.get_user_feedback_maps()
        )
        prev_pending_assignments = db.get_previous_pending_assignments()
        hysteresis_margin = max(0.0, float(config.clustering.hysteresis_csls_margin))
        top2_margin_min = max(0.0, float(config.clustering.csls_top2_margin_min))

        # Apply Damped Rocchio refinement to album prototypes from user_feedback (zero LLM calls)
        if config.clustering.enable_rocchio_tip_feedback and album_centroids and (
            preferred_by_media or rejected_titles_by_media
        ):
            # TF-IDF bases change on every fit. Only stable models may reuse
            # completed photos as examples, never as new plan actions.
            examples = dict(photo_vectors)
            if eff_provider != "local_tfidf":
                dim = len(next(iter(album_centroids.values())))
                for mk, blob in db.organized_feedback_vectors(eff_emb_model, dim).items():
                    vec = unpack_vector(blob)
                    if mk in preferred_by_media and np.isfinite(vec).all() and np.linalg.norm(vec) > 0:
                        examples.setdefault(mk, normalize_vector(vec))
            pos_vecs_by_album: dict[str, list[np.ndarray]] = {}
            neg_vecs_by_album: dict[str, list[np.ndarray]] = {}
            for fb_mk, (fb_akey, fb_title) in preferred_by_media.items():
                if fb_mk not in examples:
                    continue
                target_k = album_key_by_title_lower.get(fb_title.lower()) or (
                    fb_akey if fb_akey in album_centroids else None
                )
                if target_k is not None:
                    pos_vecs_by_album.setdefault(_resolve_canonical_album_key(target_k), []).append(
                        examples[fb_mk]
                    )
            for fb_mk, rej_titles in rejected_titles_by_media.items():
                if fb_mk not in examples:
                    continue
                for rt in rej_titles:
                    rk = album_key_by_title_lower.get(rt.lower())
                    if rk is not None:
                        neg_vecs_by_album.setdefault(_resolve_canonical_album_key(rk), []).append(
                            examples[fb_mk]
                        )
            if pos_vecs_by_album or neg_vecs_by_album:
                album_centroids = apply_damped_rocchio_feedback(
                    album_centroids,
                    positive_vecs_by_album=pos_vecs_by_album,
                    negative_vecs_by_album=neg_vecs_by_album,
                )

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
                    n_p = pa_abtt_sims.shape[0]
                    kp = resolve_adaptive_csls_k_photos(n_p, config.clustering.csls_k_photos)
                    if kp >= n_p:
                        csls_r_p = pa_abtt_sims.mean(axis=0)
                    else:
                        csls_r_p = np.partition(pa_abtt_sims, n_p - kp, axis=0)[-kp:, :].mean(axis=0)
                    csls_matrix = compute_csls(
                        pa_abtt_sims,
                        k_albums=config.clustering.csls_k_albums,
                        k_photos=config.clustering.csls_k_photos,
                    )
                    # Add Tip-Adapter affinity residual from user_feedback positive exemplars
                    if config.clustering.enable_rocchio_tip_feedback and preferred_by_media:
                        sup_vecs: list[np.ndarray] = []
                        sup_aidxs: list[int] = []
                        for fb_mk, (fb_akey, fb_title) in preferred_by_media.items():
                            if fb_mk not in photo_abtt_vectors:
                                continue
                            tk = album_key_by_title_lower.get(fb_title.lower()) or (
                                fb_akey if fb_akey in album_idx_by_key else None
                            )
                            if tk is not None:
                                res_k = _resolve_canonical_album_key(tk)
                                if res_k in album_idx_by_key:
                                    sup_vecs.append(photo_abtt_vectors[fb_mk])
                                    sup_aidxs.append(album_idx_by_key[res_k])
                        if sup_vecs:
                            csls_matrix = csls_matrix + compute_tip_adapter_residual(
                                p_abtt_mat,
                                support_vecs=np.stack(sup_vecs),
                                support_album_indices=sup_aidxs,
                                n_albums=len(album_keys_ordered),
                            )

        borderline_candidates: list[tuple[str, Any, str, float, float]] = []
        for row_idx, row in enumerate(non_noise_rows):
            mkey = row["media_key"]
            if mkey in excluded_media_keys:
                actions.append(
                    PlanActionItem(
                        media_key=mkey,
                        dedup_key=row["dedup_key"],
                        action_type="skip",
                        reason="Önceki kullanıcı tercihiyle hariç tutuldu",
                    )
                )
                continue
            if mkey in preferred_by_media:
                pref_key, pref_title = preferred_by_media[mkey]
                canon_pref_key = album_key_by_title_lower.get(pref_title.lower()) or (
                    pref_key if pref_key in album_title_by_key else None
                )
                if canon_pref_key is not None:
                    resolved_pref_key = _resolve_canonical_album_key(canon_pref_key)
                    actions.append(
                        PlanActionItem(
                            media_key=mkey,
                            dedup_key=row["dedup_key"],
                            action_type="add_to_existing",
                            target_album_title=album_title_by_key[resolved_pref_key],
                            target_album_key=resolved_pref_key,
                            similarity_score=1.0,
                            reason="Önceki kullanıcı tercihine göre atandı",
                        )
                    )
                    continue
                ok_pref, _ = validate_thematic_album_title(pref_title)
                if ok_pref:
                    actions.append(
                        PlanActionItem(
                            media_key=mkey,
                            dedup_key=row["dedup_key"],
                            action_type="create_and_add",
                            target_album_title=pref_title,
                            target_album_key=None,
                            similarity_score=1.0,
                            reason="Önceki kullanıcı tercihine göre atandı",
                        )
                    )
                    continue

            pvec = photo_vectors[mkey]
            matched_key: str | None = None
            matched_sim: float = 0.0
            match_reason = "Mevcut albüm centroid eşleşmesi"
            queued_borderline = False
            score_breakdown: dict[str, float] = {}
            top3_candidates: list[dict[str, Any]] = []
            rejected_titles = rejected_titles_by_media.get(mkey, set())

            def _is_rejected_album(akey_cand: str, _rej: set[str] = rejected_titles) -> bool:
                return album_title_by_key.get(akey_cand, "").strip().lower() in _rej

            if album_matrix is not None and len(album_keys_ordered) > 0:
                raw_sims = album_matrix @ pvec
                # Build Top-3 candidate albums for HITL quick-picker popover (GO-041)
                rank_scores = csls_matrix[row_idx] if (abtt_active and csls_matrix is not None) else raw_sims
                top_order = np.argsort(-rank_scores)
                seen_cand_titles: set[str] = set()
                for cand_i in top_order:
                    ck = _resolve_canonical_album_key(album_keys_ordered[int(cand_i)])
                    if _is_rejected_album(ck):
                        continue
                    ctitle = album_title_by_key.get(ck, "").strip()
                    if not ctitle or ctitle.lower() in seen_cand_titles:
                        continue
                    seen_cand_titles.add(ctitle.lower())
                    top3_candidates.append(
                        {
                            "title": ctitle,
                            "album_key": ck,
                            "score": round(float(raw_sims[int(cand_i)]), 4),
                        }
                    )
                    if len(top3_candidates) >= 3:
                        break
                v_conf = _row_get(row, "confidence")
                if v_conf is not None:
                    score_breakdown["vision_confidence"] = round(float(v_conf), 4)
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
                    second_csls = (
                        float(np.partition(csls_row, -2)[-2])
                        if len(csls_row) >= 2
                        else -1e9
                    )
                    top2_margin = best_csls - second_csls

                    # Inter-plan hysteresis stability: avoid oscillating borderline assignments across weekly runs
                    prev_entry = prev_pending_assignments.get(mkey)
                    if (
                        hysteresis_margin > 0.0
                        and prev_entry is not None
                        and prev_entry[1] is not None
                    ):
                        prev_akey = _resolve_canonical_album_key(prev_entry[1])
                        prev_idx = album_idx_by_key.get(prev_akey)
                        if (
                            prev_idx is not None
                            and prev_akey != best_key
                            and not _is_rejected_album(prev_akey)
                        ):
                            prev_csls = float(csls_row[prev_idx])
                            prev_raw = float(raw_sims[prev_idx])
                            if (
                                (best_csls - prev_csls) < hysteresis_margin
                                and prev_csls >= config.clustering.csls_auto_match_threshold - hysteresis_margin
                                and prev_raw >= effective_merge_min_sim - 0.02
                            ):
                                best_idx = prev_idx
                                best_key = prev_akey
                                best_csls = prev_csls
                                best_raw = prev_raw

                    if (
                        vision_idx is not None
                        and not _is_rejected_album(str(vision_key))
                        and float(csls_row[vision_idx]) >= config.clustering.csls_vision_confirm_threshold
                        and float(raw_sims[vision_idx]) >= effective_merge_min_sim
                    ):
                        matched_key = vision_key
                        matched_sim = float(raw_sims[vision_idx])
                        match_reason = "Mevcut albüm eşleşmesi (Vision + ABTT+CSLS)"
                    elif (
                        not _is_rejected_album(best_key)
                        and best_csls >= config.clustering.csls_auto_match_threshold
                        and best_raw >= effective_merge_min_sim
                        and (
                            not effective_judge
                            or top2_margin >= top2_margin_min
                            or best_csls >= config.clustering.csls_auto_match_threshold + 0.12
                        )
                    ):
                        matched_key = best_key
                        matched_sim = best_raw
                        match_reason = "Mevcut albüm eşleşmesi (ABTT+CSLS yüksek güven)"
                    elif effective_judge:
                        if (
                            vision_idx is not None
                            and not _is_rejected_album(str(vision_key))
                            and float(csls_row[vision_idx]) >= 0.0
                            and float(raw_sims[vision_idx]) >= effective_merge_min_sim - 0.02
                        ):
                            cand_key = _resolve_canonical_album_key(str(vision_key))
                            if not _is_rejected_album(cand_key):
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
                            not _is_rejected_album(best_key)
                            and best_csls >= config.clustering.csls_borderline_threshold
                            and best_raw >= effective_merge_min_sim - 0.02
                        ):
                            cand_key = _resolve_canonical_album_key(best_key)
                            if not _is_rejected_album(cand_key):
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

                    if (
                        vision_idx is not None
                        and not _is_rejected_album(str(vision_key))
                        and float(raw_sims[vision_idx]) >= effective_merge_min_sim
                    ):
                        matched_key = vision_key
                        matched_sim = float(raw_sims[vision_idx])
                        match_reason = "Mevcut albüm centroid eşleşmesi"
                    elif not _is_rejected_album(best_key) and best_sim >= effective_existing_min_sim:
                        matched_key = best_key
                        matched_sim = best_sim
                        match_reason = "Mevcut albüm centroid eşleşmesi"
                    elif (
                        effective_judge
                        and not _is_rejected_album(best_key)
                        and effective_merge_min_sim <= best_sim < effective_existing_min_sim
                    ):
                        cand_key = _resolve_canonical_album_key(best_key)
                        if not _is_rejected_album(cand_key):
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
                if _is_rejected_album(matched_key):
                    unmatched_rows.append(row)
                    continue
                score_breakdown["raw_cosine"] = round(float(matched_sim), 4)
                if abtt_active and csls_matrix is not None and matched_key in album_idx_by_key:
                    score_breakdown["csls"] = round(
                        float(csls_matrix[row_idx, album_idx_by_key[matched_key]]), 4
                    )
                actions.append(
                    PlanActionItem(
                        media_key=mkey,
                        dedup_key=row["dedup_key"],
                        action_type="add_to_existing",
                        target_album_title=album_title_by_key[matched_key],
                        target_album_key=matched_key,
                        similarity_score=round(matched_sim, 4),
                        reason=match_reason,
                        score_breakdown=score_breakdown,
                        candidate_albums=top3_candidates,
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
                db=db,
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
                if len(unmatched_rows) > config.clustering.sparse_clustering_threshold:
                    labels = cluster_large_scale_vectors(
                        unmatched_mat,
                        unmatched_rows,
                        algorithm=effective_algorithm,
                        distance_threshold=distance_threshold,
                        hdbscan_min_cluster_size=config.clustering.hdbscan_min_cluster_size,
                        hdbscan_min_samples=config.clustering.hdbscan_min_samples,
                        moment_id_by_media=moment_id_by_media,
                        trip_id_by_media=trip_id_by_media,
                        people_sets_by_media=people_sets_by_media,
                        moment_boost=config.clustering.multiview_moment_boost,
                        trip_boost=config.clustering.multiview_trip_boost,
                        people_boost=config.clustering.multiview_people_boost,
                        enable_cannot_link_trips=config.clustering.enable_cannot_link_trips,
                        sparse_threshold=config.clustering.sparse_clustering_threshold,
                    )
                else:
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

            def _cluster_min_size_for(arch: str, cluster_members: list[Any] | None = None) -> int:
                if not config.clustering.enable_archetype_sizing:
                    return effective_min_album_size
                if arch == "travel_destination":
                    return min(effective_min_album_size, config.clustering.min_trip_album_size)
                if arch == "event_celebration":
                    return min(effective_min_album_size, config.clustering.min_event_album_size)
                if arch == "people_pets":
                    return min(effective_min_album_size, config.clustering.min_people_album_size)
                # Tail-aware dynamic min size (GO-006): tightly cohesive, domain/activity-uniform ongoing themes
                tail_min = min(effective_min_album_size, config.clustering.tail_aware_min_album_size)
                if (
                    cluster_members
                    and tail_min < effective_min_album_size
                    and len(cluster_members) >= tail_min
                ):
                    c_mat = np.stack([stage3_vectors[r["media_key"]] for r in cluster_members])
                    c_cent = normalize_vector(np.mean(c_mat, axis=0))
                    c_coh = float(np.mean(c_mat @ c_cent))
                    dom_counts = Counter(
                        str(_row_get(r, "primary_domain") or "").strip().lower()
                        for r in cluster_members
                        if str(_row_get(r, "primary_domain") or "").strip().lower() not in {"", "other"}
                    )
                    act_counts = Counter(
                        normalize_tr_key(str(_row_get(r, "activity_label") or ""))
                        for r in cluster_members
                        if str(_row_get(r, "activity_label") or "").strip()
                    )
                    dom_share = (dom_counts.most_common(1)[0][1] / len(cluster_members)) if dom_counts else 0.0
                    act_share = (act_counts.most_common(1)[0][1] / len(cluster_members)) if act_counts else 0.0
                    if (
                        c_coh >= min_cohesion + config.clustering.tail_aware_cohesion_bonus
                        and (dom_share >= 0.70 or act_share >= 0.70)
                    ):
                        return tail_min
                return effective_min_album_size

            adaptive = config.clustering.adaptive_cluster_thresholds
            target_cuts: dict[str, float] = {}
            large_idx = 1
            micro_idx = 1
            for _, members in sorted(raw_clusters.items(), key=lambda kv: (-len(kv[1]), kv[0])):
                arch, arch_meta = infer_cluster_archetype(
                    members,
                    people_map=people_map,
                    trip_id_by_media=trip_id_by_media,
                    moment_id_by_media=moment_id_by_media,
                )
                cluster_min_size = _cluster_min_size_for(arch, members)
                if len(members) >= cluster_min_size:
                    target_u_cid = f"U{large_idx}"
                    if config.clustering.enable_cohesion_guard:
                        kept, rejected, cohesion_score = apply_cohesion_guard(
                            members,
                            stage3_vectors,
                            min_album_size=cluster_min_size,
                            min_cohesion=min_cohesion,
                            min_member_sim=min_member_sim,
                            adaptive=adaptive,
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
                    if adaptive:
                        # Freeze the estimate before incremental merges to avoid order drift.
                        sims = np.array([np.dot(stage3_vectors[r["media_key"]], centroid) for r in members])
                        target_cuts[cid] = density_threshold(sims, stage3_merge_threshold)
                    large_archetypes[cid] = (arch, arch_meta)
                else:
                    centroid = normalize_vector(
                        np.mean(np.stack([stage3_vectors[r["media_key"]] for r in members]), axis=0)
                    )
                    cid = f"M{micro_idx}"
                    micro_idx += 1
                    micro_clusters.append((cid, members, centroid, arch, cluster_min_size))

            # Evaluate micro-clusters against existing albums AND large umbrella clusters
            surviving_micros: list[
                tuple[str, list[Any], np.ndarray, str, int, str | None, str | None, float]
            ] = []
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
                    akey_title_low = album_title_by_key.get(akey, "").strip().lower()
                    res_title_low = album_title_by_key.get(resolved_akey, "").strip().lower()
                    if any(
                        akey in rejected_album_by_media.get(r["media_key"], ())
                        or resolved_akey in rejected_album_by_media.get(r["media_key"], ())
                        or akey_title_low in rejected_titles_by_media.get(r["media_key"], ())
                        or res_title_low in rejected_titles_by_media.get(r["media_key"], ())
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
                    if stage3_merge_threshold <= sim < target_cuts.get(u_id, stage3_merge_threshold):
                        continue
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
                        large_centroids[best_target_id] = normalize_vector(
                            np.mean(
                                np.stack(
                                    [stage3_vectors[r["media_key"]] for r in large_clusters[best_target_id]]
                                ),
                                axis=0,
                            )
                        )
                else:
                    surviving_micros.append(
                        (
                            cid,
                            members,
                            m_centroid,
                            m_arch,
                            m_min_size,
                            best_target_type,
                            best_target_id,
                            best_sim,
                        )
                    )

            # Secondary constrained M_i <-> M_j micro-cluster consolidation (GO-008)
            final_unassigned_micros: list[
                tuple[str, list[Any], np.ndarray, str, int, str | None, str | None, float]
            ] = []
            if config.clustering.enable_micro_cluster_consolidation and len(surviving_micros) >= 2:
                best_hint_by_cid = {
                    cid: (btype, bid, bsim)
                    for cid, _, _, _, _, btype, bid, bsim in surviving_micros
                }
                graduated_groups, rem_micros = consolidate_micro_clusters(
                    [
                        (cid, members, m_cent, m_arch, m_min)
                        for cid, members, m_cent, m_arch, m_min, _, _, _ in surviving_micros
                    ],
                    stage3_vectors,
                    merge_threshold=stage3_merge_threshold,
                    enable_cannot_link_trips=config.clustering.enable_cannot_link_trips,
                    enable_cohesion_guard=config.clustering.enable_cohesion_guard,
                    min_cohesion=min_cohesion,
                    min_member_sim=min_member_sim,
                )
                for g_members, g_centroid, _ in graduated_groups:
                    g_arch, g_arch_meta = infer_cluster_archetype(
                        g_members,
                        people_map=people_map,
                        trip_id_by_media=trip_id_by_media,
                        moment_id_by_media=moment_id_by_media,
                    )
                    u_cid = f"U{large_idx}"
                    large_idx += 1
                    large_clusters[u_cid] = g_members
                    large_centroids[u_cid] = g_centroid
                    large_archetypes[u_cid] = (g_arch, g_arch_meta)
                for r_cid, r_members, r_cent, r_arch, r_min in rem_micros:
                    btype, bid, bsim = best_hint_by_cid.get(r_cid, (None, None, -1.0))
                    final_unassigned_micros.append(
                        (r_cid, r_members, r_cent, r_arch, r_min, btype, bid, bsim)
                    )
            else:
                final_unassigned_micros = surviving_micros

            # Incremental pending_micro_clusters accumulation & graduation buffer (GO-009)
            pending_buffer_entries: list[dict[str, Any]] = []
            if config.clustering.enable_pending_micro_buffer:
                stored_pending = db.get_pending_micro_clusters()
                analyzed_by_key = {r["media_key"]: r for r in analyzed_rows}
                claimed_keys = {a.media_key for a in actions}
                for u_members in large_clusters.values():
                    claimed_keys.update(r["media_key"] for r in u_members)

                next_unassigned: list[
                    tuple[str, list[Any], np.ndarray, str, int, str | None, str | None, float]
                ] = []
                for (
                    cid,
                    members,
                    m_centroid,
                    m_arch,
                    m_min_size,
                    best_target_type,
                    best_target_id,
                    best_sim,
                ) in final_unassigned_micros:
                    members = [r for r in members if r["media_key"] not in claimed_keys]
                    if not members:
                        continue
                    m_dom = _dominant_non_other_domain(members)
                    orig_member_keys = {r["media_key"] for r in members}
                    cur_keys = set(orig_member_keys)
                    matched_pending_extra: list[Any] = []
                    for pend in stored_pending:
                        if pend["archetype"] != m_arch:
                            continue
                        if (
                            pend["primary_domain"] != "other"
                            and m_dom != "other"
                            and pend["primary_domain"] != m_dom
                        ):
                            continue
                        p_blob = pend.get("centroid_blob")
                        if not p_blob:
                            continue
                        p_vec = unpack_vector(p_blob)
                        if p_vec.shape != m_centroid.shape:
                            continue
                        if float(np.dot(m_centroid, normalize_vector(p_vec))) < stage3_merge_threshold:
                            continue
                        for pk in pend["member_keys"]:
                            if pk in cur_keys or pk in claimed_keys or pk in excluded_media_keys:
                                continue
                            if pk in analyzed_by_key and pk in stage3_vectors:
                                matched_pending_extra.append(analyzed_by_key[pk])
                                cur_keys.add(pk)

                    if matched_pending_extra:
                        combined = members + matched_pending_extra
                        if len(combined) >= m_min_size:
                            kept_comb = combined
                            rejected_comb: list[Any] = []
                            if config.clustering.enable_cohesion_guard:
                                kept_comb, rejected_comb, _ = apply_cohesion_guard(
                                    combined,
                                    stage3_vectors,
                                    min_album_size=m_min_size,
                                    min_cohesion=min_cohesion,
                                    min_member_sim=min_member_sim,
                                    adaptive=adaptive,
                                )
                            if kept_comb:
                                c_arch, c_arch_meta = infer_cluster_archetype(
                                    kept_comb,
                                    people_map=people_map,
                                    trip_id_by_media=trip_id_by_media,
                                    moment_id_by_media=moment_id_by_media,
                                )
                                u_cid = f"U{large_idx}"
                                large_idx += 1
                                large_clusters[u_cid] = kept_comb
                                large_centroids[u_cid] = normalize_vector(
                                    np.mean(
                                        np.stack([stage3_vectors[r["media_key"]] for r in kept_comb]),
                                        axis=0,
                                    )
                                )
                                large_archetypes[u_cid] = (c_arch, c_arch_meta)
                                claimed_keys.update(r["media_key"] for r in kept_comb)
                                leftover_orig = [
                                    r
                                    for r in rejected_comb
                                    if r["media_key"] in orig_member_keys
                                    and r["media_key"] not in claimed_keys
                                ]
                                if leftover_orig:
                                    lo_centroid = normalize_vector(
                                        np.mean(
                                            np.stack([stage3_vectors[r["media_key"]] for r in leftover_orig]),
                                            axis=0,
                                        )
                                    )
                                    next_unassigned.append(
                                        (
                                            cid,
                                            leftover_orig,
                                            lo_centroid,
                                            m_arch,
                                            m_min_size,
                                            best_target_type,
                                            best_target_id,
                                            best_sim,
                                        )
                                    )
                                continue

                    next_unassigned.append(
                        (
                            cid,
                            members,
                            m_centroid,
                            m_arch,
                            m_min_size,
                            best_target_type,
                            best_target_id,
                            best_sim,
                        )
                    )
                final_unassigned_micros = [
                    entry
                    for entry in (
                        (
                            e[0],
                            [r for r in e[1] if r["media_key"] not in claimed_keys],
                            *e[2:],
                        )
                        for e in next_unassigned
                    )
                    if entry[1]
                ]
                cohesion_rejected_clusters = [
                    (
                        c_id,
                        [r for r in c_members if r["media_key"] not in claimed_keys],
                        c_coh,
                        c_arch,
                    )
                    for c_id, c_members, c_coh, c_arch in cohesion_rejected_clusters
                ]
                cohesion_rejected_clusters = [
                    item for item in cohesion_rejected_clusters if item[1]
                ]

            for (
                cid,
                members,
                m_centroid,
                m_arch,
                m_min_size,
                best_target_type,
                best_target_id,
                best_sim,
            ) in final_unassigned_micros:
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

                if config.clustering.enable_pending_micro_buffer and len(members) >= 2:
                    m_keys_sorted = sorted(str(r["media_key"]) for r in members)
                    sig_raw = f"{m_arch}|{_dominant_non_other_domain(members)}|{normalize_tr_key(clean_sug)}|{m_keys_sorted[0]}"
                    cluster_sig = hashlib.sha1(sig_raw.encode("utf-8")).hexdigest()[:16]
                    pending_buffer_entries.append(
                        {
                            "cluster_sig": cluster_sig,
                            "archetype": m_arch,
                            "primary_domain": _dominant_non_other_domain(members),
                            "suggested_title": clean_sug,
                            "member_keys": m_keys_sorted,
                            "member_count": len(m_keys_sorted),
                            "target_min_size": int(m_min_size),
                            "centroid_blob": pack_vector(m_centroid),
                        }
                    )

                unassigned_summaries.append(
                    UnassignedClusterSummary(
                        cluster_id=cid,
                        suggested_title=clean_sug,
                        photo_count=len(members),
                        best_candidate_album=best_cand_title,
                        best_similarity=sim_val,
                        archetype=m_arch,
                        cover_media_key=select_album_cover(members, vectors_by_key=stage3_vectors),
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

            if config.clustering.enable_pending_micro_buffer:
                db.replace_pending_micro_clusters(plan_run_id, pending_buffer_entries)

            for cid, members, cohesion_score, c_arch in cohesion_rejected_clusters:
                brief = _build_cluster_brief(
                    cid,
                    members,
                    archetype=c_arch,
                    people_map=people_map,
                    vectors_by_key=stage3_vectors,
                )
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

            # --- Stage 4: Standardize Turkish umbrella titles via LLM + Faithfulness & Date-Ban Guard ---
            if large_clusters:
                briefs = [
                    _build_cluster_brief(
                        cid,
                        members,
                        archetype=large_archetypes[cid][0],
                        arch_meta=large_archetypes[cid][1],
                        people_map=people_map,
                        vectors_by_key=stage3_vectors,
                    )
                    for cid, members in large_clusters.items()
                ]
                attach_ctfidfs_to_briefs(briefs, large_clusters)
                existing_titles = list(album_title_by_key.values())
                naming_svc = None if local_vision else _get_service()
                proposed_map = naming_svc.name_umbrella_clusters(briefs, existing_titles, db=db) if naming_svc else {}
                proposals_meta = getattr(naming_svc, "last_naming_proposals", {}) or {}

                used_titles_lower = {t.lower() for t in existing_titles}
                used_titles_lower.update(t.lower() for t in NOISE_ALBUM_TITLES.values())
                used_titles_lower.update(t.lower() for t in NOISE_ALBUM_TITLES_EN.values())

                for brief in briefs:
                    cid = brief["cluster_id"]
                    members = large_clusters[cid]
                    c_arch, c_arch_meta = large_archetypes[cid]
                    fallback = build_grounded_fallback_title(
                        brief,
                        archetype=c_arch,
                        arch_meta=c_arch_meta,
                        language=config.vision.language,
                    )
                    raw_title = proposed_map.get(cid) or fallback
                    mapped_canonical = canonical_map_lower.get(raw_title.strip().lower())
                    if mapped_canonical:
                        raw_title = mapped_canonical
                    safe_title = sanitize_thematic_title(
                        raw_title,
                        (brief["top_themes"] or [""])[0],
                        language=config.vision.language,
                    )
                    proposal_obj = proposals_meta.get(cid)
                    supporting_tags = list(proposal_obj.supporting_tags) if proposal_obj is not None else []
                    # Verify faithfulness unless title resolves directly to a known existing/canonical album
                    if safe_title.lower() not in album_key_by_title_lower:
                        faithful, faith_reason = verify_cluster_title_faithfulness(
                            safe_title,
                            members,
                            brief,
                            supporting_tags=supporting_tags,
                            archetype=c_arch,
                            arch_meta=c_arch_meta,
                            language=config.vision.language,
                        )
                        if not faithful:
                            logger.warning(
                                "Cluster %s title '%s' failed faithfulness check (%s); using grounded fallback '%s'.",
                                cid,
                                safe_title,
                                faith_reason,
                                fallback,
                            )
                            safe_title = sanitize_thematic_title(
                                fallback,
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
            for mk, r_titles in rejected_titles_by_media.items():
                for rt in r_titles:
                    rk = album_key_by_title_lower.get(rt)
                    if rk:
                        rejected_album_by_media.setdefault(mk, set()).add(rk)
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

        video_matched_count = 0
        skipped_videos = db.get_skipped_videos_for_matching()
        if skipped_videos:
            anchor_points: list[dict[str, Any]] = []
            for act in actions:
                if act.action_type not in {"add_to_existing", "create_and_add"} or not act.target_album_title:
                    continue
                prow = photo_rows_by_key.get(act.media_key)
                if prow is None or prow["taken_at_ms"] is None:
                    continue
                anchor_points.append(
                    {
                        "taken_at_ms": int(prow["taken_at_ms"]),
                        "geo_lat": float(prow["geo_lat"]) if prow["geo_lat"] is not None else None,
                        "geo_lon": float(prow["geo_lon"]) if prow["geo_lon"] is not None else None,
                        "action_type": act.action_type,
                        "target_album_key": act.target_album_key,
                        "target_album_title": act.target_album_title,
                    }
                )
            anchor_points.extend(db.get_organized_album_anchors())
            video_actions = match_videos_by_session(
                skipped_videos,
                anchor_points,
                max_gap_minutes=config.clustering.session_max_gap_minutes,
                max_distance_meters=config.clustering.session_max_distance_meters,
                min_anchor_support=max(2, config.clustering.session_min_size - 1),
                majority_ratio=config.clustering.session_majority_ratio,
                already_planned_keys={a.media_key for a in actions},
            )
            if video_actions:
                actions.extend(video_actions)
                video_matched_count = len(video_actions)

        doc = PlanDocument(
            plan_run_id=plan_run_id,
            generated_at=generated_at,
            total_photos=len(actions),
            actions=actions,
            unassigned_review=unassigned_summaries,
        )
        atomic_write_text(target_plan_path, doc.model_dump_json(indent=2), encoding="utf-8")
        db.replace_plan_actions(plan_run_id, actions)
        preview_path = (
            target_plan_path.with_suffix(".html")
            if output_path is not None
            else config.resolve_path(config.paths.plan_preview_path)
        )
        generate_plan_preview_html(
            doc, db, preview_path, language=config.vision.language
        )

    planner_meta = {
        "abtt_active": abtt_active,
        "judge_total": judge_total,
        "judge_approved": judge_approved,
        "judge_rejected": judge_rejected,
        "session_smoothed": len(smoothed_keys),
        "video_matched": video_matched_count,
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
