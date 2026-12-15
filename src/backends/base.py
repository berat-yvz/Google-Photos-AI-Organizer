"""Pluggable photo backend protocols and frozen DTOs (WP-4.4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class PhotoRecordDTO:
    """Immutable read-only photo DTO for ecosystem adapters and plugin hooks."""

    media_key: str
    file_name: str
    local_path: str | None = None
    taken_at_ms: int | None = None
    geo_lat: float | None = None
    geo_lon: float | None = None
    description: str = ""
    source_hint: str = "other"


@dataclass(frozen=True)
class AlbumRecordDTO:
    """Immutable read-only album DTO."""

    album_key: str
    title: str
    item_count: int = 0
    is_shared: bool = False


@runtime_checkable
class PhotoReadBackend(Protocol):
    """Read-only photo library backend protocol (Google Photos RPC, Takeout, Local FS/NAS, Immich)."""

    def list_photos(self, *, limit: int | None = None) -> list[PhotoRecordDTO]: ...

    def list_albums(self) -> list[AlbumRecordDTO]: ...


@runtime_checkable
class PhotoWriteBackend(Protocol):
    """Strictly additive, non-destructive album write backend protocol (NEVER deletes/removes photos)."""

    def create_album(self, title: str) -> str: ...

    def add_items_to_album(self, album_key: str, media_keys: list[str]) -> int: ...
