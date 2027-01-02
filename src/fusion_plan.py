"""Refresh local, non-executable suggestions on an existing plan."""

from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from src.album_fusion import AlbumFusion, album_scores, plan_item
from src.atomic_io import PipelineLock, atomic_write_text
from src.database import Database
from src.models import PlanDocument
from src.safety import is_noise_album_title
from src.sensitive_shield import inspect_pre_cloud_sensitivity


def load_bundle(path):
    with np.load(path, allow_pickle=False) as data:
        meta = json.loads(data["meta"].item())
        keys = data["keys"].tolist()
        if (not keys and meta.get("queries") != {}) or len(keys) != len(set(keys)):
            raise ValueError("Invalid fusion keys")
        vectors = []
        for name in ("dino", "clip"):
            matrix = data[name]
            if matrix.ndim != 2 or len(matrix) != len(keys) or not np.isfinite(matrix).all():
                raise ValueError("Invalid fusion vectors")
            bank = dict(zip(keys, matrix, strict=True))
            for key, frames in meta["queries"].items():
                if len(frames) not in (1, 4):
                    raise ValueError("Invalid fusion frames")
                if key not in bank:
                    center = np.mean([bank[f] for f in frames], axis=0)
                    bank[key] = center / max(np.linalg.norm(center), 1e-8)
            vectors.append(bank)
    return meta, vectors


def refresh(doc, db, bundle, limit):
    meta, banks = load_bundle(bundle)
    prefs, rejected, excluded = db.get_user_feedback_maps()
    completed = db.get_completed_plan_media_keys()
    albums = {
        k: t
        for k, t in db.conn.execute(
            "SELECT album_media_key,title FROM albums WHERE is_shared=0 AND is_thematic_eligible=1 AND item_count<?",
            (limit,),
        )
        if t and not is_noise_album_title(t)
    }
    titles = Counter(t.casefold() for t in albums.values())
    albums = {k: t for k, t in albums.items() if titles[t.casefold()] == 1}
    by_title = {t.casefold(): k for k, t in albums.items()}
    learned = dict(meta["preferences"])
    for k, (album, title) in prefs.items():
        target = album or by_title.get(title.casefold())
        prior = next((by_title[t] for t in sorted(rejected.get(k, ())) if t in by_title), None)
        learned[k] = (target, prior)
    photos = {
        r["media_key"]: dict(r)
        for r in db.conn.execute(
            """SELECT p.media_key,p.dedup_key,p.taken_at_ms,p.phash,p.is_video,p.is_burst_rep,p.is_owned,
        p.is_archived,p.in_existing_album,p.server_noise_hint,p.file_name,p.description,v.visual_summary
        FROM photos p LEFT JOIN vision_analyses v USING(media_key)"""
        )
    }
    used = {r[0] for r in db.conn.execute("SELECT DISTINCT dedup_key FROM album_photos")}
    known = dict(
        db.conn.execute("""SELECT b.media_key,b.target_album_key FROM plan_actions b JOIN photos p
        USING(media_key) WHERE b.execution_status='completed' AND p.status='organized'
        AND p.is_owned=1 AND p.is_archived=0""")
    )
    queries = {}
    for act in doc.actions:
        act.candidate_albums = [c for c in act.candidate_albums if c.get("source") != "fusion"]
        k = act.media_key
        if (
            act.action_type != "unassigned_review"
            or k not in meta["queries"]
            or k in excluded
            or k in completed
            or k in learned
        ):
            continue
        p = photos.get(k)
        if (
            not p
            or not act.dedup_key
            or act.dedup_key != p["dedup_key"]
            or meta["dedup"].get(k) != act.dedup_key
        ):
            continue
        if (
            act.dedup_key in used
            or not p["is_owned"]
            or p["is_archived"]
            or p["in_existing_album"]
            or not p["is_burst_rep"]
            or p["server_noise_hint"]
            or len(meta["queries"][k]) != (4 if p["is_video"] else 1)
        ):
            continue
        if inspect_pre_cloud_sensitivity(
            file_name=p["file_name"], description=p["description"], ocr_text=p["visual_summary"]
        ).is_sensitive:
            continue
        queries[k] = act
    if not queries:
        return 0
    refs = defaultdict(list)
    for a, group in meta["refs"].items():
        if a in albums:
            refs[a] = [
                k
                for k in group
                if k not in learned
                and k not in excluded
                and k not in queries
                and albums[a].lower() not in rejected.get(k, set())
            ]
    corrections = {}
    for k, (a, negative) in learned.items():
        if k in excluded or k not in banks[0] or a not in albums:
            continue
        refs[a].append(k)
        corrections[k] = negative
    groups = {a: list(dict.fromkeys(g)) for a, g in refs.items() if len(set(g)) >= 3}
    if len(groups) < 2:
        return 0
    timeline = {k: a for k, a in known.items() if k not in learned and k not in excluded}
    timeline.update({k: learned[k][0] for k in corrections})

    def rank(keys, training, held):
        if len(training) < 2:
            return {}
        events = [(photos[k]["taken_at_ms"], a) for k, a in timeline.items() if k in photos and k not in held]
        model = AlbumFusion(training, meta["scenes"], events)
        result = {}
        for offset in range(0, len(keys), 256):
            chunk = keys[offset : offset + 256]
            batch = [f for k in chunk for f in meta["queries"][k]]
            ds, cs = [album_scores(batch, b, training, corrections) for b in banks]
            start = 0
            for k in chunk:
                end = start + len(meta["queries"][k])
                result[k] = model.decide(
                    ds[start:end],
                    cs[start:end],
                    scene=meta["scenes"].get(k),
                    timestamp_ms=photos[k]["taken_at_ms"],
                )
                start = end
        return result

    decisions = rank(list(queries), groups, set())
    shortlist = [
        k
        for k, d in decisions.items()
        if d.reason == "candidate" and albums[d.album].lower() not in rejected.get(k, set())
    ]
    if not shortlist:
        return 0
    pool = sorted({k for keys in groups.values() for k in keys if k in photos})
    rng = np.random.default_rng(873)
    votes = Counter()
    for _ in range(20):
        held = {k for k in pool if rng.random() < 0.2}
        sample = {a: [k for k in keys if k not in held] for a, keys in groups.items()}
        trial = rank(shortlist, {a: g for a, g in sample.items() if len(g) >= 3}, held)
        votes.update(k for k, d in trial.items() if d.album == decisions[k].album)
    hashes = defaultdict(list)
    for k, a in known.items():
        if photos[k]["phash"]:
            hashes[a].append(int(photos[k]["phash"], 16))
    count = 0
    for k in shortlist:
        d = decisions[k]
        act = queries[k]
        h = photos[k]["phash"]
        distance = min(((int(h, 16) ^ v).bit_count() for v in hashes[d.album]), default=None) if h else None
        proposal = plan_item(
            d,
            media_key=k,
            dedup_key=act.dedup_key,
            eligible=albums,
            protected=False,
            phash_distance=distance,
            conflicts=meta["conflicts"].get(k, 0),
            stable=votes[k] >= 18,
        )
        if proposal.action_type == "add_to_existing":
            act.candidate_albums.insert(
                0,
                dict(
                    source="fusion",
                    title=albums[d.album],
                    album_key=d.album,
                    evidence=proposal.score_breakdown,
                    stability=votes[k],
                    scene_label=meta["scenes"].get(k),
                ),
            )
            count += 1
    return count


def refresh_plan(config, output: Path | None = None):
    source = config.resolve_path(config.paths.plan_path)
    db_path = config.resolve_path(config.paths.db_path)
    for name, path in (("GPAO_FUSION_PLAN", source), ("GPAO_FUSION_DB", db_path)):
        if name in os.environ and Path(os.environ[name]).resolve() != path.resolve():
            raise ValueError("Profile changed / Çalışma profili değişti")
    bundle = db_path.parent / "fusion-inputs.npz"
    if not source.is_file() or not db_path.is_file():
        raise ValueError("Missing plan or fusion-inputs.npz / Plan veya model girdileri eksik")
    with PipelineLock(db_path.parent / ".pipeline.lock", phase="fusion"), Database(db_path) as db:
        from src.vector_index import model_dir, update

        if model_dir(config).is_dir():
            update(config)
        original = source.read_bytes()
        doc = PlanDocument.model_validate_json(original)
        count = refresh(doc, db, bundle, config.albums.album_item_limit)
        if source.read_bytes() != original:
            raise ValueError("Plan changed / Plan değişti")
        atomic_write_text(output or source, doc.model_dump_json(indent=2))
    return count
