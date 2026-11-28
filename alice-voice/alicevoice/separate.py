"""Step 2: remove music, TV and background noise, keeping the voices.

Uses audio-separator (UVR models) on CPU. Note: this keeps ALL voices,
including TV dialogue and grandkids; steps 3-4 pick out Alice.

Input  01_audio/<name>.wav   Output 02_vocals/<name>.wav (mono, 24-bit)
Report 02_vocals/separate_report.csv (includes speed, for planning overnight runs)
"""
from __future__ import annotations

import csv
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from .common import AUDIO, DATA, is_included, read_manifest, wav_name

VOCALS = DATA / "02_vocals"
MODELS = DATA / ".cache" / "audio-separator"
# Default: MDX-Net vocals model, about real time on a 4-core CPU.
# --best: BS-RoFormer, cleaner but ~10-25x slower than real time on CPU.
FAST = "UVR-MDX-NET-Voc_FT.onnx"
BEST = "model_bs_roformer_ep_317_sdr_12.9755.ckpt"
REPORT_FIELDS = ["file", "model", "duration_s", "seconds_taken", "x_realtime", "status"]


def to_mono(src: Path, dst: Path) -> float:
    data, sr = sf.read(str(src), dtype="float32", always_2d=True)
    mono = data.mean(axis=1)
    part = dst.with_name(dst.stem + ".part.wav")
    sf.write(str(part), mono, sr, subtype="PCM_24")
    part.replace(dst)
    return len(mono) / sr


def main(args) -> None:
    import torch
    from audio_separator.separator import Separator

    torch.set_num_threads(args.threads)
    model = args.model or (BEST if args.best else FAST)
    rows = [r for r in read_manifest() if is_included(r)]
    if args.only:
        rows = [r for r in rows if args.only in r["file"]]
    todo = []
    for r in rows:
        src = AUDIO / wav_name(r["file"])
        if not src.exists():
            print(f"skip {r['file']}: not extracted yet (run `av extract`)")
            continue
        if (VOCALS / src.name).exists() and not args.overwrite:
            continue
        todo.append((r["file"], src))
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        print("Nothing to separate (all done, or nothing extracted).")
        return

    VOCALS.mkdir(parents=True, exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    print(f"Loading {model} (first time downloads it to {MODELS}) ...")
    results = []
    # Scratch space inside the container: the NAS dataset (SMB preset) forbids
    # chmod, which audio-separator's writer attempts. Final files go to the NAS.
    with tempfile.TemporaryDirectory(prefix="alice-sep-") as td:
        sep = Separator(output_dir=td, model_file_dir=str(MODELS), output_format="WAV",
                        output_single_stem="Vocals", log_level=30)
        sep.load_model(model_filename=model)
        for i, (name, src) in enumerate(todo, 1):
            t0 = time.time()
            try:
                outs = sep.separate(str(src))
                out = Path(outs[0])
                out = out if out.is_absolute() else Path(td) / out
                dur = to_mono(out, VOCALS / src.name)
                out.unlink(missing_ok=True)
                took = time.time() - t0
                res = {"file": name, "model": model, "duration_s": round(dur, 1),
                       "seconds_taken": round(took, 1), "x_realtime": round(took / max(dur, 0.1), 2),
                       "status": "ok"}
                print(f"[{i}/{len(todo)}] {name}: {dur:.0f}s of audio in {took:.0f}s "
                      f"({res['x_realtime']}x real time)")
            except Exception as e:  # keep going with the other files
                res = {"file": name, "model": model, "status": f"error: {e}"}
                print(f"[{i}/{len(todo)}] {name}: ERROR {e}")
            results.append(res)
            for leftover in Path(td).iterdir():
                if leftover.is_file():
                    leftover.unlink()

    report = VOCALS / "separate_report.csv"
    prev = {}
    if report.exists():
        with report.open(newline="") as f:
            prev = {r["file"]: r for r in csv.DictReader(f)}
    prev.update({r["file"]: r for r in results})
    with report.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=REPORT_FIELDS, extrasaction="ignore")
        w.writeheader()
        for k in sorted(prev):
            w.writerow(prev[k])
    ok = [r for r in results if r["status"] == "ok"]
    if ok:
        rt = sum(r["seconds_taken"] for r in ok) / max(sum(r["duration_s"] for r in ok), 0.1)
        print(f"Done: {len(ok)}/{len(results)} files, average {rt:.2f}x real time "
              f"(1 h of video ≈ {rt:.1f} h of processing).")
