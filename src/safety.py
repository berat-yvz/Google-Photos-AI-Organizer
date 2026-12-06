"""Hard safety guards: RPC allowlist enforcement and date-based album prohibition."""

from __future__ import annotations

import re

READ_RPC_IDS: frozenset[str] = frozenset({"lcxiM", "EzkLib", "EWgK9e", "Z5xsfc", "snAcKc"})
WRITE_RPC_IDS: frozenset[str] = frozenset({"OXvT9d", "E1Cajb"})
SHARED_WRITE_RPC_IDS: frozenset[str] = frozenset({"laUYf"})
FORBIDDEN_RPC_IDS: frozenset[str] = frozenset(
    {
        "XwAOJf",  # Move to trash / restore
        "ycV3Nd",  # Remove items from album
        "LjmOue",  # Remove items from shared album
        "w7TP3c",  # Archive / unarchive
        "StLnCe",  # Move to locked folder
        "Pp2Xxe",  # Remove from locked folder
        "EtUHOe",  # Edit/delete geo metadata
        "DaSgWe",  # Edit item timestamps
        "Ftfh0",   # Favorite/unfavorite
        "AQNOFd",  # Edit description
    }
)


class SafetyViolationError(RuntimeError):
    """Raised whenever a forbidden or unauthorized operation is attempted."""


def assert_rpc_allowed(
    rpcid: str,
    *,
    allow_writes: bool = False,
    allow_shared_writes: bool = False,
) -> None:
    """Ensure the requested batchexecute RPC ID is strictly allowlisted for this execution mode."""
    if rpcid in FORBIDDEN_RPC_IDS:
        raise SafetyViolationError(
            f"Forbidden destructive/mutating RPC '{rpcid}' is permanently blocked by safety policy."
        )

    allowed = set(READ_RPC_IDS)
    if allow_writes:
        allowed.update(WRITE_RPC_IDS)
        if allow_shared_writes:
            allowed.update(SHARED_WRITE_RPC_IDS)

    if rpcid not in allowed:
        if rpcid in SHARED_WRITE_RPC_IDS and allow_writes and not allow_shared_writes:
            raise SafetyViolationError(
                f"Shared-album write RPC '{rpcid}' is disabled (allow_shared_album_writes=false)."
            )
        if rpcid in WRITE_RPC_IDS or rpcid in SHARED_WRITE_RPC_IDS:
            raise SafetyViolationError(
                f"Write RPC '{rpcid}' blocked in read-only mode."
            )
        raise SafetyViolationError(
            f"Unknown/unlisted RPC '{rpcid}' rejected by strict allowlist."
        )


_MONTH_TOKENS = (
    # Turkish months (ascii-folded & full)
    r"ocak", r"şubat", r"subat", r"mart", r"nisan", r"mayıs", r"mayis",
    r"haziran", r"temmuz", r"ağustos", r"agustos", r"eylül", r"eylul",
    r"ekim", r"kasım", r"kasim", r"aralık", r"aralik",
    # Common short Turkish months
    r"oca", r"şub", r"sub", r"nis", r"haz", r"tem", r"ağu", r"agu", r"eyl", r"eki", r"kas", r"ara",
    # English months
    r"january", r"february", r"march", r"april", r"may", r"june", r"july",
    r"august", r"september", r"october", r"november", r"december",
    r"jan", r"feb", r"mar", r"apr", r"jun", r"jul", r"aug", r"sep", r"sept", r"oct", r"nov", r"dec",
)

_MONTH_PATTERN = re.compile(r"\b(?:" + "|".join(_MONTH_TOKENS) + r")\b", re.IGNORECASE)
_YEAR_PATTERN = re.compile(r"\b(?:199\d|20[0-3]\d)\b")
_NUMERIC_DATE_PATTERN = re.compile(
    r"\b(?:\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?|\d{4}[./-]\d{1,2}(?:[./-]\d{1,2})?)\b"
)
_QUARTER_PATTERN = re.compile(r"\bQ[1-4]\s*(?:19|20)\d{2}\b", re.IGNORECASE)
_SEASON_TEMPORAL_PATTERN = re.compile(
    r"\b(?:yaz|kış|kis|ilkbahar|sonbahar|bahar|summer|winter|spring|autumn|fall)\s+(?:anıları|anilari|günleri|gunleri|dönemi|donemi|tatili|memories)\b"
    r"|\b(?:geçen|gecen|bu|önceki|onceki|last|this|next)\s+(?:yıl|yil|sene|ay|hafta|year|month|week)\b"
    r"|\b(?:yaz|kış|kis|ilkbahar|sonbahar|summer|winter|spring|autumn|fall)\s*(?:'?\d{2}|\d{4})\b",
    re.IGNORECASE,
)


def validate_thematic_album_title(title: str) -> tuple[bool, str | None]:
    """Verify an album title is purely thematic and contains no dates, months, years, or temporal labels."""
    cleaned = title.strip()
    if not cleaned:
        return False, "Album title cannot be empty."

    if _NUMERIC_DATE_PATTERN.search(cleaned):
        return False, f"Numeric date pattern detected in album title: '{cleaned}'"

    if _QUARTER_PATTERN.search(cleaned):
        return False, f"Quarter/year pattern detected in album title: '{cleaned}'"

    if _YEAR_PATTERN.search(cleaned):
        return False, f"Year detected in album title: '{cleaned}'"

    month_match = _MONTH_PATTERN.search(cleaned)
    if month_match:
        return False, f"Month name '{month_match.group(0)}' detected in album title: '{cleaned}'"

    temporal_match = _SEASON_TEMPORAL_PATTERN.search(cleaned)
    if temporal_match:
        return False, f"Temporal/seasonal date label '{temporal_match.group(0)}' detected in album title: '{cleaned}'"

    return True, None


_TIMESTAMP_HINT_PATTERN = re.compile(r"(?:^|(?<=[\W_]))(?:19|20)\d{6}(?:[_-]?\d{4,6})?(?=$|[\W_])")


def strip_date_tokens(text: str) -> str:
    """Remove numeric dates, years, quarters, timestamps, and month tokens from text."""
    cleaned = _TIMESTAMP_HINT_PATTERN.sub(" ", text)
    cleaned = _NUMERIC_DATE_PATTERN.sub(" ", cleaned)
    cleaned = _QUARTER_PATTERN.sub(" ", cleaned)
    cleaned = _YEAR_PATTERN.sub(" ", cleaned)
    cleaned = _MONTH_PATTERN.sub(" ", cleaned)
    cleaned = _SEASON_TEMPORAL_PATTERN.sub(" ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -_:,./|")
    return cleaned


def is_existing_album_eligible(
    title: str,
    *,
    exclude_dated: bool = True,
    allowlist: list[str] | tuple[str, ...] | set[str] | None = None,
    blocklist: list[str] | tuple[str, ...] | set[str] | None = None,
) -> bool:
    """Determine whether an existing album is eligible as a living thematic target."""
    cleaned = (title or "").strip()
    if not cleaned:
        return False

    normalized = cleaned.casefold()
    block_set = {item.strip().casefold() for item in (blocklist or ()) if item and item.strip()}
    if normalized in block_set:
        return False

    allow_set = {item.strip().casefold() for item in (allowlist or ()) if item and item.strip()}
    if normalized in allow_set:
        return True

    if exclude_dated:
        is_valid, _ = validate_thematic_album_title(cleaned)
        return is_valid

    return True
