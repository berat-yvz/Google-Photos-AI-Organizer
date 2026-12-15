"""Pluggable photo library backend adapters (WP-4.4)."""

from src.backends.base import (
    AlbumRecordDTO,
    PhotoReadBackend,
    PhotoRecordDTO,
    PhotoWriteBackend,
)
from src.backends.local_fs import LocalFsBackend
from src.backends.takeout_importer import TakeoutBackend, find_takeout_sidecar_json

__all__ = [
    "AlbumRecordDTO",
    "LocalFsBackend",
    "PhotoReadBackend",
    "PhotoRecordDTO",
    "PhotoWriteBackend",
    "TakeoutBackend",
    "find_takeout_sidecar_json",
]
