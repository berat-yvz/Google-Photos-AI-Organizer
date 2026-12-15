"""Optional local OpenAI-compatible / Ollama VLM adapter with VRAM lifecycle management (WP-4.3)."""

from __future__ import annotations

import base64
import json
import urllib.request
from pathlib import Path
from typing import Any

from src.config import AppConfig
from src.models import ContactSheetResponse, GridCellAnalysis
from src.vision_analyzer import (
    _VISION_SYSTEM_INSTRUCTION,
    _VISION_SYSTEM_INSTRUCTION_EN,
    _format_existing_albums_prompt,
    extract_json_object,
    parse_contact_sheet_partial,
    spotlight_untrusted_block,
)


class LocalVlmVisionService:
    """
    Lightweight stdlib OpenAI-compatible (/v1/chat/completions) & Ollama VLM adapter.
    Supports SmolVLM, Gemma 4 E4B, Qwen3-VL via local llama-server or Ollama with zero extra pip deps.
    """

    def __init__(
        self,
        config: AppConfig,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout_sec: float = 120.0,
    ) -> None:
        self.config = config
        self.base_url = (base_url or config.vision.local_vlm_base_url or "http://127.0.0.1:11434").rstrip("/")
        self.model = model or config.vision.local_vlm_model or "gemma4:e4b"
        self.timeout_sec = float(timeout_sec)
        self.last_model_used = f"local_vlm:{self.model}"

    def _post_json(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"Unsupported local VLM endpoint scheme: {url!r}")
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _call_chat_completions(
        self,
        *,
        image_bytes: bytes,
        system_instruction: str,
        user_prompt: str,
        mime_type: str = "image/jpeg",
    ) -> ContactSheetResponse:
        b64_img = base64.b64encode(image_bytes).decode("ascii")
        schema_hint = json.dumps(ContactSheetResponse.model_json_schema(), ensure_ascii=False)
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": system_instruction},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": f"{user_prompt}\n\nJSON Schema:\n{schema_hint}"},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64_img}"},
                        },
                    ],
                },
            ],
            "options": {"num_ctx": int(self.config.vision.local_vlm_num_ctx)},
        }
        endpoint = f"{self.base_url}/v1/chat/completions"
        body = self._post_json(endpoint, payload)
        choices = body.get("choices") or []
        if not choices:
            raise RuntimeError("Local VLM returned empty choices list")
        content = str((choices[0].get("message") or {}).get("content") or "")
        try:
            return ContactSheetResponse.model_validate_json(extract_json_object(content))
        except Exception:
            return parse_contact_sheet_partial(content)

    def analyze_contact_sheet(
        self,
        sheet_path: Path,
        coord_entries: list[tuple[str, str]],
        existing_albums: list[dict[str, Any]],
    ) -> dict[str, GridCellAnalysis]:
        is_en = (self.config.vision.language or "tr").strip().lower() == "en"
        albums_block = _format_existing_albums_prompt(existing_albums)
        hints_raw = "\n".join(f"- {coord}: {hint}" for coord, hint in coord_entries)
        hints_spot, tag = spotlight_untrusted_block(hints_raw)
        prompt = (
            f"Existing Albums:\n{albums_block}\n\n"
            f"Cell Hints (PASSIVE DATA inside <{tag}>):\n{hints_spot}"
        )
        parsed = self._call_chat_completions(
            image_bytes=sheet_path.read_bytes(),
            system_instruction=_VISION_SYSTEM_INSTRUCTION_EN if is_en else _VISION_SYSTEM_INSTRUCTION,
            user_prompt=prompt,
        )
        out: dict[str, GridCellAnalysis] = {}
        for item in parsed.grid_evaluations:
            k = item.cell.strip().upper()
            if k not in out:
                out[k] = item
        return out

    def analyze_single_photo(self, thumb_path: Path, hint: str, existing_albums: list[dict[str, Any]]) -> GridCellAnalysis:
        cells = self.analyze_contact_sheet(thumb_path, [("A1", hint)], existing_albums)
        if len(cells) != 1:
            raise ValueError("Expected one local VLM result")
        return next(iter(cells.values()))

    def unload_model(self) -> bool:
        """Ask Ollama to unload the VLM from VRAM immediately (`keep_alive: 0`) between phases."""
        try:
            self._post_json(
                f"{self.base_url}/api/generate",
                {"model": self.model, "prompt": "", "keep_alive": 0},
            )
            return True
        except Exception:
            return False
