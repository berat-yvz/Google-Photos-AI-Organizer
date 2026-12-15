"""Hard safety guards: RPC allowlist enforcement and date-based album prohibition."""

from __future__ import annotations

import contextlib
import re
import time
import unicodedata

NOISE_ALBUM_TITLES_SET: frozenset[str] = frozenset(
    {
        "ekran görüntüleri",
        "belgeler ve fişler",
        "tahta ve slayt notları",
        "bulanık ve hatalı çekimler",
        "ürün ve alışveriş referansları",
        "indirilen görseller ve afişler",
        "screenshots",
        "documents and receipts",
        "slides and whiteboards",
        "blurry and accidental shots",
        "product and shopping references",
        "downloaded images and graphics",
    }
)


def is_noise_album_title(title: str | None) -> bool:
    """Return True if title matches a built-in technical/noise album name."""
    if not title:
        return False
    return title.strip().casefold() in NOISE_ALBUM_TITLES_SET


CATCHALL_ALBUM_TITLES_SET: frozenset[str] = frozenset(
    {
        "arşiv",
        "arşivim",
        "arşiv albümüm",
        "arşiv albümü",
        "yedek",
        "yedekler",
        "karışık",
        "genel",
        "genel anılar",
        "yeni albüm",
        "fotoğraflar",
        "fotoğraflarım",
        "favoriler",
        "favorilerim",
        "diğer",
        "tematik koleksiyon",
        "archive",
        "my archive",
        "backup",
        "backups",
        "misc",
        "miscellaneous",
        "general",
        "general memories",
        "new album",
        "untitled",
        "photos",
        "all photos",
        "favorites",
        "other",
        "mixed",
    }
)


def is_catchall_album_title(title: str | None) -> bool:
    """Return True if title is a generic catch-all/archive dump album name."""
    if not title:
        return False
    return title.strip().casefold() in CATCHALL_ALBUM_TITLES_SET


GENERIC_SUGGESTED_TITLES_SET: frozenset[str] = frozenset(
    {
        "seyahat ve geziler",
        "sosyal çevre ve buluşmalar",
        "hobiler ve projeler",
        "günlük yaşam",
        "genel anılar",
        "tematik koleksiyon",
        "travel and sightseeing",
        "friends and social gatherings",
        "hobbies and projects",
        "daily life",
        "general memories",
    }
)


def normalize_epoch_ms(ts: int | float | None) -> int | None:
    """Normalize Unix epoch seconds or milliseconds into milliseconds."""
    if ts is None:
        return None
    val = int(ts)
    if val <= 0:
        return None
    if val < 10_000_000_000:
        return val * 1000
    return val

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
_HOLIDAY_THEMATIC_ALLOW_RE = re.compile(
    r"\b(?:"
    r"doğum\s+günü|dogum\s+gunu|anneler\s+günü|babalar\s+günü|sevgililer\s+günü|"
    r"mezuniyet\s+günü|düğün\s+günü|nişan\s+günü|yılbaşı|yilbasi|"
    r"birthday|graduation\s+day|wedding\s+day|mother['’]?s\s+day|father['’]?s\s+day|valentine['’]?s\s+day"
    r")\b",
    re.IGNORECASE,
)
_SINGLE_EVENT_TEMPORAL_PATTERN = re.compile(
    r"(?:"
    r"(?:\b(?:günü|gunu|haftası|haftasi|hafta\s+sonu)\b\s*$)"
    r"|\b(?:yaz|kış|kis|bahar|ilkbahar|sonbahar|kampüs|kampus|buluşma|bulusma|uçuş|ucus|gezi|etkinlik)\s+(?:günü|gunu|haftası|haftasi)\b"
    r"|\b(?:summer|winter|spring|autumn|fall)\s+day\b"
    r"|\bweekend\s+trip\b"
    r")",
    re.IGNORECASE,
)


def normalize_safety_text(text: str) -> str:
    """Strip zero-width/format characters (Unicode Cf) and apply NFKC normalization."""
    if not text:
        return ""
    without_cf = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    return unicodedata.normalize("NFKC", without_cf)


def normalize_tr_key(text: str) -> str:
    """Turkish-safe casefolding key (handles İ/I/ı and combining dot U+0307 consistently)."""
    norm = normalize_safety_text(text).strip()
    norm = norm.replace("İ", "i").replace("I", "ı")
    folded = norm.casefold().replace("\u0307", "")
    return folded


def validate_thematic_album_title(title: str) -> tuple[bool, str | None]:
    """Verify an album title is purely thematic and contains no dates, months, years, or temporal labels."""
    cleaned = normalize_safety_text(title).strip()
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

    if not _HOLIDAY_THEMATIC_ALLOW_RE.search(cleaned):
        single_event_match = _SINGLE_EVENT_TEMPORAL_PATTERN.search(cleaned)
        if single_event_match:
            return (
                False,
                f"Single-event temporal label '{single_event_match.group(0)}' detected in album title: '{cleaned}'",
            )

    return True, None


_TIMESTAMP_HINT_PATTERN = re.compile(r"(?:^|(?<=[\W_]))(?:19|20)\d{6}(?:[_-]?\d{4,6})?(?=$|[\W_])")


def strip_date_tokens(text: str) -> str:
    """Remove numeric dates, years, quarters, timestamps, and month tokens from text."""
    cleaned = _TIMESTAMP_HINT_PATTERN.sub(" ", normalize_safety_text(text))
    cleaned = _NUMERIC_DATE_PATTERN.sub(" ", cleaned)
    cleaned = _QUARTER_PATTERN.sub(" ", cleaned)
    cleaned = _YEAR_PATTERN.sub(" ", cleaned)
    cleaned = _MONTH_PATTERN.sub(" ", cleaned)
    cleaned = _SEASON_TEMPORAL_PATTERN.sub(" ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -_:,./|")
    return cleaned


def explain_existing_album_eligibility(
    title: str,
    *,
    exclude_dated: bool = True,
    exclude_catchall: bool = True,
    allowlist: list[str] | tuple[str, ...] | set[str] | None = None,
    blocklist: list[str] | tuple[str, ...] | set[str] | None = None,
    source: str = "existing",
    item_count: int | None = None,
    start_ts_ms: int | None = None,
    end_ts_ms: int | None = None,
    exclude_narrow_event_albums: bool = False,
    narrow_event_max_span_days: float = 4.0,
    narrow_event_min_age_days: float = 30.0,
    narrow_event_min_items: int = 10,
    distinct_years: int | None = None,
    now_ts_ms: int | None = None,
) -> tuple[bool, str]:
    """Evaluate existing album eligibility and return (eligible, reason)."""
    cleaned = (title or "").strip()
    if not cleaned:
        return False, "Boş albüm başlığı"

    normalized = cleaned.casefold()
    block_set = {item.strip().casefold() for item in (blocklist or ()) if item and item.strip()}
    if normalized in block_set:
        return False, "blocklist_existing_albums içinde engelli"

    allow_set = {item.strip().casefold() for item in (allowlist or ()) if item and item.strip()}
    if normalized in allow_set:
        return True, "allowlist_existing_albums ile izinli"

    if source == "created_by_tool" and is_noise_album_title(cleaned):
        return True, "Araç tarafından oluşturulan teknik gürültü albümü"

    if exclude_catchall and source == "existing" and is_catchall_album_title(cleaned):
        return False, "Genel/torba albüm başlığı (semantik eşleştirmeden hariç)"

    if exclude_dated:
        is_valid, reason = validate_thematic_album_title(cleaned)
        if not is_valid:
            return False, reason or "Tarih/tekil etkinlik başlığı tespit edildi"

    # Multi-year recurring thematic album exemption (GO-033): distinct_years >= 2 stays active!
    if (
        exclude_narrow_event_albums
        and source == "existing"
        and (distinct_years is None or distinct_years < 2)
    ):
        norm_start = normalize_epoch_ms(start_ts_ms)
        norm_end = normalize_epoch_ms(end_ts_ms)
        if (
            norm_start is not None
            and norm_end is not None
            and norm_end >= norm_start > 0
            and (item_count or 0) >= narrow_event_min_items
        ):
            eff_now_ms = now_ts_ms if now_ts_ms is not None else int(time.time() * 1000)
            span_ms = norm_end - norm_start
            age_ms = eff_now_ms - norm_end
            if (
                span_ms <= narrow_event_max_span_days * 86_400_000
                and age_ms >= narrow_event_min_age_days * 86_400_000
            ):
                span_days = span_ms / 86_400_000
                age_days = age_ms / 86_400_000
                return (
                    False,
                    f"Dar zaman aralıklı eski etkinlik ({span_days:.1f} gün aralık, {age_days:.0f} gün önce)",
                )

    return True, "Aktif tematik albüm"


def is_existing_album_eligible(
    title: str,
    *,
    exclude_dated: bool = True,
    exclude_catchall: bool = True,
    allowlist: list[str] | tuple[str, ...] | set[str] | None = None,
    blocklist: list[str] | tuple[str, ...] | set[str] | None = None,
    source: str = "existing",
    item_count: int | None = None,
    start_ts_ms: int | None = None,
    end_ts_ms: int | None = None,
    exclude_narrow_event_albums: bool = False,
    narrow_event_max_span_days: float = 4.0,
    narrow_event_min_age_days: float = 30.0,
    narrow_event_min_items: int = 10,
    distinct_years: int | None = None,
    now_ts_ms: int | None = None,
) -> bool:
    """Determine whether an existing album is eligible as a living thematic target."""
    eligible, _ = explain_existing_album_eligibility(
        title,
        exclude_dated=exclude_dated,
        exclude_catchall=exclude_catchall,
        allowlist=allowlist,
        blocklist=blocklist,
        source=source,
        item_count=item_count,
        start_ts_ms=start_ts_ms,
        end_ts_ms=end_ts_ms,
        exclude_narrow_event_albums=exclude_narrow_event_albums,
        narrow_event_max_span_days=narrow_event_max_span_days,
        narrow_event_min_age_days=narrow_event_min_age_days,
        narrow_event_min_items=narrow_event_min_items,
        distinct_years=distinct_years,
        now_ts_ms=now_ts_ms,
    )
    return eligible


_TITLE_WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)


def _strip_tr_apostrophe_suffix(token: str) -> str:
    """Strip Turkish apostrophe case suffixes (e.g., Viyana'da -> Viyana, Roma'nın -> Roma)."""
    for sep in ("'", "’"):
        if sep in token:
            head = token.split(sep, 1)[0]
            if len(head) >= 3:
                return head
    return token


def detect_ungrounded_toponyms(
    title: str,
    evidence_geo_counts: dict[str, int],
    total_members: int,
    known_toponyms: frozenset[str] | set[str],
    *,
    min_ratio: float = 0.20,
    alias_expander: object | None = None,
) -> list[str]:
    """
    Detect known geographic toponyms (cities/countries/regions) in a proposed album title
    that lack sufficient cluster geo/location evidence (GO-004).

    Returns a deduplicated list of ungrounded toponym tokens found in `title`.
    """
    cleaned = normalize_safety_text(title).strip()
    if not cleaned or not known_toponyms:
        return []

    raw_words = _TITLE_WORD_RE.findall(cleaned)
    if not raw_words:
        return []

    norm_evidence: dict[str, int] = {}
    for k, cnt in (evidence_geo_counts or {}).items():
        nk = normalize_tr_key(str(k))
        if nk:
            norm_evidence[nk] = max(norm_evidence.get(nk, 0), int(cnt))

    min_members_needed = max(1, int(total_members * max(0.0, float(min_ratio)) + 0.999999))
    if total_members >= 3:
        min_members_needed = max(2, min_members_needed)

    ungrounded: list[str] = []
    seen: set[str] = set()

    # Check bigrams first (e.g., "New York", "San Francisco") and then unigrams
    candidates: list[tuple[str, str]] = []
    norm_words = [normalize_tr_key(_strip_tr_apostrophe_suffix(w)) for w in raw_words]
    for i in range(len(raw_words) - 1):
        bg = f"{norm_words[i]} {norm_words[i + 1]}"
        if bg in known_toponyms:
            candidates.append((f"{raw_words[i]} {raw_words[i + 1]}", bg))
    for raw_w, nw in zip(raw_words, norm_words, strict=True):
        if len(nw) >= 3 and nw in known_toponyms:
            candidates.append((raw_w, nw))

    for display_tok, norm_tok in candidates:
        if norm_tok in seen:
            continue
        seen.add(norm_tok)
        lookup_keys = {norm_tok}
        if callable(alias_expander):
            with contextlib.suppress(Exception):
                lookup_keys.update(normalize_tr_key(str(a)) for a in alias_expander(norm_tok))
        support = max((norm_evidence.get(k, 0) for k in lookup_keys), default=0)
        if support < min_members_needed:
            ungrounded.append(display_tok)

    return ungrounded


def validate_album_title_quality(
    title: str,
    *,
    language: str = "tr",
    existing_titles: list[str] | set[str] | tuple[str, ...] | None = None,
    min_words: int = 1,
    max_words: int = 6,
    max_chars: int = 64,
) -> tuple[bool, str | None]:
    """
    Validate structural and semantic quality of a proposed new album title (GO-005):
    - Must pass strict date/period prohibition (`validate_thematic_album_title`)
    - Must be 1–6 words and <= 64 chars
    - Must not be a generic catch-all or banned placeholder title
    - Must not duplicate an existing album title (Turkish-safe casefold)
    """
    cleaned = normalize_safety_text(title).strip()
    ok, reason = validate_thematic_album_title(cleaned)
    if not ok:
        return False, reason

    if len(cleaned) > max_chars:
        return False, f"Album title too long ({len(cleaned)} > {max_chars} chars): '{cleaned}'"

    words = [w for w in re.split(r"[\s—–|/:]+", cleaned) if w]
    if len(words) < min_words or len(words) > max_words:
        return False, f"Album title word count out of range ({len(words)} not in {min_words}..{max_words}): '{cleaned}'"

    norm_key = normalize_tr_key(cleaned)
    generic_norm = {normalize_tr_key(t) for t in GENERIC_SUGGESTED_TITLES_SET}
    catchall_norm = {normalize_tr_key(t) for t in CATCHALL_ALBUM_TITLES_SET}
    if norm_key in generic_norm or norm_key in catchall_norm:
        return False, f"Generic/catch-all album title rejected: '{cleaned}'"

    if existing_titles:
        existing_norm = {normalize_tr_key(t) for t in existing_titles if t and str(t).strip()}
        if norm_key in existing_norm:
            return False, f"Proposed album title duplicates an existing album: '{cleaned}'"

    _ = language  # Reserved for future language-specific heuristics
    return True, None
