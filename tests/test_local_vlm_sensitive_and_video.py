"""Offline tests for WP-4.3: LocalVlmVisionService, Ollama keep_alive=0, sensitive_shield & 2x2 video keyframes."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

from PIL import Image, PngImagePlugin

from src.config import AppConfig
from src.embeddings import embed_texts_ollama
from src.local_vlm import LocalVlmVisionService
from src.sensitive_shield import (
    compute_icao_mrz_check_digit,
    detect_synthetic_ai_provenance,
    has_valid_icao_mrz,
    inspect_pre_cloud_sensitivity,
)
from src.video_keyframes import compose_2x2_keyframe_grid


def test_local_vlm_adapter_and_ollama_keep_alive_unload(tmp_path: Path, monkeypatch) -> None:
    # 1. Mock LocalVlmVisionService HTTP calls
    cfg = AppConfig()
    svc = LocalVlmVisionService(cfg, base_url="http://127.0.0.1:11434", model="gemma4:e4b")
    posted: list[tuple[str, dict[str, Any]]] = []

    def fake_post(url: str, payload: dict[str, Any]) -> dict[str, Any]:
        posted.append((url, payload))
        if url.endswith("/api/generate"):
            return {"done": True}
        resp_obj = {
            "grid_evaluations": [
                {
                    "cell": "A1",
                    "visual_summary": "Dağ zirvesinde yürüyüş",
                    "primary_domain": "nature",
                    "social_context": "none",
                    "activity_label": "dağ yürüyüşü",
                    "theme": "Doğa Yürüyüşü",
                    "tags": ["dağ", "yürüyüş"],
                    "suggested_album": "Dağ Yürüyüşleri",
                    "matched_existing_album": "",
                    "is_noise": False,
                    "noise_type": "none",
                    "confidence": 0.91,
                }
            ]
        }
        return {"choices": [{"message": {"content": json.dumps(resp_obj, ensure_ascii=False)}}]}

    monkeypatch.setattr(svc, "_post_json", fake_post)
    img_path = tmp_path / "sheet.jpg"
    Image.new("RGB", (64, 64), (90, 140, 200)).save(img_path, format="JPEG")

    res = svc.analyze_contact_sheet(img_path, [("A1", "ipucu")], [])
    assert "A1" in res
    assert res["A1"].theme == "Doğa Yürüyüşü"
    assert posted[0][0].endswith("/v1/chat/completions")
    assert svc.unload_model() is True
    assert posted[-1][1]["keep_alive"] == 0

    # 2. embed_texts_ollama sends keep_alive: 0 ONLY on the final batch!
    embed_payloads: list[dict[str, Any]] = []

    class FakeResp:
        def __init__(self, n: int) -> None:
            self._n = n

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self) -> bytes:
            return json.dumps({"embeddings": [[1.0, 0.0, 0.0, 0.0] for _ in range(self._n)]}).encode("utf-8")

    def fake_urlopen(req, timeout=60.0):
        body = json.loads(req.data.decode("utf-8"))
        embed_payloads.append(body)
        return FakeResp(len(body["input"]))

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    vecs = embed_texts_ollama(["a", "b", "c"], batch_size=2, unload_after=True)
    assert len(vecs) == 3
    assert len(embed_payloads) == 2
    assert "keep_alive" not in embed_payloads[0]
    assert embed_payloads[1]["keep_alive"] == 0


def test_sensitive_shield_mrz_tckn_luhn_and_synthetic_ai_provenance(tmp_path: Path) -> None:
    # Construct a mathematically valid 44-char ICAO TD3 MRZ line 2
    doc = "L898902C3"
    c1 = compute_icao_mrz_check_digit(doc)
    dob = "740812"
    c2 = compute_icao_mrz_check_digit(dob)
    exp = "300415"
    c3 = compute_icao_mrz_check_digit(exp)
    mrz_line = f"{doc}{c1}TUR{dob}{c2}M{exp}{c3}<<<<<<<<<<<<<<06"
    assert len(mrz_line) == 44
    assert has_valid_icao_mrz(mrz_line) is True

    v_mrz = inspect_pre_cloud_sensitivity(ocr_text=mrz_line)
    assert v_mrz.is_sensitive is True
    assert "icao_mrz_document" in v_mrz.reasons
    assert v_mrz.quarantine_status == "sensitive_excluded"

    v_med = inspect_pre_cloud_sensitivity(file_name="hastane_epikriz_raporu.jpg")
    assert v_med.is_sensitive is True
    assert any("epikriz" in r for r in v_med.reasons)

    v_clean = inspect_pre_cloud_sensitivity(file_name="IMG_20250514_120000.jpg", description="Sahilde gün batımı")
    assert v_clean.is_sensitive is False
    assert v_clean.reasons == []

    # Synthetic AI PNG metadata (IPTC trainedAlgorithmicMedia / ComfyUI)
    ai_png = tmp_path / "ai_art.png"
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Software", "ComfyUI workflow")
    meta.add_text("DigitalSourceType", "trainedAlgorithmicMedia")
    Image.new("RGB", (64, 64), (10, 20, 30)).save(ai_png, format="PNG", pnginfo=meta)

    is_ai, markers = detect_synthetic_ai_provenance(ai_png)
    assert is_ai is True
    assert any("comfyui" in m for m in markers)
    assert any("trainedalgorithmicmedia" in m for m in markers)

    real_jpg = tmp_path / "real.jpg"
    Image.new("RGB", (64, 64), (100, 120, 140)).save(real_jpg, format="JPEG")
    is_ai_real, _ = detect_synthetic_ai_provenance(real_jpg)
    assert is_ai_real is False


def test_compose_2x2_keyframe_grid_dimensions_and_patch_alignment() -> None:
    frames = [
        Image.new("RGB", (160, 90), (255, 0, 0)),
        Image.new("RGB", (160, 90), (0, 255, 0)),
        Image.new("RGB", (160, 90), (0, 0, 255)),
        Image.new("RGB", (160, 90), (255, 255, 0)),
    ]
    grid = compose_2x2_keyframe_grid(frames, cell_size=256, gutter=16, header_height=32)
    # 2*256 + 3*16 = 560, 2*(256+32) + 3*16 = 624 (both multiples of 16px patch size!)
    assert grid.size == (560, 624)
    assert grid.size[0] % 16 == 0
    assert grid.size[1] % 16 == 0
    buf = io.BytesIO()
    grid.save(buf, format="JPEG")
    assert len(buf.getvalue()) > 500
