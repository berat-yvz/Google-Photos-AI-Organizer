"""IG-VLM 2x2 video keyframe grid composer and optional ffmpeg extractor (WP-4.3)."""

from __future__ import annotations

import io
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps


def compose_2x2_keyframe_grid(
    frames: list[Image.Image],
    *,
    cell_size: int = 384,
    gutter: int = 16,
    header_height: int = 32,
) -> Image.Image:
    """
    Compose up to 4 temporal keyframes into a patch-aligned 2x2 IG-VLM contact sheet (T1..T4).
    Reduces video VLM token cost by ~30x compared to native video upload.
    """
    if not frames:
        raise ValueError("At least one frame is required to compose a 2x2 keyframe grid.")

    eff_cell = max(64, int(cell_size))
    eff_gutter = max(0, int(gutter))
    eff_hdr = max(16, int(header_height))
    cols, rows = 2, 2
    tile_h = eff_cell + eff_hdr
    canvas_w = cols * eff_cell + (cols + 1) * eff_gutter
    canvas_h = rows * tile_h + (rows + 1) * eff_gutter

    canvas = Image.new("RGB", (canvas_w, canvas_h), color=(24, 24, 28))
    draw = ImageDraw.Draw(canvas)

    for idx in range(4):
        r = idx // cols
        c = idx % cols
        x0 = eff_gutter + c * (eff_cell + eff_gutter)
        y0 = eff_gutter + r * (tile_h + eff_gutter)
        label = f"T{idx + 1}" if idx < len(frames) else "EMPTY"
        draw.rectangle([x0, y0, x0 + eff_cell, y0 + eff_hdr], fill=(38, 42, 52))
        draw.text((x0 + 8, y0 + 8), label, fill=(240, 244, 248))

        if idx < len(frames):
            fitted = ImageOps.fit(frames[idx].convert("RGB"), (eff_cell, eff_cell))
            canvas.paste(fitted, (x0, y0 + eff_hdr))
        else:
            draw.rectangle([x0, y0 + eff_hdr, x0 + eff_cell, y0 + tile_h], fill=(30, 32, 38))

    return canvas


def extract_video_keyframes_ffmpeg(
    video_path: Path,
    *,
    num_frames: int = 4,
    ffmpeg_bin: str | None = None,
) -> list[Image.Image]:
    """
    Extract evenly-spaced keyframes from a local video using system `ffmpeg` (optional external binary).
    """
    exe = ffmpeg_bin or shutil.which("ffmpeg")
    if not exe:
        try:
            from imageio_ffmpeg import get_ffmpeg_exe

            exe = get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            pass
    if not exe:
        raise FileNotFoundError("ffmpeg executable not found on PATH.")
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    n = max(1, min(int(num_frames), 9))
    probe = subprocess.run(
        [exe, "-nostdin", "-hide_banner", "-protocol_whitelist", "file", "-i", str(video_path)],
        stderr=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        timeout=20,
    )
    duration = re.search(rb"Duration: (\d+):(\d+):([\d.]+)", probe.stderr)
    if duration:
        hours, minutes, seconds = map(float, duration.groups())
        length = hours * 3600 + minutes * 60 + seconds
        if length > 0:
            frames = []
            for i in range(n):
                result = subprocess.run(
                    [
                        exe,
                        "-nostdin",
                        "-loglevel",
                        "error",
                        "-ss",
                        str((i + 0.5) * length / n),
                        "-protocol_whitelist",
                        "file,pipe",
                        "-i",
                        str(video_path),
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale=384:-1",
                        "-f",
                        "image2pipe",
                        "-vcodec",
                        "mjpeg",
                        "pipe:1",
                    ],
                    check=True,
                    capture_output=True,
                    timeout=60,
                )
                if result.stdout:
                    with Image.open(io.BytesIO(result.stdout)) as image:
                        frames.append(image.convert("RGB"))
            return frames
    with tempfile.TemporaryDirectory(prefix="gpao_kf_") as tmp_dir:
        out_pattern = str(Path(tmp_dir) / "frame_%02d.jpg")
        cmd = [
            exe,
            "-nostdin",
            "-protocol_whitelist",
            "file",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_path),
            "-vf",
            "select='eq(pict_type,I)',scale=384:-1",
            "-vsync",
            "vfr",
            "-frames:v",
            str(n),
            out_pattern,
        ]
        subprocess.run(cmd, check=True, timeout=60, stderr=subprocess.PIPE)
        images: list[Image.Image] = []
        for fp in sorted(Path(tmp_dir).glob("frame_*.jpg")):
            with Image.open(fp) as im:
                images.append(im.convert("RGB").copy())
        return images
