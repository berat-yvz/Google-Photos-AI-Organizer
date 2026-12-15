"""Outbound PII egress shield and diagnostic/support-bundle redaction helpers."""

from __future__ import annotations

import re
from typing import Any

from src.logging_utils import redact_sensitive_text

_TCKN_RE = re.compile(r"\b[1-9]\d{10}\b")
_TR_IBAN_RE = re.compile(r"(?i)\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b")
_TR_PLATE_RE = re.compile(r"\b(?:0[1-9]|[1-7]\d|8[01])\s+[A-ZÇĞİÖŞÜ]{1,3}\s+\d{2,4}\b")
_CARD_CANDIDATE_RE = re.compile(r"\b(?:\d[ -]?){13,19}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s\-]?)?(?:\(?\d{3}\)?[\s\-]?)\d{3}[\s\-]?\d{2}[\s\-]?\d{2}(?!\d)")

_SENSITIVE_EXPORT_KEYS = frozenset(
    {
        "embedding_blob",
        "centroid_blob",
        "visual_summary",
        "description",
        "file_name",
        "display_name",
        "account",
        "auth_key",
    }
)


def is_valid_tckn(candidate: str) -> bool:
    """Validate 11-digit Turkish Republic Identity Number (TCKN) checksum."""
    if len(candidate) != 11 or not candidate.isdigit() or candidate[0] == "0":
        return False
    digits = [int(ch) for ch in candidate]
    d10 = ((sum(digits[0:9:2]) * 7) - sum(digits[1:8:2])) % 10
    d11 = sum(digits[0:10]) % 10
    return digits[9] == d10 and digits[10] == d11


def is_valid_luhn(digits_only: str) -> bool:
    """Validate payment card candidate using the Luhn checksum algorithm."""
    if not digits_only.isdigit() or not (13 <= len(digits_only) <= 19):
        return False
    total = 0
    rev = digits_only[::-1]
    for idx, ch in enumerate(rev):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


class PiiShield:
    """Deterministic outbound PII scrubber with reversible person-alias pseudonymization."""

    def __init__(
        self,
        *,
        person_name_to_alias: dict[str, str] | None = None,
        extra_deny_terms: list[str] | None = None,
    ) -> None:
        self._alias_patterns: list[tuple[re.Pattern[str], str]] = []
        if person_name_to_alias:
            # Longest names first so full names match before single tokens
            for raw_name, alias in sorted(
                person_name_to_alias.items(),
                key=lambda kv: len(kv[0]),
                reverse=True,
            ):
                cleaned = raw_name.strip()
                if len(cleaned) < 2:
                    continue
                # Match Turkish apostrophe/case suffixes (e.g., "Ahmet'in", "Ayşe'yle")
                pat = re.compile(
                    rf"(?i)\b{re.escape(cleaned)}(?:['’][a-zçğıöşü]+)?\b",
                )
                self._alias_patterns.append((pat, alias))

        self._deny_patterns: list[re.Pattern[str]] = []
        for term in extra_deny_terms or []:
            cleaned = term.strip()
            if len(cleaned) >= 3:
                self._deny_patterns.append(re.compile(rf"(?i)\b{re.escape(cleaned)}\b"))

    def scrub_text(self, text: str) -> str:
        """Scrub PII, secrets, checksummed IDs, plates, IBANs, and known person names."""
        if not text:
            return ""
        out = redact_sensitive_text(text)

        for pat, alias in self._alias_patterns:
            out = pat.sub(alias, out)
        for pat in self._deny_patterns:
            out = pat.sub("[REDACTED_PRIVATE]", out)

        out = _TR_IBAN_RE.sub("[REDACTED_IBAN]", out)
        out = _TR_PLATE_RE.sub("[REDACTED_PLATE]", out)
        out = _TCKN_RE.sub(lambda m: "[REDACTED_TCKN]" if is_valid_tckn(m.group(0)) else m.group(0), out)
        out = _CARD_CANDIDATE_RE.sub(
            lambda m: "[REDACTED_CARD]"
            if is_valid_luhn(re.sub(r"[^0-9]", "", m.group(0)))
            else m.group(0),
            out,
        )
        out = _PHONE_RE.sub("[REDACTED_PHONE]", out)
        return out


def strip_sensitive_export_fields(payload: Any) -> Any:
    """Recursively remove embedding blobs and raw private text from shareable diagnostics.

    Protects against embedding inversion (Vec2Text / CLIP inversion) and PII leakage.
    """
    if isinstance(payload, dict):
        return {
            k: strip_sensitive_export_fields(v)
            for k, v in payload.items()
            if str(k).lower() not in _SENSITIVE_EXPORT_KEYS
        }
    if isinstance(payload, list):
        return [strip_sensitive_export_fields(item) for item in payload]
    if isinstance(payload, str):
        return redact_sensitive_text(payload)
    return payload
