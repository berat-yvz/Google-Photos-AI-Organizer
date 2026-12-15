"""Open-standards data portability exporters: ISO 16684-1 XMP, RFC 7946 GeoJSON, RFC 8493 BagIt & SQLite VACUUM INTO (WP-4.1)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from src.atomic_io import atomic_write_text
from src.database import Database
from src.privacy_shield import strip_sensitive_export_fields
from src.taxonomy import (
    TaxonomyConcept,
    build_hierarchical_subject_path,
    resolve_concept_for_terms,
)

_NS_X = "adobe:ns:meta/"
_NS_RDF = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
_NS_DC = "http://purl.org/dc/elements/1.1/"
_NS_LR = "http://ns.adobe.com/lightroom/1.0/"
_NS_IPTC_EXT = "http://iptc.org/std/Iptc4xmpExt/2008-02-29/"

ET.register_namespace("x", _NS_X)
ET.register_namespace("rdf", _NS_RDF)
ET.register_namespace("dc", _NS_DC)
ET.register_namespace("lr", _NS_LR)
ET.register_namespace("Iptc4xmpExt", _NS_IPTC_EXT)


def build_xmp_sidecar_xml(
    *,
    description: str,
    subjects: list[str],
    hierarchical_subjects: list[str] | None = None,
    iptc_cv_terms: list[tuple[str, str]] | None = None,
) -> str:
    """Build an ISO 16684-1 compliant RDF/XML XMP sidecar string (Immich/Lightroom/digiKam compatible)."""
    xmpmeta = ET.Element(f"{{{_NS_X}}}xmpmeta")
    rdf = ET.SubElement(xmpmeta, f"{{{_NS_RDF}}}RDF")
    desc = ET.SubElement(rdf, f"{{{_NS_RDF}}}Description", {f"{{{_NS_RDF}}}about": ""})

    if description:
        dc_desc = ET.SubElement(desc, f"{{{_NS_DC}}}description")
        alt = ET.SubElement(dc_desc, f"{{{_NS_RDF}}}Alt")
        li = ET.SubElement(alt, f"{{{_NS_RDF}}}li", {"xml:lang": "x-default"})
        li.text = description

    clean_subjects = list(dict.fromkeys(s.strip() for s in subjects if s and s.strip()))
    if clean_subjects:
        dc_subj = ET.SubElement(desc, f"{{{_NS_DC}}}subject")
        bag = ET.SubElement(dc_subj, f"{{{_NS_RDF}}}Bag")
        for s in clean_subjects:
            li = ET.SubElement(bag, f"{{{_NS_RDF}}}li")
            li.text = s

    clean_hier = list(dict.fromkeys(h.strip() for h in (hierarchical_subjects or ()) if h and h.strip()))
    if clean_hier:
        lr_hier = ET.SubElement(desc, f"{{{_NS_LR}}}hierarchicalSubject")
        bag = ET.SubElement(lr_hier, f"{{{_NS_RDF}}}Bag")
        for h in clean_hier:
            li = ET.SubElement(bag, f"{{{_NS_RDF}}}li")
            li.text = h

    if iptc_cv_terms:
        cv_about = ET.SubElement(desc, f"{{{_NS_IPTC_EXT}}}AboutCvTerm")
        bag = ET.SubElement(cv_about, f"{{{_NS_RDF}}}Bag")
        for cv_id, cv_name in iptc_cv_terms:
            li = ET.SubElement(bag, f"{{{_NS_RDF}}}li", {f"{{{_NS_RDF}}}parseType": "Resource"})
            el_id = ET.SubElement(li, f"{{{_NS_IPTC_EXT}}}CvTermId")
            el_id.text = cv_id
            el_name = ET.SubElement(li, f"{{{_NS_IPTC_EXT}}}CvTermName")
            alt = ET.SubElement(el_name, f"{{{_NS_RDF}}}Alt")
            li_n = ET.SubElement(alt, f"{{{_NS_RDF}}}li", {"xml:lang": "x-default"})
            li_n.text = cv_name

    xml_body = ET.tostring(xmpmeta, encoding="unicode")
    return f'<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>\n{xml_body}\n<?xpacket end="w"?>\n'


def export_xmp_sidecars(
    db: Database,
    output_dir: Path,
    *,
    concepts: list[TaxonomyConcept] | None = None,
    language: str = "tr",
) -> dict[str, Any]:
    """Export one ISO 16684-1 .xmp sidecar per analyzed photo (non-destructive, PII-free)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    rows = db.conn.execute(
        """
        SELECT va.media_key, va.visual_summary, va.primary_domain, va.activity_label,
               va.theme, va.tags_json, va.suggested_album, p.file_name, p.geo_city,
               pa.target_album_title
        FROM vision_analyses va
        LEFT JOIN photos p ON p.media_key = va.media_key
        LEFT JOIN plan_actions pa ON pa.media_key = va.media_key
        WHERE va.is_noise = 0
        ORDER BY va.media_key ASC
        """
    ).fetchall()

    exported = 0
    for r in rows:
        mk = str(r["media_key"])
        try:
            tags = [str(t) for t in json.loads(r["tags_json"] or "[]") if str(t).strip()]
        except Exception:
            tags = []
        subjects = [*tags]
        for extra in (r["theme"], r["activity_label"], r["geo_city"], r["target_album_title"]):
            if extra and str(extra).strip():
                subjects.append(str(extra).strip())

        hier: list[str] = []
        iptc_terms: list[tuple[str, str]] = []
        dom = str(r["primary_domain"] or "other")
        if dom and dom != "other":
            hier.append(f"{dom}|{r['theme']}" if r["theme"] else dom)
        if concepts:
            matched = resolve_concept_for_terms(concepts, subjects, language=language)
            if matched is not None:
                hier.append(build_hierarchical_subject_path(concepts, matched.id, language=language))
                if matched.iptc_cv_uri:
                    lbl = matched.pref_label.get(language) or next(iter(matched.pref_label.values()), matched.id)
                    iptc_terms.append((matched.iptc_cv_uri, lbl))

        xml_text = build_xmp_sidecar_xml(
            description=str(r["visual_summary"] or ""),
            subjects=subjects,
            hierarchical_subjects=hier,
            iptc_cv_terms=iptc_terms,
        )
        raw_stem = Path(str(r["file_name"] or mk)).name
        safe_stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", raw_stem).replace("..", "_").strip(" .") or "photo"
        safe_mk = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", mk).replace("..", "_").strip(" .") or "item"
        out_file = (output_dir / f"{safe_stem}.{safe_mk}.xmp").resolve()
        if not out_file.is_relative_to(output_dir.resolve()):
            raise ValueError(f"Unsafe XMP output path rejected for media_key={mk!r}")
        atomic_write_text(out_file, xml_text, encoding="utf-8")
        exported += 1

    return {"format": "xmp", "output_dir": str(output_dir), "exported_count": exported}


def export_geojson(db: Database, output_path: Path) -> dict[str, Any]:
    """Export geotagged photos as an RFC 7946 GeoJSON FeatureCollection (PII/embedding-free)."""
    rows = db.conn.execute(
        """
        SELECT p.media_key, p.geo_lat, p.geo_lon, p.geo_city, p.geo_country_name,
               p.mobility_state, p.taken_at_ms, va.theme, va.primary_domain,
               pa.target_album_title
        FROM photos p
        LEFT JOIN vision_analyses va ON va.media_key = p.media_key
        LEFT JOIN plan_actions pa ON pa.media_key = p.media_key
        WHERE p.geo_lat IS NOT NULL AND p.geo_lon IS NOT NULL
        ORDER BY COALESCE(p.taken_at_ms, 0) ASC, p.media_key ASC
        """
    ).fetchall()

    features: list[dict[str, Any]] = []
    for r in rows:
        props = strip_sensitive_export_fields(
            {
                "media_key": str(r["media_key"]),
                "geo_city": r["geo_city"] or "",
                "geo_country_name": r["geo_country_name"] or "",
                "mobility_state": r["mobility_state"] or "",
                "taken_at_ms": r["taken_at_ms"],
                "theme": r["theme"] or "",
                "primary_domain": r["primary_domain"] or "other",
                "target_album_title": r["target_album_title"] or "",
            }
        )
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [round(float(r["geo_lon"]), 6), round(float(r["geo_lat"]), 6)],
                },
                "properties": props,
            }
        )

    fc = {"type": "FeatureCollection", "features": features}
    atomic_write_text(output_path, json.dumps(fc, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"format": "geojson", "output_path": str(output_path), "feature_count": len(features)}


def backup_sqlite_database(db_path: Path, backup_path: Path) -> dict[str, Any]:
    """Perform a consistent online backup using SQLite VACUUM INTO and verify with PRAGMA integrity_check."""
    src_resolved = db_path.resolve()
    dst_resolved = backup_path.resolve()
    if src_resolved == dst_resolved:
        raise ValueError("Backup path must not be the same file as the source database.")

    backup_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".vacuum_backup_", suffix=".db", dir=str(backup_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        # SQLite VACUUM INTO requires the destination file not to exist yet
        tmp_path.unlink(missing_ok=True)
        escaped = str(tmp_path.resolve()).replace("'", "''")
        src_conn = sqlite3.connect(str(db_path), timeout=30.0)
        try:
            src_conn.execute(f"VACUUM INTO '{escaped}'")
        finally:
            src_conn.close()

        chk_conn = sqlite3.connect(str(tmp_path), timeout=30.0)
        try:
            res = chk_conn.execute("PRAGMA integrity_check").fetchone()
            integrity = str(res[0]) if res else "unknown"
        finally:
            chk_conn.close()

        if integrity.lower() != "ok":
            raise RuntimeError(f"Backup SQLite integrity_check failed: {integrity}")
        os.replace(tmp_path, backup_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return {
        "backup_path": str(backup_path),
        "bytes": backup_path.stat().st_size,
        "integrity": integrity,
    }


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65_536), b""):
            h.update(chunk)
    return h.hexdigest()


def export_bagit_archive(
    db: Database,
    output_dir: Path,
    *,
    plan_path: Path | None = None,
    taxonomy_path: Path | None = None,
) -> dict[str, Any]:
    """Create an RFC 8493 BagIt archive with SHA-256 payload & tag manifests for long-term bit-rot safety."""
    data_dir = output_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Consistent SQLite snapshot via VACUUM INTO
    db_snap = data_dir / "organizer_snapshot.db"
    backup_sqlite_database(db.db_path, db_snap)

    # 2. GeoJSON export inside data/
    geojson_out = data_dir / "photos.geojson"
    export_geojson(db, geojson_out)

    # 3. Optional plan.json and taxonomy.yaml copies
    if plan_path is not None and plan_path.exists():
        atomic_write_text(data_dir / "plan.json", plan_path.read_text(encoding="utf-8"), encoding="utf-8")
    if taxonomy_path is not None and taxonomy_path.exists():
        atomic_write_text(data_dir / "taxonomy.yaml", taxonomy_path.read_text(encoding="utf-8"), encoding="utf-8")

    # 4. Payload manifest (manifest-sha256.txt)
    payload_files = sorted(p for p in data_dir.rglob("*") if p.is_file())
    manifest_lines: list[str] = []
    total_bytes = 0
    for p in payload_files:
        rel = p.relative_to(output_dir).as_posix()
        digest = _sha256_file(p)
        manifest_lines.append(f"{digest}  {rel}")
        total_bytes += p.stat().st_size

    atomic_write_text(
        output_dir / "bagit.txt",
        "BagIt-Version: 1.0\nTag-File-Character-Encoding: UTF-8\n",
        encoding="utf-8",
    )
    atomic_write_text(
        output_dir / "bag-info.txt",
        (
            f"Bagging-Date: {datetime.now(UTC).date().isoformat()}\n"
            f"Payload-Oxum: {total_bytes}.{len(payload_files)}\n"
            "Source-Organization: Google-Photos-AI-Organizer\n"
        ),
        encoding="utf-8",
    )
    atomic_write_text(
        output_dir / "manifest-sha256.txt",
        "\n".join(manifest_lines) + "\n",
        encoding="utf-8",
    )

    # 5. Tag manifest (tagmanifest-sha256.txt)
    tag_files = [output_dir / "bagit.txt", output_dir / "bag-info.txt", output_dir / "manifest-sha256.txt"]
    tag_lines = [f"{_sha256_file(tf)}  {tf.name}" for tf in tag_files]
    atomic_write_text(
        output_dir / "tagmanifest-sha256.txt",
        "\n".join(tag_lines) + "\n",
        encoding="utf-8",
    )
    return {
        "format": "bagit",
        "output_dir": str(output_dir),
        "payload_files": len(payload_files),
        "payload_bytes": total_bytes,
    }


def verify_bagit_archive(archive_dir: Path) -> dict[str, Any]:
    """Verify an RFC 8493 BagIt archive's SHA-256 payload and tag manifests (bit-rot detector)."""
    errors: list[str] = []
    checked = 0

    for manifest_name in ("manifest-sha256.txt", "tagmanifest-sha256.txt"):
        mpath = archive_dir / manifest_name
        if not mpath.exists():
            errors.append(f"Missing required manifest: {manifest_name}")
            continue
        for raw_line in mpath.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                errors.append(f"Malformed line in {manifest_name}: {line}")
                continue
            expected_hash, rel_path = parts[0].lower(), parts[1].strip()
            target = (archive_dir / rel_path).resolve()
            if not target.is_relative_to(archive_dir.resolve()) or not target.is_file():
                errors.append(f"Missing payload/tag file: {rel_path}")
                continue
            actual_hash = _sha256_file(target)
            checked += 1
            if actual_hash != expected_hash:
                errors.append(
                    f"SHA-256 mismatch for {rel_path}: expected {expected_hash[:12]}..., got {actual_hash[:12]}..."
                )

    return {"valid": len(errors) == 0, "checked_files": checked, "errors": errors}
