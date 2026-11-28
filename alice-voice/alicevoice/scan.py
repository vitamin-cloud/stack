"""Step 0 (no Immich): build manifest.csv from videos you copied into
00_raw_videos/ yourself (e.g. over the SMB share). Subfolders are fine.

Re-running is safe: new files are added, removed files are dropped, and your
edits to the manifest's include/notes columns are kept.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .common import RAW, USER_FIELDS, audio_info, ffprobe, read_manifest, write_manifest

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".3gp", ".mkv", ".avi", ".mts", ".m2ts", ".webm", ".mpg", ".mpeg"}
DATE_TAGS = ("com.apple.quicktime.creationdate", "creation_time", "date")


def recorded_at(path: Path) -> str:
    """Recording time from the file's own metadata, else its modified time."""
    try:
        tags = {k.lower(): v for k, v in ffprobe(path).get("format", {}).get("tags", {}).items()}
        for t in DATE_TAGS:
            if tags.get(t):
                return tags[t].replace(" ", "T")[:19]
    except Exception:
        pass
    return datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%dT%H:%M:%S") + " (file date)"


def main(args) -> None:
    if not RAW.exists():
        RAW.mkdir(parents=True)
        raise SystemExit(f"Created {RAW}. Copy the videos into it, then run `av scan` again.")
    files = sorted(p for p in RAW.rglob("*")
                   if p.is_file() and p.suffix.lower() in VIDEO_EXT and not p.name.startswith("._"))
    if not files:
        raise SystemExit(f"No videos found in {RAW}. Copy them in (subfolders are fine).")

    old = {r["asset_id"]: r for r in read_manifest()}
    rows = []
    for i, p in enumerate(files, 1):
        rel = p.relative_to(RAW).as_posix()
        key = "local:" + rel
        row = {"asset_id": key, "file": rel, "original_name": p.name,
               "recorded_at": recorded_at(p), "include": "yes", "notes": ""}
        try:
            row.update(audio_info(p))
        except Exception as e:
            row.update(include="no", notes=f"unreadable: {e}")
        if not row.get("audio_codec") and row["include"] == "yes":
            row.update(include="no", notes="no audio track")
        for k in USER_FIELDS:
            if key in old and old[key].get(k, "") != "":
                row[k] = old[key][k]
        rows.append(row)
        print(f"[{i}/{len(files)}] {rel}  {row['recorded_at']}  {row.get('duration_s', '?')}s")

    write_manifest(rows)
    total = sum(float(r.get("duration_s") or 0) for r in rows) / 3600
    print(f"Manifest written: {len(rows)} videos, {total:.1f} h total. "
          "Set include=no for any you want to skip.")
