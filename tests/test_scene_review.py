import json

import numpy as np
import pytest
from PIL import Image

from src.scene_review import FILES, SCENES, gallery, review, summarize


def scores(*winners):
    x = np.zeros((len(winners), len(SCENES)))
    x[np.arange(len(winners)), winners] = 0.5
    return x


def test_frame_consensus_and_abstention():
    assert summarize(scores(0, 0, 1, 0))["scene"] == "shore"
    assert summarize(scores(0, 0, 1, 1))["scene"] is None
    assert summarize(scores(0) * 0.2)["scene"] is None
    x = scores(0)
    x[0, 1] = 0.49
    assert summarize(x)["scene"] is None
    with pytest.raises(ValueError):
        summarize(scores(0, 1))
    with pytest.raises(ValueError):
        summarize(np.full((1, len(SCENES)), np.nan))


@pytest.fixture
def manifest(tmp_path):
    for f in FILES:
        (tmp_path / f).write_bytes(b"fake")
    for n in range(5):
        Image.new("RGB", (12, 12), (n, 0, 0)).save(tmp_path / f"{n}.png")
    m = tmp_path / "test.json"
    m.write_text(
        json.dumps({"private": ["0.png"], "video": [f"{n}.png" for n in range(1, 5)]}), encoding="utf-8"
    )
    return m


def test_resume_and_invalidation(manifest, tmp_path):
    def crash(paths):
        if len(paths) == 4:
            raise RuntimeError
        return scores(0)

    def factory(_):
        return lambda p: scores(*([0] * len(p)))

    with pytest.raises(RuntimeError):
        review(manifest, tmp_path, factory=lambda _: crash)
    result, hits = review(manifest, tmp_path, factory=factory)
    assert hits == 1
    assert review(manifest, tmp_path, factory=lambda _: pytest.fail()) == (result, 2)
    Image.new("RGB", (10, 10)).save(tmp_path / "0.png")
    assert review(manifest, tmp_path, factory=factory)[1] == 1
    (tmp_path / FILES[1]).write_bytes(b"new")
    assert review(manifest, tmp_path, factory=factory)[1] == 0
    for path in (tmp_path / ".scene-cache").glob("*.json"):
        path.write_text("{", encoding="utf-8")
    assert review(manifest, tmp_path, factory=factory) == (result, 0)


@pytest.mark.parametrize("names", [[], ["0.png", "1.png"], ["../a"], ["missing.jpg"]])
def test_bad_input(manifest, tmp_path, names):
    manifest.write_text(json.dumps({"x": names}), encoding="utf-8")
    with pytest.raises(ValueError):
        review(manifest, tmp_path, factory=lambda _: pytest.fail())


@pytest.mark.parametrize("language,label", [("tr", "Belirsiz"), ("en", "Uncertain")])
def test_private_gallery(manifest, language, label):
    result = {"private": summarize(scores(0)), "video": summarize(scores(1, 1, 0, 0))}
    html = gallery(manifest, result, language)
    assert label in html and "private" not in html and "0.png" not in html
    assert html.count("data:image/jpeg;base64,") == 5 and "default-src 'none'" in html
    assert 'data-kind="video"' in html and 'data-kind="photo"' in html
