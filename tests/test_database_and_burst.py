"""Unit tests for SQLite WAL schema, album dedup matching, and dHash burst grouping."""

from pathlib import Path

from PIL import Image, ImageDraw

from src.contact_sheet import assign_burst_groups, compute_dhash_hex, hamming_distance_hex
from src.database import Database
from src.models import RpcAlbum, RpcAlbumItem, RpcBulkMediaInfo, RpcLibraryItem


def _make_pattern_image(path: Path, *, shift: int = 0, alt_pattern: bool = False) -> None:
    img = Image.new("RGB", (128, 128), (240, 240, 240))
    draw = ImageDraw.Draw(img)
    if not alt_pattern:
        draw.rectangle([16 + shift, 16, 64 + shift, 96], fill=(30, 60, 180))
        draw.ellipse([70, 30, 112, 85], fill=(220, 80, 40))
    else:
        draw.line([(0, 0), (128, 128)], fill=(10, 140, 40), width=12)
        draw.polygon([(20, 110), (110, 110), (65, 20)], fill=(180, 30, 120))
    img.save(path, format="JPEG")


def test_database_schema_and_skip_in_albums_and_rescan_idempotency(tmp_path: Path):
    db_path = tmp_path / "test_organizer.db"
    with Database(db_path) as db:
        albums = [
            RpcAlbum(album_media_key="ALB_OWNED", title="Kamp", item_count=2, is_shared=False),
            RpcAlbum(album_media_key="ALB_SHARED", title="Ortak", item_count=5, is_shared=True),
        ]
        db.upsert_albums(albums)
        db.replace_album_photos(
            "ALB_OWNED",
            [
                RpcAlbumItem(album_item_media_key="AI1", dedup_key="DEDUP_IN_ALBUM", thumb_url="https://lh3/a1"),
            ],
            sample_dedup_keys={"DEDUP_IN_ALBUM"},
            sample_paths={"DEDUP_IN_ALBUM": str(tmp_path / "sample.jpg")},
        )

        albumed = db.get_all_albumed_dedup_keys()
        assert albumed == {"DEDUP_IN_ALBUM"}

        lib_items = [
            RpcLibraryItem(
                media_key="MK_1",
                dedup_key="DEDUP_IN_ALBUM",
                thumbnail_url="https://lh3/1",
                location_name="Bolu",
            ),
            RpcLibraryItem(
                media_key="MK_2",
                dedup_key="DEDUP_FREE",
                thumbnail_url="https://lh3/2",
                location_name="İzmir",
            ),
        ]
        db.upsert_photos_batch(
            [lib_items[0]],
            albumed_dedup_keys=albumed,
            status_override_map={"MK_1": "skipped_in_album"},
        )
        db.upsert_photos_batch([lib_items[1]], albumed_dedup_keys=albumed)
        db.update_photo_metadata_batch(
            [RpcBulkMediaInfo(media_key="MK_2", file_name="IMG_999.jpg", description_full="Sahil")]
        )

        # Simulate MK_2 advancing to 'analyzed' and verify re-scan does not reset status to 'pending'
        db.conn.execute("UPDATE photos SET status = 'analyzed' WHERE media_key = 'MK_2'")
        db.conn.commit()
        db.upsert_photos_batch([lib_items[1]], albumed_dedup_keys=albumed)

        row_mk1 = db.conn.execute("SELECT status, in_existing_album FROM photos WHERE media_key = 'MK_1'").fetchone()
        row_mk2 = db.conn.execute(
            "SELECT status, file_name, description, location_name FROM photos WHERE media_key = 'MK_2'"
        ).fetchone()
        assert row_mk1["status"] == "skipped_in_album"
        assert row_mk1["in_existing_album"] == 1
        assert row_mk2["status"] == "analyzed"
        assert row_mk2["file_name"] == "IMG_999.jpg"
        assert row_mk2["description"] == "Sahil"
        assert row_mk2["location_name"] == "İzmir"

        stats = db.get_pipeline_stats()
        assert stats["total_albums"] == 2
        assert stats["owned_albums"] == 1
        assert stats["shared_albums"] == 1
        assert stats["existing_eligible_albums"] == 1
        assert stats["created_eligible_albums"] == 0
        assert stats["albumed_dedup_keys"] == 1
        assert stats["album_samples_cached"] == 1

        overview = db.list_albums_overview()
        assert len(overview) == 2
        assert db.set_album_thematic_eligible("ALB_OWNED", False) is True
        assert db.set_album_thematic_eligible("NON_EXISTENT", True) is False
        stats_after = db.get_pipeline_stats()
        assert stats_after["eligible_owned_albums"] == 0
        assert stats_after["frozen_owned_albums"] == 1


def test_dhash_and_burst_grouping(tmp_path: Path):
    img1 = tmp_path / "burst1.jpg"
    img2 = tmp_path / "burst2.jpg"
    img3 = tmp_path / "other.jpg"

    _make_pattern_image(img1, shift=0, alt_pattern=False)
    _make_pattern_image(img2, shift=1, alt_pattern=False)
    _make_pattern_image(img3, shift=0, alt_pattern=True)

    h1 = compute_dhash_hex(img1)
    h2 = compute_dhash_hex(img2)
    h3 = compute_dhash_hex(img3)

    assert hamming_distance_hex(h1, h2) <= 5
    assert hamming_distance_hex(h1, h3) > 5

    groups = assign_burst_groups([("MK_A", h1), ("MK_B", h2), ("MK_C", h3)], max_distance=5)
    assert groups["MK_A"][1] is True
    assert groups["MK_B"][1] is False
    assert groups["MK_A"][0] == groups["MK_B"][0]
    assert groups["MK_C"][1] is True
    assert groups["MK_C"][0] != groups["MK_A"][0]
