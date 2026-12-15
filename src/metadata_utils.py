"""Filename date extraction, WhatsApp batch parsing, and media source classification."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

_UUID_STEM_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?:[_-].*)?$",
    re.IGNORECASE,
)
_HEX_BLOB_STEM_RE = re.compile(r"^[0-9a-f]{24,}$", re.IGNORECASE)

_SCREENSHOT_FILENAME_RE = re.compile(
    r"(?:"
    r"screenshot|screen[_\s-]?shot|screencapture|screen[_\s-]?recording|"
    r"ekran[_\s-]?g[oö]r[uü]nt[uü]s[uü]|ekran[_\s-]?kayd[ıi]|"
    r"bildschirmfoto|capture[_\s-]?d['’]?[eé]cran|"
    r"captura[_\s-]?de[_\s-]?(?:pantalla|tela)|"
    r"schermata|schermafbeelding|zrzut[_\s-]?ekranu"
    r")",
    re.IGNORECASE,
)
_WHATSAPP_FILENAME_RE = re.compile(
    r"^(?:IMG|VID)-(\d{8})-WA(\d+)(?:\.[A-Za-z0-9]{1,5})?$",
    re.IGNORECASE,
)
_WHATSAPP_MODERN_FILENAME_RE = re.compile(
    r"^WhatsApp\s+(?:Image|Video)\s+(\d{4})-(\d{2})-(\d{2})\s+at\s+(\d{1,2})\.(\d{2})\.(\d{2})(?:\s*(AM|PM))?",
    re.IGNORECASE,
)
_MESSAGING_FILENAME_RE = re.compile(
    r"^(?:(?:IMG|VID)-\d{8}-WA\d+|WhatsApp\s+(?:Image|Video)\s+\d{4}-\d{2}-\d{2}|photo_\d{4}-\d{2}-\d{2}|signal-\d{4}-\d{2}-\d{2})",
    re.IGNORECASE,
)
RAW_EXTENSIONS: frozenset[str] = frozenset(
    {".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".pef", ".srw"}
)
_PAIR_SUFFIX_RE = re.compile(r"(?:(?:-EDIT|_EDIT|\.MP|\.COVER|~\d+)|(?:\s*\(\d+\)))$", re.IGNORECASE)
_CAMERA_FILENAME_RE = re.compile(
    r"^(?:PXL_|IMG_\d|VID_\d|DSC[_-]?\d|DCIM|MVIMG_|CAM_|20\d{6}[_-]\d{6})",
    re.IGNORECASE,
)
_DIGIT_SEQ_RE = re.compile(r"\d+")


def _valid_datetime_ms(
    year: int,
    month: int,
    day: int,
    hour: int = 0,
    minute: int = 0,
    second: int = 0,
) -> int | None:
    if not (1900 <= year <= 2039):
        return None
    try:
        dt = datetime(year, month, day, hour, minute, second, tzinfo=UTC)
    except ValueError:
        return None
    return int(dt.timestamp() * 1000)


def _parse_time_digits(digits: str) -> tuple[int, int, int] | None:
    """Parse HHMMSS or HHMMSSmmm (e.g. Pixel PXL_YYYYMMDD_HHMMSSmmm) into (H, M, S)."""
    if len(digits) not in (6, 9):
        return None
    hour = int(digits[0:2])
    minute = int(digits[2:4])
    second = int(digits[4:6])
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return hour, minute, second


def _parse_concatenated_datetime(digits: str) -> int | None:
    if len(digits) < 8:
        return None
    year = int(digits[0:4])
    month = int(digits[4:6])
    day = int(digits[6:8])
    hour = int(digits[8:10]) if len(digits) >= 10 else 0
    minute = int(digits[10:12]) if len(digits) >= 12 else 0
    second = int(digits[12:14]) if len(digits) >= 14 else 0
    return _valid_datetime_ms(year, month, day, hour, minute, second)


def parse_date_from_filename(file_name: str | None) -> int | None:
    """
    Extract a plausible capture timestamp (UTC epoch ms) from a media filename.

    Supports formats such as:
    - IMG-20250514-WA0012.jpg
    - PXL_20250514_143022123.jpg
    - Screenshot_2025-05-14-18-20-10.png
    - 20250514_183000.mp4
    - 2025-05-14 18.30.00.jpg
    """
    if not file_name:
        return None

    base = Path(file_name.strip()).name
    stem = Path(base).stem
    if not stem or _UUID_STEM_RE.match(stem) or _HEX_BLOB_STEM_RE.match(stem):
        return None

    # Modern WhatsApp Desktop/iOS/Android: "WhatsApp Image 2025-05-14 at 18.30.05.jpeg" (incl. optional AM/PM)
    wa_modern = _WHATSAPP_MODERN_FILENAME_RE.match(base)
    if wa_modern:
        year = int(wa_modern.group(1))
        month = int(wa_modern.group(2))
        day = int(wa_modern.group(3))
        hour = int(wa_modern.group(4))
        minute = int(wa_modern.group(5))
        second = int(wa_modern.group(6))
        ampm = (wa_modern.group(7) or "").upper()
        if ampm == "PM" and 1 <= hour <= 11:
            hour += 12
        elif ampm == "AM" and hour == 12:
            hour = 0
        ts_ms = _valid_datetime_ms(year, month, day, hour, minute, second)
        if ts_ms is not None:
            return ts_ms

    sequences = [m.group(0) for m in _DIGIT_SEQ_RE.finditer(stem)]
    if not sequences:
        return None

    for idx, seq in enumerate(sequences):
        # Case 1: Concatenated YYYYMMDDHHMMSS (14 digits) or YYYYMMDD... (8-14 digits)
        if len(seq) == 14 or (8 < len(seq) < 14):
            ts_ms = _parse_concatenated_datetime(seq)
            if ts_ms is not None:
                return ts_ms

        # Case 2: 8-digit date YYYYMMDD optionally followed by HHMMSS or HHMMSSmmm
        if len(seq) == 8:
            base_ms = _parse_concatenated_datetime(seq)
            if base_ms is not None:
                if idx + 1 < len(sequences):
                    t_parsed = _parse_time_digits(sequences[idx + 1])
                    if t_parsed is not None:
                        year = int(seq[0:4])
                        month = int(seq[4:6])
                        day = int(seq[6:8])
                        full_ms = _valid_datetime_ms(year, month, day, *t_parsed)
                        if full_ms is not None:
                            return full_ms
                return base_ms

        # Case 3: Separated components YYYY MM DD [HH [MM [SS]]]
        if len(seq) == 4 and 1900 <= int(seq) <= 2039 and idx + 2 < len(sequences):
            m_seq = sequences[idx + 1]
            d_seq = sequences[idx + 2]
            if len(m_seq) == 2 and len(d_seq) == 2:
                year = int(seq)
                month = int(m_seq)
                day = int(d_seq)
                hour = minute = second = 0
                if idx + 3 < len(sequences) and len(sequences[idx + 3]) == 2:
                    h_cand = int(sequences[idx + 3])
                    if 0 <= h_cand <= 23:
                        hour = h_cand
                        if idx + 4 < len(sequences) and len(sequences[idx + 4]) == 2:
                            min_cand = int(sequences[idx + 4])
                            if 0 <= min_cand <= 59:
                                minute = min_cand
                                if idx + 5 < len(sequences) and len(sequences[idx + 5]) == 2:
                                    s_cand = int(sequences[idx + 5])
                                    if 0 <= s_cand <= 59:
                                        second = s_cand
                ts_ms = _valid_datetime_ms(year, month, day, hour, minute, second)
                if ts_ms is not None:
                    return ts_ms

    return None


def extract_whatsapp_batch_info(file_name: str | None) -> tuple[str, int] | None:
    """Parse (YYYYMMDD, sequence_number) from WhatsApp filenames like IMG-20250514-WA0012.jpg."""
    if not file_name:
        return None
    base = Path(file_name.strip()).name
    match = _WHATSAPP_FILENAME_RE.match(base)
    if not match:
        return None
    return match.group(1), int(match.group(2))


def is_unambiguous_screenshot_filename(file_name: str | None) -> bool:
    """Detect unmistakable screenshot filenames across supported languages."""
    if not file_name:
        return False
    return bool(_SCREENSHOT_FILENAME_RE.search(file_name))


def classify_media_source(
    file_name: str | None,
    *,
    is_live_photo: bool = False,
    server_noise_hint: str | None = None,
) -> str:
    """Classify the media origin into a normalized source_hint category."""
    if is_live_photo:
        return "live_camera"
    if (server_noise_hint or "").strip() == "screenshot" or is_unambiguous_screenshot_filename(file_name):
        return "screenshot"

    base = Path((file_name or "").strip()).name
    if not base:
        return "other"
    if _WHATSAPP_FILENAME_RE.match(base) or _WHATSAPP_MODERN_FILENAME_RE.match(base):
        return "whatsapp"
    if _MESSAGING_FILENAME_RE.match(base):
        return "messaging"
    if _CAMERA_FILENAME_RE.match(base):
        return "camera"

    stem = Path(base).stem
    if _UUID_STEM_RE.match(stem) or _HEX_BLOB_STEM_RE.match(stem):
        return "social_dl"
    return "other"


def is_raw_photo_filename(file_name: str | None) -> bool:
    """Return True if filename has a known camera RAW extension (.dng, .cr2, .nef, .arw, etc.)."""
    if not file_name:
        return False
    return Path(file_name.strip()).suffix.lower() in RAW_EXTENSIONS


def normalize_pair_stem(file_name: str | None) -> str:
    """Normalize filename stem for RAW+JPEG and Live Photo / edited-copy pairing."""
    if not file_name:
        return ""
    stem = Path(file_name.strip()).stem
    cleaned = _PAIR_SUFFIX_RE.sub("", stem).strip()
    return cleaned.casefold()


def compute_people_jaccard(set_a: set[str], set_b: set[str]) -> float:
    """Compute Jaccard similarity between two sets of person/pet cluster IDs."""
    if not set_a or not set_b:
        return 0.0
    union_len = len(set_a | set_b)
    if union_len == 0:
        return 0.0
    return len(set_a & set_b) / union_len


def format_people_hint(
    people_entries: list[dict[str, Any]],
    *,
    send_names: bool = False,
) -> str:
    """Format person/pet cluster entries into a privacy-safe hint string."""
    if not people_entries:
        return ""
    labels: list[str] = []
    for entry in people_entries:
        alias = str(entry.get("alias_code") or "").strip()
        raw_label = str(entry.get("label") or "").strip()
        chosen = raw_label if send_names and raw_label else (alias or raw_label)
        if chosen and chosen not in labels:
            labels.append(chosen)
    return ", ".join(labels)
