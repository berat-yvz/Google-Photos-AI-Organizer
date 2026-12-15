"""Offline tests for WP-4.1: SKOS taxonomy validation, TnT-LLM discovery, XMP, GeoJSON, BagIt & VACUUM INTO."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from src.database import Database
from src.exporters import (
    backup_sqlite_database,
    export_bagit_archive,
    export_geojson,
    export_xmp_sidecars,
    verify_bagit_archive,
)
from src.models import RpcLibraryItem
from src.taxonomy import (
    TaxonomyConcept,
    TaxonomyValidationError,
    build_hierarchical_subject_path,
    discover_sub_concept_candidates,
    load_taxonomy_yaml,
    validate_taxonomy,
)


def test_skos_taxonomy_validation_rejects_cycles_s14_and_dated_labels(tmp_path: Path) -> None:
    # 1. Valid SKOS hierarchy extending core PrimaryDomain 'hobby_tech'
    valid = [
        TaxonomyConcept(
            id="analog_photo",
            broader="hobby_tech",
            pref_label={"tr": "Analog Fotoğrafçılık", "en": "Analog Photography"},
            alt_labels={"tr": ["film kamera", "35mm"]},
            iptc_cv_uri="http://cv.iptc.org/newscodes/subjectcode/01012000",
        ),
        TaxonomyConcept(
            id="darkroom",
            broader="analog_photo",
            pref_label={"tr": "Karanlık Oda Baskı", "en": "Darkroom Printing"},
        ),
    ]
    assert validate_taxonomy(valid) == []
    assert build_hierarchical_subject_path(valid, "darkroom", language="tr") == (
        "hobby_tech|Analog Fotoğrafçılık|Karanlık Oda Baskı"
    )

    # 2. Cycle in broader chain -> rejected!
    cyclic = [
        TaxonomyConcept(id="c_a", broader="c_b", pref_label={"tr": "Alfa Hobi"}),
        TaxonomyConcept(id="c_b", broader="c_a", pref_label={"tr": "Beta Hobi"}),
    ]
    errs_cyc = validate_taxonomy(cyclic)
    assert any("Cycle" in e for e in errs_cyc)

    # 3. SKOS S14 duplicate pref_label in same language -> rejected!
    dup_pref = [
        TaxonomyConcept(id="c_1", broader="hobby_tech", pref_label={"tr": "Kahve Demleme"}),
        TaxonomyConcept(id="c_2", broader="food_cafe", pref_label={"tr": "kahve demleme"}),
    ]
    errs_s14 = validate_taxonomy(dup_pref)
    assert any("SKOS S14" in e for e in errs_s14)

    # 4. Date-ban violation in pref_label -> rejected via load_taxonomy_yaml!
    bad_yaml = tmp_path / "taxonomy.yaml"
    bad_yaml.write_text(
        """
version: 1
concepts:
  - id: bad_date
    broader: travel
    pref_label:
      tr: "2025 Yaz Tatili"
""",
        encoding="utf-8",
    )
    with pytest.raises(TaxonomyValidationError):
        load_taxonomy_yaml(bad_yaml)


def test_discover_sub_concept_candidates_requires_bucket_threshold() -> None:
    rows = [
        {
            "primary_domain": "hobby_tech",
            "activity_label": "3d baskı",
            "tags_json": json.dumps(["3d yazıcı", "filament", "model"]),
        }
        for _ in range(55)
    ]
    assert discover_sub_concept_candidates(rows[:20], min_bucket_size=50) == []
    cands = discover_sub_concept_candidates(rows, min_bucket_size=50, max_concepts=5)
    assert len(cands) >= 3
    assert all(c["broader"] == "hobby_tech" for c in cands)


def test_exporters_xmp_geojson_vacuum_backup_and_bagit_bitrot_detection(tmp_path: Path) -> None:
    db_path = tmp_path / "organizer.db"
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key="EXP1",
                    dedup_key="DEXP1",
                    thumbnail_url="https://lh3.googleusercontent.com/EXP1",
                    location_coords=[41.0082, 28.9784],
                    location_name="İstanbul",
                    timestamp=1_740_000_000_000,
                )
            ],
            status_override_map={"EXP1": "analyzed"},
        )
        db.conn.execute(
            "UPDATE photos SET file_name='IMG_001.jpg', geo_city='İstanbul', geo_country_name='Türkiye' WHERE media_key='EXP1'"
        )
        db.conn.commit()
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "EXP1",
                    "visual_summary": "35mm analog fotoğraf makinesi ile boğaz çekimi",
                    "theme": "Analog Fotoğrafçılık",
                    "suggested_album": "Analog Fotoğrafçılık",
                    "tags": ["35mm", "analog", "boğaz"],
                    "primary_domain": "hobby_tech",
                    "social_context": "none",
                    "activity_label": "film kamera",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.94,
                    "model_used": "fake",
                }
            ]
        )

        concepts = [
            TaxonomyConcept(
                id="analog_photo",
                broader="hobby_tech",
                pref_label={"tr": "Analog Fotoğrafçılık"},
                alt_labels={"tr": ["35mm", "film kamera"]},
                iptc_cv_uri="http://cv.iptc.org/newscodes/subjectcode/01012000",
            )
        ]

        # 1. XMP sidecar export (valid XML with dc:subject, lr:hierarchicalSubject & IPTC CVterm)
        xmp_res = export_xmp_sidecars(db, tmp_path / "xmp", concepts=concepts, language="tr")
        assert xmp_res["exported_count"] == 1
        xmp_file = next((tmp_path / "xmp").glob("*.xmp"))
        xmp_txt = xmp_file.read_text(encoding="utf-8")
        assert "hobby_tech|Analog Fotoğrafçılık" in xmp_txt
        assert "http://cv.iptc.org/newscodes/subjectcode/01012000" in xmp_txt
        # Strip xpacket PIs and parse strict XML
        xml_inner = "\n".join(line for line in xmp_txt.splitlines() if not line.startswith("<?xpacket"))
        root = ET.fromstring(xml_inner)
        assert root.tag.endswith("xmpmeta")

        # 2. RFC 7946 GeoJSON export (lon, lat ordering & no embedding/PII leak)
        geo_path = tmp_path / "photos.geojson"
        geo_res = export_geojson(db, geo_path)
        assert geo_res["feature_count"] == 1
        fc = json.loads(geo_path.read_text(encoding="utf-8"))
        assert fc["type"] == "FeatureCollection"
        assert fc["features"][0]["geometry"]["coordinates"] == [28.9784, 41.0082]
        assert "embedding_blob" not in fc["features"][0]["properties"]

        # 3. VACUUM INTO backup + integrity_check
        bak_res = backup_sqlite_database(db_path, tmp_path / "backups" / "snapshot.db")
        assert bak_res["integrity"] == "ok"
        assert bak_res["bytes"] > 0

        # 4. RFC 8493 BagIt archive + SHA-256 verification + bit-rot tamper detection!
        bag_dir = tmp_path / "archive_bag"
        bag_res = export_bagit_archive(db, bag_dir)
        assert bag_res["payload_files"] >= 2
        v_ok = verify_bagit_archive(bag_dir)
        assert v_ok["valid"] is True
        assert v_ok["checked_files"] >= 5

        # Corrupt 1 byte in data/photos.geojson -> verify_bagit_archive MUST detect bit-rot!
        gj = bag_dir / "data" / "photos.geojson"
        gj.write_text(gj.read_text(encoding="utf-8") + " ", encoding="utf-8")
        v_bad = verify_bagit_archive(bag_dir)
        assert v_bad["valid"] is False
        assert any("SHA-256 mismatch" in e for e in v_bad["errors"])
