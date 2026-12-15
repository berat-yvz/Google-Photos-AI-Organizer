"""Offline reverse geocoding (GeoNames CC-BY-4.0 + SciPy cKDTree), home-base inference, and mobility state."""

from __future__ import annotations

import gzip
import io
import logging
import math
import os
import urllib.request
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.spatial import cKDTree

logger = logging.getLogger(__name__)

_EARTH_RADIUS_KM = 6371.0
_GEONAMES_CITIES15000_URL = "https://download.geonames.org/export/dump/cities15000.zip"
_EXCLUDED_GEONAMES_FEATURE_CODES = frozenset({"PPLX", "PPLQ", "PPLW", "PPLH"})

_COUNTRY_NAMES: dict[str, str] = {
    "TR": "Türkiye",
    "AT": "Austria",
    "BA": "Bosnia and Herzegovina",
    "DE": "Germany",
    "FR": "France",
    "IT": "Italy",
    "ES": "Spain",
    "PT": "Portugal",
    "GB": "United Kingdom",
    "NL": "Netherlands",
    "BE": "Belgium",
    "CH": "Switzerland",
    "CZ": "Czechia",
    "HU": "Hungary",
    "PL": "Poland",
    "GR": "Greece",
    "BG": "Bulgaria",
    "RO": "Romania",
    "RS": "Serbia",
    "ME": "Montenegro",
    "HR": "Croatia",
    "MK": "North Macedonia",
    "AL": "Albania",
    "XK": "Kosovo",
    "DK": "Denmark",
    "SE": "Sweden",
    "NO": "Norway",
    "FI": "Finland",
    "IE": "Ireland",
    "UA": "Ukraine",
    "RU": "Russia",
    "GE": "Georgia",
    "AZ": "Azerbaijan",
    "AE": "United Arab Emirates",
    "QA": "Qatar",
    "SA": "Saudi Arabia",
    "JO": "Jordan",
    "EG": "Egypt",
    "MA": "Morocco",
    "US": "United States",
    "CA": "Canada",
    "MX": "Mexico",
    "BR": "Brazil",
    "AR": "Argentina",
    "JP": "Japan",
    "KR": "South Korea",
    "CN": "China",
    "TH": "Thailand",
    "SG": "Singapore",
    "MY": "Malaysia",
    "ID": "Indonesia",
    "IN": "India",
    "AU": "Australia",
    "NZ": "New Zealand",
}

# (lat, lon, city_name, admin1, country_code)
_BUILTIN_SEED_CITIES: tuple[tuple[float, float, str, str, str], ...] = (
    # Türkiye — Major provinces & popular destinations
    (41.0082, 28.9784, "İstanbul", "İstanbul", "TR"),
    (39.9334, 32.8597, "Ankara", "Ankara", "TR"),
    (38.4237, 27.1428, "İzmir", "İzmir", "TR"),
    (36.8969, 30.7133, "Antalya", "Antalya", "TR"),
    (36.5444, 31.9956, "Alanya", "Antalya", "TR"),
    (36.1993, 29.6377, "Kaş", "Antalya", "TR"),
    (38.6244, 34.7239, "Nevşehir", "Nevşehir", "TR"),
    (38.6431, 34.8289, "Göreme", "Nevşehir", "TR"),
    (38.6317, 34.9117, "Ürgüp", "Nevşehir", "TR"),
    (37.2153, 28.3636, "Muğla", "Muğla", "TR"),
    (37.0344, 27.4305, "Bodrum", "Muğla", "TR"),
    (36.6592, 29.1263, "Fethiye", "Muğla", "TR"),
    (36.8550, 28.2742, "Marmaris", "Muğla", "TR"),
    (41.0015, 39.7178, "Trabzon", "Trabzon", "TR"),
    (41.0201, 40.5234, "Rize", "Rize", "TR"),
    (41.1828, 41.8183, "Artvin", "Artvin", "TR"),
    (40.6013, 43.0975, "Kars", "Kars", "TR"),
    (40.1885, 29.0610, "Bursa", "Bursa", "TR"),
    (39.7767, 30.5206, "Eskişehir", "Eskişehir", "TR"),
    (37.0662, 37.3833, "Gaziantep", "Gaziantep", "TR"),
    (40.7350, 31.6061, "Bolu", "Bolu", "TR"),
    (40.1553, 26.4142, "Çanakkale", "Çanakkale", "TR"),
    (37.8746, 32.4932, "Konya", "Konya", "TR"),
    (38.7312, 35.4787, "Kayseri", "Kayseri", "TR"),
    (37.0000, 35.3213, "Adana", "Adana", "TR"),
    (36.8121, 34.6415, "Mersin", "Mersin", "TR"),
    (36.2021, 36.1604, "Antakya", "Hatay", "TR"),
    (37.1591, 38.7969, "Şanlıurfa", "Şanlıurfa", "TR"),
    (37.3212, 40.7245, "Mardin", "Mardin", "TR"),
    (37.9144, 40.2306, "Diyarbakır", "Diyarbakır", "TR"),
    (38.4891, 43.4089, "Van", "Van", "TR"),
    (39.9000, 41.2700, "Erzurum", "Erzurum", "TR"),
    (41.2867, 36.3300, "Samsun", "Samsun", "TR"),
    (40.7569, 30.3783, "Sakarya", "Sakarya", "TR"),
    (40.8533, 29.8815, "Kocaeli", "Kocaeli", "TR"),
    (41.6771, 26.5557, "Edirne", "Edirne", "TR"),
    (40.9780, 27.5110, "Tekirdağ", "Tekirdağ", "TR"),
    (37.8560, 27.8416, "Aydın", "Aydın", "TR"),
    (37.8579, 27.2610, "Kuşadası", "Aydın", "TR"),
    (37.7765, 29.0864, "Denizli", "Denizli", "TR"),
    (37.9137, 29.1187, "Pamukkale", "Denizli", "TR"),
    (37.7648, 30.5566, "Isparta", "Isparta", "TR"),
    (38.7507, 30.5567, "Afyonkarahisar", "Afyonkarahisar", "TR"),
    (39.6484, 27.8826, "Balıkesir", "Balıkesir", "TR"),
    (39.3193, 26.6934, "Ayvalık", "Balıkesir", "TR"),
    (40.6500, 29.2667, "Yalova", "Yalova", "TR"),
    (42.0231, 35.1531, "Sinop", "Sinop", "TR"),
    (40.9839, 37.8764, "Ordu", "Ordu", "TR"),
    (40.9128, 38.3895, "Giresun", "Giresun", "TR"),
    (40.6499, 35.8353, "Amasya", "Amasya", "TR"),
    (41.3887, 33.7827, "Kastamonu", "Kastamonu", "TR"),
    (41.2508, 32.6942, "Safranbolu", "Karabük", "TR"),
    (38.3552, 38.3095, "Malatya", "Malatya", "TR"),
    (38.6748, 39.2225, "Elazığ", "Elazığ", "TR"),
    (39.7477, 37.0179, "Sivas", "Sivas", "TR"),
    (38.3167, 26.3064, "Çeşme", "İzmir", "TR"),
    (38.1956, 26.8392, "Seferihisar", "İzmir", "TR"),
    (39.3075, 26.6431, "Cunda", "Balıkesir", "TR"),
    # Europe & Neighboring Travel Destinations
    (48.2082, 16.3738, "Vienna", "Vienna", "AT"),
    (47.8095, 13.0550, "Salzburg", "Salzburg", "AT"),
    (47.2692, 11.4041, "Innsbruck", "Tyrol", "AT"),
    (47.0707, 15.4395, "Graz", "Styria", "AT"),
    (43.8563, 18.4131, "Sarajevo", "Sarajevo", "BA"),
    (43.3438, 17.8078, "Mostar", "Herzegovina-Neretva", "BA"),
    (44.7722, 17.1910, "Banja Luka", "Republika Srpska", "BA"),
    (44.7866, 20.4489, "Belgrade", "Belgrade", "RS"),
    (42.4304, 19.2594, "Podgorica", "Podgorica", "ME"),
    (42.4247, 18.7712, "Kotor", "Kotor", "ME"),
    (42.6507, 18.0944, "Dubrovnik", "Dubrovnik-Neretva", "HR"),
    (45.8150, 15.9819, "Zagreb", "Zagreb", "HR"),
    (43.5081, 16.4402, "Split", "Split-Dalmatia", "HR"),
    (41.9981, 21.4254, "Skopje", "Skopje", "MK"),
    (41.1231, 20.8016, "Ohrid", "Ohrid", "MK"),
    (41.3275, 19.8187, "Tirana", "Tirana", "AL"),
    (42.6977, 23.3219, "Sofia", "Sofia", "BG"),
    (44.4268, 26.1025, "Bucharest", "Bucharest", "RO"),
    (37.9838, 23.7275, "Athens", "Attica", "GR"),
    (40.6401, 22.9444, "Thessaloniki", "Central Macedonia", "GR"),
    (36.3932, 25.4615, "Santorini", "South Aegean", "GR"),
    (41.9028, 12.4964, "Rome", "Lazio", "IT"),
    (45.4642, 9.1900, "Milan", "Lombardy", "IT"),
    (45.4408, 12.3155, "Venice", "Veneto", "IT"),
    (43.7696, 11.2558, "Florence", "Tuscany", "IT"),
    (40.8518, 14.2681, "Naples", "Campania", "IT"),
    (48.8566, 2.3522, "Paris", "Île-de-France", "FR"),
    (43.7102, 7.2620, "Nice", "Provence-Alpes-Côte d'Azur", "FR"),
    (45.7640, 4.8357, "Lyon", "Auvergne-Rhône-Alpes", "FR"),
    (51.5074, -0.1278, "London", "England", "GB"),
    (55.9533, -3.1883, "Edinburgh", "Scotland", "GB"),
    (52.5200, 13.4050, "Berlin", "Berlin", "DE"),
    (48.1351, 11.5820, "Munich", "Bavaria", "DE"),
    (50.1109, 8.6821, "Frankfurt", "Hesse", "DE"),
    (53.5511, 9.9937, "Hamburg", "Hamburg", "DE"),
    (52.3676, 4.9041, "Amsterdam", "North Holland", "NL"),
    (50.8503, 4.3517, "Brussels", "Brussels", "BE"),
    (51.2093, 3.2247, "Bruges", "West Flanders", "BE"),
    (50.0755, 14.4378, "Prague", "Prague", "CZ"),
    (47.4979, 19.0402, "Budapest", "Budapest", "HU"),
    (52.2297, 21.0122, "Warsaw", "Masovian", "PL"),
    (50.0647, 19.9450, "Krakow", "Lesser Poland", "PL"),
    (41.3874, 2.1686, "Barcelona", "Catalonia", "ES"),
    (40.4168, -3.7038, "Madrid", "Madrid", "ES"),
    (37.3891, -5.9845, "Seville", "Andalusia", "ES"),
    (38.7223, -9.1393, "Lisbon", "Lisbon", "PT"),
    (41.1579, -8.6291, "Porto", "Porto", "PT"),
    (47.3769, 8.5417, "Zurich", "Zurich", "CH"),
    (46.2044, 6.1432, "Geneva", "Geneva", "CH"),
    (55.6761, 12.5683, "Copenhagen", "Capital Region", "DK"),
    (59.3293, 18.0686, "Stockholm", "Stockholm", "SE"),
    (59.9139, 10.7522, "Oslo", "Oslo", "NO"),
    (60.1699, 24.9384, "Helsinki", "Uusimaa", "FI"),
    (53.3498, -6.2603, "Dublin", "Leinster", "IE"),
    # Caucasus, MENA, Americas & Asia
    (40.4093, 49.8671, "Baku", "Baku", "AZ"),
    (41.7151, 44.8271, "Tbilisi", "Tbilisi", "GE"),
    (41.6168, 41.6367, "Batumi", "Adjara", "GE"),
    (25.2048, 55.2708, "Dubai", "Dubai", "AE"),
    (25.2854, 51.5310, "Doha", "Doha", "QA"),
    (31.9539, 35.9106, "Amman", "Amman", "JO"),
    (30.0444, 31.2357, "Cairo", "Cairo", "EG"),
    (27.9158, 34.3299, "Sharm El Sheikh", "South Sinai", "EG"),
    (31.6295, -7.9811, "Marrakech", "Marrakesh-Safi", "MA"),
    (40.7128, -74.0060, "New York", "New York", "US"),
    (37.7749, -122.4194, "San Francisco", "California", "US"),
    (34.0522, -118.2437, "Los Angeles", "California", "US"),
    (43.6532, -79.3832, "Toronto", "Ontario", "CA"),
    (35.6762, 139.6503, "Tokyo", "Tokyo", "JP"),
    (35.0116, 135.7681, "Kyoto", "Kyoto", "JP"),
    (37.5665, 126.9780, "Seoul", "Seoul", "KR"),
    (13.7563, 100.5018, "Bangkok", "Bangkok", "TH"),
    (1.3521, 103.8198, "Singapore", "Singapore", "SG"),
    (-33.8688, 151.2093, "Sydney", "New South Wales", "AU"),
)


@dataclass(frozen=True)
class GeoPlace:
    """Resolved geographic place from an offline coordinate lookup."""

    city: str
    admin1: str
    country_code: str
    country_name: str
    lat: float
    lon: float
    distance_km: float = 0.0


@dataclass(frozen=True)
class HomeBase:
    """Inferred user home base (or long-term frequent base) weighted by distinct active days."""

    lat: float
    lon: float
    city: str
    country_code: str
    country_name: str
    distinct_days: int
    photo_count: int
    dominant_tz_offset_ms: int | None = None
    is_primary: bool = True
    valid_from_ms: int | None = None
    valid_to_ms: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_wgs84_coords(lat: Any, lon: Any) -> tuple[float, float] | None:
    """
    Normalize WGS84 latitude/longitude pairs, automatically converting Google Photos
    E7 fixed-point microdegree coordinates (including unsigned 32-bit overflow) into
    decimal degrees and filtering out Null Island (0, 0).
    Returns None when values are missing, non-finite, Null Island, or out of valid WGS84 range.
    """
    if lat is None or lon is None:
        return None
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
        return None
    if abs(lat_f) > 90.0 or abs(lon_f) > 180.0:
        # Handle unsigned 32-bit E7 wrap-around for negative Western/Southern hemisphere coordinates
        if lat_f >= 2_147_483_648.0 and lat_f <= 4_294_967_295.0:
            lat_f -= 4_294_967_296.0
        if lon_f >= 2_147_483_648.0 and lon_f <= 4_294_967_295.0:
            lon_f -= 4_294_967_296.0
        lat_f /= 10_000_000.0
        lon_f /= 10_000_000.0
    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
        return None
    # Filter Null Island (0.0, 0.0) GPS initialization artifacts
    if abs(lat_f) < 1e-4 and abs(lon_f) < 1e-4:
        return None
    return lat_f, lon_f


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS84 points."""
    norm1 = normalize_wgs84_coords(lat1, lon1)
    norm2 = normalize_wgs84_coords(lat2, lon2)
    if norm1 is not None:
        lat1, lon1 = norm1
    if norm2 is not None:
        lat2, lon2 = norm2
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    a = max(0.0, min(1.0, a))
    return 2.0 * _EARTH_RADIUS_KM * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _latlon_to_unit_xyz(lats: np.ndarray, lons: np.ndarray) -> np.ndarray:
    lat_rad = np.radians(lats)
    lon_rad = np.radians(lons)
    cos_lat = np.cos(lat_rad)
    return np.column_stack(
        [
            cos_lat * np.cos(lon_rad),
            cos_lat * np.sin(lon_rad),
            np.sin(lat_rad),
        ]
    )


_TOPONYM_EXONYM_MAP: dict[str, tuple[str, ...]] = {
    "viyana": ("vienna", "austria", "avusturya"),
    "vienna": ("viyana", "austria", "avusturya"),
    "roma": ("rome", "italy", "italya"),
    "rome": ("roma", "italy", "italya"),
    "atina": ("athens", "greece", "yunanistan"),
    "athens": ("atina", "greece", "yunanistan"),
    "prag": ("prague", "czechia", "çekya"),
    "prague": ("prag", "czechia", "çekya"),
    "budapeşte": ("budapest", "hungary", "macaristan"),
    "budapest": ("budapeşte", "hungary", "macaristan"),
    "selanik": ("thessaloniki", "greece", "yunanistan"),
    "thessaloniki": ("selanik", "greece", "yunanistan"),
    "saraybosna": ("sarajevo", "bosnia"),
    "sarajevo": ("saraybosna", "bosnia"),
    "londra": ("london", "united kingdom", "ingiltere"),
    "london": ("londra", "united kingdom", "ingiltere"),
    "brüksel": ("brussels", "belgium", "belçika"),
    "brussels": ("brüksel", "belgium", "belçika"),
    "zürih": ("zurich", "switzerland", "isviçre"),
    "zurich": ("zürih", "switzerland", "isviçre"),
    "cenevre": ("geneva", "switzerland", "isviçre"),
    "geneva": ("cenevre", "switzerland", "isviçre"),
    "floransa": ("florence", "italy", "italya"),
    "florence": ("floransa", "italy", "italya"),
    "venedik": ("venice", "italy", "italya"),
    "venice": ("venedik", "italy", "italya"),
    "moskova": ("moscow", "russia", "rusya"),
    "moscow": ("moskova", "russia", "rusya"),
    "kapadokya": ("cappadocia", "nevşehir", "göreme", "ürgüp"),
    "cappadocia": ("kapadokya", "nevşehir", "göreme", "ürgüp"),
    "avusturya": ("austria",),
    "austria": ("avusturya",),
    "almanya": ("germany",),
    "germany": ("almanya",),
    "fransa": ("france",),
    "france": ("fransa",),
    "italya": ("italy",),
    "italy": ("italya",),
    "ispanya": ("spain",),
    "spain": ("ispanya",),
    "portekiz": ("portugal",),
    "portugal": ("portekiz",),
    "yunanistan": ("greece",),
    "greece": ("yunanistan",),
    "hollanda": ("netherlands",),
    "netherlands": ("hollanda",),
    "belçika": ("belgium",),
    "belgium": ("belçika",),
    "isviçre": ("switzerland",),
    "switzerland": ("isviçre",),
    "ingiltere": ("united kingdom", "england"),
    "macaristan": ("hungary",),
    "hungary": ("macaristan",),
    "çekya": ("czechia",),
    "czechia": ("çekya",),
    "polonya": ("poland",),
    "poland": ("polonya",),
    "japonya": ("japan",),
    "japan": ("japonya",),
    "gürcistan": ("georgia",),
    "georgia": ("gürcistan",),
    "azerbaycan": ("azerbaijan",),
    "azerbaijan": ("azerbaycan",),
    "mısır": ("egypt",),
    "egypt": ("mısır",),
    "fas": ("morocco",),
    "morocco": ("fas",),
    "türkiye": ("turkey", "turkiye"),
    "turkey": ("türkiye", "turkiye"),
    "istanbul": ("i̇stanbul", "ıstanbul", "istanbul"),
    "izmir": ("i̇zmir", "ızmir", "izmir"),
}

_COMMON_WORD_TOPONYM_COLLISIONS: frozenset[str] = frozenset(
    {
        "van",
        "bar",
        "man",
        "nice",
        "side",
        "split",
        "bath",
        "reading",
        "mobile",
        "orange",
        "turkey",
        "york",
        "new",
        "san",
        "los",
        "las",
        "el",
        "la",
        "de",
        "da",
        "kaş",
        "kas",
    }
)


def _fold_toponym_key(text: str) -> str:
    cleaned = (text or "").strip().replace("İ", "i").replace("I", "ı")
    return cleaned.casefold().replace("\u0307", "")


def expand_toponym_aliases(token: str) -> set[str]:
    """Return normalized token along with known bilingual TR/EN exonym equivalents."""
    key = _fold_toponym_key(token)
    if not key:
        return set()
    aliases = {key}
    for alt in _TOPONYM_EXONYM_MAP.get(key, ()):
        aliases.add(_fold_toponym_key(alt))
    return aliases


def build_known_toponym_keys(
    entries: list[tuple[float, float, str, str, str]] | None = None,
) -> frozenset[str]:
    """Build normalized set of known city/country/region names for fast ungrounded-toponym checks."""
    src_entries = entries if entries is not None else list(_BUILTIN_SEED_CITIES)
    keys: set[str] = set()
    for _, _, city, admin1, cc in src_entries:
        for raw in (city, admin1, _COUNTRY_NAMES.get(cc, "")):
            k = _fold_toponym_key(raw)
            if len(k) >= 3 and k not in _COMMON_WORD_TOPONYM_COLLISIONS:
                keys.add(k)
    for raw_k, alts in _TOPONYM_EXONYM_MAP.items():
        k = _fold_toponym_key(raw_k)
        if len(k) >= 3 and k not in _COMMON_WORD_TOPONYM_COLLISIONS:
            keys.add(k)
        for alt in alts:
            ak = _fold_toponym_key(alt)
            if len(ak) >= 3 and ak not in _COMMON_WORD_TOPONYM_COLLISIONS:
                keys.add(ak)
    return frozenset(keys)


_DEFAULT_KNOWN_TOPONYM_KEYS: frozenset[str] = build_known_toponym_keys()


class OfflineGeoResolver:
    """Fast MIT/BSD/CC-BY-4.0 offline reverse geocoder using 3D spherical SciPy cKDTree."""

    def __init__(self, entries: list[tuple[float, float, str, str, str]]) -> None:
        if not entries:
            entries = list(_BUILTIN_SEED_CITIES)
        self._entries = entries
        lats = np.array([e[0] for e in entries], dtype=np.float64)
        lons = np.array([e[1] for e in entries], dtype=np.float64)
        self._xyz = _latlon_to_unit_xyz(lats, lons)
        self._tree = cKDTree(self._xyz)
        self._toponym_keys_cache: frozenset[str] | None = None

    def known_toponym_keys(self) -> frozenset[str]:
        """Return cached normalized city/country/exonym keys from this resolver."""
        if self._toponym_keys_cache is None:
            self._toponym_keys_cache = build_known_toponym_keys(self._entries)
        return self._toponym_keys_cache

    @classmethod
    def from_seed_only(cls) -> OfflineGeoResolver:
        return cls(list(_BUILTIN_SEED_CITIES))

    @classmethod
    def from_cache_or_seed(
        cls,
        cache_dir: Path,
        *,
        auto_download: bool = False,
    ) -> OfflineGeoResolver:
        """
        Load cached GeoNames cities15000 index (CC-BY-4.0) if present, optionally
        download it once, and always fall back seamlessly to built-in seed cities.
        """
        cache_file = cache_dir / "geonames_cities15000_v2.tsv.gz"
        if not cache_file.exists() and auto_download and "PYTEST_CURRENT_TEST" not in os.environ:
            try:
                _download_geonames_cities15000(cache_file)
            except Exception as exc:
                logger.warning("GeoNames cities15000 download failed (%s); using built-in seed cities.", exc)

        if cache_file.exists() and cache_file.stat().st_size > 0:
            try:
                loaded = _load_geonames_tsv_gz(cache_file)
                if loaded:
                    return cls(_merge_seed_and_geonames(loaded))
            except Exception as exc:
                logger.warning("Failed to read cached GeoNames file (%s); falling back to seed.", exc)

        return cls.from_seed_only()

    def resolve(
        self,
        lat: float,
        lon: float,
        *,
        max_distance_km: float = 150.0,
    ) -> GeoPlace | None:
        return self.resolve_batch([(lat, lon)], max_distance_km=max_distance_km)[0]

    def resolve_batch(
        self,
        coords: list[tuple[float, float]],
        *,
        max_distance_km: float = 150.0,
    ) -> list[GeoPlace | None]:
        if not coords:
            return []
        valid_positions: list[int] = []
        valid_coords: list[tuple[float, float]] = []
        for idx, (raw_lat, raw_lon) in enumerate(coords):
            norm = normalize_wgs84_coords(raw_lat, raw_lon)
            if norm is not None:
                valid_positions.append(idx)
                valid_coords.append(norm)

        out: list[GeoPlace | None] = [None] * len(coords)
        if not valid_coords:
            return out

        lats = np.array([c[0] for c in valid_coords], dtype=np.float64)
        lons = np.array([c[1] for c in valid_coords], dtype=np.float64)
        q_xyz = _latlon_to_unit_xyz(lats, lons)
        _, idxs = self._tree.query(q_xyz, k=1)

        for pos, (q_lat, q_lon), raw_idx in zip(valid_positions, valid_coords, np.atleast_1d(idxs), strict=True):
            c_lat, c_lon, city, admin1, cc = self._entries[int(raw_idx)]
            dist_km = haversine_km(q_lat, q_lon, c_lat, c_lon)
            if dist_km > max_distance_km:
                continue
            out[pos] = GeoPlace(
                city=city,
                admin1=admin1,
                country_code=cc,
                country_name=_COUNTRY_NAMES.get(cc, cc),
                lat=c_lat,
                lon=c_lon,
                distance_km=round(dist_km, 2),
            )
        return out


def _download_geonames_cities15000(dest_tsv_gz: Path) -> None:
    """Fetch GeoNames cities15000.zip (CC-BY-4.0) and persist compact TSV.gz cache."""
    req = urllib.request.Request(
        _GEONAMES_CITIES15000_URL,
        headers={"User-Agent": "Google-Photos-AI-Organizer/1.0"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        zip_bytes = resp.read()

    rows: list[str] = []
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        txt_name = next((n for n in zf.namelist() if n.endswith(".txt")), None)
        if not txt_name:
            raise RuntimeError("cities15000.zip did not contain a .txt file")
        with zf.open(txt_name) as fh:
            for raw_line in io.TextIOWrapper(fh, encoding="utf-8", errors="replace"):
                parts = raw_line.rstrip("\n").split("\t")
                if len(parts) < 11:
                    continue
                feature_code = parts[7].strip().upper()
                if feature_code in _EXCLUDED_GEONAMES_FEATURE_CODES:
                    continue
                name = parts[1].strip()
                lat = parts[4].strip()
                lon = parts[5].strip()
                cc = parts[8].strip().upper()
                admin1 = parts[10].strip()
                if name and lat and lon and cc:
                    rows.append(f"{lat}\t{lon}\t{name}\t{admin1}\t{cc}\n")

    dest_tsv_gz.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(dest_tsv_gz, "wt", encoding="utf-8") as out_fh:
        out_fh.writelines(rows)


def _merge_seed_and_geonames(
    loaded: list[tuple[float, float, str, str, str]],
    *,
    seed_dedup_radius_km: float = 8.0,
) -> list[tuple[float, float, str, str, str]]:
    """Keep built-in localized seed cities first and append non-duplicate GeoNames cities."""
    merged = list(_BUILTIN_SEED_CITIES)
    seeds_by_cc: dict[str, list[tuple[float, float]]] = {}
    for s_lat, s_lon, _, _, s_cc in merged:
        seeds_by_cc.setdefault(s_cc.upper(), []).append((s_lat, s_lon))

    for entry in loaded:
        g_lat, g_lon, _, _, g_cc = entry
        cc_seeds = seeds_by_cc.get(g_cc.upper(), ())
        if any(haversine_km(g_lat, g_lon, s_lat, s_lon) <= seed_dedup_radius_km for s_lat, s_lon in cc_seeds):
            continue
        merged.append(entry)
    return merged


def _load_geonames_tsv_gz(path: Path) -> list[tuple[float, float, str, str, str]]:
    entries: list[tuple[float, float, str, str, str]] = []
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) < 5:
                continue
            try:
                lat = float(parts[0])
                lon = float(parts[1])
            except ValueError:
                continue
            entries.append((lat, lon, parts[2], parts[3], parts[4]))
    return entries


def infer_home_bases(
    records: list[dict[str, Any]],
    *,
    radius_km: float = 50.0,
    min_days: int = 3,
    enable_secondary: bool = True,
    manual_home_coords: tuple[float, float] | None = None,
    resolver: OfflineGeoResolver | None = None,
) -> list[HomeBase]:
    """
    Infer primary (and optional secondary) user home bases by counting distinct active
    calendar days per geographic cluster rather than raw photo volume.
    """
    if manual_home_coords is not None:
        norm_manual = normalize_wgs84_coords(manual_home_coords[0], manual_home_coords[1])
        m_lat, m_lon = norm_manual if norm_manual is not None else (float(manual_home_coords[0]), float(manual_home_coords[1]))
        place = resolver.resolve(m_lat, m_lon) if resolver is not None else None
        return [
            HomeBase(
                lat=m_lat,
                lon=m_lon,
                city=place.city if place else "Home",
                country_code=place.country_code if place else "",
                country_name=place.country_name if place else "",
                distinct_days=max(1, min_days),
                photo_count=0,
                dominant_tz_offset_ms=None,
                is_primary=True,
            )
        ]

    geo_records: list[tuple[dict[str, Any], float, float]] = []
    for r in records:
        norm = normalize_wgs84_coords(r.get("geo_lat"), r.get("geo_lon"))
        if norm is not None:
            geo_records.append((r, norm[0], norm[1]))
    if not geo_records:
        return []

    # Sort deterministically so clustering is order-independent regardless of DB scan order
    geo_records.sort(
        key=lambda item: (
            int(item[0].get("taken_at_ms") or 0),
            round(item[1], 5),
            round(item[2], 5),
            str(item[0].get("media_key") or ""),
        )
    )

    clusters: list[dict[str, Any]] = []
    for rec, lat, lon in geo_records:
        ts = rec.get("taken_at_ms")
        tz = rec.get("timezone_offset_ms")
        local_day: int | None = None
        if ts is not None:
            local_ms = int(ts) + (int(tz) if tz is not None else 0)
            local_day = local_ms // 86_400_000

        matched: dict[str, Any] | None = None
        best_dist = radius_km + 1.0
        for cl in clusters:
            d = haversine_km(lat, lon, cl["lat"], cl["lon"])
            if d <= radius_km and d < best_dist:
                matched = cl
                best_dist = d

        if matched is None:
            matched = {
                "lat": lat,
                "lon": lon,
                "x_sum": 0.0,
                "y_sum": 0.0,
                "z_sum": 0.0,
                "count": 0,
                "days": set(),
                "cities": Counter(),
                "tzs": Counter(),
            }
            clusters.append(matched)

        # Accumulate 3D spherical unit n-vector (antimeridian- & high-latitude-safe centroid)
        lat_rad = math.radians(lat)
        lon_rad = math.radians(lon)
        cos_lat = math.cos(lat_rad)
        matched["x_sum"] += cos_lat * math.cos(lon_rad)
        matched["y_sum"] += cos_lat * math.sin(lon_rad)
        matched["z_sum"] += math.sin(lat_rad)
        matched["count"] += 1
        hyp = math.hypot(matched["x_sum"], matched["y_sum"])
        if hyp > 1e-12 or abs(matched["z_sum"]) > 1e-12:
            matched["lat"] = math.degrees(math.atan2(matched["z_sum"], hyp))
            matched["lon"] = math.degrees(math.atan2(matched["y_sum"], matched["x_sum"]))
        if local_day is not None:
            matched["days"].add(local_day)
        city = (rec.get("geo_city") or "").strip()
        cc = (rec.get("geo_country_code") or "").strip()
        cname = (rec.get("geo_country_name") or "").strip()
        if city:
            matched["cities"][(city, cc, cname)] += 1
        if tz is not None:
            matched["tzs"][int(tz)] += 1

    clusters.sort(key=lambda c: (len(c["days"]), c["count"]), reverse=True)
    top = clusters[0]
    if len(top["days"]) < min_days and len(geo_records) < 5:
        return []
    if len(top["days"]) == 0 and top["count"] < 5:
        return []

    def _to_home_base(cl: dict[str, Any], *, is_primary: bool) -> HomeBase:
        if cl["cities"]:
            city, cc, cname = cl["cities"].most_common(1)[0][0]
        elif resolver is not None:
            place = resolver.resolve(cl["lat"], cl["lon"])
            city = place.city if place else ""
            cc = place.country_code if place else ""
            cname = place.country_name if place else ""
        else:
            city, cc, cname = "", "", ""
        dom_tz = cl["tzs"].most_common(1)[0][0] if cl["tzs"] else None
        return HomeBase(
            lat=round(float(cl["lat"]), 6),
            lon=round(float(cl["lon"]), 6),
            city=city,
            country_code=cc,
            country_name=cname,
            distinct_days=len(cl["days"]),
            photo_count=int(cl["count"]),
            dominant_tz_offset_ms=dom_tz,
            is_primary=is_primary,
        )

    bases = [_to_home_base(top, is_primary=True)]
    if enable_secondary and len(clusters) > 1:
        sec_min_days = max(5, int(round(0.25 * max(1, len(top["days"])))))
        for cand in clusters[1:]:
            if len(cand["days"]) >= sec_min_days:
                bases.append(_to_home_base(cand, is_primary=False))
    return bases


def classify_mobility_state(
    lat: float | None,
    lon: float | None,
    *,
    country_code: str | None,
    timezone_offset_ms: int | None,
    home_bases: list[HomeBase],
    home_radius_km: float = 50.0,
    day_trip_max_km: float = 120.0,
) -> tuple[str, float | None]:
    """
    Classify a photo's mobility state relative to inferred home bases:
    `home_base`, `day_trip`, `domestic_trip`, `international_trip`, `away_tz_hint`, or `unknown`.
    """
    if not home_bases:
        return "unknown", None

    primary = home_bases[0]
    norm = normalize_wgs84_coords(lat, lon)
    if norm is not None:
        n_lat, n_lon = norm
        dist_km = min(haversine_km(n_lat, n_lon, hb.lat, hb.lon) for hb in home_bases)
        rounded = round(dist_km, 2)
        if dist_km <= home_radius_km:
            return "home_base", rounded
        cc = (country_code or "").strip().upper()
        primary_cc = (primary.country_code or "").strip().upper()
        if cc and primary_cc and cc != primary_cc:
            return "international_trip", rounded
        if dist_km <= day_trip_max_km:
            return "day_trip", rounded
        return "domestic_trip", rounded

    # DST-safe away timezone hint: require >= 2 hours (7_200_000 ms) offset difference
    if (
        timezone_offset_ms is not None
        and primary.dominant_tz_offset_ms is not None
        and abs(int(timezone_offset_ms) - int(primary.dominant_tz_offset_ms)) >= 7_200_000
    ):
        return "away_tz_hint", None

    return "unknown", None
