"""Offline CLIP scene triage. Run with python -m src.scene_review --help."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from src.atomic_io import atomic_write_text

# Stable IDs are also used for cached results. No user metadata enters prompts.
SCENES = {
    "shore": ("Kıyı ve deniz", "a seaside beach or waterfront"),
    "sunset": ("Gün batımı", "a colorful sunset sky"),
    "nature": ("Doğa", "a mountain forest or lake landscape"),
    "park": ("Park ve bahçe", "a public park with trees and green grass"),
    "street": ("Sokaklar", "a city street with buildings"),
    "night": ("Gece ışıkları", "city lights at night"),
    "landmark": ("Tarihi yapılar", "historic architecture or a monument"),
    "road": ("Yolculuk", "a road trip seen through a car window"),
    "transport": ("Toplu taşıma", "the inside of a bus train or airplane"),
    "friends": ("Grup fotoğrafı", "a group of people posing together"),
    "selfie": ("Özçekim", "a close up selfie portrait"),
    "food": ("Yemek", "a meal with food on a table"),
    "home": ("Ev ortamı", "a room at home with furniture"),
    "study": ("Derslik", "a classroom with students and desks"),
    "computer": ("Bilgisayar", "a computer monitor keyboard and desk"),
    "animal": ("Hayvanlar", "a pet cat or dog"),
    "flower": ("Çiçekler", "a close up of flowers"),
    "sports": ("Spor", "a sports game on a field or court"),
    "concert": ("Sahne", "a concert performance on stage"),
    "document": ("Ekran veya belge", "a screenshot or document with text"),
}
PREFIXES = ("a photo of ", "a video frame of ", "an image showing ")
FILES = ("vision.onnx", "text_model_quantized.onnx", "tokenizer.json")
VERSION = "clip-b32-v1"


def normalize(matrix):
    x = np.asarray(matrix, dtype=np.float32)
    lengths = np.linalg.norm(x, axis=-1, keepdims=True)
    if x.ndim != 2 or not np.isfinite(lengths).all() or (lengths < 1e-8).any():
        raise ValueError("Invalid CLIP vectors")
    return x / lengths


def summarize(scores):
    """Require independent frame agreement and a clear top-two margin."""
    scores = np.asarray(scores, dtype=float)
    if scores.shape not in ((1, len(SCENES)), (4, len(SCENES))) or not np.isfinite(scores).all():
        raise ValueError("Invalid frame scores")
    means = scores.mean(0)
    runner, best = means.argsort()[-2:]
    votes = int((scores.argmax(1) == best).sum())
    margin = float(means[best] - means[runner])
    labels = list(SCENES)
    accepted = votes >= (3 if len(scores) == 4 else 1) and margin >= 0.02 and means[best] >= 0.22
    return dict(
        scene=labels[best] if accepted else None,
        votes=votes,
        frames=[labels[j] for j in scores.argmax(1)],
        margin=round(margin, 5),
    )


class Clip:
    def __init__(self, folder: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1

        def session(name):
            return ort.InferenceSession(
                str(folder / name), sess_options=options, providers=["CPUExecutionProvider"]
            )

        tokenizer = Tokenizer.from_file(str(folder / FILES[2]))
        text = session(FILES[1])
        prompts = []
        for prefix in PREFIXES:
            ids = [tokenizer.encode(prefix + phrase).ids for _, phrase in SCENES.values()]
            width = max(map(len, ids))
            batch = np.array([seq + [49407] * (width - len(seq)) for seq in ids], dtype=np.int64)
            prompts.append(normalize(text.run(None, {"input_ids": batch})[0]))
        self.topics = normalize(np.mean(prompts, axis=0))
        del text
        self.vision = session(FILES[0])

    def __call__(self, paths):
        return self.encode(paths) @ self.topics.T

    def encode(self, paths):
        batch = []
        for path in paths:
            with Image.open(path) as image:
                rgb = ImageOps.fit(
                    ImageOps.exif_transpose(image).convert("RGB"), (224, 224), method=Image.Resampling.BICUBIC
                )
                x = (np.asarray(rgb) / 255 - [0.48145466, 0.4578275, 0.40821073]) / [
                    0.26862954,
                    0.26130258,
                    0.27577711,
                ]
                batch.append(x.transpose(2, 0, 1))
        vectors = self.vision.run(None, {"pixel_values": np.asarray(batch, dtype=np.float32)})[0]
        return normalize(vectors)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def review(manifest, models, *, factory=Clip):
    """Input is a JSON mapping of opaque IDs to one or four relative image paths."""
    root = manifest.resolve().parent
    entries = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(entries, dict) or not entries:
        raise ValueError("Empty or invalid manifest")
    version = [VERSION, list(SCENES.items()), PREFIXES, [digest(models / n) for n in FILES]]
    cache = root / ".scene-cache"
    if cache.is_symlink() or cache.resolve().parent != root:
        raise ValueError("External cache")
    cache.mkdir(exist_ok=True)
    engine = None
    results = {}
    hits = 0
    for key, names in entries.items():
        if not isinstance(names, list) or len(names) not in (1, 4):
            raise ValueError("Expected one photo or four frames")
        if any(Path(name).anchor or ".." in Path(name).parts for name in names):
            raise ValueError("External input")
        paths = [(root / name).resolve() for name in names]
        if any(not p.is_relative_to(root) or not p.is_file() for p in paths):
            raise ValueError("Missing or external input")
        signature = json.dumps([version, [digest(p) for p in paths]]).encode()
        target = cache / (hashlib.sha256(signature).hexdigest() + ".json")
        try:
            scores = json.loads(target.read_text(encoding="utf-8"))
            if len(scores) != len(paths):
                raise ValueError
            result = summarize(scores)
            hits += 1
        except (FileNotFoundError, TypeError, ValueError, IndexError):
            if engine is None:
                engine = factory(models)
            scores = np.asarray(engine(paths), dtype=float)
            result = summarize(scores)
            if len(scores) != len(paths):
                raise ValueError("Frame count mismatch") from None
            atomic_write_text(target, json.dumps(scores.tolist()))
        results[key] = result
    return results, hits


def gallery(manifest, results, language):
    """Read-only standalone HTML. Embed only reduced JPEGs, never source paths or IDs."""
    import base64
    import io

    tr = language == "tr"
    root = manifest.resolve().parent
    inputs = json.loads(manifest.read_text(encoding="utf-8"))
    labels = {k: v[0] if tr else k.title() for k, v in SCENES.items()}
    labels[None] = "Belirsiz" if tr else "Uncertain"
    counts = Counter(item["scene"] for item in results.values())
    title = "Sahne incelemesi" if tr else "Scene review"
    summary = (
        "Yerel tahminler · Albümlere yazma kapalı" if tr else "Local predictions · Album writes disabled"
    )
    options = "".join(
        f'<option value="{key}">{labels[key]} · {count}</option>' for key, count in counts.most_common()
    )
    cards = []
    for key, item in results.items():
        label = item["scene"]
        names = inputs[key]
        images = []
        for name, frame in zip(names, item["frames"], strict=True):
            path = (root / name).resolve()
            if not path.is_relative_to(root):
                raise ValueError("External input")
            with Image.open(path) as source:
                thumb = ImageOps.exif_transpose(source).convert("RGB")
                thumb.thumbnail((256, 256))
                buf = io.BytesIO()
                thumb.save(buf, "JPEG", quality=80)
            encoded = base64.b64encode(buf.getvalue()).decode("ascii")
            images.append(
                f'<img loading="lazy" alt="{labels[frame]}" title="{labels[frame]}" src="data:image/jpeg;base64,{encoded}">'
            )
        kind = "video" if len(names) == 4 else "photo"
        votes = f" · {item['votes']}/4" if kind == "video" else ""
        cards.append(
            f'<article data-scene="{label}" data-kind="{kind}"><div>{"".join(images)}</div>{labels[label]}{votes}</article>'
        )
    all_items, photos, videos = ("Tümü", "Fotoğraf", "Video") if tr else ("All", "Photos", "Videos")
    return f"""<!doctype html><html lang="{language}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';img-src data:;style-src 'unsafe-inline';script-src 'unsafe-inline'">
<title>{title}</title><style>
body{{background:#f6f4ed;color:#18372f;margin:4vw;font:16px system-ui}}
h1{{font:normal clamp(32px,5vw,60px) Georgia;margin:0}}
header{{position:sticky;top:0;background:#f6f4ed;padding:12px 0}}
select{{font:inherit;color:inherit;padding:9px;border:1px solid #becfc6;border-radius:8px;margin:3px}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(225px,1fr));gap:18px}}
article div{{background:#152721;display:grid;grid-template-columns:1fr 1fr;border-radius:12px;overflow:hidden;margin-bottom:8px}}
img{{width:100%;height:114px;object-fit:contain}}img:only-child{{grid-column:span 2;height:228px}}
</style><h1>{title}</h1><p>{summary}</p>
<header><select aria-label="{title}" id="scene"><option value="">{all_items}</option>{options}</select>
<select aria-label="{photos} / {videos}" id="kind"><option value="">{all_items}</option>
<option value="photo">{photos}</option><option value="video">{videos}</option></select>
<output>{len(cards)}</output></header><main>{"".join(cards)}</main>
<script>const filters=document.querySelectorAll('select');
function show(){{let n=0;for(const card of document.querySelectorAll('article')){{
card.hidden=Array.from(filters).some(f=>f.value && f.value!==card.dataset[f.id]);
if(!card.hidden)n++;}}document.querySelector('output').textContent=n;}}
filters.forEach(f=>f.onchange=show);show()</script></html>"""


def main():
    parser = argparse.ArgumentParser(description="Offline scene review / Yerel sahne incelemesi")
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--models", required=True, type=Path)
    parser.add_argument("--language", choices=("tr", "en"), default="tr")
    parser.add_argument("--gallery", action="store_true", help="Offline HTML / Çevrimdışı HTML")
    args = parser.parse_args()
    results, hits = review(args.manifest, args.models)
    output = args.manifest.with_suffix(".scenes.json")
    atomic_write_text(output, json.dumps(results, indent=2))
    if args.gallery:
        atomic_write_text(output.with_suffix(".html"), gallery(args.manifest, results, args.language))
    tr = args.language == "tr"
    print("Öğe / önbellek" if tr else "Items / cached", len(results), hits)
    for label, count in Counter(r["scene"] for r in results.values()).most_common():
        print((SCENES[label][0] if tr else label) if label else ("Belirsiz" if tr else "Uncertain"), count)


if __name__ == "__main__":
    main()
