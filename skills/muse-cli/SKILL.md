---
name: muse-cli
description: Operate muse.ai (Meta Muse) video generation from the shell through the logged-in Chrome browser — generate image-to-video clips from a first frame and prompt, batch multiple shots, inspect chat state, download results. Use when creating AI videos with Muse, especially the mosquito-gta shot pipeline.
---

# muse-cli

Agent-native CLI for muse.ai video generation (CLI-Anything conventions: JSON output, one action per command).

## Prerequisites

- Chrome running with CDP at `http://localhost:29229` (default; override with `MUSE_CDP`); use `muse-cli open --profile muse01` to launch the persistent local profile with CDP enabled
- A muse.ai tab already logged in (login is manual/OTP — never automate it)
- `uv` on PATH

## Commands

All commands emit JSON on stdout; progress goes to stderr. `--human` for readable output.

```bash
muse-cli open --profile muse01 [--restart]           # open persistent Chrome profile with CDP
muse-cli status                                  # login state + generated videos in chat
muse-cli generate --shot S4 --out S4.mp4         # named shot (prompt table in muse_cli/shots.py)
muse-cli generate --image F1.jpg --prompt "..." --out x.mp4   # freeform
muse-cli batch S1 S2 S3 [--outdir DIR]           # sequential batch, skips existing files
muse-cli download 3 --out clip.mp4               # pull video element N from chat
```

## Notes for agents

- Generation takes 1–3 minutes per video; `generate` blocks until the mp4 is downloaded (timeout 480s, `--timeout` to change).
- Muse output: 1280×720, 24fps, exactly 10.000s, with audio, no watermark.
- The prompt controls the first frame via an attached image; always pass one for consistency (`using this image as the exact first frame` phrasing works).
- The chat virtualizes history — never count `<video>` elements without scrolling; core.py handles this, don't reimplement.
- If `status` shows `logged_in: false`, stop and ask the user to log in manually; OTP codes come by email.
- Named shots S1–S8 are the mosquito-gta pipeline prompts; frames default to `MUSE_FRAMES` or `~/repos/mosquito-gta/frames`.
