import numpy as np
import pytest

from src.album_fusion import AlbumFusion, album_scores, plan_item


def model():
    return AlbumFusion(
        {"a": ["1", "2", "3"], "b": ["4", "5", "6"]},
        {"1": "shore", "4": "night"},
        [(1000, "a"), (2000, "a"), (3000, "a"), (905000, "b")],
    )


def test_temporal_window_and_scene_veto():
    scores = [[0.7, 0.2]]
    decide = model().decide
    good = decide(scores, scores, scene="shore", timestamp_ms=1000)
    assert good.reason == "candidate" and good.context == 1 and good.neighbors == 3
    assert decide(scores, scores, scene="night", timestamp_ms=1000).reason == "scene_unconfirmed"
    assert decide(scores, scores, scene="document", timestamp_ms=1000).reason == "document"
    assert decide(scores, scores).reason == "context"


def test_disagreement_and_mixed_frames():
    a, b = [0.8, 0.1], [0.1, 0.8]
    assert model().decide([a], [b]).reason == "disagreement"
    batch = [a, a, a, b]
    assert model().decide(batch, batch).reason == "mixed_frames"
    assert model().decide([a] * 4, [a] * 4, timestamp_ms=1000).frames == 4
    assert model().decide([[0.51, 0.5]], [[0.51, 0.5]]).reason == "weak"


def test_invalid_inputs():
    with pytest.raises(ValueError):
        model().decide([[1, 0]], [[np.nan, 1]])
    with pytest.raises(ValueError):
        model().decide([[1, 0]], [[1, 0], [1, 0]])
    with pytest.raises(ValueError):
        album_scores([], {}, {"a": ["1", "1", "2"]}, {})


def test_manual_feedback_changes_scores():
    groups = {"a": ["1", "2", "3"], "b": ["4", "5", "6"]}
    vectors = dict(
        zip(
            "123456q",
            np.array([[1, 0], [0, 1], [0, 1], [0, 1], [1, 0], [0, 1], [1, 0]], dtype=float),
            strict=True,
        )
    )
    raw = album_scores(["q"], vectors, groups, {})
    learned = album_scores(["q"], vectors, groups, {"1": "b"})
    assert learned[0, 0] > raw[0, 0] and learned[0, 1] < raw[0, 1]


def test_plan_gate_never_creates_albums():
    a = [[0.7, 0.1]]
    d = model().decide(a, a, timestamp_ms=1000)
    kwargs = dict(
        media_key="x",
        dedup_key="d",
        eligible={"a": "Shore"},
        protected=False,
        phash_distance=15,
        conflicts=0,
        stable=True,
    )
    assert plan_item(d, **kwargs).action_type == "add_to_existing"
    for change in [
        dict(protected=True),
        dict(phash_distance=None),
        dict(phash_distance=6),
        dict(conflicts=1),
        dict(stable=False),
        dict(eligible={}),
    ]:
        item = plan_item(d, **(kwargs | change))
        assert item.action_type == "unassigned_review" and item.target_album_key is None
    assert plan_item(model().decide(a, a), **kwargs).reason == "context"
