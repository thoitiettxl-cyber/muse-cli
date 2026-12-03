# muse-cli

Agent-native CLI for operating [muse.ai](https://muse.ai) video generation through a logged-in Chrome browser over CDP. Built following [CLI-Anything](https://github.com/HKUDS/CLI-Anything) conventions: one action per command, structured JSON output on stdout, progress on stderr, plus an agent-facing `skills/muse-cli/SKILL.md`.

## Requirements

- `uv` on PATH (deps are resolved per-run)
- Chrome/Chromium running with remote debugging at `http://localhost:29229` (override with `MUSE_CDP`); `muse-cli open` launches the persistent local profile with CDP enabled
- A muse.ai tab already logged in (login is manual — OTP by email, never automate it)

## Commands

```bash
muse-cli open --profile muse01 [--restart]              # open persistent Chrome profile with CDP
muse-cli status                                        # login state + videos found in chat
muse-cli generate --image frame.jpg --prompt "..." --out clip.mp4
muse-cli generate --shot S1 --out S1.mp4               # named shot from the built-in table
muse-cli batch S1 S2 S3 --outdir footage/              # sequential batch, skips existing files
muse-cli download 3 --out clip.mp4                     # pull video element N from the chat
```

All commands emit JSON; add `--human` for readable output. `generate` blocks until the mp4 is downloaded (1–3 min per video, `--timeout` to change). Muse output is 1280×720, 24fps, exactly 10.000s with audio, no watermark.

## Notes

- The muse.ai chat virtualizes history: `<video>` elements of older generations are not rendered unless scrolled into view, and `videoWidth` stays 0 until metadata loads. `core.py` handles this by scrolling to bottom and detecting new videos by their `blob:` src — do not count video elements.
- First-frame image conditioning works best with explicit phrasing: "Create a 16:9 video using this image as the exact first frame: ..."
- `MUSE_FRAMES` env var sets the default directory for named-shot first frames.
