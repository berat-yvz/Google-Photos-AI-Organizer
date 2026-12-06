"""Unit tests for batchexecute wrb.fr envelope parsing, RPC parsers, and bisection."""

import json

import pytest

from src.contact_sheet import build_sized_thumbnail_url
from src.gphotos_rpc import (
    ApiRequestError,
    BisectionStats,
    GPhotosRpcClient,
    MissingPayloadError,
    apply_with_bisection,
    parse_album_items_page,
    parse_albums_page,
    parse_bulk_media_info,
    parse_library_timeline_page,
    parse_wrb_fr_response,
)
from src.safety import SafetyViolationError


def test_parse_wrb_fr_valid_response():
    inner = [[["ALB1", ["https://lh3.googleusercontent.com/cover"], None, None, None, None, ["ACT1"], {"72930366": [None, "Kamp ve Doğa", None, 42, False]}]], None]
    envelope = [["wrb.fr", "Z5xsfc", json.dumps(inner), None, None, None, "generic"]]
    body = f")]}}'\n\n123\n{json.dumps(envelope)}\n"
    parsed = parse_wrb_fr_response(body, "Z5xsfc")
    albums, next_page = parse_albums_page(parsed)
    assert next_page is None
    assert len(albums) == 1
    assert albums[0].album_media_key == "ALB1"
    assert albums[0].title == "Kamp ve Doğa"
    assert albums[0].item_count == 42
    assert albums[0].is_shared is False


def test_parse_wrb_fr_error_code_is_non_retryable():
    envelope = [["wrb.fr", "E1Cajb", None, None, None, [3], "generic"]]
    body = f")]}}'\n{json.dumps(envelope)}\n"
    with pytest.raises(ApiRequestError) as exc_info:
        parse_wrb_fr_response(body, "E1Cajb")
    assert exc_info.value.retryable is False
    assert exc_info.value.code == 3


def test_parse_wrb_fr_missing_payload_raises_missing_payload():
    envelope = [["wrb.fr", "E1Cajb", None, None, None, None, "generic"]]
    body = f")]}}'\n{json.dumps(envelope)}\n"
    with pytest.raises(MissingPayloadError):
        parse_wrb_fr_response(body, "E1Cajb")


def test_parse_shared_album_and_items_media_vs_dedup_key():
    albums_raw = [
        [
            [
                "ALB_SHARED",
                ["https://lh3.googleusercontent.com/s_cover"],
                None,
                None,
                None,
                None,
                ["OWNER_1"],
                {"72930366": [None, "Paylaşılan Gezi", None, 15, True, "AUTH_XYZ"]},
            ]
        ],
        "NEXT_ALB_PAGE",
    ]
    albums, next_cursor = parse_albums_page(albums_raw)
    assert next_cursor == "NEXT_ALB_PAGE"
    assert albums[0].is_shared is True
    assert albums[0].auth_key == "AUTH_XYZ"

    album_items_raw = [
        None,
        [
            ["ALB_SCOPED_KEY_1", ["https://lh3.googleusercontent.com/item1", 800, 600], 1700000000, "DEDUP_KEY_ABC"],
        ],
        "NEXT_ITEM_PAGE",
    ]
    items, item_cursor = parse_album_items_page(album_items_raw)
    assert item_cursor == "NEXT_ITEM_PAGE"
    assert len(items) == 1
    assert items[0].album_item_media_key == "ALB_SCOPED_KEY_1"
    assert items[0].dedup_key == "DEDUP_KEY_ABC"


def test_parse_library_timeline_page_and_bulk_info():
    lib_raw = [
        [
            [
                "AF1Qip_MEDIA_1",
                ["https://lh3.googleusercontent.com/p/photo1=w500-h500", 4000, 3000],
                1710000000000,
                "DEDUP_KEY_ABC",
                10800000,
                1710000050000,
                None,
                [],
                None,
                None,
                None,
                None,
                [0],
                False,
                None,
                {
                    "396644657": ["Kapadokya balon turu"],
                    "129168200": [None, [[38.64, 34.82], None, None, None, [[None, [["Nevşehir"]]]]]],
                },
            ]
        ],
        "CURSOR_2",
        "1710000000000",
    ]
    items, cursor, last_ts = parse_library_timeline_page(lib_raw)
    assert cursor == "CURSOR_2"
    assert last_ts == 1710000000000
    assert len(items) == 1
    assert items[0].media_key == "AF1Qip_MEDIA_1"
    assert items[0].dedup_key == "DEDUP_KEY_ABC"
    assert items[0].is_owned is True
    assert items[0].description_short == "Kapadokya balon turu"
    assert items[0].location_name == "Nevşehir"

    bulk_raw = [
        [
            None,
            [
                ["AF1Qip_MEDIA_1", [None, None, "Sabah balon kalkışı", "IMG_2025.jpg", None, None, None, None, None, 2450123]],
            ],
        ]
    ]
    infos = parse_bulk_media_info(bulk_raw)
    assert len(infos) == 1
    assert infos[0].file_name == "IMG_2025.jpg"
    assert infos[0].description_full == "Sabah balon kalkışı"
    assert infos[0].size_bytes == 2450123


def test_build_sized_thumbnail_url():
    assert (
        build_sized_thumbnail_url("https://lh3.googleusercontent.com/pw/ABC=w800-h600-no?authuser=0", "w384-h384-c")
        == "https://lh3.googleusercontent.com/pw/ABC=w384-h384-c"
    )
    assert (
        build_sized_thumbnail_url("https://lh3.googleusercontent.com/pw/XYZ", "w384-h384-c")
        == "https://lh3.googleusercontent.com/pw/XYZ=w384-h384-c"
    )


@pytest.mark.asyncio
async def test_apply_with_bisection_isolates_single_bad_key():
    bad_key = "KEY_7"

    async def fake_write(batch: list[str]) -> None:
        if bad_key in batch:
            raise ApiRequestError("Rejected item", rpcid="E1Cajb", code=3, retryable=False)

    keys = [f"KEY_{i}" for i in range(10)]
    stats = BisectionStats()
    outcome = await apply_with_bisection(fake_write, keys, stats=stats)
    assert outcome.failed_items == [bad_key]
    assert sorted(outcome.applied_items) == sorted(k for k in keys if k != bad_key)
    assert stats.rejected == 1


@pytest.mark.asyncio
async def test_rpc_client_blocks_write_in_readonly_mode():
    class DummyPage:
        url = "https://photos.google.com/"

    client = GPhotosRpcClient(DummyPage(), allow_writes=False)
    with pytest.raises(SafetyViolationError):
        await client.create_album("Test Album")
    with pytest.raises(SafetyViolationError):
        await client.make_api_request("XwAOJf", [])


@pytest.mark.asyncio
async def test_extract_wiz_global_data_from_dom_script_when_window_undefined():
    class FakeIsolatedPage:
        url = "https://photos.google.com/"
        waited_selector = None

        async def wait_for_selector(self, selector: str, state: str = "attached", timeout: int = 10_000):
            self.waited_selector = selector

        async def evaluate(self, expression: str, arg=None, *, isolated_context: bool = True):
            assert isolated_context is True
            assert 'script[data-id="_gd"]' in expression
            return {
                "at": "SNlM0e_TOKEN",
                "f_sid": "123456789",
                "bl": "boq_photosuiserver_2026",
                "path": "/_/PhotosUi/",
                "account": "user@example.com",
                "rapt": None,
                "pathname": "/",
            }

    page = FakeIsolatedPage()
    client = GPhotosRpcClient(page, allow_writes=False)
    gdata = await client.extract_wiz_global_data()
    assert page.waited_selector == 'script[data-id="_gd"]'
    assert gdata.at == "SNlM0e_TOKEN"
    assert gdata.f_sid == "123456789"
    assert gdata.bl == "boq_photosuiserver_2026"
    assert gdata.account == "user@example.com"
