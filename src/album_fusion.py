"""Offline evidence fusion. Scores rank existing albums, never grant write permission."""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from src.embeddings import apply_damped_rocchio_feedback
from src.models import PlanActionItem


@dataclass(frozen=True)
class Decision:
    album: str
    reason: str
    score: float
    margin: float
    dino: float
    clip: float
    scene: float
    context: float
    neighbors: int
    frames: int


def album_scores(query, vectors, groups, corrections):
    """Return frame-by-album cosine scores. Corrections map a reference to its rejected album."""
    positives, negatives = defaultdict(list), defaultdict(list)
    matrices, centers = {}, {}
    for album, keys in groups.items():
        if len(set(keys)) < 3:
            raise ValueError("Three distinct references required")
        matrices[album] = matrix = np.stack([vectors[k] for k in dict.fromkeys(keys)])
        center = matrix.mean(0)
        centers[album] = center / max(np.linalg.norm(center), 1e-8)
        for key in sorted(set(keys).intersection(corrections)):
            positives[album].append(vectors[key])
            if corrections[key] and corrections[key] != album:
                negatives[corrections[key]].append(vectors[key])
    centers = apply_damped_rocchio_feedback(
        centers, positive_vecs_by_album=positives, negative_vecs_by_album=negatives
    )
    q = np.stack([vectors[k] for k in query])
    columns = []
    for album, matrix in matrices.items():
        top = np.partition(q @ matrix.T, -3, axis=1)[:, -3:]
        columns.append((q @ centers[album] + top.mean(1)) / 2)
    return np.column_stack(columns)


class AlbumFusion:
    """Fit on reference-only evidence, then combine one image or four ordered frames."""

    def __init__(self, groups, scenes, timeline):
        self.albums = tuple(groups)
        if len(groups) < 2:
            raise ValueError("At least two eligible albums required")
        self.hist = [Counter(scenes.get(k) for k in set(keys)) for keys in groups.values()]
        self.timeline = sorted((t, a) for t, a in timeline if t and a in groups)
        self.times = [t for t, _ in self.timeline]

    def decide(self, dino, clip, *, scene=None, timestamp_ms=None):
        d, c = np.asarray(dino), np.asarray(clip)
        if d.shape not in ((1, len(self.albums)), (4, len(self.albums))) or c.shape != d.shape:
            raise ValueError("Expected matching frame and album dimensions")
        if not np.isfinite(d).all() or not np.isfinite(c).all():
            raise ValueError("Non-finite scores")
        left = bisect_left(self.times, timestamp_ms - 900_000) if timestamp_ms else 0
        right = bisect_right(self.times, timestamp_ms + 900_000) if timestamp_ms else 0
        nearby = Counter(a for _, a in self.timeline[left:right])
        context = np.array([nearby[a] / max(3, nearby.total()) for a in self.albums])
        support = np.array([h[scene] / h.total() if scene and h else 0 for h in self.hist])
        visual = 0.6 * d + 0.4 * c
        fused = 0.85 * visual.mean(0) + 0.15 * context
        second, best = fused.argsort()[-2:]
        album = self.albums[best]
        margin = fused[best] - fused[second]
        votes = int((visual.argmax(1) == best).sum())
        dm, cm = d.mean(0), c.mean(0)
        if scene == "document":
            reason = "document"
        elif dm.argmax() != best or cm.argmax() != best:
            reason = "disagreement"
        elif votes != len(d):
            reason = "mixed_frames"
        elif dm[best] < 0.5 or cm[best] < 0.4 or margin < 0.12:
            reason = "weak"
        elif nearby[album] < 2 or context[best] < 0.65:
            reason = "context"
        elif scene and not support[best]:
            reason = "scene_unconfirmed"
        else:
            reason = "candidate"
        return Decision(
            album,
            reason,
            float(fused[best]),
            float(margin),
            float(dm[best]),
            float(cm[best]),
            float(support[best]),
            float(context[best]),
            nearby[album],
            votes,
        )


def review_reason(
    decision: Decision, *, protected: bool, phash_distance: int | None, conflicts: int, stable: bool
) -> str:
    """Conservative plan gate. Missing scenes require stronger visual and temporal corroboration."""
    if protected:
        return "protected"
    if decision.reason != "candidate":
        return decision.reason
    if phash_distance is None or phash_distance <= 6:
        return "duplicate_risk"
    if conflicts or not stable:
        return "conflict"
    if not decision.scene and (decision.neighbors < 3 or decision.context < 0.75 or decision.margin < 0.2):
        return "insufficient_support"
    return "candidate"


def plan_item(
    decision: Decision,
    *,
    media_key: str,
    dedup_key: str,
    eligible: dict[str, str],
    protected: bool,
    phash_distance: int | None,
    conflicts: int,
    stable: bool,
) -> PlanActionItem:
    """Only promote an existing, eligible album. Callers supply local safety checks."""
    reason = review_reason(
        decision, protected=protected, phash_distance=phash_distance, conflicts=conflicts, stable=stable
    )
    title = eligible.get(decision.album)
    if not title:
        reason = "ineligible"
    if reason != "candidate":
        return PlanActionItem(
            media_key=media_key, dedup_key=dedup_key, action_type="unassigned_review", reason=reason
        )
    return PlanActionItem(
        media_key=media_key,
        dedup_key=dedup_key,
        action_type="add_to_existing",
        target_album_key=decision.album,
        target_album_title=title,
        reason=reason,
        similarity_score=decision.score,
        score_breakdown={
            k: float(getattr(decision, k))
            for k in ("dino", "clip", "margin", "scene", "context", "neighbors", "frames")
        },
    )
