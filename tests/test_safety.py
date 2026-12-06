"""Unit tests for hard RPC allowlist and date-based album title prohibition."""

import pytest

from src.safety import (
    FORBIDDEN_RPC_IDS,
    READ_RPC_IDS,
    SHARED_WRITE_RPC_IDS,
    WRITE_RPC_IDS,
    SafetyViolationError,
    assert_rpc_allowed,
    validate_thematic_album_title,
)


def test_read_rpcs_allowed_in_read_only_mode():
    for rpcid in READ_RPC_IDS:
        assert_rpc_allowed(rpcid, allow_writes=False, allow_shared_writes=False)


def test_write_rpcs_blocked_in_read_only_mode():
    for rpcid in WRITE_RPC_IDS:
        with pytest.raises(SafetyViolationError):
            assert_rpc_allowed(rpcid, allow_writes=False)


def test_write_rpcs_allowed_when_writes_enabled():
    for rpcid in WRITE_RPC_IDS:
        assert_rpc_allowed(rpcid, allow_writes=True, allow_shared_writes=False)


def test_shared_write_rpc_disabled_by_default_even_with_writes_enabled():
    for rpcid in SHARED_WRITE_RPC_IDS:
        with pytest.raises(SafetyViolationError):
            assert_rpc_allowed(rpcid, allow_writes=True, allow_shared_writes=False)
        assert_rpc_allowed(rpcid, allow_writes=True, allow_shared_writes=True)


def test_destructive_rpcs_always_blocked():
    for rpcid in FORBIDDEN_RPC_IDS:
        with pytest.raises(SafetyViolationError):
            assert_rpc_allowed(rpcid, allow_writes=True, allow_shared_writes=True)


def test_unknown_rpc_blocked():
    with pytest.raises(SafetyViolationError):
        assert_rpc_allowed("UNKNWN", allow_writes=True, allow_shared_writes=True)


@pytest.mark.parametrize(
    "bad_title",
    [
        "Ocak 2026",
        "14 Mayıs",
        "Mayıs Gezisi",
        "2024 Yaz Tatili",
        "Yaz 2024",
        "2023",
        "May 2025",
        "December Memories",
        "14.05.2024",
        "2025-07",
        "Q2 2025",
        "Geçen Yıl Anıları",
        "Sonbahar Günleri",
    ],
)
def test_date_based_titles_rejected(bad_title: str):
    ok, reason = validate_thematic_album_title(bad_title)
    assert not ok
    assert reason is not None


@pytest.mark.parametrize(
    "good_title",
    [
        "Doğa Yürüyüşleri ve Kamp",
        "Mimari ve Şehir Keşifleri",
        "Belgeler ve Fişler",
        "Ekran Görüntüleri",
        "Üniversite ve Proje Çalışmaları",
        "Deniz ve Sahil Keyfi",
        "Arkadaş Buluşmaları",
    ],
)
def test_thematic_titles_accepted(good_title: str):
    ok, reason = validate_thematic_album_title(good_title)
    assert ok
    assert reason is None
