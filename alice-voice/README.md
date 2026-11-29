# Alice voice (private, family-only)

Tools to build a clean voice dataset of Alice from pre-surgery home videos,
then (later phases) read storybooks aloud in her voice with IndexTTS2.

**Rules:** raw videos, extracted audio and the clip dataset stay on the NAS under
`ALICE_DATA`. This repo holds code only; `.gitignore` blocks audio, video,
CSV/JSON outputs and `.env`.
Exception (owner's decision, 2026-11-29): selected *generated* samples, and the
reference clips used to make them, may be published in a private claude.ai
artifact for family listening and comparison.

## Status
- Phase 1, step 0: `av scan` builds `manifest.csv` from videos you copy into `00_raw_videos/` (simplest).
  `av fetch` is the alternative that pulls them from an Immich album via the API. Done.
- Phase 1, step 1 `av extract`: full-quality mono WAV per video. Done.
- Phase 1, step 2 `av separate`: removes music/noise, keeps voices (MDX-Net; `--best` = BS-RoFormer). Done.
- Phase 1, step 3 `av diarize`: who spoke when + overlaps + per-speaker voice embeddings (pyannote 3.1). Done.
- Steps 4-7 (Alice matching, transcription and clipping, quality scores, review page): next.

## One-time setup (TrueNAS + Dockge)
1. **Data folder:** create `/mnt/<pool>/alice-voice` (a dataset later; we'll move it).
2. **Code:** copy this `alice-voice/` folder into Dockge's stacks folder so it
   becomes `<stacks>/alice-voice/` (with `compose.yaml` at its top level).
   Find the stacks folder in TrueNAS → Apps → Dockge → Edit → Storage.
3. **Immich:** put the chosen videos in an album named `Alice voice`. Then go to
   Account Settings → API Keys and create a key with the `album.read`,
   `asset.read` and `asset.download` permissions.
4. **Dockge:** the `alice-voice` stack appears (use "Scan Stacks Folder" in the ⋮ menu
   if it doesn't). Edit it, fill the `.env` box from `env.example`, and Deploy.
   The first build takes a few minutes.
5. In Dockge, open the container's terminal (`>_` button → `bash`).

## Running
Copy the videos into `00_raw_videos/` on the `alice-voice` SMB share (subfolders are fine).
In Immich, select the videos and click Download; the browser download is the original file.
```
av scan             # list the videos in 00_raw_videos/, write manifest.csv
#   or: av fetch    # pull them from the Immich album instead (needs IMMICH_* in .env)
av summary          # text-only overview (safe to paste into chat)
av extract --limit 1   # timing test on one video
av extract          # all included videos -> 01_audio/*.wav
av separate --limit 1   # timing test; then `av separate` for all
av diarize --limit 1    # needs HF_TOKEN in .env; then `av diarize`
av summary
```
Everything can be re-run safely. Finished files are skipped, and the
`include` / `notes` columns you edit in `manifest.csv` are kept.

## Updating the code
`av update` downloads the latest version of this folder from GitHub into the
stack folder (needs `GITHUB_TOKEN` in `.env`: a fine-grained token with
read-only *Contents* access to this repo only). Code changes are live at once;
if libraries changed it says so, and you click **Deploy** in Dockge.

## Data layout (on the NAS, never in git)
```
alice-voice/
  manifest.csv          one row per video; set include=no to skip a video
  00_raw_videos/        read-only copies of the originals
  01_audio/             mono 24-bit WAV, native sample rate + extract_report.csv
  .cache/huggingface/   model downloads (later steps)
```
