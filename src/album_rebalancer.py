"""Non-destructive similar-album analyzer and cross-album photo rebalancer.

Detects semantically overlapping album pairs (e.g. 'Lezzet Durakları ve Cafeler' vs
'Ev Yemekleri ve Mutfak Hazırlıkları') using cached vision embeddings (with zero-API
local TF-IDF fallback), identifies misplaced photos via leave-one-out centroid
comparison, and applies user-approved reassignments or album merges to plan.json + DB.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from src.atomic_io import atomic_write_text
from src.config import AppConfig
from src.database import Database
from src.embeddings import (
    fit_transform_local_tfidf,
    normalize_vector,
    unpack_vector,
)
from src.models import PlanActionItem, PlanDocument
from src.safety import SafetyViolationError, validate_thematic_album_title

_WRITABLE_ACTION_TYPES = frozenset({"add_to_existing", "create_and_add", "noise_album"})


def _to_rel_thumb(thumb_path: str | None, html_dir: Path | None) -> str:
    if not thumb_path:
        return ""
    p = Path(thumb_path)
    if not p.exists() or not p.is_file():
        return ""
    if html_dir is None:
        return str(p)
    try:
        return os.path.relpath(p.resolve(), html_dir.resolve()).replace("\\", "/")
    except ValueError:
        return p.resolve().as_uri()


def _parse_tags(tags_json: str | None) -> list[str]:
    if not tags_json:
        return []
    try:
        raw = json.loads(tags_json)
        if isinstance(raw, list):
            return [str(t).strip().casefold() for t in raw if str(t).strip()]
    except Exception:
        pass
    return []


def _load_plan_document(plan_path: Path) -> PlanDocument:
    if not plan_path.exists():
        return PlanDocument(
            plan_run_id="plan_empty",
            generated_at=datetime.now(UTC).isoformat(),
            total_photos=0,
            actions=[],
            unassigned_review=[],
        )
    raw = json.loads(plan_path.read_text(encoding="utf-8"))
    return PlanDocument.model_validate(raw)


def _fetch_photo_metadata_and_vectors(
    db: Database,
    media_keys: list[str],
) -> tuple[dict[str, dict[str, Any]], dict[str, np.ndarray]]:
    """Load vision metadata and L2-normalized vectors (cached embeddings or local TF-IDF fallback)."""
    if not media_keys:
        return {}, {}

    meta_by_key: dict[str, dict[str, Any]] = {}
    raw_vecs: dict[str, tuple[str, int, np.ndarray]] = {}
    model_dim_counts: Counter[tuple[str, int]] = Counter()

    chunk_size = 400
    for idx in range(0, len(media_keys), chunk_size):
        chunk = media_keys[idx : idx + chunk_size]
        placeholders = ",".join("?" for _ in chunk)
        rows = db.conn.execute(
            f"""
            SELECT p.media_key, p.thumb_path, p.file_name, p.location_name,
                   p.geo_city, p.geo_country_name,
                   va.visual_summary, va.theme, va.primary_domain,
                   va.social_context, va.activity_label, va.tags_json,
                   va.suggested_album, va.embedding_blob, va.embedding_model, va.embedding_dim
            FROM photos p
            LEFT JOIN vision_analyses va ON va.media_key = p.media_key
            WHERE p.media_key IN ({placeholders})
            """,
            chunk,
        ).fetchall()
        for r in rows:
            mk = str(r["media_key"])
            tags = _parse_tags(r["tags_json"])
            meta_by_key[mk] = {
                "media_key": mk,
                "thumb_path": r["thumb_path"],
                "file_name": r["file_name"] or "",
                "location_name": r["location_name"] or "",
                "geo_city": r["geo_city"] or "",
                "geo_country_name": r["geo_country_name"] or "",
                "visual_summary": r["visual_summary"] or "",
                "theme": r["theme"] or "",
                "primary_domain": str(r["primary_domain"] or "other").strip().casefold() or "other",
                "social_context": str(r["social_context"] or "none"),
                "activity_label": str(r["activity_label"] or ""),
                "tags": tags,
                "suggested_album": str(r["suggested_album"] or ""),
            }
            blob = r["embedding_blob"]
            if blob:
                vec = unpack_vector(blob)
                if vec.size > 0 and float(np.linalg.norm(vec)) > 0.0:
                    m_key = str(r["embedding_model"] or "unknown")
                    dim = int(vec.shape[0])
                    raw_vecs[mk] = (m_key, dim, normalize_vector(vec))
                    model_dim_counts[(m_key, dim)] += 1

    # Use cached embeddings only when a consistent (model, dim) covers >= 70% of keys
    vectors: dict[str, np.ndarray] = {}
    if model_dim_counts:
        dom_model, dom_dim = model_dim_counts.most_common(1)[0][0]
        matching = {
            mk: vec
            for mk, (m_key, dim, vec) in raw_vecs.items()
            if m_key == dom_model and dim == dom_dim
        }
        if len(matching) >= max(2, int(len(media_keys) * 0.70)):
            vectors = matching

    if len(vectors) < len(media_keys):
        # Zero-API local TF-IDF fallback over all keys so every photo lives in one shared vector space
        ordered_keys = list(media_keys)
        texts: list[str] = []
        for mk in ordered_keys:
            m = meta_by_key.get(mk, {})
            parts = [
                str(m.get("theme") or ""),
                str(m.get("visual_summary") or ""),
                " ".join(m.get("tags") or []),
                str(m.get("activity_label") or ""),
                str(m.get("primary_domain") or ""),
                str(m.get("location_name") or ""),
                str(m.get("geo_city") or ""),
                str(m.get("suggested_album") or ""),
            ]
            texts.append(" ".join(p for p in parts if p).strip() or mk)
        tfidf_vecs = fit_transform_local_tfidf(texts)
        vectors = {
            mk: normalize_vector(vec)
            for mk, vec in zip(ordered_keys, tfidf_vecs, strict=True)
            if float(np.linalg.norm(vec)) > 0.0
        }

    return meta_by_key, vectors


def analyze_similar_albums_and_reassignments(
    db: Database,
    plan_doc: PlanDocument,
    *,
    html_dir: Path | None = None,
    album_sim_threshold: float = 0.68,
    reassign_margin: float = 0.04,
    min_target_sim: float = 0.45,
    merge_threshold: float = 0.85,
) -> dict[str, Any]:
    """Analyze album groups in plan_doc to find overlapping album pairs and misplaced photos."""
    album_groups: dict[str, dict[str, Any]] = {}
    all_keys: list[str] = []

    for act in plan_doc.actions:
        if act.action_type not in _WRITABLE_ACTION_TYPES:
            continue
        title = (act.target_album_title or "").strip()
        if not title:
            continue
        grp = album_groups.setdefault(
            title,
            {
                "title": title,
                "album_key": act.target_album_key,
                "action_type": act.action_type,
                "items": [],
            },
        )
        if not grp["album_key"] and act.target_album_key:
            grp["album_key"] = act.target_album_key
        grp["items"].append(act)
        all_keys.append(act.media_key)

    if len(album_groups) < 2:
        return {
            "analyzed_albums": len(album_groups),
            "analyzed_photos": len(all_keys),
            "similar_pairs": [],
            "reassignments": [],
        }

    meta_by_key, vectors = _fetch_photo_metadata_and_vectors(db, all_keys)

    # Compute per-album centroid, dominant domain, and tag profile
    profiles: dict[str, dict[str, Any]] = {}
    for title, grp in album_groups.items():
        member_vecs = [vectors[it.media_key] for it in grp["items"] if it.media_key in vectors]
        if not member_vecs:
            continue
        mat = np.stack(member_vecs, axis=0)
        vec_sum = np.sum(mat, axis=0)
        centroid = normalize_vector(vec_sum)

        dom_counts: Counter[str] = Counter()
        tag_counts: Counter[str] = Counter()
        for it in grp["items"]:
            m = meta_by_key.get(it.media_key)
            if not m:
                continue
            dom = m["primary_domain"]
            if dom and dom != "other":
                dom_counts[dom] += 1
            for tg in m["tags"]:
                tag_counts[tg] += 1

        dom_domain = dom_counts.most_common(1)[0][0] if dom_counts else "other"
        top_tags = [t for t, _ in tag_counts.most_common(12)]
        profiles[title] = {
            "title": title,
            "album_key": grp["album_key"],
            "action_type": grp["action_type"],
            "photo_count": len(grp["items"]),
            "items": grp["items"],
            "centroid": centroid,
            "vec_sum": vec_sum,
            "vec_count": len(member_vecs),
            "dominant_domain": dom_domain,
            "top_tags": set(top_tags),
            "top_tags_list": top_tags[:6],
        }

    titles = sorted(profiles.keys(), key=lambda t: (-profiles[t]["photo_count"], t.casefold()))
    similar_pairs: list[dict[str, Any]] = []
    neighbor_map: dict[str, list[tuple[str, float]]] = {t: [] for t in titles}

    for i in range(len(titles)):
        for j in range(i + 1, len(titles)):
            ta, tb = titles[i], titles[j]
            pa, pb = profiles[ta], profiles[tb]
            # Do not cross-pair noise albums with regular thematic albums
            if (pa["action_type"] == "noise_album") != (pb["action_type"] == "noise_album"):
                continue
            centroid_sim = float(np.dot(pa["centroid"], pb["centroid"]))
            same_domain = (
                pa["dominant_domain"] != "other"
                and pa["dominant_domain"] == pb["dominant_domain"]
            )
            shared_tags = sorted(pa["top_tags"] & pb["top_tags"])
            union_size = max(1, len(pa["top_tags"] | pb["top_tags"]))
            tag_jaccard = len(shared_tags) / union_size

            # Qualify as similar if high centroid similarity OR same thematic domain with shared signal
            eff_threshold = (
                max(0.30, album_sim_threshold - 0.16) if same_domain else album_sim_threshold
            )
            if centroid_sim >= eff_threshold or (
                same_domain and (len(shared_tags) >= 1 and centroid_sim >= 0.20)
            ):
                neighbor_map[ta].append((tb, centroid_sim))
                neighbor_map[tb].append((ta, centroid_sim))
                similar_pairs.append(
                    {
                        "album_a": ta,
                        "album_a_count": pa["photo_count"],
                        "album_a_key": pa["album_key"],
                        "album_a_action_type": pa["action_type"],
                        "album_b": tb,
                        "album_b_count": pb["photo_count"],
                        "album_b_key": pb["album_key"],
                        "album_b_action_type": pb["action_type"],
                        "centroid_sim": round(centroid_sim, 4),
                        "same_domain": same_domain,
                        "dominant_domain": pa["dominant_domain"] if same_domain else "",
                        "shared_tags": shared_tags[:6],
                        "tag_jaccard": round(tag_jaccard, 4),
                        "merge_recommended": centroid_sim >= merge_threshold,
                        "recommended_target": ta if pa["photo_count"] >= pb["photo_count"] else tb,
                    }
                )

    similar_pairs.sort(key=lambda x: (-x["centroid_sim"], -(x["album_a_count"] + x["album_b_count"])))

    # Identify misplaced photos across similar album pairs using leave-one-out centroid similarity
    reassignments: list[dict[str, Any]] = []
    for title in titles:
        neighbors = neighbor_map.get(title) or []
        if not neighbors:
            continue
        pa = profiles[title]
        for act in pa["items"]:
            mk = act.media_key
            vec = vectors.get(mk)
            if vec is None:
                continue

            # Leave-one-out self centroid so the photo does not inflate its own album similarity
            if pa["vec_count"] > 1:
                loo_centroid = normalize_vector(pa["vec_sum"] - vec)
                self_sim = float(np.dot(vec, loo_centroid))
            else:
                self_sim = float(np.dot(vec, pa["centroid"]))

            best_target: tuple[str, float, float] | None = None
            for nb_title, _ in neighbors:
                pb = profiles[nb_title]
                target_sim = float(np.dot(vec, pb["centroid"]))
                delta = target_sim - self_sim
                if (
                    target_sim >= min_target_sim
                    and delta >= reassign_margin
                    and (best_target is None or delta > best_target[2])
                ):
                    best_target = (nb_title, target_sim, delta)

            if best_target is not None:
                nb_title, target_sim, delta = best_target
                pb = profiles[nb_title]
                m = meta_by_key.get(mk, {})
                reassignments.append(
                    {
                        "media_key": mk,
                        "thumb_src": _to_rel_thumb(m.get("thumb_path"), html_dir),
                        "visual_summary": m.get("visual_summary") or "",
                        "theme": m.get("theme") or "",
                        "location_name": m.get("location_name") or m.get("geo_city") or "",
                        "from_album": title,
                        "to_album": nb_title,
                        "to_album_key": pb["album_key"],
                        "to_action_type": pb["action_type"],
                        "self_sim": round(self_sim, 4),
                        "target_sim": round(target_sim, 4),
                        "delta": round(delta, 4),
                        "reason": (
                            f"Hedef albüme +{round(delta * 100)}% daha uyumlu "
                            f"({round(self_sim * 100)}% → {round(target_sim * 100)}%)"
                        ),
                    }
                )

    reassignments.sort(key=lambda r: (-r["delta"], -r["target_sim"], r["media_key"]))

    return {
        "analyzed_albums": len(profiles),
        "analyzed_photos": len(all_keys),
        "similar_pairs": similar_pairs,
        "reassignments": reassignments,
    }


def apply_rebalance_plan_updates(
    config: AppConfig,
    *,
    plan_path: Path,
    moves: list[dict[str, Any]] | None = None,
    merges: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Apply approved photo moves and/or album merges to plan.json and SQLite (non-destructive)."""
    move_list = list(moves or [])
    merge_list = list(merges or [])
    if not move_list and not merge_list:
        raise ValueError("Uygulanacak en az bir taşıma veya albüm birleştirme seçilmelidir.")

    doc = _load_plan_document(plan_path)
    if not doc.actions:
        raise ValueError("Aktif plan.json içinde güncellenecek aksiyon bulunamadı.")

    # Validate all target album titles against the immutable date-ban safety rule
    merge_map: dict[str, tuple[str, str | None, str]] = {}
    for mg in merge_list:
        src_title = str(mg.get("source_album") or "").strip()
        dst_title = str(mg.get("target_album") or "").strip()
        dst_key = mg.get("target_album_key")
        dst_type = str(mg.get("target_action_type") or "").strip() or (
            "add_to_existing" if dst_key else "create_and_add"
        )
        if not src_title or not dst_title or src_title == dst_title:
            continue
        ok, reason = validate_thematic_album_title(dst_title)
        if not ok:
            raise SafetyViolationError(f"Geçersiz hedef albüm başlığı '{dst_title}': {reason}")
        if dst_type not in _WRITABLE_ACTION_TYPES:
            dst_type = "add_to_existing" if dst_key else "create_and_add"
        merge_map[src_title] = (dst_title, str(dst_key) if dst_key else None, dst_type)

    move_map: dict[str, tuple[str, str | None, str]] = {}
    for mv in move_list:
        mk = str(mv.get("media_key") or "").strip()
        dst_title = str(mv.get("to_album") or "").strip()
        dst_key = mv.get("to_album_key")
        dst_type = str(mv.get("to_action_type") or "").strip() or (
            "add_to_existing" if dst_key else "create_and_add"
        )
        if not mk or not dst_title:
            continue
        ok, reason = validate_thematic_album_title(dst_title)
        if not ok:
            raise SafetyViolationError(f"Geçersiz hedef albüm başlığı '{dst_title}': {reason}")
        if dst_type not in _WRITABLE_ACTION_TYPES:
            dst_type = "add_to_existing" if dst_key else "create_and_add"
        move_map[mk] = (dst_title, str(dst_key) if dst_key else None, dst_type)

    updated_actions: list[PlanActionItem] = []
    feedback_rows: list[tuple[str, str, str | None, str]] = []
    moved_count = 0
    merged_photo_count = 0

    for act in doc.actions:
        cur_title = (act.target_album_title or "").strip()
        if act.media_key in move_map:
            dst_title, dst_key, dst_type = move_map[act.media_key]
            if dst_title != cur_title:
                updated_actions.append(
                    act.model_copy(
                        update={
                            "action_type": dst_type,
                            "target_album_title": dst_title,
                            "target_album_key": dst_key,
                            "reason": f"Benzer albüm analizi ile '{cur_title}' → '{dst_title}' taşındı",
                        }
                    )
                )
                feedback_rows.append((act.media_key, "moved", dst_key, dst_title))
                moved_count += 1
                continue

        if cur_title in merge_map and act.action_type in _WRITABLE_ACTION_TYPES:
            dst_title, dst_key, dst_type = merge_map[cur_title]
            updated_actions.append(
                act.model_copy(
                    update={
                        "action_type": dst_type,
                        "target_album_title": dst_title,
                        "target_album_key": dst_key,
                        "reason": f"Albüm birleştirme: '{cur_title}' → '{dst_title}'",
                    }
                )
            )
            feedback_rows.append((act.media_key, "moved", dst_key, dst_title))
            merged_photo_count += 1
            continue

        updated_actions.append(act)

    new_doc = doc.model_copy(
        update={
            "generated_at": datetime.now(UTC).isoformat(),
            "total_photos": len(updated_actions),
            "actions": updated_actions,
        }
    )
    atomic_write_text(plan_path, new_doc.model_dump_json(indent=2), encoding="utf-8")

    with Database(config.resolve_path(config.paths.db_path)) as db:
        db.replace_plan_actions(new_doc.plan_run_id, new_doc.actions)
        if feedback_rows:
            db.record_user_feedback_batch(feedback_rows)

    return {
        "ok": True,
        "moved_count": moved_count,
        "merged_photo_count": merged_photo_count,
        "total_updated": moved_count + merged_photo_count,
        "feedback_count": len(feedback_rows),
        "plan_path": str(plan_path),
    }
