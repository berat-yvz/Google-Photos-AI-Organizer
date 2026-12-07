"""Phase 3 tests: Google Photos People & Pets indexer, stable aliases, and privacy layer."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.auth_and_scraper import parse_people_links, run_sync_people
from src.config import AppConfig, PathsConfig
from src.database import Database
from src.metadata_utils import compute_people_jaccard, format_people_hint
from src.models import RpcPersonCluster


def test_parse_people_links_extracts_dedups_and_marks_pets():
    raw_links = [
        {"href": "https://photos.google.com/search/_cAF1QipPersonOne", "text": "Alice", "img": "https://lh3/a"},
        {"href": "/search/_cAF1QipPersonOne", "text": "Alice duplicate", "img": None},
        {"href": "/search/_cAF1QipUnnamed", "text": "Add a name", "img": "https://lh3/u"},
        {"href": "/search/_cAF1QipUnnamedTR", "text": "Ad ekle", "img": None},
        {"href": "/people/CLUSTER_PET_1", "text": "Boncuk", "img": "https://lh3/p"},
        {"href": "/albums", "text": "Albums", "img": None},
    ]

    clusters = parse_people_links(raw_links, pet_names=["boncuk"])
    assert len(clusters) == 4
    assert [c.cluster_id for c in clusters] == [
        "_cAF1QipPersonOne",
        "_cAF1QipUnnamed",
        "_cAF1QipUnnamedTR",
        "CLUSTER_PET_1",
    ]
    assert clusters[0].display_name == "Alice"
    assert clusters[0].search_query == "_cAF1QipPersonOne"
    assert clusters[0].is_pet is False

    assert clusters[1].display_name == ""
    assert clusters[2].display_name == ""

    assert clusters[3].display_name == "Boncuk"
    assert clusters[3].search_query == "Boncuk"
    assert clusters[3].is_pet is True


def test_database_people_aliases_and_privacy_isolation(tmp_path: Path):
    with Database(tmp_path / "people.db") as db:
        clusters = [
            RpcPersonCluster(cluster_id="_cP1", search_query="_cP1", display_name="Alice Example"),
            RpcPersonCluster(cluster_id="_cP2", search_query="_cP2", display_name=""),
            RpcPersonCluster(cluster_id="_cPET", search_query="_cPET", display_name="Mırmır", is_pet=True),
        ]
        db.upsert_people_clusters(clusters)
        db.replace_person_cluster_photos("_cP1", {"D1", "D2", "D3"})
        db.replace_person_cluster_photos("_cP2", {"D2"})
        db.replace_person_cluster_photos("_cPET", {"D1"})

        # Re-syncing in a different order must preserve existing alias codes
        db.upsert_people_clusters(
            [
                RpcPersonCluster(cluster_id="_cPET", search_query="_cPET", display_name="Mırmır", is_pet=True),
                RpcPersonCluster(cluster_id="_cP1", search_query="_cP1", display_name="Alice Example"),
                RpcPersonCluster(cluster_id="_cP3", search_query="_cP3", display_name="Bob Example"),
            ]
        )

        # Privacy default: send_names=False NEVER exposes raw display_name in label
        anon_map = db.get_people_map_for_dedup_keys(["D1", "D2"], send_names=False)
        d1_labels = [e["label"] for e in anon_map["D1"]]
        assert "Alice Example" not in d1_labels
        assert "Mırmır" not in d1_labels
        assert set(d1_labels) == {"PERSON_01", "PET_01"}

        # When explicitly allowed: send_names=True returns display_name if present, else alias_code
        named_map = db.get_people_map_for_dedup_keys(["D1", "D2"], send_names=True)
        d1_named = [e["label"] for e in named_map["D1"]]
        assert set(d1_named) == {"Alice Example", "Mırmır"}
        d2_named = [e["label"] for e in named_map["D2"]]
        assert set(d2_named) == {"Alice Example", "PERSON_02"}

        stats = db.get_people_stats()
        assert stats["total_clusters"] == 4
        assert stats["named_clusters"] == 3
        assert stats["pet_clusters"] == 1
        assert stats["linked_photos"] == 3


@pytest.mark.asyncio
async def test_run_sync_people_end_to_end_with_mock_rpc(tmp_path: Path):
    cfg = AppConfig(
        paths=PathsConfig(
            db_path=str(tmp_path / "organizer.db"),
            thumbnails_dir=str(tmp_path / "thumbs"),
            album_samples_dir=str(tmp_path / "samples"),
            contact_sheets_dir=str(tmp_path / "sheets"),
            plan_path=str(tmp_path / "plan.json"),
            plan_preview_path=str(tmp_path / "plan_preview.html"),
            logs_dir=str(tmp_path / "logs"),
        )
    )

    seen_queries: list[tuple[str, int]] = []

    class FakePeopleRpc:
        async def search_library_keys(self, query: str, *, max_pages: int = 5):
            seen_queries.append((query, max_pages))
            if query == "_cA":
                return {"MK1", "MK2"}, {"DK1", "DK2"}
            if query == "_cB":
                return {"MK2", "MK3"}, {"DK2", "DK3"}
            return set(), set()

    discovered = [
        RpcPersonCluster(cluster_id="_cA", search_query="_cA", display_name="Friend A"),
        RpcPersonCluster(cluster_id="_cB", search_query="_cB", display_name="Cat B", is_pet=True),
    ]

    summary = await run_sync_people(
        cfg,
        max_clusters=10,
        max_pages=3,
        rpc_client=FakePeopleRpc(),
        discovered_clusters=discovered,
    )
    assert seen_queries == [("_cA", 3), ("_cB", 3)]
    assert summary["clusters_discovered"] == 2
    assert summary["clusters_synced"] == 2
    assert summary["pet_clusters"] == 1
    assert summary["linked_photos"] == 3

    with Database(cfg.paths.db_path) as db:
        assert db.get_scan_state("last_people_sync_at") is not None
        p_stats = db.get_pipeline_stats()
        assert p_stats["people_clusters_count"] == 2
        assert p_stats["people_linked_photos"] == 3


def test_people_jaccard_and_format_hint():
    assert compute_people_jaccard(set(), {"_c1"}) == 0.0
    assert compute_people_jaccard({"_c1", "_c2"}, {"_c2", "_c3"}) == pytest.approx(1 / 3)

    entries = [
        {"alias_code": "PERSON_01", "label": "Alice"},
        {"alias_code": "PET_01", "label": "Milo"},
    ]
    assert format_people_hint(entries, send_names=False) == "PERSON_01, PET_01"
    assert format_people_hint(entries, send_names=True) == "Alice, Milo"
