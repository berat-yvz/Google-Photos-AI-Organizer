"""Stage only the pinned public ONNX weights, never a user's feature or model cache."""

import hashlib
import shutil
import urllib.request
from pathlib import Path

CLIP = "Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/"
DINO = "Xenova/dinov2-small/resolve/c2bb04a51fab207c420665f1946016107bffc701/"
ARTIFACTS = {
    "dino.onnx": (
        DINO + "onnx/model.onnx",
        "83141175ec78b4ff9a2bb58a4c7c264ba0054d1c2e122e5a8114b79a8d4179ea",
    ),
    "vision.onnx": (
        CLIP + "onnx/vision_model_quantized.onnx",
        "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299",
    ),
    "text_model_quantized.onnx": (
        CLIP + "onnx/text_model_quantized.onnx",
        "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a",
    ),
    "tokenizer.json": (
        CLIP + "tokenizer.json",
        "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
    ),
}


def stage_models(cache: Path, target: Path, *, fetch=False):
    target.mkdir(parents=True, exist_ok=True)
    for name, (remote, expected) in ARTIFACTS.items():
        source = cache / name
        dest = target / name
        if source.is_file():
            shutil.copyfile(source, dest)
        elif fetch:
            with (
                urllib.request.urlopen("https://huggingface.co/" + remote, timeout=180) as response,
                dest.open("wb") as f,
            ):
                shutil.copyfileobj(response, f)
        else:
            raise FileNotFoundError(name)
        with dest.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            dest.unlink()
            raise ValueError("Unexpected model checksum: " + name)
