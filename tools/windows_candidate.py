"""Build a versioned Windows test candidate and smoke-test its extracted ZIP."""

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
import urllib.request
import zipfile
from pathlib import Path

from src.atomic_io import atomic_write_text
from tools.model_assets import stage_models

ROOT = Path(__file__).resolve().parents[1]


def version_info(build: int) -> tuple[str, str]:
    if not 0 <= build <= 65535:
        raise ValueError("Build number must fit in a Windows version component")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    release = project["project"]["version"]
    major, minor, patch = map(int, release.split("rc")[0].split("."))
    number = (major, minor, patch, build)
    display = f"{release}.{build}"
    return (
        display,
        f"""VSVersionInfo(
        ffi=FixedFileInfo(filevers={number}, prodvers={number}, mask=0x3f, flags=2,
                          OS=0x40004, fileType=1, subtype=0, date=(0,0)),
        kids=[StringFileInfo([StringTable('040904B0', [
            StringStruct('ProductName', 'Google Photos AI Organizer'),
            StringStruct('FileVersion', '{display}'),
            StringStruct('ProductVersion', '{display}'),
            StringStruct('OriginalFilename', 'Organizer.exe')])]),
            VarFileInfo([VarStruct('Translation', [1033,1200])])])""",
    )


def smoke(archive: Path) -> None:
    with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise RuntimeError("ZIP CRC failure")
        bundle.extractall(temp)
        exe = Path(temp) / "Organizer" / "Organizer.exe"
        env = {
            k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP", "WINDIR", "COMSPEC") if k in os.environ
        }
        env.update(
            LOCALAPPDATA=temp,
            APPDATA=temp,
            USERPROFILE=temp,
            PYTHONUTF8="1",
            PATH=str(Path(env["SystemRoot"]) / "System32"),
        )
        opts = dict(cwd=temp, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
        subprocess.run([exe, "--help"], **opts, check=True, capture_output=True, timeout=120)
        result = subprocess.run(
            [exe, "doctor", "--eval-offline", "--json"], **opts, check=True, capture_output=True, timeout=180
        )
        if not json.loads(result.stdout)["offline_eval"]:
            raise RuntimeError("Offline evaluation failed")
        smoke_index(exe, Path(temp), opts)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        proc = subprocess.Popen([exe, "ui", "--no-open", "--port", str(port)], **opts)
        try:
            url = f"http://127.0.0.1:{port}/"
            for _ in range(180):
                if proc.poll() is not None:
                    raise RuntimeError("UI exited early")
                try:
                    with urllib.request.urlopen(url, timeout=3) as response:
                        if b"review_alternatives" not in response.read():
                            raise RuntimeError("Missing dashboard assets")
                    break
                except OSError:
                    time.sleep(0.5)
            else:
                raise TimeoutError("UI startup")
            for endpoint in ("status", "account", "jobs"):
                with urllib.request.urlopen(url + "api/" + endpoint, timeout=10) as response:
                    if not json.load(response)["ok"]:
                        raise RuntimeError(endpoint)
        finally:
            proc.terminate()
            proc.wait(timeout=15)


def smoke_index(exe, root, opts):
    import imageio_ffmpeg
    import numpy as np
    from PIL import Image

    library = root / "synthetic"
    library.mkdir()
    Image.new("RGB", (320, 240), "navy").save(library / "sample.jpg")
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x240:rate=8",
            "-t",
            "3",
            "-c:v",
            "mpeg4",
            str(library / "sample.mp4"),
        ],
        check=True,
        capture_output=True,
        timeout=30,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    cmd = [exe, "scan", "--backend", "local", "--root", str(library), "--no-skip-videos"]
    snapshot = root / "data" / "fusion-inputs.npz"
    for count in (2, 2, 3):
        if count == 3:
            Image.new("RGB", (320, 240), "yellow").save(library / "next.jpg")
        before = snapshot.stat().st_mtime_ns if snapshot.exists() else None
        subprocess.run(cmd, **opts, check=True, capture_output=True, timeout=180)
        with np.load(snapshot, allow_pickle=False) as data:
            if len(data["keys"]) != count + 3 or len(json.loads(data["meta"].item())["queries"]) != count:
                raise RuntimeError("Unexpected vector index")
        if before and count == 2 and snapshot.stat().st_mtime_ns != before:
            raise RuntimeError("No-op scan rewrote index")
    print("Offline index smoke: photo + 4 frames, cache hit, 1 new photo")


def build_candidate():
    if sys.platform != "win32":
        raise RuntimeError("Windows is required")
    os.chdir(ROOT)
    build = int(
        os.environ.get("GITHUB_RUN_NUMBER")
        or subprocess.check_output(["git", "rev-list", "--count", "HEAD"], text=True).strip()
    )
    version, resource = version_info(build)
    output = ROOT / "dist" / ("candidate-" + version)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as work:
        tmp = Path(work)
        models = tmp / "fusion-models"
        stage_models(ROOT / ".cache/video-runtime", models, fetch=os.getenv("GITHUB_ACTIONS") == "true")
        version_file = tmp / "version.txt"
        atomic_write_text(version_file, resource, encoding="utf-8")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--onedir",
                "--log-level",
                "WARN",
                "--name",
                "Organizer",
                "--collect-all",
                "patchright",
                "--collect-all",
                "imageio_ffmpeg",
                "--collect-binaries",
                "onnxruntime",
                "--add-data",
                str(models) + ":fusion-models",
                "--add-data",
                str(ROOT / "src/templates") + ":src/templates",
                "--version-file",
                str(version_file),
                "--specpath",
                work,
                "--workpath",
                str(tmp / "build"),
                "--distpath",
                str(tmp / "dist"),
                str(ROOT / "desktop.py"),
            ],
            check=True,
        )
        app = tmp / "dist" / "Organizer"
        subprocess.run(
            ["pwsh", "-NoProfile", "-File", str(ROOT / "tools/sign-test.ps1"), str(app / "Organizer.exe")],
            check=True,
        )
        for file in app.rglob("*"):
            if file.name.lower() in {
                ".env",
                "cookies",
                "plan.json",
                "config.yaml",
                "plan_preview.html",
            } or file.suffix.lower() in {".db", ".pfx", ".sqlite", ".key", ".npz", ".npy"}:
                raise RuntimeError("Unexpected private file in candidate")
        archive = Path(
            shutil.make_archive(
                str(tmp / f"Organizer-{version}-Windows-x64-TEST"), "zip", app.parent, app.name
            )
        )
        smoke(archive)
        with archive.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        target = output / archive.name
        if target.exists():
            raise FileExistsError("Use a new build number")
        archive.rename(target)
        atomic_write_text(str(target) + ".sha256", digest + "  " + target.name + "\n", encoding="utf-8")
        print(target.name, target.stat().st_size, digest)


if __name__ == "__main__":
    build_candidate()
