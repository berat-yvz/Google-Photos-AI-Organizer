"""Phase 2 tests: offline reverse geocoding, distinct-day home-base inference, and bracketed trip propagation."""

from __future__ import annotations

import json
from pathlib import Path

from src.database import Database
from src.geo_intelligence import (
    HomeBase,
    OfflineGeoResolver,
    classify_mobility_state,
    haversine_km,
    infer_home_bases,
    normalize_wgs84_coords,
)
from src.models import RpcLibraryItem


def test_offline_geo_resolver_accuracy_and_ocean_rejection(tmp_path: Path):
    resolver = OfflineGeoResolver.from_cache_or_seed(tmp_path, auto_download=False)

    ist = resolver.resolve(41.025, 28.974)
    assert ist is not None
    assert ist.city == "İstanbul"
    assert ist.country_code == "TR"

    gor = resolver.resolve(38.643, 34.828)
    assert gor is not None
    assert gor.city == "Göreme"
    assert gor.country_code == "TR"

    vie = resolver.resolve(48.209, 16.372)
    assert vie is not None
    assert vie.city == "Vienna"
    assert vie.country_code == "AT"

    sjj = resolver.resolve(43.859, 18.431)
    assert sjj is not None
    assert sjj.city == "Sarajevo"
    assert sjj.country_code == "BA"

    assert resolver.resolve(0.0, 0.0, max_distance_km=150.0) is None


def test_infer_home_bases_prefers_distinct_days_over_raw_photo_bursts():
    resolver = OfflineGeoResolver.from_seed_only()
    day_ms = 86_400_000
    base_ts = 1_740_000_000_000

    records: list[dict] = []
    # 50 vacation photos concentrated into 2 days in Vienna
    for i in range(50):
        records.append(
            {
                "geo_lat": 48.2082,
                "geo_lon": 16.3738,
                "taken_at_ms": base_ts + (i % 2) * day_ms + i * 60_000,
                "timezone_offset_ms": 3_600_000,
                "geo_city": "Vienna",
                "geo_country_code": "AT",
                "geo_country_name": "Austria",
            }
        )
    # 15 photos spread across 10 distinct calendar days in Istanbul
    for d in range(10):
        count = 2 if d < 5 else 1
        for k in range(count):
            records.append(
                {
                    "geo_lat": 41.0082,
                    "geo_lon": 28.9784,
                    "taken_at_ms": base_ts + (20 + d) * day_ms + k * 60_000,
                    "timezone_offset_ms": 10_800_000,
                    "geo_city": "İstanbul",
                    "geo_country_code": "TR",
                    "geo_country_name": "Türkiye",
                }
            )

    bases = infer_home_bases(records, radius_km=50.0, min_days=3, resolver=resolver)
    assert bases
    assert bases[0].city == "İstanbul"
    assert bases[0].country_code == "TR"
    assert bases[0].distinct_days == 10
    assert bases[0].is_primary is True


def test_classify_mobility_state_variants():
    bases = [
        HomeBase(
            lat=41.0082,
            lon=28.9784,
            city="İstanbul",
            country_code="TR",
            country_name="Türkiye",
            distinct_days=30,
            photo_count=200,
            dominant_tz_offset_ms=10_800_000,
            is_primary=True,
        )
    ]

    assert classify_mobility_state(
        41.04, 29.01, country_code="TR", timezone_offset_ms=10_800_000, home_bases=bases
    )[0] == "home_base"
    # ~75 km from Istanbul center (Yalova / nearby Marmara)
    assert classify_mobility_state(
        40.65, 29.27, country_code="TR", timezone_offset_ms=10_800_000, home_bases=bases, home_radius_km=30.0, day_trip_max_km=120.0
    )[0] == "day_trip"
    # Ankara (~350 km)
    assert classify_mobility_state(
        39.9334, 32.8597, country_code="TR", timezone_offset_ms=10_800_000, home_bases=bases
    )[0] == "domestic_trip"
    # Vienna
    assert classify_mobility_state(
        48.2082, 16.3738, country_code="AT", timezone_offset_ms=3_600_000, home_bases=bases
    )[0] == "international_trip"
    # No GPS, timezone shifted to UTC+1
    assert classify_mobility_state(
        None, None, country_code=None, timezone_offset_ms=3_600_000, home_bases=bases
    ) == ("away_tz_hint", None)


def test_database_enrich_photos_geo_intelligence_and_bracket_propagation(tmp_path: Path):
    resolver = OfflineGeoResolver.from_seed_only()
    day_ms = 86_400_000
    hour_ms = 3_600_000
    t0 = 1_740_000_000_000

    items: list[RpcLibraryItem] = []
    # 6 days of home-base photos in Istanbul (some with missing location_name)
    for d in range(6):
        items.append(
            RpcLibraryItem(
                media_key=f"HOME_{d}",
                dedup_key=f"DH_{d}",
                thumbnail_url=f"https://lh3/h{d}",
                timestamp=t0 + d * day_ms,
                timezone_offset=10_800_000,
                location_coords=[41.0082, 28.9784],
                location_name=None if d == 0 else "İstanbul",
            )
        )

    # Home-base GPS-less photo between HOME_1 and HOME_2 -> must NOT be bracket-propagated as a trip
    items.append(
        RpcLibraryItem(
            media_key="HOME_NOGPS",
            dedup_key="DH_NG",
            thumbnail_url="https://lh3/hng",
            timestamp=t0 + day_ms + 2 * hour_ms,
            timezone_offset=10_800_000,
            location_coords=None,
            location_name=None,
        )
    )

    # Vienna trip: two GPS anchors 8 hours apart, with a GPS-less WhatsApp photo 4 hours between them
    trip_t = t0 + 20 * day_ms
    items.extend(
        [
            RpcLibraryItem(
                media_key="VIE_1",
                dedup_key="DV_1",
                thumbnail_url="https://lh3/v1",
                timestamp=trip_t,
                timezone_offset=3_600_000,
                location_coords=[48.2082, 16.3738],
                location_name=None,  # also tests filling missing location_name!
            ),
            RpcLibraryItem(
                media_key="VIE_WA_MID",
                dedup_key="DV_MID",
                thumbnail_url="https://lh3/vmid",
                timestamp=trip_t + 4 * hour_ms,
                timezone_offset=3_600_000,
                location_coords=None,
                location_name=None,
            ),
            RpcLibraryItem(
                media_key="VIE_2",
                dedup_key="DV_2",
                thumbnail_url="https://lh3/v2",
                timestamp=trip_t + 8 * hour_ms,
                timezone_offset=3_600_000,
                location_coords=[48.2082, 16.3738],
                location_name="Vienna",
            ),
            # Cross-city transition (Vienna -> Prague) with GPS-less photo in between -> must NOT guess city!
            RpcLibraryItem(
                media_key="TRANSIT_NOGPS",
                dedup_key="DT_NG",
                thumbnail_url="https://lh3/tng",
                timestamp=trip_t + 10 * hour_ms,
                timezone_offset=3_600_000,
                location_coords=None,
                location_name=None,
            ),
            RpcLibraryItem(
                media_key="PRG_1",
                dedup_key="DP_1",
                thumbnail_url="https://lh3/p1",
                timestamp=trip_t + 12 * hour_ms,
                timezone_offset=3_600_000,
                location_coords=[50.0755, 14.4378],
                location_name="Prague",
            ),
        ]
    )

    with Database(tmp_path / "geo.db") as db:
        db.upsert_photos_batch(items)
        stats = db.enrich_photos_geo_intelligence(
            resolver,
            home_base_radius_km=50.0,
            day_trip_max_km=120.0,
            trip_bracket_max_hours=12.0,
        )

        assert stats["home_base_city"] == "İstanbul"
        assert stats["home_base_days"] == 6
        assert stats["filled_missing_location_names"] >= 2  # HOME_0 + VIE_1
        assert stats["bracket_propagated"] == 1

        saved_hb = json.loads(db.get_scan_state("home_bases_json") or "[]")
        assert saved_hb and saved_hb[0]["city"] == "İstanbul"

        rows = {
            r["media_key"]: dict(r)
            for r in db.conn.execute(
                "SELECT media_key, location_name, geo_lat, geo_lon, geo_city, geo_country_code, mobility_state "
                "FROM photos"
            ).fetchall()
        }

        assert rows["HOME_0"]["location_name"] == "İstanbul"
        assert rows["HOME_0"]["mobility_state"] == "home_base"
        assert rows["HOME_NOGPS"]["geo_city"] is None

        assert rows["VIE_1"]["location_name"] == "Vienna"
        assert rows["VIE_1"]["geo_country_code"] == "AT"
        assert rows["VIE_1"]["mobility_state"] == "international_trip"

        # Bracketed WhatsApp photo inherited Vienna without fabricating coordinates
        assert rows["VIE_WA_MID"]["geo_city"] == "Vienna"
        assert rows["VIE_WA_MID"]["location_name"] == "Vienna"
        assert rows["VIE_WA_MID"]["mobility_state"] == "international_trip"
        assert rows["VIE_WA_MID"]["geo_lat"] is None
        assert rows["VIE_WA_MID"]["geo_lon"] is None

        # Cross-city transit photo must NOT be guessed as Vienna or Prague
        assert rows["TRANSIT_NOGPS"]["geo_city"] is None
        assert rows["TRANSIT_NOGPS"]["mobility_state"] == "away_tz_hint"


def test_e7_microdegree_gps_normalization_and_db_migration(tmp_path: Path):
    import sqlite3

    # E7 fixed-point microdegrees -> decimal degrees
    norm = normalize_wgs84_coords(410217830.0, 288935596.0)
    assert norm is not None
    assert abs(norm[0] - 41.021783) < 1e-6
    assert abs(norm[1] - 28.8935596) < 1e-6
    assert normalize_wgs84_coords(9_999_999_999.0, 0.0) is None

    # Antipodal / edge points never raise ValueError in haversine_km
    assert haversine_km(0.0, 0.0, 0.0, 180.0) > 20_000.0
    assert haversine_km(410217830.0, 288935596.0, 41.021783, 28.8935596) < 0.01

    # Simulate an existing DB storing E7 coordinates before upgrade
    db_path = tmp_path / "legacy_e7.db"
    day_ms = 86_400_000
    t0 = 1_745_000_000_000
    with Database(db_path) as db:
        db.upsert_photos_batch(
            [
                RpcLibraryItem(
                    media_key=f"E7_{i}",
                    dedup_key=f"DE7_{i}",
                    thumbnail_url=f"https://lh3/{i}",
                    timestamp=t0 + i * day_ms,
                    timezone_offset=10_800_000,
                )
                for i in range(4)
            ]
        )
    # Inject E7 rows directly via raw sqlite and reset user_version=0 to simulate pre-fix DB state
    raw_conn = sqlite3.connect(str(db_path))
    raw_conn.execute("UPDATE photos SET geo_lat = 410217830.0, geo_lon = 288935596.0")
    raw_conn.execute("PRAGMA user_version = 0")
    raw_conn.commit()
    raw_conn.close()

    resolver = OfflineGeoResolver.from_seed_only()
    with Database(db_path) as db:
        row = db.conn.execute("SELECT geo_lat, geo_lon FROM photos WHERE media_key = 'E7_0'").fetchone()
        assert row is not None
        assert 40.0 < row["geo_lat"] < 42.0
        assert 28.0 < row["geo_lon"] < 30.0

        stats = db.enrich_photos_geo_intelligence(resolver)
        assert stats["home_base_city"] == "İstanbul"
        assert stats["home_base_photos"] == 4
