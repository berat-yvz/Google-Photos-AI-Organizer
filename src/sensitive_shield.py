"""Pre-cloud local sensitive-content quarantine and non-destructive synthetic AI provenance detector (WP-4.3)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from src.privacy_shield import is_valid_luhn, is_valid_tckn

_MRZ_WEIGHTS = (7, 3, 1)
_MRZ_LINE_RE = re.compile(r"[A-Z0-9<]{30,44}")
_SENSITIVE_FILENAME_KEYWORDS: tuple[str, ...] = (
    "kimlik",
    "nufus",
    "nüfus",
    "pasaport",
    "passport",
    "ehliyet",
    "epikriz",
    "epokriz",
    "tahlil",
    "recete",
    "reçete",
    "röntgen",
    "rontgen",
    "tomografi",
    "mri_scan",
    "blood_test",
    "kredi_karti",
    "credit_card",
    "iban",
    "sifre",
    "şifre",
    "password",
    "recovery_key",
    "seed_phrase",
)
_DIGIT_11_RE = re.compile(r"(?<!\d)(\d{11})(?!\d)")
_CARD_RE = re.compile(r"(?<!\d)(\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{3,4})(?!\d)")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")

_SYNTHETIC_AI_MARKERS: tuple[str, ...] = (
    "trainedalgorithmicmedia",
    "compositewithtrainedalgorithmicmedia",
    "c2pa",
    "midjourney",
    "dall-e",
    "dalle",
    "stable diffusion",
    "comfyui",
    "automatic1111",
    "invokeai",
    "adobe firefly",
    "ai generated",
)


@dataclass(frozen=True)
class SensitiveVerdict:
    """Local pre-cloud sensitivity decision (quarantine only — NEVER deletes media)."""

    is_sensitive: bool
    reasons: list[str] = field(default_factory=list)
    quarantine_status: str = "sensitive_excluded"


def compute_icao_mrz_check_digit(field_str: str) -> int:
    """Compute ICAO 9303 7-3-1 weighted modulo-10 check digit."""
    total = 0
    for idx, ch in enumerate(field_str.upper()):
        if "0" <= ch <= "9":
            val = ord(ch) - ord("0")
        elif "A" <= ch <= "Z":
            val = ord(ch) - ord("A") + 10
        elif ch == "<":
            val = 0
        else:
            return -1
        total += val * _MRZ_WEIGHTS[idx % 3]
    return total % 10


def has_valid_icao_mrz(text: str) -> bool:
    """Detect ICAO 9303 TD3 (passport 44-char) or TD1 (ID card 30-char) MRZ line via 7-3-1 check digits."""
    if not text:
        return False
    for match in _MRZ_LINE_RE.finditer(text.upper()):
        line = match.group(0)
        # TD3 line 2 (44 chars): doc_no[0:9]+chk[9], dob[13:19]+chk[19], exp[21:27]+chk[27]
        if len(line) == 44 and line[9].isdigit() and line[19].isdigit() and line[27].isdigit():
            c1 = compute_icao_mrz_check_digit(line[0:9]) == int(line[9])
            c2 = compute_icao_mrz_check_digit(line[13:19]) == int(line[19])
            c3 = compute_icao_mrz_check_digit(line[21:27]) == int(line[27])
            if c1 and c2 and c3:
                return True
        # TD1 line 2 (30 chars): dob[0:6]+chk[6], exp[8:14]+chk[14]
        if len(line) == 30 and line[6].isdigit() and line[14].isdigit() and "<" in line:
            c1 = compute_icao_mrz_check_digit(line[0:6]) == int(line[6])
            c2 = compute_icao_mrz_check_digit(line[8:14]) == int(line[14])
            if c1 and c2:
                return True
    return False


def inspect_pre_cloud_sensitivity(
    *,
    file_name: str | None = None,
    description: str | None = None,
    ocr_text: str | None = None,
) -> SensitiveVerdict:
    """
    Inspect photo metadata/OCR locally BEFORE uploading to any cloud VLM (K-063).
    Flags ICAO MRZ passports/IDs, valid TR TCKN, valid Luhn payment cards, IBANs,
    and medical/identity/secret keywords for non-destructive local quarantine (`sensitive_excluded`).
    """
    reasons: list[str] = []
    fname_low = (file_name or "").strip().lower()
    combined = " ".join(s for s in (file_name, description, ocr_text) if s).strip()
    combined_low = combined.lower()

    for kw in _SENSITIVE_FILENAME_KEYWORDS:
        if kw in fname_low or kw in combined_low:
            reasons.append(f"sensitive_keyword:{kw}")
            break

    if has_valid_icao_mrz(combined):
        reasons.append("icao_mrz_document")

    for m in _DIGIT_11_RE.finditer(combined):
        if is_valid_tckn(m.group(1)):
            reasons.append("valid_tr_tckn")
            break

    for m in _CARD_RE.finditer(combined):
        if is_valid_luhn(m.group(1)):
            reasons.append("valid_luhn_payment_card")
            break

    if _IBAN_RE.search(combined.upper()):
        reasons.append("iban_detected")

    return SensitiveVerdict(is_sensitive=bool(reasons), reasons=reasons)


def detect_synthetic_ai_provenance(
    image_path: Path | str,
    *,
    description: str | None = None,
) -> tuple[bool, list[str]]:
    """
    Non-destructive detector for C2PA / IPTC DigitalSourceType / generative AI metadata markers (K-053).
    Reads header bytes safely without heavy ML dependencies.
    """
    hits: list[str] = []
    desc_low = (description or "").lower()
    for marker in _SYNTHETIC_AI_MARKERS:
        if marker in desc_low:
            hits.append(f"desc:{marker}")

    p = Path(image_path)
    if p.exists() and p.is_file():
        # Inspect first 64 KiB + last 16 KiB where EXIF/XMP/PNG tEXt/C2PA JUMBF boxes reside
        try:
            with p.open("rb") as fh:
                head = fh.read(65_536)
                fh.seek(0, 2)
                size = fh.tell()
                tail = b""
                if size > 65_536:
                    fh.seek(max(65_536, size - 16_384))
                    tail = fh.read(16_384)
            text_blob = (head + tail).decode("latin-1", errors="ignore").lower()
            for marker in _SYNTHETIC_AI_MARKERS:
                if marker in text_blob:
                    hits.append(f"meta:{marker}")
        except OSError:
            pass

    dedup = list(dict.fromkeys(hits))
    return bool(dedup), dedup
