"""Offline tests: cached embeddings must match the configured output dimension."""

from __future__ import annotations

import numpy as np

from src.cluster_planner import _is_cached_embedding_compatible


def _vec(dim: int) -> np.ndarray:
    return np.ones(dim, dtype=np.float32) / np.sqrt(dim)


def test_cached_vector_with_stale_dimension_is_rejected_when_expected_dim_set() -> None:
    # Cache written at 3072d (provider default); config later switched to MRL 768d.
    assert not _is_cached_embedding_compatible(
        _vec(3072),
        stored_model="gemini-embedding-001",
        stored_dim=3072,
        eff_provider="gemini",
        eff_model="gemini-embedding-001",
        expected_dim=768,
    )


def test_cached_vector_matching_expected_dimension_is_accepted() -> None:
    assert _is_cached_embedding_compatible(
        _vec(768),
        stored_model="gemini-embedding-001",
        stored_dim=768,
        eff_provider="gemini",
        eff_model="gemini-embedding-001",
        expected_dim=768,
    )


def test_expected_dim_none_keeps_previous_behaviour() -> None:
    assert _is_cached_embedding_compatible(
        _vec(3072),
        stored_model="gemini-embedding-001",
        stored_dim=3072,
        eff_provider="gemini",
        eff_model="gemini-embedding-001",
    )


def test_model_mismatch_and_stored_dim_mismatch_still_rejected() -> None:
    assert not _is_cached_embedding_compatible(
        _vec(1024),
        stored_model="ollama:bge-m3",
        stored_dim=1024,
        eff_provider="gemini",
        eff_model="gemini-embedding-001",
        expected_dim=None,
    )
    assert not _is_cached_embedding_compatible(
        _vec(768),
        stored_model="gemini-embedding-001",
        stored_dim=3072,
        eff_provider="gemini",
        eff_model="gemini-embedding-001",
    )
