"""Offline tests for WP-4.4: PhotoBackend, 5-stage Takeout matcher, Smart Albums DSL & read-only stdio MCP server."""

from __future__ import annotations

import io
import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from src.backends import (
    LocalFsBackend,
    PhotoReadBackend,
    PhotoRecordDTO,
    TakeoutBackend,
    find_takeout_sidecar_json,
)
from src.database import Database
from src.mcp_server import ReadOnlyMcpServer
from src.models import RpcLibraryItem
from src.safety import SafetyViolationError
from src.smart_albums import (
    SmartAlbumDslError,
    SmartAlbumRule,
    compile_predicate_to_sql,
    evaluate_smart_album_rule,
)


def test_takeout_5stage_sidecar_matcher_and_backends_protocol(tmp_path: Path) -> None:
    tk_dir = tmp_path / "takeout" / "Kapadokya"
    tk_dir.mkdir(parents=True)

    # Stage 1: exact .supplemental-metadata.json
    f1 = tk_dir / "IMG_1001.jpg"
    f1.write_bytes(b"img1")
    (tk_dir / "IMG_1001.jpg.supplemental-metadata.json").write_text(
        json.dumps(
            {
                "photoTakenTime": {"timestamp": "1740000000"},
                "geoDataExif": {"latitude": 38.6431, "longitude": 34.8289},
                "description": "Göreme balonları",
            }
        ),
        encoding="utf-8",
    )

    # Stage 2: 46-char truncated filename sidecar
    long_name = "VERY_LONG_TAKEOUT_FILENAME_EXCEEDING_FIFTY_CHARS_999.jpg"
    f2 = tk_dir / long_name
    f2.write_bytes(b"img2")
    (tk_dir / f"{long_name[:46]}.json").write_text(
        json.dumps({"photoTakenTime": {"timestamp": "1740001000"}, "description": "Uzun dosya"}),
        encoding="utf-8",
    )

    # Stage 3: asymmetric duplicate IMG_2002(1).jpg <-> IMG_2002.jpg(1).json
    f3 = tk_dir / "IMG_2002(1).jpg"
    f3.write_bytes(b"img3")
    (tk_dir / "IMG_2002.jpg(1).json").write_text(
        json.dumps({"photoTakenTime": {"timestamp": "1740002000"}}),
        encoding="utf-8",
    )

    # Stage 4: edited copy IMG_3003-edited.jpg <-> IMG_3003.jpg.json
    f4 = tk_dir / "IMG_3003-edited.jpg"
    f4.write_bytes(b"img4")
    (tk_dir / "IMG_3003.jpg.json").write_text(
        json.dumps({"photoTakenTime": {"timestamp": "1740003000"}}),
        encoding="utf-8",
    )

    assert find_takeout_sidecar_json(f1) == tk_dir / "IMG_1001.jpg.supplemental-metadata.json"
    assert find_takeout_sidecar_json(f2) == tk_dir / f"{long_name[:46]}.json"
    assert find_takeout_sidecar_json(f3) == tk_dir / "IMG_2002.jpg(1).json"
    assert find_takeout_sidecar_json(f4) == tk_dir / "IMG_3003.jpg.json"

    tk_backend = TakeoutBackend(tmp_path / "takeout")
    fs_backend = LocalFsBackend(tmp_path / "takeout")
    assert isinstance(tk_backend, PhotoReadBackend)
    assert isinstance(fs_backend, PhotoReadBackend)

    photos = tk_backend.list_photos()
    assert len(photos) == 4
    by_name = {p.file_name: p for p in photos}
    assert by_name["IMG_1001.jpg"].taken_at_ms == 1_740_000_000_000
    assert by_name["IMG_1001.jpg"].geo_lat == pytest.approx(38.6431, abs=1e-4)
    assert by_name["IMG_2002(1).jpg"].taken_at_ms == 1_740_002_000_000

    # Frozen DTO immutability
    with pytest.raises(FrozenInstanceError):
        by_name["IMG_1001.jpg"].description = "mutated"  # type: ignore[misc]
    assert isinstance(by_name["IMG_1001.jpg"], PhotoRecordDTO)
    assert len(tk_backend.list_albums()) == 1
    assert len(fs_backend.list_photos()) == 4


def test_smart_albums_dsl_blocks_sqli_and_dates_and_evaluates_safely(tmp_path: Path) -> None:
    # 1. Disallowed field (SQLi attempt) rejected immediately
    with pytest.raises(SmartAlbumDslError):
        compile_predicate_to_sql({"field": "1=1; DROP TABLE photos;--", "op": "eq", "value": "x"})
    with pytest.raises(SmartAlbumDslError):
        compile_predicate_to_sql({"field": "theme", "op": "raw_sql", "value": "x"})

    db_path = tmp_path / "smart.db"
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(media_key="S1", dedup_key="DS1", thumbnail_url="https://lh3/S1", is_favorite=True),
                RpcLibraryItem(media_key="S2", dedup_key="DS2", thumbnail_url="https://lh3/S2", is_favorite=False),
            ],
            status_override_map={"S1": "analyzed", "S2": "analyzed"},
        )
        db.conn.execute("UPDATE photos SET geo_city='İstanbul' WHERE media_key='S1'")
        db.conn.execute("UPDATE photos SET geo_city='Ankara' WHERE media_key='S2'")
        db.conn.commit()
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "S1",
                    "visual_summary": "Boğaz kıyısında favori gün batımı",
                    "theme": "Boğaz Manzarası",
                    "suggested_album": "Boğaz",
                    "tags": ["boğaz"],
                    "primary_domain": "nature",
                    "social_context": "none",
                    "activity_label": "yürüyüş",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "fake",
                },
                {
                    "media_key": "S2",
                    "visual_summary": "Anıtkabir ziyareti",
                    "theme": "Mimari",
                    "suggested_album": "Ankara",
                    "tags": ["mimari"],
                    "primary_domain": "architecture_art",
                    "social_context": "none",
                    "activity_label": "gezi",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.90,
                    "model_used": "fake",
                },
            ]
        )

        # 2. Dated title blocked by date-ban!
        with pytest.raises(SafetyViolationError):
            evaluate_smart_album_rule(
                db,
                SmartAlbumRule(
                    album_title="2025 Favori Kareler",
                    predicate={"field": "is_favorite", "op": "eq", "value": 1},
                ),
            )

        # 3. Valid nested JSON AST evaluates safely with bound parameters
        res = evaluate_smart_album_rule(
            db,
            SmartAlbumRule(
                album_title="Favori Doğa Kareleri",
                predicate={
                    "all": [
                        {"field": "is_favorite", "op": "eq", "value": 1},
                        {"field": "primary_domain", "op": "in", "value": ["nature", "travel"]},
                        {"not": {"field": "is_noise", "op": "eq", "value": 1}},
                    ]
                },
            ),
        )
        assert res["count"] == 1
        assert res["media_keys"] == ["S1"]


def test_readonly_mcp_stdio_server_zero_stdout_leak_and_readonly_queries(tmp_path: Path) -> None:
    db_path = tmp_path / "mcp.db"
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [RpcLibraryItem(media_key="M1", dedup_key="DM1", thumbnail_url="https://lh3/M1")],
            status_override_map={"M1": "analyzed"},
        )
        db.save_vision_analyses_batch(
            [
                {
                    "media_key": "M1",
                    "visual_summary": "Kapadokya vadisi sıcak hava balonları",
                    "theme": "Kapadokya",
                    "suggested_album": "Kapadokya Keşifleri",
                    "tags": ["kapadokya", "balon"],
                    "primary_domain": "travel",
                    "social_context": "none",
                    "activity_label": "balon izleme",
                    "is_noise": 0,
                    "noise_type": "none",
                    "confidence": 0.95,
                    "model_used": "fake",
                }
            ]
        )

    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "search_photos", "arguments": {"query": "kapadokya"}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "get_library_stats", "arguments": {}},
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "delete_photo", "arguments": {}},
        },
    ]
    in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    out_buf = io.StringIO()
    err_buf = io.StringIO()

    srv = ReadOnlyMcpServer(db_path)
    srv.serve_stdio(in_stream=in_buf, out_stream=out_buf, err_stream=err_buf)

    # Diagnostic logs went strictly to stderr, stdout is 100% pure JSON-RPC lines
    assert "listening on stdio" in err_buf.getvalue()
    lines = [ln for ln in out_buf.getvalue().splitlines() if ln.strip()]
    assert len(lines) == 5
    resps = [json.loads(ln) for ln in lines]

    # tools/list exposes zero destructive/write tools
    tool_names = {t["name"] for t in resps[1]["result"]["tools"]}
    assert tool_names == {"search_photos", "list_albums", "get_library_stats"}

    # search_photos returned M1 from read-only SQLite
    search_payload = json.loads(resps[2]["result"]["content"][0]["text"])
    assert search_payload["count"] == 1
    assert search_payload["results"][0]["media_key"] == "M1"

    # get_library_stats accurate
    stats_payload = json.loads(resps[3]["result"]["content"][0]["text"])
    assert stats_payload["total_photos"] == 1
    assert stats_payload["analyzed_photos"] == 1

    # Disallowed/destructive tool rejected with isError=True
    assert resps[4]["result"]["isError"] is True
