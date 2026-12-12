"""Offline tests: block-wise sharpness guard keeps bokeh/panning frames out of the 'blurry' bin."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from src.config import AppConfig
from src.contact_sheet import compute_blockwise_sharpness, compute_laplacian_sharpness
from src.vision_analyzer import detect_zero_token_noise


def _bokeh_portrait(tmp_path: Path) -> Path:
    """Smooth background with a small, mildly textured but in-focus subject in one grid block."""
    rng = np.random.default_rng(0)
    base = np.full((256, 256), 120.0, dtype=np.float32)
    base[192:256, 192:256] += rng.uniform(-7.0, 7.0, (64, 64))
    path = tmp_path / "bokeh.png"
    Image.fromarray(base.round().astype(np.uint8)).save(path)
    return path


def _uniformly_blurry(tmp_path: Path) -> Path:
    rng = np.random.default_rng(0)
    noise = rng.integers(0, 256, (256, 256)).astype(np.uint8)
    path = tmp_path / "blurry.png"
    Image.fromarray(noise).filter(ImageFilter.GaussianBlur(8)).save(path)
    return path


def _row(path: Path) -> dict:
    return {
        "file_name": "IMG_0001.jpg",
        "thumb_path": str(path),
        "is_video": 0,
        "is_favorite": 0,
        "is_live_photo": 0,
        "sharpness_score": None,
        "server_noise_hint": "",
        "res_width": None,
        "res_height": None,
        "geo_lat": None,
    }


def _cfg(*, guard: bool) -> AppConfig:
    cfg = AppConfig()
    cfg.vision.blur_laplacian_threshold = 28.0
    cfg.vision.blur_block_threshold = 60.0
    cfg.vision.enable_blur_block_guard = guard
    return cfg


def test_blockwise_sharpness_exceeds_global_for_localized_sharp_region(tmp_path: Path) -> None:
    path = _bokeh_portrait(tmp_path)
    assert compute_laplacian_sharpness(path) < 28.0
    assert compute_blockwise_sharpness(path) >= 60.0


def test_bokeh_frame_is_kept_with_guard_and_flagged_without(tmp_path: Path) -> None:
    path = _bokeh_portrait(tmp_path)
    assert detect_zero_token_noise(_row(path), _cfg(guard=True)) is None
    result = detect_zero_token_noise(_row(path), _cfg(guard=False))
    assert result is not None and result[0] == "blurry"


def test_uniformly_blurry_frame_is_still_flagged_with_guard(tmp_path: Path) -> None:
    path = _uniformly_blurry(tmp_path)
    result = detect_zero_token_noise(_row(path), _cfg(guard=True))
    assert result is not None and result[0] == "blurry"
