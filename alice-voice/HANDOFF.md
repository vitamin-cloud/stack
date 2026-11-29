# Handoff: Alice voice project (for a Claude session on the user's Mac)

You are taking over from a cloud Claude session. Read all of this before acting.

## The project
- Private, family-only voice clone of the user's mother-in-law, **Alice**. Part of her
  tongue was removed during cancer treatment, so her speech is now hard to understand.
  She used to teach young kids to read and wants to read to her grandkids again.
- Goal 1: read children's books aloud in her voice (long-form, warm, read-aloud style).
  Goal 2 (later): speak short messages she types, with low latency.
- Source: old phone videos of her talking, **all pre-surgery** (the user hand-picks them).
  No script, and no new recordings are possible.
- Planned model: **IndexTTS2** (github.com/index-tts/index-tts), zero-shot cloning plus its
  emotion controls. Fallback if it isn't close enough: fine-tune **F5-TTS** or **GPT-SoVITS**
  on the approved clips. Tell the user honestly if zero-shot isn't good enough.
- It's a surprise for Alice. Advice already given: let Alice hear it and decide whether
  it's used before it reads to the grandkids.

## Rules from the user
- Raw videos, extracted audio and the clip dataset stay on the NAS. No third-party voice
  services. A rented cloud GPU is OK only if the user controls it and the data is deleted
  afterwards.
- **Exception (user decision, 2026-11-29):** selected *generated* samples, and the reference
  clips used to make them, may go into a **private claude.ai artifact** for family
  listening and comparison. An artifact can't run the model live; it only plays audio
  that's already been generated.
- Scripts live in a clean repo; media never goes in git.
- Work one phase at a time. Show results and **wait for the user's OK** before the next phase.
- The user is not a developer. Give short step-by-step instructions, expect screenshots back,
  and never ask them to paste secrets (passwords, tokens) into chat.

## Hardware
- **NAS "toky"**: TrueNAS SCALE at **192.168.1.2**. Intel i3-14100 (4 cores / 8 threads),
  32 GB RAM, no GPU. Pool **`tank`**. Runs Docker apps through **Dockge**
  (stacks folder `/mnt/tank/stacks`). Other apps: Immich, Jellyfin, *arr apps, Nextcloud.
  - Users: `truenas_admin` (sudo, password-protected; its password was accidentally shown in
    a screenshot, so remind the user to change it if they haven't), `toky` (SMB user),
    `claude` (SSH key login, no password, **probably no sudo and no docker access**;
    check before relying on it).
- **This Mac**: MacBook Pro, Apple **M5, 16 GB RAM**, about 817 GB free. Use it for IndexTTS2
  with MPS. Memory is tight, so ask the user to quit big apps while generating.

## Code: repo and branch
- Repo `vitamin-cloud/stack`, branch **`claude/alice-voice-clone-storybooks-evk0ch`**, folder
  **`alice-voice/`**. That's a temporary home inside an unrelated Flutter app repo; the
  user plans to move it to its own repo later. Commit only to this branch. No PRs unless the
  user asks. Pull the branch before editing; the cloud session may have pushed since.
- Package `alicevoice/`, with the CLI `av <step>`:
  - `av scan`: manifest.csv from videos copied into `00_raw_videos/`. `av fetch` is the
    Immich-API alternative; the user chose to copy files by hand instead.
  - `av extract`: mono 24-bit WAV at native rate in `01_audio/`. Done for 2 test videos.
  - `av separate`: audio-separator, MDX-Net `UVR-MDX-NET-Voc_FT.onnx` by default (about 0.57x
    real time on the NAS); `--best` uses BS-RoFormer (about 10-25x slower). Output
    `02_vocals/`. Done for 2 test videos.
  - `av diarize`: pyannote speaker-diarization-3.1 on the vocals at 16 kHz. Saves turns,
    overlaps and per-speaker embeddings to `03_diarization/<name>.json`. **Working as of
    2026-11-29.** First result: VID_20200127_173831 had 2 speakers, SPEAKER_01 26 s and
    SPEAKER_00 1 s, 1 s of overlap, processed in 18 s.
  - `av check`: tests the HF token and gated-model access. `av update`: pulls the latest
    code from GitHub into the stack folder. `av summary`: text-only stats.
- Pinned dependencies (they matter): torch/torchaudio 2.5.1+cpu, pyannote.audio 3.3.2,
  whisperx 3.4.2, transformers <4.50 (5.x needs torch 2.6+), audio-separator[cpu] 0.48.0,
  matplotlib (pyannote imports it). The image needs `build-essential` because diffq has no
  wheel. Image tag is currently `alice-voice:phase1c`; bump it when requirements or the
  Dockerfile change.

## How the NAS side runs
- Stack folder `/mnt/tank/stacks/alice-voice` (compose.yaml, Dockerfile, `.env` with
  `ALICE_DATA=/mnt/tank/alice-voice`, `HF_TOKEN`, `GITHUB_TOKEN`). The container
  `alice-voice` idles; run steps with `sudo docker exec -it alice-voice av <step>`.
- The container mounts the stack folder at `/stack` and runs code from there, so
  **`av update` makes code changes live**. If requirements or the Dockerfile changed, rebuild:
  `cd /mnt/tank/stacks/alice-voice && sudo docker compose up -d --build`.
- **Dockge quirk:** its Edit page can save a stale compose.yaml over a newer one. Refresh
  the browser before Deploy, or build from the shell instead.
- Data dataset `/mnt/tank/alice-voice` uses the SMB preset and is shared over SMB as
  `alice-voice` (user `toky`). **That dataset forbids chmod** (aclmode restricted). Write temp
  files inside the container and only final files to `/data`; huggingface_hub's chmod
  warnings are harmless.
- Long jobs run detached:
  `sudo docker exec -d alice-voice sh -c 'cd /data && (av scan; av extract; av separate; av diarize; av summary) > /data/run.log 2>&1'`,
  then check with `sudo tail -n 40 /mnt/tank/alice-voice/run.log`.
- Hugging Face account `vitamincloud` has accepted the terms for pyannote/segmentation-3.0 and
  speaker-diarization-3.1.

## Data layout (`/mnt/tank/alice-voice`)
`manifest.csv`, `00_raw_videos/`, `01_audio/`, `02_vocals/`, `03_diarization/`, `.cache/`
(models), `run.log`. Planned: `reference/`, `04_clips/`, `review/`.

## Still to do in Phase 1 (dataset)
- A helper that prints each speaker's time ranges per video (promised to the user), so they
  can pick a reference clip without searching by ear.
- **Step 4:** match Alice across videos. Build a centroid from reference clips the user picks,
  score each video's speakers by cosine similarity using the saved embeddings, run a second
  pass from confident matches, and verify each final clip.
- **Step 5:** WhisperX transcription with word alignment; cut 3-15 s clips at pauses into
  `04_clips/` with .txt transcripts; drop overlaps.
- **Step 6:** quality scores (DNSMOS, noise, clipping, overlap, speaker similarity, ASR
  confidence) and a ranking.
- **Step 7:** a LAN-only review page (approve/reject, editable transcript) saving
  `review/decisions.json` on the NAS.
- The user should add more footage: 20-30+ minutes of Alice talking. Currently only 2 test
  videos (about 2 minutes).

## What the user wants right now
**A first audible sample as soon as possible**, before Phase 1 is finished, to check the
direction. Agreed plan:
1. The user picks 10-15 s of Alice talking alone. Probably VID_20200127_173831, where
   SPEAKER_01 (26 s) is likely her; ask the user to confirm. Cut it from the vocals on the NAS:
   `sudo docker exec alice-voice sh -c 'mkdir -p /data/reference && ffmpeg -v error -y -ss START -to END -i /data/02_vocals/VID_20200127_173831.wav -ar 24000 -ac 1 /data/reference/alice_ref1.wav'`
   It's then readable from the Mac over the `alice-voice` SMB share.
2. Install IndexTTS2 on this Mac (MPS). Check the repo's current README for the exact steps;
   roughly: clone the repo, `git lfs pull`, `uv sync`, download `IndexTeam/IndexTTS-2` into
   `checkpoints/`, then `from indextts.infer_v2 import IndexTTS2`, call
   `tts.infer(spk_audio_prompt=..., text=..., output_path=...)`, and also try the emotion
   options (`emo_audio_prompt`, `emo_alpha`, `emo_vector`, `use_emo_text`/`emo_text`) for a
   gentle read-aloud-to-kids style. Keep the models and outputs off iCloud-synced folders.
3. Generate the same short storybook paragraph a few ways and let the user and their spouse
   listen. If they want, a private comparison artifact can hold the generated clips.
4. Report the speed per sentence on the M5. If 16 GB is too tight, fall back to a rented GPU
   the user controls (RunPod Secure Cloud), and delete the data afterwards.

The cloud session will stop pushing to the branch unless the user asks, so you own it now.
