"""Thumbnail URL formatting, 64-bit dHash burst grouping, and contact-sheet helpers."""

from __future__ import annotations

import re
from pathlib import Path

import imagehash
from PIL import Image

_LH3_SUFFIX_RE = re.compile(r"=[^/?#]+$")


def build_sized_thumbnail_url(raw_url: str, size_param: str = "w384-h384-c") -> str:
    """Return a Google Photos thumbnail URL requesting server-side resized output."""
    if not raw_url:
        raise ValueError("raw_url must not be empty")
    base_url = raw_url.split("?")[0]
    cleaned = _LH3_SUFFIX_RE.sub("", base_url)
    return f"{cleaned}={size_param}"


def compute_dhash_hex(image_path: Path | str, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (16 hex characters) for an image file."""
    with Image.open(image_path) as img:
        rgb_img = img.convert("RGB")
        h = imagehash.dhash(rgb_img, hash_size=hash_size)
    return str(h)


def hamming_distance_hex(hex_a: str, hex_b: str) -> int:
    """Return Hamming distance between two hex hash strings."""
    return (int(hex_a, 16) ^ int(hex_b, 16)).bit_count()


def assign_burst_groups(
    items: list[tuple[str, str]],
    max_distance: int = 5,
) -> dict[str, tuple[str, bool]]:
    """
    Group visually near-identical photos by 64-bit dHash Hamming distance.

    Args:
        items: List of (media_key, dhash_hex) pairs in discovery order.
        max_distance: Maximum Hamming distance (out of 64 bits) to treat as same burst.

    Returns:
        Mapping media_key -> (burst_group_id, is_burst_rep).
    """
    leaders: list[tuple[str, int, str]] = []  # (rep_media_key, hash_int, group_id)
    assignments: dict[str, tuple[str, bool]] = {}

    for media_key, hex_hash in items:
        if not hex_hash:
            continue
        try:
            h_int = int(hex_hash, 16)
        except ValueError:
            continue

        matched_group: str | None = None
        for _, leader_int, group_id in leaders:
            if (h_int ^ leader_int).bit_count() <= max_distance:
                matched_group = group_id
                break

        if matched_group is not None:
            assignments[media_key] = (matched_group, False)
        else:
            group_id = f"burst_{media_key[:12]}"
            leaders.append((media_key, h_int, group_id))
            assignments[media_key] = (group_id, True)

    return assignments
