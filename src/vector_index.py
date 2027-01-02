"""Profile-local incremental DINO + CLIP feature cache and atomic fusion snapshot."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import sqlite3
import sys
import tempfile
from collections import defaultdict
from contextlib import closing
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from src.atomic_io import PipelineLock
from src.database import Database
from src.scene_review import FILES, PREFIXES, SCENES, Clip, digest, normalize, summarize

MODEL_FILES = (*FILES, "dino.onnx")
VERSION = "dinov2-small-clip-b32-1"


def model_dir(config):
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "fusion-models"
    return config.resolve_path(config.paths.db_path).parent / "fusion-models"


def frame_paths(root, key):
    stem = hashlib.sha256(key.encode()).hexdigest()[:20]
    return [root / "candidate-local" / "frames" / f"{stem}-{n}.jpg" for n in range(4)]


class Encoder:
    def __init__(self, folder):
        import onnxruntime as ort

        self.clip = Clip(folder)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.dino = ort.InferenceSession(
            str(folder / "dino.onnx"), sess_options=options, providers=["CPUExecutionProvider"]
        )

    def __call__(self, paths):
        batch = []
        for p in paths:
            with Image.open(p) as image:
                rgb = ImageOps.exif_transpose(image).convert("RGB")
                size = 256 / min(rgb.size)
                w, h = (round(v * size) for v in rgb.size)
                x, y = (w - 224) // 2, (h - 224) // 2
                # Sample the center crop without allocating an oversized panorama.
                crop = rgb.resize(
                    (224, 224),
                    Image.Resampling.BICUBIC,
                    box=(
                        x * rgb.width / w,
                        y * rgb.height / h,
                        (x + 224) * rgb.width / w,
                        (y + 224) * rgb.height / h,
                    ),
                )
                pixel = np.asarray(crop) / 255
                batch.append(((pixel - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]).transpose(2, 0, 1))
        raw = self.dino.run(None, {"pixel_values": np.asarray(batch, dtype=np.float32)})[0]
        dino = normalize(np.hstack((normalize(raw[:, 0]), normalize(raw[:, 1:].mean(1)))))
        clip = self.clip.encode(paths)
        return dino, clip, clip @ self.clip.topics.T


def _sources(db, root, old, touched):
    refs = defaultdict(list)
    paths = {}
    queries = {}
    dedup = {}
    deferred = []
    preferences = old.get("preferences", {})
    preferred, _, excluded = db.get_user_feedback_maps()
    technical = root / "fusion-excluded.json"
    if technical.is_file():
        excluded.update(json.loads(technical.read_text(encoding="utf-8")))
    for key, album, path in db.conn.execute("""SELECT p.media_key,b.target_album_key,p.thumb_path
        FROM photos p JOIN plan_actions b USING(media_key) JOIN albums a ON a.album_media_key=b.target_album_key
        WHERE b.execution_status='completed' AND p.is_owned=1 AND p.is_archived=0 AND p.is_video=0
        AND a.is_shared=0 AND a.is_thematic_eligible=1 AND p.thumb_path IS NOT NULL ORDER BY p.taken_at_ms,p.media_key"""):
        if key in excluded:
            continue
        paths[key] = Path(path)
        if key not in preferences and key not in preferred:
            refs[album].append(key)
    for (
        a,
        dd,
        p,
    ) in db.conn.execute("""SELECT ap.album_media_key,ap.dedup_key,ap.sample_thumb_path FROM album_photos ap
        JOIN albums a USING(album_media_key) WHERE ap.sample_thumb_path IS NOT NULL AND a.is_shared=0
        AND a.is_thematic_eligible=1 ORDER BY ap.album_media_key,ap.dedup_key"""):
        if len(refs[a]) < 5 and Path(p).is_file():
            paths["sample-" + dd] = Path(p)
            refs[a].append("sample-" + dd)
    for a, g in refs.items():
        if len(g) > 12:
            refs[a] = [g[i] for i in np.linspace(0, len(g) - 1, 12, dtype=int)]
    wanted = set(preferences) | set(preferred) | {k for g in refs.values() for k in g}
    paths = {k: p for k, p in paths.items() if k in wanted and p.is_file()}
    refs = {a: [k for k in group if k in paths] for a, group in refs.items()}
    for (
        key,
        dd,
        p,
        video,
        status,
    ) in db.conn.execute("""SELECT p.media_key,p.dedup_key,p.thumb_path,p.is_video,p.status
        FROM photos p LEFT JOIN vision_analyses v USING(media_key)
        WHERE p.is_owned=1 AND p.is_archived=0 AND p.in_existing_album=0 AND p.is_burst_rep=1
        AND p.status IN ('pending','planned','analyzed') AND COALESCE(v.is_noise,0)=0
        AND COALESCE(p.server_noise_hint,0)=0 ORDER BY p.media_key"""):
        if key in excluded or (
            status == "pending"
            and key not in touched
            and key not in old.get("queries", {})
            and key not in old.get("deferred", [])
        ):
            continue
        if video:
            files = frame_paths(root, key)
            if not all(f.is_file() for f in files):
                if p and Path(p).is_file():
                    paths[key + "#poster"] = Path(p)
                deferred.append(key)
                continue
            frames = [f"{key}#{i}" for i in range(4)]
            paths.update(zip(frames, files, strict=True))
        elif p and Path(p).is_file():
            frames = [key]
            paths[key] = Path(p)
        else:
            deferred.append(key)
            continue
        queries[key] = frames
        dedup[key] = dd
    return (
        paths,
        dict(
            refs=refs,
            queries=queries,
            preferences=preferences,
            dedup=dedup,
            deferred=deferred,
            conflicts={k: old.get("conflicts", {}).get(k, 0) for k in queries},
        ),
        len(deferred),
    )


def _publish(path, meta, cache, keys):
    # Read one bank at a time; raw cached vectors stay independent of the changing corpus mean.
    def bank(column):
        if not keys:
            return np.empty((0, 0), dtype=np.float32)
        raw = np.stack([np.frombuffer(cache.execute(column, (k,)).fetchone()[0], np.float32) for k in keys])
        centered = raw - raw.mean(0)
        single = np.linalg.norm(centered, axis=1) < 1e-6
        centered[single] = raw[single]
        return normalize(centered)

    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with temp.open("wb") as stream:
            np.savez(
                stream,
                meta=json.dumps(meta),
                keys=keys,
                dino=bank("SELECT dino FROM vectors WHERE k=?"),
                clip=bank("SELECT clip FROM vectors WHERE k=?"),
            )
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def update(config, touched=(), *, folder=None, factory=Encoder):
    folder = folder or model_dir(config)
    database = config.resolve_path(config.paths.db_path)
    root = database.parent
    target = root / "fusion-inputs.npz"
    signature = hashlib.sha256(
        json.dumps([VERSION, PREFIXES, SCENES, [digest(folder / n) for n in MODEL_FILES]]).encode()
    ).hexdigest()
    with (
        PipelineLock(root / ".fusion.lock", phase="index"),
        Database(database) as db,
        closing(sqlite3.connect(root / "fusion-cache.db")) as cache,
    ):
        cache.execute(
            "CREATE TABLE IF NOT EXISTS vectors(k TEXT PRIMARY KEY, sig TEXT, dino BLOB, clip BLOB, scores BLOB)"
        )
        old = {}
        if target.exists():
            with np.load(target, allow_pickle=False) as z:
                old = json.loads(z["meta"].item())
        cache.execute("CREATE TABLE IF NOT EXISTS queue(k TEXT PRIMARY KEY)")
        with cache:
            cache.executemany("INSERT OR IGNORE INTO queue VALUES(?)", [(k,) for k in touched])
        paths, meta, deferred = _sources(db, root, old, {r[0] for r in cache.execute("SELECT k FROM queue")})
        cached = dict(cache.execute("SELECT k,sig FROM vectors"))
        stamps = {}
        dirty = []
        for k, p in paths.items():
            st = p.stat()
            stamp = f"{signature}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}:{hashlib.sha256(str(p).encode()).hexdigest()}"
            stamps[k] = stamp
            if cached.get(k) != stamp:
                dirty.append(k)
        model = factory(folder) if dirty else None
        for i in range(0, len(dirty), 12):
            chunk = dirty[i : i + 12]
            d, c, s = model([paths[k] for k in chunk])
            if not all(np.isfinite(x).all() for x in (d, c, s)):
                raise ValueError("Invalid vectors")
            with cache:
                cache.executemany(
                    "INSERT OR REPLACE INTO vectors VALUES(?,?,?,?,?)",
                    [
                        (k, stamps[k], *(np.asarray(v, np.float32).tobytes() for v in triple))
                        for k, triple in zip(chunk, zip(d, c, s, strict=True), strict=True)
                    ],
                )
        keys = sorted(paths)
        marker = hashlib.sha256(json.dumps([meta, stamps], sort_keys=True).encode()).hexdigest()
        changed = marker != old.get("index_id")
        if changed and keys:
            scenes = {}
            for k, frames in {**{n: [n] for n in keys}, **meta["queries"]}.items():
                scores = [
                    np.frombuffer(
                        cache.execute("SELECT scores FROM vectors WHERE k=?", (f,)).fetchone()[0], np.float32
                    )
                    for f in frames
                ]
                scenes[k] = summarize(scores)["scene"]
            meta.update(scenes=scenes, index_id=marker)
            _publish(target, meta, cache, keys)
        elif changed and target.exists():
            # Do not leave old queries eligible after the last input has been removed.
            meta.update(scenes={}, index_id=marker)
            _publish(target, meta, cache, [])
        with cache:
            cache.executemany("DELETE FROM vectors WHERE k=?", [(k,) for k in cached.keys() - paths.keys()])
            if keys:
                cache.execute("DELETE FROM queue")
        return dict(
            encoded=len(dirty), cached=len(keys) - len(dirty), queries=len(meta["queries"]), deferred=deferred
        )


def auto_update(config, touched=()):
    folder = model_dir(config)
    if not folder.is_dir():
        return None
    try:
        return update(config, touched, folder=folder)
    except Exception as error:
        logging.getLogger(__name__).warning("Local vector refresh deferred (%s)", type(error).__name__)
        return None
