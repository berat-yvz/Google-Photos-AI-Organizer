"""In-page Patchright batchexecute RPC client ported from GPTK v3.3.1."""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import random
import urllib.parse
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from typing import Any, Literal, TypeVar

from src.geo_intelligence import normalize_wgs84_coords
from src.models import (
    RpcAlbum,
    RpcAlbumItem,
    RpcBulkMediaInfo,
    RpcLibraryItem,
    WizGlobalData,
)
from src.safety import assert_rpc_allowed

T = TypeVar("T")


class AuthenticationRequiredError(RuntimeError):
    """Raised when Google Photos session tokens are absent or expired."""


class ApiRequestError(RuntimeError):
    """Error returned by Google batchexecute or after transport retries."""

    def __init__(self, message: str, *, rpcid: str, code: int | None = None, retryable: bool = True) -> None:
        super().__init__(message)
        self.rpcid = rpcid
        self.code = code
        self.retryable = retryable


class MissingPayloadError(RuntimeError):
    """Envelope contained neither a payload nor an explicit error code."""


def safe_get(obj: Any, *keys: int | str, default: Any = None) -> Any:
    """Safely traverse nested lists and dicts returned by Google batchexecute."""
    cur = obj
    for key in keys:
        if cur is None:
            return default
        if isinstance(cur, list):
            if not isinstance(key, int) or key < -len(cur) or key >= len(cur):
                return default
            cur = cur[key]
        elif isinstance(cur, dict):
            if key in cur:
                cur = cur[key]
            elif str(key) in cur:
                cur = cur[str(key)]
            else:
                return default
        else:
            return default
    return default if cur is None else cur


RETRYABLE_GRPC_CODES: frozenset[int] = frozenset({4, 8, 13, 14})  # DEADLINE_EXCEEDED, RESOURCE_EXHAUSTED, INTERNAL, UNAVAILABLE
AUTH_GRPC_CODES: frozenset[int] = frozenset({16})  # UNAUTHENTICATED


def _envelope_error_code(envelope: list[Any]) -> int | None:
    if len(envelope) <= 5:
        return None
    status = envelope[5]
    code = status[0] if isinstance(status, list) and status else status
    return code if isinstance(code, int) else None


def _parse_retry_after_seconds(raw_header: Any) -> float | None:
    """Parse HTTP Retry-After numeric seconds header (clamped to [0.5, 60.0])."""
    if raw_header is None:
        return None
    s = str(raw_header).strip()
    if not s:
        return None
    try:
        secs = float(s)
    except ValueError:
        return None
    if secs <= 0:
        return None
    return max(0.5, min(60.0, secs))


def parse_wrb_fr_response(response_body: str, rpcid: str) -> Any:
    """Parse batchexecute response text by scanning all wrb.fr lines for the matching rpcid envelope."""
    if not response_body or not response_body.strip():
        raise RuntimeError("Empty response body from batchexecute")

    json_lines = [line for line in response_body.splitlines() if "wrb.fr" in line]
    if not json_lines:
        raise RuntimeError("No wrb.fr envelope found in response")

    matched_envelope: list[Any] | None = None
    fallback_envelope: list[Any] | None = None
    for line in json_lines:
        try:
            parsed_line = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed_line, list):
            continue
        for item in parsed_line:
            if not isinstance(item, list) or not item or item[0] != "wrb.fr":
                continue
            if fallback_envelope is None:
                fallback_envelope = item
            if len(item) > 1 and item[1] == rpcid:
                matched_envelope = item
                break
        if matched_envelope is not None:
            break

    envelope = matched_envelope if matched_envelope is not None else fallback_envelope
    if not isinstance(envelope, list):
        raise RuntimeError("Malformed wrb.fr envelope")

    payload = envelope[2] if len(envelope) > 2 else None
    if payload is None or payload == "":
        code = _envelope_error_code(envelope)
        if code is not None:
            is_retryable = code in RETRYABLE_GRPC_CODES or code in AUTH_GRPC_CODES
            raise ApiRequestError(
                f"Google API error {code} for {rpcid}",
                rpcid=rpcid,
                code=code,
                retryable=is_retryable,
            )
        raise MissingPayloadError("Missing payload in wrb.fr response")

    return json.loads(payload)


def _to_epoch_ms(val: Any) -> int | None:
    """Convert numeric seconds/milliseconds timestamp (or [ts, tz] pair) into integer milliseconds."""
    if isinstance(val, list):
        val = val[0] if val else None
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        num = float(val)
    elif isinstance(val, str) and val.strip().isdigit():
        num = float(val.strip())
    else:
        return None
    if num <= 0:
        return None
    if num < 10_000_000_000:
        return int(num * 1000)
    return int(num)


def _to_int_or_none(val: Any) -> int | None:
    """Convert numeric offset value into an integer, preserving signed offsets."""
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        s = val.strip()
        if s and (s.isdigit() or (s[0] in "+-" and s[1:].isdigit())):
            return int(s)
    return None


def parse_album_entry(item_data: Any) -> RpcAlbum | None:
    album_key = safe_get(item_data, 0)
    if not isinstance(album_key, str) or not album_key:
        return None
    title = safe_get(item_data, -1, "72930366", 1, default="")
    meta = safe_get(item_data, -1, "72930366", 2)
    return RpcAlbum(
        album_media_key=album_key,
        owner_actor_id=safe_get(item_data, 6, 0),
        title=str(title) if title is not None else "",
        cover_thumb_url=safe_get(item_data, 1, 0),
        item_count=int(safe_get(item_data, -1, "72930366", 3, default=0) or 0),
        is_shared=bool(safe_get(item_data, -1, "72930366", 4, default=False)),
        auth_key=safe_get(item_data, -1, "72930366", 5),
        creation_ts_ms=_to_epoch_ms(safe_get(meta, 4)),
        start_ts_ms=_to_epoch_ms(safe_get(meta, 5)) or _to_epoch_ms(safe_get(meta, 0)),
        end_ts_ms=_to_epoch_ms(safe_get(meta, 6)) or _to_epoch_ms(safe_get(meta, 1)),
        modified_ts_ms=_to_epoch_ms(safe_get(meta, 9)),
    )


def parse_albums_page(data: Any) -> tuple[list[RpcAlbum], str | None]:
    if not data:
        return [], None
    raw_items = safe_get(data, 0, default=[])
    albums: list[RpcAlbum] = []
    if isinstance(raw_items, list):
        for entry in raw_items:
            parsed = parse_album_entry(entry)
            if parsed is not None:
                albums.append(parsed)
    next_page_id = safe_get(data, 1)
    return albums, str(next_page_id) if next_page_id else None


def parse_album_item(item_data: Any) -> RpcAlbumItem | None:
    album_item_key = safe_get(item_data, 0)
    dedup_key = safe_get(item_data, 3)
    if not isinstance(album_item_key, str) or not isinstance(dedup_key, str) or not dedup_key:
        return None
    return RpcAlbumItem(
        album_item_media_key=album_item_key,
        dedup_key=dedup_key,
        thumb_url=safe_get(item_data, 1, 0),
        timestamp=_to_epoch_ms(safe_get(item_data, 2)),
        timezone_offset=_to_int_or_none(safe_get(item_data, 4)),
        creation_timestamp=_to_epoch_ms(safe_get(item_data, 5)),
    )


def parse_album_items_page(data: Any) -> tuple[list[RpcAlbumItem], str | None]:
    if not data:
        return [], None
    raw_items = safe_get(data, 1, default=[])
    items: list[RpcAlbumItem] = []
    if isinstance(raw_items, list):
        for entry in raw_items:
            parsed = parse_album_item(entry)
            if parsed is not None:
                items.append(parsed)
    next_page_id = safe_get(data, 2)
    return items, str(next_page_id) if next_page_id else None


def parse_library_item(item_data: Any) -> RpcLibraryItem | None:
    media_key = safe_get(item_data, 0)
    dedup_key = safe_get(item_data, 3)
    thumb = safe_get(item_data, 1, 0)
    if not isinstance(media_key, str) or not media_key:
        return None
    if not isinstance(dedup_key, str) or not dedup_key:
        return None
    if not isinstance(thumb, str) or not thumb:
        return None

    ownership_markers = safe_get(item_data, 7, default=[])
    is_owned = True
    if isinstance(ownership_markers, list):
        is_owned = not any(isinstance(sub, list) and 27 in sub for sub in ownership_markers)

    coords = safe_get(item_data, -1, "129168200", 1, 0)
    loc_coords: list[float] | None = None
    if isinstance(coords, list) and len(coords) >= 2:
        norm_coords = normalize_wgs84_coords(coords[0], coords[1])
        if norm_coords is not None:
            loc_coords = [norm_coords[0], norm_coords[1]]
    loc_name = safe_get(item_data, -1, "129168200", 1, 4, 0, 1, 0, 0)

    return RpcLibraryItem(
        media_key=media_key,
        dedup_key=dedup_key,
        thumbnail_url=thumb,
        res_width=_to_int_or_none(safe_get(item_data, 1, 1)),
        res_height=_to_int_or_none(safe_get(item_data, 1, 2)),
        timestamp=_to_epoch_ms(safe_get(item_data, 2)),
        timezone_offset=_to_int_or_none(safe_get(item_data, 4)),
        creation_timestamp=_to_epoch_ms(safe_get(item_data, 5)),
        is_archived=bool(safe_get(item_data, 13, default=False)),
        is_favorite=bool(safe_get(item_data, -1, "163238866", 0, default=False)),
        is_owned=is_owned,
        video_duration=_to_int_or_none(safe_get(item_data, -1, "76647426", 0)),
        description_short=safe_get(item_data, -1, "396644657", 0),
        is_live_photo=safe_get(item_data, -1, "146008172") is not None,
        location_name=str(loc_name) if loc_name else None,
        location_coords=loc_coords,
    )


def parse_library_timeline_page(data: Any) -> tuple[list[RpcLibraryItem], str | None, int | None]:
    if not data:
        return [], None, None
    raw_items = safe_get(data, 0, default=[])
    items: list[RpcLibraryItem] = []
    if isinstance(raw_items, list):
        for entry in raw_items:
            parsed = parse_library_item(entry)
            if parsed is not None:
                items.append(parsed)
    next_page_id = safe_get(data, 1)
    raw_ts = safe_get(data, 2)
    last_ts = _to_int_or_none(raw_ts[0] if isinstance(raw_ts, list) and raw_ts else raw_ts)
    return items, (str(next_page_id) if next_page_id else None), last_ts


def parse_search_page(data: Any) -> tuple[list[RpcLibraryItem], str | None]:
    """Parse EzkLib generic search response page."""
    if not data:
        return [], None
    raw_items = safe_get(data, 0, default=[])
    items: list[RpcLibraryItem] = []
    if isinstance(raw_items, list):
        for entry in raw_items:
            parsed = parse_library_item(entry)
            if parsed is not None:
                items.append(parsed)
    next_page_id = safe_get(data, 1)
    return items, str(next_page_id) if next_page_id else None


def parse_bulk_media_info(data: Any) -> list[RpcBulkMediaInfo]:
    entries = safe_get(data, 0, 1, default=[])
    if not isinstance(entries, list):
        return []
    results: list[RpcBulkMediaInfo] = []
    for entry in entries:
        media_key = safe_get(entry, 0)
        if not isinstance(media_key, str) or not media_key:
            continue
        results.append(
            RpcBulkMediaInfo(
                media_key=media_key,
                description_full=safe_get(entry, 1, 2),
                file_name=safe_get(entry, 1, 3),
                size_bytes=safe_get(entry, 1, 9),
                timestamp=_to_epoch_ms(safe_get(entry, 1, 6)),
                timezone_offset=_to_int_or_none(safe_get(entry, 1, 7)),
                creation_timestamp=_to_epoch_ms(safe_get(entry, 1, 8)),
            )
        )
    return results


def assert_continuation_page(items: list[Any], requested_page_id: str | None) -> None:
    """Prevent silent truncation when Google returns an empty continuation page."""
    if requested_page_id and not items:
        raise RuntimeError("Google Photos returned an empty continuation page mid-pagination.")


@dataclass
class BisectionStats:
    applied: int = 0
    rejected: int = 0
    not_isolated: int = 0


@dataclass
class BisectionOutcome:
    applied_items: list[Any]
    failed_items: list[Any]
    error: Exception | None = None


async def apply_with_bisection(
    rpc_fn: Callable[[list[T]], Awaitable[Any]],
    chunk: list[T],
    *,
    stats: BisectionStats | None = None,
    max_rejections_without_success: int = 50,
    is_split: bool = False,
) -> BisectionOutcome:
    """
    Execute a batch write RPC; if Google rejects the batch deterministically
    (retryable=False), bisect the batch recursively to isolate bad items.
    """
    active_stats = stats or BisectionStats()
    if not chunk:
        return BisectionOutcome(applied_items=[], failed_items=[])
    try:
        await rpc_fn(chunk)
        active_stats.applied += len(chunk)
        return BisectionOutcome(applied_items=list(chunk), failed_items=[])
    except ApiRequestError as exc:
        if exc.retryable:
            return BisectionOutcome(applied_items=[], failed_items=list(chunk), error=exc)
        if len(chunk) == 1:
            active_stats.rejected += 1
            return BisectionOutcome(applied_items=[], failed_items=list(chunk), error=exc)
        if active_stats.applied == 0 and active_stats.rejected >= max_rejections_without_success:
            active_stats.not_isolated += len(chunk)
            return BisectionOutcome(applied_items=[], failed_items=list(chunk), error=exc)

        mid = (len(chunk) + 1) // 2
        left = await apply_with_bisection(
            rpc_fn,
            chunk[:mid],
            stats=active_stats,
            max_rejections_without_success=max_rejections_without_success,
            is_split=True,
        )
        right = await apply_with_bisection(
            rpc_fn,
            chunk[mid:],
            stats=active_stats,
            max_rejections_without_success=max_rejections_without_success,
            is_split=True,
        )
        return BisectionOutcome(
            applied_items=[*left.applied_items, *right.applied_items],
            failed_items=[*left.failed_items, *right.failed_items],
            error=left.error or right.error or exc,
        )


_IN_PAGE_FETCH_JS = """
async ({ url, body, timeoutMs }) => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
        const response = await fetch(url, {
            method: 'POST',
            credentials: 'include',
            headers: {
                'content-type': 'application/x-www-form-urlencoded;charset=UTF-8',
            },
            body,
            signal: controller.signal,
        });
        const text = await response.text();
        const retryAfter = response.headers ? response.headers.get('retry-after') : null;
        return { ok: response.ok, status: response.status, statusText: response.statusText, text, retryAfter };
    } finally {
        clearTimeout(timer);
    }
}
"""


class GPhotosRpcClient:
    """
    Executes Google Photos batchexecute RPCs directly inside a live Patchright Page
    via browser fetch(credentials='include') to maintain TLS and cookie consistency.
    """

    MAX_RETRIES = 3
    RETRY_BASE_DELAY_SEC = 2.0
    RETRY_MAX_DELAY_SEC = 30.0

    def __init__(
        self,
        page: Any,
        *,
        allow_writes: bool = False,
        allow_shared_writes: bool = False,
        timeout_ms: int = 60_000,
        sleep_fn: Callable[[float], Awaitable[Any]] | None = None,
    ) -> None:
        self.page = page
        self.allow_writes = allow_writes
        self.allow_shared_writes = allow_shared_writes
        self.timeout_ms = timeout_ms
        self._sleep_fn = sleep_fn or asyncio.sleep
        self._global_data: WizGlobalData | None = None

    async def extract_wiz_global_data(self, *, force_refresh: bool = False) -> WizGlobalData:
        """Read fresh SNlM0e (at) and FdrFJe (f.sid) tokens from window.WIZ_global_data."""
        if self._global_data is not None and not force_refresh:
            return self._global_data

        current_url = self.page.url or ""
        if "accounts.google.com" in current_url or "/about" in current_url:
            raise AuthenticationRequiredError(
                "Google Fotoğraflar oturumu açık değil (giriş sayfasına yönlendirildi). "
                "Lütfen önce 'python main.py init-login' komutunu çalıştırın."
            )

        if hasattr(self.page, "wait_for_selector"):
            with contextlib.suppress(Exception):
                await self.page.wait_for_selector(
                    'script[data-id="_gd"]', state="attached", timeout=10_000
                )

        extract_js = """() => {
                let g = window.WIZ_global_data;
                if (!g) {
                    const el = document.querySelector('script[data-id="_gd"]');
                    if (el && el.textContent) {
                        const txt = el.textContent;
                        const start = txt.indexOf('{');
                        const end = txt.lastIndexOf('}');
                        if (start !== -1 && end > start) {
                            try {
                                g = JSON.parse(txt.slice(start, end + 1));
                            } catch (e) {
                                g = null;
                            }
                        }
                    }
                }
                if (!g) return null;
                return {
                    at: g.SNlM0e || null,
                    f_sid: g.FdrFJe || null,
                    bl: g.cfb2h || null,
                    path: g.eptZe || g.Im6cmf || '/_/PhotosUi/',
                    account: g.oPEP7c || '',
                    rapt: typeof g.Dbw5Ud === 'string' ? g.Dbw5Ud : null,
                    pathname: window.location.pathname || '/'
                };
            }"""

        raw = await self.page.evaluate(extract_js)
        if not raw:
            try:
                if "isolated_context" in inspect.signature(self.page.evaluate).parameters:
                    raw = await self.page.evaluate(extract_js, isolated_context=False)
            except Exception:
                pass

        if not raw or not raw.get("at") or not raw.get("f_sid") or not raw.get("bl"):
            raise AuthenticationRequiredError(
                "Google Fotoğraflar oturum tokenları (WIZ_global_data.SNlM0e / FdrFJe) bulunamadı. "
                "Lütfen önce 'python main.py init-login' komutunu çalıştırın."
            )

        path = str(raw["path"])
        if not path.startswith("/"):
            path = f"/{path}"
        if not path.endswith("/"):
            path = f"{path}/"

        self._global_data = WizGlobalData(
            at=str(raw["at"]),
            f_sid=str(raw["f_sid"]),
            bl=str(raw["bl"]),
            path=path,
            account=str(raw.get("account") or ""),
            rapt=raw.get("rapt"),
        )
        return self._global_data

    async def make_api_request(self, rpcid: str, request_data: Any) -> Any:
        """Send an allowlisted batchexecute RPC inside the live browser page."""
        assert_rpc_allowed(
            rpcid,
            allow_writes=self.allow_writes,
            allow_shared_writes=self.allow_shared_writes,
        )

        last_error: Exception | None = None
        missing_payload_attempts = 0
        reloaded_for_auth = False

        for attempt in range(1, self.MAX_RETRIES + 1):
            gdata = await self.extract_wiz_global_data(force_refresh=(attempt > 1 and reloaded_for_auth))
            source_path = await self.page.evaluate("() => window.location.pathname || '/'")

            wrapped_data = [[[rpcid, json.dumps(request_data, separators=(",", ":")), None, "generic"]]]
            body = (
                f"f.req={urllib.parse.quote(json.dumps(wrapped_data, separators=(',', ':')), safe='')}"
                f"&at={urllib.parse.quote(gdata.at, safe='')}&"
            )

            params = {
                "rpcids": rpcid,
                "source-path": source_path,
                "f.sid": gdata.f_sid,
                "bl": gdata.bl,
                "pageId": "none",
                "rt": "c",
            }
            if gdata.rapt:
                params["rapt"] = gdata.rapt

            url = f"https://photos.google.com{gdata.path}data/batchexecute?{urllib.parse.urlencode(params)}"
            retry_after_sec: float | None = None

            try:
                resp = await self.page.evaluate(
                    _IN_PAGE_FETCH_JS,
                    {"url": url, "body": body, "timeoutMs": self.timeout_ms},
                )
                status = int(resp.get("status") or 0)
                retry_after_sec = _parse_retry_after_seconds(resp.get("retryAfter"))
                if status in (401, 403) and not reloaded_for_auth:
                    reloaded_for_auth = True
                    self._global_data = None
                    await self.page.reload(wait_until="domcontentloaded")
                    await self.extract_wiz_global_data(force_refresh=True)
                    raise RuntimeError(f"HTTP {status} — refreshed WIZ_global_data")

                if not resp.get("ok"):
                    raise RuntimeError(f"HTTP {status} {resp.get('statusText', '')}")

                return parse_wrb_fr_response(resp.get("text") or "", rpcid)
            except ApiRequestError as exc:
                if exc.code in AUTH_GRPC_CODES and not reloaded_for_auth:
                    reloaded_for_auth = True
                    self._global_data = None
                    await self.page.reload(wait_until="domcontentloaded")
                    await self.extract_wiz_global_data(force_refresh=True)
                    last_error = exc
                elif not exc.retryable:
                    raise
                else:
                    last_error = exc
            except MissingPayloadError as exc:
                missing_payload_attempts += 1
                last_error = exc
            except AuthenticationRequiredError:
                raise
            except Exception as exc:
                last_error = exc

            if attempt < self.MAX_RETRIES:
                cap = min(self.RETRY_MAX_DELAY_SEC, self.RETRY_BASE_DELAY_SEC * (2 ** (attempt - 1)))
                delay = retry_after_sec if retry_after_sec is not None else random.uniform(0.0, cap)
                await self._sleep_fn(delay)

        raise ApiRequestError(
            f"{rpcid} request failed after {self.MAX_RETRIES} attempts: {last_error}",
            rpcid=rpcid,
            retryable=missing_payload_attempts < self.MAX_RETRIES,
        )

    async def get_albums_page(
        self,
        page_id: str | None = None,
        page_size: int = 100,
    ) -> tuple[list[RpcAlbum], str | None]:
        raw = await self.make_api_request(
            "Z5xsfc",
            [page_id, None, None, None, 1, None, None, page_size, [2], 5],
        )
        return parse_albums_page(raw)

    async def get_all_albums(self, page_size: int = 100) -> list[RpcAlbum]:
        albums: list[RpcAlbum] = []
        next_page_id: str | None = None
        while True:
            page_items, next_cursor = await self.get_albums_page(page_id=next_page_id, page_size=page_size)
            assert_continuation_page(page_items, next_page_id)
            albums.extend(page_items)
            if not next_cursor:
                break
            next_page_id = next_cursor
        return albums

    async def get_album_page(
        self,
        album_media_key: str,
        page_id: str | None = None,
        auth_key: str | None = None,
    ) -> tuple[list[RpcAlbumItem], str | None]:
        raw = await self.make_api_request(
            "snAcKc",
            [album_media_key, page_id, None, auth_key],
        )
        return parse_album_items_page(raw)

    async def get_all_album_items(
        self,
        album_media_key: str,
        auth_key: str | None = None,
    ) -> list[RpcAlbumItem]:
        items: list[RpcAlbumItem] = []
        next_page_id: str | None = None
        while True:
            page_items, next_cursor = await self.get_album_page(
                album_media_key=album_media_key,
                page_id=next_page_id,
                auth_key=auth_key,
            )
            assert_continuation_page(page_items, next_page_id)
            items.extend(page_items)
            if not next_cursor:
                break
            next_page_id = next_cursor
        return items

    async def get_library_page(
        self,
        *,
        page_id: str | None = None,
        timestamp: int | None = None,
        page_size: int = 500,
        source: Literal["library", "archive", "both"] = "library",
    ) -> tuple[list[RpcLibraryItem], str | None, int | None]:
        source_map = {"library": 1, "archive": 2, "both": 3}
        raw = await self.make_api_request(
            "lcxiM",
            [page_id, timestamp, page_size, None, 1, source_map[source]],
        )
        return parse_library_timeline_page(raw)

    async def search_library_page(
        self,
        query: str,
        page_id: str | None = None,
    ) -> tuple[list[RpcLibraryItem], str | None]:
        """Query Google Photos built-in server search index via read-only EzkLib RPC."""
        raw = await self.make_api_request("EzkLib", [query, None, page_id])
        return parse_search_page(raw)

    async def search_library_keys(
        self,
        query: str,
        *,
        max_pages: int = 6,
    ) -> tuple[set[str], set[str]]:
        """Collect media_key and dedup_key sets from up to `max_pages` of an EzkLib search."""
        media_keys: set[str] = set()
        dedup_keys: set[str] = set()
        next_page_id: str | None = None
        for _ in range(max(1, int(max_pages))):
            items, next_cursor = await self.search_library_page(query, page_id=next_page_id)
            for item in items:
                media_keys.add(item.media_key)
                dedup_keys.add(item.dedup_key)
            if not next_cursor or not items:
                break
            next_page_id = next_cursor
        return media_keys, dedup_keys

    async def get_batch_media_info(
        self,
        media_keys: Iterable[str],
        *,
        chunk_size: int = 500,
    ) -> list[RpcBulkMediaInfo]:
        keys_list = list(media_keys)
        results: list[RpcBulkMediaInfo] = []
        mask = [[*([None] * 24), [], *([None] * 10), []]]
        for i in range(0, len(keys_list), chunk_size):
            chunk = keys_list[i : i + chunk_size]
            mapped = [[k] for k in chunk]
            raw = await self.make_api_request("EWgK9e", [[[mapped], mask]])
            results.extend(parse_bulk_media_info(raw))
        return results

    async def create_album(self, album_name: str) -> str:
        raw = await self.make_api_request("OXvT9d", [album_name, None, 2])
        album_key = safe_get(raw, 0, 0)
        if not isinstance(album_key, str) or not album_key:
            raise RuntimeError(f"Album '{album_name}' was not created: missing album key in response.")
        return album_key

    async def add_items_to_album(self, media_keys: list[str], album_media_key: str) -> Any:
        return await self.make_api_request("E1Cajb", [media_keys, album_media_key])

    async def add_items_to_shared_album(self, media_keys: list[str], album_media_key: str) -> Any:
        mapped = [[[k]] for k in media_keys]
        return await self.make_api_request(
            "laUYf",
            [album_media_key, [2, None, mapped, None, None, None, [1]]],
        )
