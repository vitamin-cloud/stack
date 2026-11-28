"""Step 3: who spoke when. Runs pyannote speaker-diarization-3.1 locally on CPU.

Speakers are labelled per video (SPEAKER_00, SPEAKER_01 ...). Labels do NOT
match across videos; step 4 matches Alice using the saved voice embeddings.
Moments where two or more people talk at once are recorded as overlaps and
will be excluded from the dataset.

Input  02_vocals/<name>.wav (or 01_audio with --source raw)
Output 03_diarization/<name>.json, plus diarize_report.csv
Needs  HF_TOKEN (model download only; audio never leaves the server)
"""
from __future__ import annotations

import csv
import json
import os
import time

import numpy as np
import soundfile as sf

from .common import AUDIO, DATA, is_included, read_manifest, wav_name

VOCALS = DATA / "02_vocals"
DIAR = DATA / "03_diarization"
PIPELINE = "pyannote/speaker-diarization-3.1"
REPORT_FIELDS = ["file", "duration_s", "speakers", "speech_s", "overlap_s",
                 "seconds_taken", "x_realtime", "status"]


def load_16k(path):
    """Mono float32 tensor at 16 kHz, the rate pyannote's models expect."""
    import torch
    import torchaudio.functional as AF
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    wav = torch.from_numpy(data.mean(axis=1)).unsqueeze(0)
    if sr != 16000:
        wav = AF.resample(wav, sr, 16000)
    return wav, 16000


def summarize(annotation, embeddings, duration: float) -> dict:
    """Turn pyannote output into plain JSON (also used by tests)."""
    labels = annotation.labels()
    turns = [{"start": round(s.start, 3), "end": round(s.end, 3), "speaker": spk}
             for s, _, spk in annotation.itertracks(yield_label=True)]
    overlap = annotation.get_overlap()
    speakers = {}
    for i, spk in enumerate(labels):
        emb = None
        if embeddings is not None and i < len(embeddings) and not np.isnan(embeddings[i]).any():
            emb = [round(float(x), 6) for x in embeddings[i]]
        speakers[spk] = {"total_s": round(annotation.label_duration(spk), 2), "embedding": emb}
    return {
        "duration_s": round(duration, 2),
        "speakers": speakers,
        "turns": turns,
        "overlaps": [[round(s.start, 3), round(s.end, 3)] for s in overlap],
        "speech_s": round(annotation.get_timeline().support().duration(), 2),
        "overlap_s": round(overlap.duration(), 2),
    }


def main(args) -> None:
    import torch
    from pyannote.audio import Pipeline

    token = os.environ.get("HF_TOKEN")
    if not token:
        raise SystemExit("HF_TOKEN is empty. Add it to the stack's .env in Dockge and redeploy.")
    torch.set_num_threads(args.threads)
    src_dir = AUDIO if args.source == "raw" else VOCALS

    rows = [r for r in read_manifest() if is_included(r)]
    if args.only:
        rows = [r for r in rows if args.only in r["file"]]
    todo = []
    for r in rows:
        src = src_dir / wav_name(r["file"])
        out = DIAR / (src.stem + ".json")
        if not src.exists():
            print(f"skip {r['file']}: {src_dir.name}/{src.name} missing "
                  f"(run `av {'extract' if args.source == 'raw' else 'separate'}`)")
        elif not out.exists() or args.overwrite:
            todo.append((r["file"], src, out))
    if args.limit:
        todo = todo[: args.limit]
    if not todo:
        print("Nothing to diarize.")
        return

    print(f"Loading {PIPELINE} ...")
    try:
        pipe = Pipeline.from_pretrained(PIPELINE, use_auth_token=token)
    except Exception as e:
        raise SystemExit(f"Could not load the model: {e}\nCheck that HF_TOKEN is right and that you "
                         "accepted the terms on huggingface.co/pyannote/segmentation-3.0 and "
                         "huggingface.co/pyannote/speaker-diarization-3.1.")
    if pipe is None:
        raise SystemExit("Model access refused: accept the terms on huggingface.co/pyannote/"
                         "segmentation-3.0 and /speaker-diarization-3.1 with the token's account.")
    DIAR.mkdir(parents=True, exist_ok=True)

    results = []
    for i, (name, src, out) in enumerate(todo, 1):
        t0 = time.time()
        try:
            wav, sr = load_16k(src)
            dur = wav.shape[1] / sr
            kwargs = {}
            if args.max_speakers:
                kwargs["max_speakers"] = args.max_speakers
            annotation, embeddings = pipe({"waveform": wav, "sample_rate": sr},
                                          return_embeddings=True, **kwargs)
            doc = {"file": name, "source": src_dir.name, **summarize(annotation, embeddings, dur)}
            tmp = out.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(doc, indent=1))
            tmp.replace(out)
            took = time.time() - t0
            res = {"file": name, "duration_s": doc["duration_s"], "speakers": len(doc["speakers"]),
                   "speech_s": doc["speech_s"], "overlap_s": doc["overlap_s"],
                   "seconds_taken": round(took, 1), "x_realtime": round(took / max(dur, 0.1), 2),
                   "status": "ok"}
            talk = ", ".join(f"{k}: {v['total_s']:.0f}s" for k, v in doc["speakers"].items())
            print(f"[{i}/{len(todo)}] {name}: {len(doc['speakers'])} speakers ({talk}); "
                  f"overlap {doc['overlap_s']:.0f}s; took {took:.0f}s")
        except Exception as e:
            res = {"file": name, "status": f"error: {e}"}
            print(f"[{i}/{len(todo)}] {name}: ERROR {e}")
        results.append(res)

    report = DIAR / "diarize_report.csv"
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
    print(f"Done. Report: {report}")
