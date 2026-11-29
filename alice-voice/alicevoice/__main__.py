"""CLI: `av <step>` (inside the container) or `python -m alicevoice <step>`."""
import argparse
import os


def main() -> None:
    p = argparse.ArgumentParser(prog="av", description="Alice voice dataset tools")
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("fetch", help="step 0: copy album videos from Immich + build manifest")
    f.add_argument("--album", help="album name or id (default: $IMMICH_ALBUM)")
    f.add_argument("--no-verify", action="store_true",
                   help="skip re-hashing files that are already downloaded")

    sub.add_parser("scan", help="step 0 (no Immich): manifest from videos copied into 00_raw_videos/")

    e = sub.add_parser("extract", help="step 1: video -> full-quality mono WAV")
    e.add_argument("--jobs", type=int, default=max(1, min(4, (os.cpu_count() or 2) // 2)))
    e.add_argument("--limit", type=int, help="only the first N videos (for a timing test)")
    e.add_argument("--only", help="only videos whose filename contains this text")
    e.add_argument("--overwrite", action="store_true")

    t = max(1, (os.cpu_count() or 2) - 2)
    sp = sub.add_parser("separate", help="step 2: remove music/noise, keep voices")
    sp.add_argument("--best", action="store_true", help="higher quality, ~10-25x slower (BS-RoFormer)")
    sp.add_argument("--model", help="any audio-separator model filename")
    sp.add_argument("--threads", type=int, default=t)
    sp.add_argument("--limit", type=int)
    sp.add_argument("--only")
    sp.add_argument("--overwrite", action="store_true")

    d = sub.add_parser("diarize", help="step 3: who spoke when (pyannote)")
    d.add_argument("--source", choices=["vocals", "raw"], default="vocals")
    d.add_argument("--max-speakers", type=int)
    d.add_argument("--threads", type=int, default=t)
    d.add_argument("--limit", type=int)
    d.add_argument("--only")
    d.add_argument("--overwrite", action="store_true")

    u = sub.add_parser("update", help="download the latest code from GitHub")
    u.add_argument("--force", action="store_true")

    sub.add_parser("check", help="test the Hugging Face token and model access")

    sub.add_parser("summary", help="text-only progress summary, safe to share")

    args = p.parse_args()
    if args.cmd == "fetch":
        from . import fetch as mod
    elif args.cmd == "scan":
        from . import scan as mod
    elif args.cmd == "check":
        from . import check as mod
    elif args.cmd == "update":
        from . import update as mod
    elif args.cmd == "separate":
        from . import separate as mod
    elif args.cmd == "diarize":
        from . import diarize as mod
    elif args.cmd == "extract":
        from . import extract as mod
    else:
        from . import summary as mod
    mod.main(args)


if __name__ == "__main__":
    main()
