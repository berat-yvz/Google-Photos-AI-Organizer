"""Safe Turing-incomplete Allowlist JSON-AST -> Parameterized SQL Smart Album engine (WP-4.4)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from src.database import Database
from src.safety import SafetyViolationError, validate_thematic_album_title

# Strict allowlist mapping logical DSL field names -> safe qualified SQL column expressions
_ALLOWED_FIELDS: dict[str, str] = {
    "primary_domain": "va.primary_domain",
    "social_context": "va.social_context",
    "activity_label": "va.activity_label",
    "theme": "va.theme",
    "is_noise": "va.is_noise",
    "confidence": "va.confidence",
    "geo_city": "p.geo_city",
    "geo_country_code": "p.geo_country_code",
    "mobility_state": "p.mobility_state",
    "is_favorite": "p.is_favorite",
    "source_hint": "p.source_hint",
}

_ALLOWED_OPS: frozenset[str] = frozenset({"eq", "neq", "in", "contains", "gte", "lte"})
_MAX_AST_DEPTH = 6


class SmartAlbumRule(BaseModel):
    """Declarative smart dynamic album definition (strictly date-free title + JSON AST predicate)."""

    album_title: str = Field(min_length=2, max_length=64)
    predicate: dict[str, Any]
    limit: int = Field(default=500, ge=1, le=5000)


class SmartAlbumDslError(ValueError):
    """Raised when a Smart Album JSON AST contains disallowed fields, operators, or excessive depth."""


def compile_predicate_to_sql(
    node: dict[str, Any],
    *,
    _depth: int = 0,
) -> tuple[str, list[Any]]:
    """
    Compile an allowlisted JSON-AST predicate into a parameterized SQLite WHERE clause.
    NEVER uses eval(), exec(), or raw string interpolation of user values (zero SQLi surface).
    """
    if _depth > _MAX_AST_DEPTH:
        raise SmartAlbumDslError(f"Predicate nesting depth exceeds limit ({_MAX_AST_DEPTH}).")
    if not isinstance(node, dict) or not node:
        raise SmartAlbumDslError("Predicate node must be a non-empty JSON object.")

    if "all" in node:
        children = node["all"]
        if not isinstance(children, list) or not children:
            raise SmartAlbumDslError("'all' must be a non-empty list of predicates.")
        clauses: list[str] = []
        params: list[Any] = []
        for child in children:
            c_sql, c_params = compile_predicate_to_sql(child, _depth=_depth + 1)
            clauses.append(f"({c_sql})")
            params.extend(c_params)
        return " AND ".join(clauses), params

    if "any" in node:
        children = node["any"]
        if not isinstance(children, list) or not children:
            raise SmartAlbumDslError("'any' must be a non-empty list of predicates.")
        clauses = []
        params = []
        for child in children:
            c_sql, c_params = compile_predicate_to_sql(child, _depth=_depth + 1)
            clauses.append(f"({c_sql})")
            params.extend(c_params)
        return " OR ".join(clauses), params

    if "not" in node:
        child = node["not"]
        c_sql, c_params = compile_predicate_to_sql(child, _depth=_depth + 1)
        return f"NOT ({c_sql})", c_params

    # Leaf predicate: {"field": "...", "op": "...", "value": ...}
    field_name = str(node.get("field") or "").strip()
    op = str(node.get("op") or "").strip().lower()
    if field_name not in _ALLOWED_FIELDS:
        raise SmartAlbumDslError(f"Disallowed smart-album field: '{field_name}'.")
    if op not in _ALLOWED_OPS:
        raise SmartAlbumDslError(f"Disallowed smart-album operator: '{op}'.")
    if "value" not in node:
        raise SmartAlbumDslError(f"Leaf predicate on '{field_name}' missing 'value'.")

    col = _ALLOWED_FIELDS[field_name]
    val = node["value"]

    if op == "eq":
        return f"{col} = ?", [val]
    if op == "neq":
        return f"{col} != ?", [val]
    if op == "gte":
        return f"{col} >= ?", [val]
    if op == "lte":
        return f"{col} <= ?", [val]
    if op == "contains":
        escaped = str(val).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return f"LOWER(COALESCE({col}, '')) LIKE LOWER(?) ESCAPE '\\'", [f"%{escaped}%"]
    if op == "in":
        if not isinstance(val, list) or not val:
            raise SmartAlbumDslError("'in' operator requires a non-empty list value.")
        ph = ",".join("?" for _ in val)
        return f"{col} IN ({ph})", list(val)

    raise SmartAlbumDslError(f"Unsupported operator: {op}")


def evaluate_smart_album_rule(db: Database, rule: SmartAlbumRule) -> dict[str, Any]:
    """Validate thematic title (date-ban!) and run parameterized SQL query for matching media_keys."""
    ok, reason = validate_thematic_album_title(rule.album_title)
    if not ok:
        raise SafetyViolationError(
            f"Smart album title '{rule.album_title}' violates date-ban policy: {reason}"
        )

    where_sql, params = compile_predicate_to_sql(rule.predicate)
    sql = (
        "SELECT p.media_key, p.dedup_key, p.geo_city, va.theme, va.primary_domain, va.confidence "
        "FROM photos p "
        "JOIN vision_analyses va ON va.media_key = p.media_key "
        f"WHERE ({where_sql}) "
        "ORDER BY COALESCE(p.taken_at_ms, 0) DESC, p.media_key ASC "
        "LIMIT ?"
    )
    rows = db.conn.execute(sql, [*params, int(rule.limit)]).fetchall()
    return {
        "album_title": rule.album_title.strip(),
        "count": len(rows),
        "media_keys": [str(r["media_key"]) for r in rows],
    }
