"""Offline tests for WP-2.5: geo normalization, event/trip segmentation, metadata utils & RPC hardening."""

from __future__ import annotations

import asyncio
import json

import pytest

from src.event_segmenter import (
    infer_cluster_archetype,
    segment_photo_moments,
    segment_trip_episodes,
)
from src.geo_intelligence import (
    HomeBase,
    classify_mobility_state,
    infer_home_bases,
    normalize_wgs84_coords,
)
from src.gphotos_rpc import (
    ApiRequestError,
    GPhotosRpcClient,
    parse_wrb_fr_response,
)
from src.metadata_utils import (
    classify_media_source,
    is_raw_photo_filename,
    normalize_pair_stem,
    parse_date_from_filename,
)


def test_normalize_wgs84_filters_null_island_and_decodes_uint32_e7_overflow() -> None:
    assert normalize_wgs84_coords(0.0, 0.0) is None
    assert normalize_wgs84_coords(0, 0) is None

    # San Francisco (37.7749, -122.4194) with negative longitude wrapped as uint32 E7
    wrapped_lon = (2**32) - 1_224_194_000
    norm = normalize_wgs84_coords(377_749_000, wrapped_lon)
    assert norm is not None
    assert norm[0] == pytest.approx(37.7749, abs=1e-4)
    assert norm[1] == pytest.approx(-122.4194, abs=1e-4)


def test_infer_home_bases_uses_3d_nvector_across_antimeridian_and_is_order_invariant() -> None:
    day_ms = 86_400_000
    t0 = 1_740_000_000_000
    recs = [
        {"media_key": f"E{d}", "geo_lat": -16.8, "geo_lon": 179.95, "taken_at_ms": t0 + d * day_ms}
        for d in range(4)
    ] + [
        {"media_key": f"W{d}", "geo_lat": -16.8, "geo_lon": -179.95, "taken_at_ms": t0 + (d + 4) * day_ms}
        for d in range(4)
    ]
    bases_fwd = infer_home_bases(recs, radius_km=50.0, min_days=3)
    bases_rev = infer_home_bases(list(reversed(recs)), radius_km=50.0, min_days=3)

    assert len(bases_fwd) == 1
    assert len(bases_rev) == 1
    # 3D n-vector centroid must lie near ±180°, NOT at 0°!
    assert abs(bases_fwd[0].lon) > 179.0
    assert bases_fwd[0].lat == pytest.approx(bases_rev[0].lat, abs=1e-5)
    assert abs(bases_fwd[0].lon) == pytest.approx(abs(bases_rev[0].lon), abs=1e-5)


def test_classify_mobility_state_dst_safe_away_tz_hint() -> None:
    hb = HomeBase(
        lat=41.0082,
        lon=28.9784,
        city="İstanbul",
        country_code="TR",
        country_name="Türkiye",
        distinct_days=20,
        photo_count=100,
        dominant_tz_offset_ms=10_800_000,  # UTC+3
        is_primary=True,
    )
    # 1-hour DST difference (UTC+2) must NOT trigger away_tz_hint
    assert classify_mobility_state(None, None, country_code=None, timezone_offset_ms=7_200_000, home_bases=[hb]) == (
        "unknown",
        None,
    )
    # 2-hour difference (UTC+1) triggers away_tz_hint
    assert classify_mobility_state(None, None, country_code=None, timezone_offset_ms=3_600_000, home_bases=[hb]) == (
        "away_tz_hint",
        None,
    )


def test_segment_trip_episodes_splits_same_country_distant_cities_and_flags_layover() -> None:
    t0 = 1_740_000_000_000
    hour = 3_600_000
    rows = [
        # Stop 1: Antalya (TR)
        {
            "media_key": "ANT1",
            "taken_at_ms": t0,
            "mobility_state": "domestic_trip",
            "geo_city": "Antalya",
            "geo_country_code": "TR",
            "geo_country_name": "Türkiye",
            "geo_lat": 36.8969,
            "geo_lon": 30.7133,
        },
        {
            "media_key": "ANT2",
            "taken_at_ms": t0 + 4 * hour,
            "mobility_state": "domestic_trip",
            "geo_city": "Antalya",
            "geo_country_code": "TR",
            "geo_country_name": "Türkiye",
            "geo_lat": 36.90,
            "geo_lon": 30.71,
        },
        # Brief 1-photo transit layover in Ankara (~385 km away, < 6h span)
        {
            "media_key": "LAY1",
            "taken_at_ms": t0 + 10 * hour,
            "mobility_state": "domestic_trip",
            "geo_city": "Ankara",
            "geo_country_code": "TR",
            "geo_country_name": "Türkiye",
            "geo_lat": 39.9334,
            "geo_lon": 32.8597,
        },
        # Stop 2: Trabzon (TR, ~580 km from Ankara) within 18h (same tour, different city!)
        {
            "media_key": "TRB1",
            "taken_at_ms": t0 + 16 * hour,
            "mobility_state": "domestic_trip",
            "geo_city": "Trabzon",
            "geo_country_code": "TR",
            "geo_country_name": "Türkiye",
            "geo_lat": 41.0015,
            "geo_lon": 39.7178,
        },
        {
            "media_key": "TRB2",
            "taken_at_ms": t0 + 20 * hour,
            "mobility_state": "domestic_trip",
            "geo_city": "Trabzon",
            "geo_country_code": "TR",
            "geo_country_name": "Türkiye",
            "geo_lat": 41.00,
            "geo_lon": 39.72,
        },
    ]

    trip_by_media, trip_meta = segment_trip_episodes(rows, max_gap_hours=36.0, max_city_jump_km=150.0)
    # Same-country distant cities MUST be separate episodes!
    assert trip_by_media["ANT1"] == trip_by_media["ANT2"]
    assert trip_by_media["TRB1"] == trip_by_media["TRB2"]
    assert trip_by_media["ANT1"] != trip_by_media["TRB1"]
    assert trip_by_media["LAY1"] != trip_by_media["ANT1"]
    assert trip_by_media["LAY1"] != trip_by_media["TRB1"]

    # Brief intermediate stop flagged as transit layover, all 3 share same tour_id
    lay_tid = trip_by_media["LAY1"]
    assert trip_meta[lay_tid]["is_transit_layover"] is True
    assert trip_meta[trip_by_media["ANT1"]]["tour_id"] == trip_meta[trip_by_media["TRB1"]]["tour_id"]


def test_segment_photo_moments_loo_trimmed_mean_and_celebration_priority() -> None:
    t0 = 1_740_000_000_000
    # 5 photos 30s apart, then a 45-min gap (2700s), then 5 photos 30s apart
    rows = [{"media_key": f"A{i}", "taken_at_ms": t0 + i * 30_000} for i in range(5)] + [
        {"media_key": f"B{i}", "taken_at_ms": t0 + 120_000 + 2_700_000 + i * 30_000} for i in range(5)
    ]
    moments = segment_photo_moments(rows)
    assert moments["A0"] == moments["A4"]
    assert moments["B0"] == moments["B4"]
    assert moments["A4"] != moments["B0"]

    # Explicit celebration >= 50% MUST beat people_pets even if same person appears in every photo!
    wedding_rows = [
        {
            "media_key": f"W{i}",
            "dedup_key": f"DW{i}",
            "primary_domain": "celebration",
            "social_context": "family_gathering",
            "taken_at_ms": t0 + i * 60_000,
        }
        for i in range(8)
    ]
    people_map = {f"DW{i}": [{"cluster_id": "P_BRIDE", "label": "Kişi 1", "is_pet": False}] for i in range(8)}
    arch, _ = infer_cluster_archetype(wedding_rows, people_map=people_map)
    assert arch == "event_celebration"


def test_metadata_utils_pre1990_modern_whatsapp_and_raw_pairing() -> None:
    ts_1984 = parse_date_from_filename("1984-07-12_family_scan.jpg")
    assert ts_1984 is not None

    ts_wa_modern = parse_date_from_filename("WhatsApp Image 2025-05-14 at 06.30.05 PM.jpeg")
    assert ts_wa_modern is not None
    assert classify_media_source("WhatsApp Image 2025-05-14 at 06.30.05 PM.jpeg") == "whatsapp"

    assert is_raw_photo_filename("DSC_1024.NEF")
    assert is_raw_photo_filename("IMG_0042.dng")
    assert not is_raw_photo_filename("IMG_0042.jpg")
    assert normalize_pair_stem("IMG_0042.DNG") == normalize_pair_stem("IMG_0042-EDIT.jpg")
    assert normalize_pair_stem("PXL_20250514_120000.MP.jpg") == normalize_pair_stem("PXL_20250514_120000.jpg")


def test_rpc_multiline_wrb_fr_scanning_and_grpc_error_classification() -> None:
    other_env = [["wrb.fr", "OTHER_ID", json.dumps(["wrong"]), None, None, None, "generic"]]
    target_env = [["wrb.fr", "Z5xsfc", json.dumps([["ok_album"], None]), None, None, None, "generic"]]
    body = f")]}}'\n\n10\n{json.dumps(other_env)}\n20\n{json.dumps(target_env)}\n"
    parsed = parse_wrb_fr_response(body, "Z5xsfc")
    assert parsed == [["ok_album"], None]

    # gRPC code 14 (UNAVAILABLE) -> retryable=True
    err14_body = f")]}}'\n{json.dumps([['wrb.fr', 'Z5xsfc', None, None, None, [14], 'generic']])}\n"
    with pytest.raises(ApiRequestError) as exc14:
        parse_wrb_fr_response(err14_body, "Z5xsfc")
    assert exc14.value.code == 14
    assert exc14.value.retryable is True

    # gRPC code 7 (PERMISSION_DENIED) -> retryable=False
    err7_body = f")]}}'\n{json.dumps([['wrb.fr', 'Z5xsfc', None, None, None, [7], 'generic']])}\n"
    with pytest.raises(ApiRequestError) as exc7:
        parse_wrb_fr_response(err7_body, "Z5xsfc")
    assert exc7.value.code == 7
    assert exc7.value.retryable is False


def test_rpc_client_grpc16_reload_and_retry_after_with_injectable_sleep() -> None:
    sleeps: list[float] = []
    reloads: list[int] = []
    fetch_calls = {"n": 0}

    async def fake_sleep(delay: float) -> None:
        sleeps.append(delay)

    class FakePage:
        url = "https://photos.google.com/"

        async def reload(self, **kwargs):
            reloads.append(1)

        async def evaluate(self, script, arg=None):
            if "WIZ_global_data" in script:
                return {
                    "at": "TOKEN_AT",
                    "f_sid": "SID_123",
                    "bl": "boq_photos_1",
                    "path": "/_/PhotosUi/",
                    "account": "",
                    "rapt": None,
                }
            if "window.location.pathname" in script:
                return "/"
            fetch_calls["n"] += 1
            if fetch_calls["n"] == 1:
                # First call returns gRPC 16 (UNAUTHENTICATED) -> triggers silent page reload
                env16 = [["wrb.fr", "Z5xsfc", None, None, None, [16], "generic"]]
                return {"ok": True, "status": 200, "statusText": "OK", "text": f")]}}'\n{json.dumps(env16)}\n", "retryAfter": None}
            if fetch_calls["n"] == 2:
                # Second call returns HTTP 429 with Retry-After: 3
                return {"ok": False, "status": 429, "statusText": "Too Many Requests", "text": "", "retryAfter": "3"}
            # Third call succeeds!
            ok_env = [["wrb.fr", "Z5xsfc", json.dumps([["ALB_OK"], None]), None, None, None, "generic"]]
            return {"ok": True, "status": 200, "statusText": "OK", "text": f")]}}'\n{json.dumps(ok_env)}\n", "retryAfter": None}

    client = GPhotosRpcClient(FakePage(), sleep_fn=fake_sleep)
    result = asyncio.run(client.make_api_request("Z5xsfc", [None]))
    assert result == [["ALB_OK"], None]
    assert len(reloads) == 1
    assert len(sleeps) == 2
    assert sleeps[1] == pytest.approx(3.0, abs=1e-6)
