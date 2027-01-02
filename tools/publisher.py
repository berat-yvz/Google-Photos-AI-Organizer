"""Optional native signing on a dedicated release host with preconfigured identities."""

import json
import os
import re
import subprocess
from pathlib import Path


def identity(system: str) -> str:
    variable, pattern = {
        "win32": ("ORGANIZER_WIN_THUMBPRINT", r"[0-9A-Fa-f]{40}"),
        "darwin": ("ORGANIZER_MAC_IDENTITY", r"Developer ID Application: .+ \([A-Z0-9]{10}\)"),
        "linux": ("ORGANIZER_GPG_FINGERPRINT", r"[A-F0-9]{40}"),
    }[system]
    value = os.environ.get(variable, "")
    if not re.fullmatch(pattern, value):
        raise ValueError(f"Missing or invalid {variable}")
    if system == "darwin" and not os.environ.get("ORGANIZER_NOTARY_PROFILE"):
        raise ValueError("Missing ORGANIZER_NOTARY_PROFILE")
    return value


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=1800).stdout


def sign_windows(exe: Path, thumbprint: str):
    run(
        "signtool",
        "sign",
        "/sha1",
        thumbprint,
        "/fd",
        "SHA256",
        "/tr",
        "http://timestamp.digicert.com",
        "/td",
        "SHA256",
        exe,
    )
    run("signtool", "verify", "/pa", "/all", "/tw", exe)


def sign_mac(app: Path, signer: str):
    # Also sign native helpers collected as data, including FFmpeg and Node.
    for item in sorted(app.rglob("*")):
        if item.is_symlink() or not item.is_file():
            continue
        with item.open("rb") as f:
            if f.read(4).hex() not in {"cffaedfe", "cefaedfe", "cafebabe", "cafebabf"}:
                continue
        run("codesign", "--force", "--timestamp", "--options", "runtime", "--sign", signer, item)
        run("codesign", "--verify", "--strict", item)
    submission = app.parent / "notary.zip"
    run("ditto", "-c", "-k", "--keepParent", app, submission)
    result = run(
        "xcrun",
        "notarytool",
        "submit",
        submission,
        "--keychain-profile",
        os.environ["ORGANIZER_NOTARY_PROFILE"],
        "--wait",
        "--output-format",
        "json",
    )
    if json.loads(result)["status"] != "Accepted":
        raise RuntimeError("Apple notarization failed")
    run("spctl", "--assess", "--type", "execute", app / "Organizer")


def sign_linux(archive: Path, fingerprint: str) -> Path:
    signature = Path(str(archive) + ".asc")
    run(
        "gpg",
        "--batch",
        "--local-user",
        fingerprint,
        "--armor",
        "--detach-sign",
        "--output",
        signature,
        archive,
    )
    status = run("gpg", "--batch", "--status-fd", "1", "--verify", signature, archive)
    if not any(
        line.startswith("[GNUPG:] VALIDSIG ") and fingerprint in line.split()[2:]
        for line in status.splitlines()
    ):
        raise RuntimeError("Unexpected signing key")
    return signature
