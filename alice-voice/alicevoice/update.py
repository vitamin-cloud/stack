"""`av update`: pull the latest alice-voice code from GitHub into the stack
folder, so there's no manual download/copy. Runs on the server.

Needs GITHUB_TOKEN in the stack's .env: a fine-grained, read-only token for
this one repo (Contents: Read). Code changes take effect immediately; if the
Dockerfile or requirements changed, it tells you to click Deploy in Dockge.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

import requests

STACK = Path(os.environ.get("ALICE_STACK", "/stack"))
REPO = os.environ.get("ALICE_REPO", "vitamin-cloud/stack")
BRANCH = os.environ.get("ALICE_BRANCH", "claude/alice-voice-clone-storybooks-evk0ch")
API = os.environ.get("GITHUB_API", "https://api.github.com")
SUBDIR = "alice-voice/"
SYNC_DIRS = ("alicevoice", "docker", "tests")   # mirrored exactly (stale files removed)
KEEP = {".env"}                                  # never touched
BUILD_FILES = ("requirements.txt", "docker/Dockerfile")
BAKED = Path(os.environ.get("ALICE_BAKED", "/app/baked"))                       # copies of BUILD_FILES inside the image


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def main(args) -> None:
    token = os.environ.get("GITHUB_TOKEN", "")
    if not STACK.exists():
        raise SystemExit(f"{STACK} is not mounted; redeploy the stack with the latest compose.yaml.")
    s = requests.Session()
    s.headers.update({"Accept": "application/vnd.github+json", "User-Agent": "alice-voice-updater"})
    if token:
        s.headers["Authorization"] = f"Bearer {token}"

    r = s.get(f"{API}/repos/{REPO}/commits/{BRANCH}", timeout=30)
    if r.status_code in (401, 403, 404):
        raise SystemExit("GitHub refused access. Set GITHUB_TOKEN in the stack's .env to a fine-grained "
                         f"token with read-only Contents access to {REPO}, then Deploy.")
    r.raise_for_status()
    sha = r.json()["sha"]
    current = (STACK / "VERSION").read_text().strip() if (STACK / "VERSION").exists() else ""
    if sha == current and not args.force:
        print(f"Already up to date ({sha[:7]}).")
        return

    z = s.get(f"{API}/repos/{REPO}/zipball/{sha}", timeout=300)
    z.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf, tempfile.TemporaryDirectory() as td:
        new = Path(td)
        n = 0
        for m in zf.infolist():
            parts = m.filename.split("/", 1)       # strip "<owner>-<repo>-<sha>/"
            if len(parts) < 2 or not parts[1].startswith(SUBDIR) or m.is_dir():
                continue
            rel = parts[1][len(SUBDIR):]
            if not rel or rel in KEEP or ".." in Path(rel).parts:
                continue
            dest = new / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(m))
            n += 1
        if not (new / "alicevoice" / "__main__.py").exists():
            raise SystemExit("Download didn't contain the alice-voice code; nothing changed.")

        for d in SYNC_DIRS:
            if (STACK / d).exists():
                shutil.rmtree(STACK / d)
        for f in new.rglob("*"):
            if f.is_file():
                dest = STACK / f.relative_to(new)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
    (STACK / "VERSION").write_text(sha + "\n")

    print(f"Updated {current[:7] or '(unknown)'} -> {sha[:7]} ({n} files).")
    changed = [b for b in BUILD_FILES if digest(STACK / b) != digest(BAKED / Path(b).name)]
    if changed:
        print("Libraries changed (" + ", ".join(changed) + "): click Deploy in Dockge to rebuild, "
              "then open a new terminal.")
    else:
        print("Code updated; it's live now (no rebuild needed).")
