"""Thumbnail URL formatting, 64-bit dHash burst grouping, and contact-sheet helpers."""

from __future__ import annotations

import contextlib
import hashlib
import io
import re
import warnings
from collections import deque
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import imagehash
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

_LH3_SUFFIX_RE = re.compile(r"=[^/?#]+$")
MAX_SAFE_IMAGE_PIXELS = 89_478_485  # ~89.5 MP (~256 MB uncompressed RGB)
_ALLOWED_IMAGE_FORMATS = frozenset({"JPEG", "PNG", "WEBP", "MPO", "HEIF", "AVIF", "BMP", "GIF"})


@contextlib.contextmanager
def safe_open_image(
    image_path: Path | str,
    *,
    max_pixels: int = MAX_SAFE_IMAGE_PIXELS,
) -> Iterator[Image.Image]:
    """Safely open an image with decompression-bomb enforcement and format allowlisting."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        img = Image.open(image_path)
        try:
            w, h = img.size
            if w <= 0 or h <= 0 or (w * h) > max_pixels:
                raise Image.DecompressionBombError(
                    f"Image dimensions {w}x{h} exceed safe limit ({max_pixels} pixels)."
                )
            fmt = (img.format or "").upper()
            if fmt and fmt not in _ALLOWED_IMAGE_FORMATS:
                raise ValueError(f"Unsupported or disallowed image format: {fmt}")
            yield img
        finally:
            img.close()


def build_sized_thumbnail_url(raw_url: str, size_param: str = "w512-h512-no") -> str:
    """Return a Google Photos thumbnail URL requesting server-side resized output."""
    if not raw_url:
        raise ValueError("raw_url must not be empty")
    base_url = raw_url.split("?")[0]
    cleaned = _LH3_SUFFIX_RE.sub("", base_url)
    return f"{cleaned}={size_param}"


def resolve_sharded_thumb_path(
    thumbs_dir: Path,
    media_key: str,
    *,
    ext: str = ".jpg",
) -> Path:
    """Return 256-bucket sharded thumbnail path: thumbs_dir/<sha1[:2]>/<media_key><ext>."""
    bucket = hashlib.sha1(media_key.encode("utf-8")).hexdigest()[:2]
    norm_ext = ext if ext.startswith(".") else f".{ext}"
    return thumbs_dir / bucket / f"{media_key}{norm_ext}"


def find_existing_thumb_path(thumbs_dir: Path, media_key: str) -> Path | None:
    """Locate an existing thumbnail in either 256-bucket sharded or legacy flat layout."""
    for ext in (".webp", ".jpg", ".jpeg", ".png"):
        sharded = resolve_sharded_thumb_path(thumbs_dir, media_key, ext=ext)
        if sharded.exists() and sharded.stat().st_size > 0:
            return sharded
        flat = thumbs_dir / f"{media_key}{ext}"
        if flat.exists() and flat.stat().st_size > 0:
            return flat
    return None


def compute_thumb_metrics_from_bytes(
    raw_bytes: bytes,
    *,
    hash_size: int = 8,
    compute_sharpness: bool = True,
) -> tuple[str, float | None]:
    """Decode thumbnail bytes once in memory to compute both 64-bit dHash and Laplacian sharpness."""
    buf = io.BytesIO(raw_bytes)
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        img = Image.open(buf)
        try:
            w, h = img.size
            if w <= 0 or h <= 0 or (w * h) > MAX_SAFE_IMAGE_PIXELS:
                raise Image.DecompressionBombError(
                    f"Image dimensions {w}x{h} exceed safe limit ({MAX_SAFE_IMAGE_PIXELS} pixels)."
                )
            fmt = (img.format or "").upper()
            if fmt and fmt not in _ALLOWED_IMAGE_FORMATS:
                raise ValueError(f"Unsupported or disallowed image format: {fmt}")
            rgb_img = img.convert("RGB")
            dhash_hex = str(imagehash.dhash(rgb_img, hash_size=hash_size))
            sharpness: float | None = None
            if compute_sharpness:
                arr = np.asarray(rgb_img.convert("L"), dtype=np.float32)
                ih, iw = arr.shape[:2]
                if ih >= 3 and iw >= 3:
                    if ih >= 64 and iw >= 64:
                        my = max(1, int(ih * 0.10))
                        mx = max(1, int(iw * 0.10))
                        arr = arr[my : ih - my, mx : iw - mx]
                    lap = (
                        -4.0 * arr[1:-1, 1:-1]
                        + arr[:-2, 1:-1]
                        + arr[2:, 1:-1]
                        + arr[1:-1, :-2]
                        + arr[1:-1, 2:]
                    )
                    sharpness = float(lap.var())
                else:
                    sharpness = 0.0
            return dhash_hex, sharpness
        finally:
            img.close()


def compute_dhash_hex(image_path: Path | str, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (16 hex characters) for an image file."""
    with safe_open_image(image_path) as img:
        rgb_img = img.convert("RGB")
        h = imagehash.dhash(rgb_img, hash_size=hash_size)
    return str(h)


def compute_laplacian_sharpness(image_path: Path | str) -> float:
    """Compute discrete 3x3 Laplacian variance on grayscale pixels (inner 80% crop when >= 64px) as a blur metric."""
    with safe_open_image(image_path) as img:
        arr = np.asarray(img.convert("L"), dtype=np.float32)
    h, w = arr.shape[:2]
    if h < 3 or w < 3:
        return 0.0
    if h >= 64 and w >= 64:
        my = max(1, int(h * 0.10))
        mx = max(1, int(w * 0.10))
        arr = arr[my : h - my, mx : w - mx]
    lap = (
        -4.0 * arr[1:-1, 1:-1]
        + arr[:-2, 1:-1]
        + arr[2:, 1:-1]
        + arr[1:-1, :-2]
        + arr[1:-1, 2:]
    )
    return float(lap.var())


def compute_blockwise_sharpness(
    image_path: Path | str,
    *,
    grid: int = 4,
    top_fraction: float = 0.25,
) -> float:
    """Mean Laplacian variance of the sharpest blocks (top ``top_fraction`` of a ``grid``x``grid`` split).

    A global Laplacian variance averages over the whole frame, so portraits with strong bokeh, panning
    shots, or subjects against a smooth sky score low even though a region is tack-sharp. Pooling only the
    sharpest blocks keeps those frames while still flagging uniformly blurry ones.
    """
    with safe_open_image(image_path) as img:
        arr = np.asarray(img.convert("L"), dtype=np.float32)
    h, w = arr.shape[:2]
    g = max(1, int(grid))
    if h < 3 * g or w < 3 * g:
        return compute_laplacian_sharpness(image_path)
    lap = (
        -4.0 * arr[1:-1, 1:-1]
        + arr[:-2, 1:-1]
        + arr[2:, 1:-1]
        + arr[1:-1, :-2]
        + arr[1:-1, 2:]
    )
    lh, lw = lap.shape
    scores: list[float] = []
    for gy in range(g):
        for gx in range(g):
            block = lap[gy * lh // g : (gy + 1) * lh // g, gx * lw // g : (gx + 1) * lw // g]
            if block.size:
                scores.append(float(block.var()))
    if not scores:
        return 0.0
    scores.sort(reverse=True)
    k = max(1, int(round(len(scores) * min(1.0, max(0.0, top_fraction)))))
    return float(np.mean(scores[:k]))


def compute_ui_flatness_ratio(image_path: Path | str, *, diff_threshold: float = 2.0) -> float:
    """Compute fraction of adjacent grayscale pixel pairs that are nearly identical (UI/chat backgrounds)."""
    with safe_open_image(image_path) as img:
        arr = np.asarray(img.convert("L"), dtype=np.float32)
    h, w = arr.shape[:2]
    if h < 2 or w < 2:
        return 0.0
    dx_flat = np.abs(arr[:, 1:] - arr[:, :-1]) <= diff_threshold
    dy_flat = np.abs(arr[1:, :] - arr[:-1, :]) <= diff_threshold
    flat_count = int(dx_flat.sum() + dy_flat.sum())
    total_pairs = int(dx_flat.size + dy_flat.size)
    if total_pairs <= 0:
        return 0.0
    return flat_count / total_pairs


def hamming_distance_hex(hex_a: str, hex_b: str) -> int:
    """Return Hamming distance between two hex hash strings."""
    return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()


def assign_burst_groups(
    items: Iterable[tuple[Any, ...]],
    max_distance: int = 5,
    max_time_gap_seconds: float | None = 180.0,
) -> dict[str, tuple[str, bool]]:
    """
    Group visually near-identical photos by 64-bit dHash Hamming distance and time proximity.

    Args:
        items: Sequence of `(media_key, dhash_hex)` or
            `(media_key, dhash_hex, taken_at_ms, sharpness_score, is_favorite)` tuples.
        max_distance: Maximum Hamming distance (out of 64 bits) to treat as same burst.
        max_time_gap_seconds: Maximum capture-time separation when both timestamps exist
            (`None` or `<= 0` disables the time window).

    Returns:
        Mapping media_key -> (burst_group_id, is_burst_rep).
    """
    max_gap_ms = (
        int(max_time_gap_seconds * 1000)
        if max_time_gap_seconds is not None and max_time_gap_seconds > 0
        else None
    )
    parsed_entries: list[tuple[int, str, int, int | None, float | None, bool]] = []
    for orig_idx, entry in enumerate(items):
        if len(entry) < 2:
            continue
        media_key = str(entry[0])
        hex_hash = str(entry[1] or "")
        taken_at_ms = int(entry[2]) if len(entry) >= 3 and entry[2] is not None else None
        sharpness = float(entry[3]) if len(entry) >= 4 and entry[3] is not None else None
        is_fav = bool(entry[4]) if len(entry) >= 5 and entry[4] is not None else False
        if not hex_hash:
            continue
        try:
            h_int = int(hex_hash, 16)
        except ValueError:
            continue
        parsed_entries.append((orig_idx, media_key, h_int, taken_at_ms, sharpness, is_fav))

    if max_gap_ms is not None:
        parsed_entries.sort(key=lambda e: (e[3] is None, e[3] if e[3] is not None else 0, e[0]))

    timed_leaders: deque[tuple[int, str, int]] = deque()
    untimed_leaders: list[tuple[int, str]] = []
    group_members: dict[str, list[tuple[int, str, bool, float | None]]] = {}

    for orig_idx, media_key, h_int, taken_at_ms, sharpness, is_fav in parsed_entries:
        matched_group: str | None = None
        if max_gap_ms is not None and taken_at_ms is not None:
            cutoff = taken_at_ms - max_gap_ms
            while timed_leaders and timed_leaders[0][2] < cutoff:
                timed_leaders.popleft()
            for leader_int, group_id, _leader_ts in timed_leaders:
                if (h_int ^ leader_int).bit_count() <= max_distance:
                    matched_group = group_id
                    break
            if matched_group is None:
                for leader_int, group_id in untimed_leaders:
                    if (h_int ^ leader_int).bit_count() <= max_distance:
                        matched_group = group_id
                        break
        else:
            for leader_int, group_id, _ in timed_leaders:
                if (h_int ^ leader_int).bit_count() <= max_distance:
                    matched_group = group_id
                    break
            if matched_group is None:
                for leader_int, group_id in untimed_leaders:
                    if (h_int ^ leader_int).bit_count() <= max_distance:
                        matched_group = group_id
                        break

        if matched_group is None:
            matched_group = f"burst_{media_key[:12]}"
            if taken_at_ms is not None:
                timed_leaders.append((h_int, matched_group, taken_at_ms))
            else:
                untimed_leaders.append((h_int, matched_group))

        group_members.setdefault(matched_group, []).append(
            (orig_idx, media_key, is_fav, sharpness)
        )

    assignments: dict[str, tuple[str, bool]] = {}
    for group_id, members in group_members.items():
        best = max(
            members,
            key=lambda m: (
                1 if m[2] else 0,
                m[3] if m[3] is not None else -1.0,
                -m[0],
            ),
        )
        best_key = best[1]
        for _, mkey, _, _ in members:
            assignments[mkey] = (group_id, mkey == best_key)

    return assignments


def cell_coord_label(row_idx: int, col_idx: int) -> str:
    """Return matrix coordinate label such as A1..C3."""
    return f"{chr(ord('A') + row_idx)}{col_idx + 1}"


def choose_grid_dimensions(
    batch_size: int,
    default_rows: int = 3,
    default_cols: int = 3,
) -> tuple[int, int]:
    """Choose a compact (rows, cols) grid layout covering `batch_size` images."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    if batch_size == default_rows * default_cols:
        return default_rows, default_cols
    if batch_size <= 4:
        return (2, 2) if batch_size > 2 else (1, batch_size)
    if batch_size <= 6:
        return (2, 3)
    if batch_size <= 9:
        return (3, 3)
    if batch_size <= 12:
        return (3, 4)
    return (4, 4)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def build_contact_sheet(
    items: list[tuple[str, Path, bool]],
    output_path: Path,
    *,
    rows: int = 3,
    cols: int = 3,
    cell_size: int = 384,
    header_height: int = 34,
    gutter: int = 8,
) -> dict[str, str]:
    """
    Build a high-contrast matrix-labeled contact sheet (A1..C3) JPEG for Gemini Vision.

    Args:
        items: List of (media_key, thumb_path, is_video).
        output_path: Destination JPEG path.

    Returns:
        Mapping of coordinate label (e.g. "A1") -> media_key for populated slots.
    """
    if len(items) > rows * cols:
        raise ValueError(f"Too many items ({len(items)}) for {rows}x{cols} contact sheet")

    slot_w = cell_size
    slot_h = header_height + cell_size
    canvas_w = gutter + cols * (slot_w + gutter)
    canvas_h = gutter + rows * (slot_h + gutter)

    canvas = Image.new("RGB", (canvas_w, canvas_h), (20, 24, 33))
    draw = ImageDraw.Draw(canvas)
    badge_font = _load_font(20)
    tag_font = _load_font(16)

    coord_map: dict[str, str] = {}

    for r in range(rows):
        for c in range(cols):
            idx = r * cols + c
            x0 = gutter + c * (slot_w + gutter)
            y0 = gutter + r * (slot_h + gutter)
            coord = cell_coord_label(r, c)

            if idx >= len(items):
                draw.rectangle([x0, y0, x0 + slot_w, y0 + slot_h], fill=(32, 36, 46))
                draw.text((x0 + slot_w // 2 - 36, y0 + slot_h // 2 - 10), "EMPTY", fill=(110, 118, 132), font=badge_font)
                continue

            media_key, thumb_path, is_video = items[idx]
            coord_map[coord] = media_key

            # Header bar
            draw.rectangle([x0, y0, x0 + slot_w, y0 + header_height], fill=(15, 23, 42))
            draw.rectangle([x0 + 4, y0 + 4, x0 + 60, y0 + header_height - 4], fill=(250, 204, 21))
            draw.text((x0 + 16, y0 + 5), coord, fill=(10, 12, 16), font=badge_font)
            if is_video:
                draw.text((x0 + slot_w - 78, y0 + 8), "[VIDEO]", fill=(248, 113, 113), font=tag_font)

            # Image cell
            try:
                with safe_open_image(thumb_path) as img:
                    fitted = ImageOps.pad(img.convert("RGB"), (cell_size, cell_size), color=(38, 42, 52))
                canvas.paste(fitted, (x0, y0 + header_height))
            except Exception:
                draw.rectangle(
                    [x0, y0 + header_height, x0 + slot_w, y0 + slot_h],
                    fill=(55, 35, 38),
                )
                draw.text(
                    (x0 + 24, y0 + header_height + cell_size // 2 - 10),
                    "UNREADABLE",
                    fill=(248, 180, 180),
                    font=badge_font,
                )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="JPEG", quality=88)
    return coord_map


def build_album_sample_sheet(
    album_rows: list[tuple[str, str, list[Path]]],
    output_path: Path,
    *,
    max_samples: int = 5,
    thumb_size: int = 224,
    gutter: int = 6,
) -> dict[str, str]:
    """
    Render up to 3 existing albums horizontally (R1..R3) with up to 5 sample thumbnails each.

    Returns:
        Mapping of row_id ("R1", "R2", ...) -> album_media_key.
    """
    if not album_rows:
        raise ValueError("album_rows must not be empty")

    label_col_w = 180
    row_header_h = 26
    row_h = row_header_h + thumb_size
    canvas_w = gutter + label_col_w + max_samples * (thumb_size + gutter)
    canvas_h = gutter + len(album_rows) * (row_h + gutter)

    canvas = Image.new("RGB", (canvas_w, canvas_h), (18, 22, 30))
    draw = ImageDraw.Draw(canvas)
    row_font = _load_font(20)
    sub_font = _load_font(15)

    row_map: dict[str, str] = {}
    for r_idx, (album_key, album_title, sample_paths) in enumerate(album_rows):
        row_id = f"R{r_idx + 1}"
        row_map[row_id] = album_key
        y0 = gutter + r_idx * (row_h + gutter)

        draw.rectangle([gutter, y0, gutter + label_col_w - gutter, y0 + row_h], fill=(28, 35, 52))
        draw.rectangle([gutter + 6, y0 + 6, gutter + 54, y0 + 34], fill=(56, 189, 248))
        draw.text((gutter + 14, y0 + 8), row_id, fill=(10, 12, 16), font=row_font)
        short_title = album_title[:18] + ("…" if len(album_title) > 18 else "")
        draw.text((gutter + 8, y0 + 46), short_title, fill=(226, 232, 240), font=sub_font)

        for s_idx in range(max_samples):
            x0 = gutter + label_col_w + s_idx * (thumb_size + gutter)
            draw.rectangle([x0, y0, x0 + thumb_size, y0 + row_header_h], fill=(15, 23, 42))
            draw.text((x0 + 8, y0 + 4), f"{row_id}-{s_idx + 1}", fill=(203, 213, 225), font=sub_font)
            if s_idx < len(sample_paths):
                try:
                    with safe_open_image(sample_paths[s_idx]) as img:
                        fitted = ImageOps.pad(img.convert("RGB"), (thumb_size, thumb_size), color=(38, 42, 52))
                    canvas.paste(fitted, (x0, y0 + row_header_h))
                except Exception:
                    draw.rectangle([x0, y0 + row_header_h, x0 + thumb_size, y0 + row_h], fill=(55, 35, 38))
            else:
                draw.rectangle([x0, y0 + row_header_h, x0 + thumb_size, y0 + row_h], fill=(32, 36, 46))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="JPEG", quality=86)
    return row_map
