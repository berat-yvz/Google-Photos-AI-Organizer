"""W3C SKOS-compatible hierarchical taxonomy evolution and validation (WP-4.1)."""

from __future__ import annotations

import contextlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

from src.safety import normalize_tr_key, validate_thematic_album_title

CORE_PRIMARY_DOMAINS: frozenset[str] = frozenset(
    {
        "travel",
        "nature",
        "campus_work",
        "social_family",
        "celebration",
        "food_cafe",
        "pet_wildlife",
        "hobby_tech",
        "architecture_art",
        "home_daily",
        "portrait_selfie",
        "utility_noise",
        "other",
    }
)


class TaxonomyValidationError(ValueError):
    """Raised when taxonomy.yaml violates SKOS S14, acyclicity, or date-ban rules."""


class TaxonomyConcept(BaseModel):
    """Single W3C SKOS concept extending one of the 13 core PrimaryDomains."""

    id: str = Field(min_length=2, max_length=64)
    broader: str = Field(min_length=2, max_length=64)
    pref_label: dict[str, str] = Field(default_factory=dict)
    alt_labels: dict[str, list[str]] = Field(default_factory=dict)
    hidden_labels: dict[str, list[str]] = Field(default_factory=dict)
    iptc_cv_uri: str | None = None


class TaxonomyDocument(BaseModel):
    """Root schema for optional taxonomy.yaml."""

    version: int = 1
    concepts: list[TaxonomyConcept] = Field(default_factory=list)


def validate_taxonomy(concepts: list[TaxonomyConcept]) -> list[str]:
    """
    Validate W3C SKOS invariants on a list of TaxonomyConcepts (GO-050):
    1. Unique concept IDs (and cannot overwrite core PrimaryDomain IDs).
    2. Valid `broader` target (must reference a core PrimaryDomain or another declared concept).
    3. Strictly acyclic `broader` graph (no self-loops or multi-hop cycles).
    4. SKOS S14: non-empty unique `pref_label` per language (no duplicate pref_label within same language).
    5. Deterministic date-ban (`validate_thematic_album_title`) on all `pref_label` & `alt_labels`.

    Returns a list of human-readable error strings (empty list means valid).
    """
    errors: list[str] = []
    by_id: dict[str, TaxonomyConcept] = {}
    for c in concepts:
        cid = c.id.strip()
        if cid in CORE_PRIMARY_DOMAINS:
            errors.append(f"Concept id '{cid}' cannot redefine a core PrimaryDomain.")
        if cid in by_id:
            errors.append(f"Duplicate concept id: '{cid}'.")
        else:
            by_id[cid] = c

    # Track SKOS S14 per-language unique prefLabel across scheme
    seen_pref_by_lang: dict[str, dict[str, str]] = {}

    for c in concepts:
        cid = c.id.strip()
        broader = c.broader.strip()
        if broader not in CORE_PRIMARY_DOMAINS and broader not in by_id:
            errors.append(f"Concept '{cid}' references unknown broader '{broader}'.")

        if not c.pref_label:
            errors.append(f"Concept '{cid}' must define at least one pref_label.")

        for lang, raw_lbl in c.pref_label.items():
            lang_k = lang.strip().lower()
            lbl = (raw_lbl or "").strip()
            if not lbl:
                errors.append(f"Concept '{cid}' has empty pref_label for language '{lang_k}'.")
                continue
            ok, reason = validate_thematic_album_title(lbl)
            if not ok:
                errors.append(f"Concept '{cid}' pref_label[{lang_k}] violates date-ban: {reason}")
            norm_lbl = normalize_tr_key(lbl)
            lang_map = seen_pref_by_lang.setdefault(lang_k, {})
            if norm_lbl in lang_map:
                errors.append(
                    f"SKOS S14 violation: duplicate pref_label '{lbl}' ({lang_k}) shared by "
                    f"'{lang_map[norm_lbl]}' and '{cid}'."
                )
            else:
                lang_map[norm_lbl] = cid

        for lang, alt_list in c.alt_labels.items():
            for raw_alt in alt_list:
                alt = (raw_alt or "").strip()
                if not alt:
                    continue
                ok, reason = validate_thematic_album_title(alt)
                if not ok:
                    errors.append(f"Concept '{cid}' alt_label[{lang}] violates date-ban: {reason}")

    # Acyclicity check (DFS over broader chain)
    for cid in by_id:
        visited: set[str] = set()
        cur = cid
        while cur in by_id:
            if cur in visited:
                errors.append(f"Cycle detected in broader hierarchy involving '{cid}'.")
                break
            visited.add(cur)
            cur = by_id[cur].broader.strip()

    return errors


def load_taxonomy_yaml(path: Path) -> TaxonomyDocument:
    """Load and validate an optional taxonomy.yaml file; raises TaxonomyValidationError on invalid rules."""
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    # Catch duplicate pref_label keys if someone passed a list instead of str (SKOS S14)
    doc = TaxonomyDocument.model_validate(raw)
    errs = validate_taxonomy(doc.concepts)
    if errs:
        raise TaxonomyValidationError("; ".join(errs))
    return doc


def resolve_concept_for_terms(
    concepts: list[TaxonomyConcept],
    terms: list[str],
    *,
    language: str = "tr",
) -> TaxonomyConcept | None:
    """Match a photo's tags/activity/theme against SKOS pref/alt/hidden labels (Turkish-safe)."""
    if not concepts or not terms:
        return None
    norm_terms = {normalize_tr_key(t) for t in terms if t and str(t).strip()}
    if not norm_terms:
        return None

    lang = (language or "tr").strip().lower()
    best_concept: TaxonomyConcept | None = None
    best_score = 0
    for c in concepts:
        score = 0
        pref = c.pref_label.get(lang) or next(iter(c.pref_label.values()), "")
        if pref and normalize_tr_key(pref) in norm_terms:
            score += 3
        for lbl in (*c.alt_labels.get(lang, ()), *c.alt_labels.get("en", ())):
            if lbl and normalize_tr_key(lbl) in norm_terms:
                score += 2
        for lbl in (*c.hidden_labels.get(lang, ()), *c.hidden_labels.get("en", ())):
            if lbl and normalize_tr_key(lbl) in norm_terms:
                score += 1
        if score > best_score:
            best_score = score
            best_concept = c
    return best_concept


def build_hierarchical_subject_path(
    concepts: list[TaxonomyConcept],
    concept_id: str,
    *,
    language: str = "tr",
) -> str:
    """Build Lightroom/digiKam `lr:hierarchicalSubject` pipe-delimited path (e.g. 'hobby_tech|Fotoğrafçılık')."""
    by_id = {c.id: c for c in concepts}
    lang = (language or "tr").strip().lower()
    chain: list[str] = []
    seen: set[str] = set()
    cur = concept_id
    while cur and cur not in seen:
        seen.add(cur)
        if cur in by_id:
            c = by_id[cur]
            lbl = c.pref_label.get(lang) or next(iter(c.pref_label.values()), c.id)
            chain.append(lbl)
            cur = c.broader
        else:
            chain.append(cur)
            break
    chain.reverse()
    return "|".join(chain)


def discover_sub_concept_candidates(
    rows: list[Any],
    *,
    target_domains: frozenset[str] = frozenset({"other", "hobby_tech"}),
    min_bucket_size: int = 50,
    max_concepts: int = 8,
) -> list[dict[str, Any]]:
    """
    Offline TnT-LLM preparation helper (GO-046): inspects `other`/`hobby_tech` rows once >= `min_bucket_size`
    accumulate and extracts 3-8 high-frequency, date-free candidate sub-concepts for taxonomy evolution.
    """
    bucket = [
        r
        for r in rows
        if str(r.get("primary_domain") if isinstance(r, dict) else r["primary_domain"]) in target_domains
    ]
    if len(bucket) < int(min_bucket_size):
        return []

    term_counts: Counter[str] = Counter()
    display_by_norm: dict[str, str] = {}
    domain_by_norm: dict[str, Counter[str]] = {}

    for r in bucket:
        dom = str(r.get("primary_domain") if isinstance(r, dict) else r["primary_domain"])
        act = str((r.get("activity_label") if isinstance(r, dict) else r["activity_label"]) or "").strip()
        tags_raw = r.get("tags_json") if isinstance(r, dict) else r["tags_json"]
        terms = [act] if act else []
        if tags_raw:
            with contextlib.suppress(Exception):
                terms.extend(str(t) for t in json.loads(tags_raw))
        for t in terms:
            cleaned = t.strip()
            if len(cleaned) < 3:
                continue
            ok, _ = validate_thematic_album_title(cleaned)
            if not ok:
                continue
            nk = normalize_tr_key(cleaned)
            term_counts[nk] += 1
            display_by_norm.setdefault(nk, cleaned)
            domain_by_norm.setdefault(nk, Counter())[dom] += 1

    candidates: list[dict[str, Any]] = []
    for nk, cnt in term_counts.most_common(max_concepts):
        if cnt < 3:
            continue
        broader = domain_by_norm[nk].most_common(1)[0][0]
        candidates.append(
            {
                "id": f"sub_{nk.replace(' ', '_')[:32]}",
                "broader": broader,
                "label": display_by_norm[nk],
                "support_count": cnt,
            }
        )
    return candidates
