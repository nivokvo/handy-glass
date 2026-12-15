# handy-glass

A fork of [Handy](https://github.com/cjpais/Handy) (offline speech-to-text, Tauri: Rust + React) with a rebuilt recording overlay: native macOS glass, and an accent colour taken from the desktop wallpaper.

Based on Handy v0.10.3 by CJ Pais, MIT license. The original license and copyright notice are in [LICENSE](LICENSE), the original README is in [UPSTREAM_README.md](UPSTREAM_README.md). Everything outside the files listed below is upstream code.

## Screenshots

Dark and light, one row per state: recording, transcribing, live preview.

| | Dark | Light |
|---|---|---|
| Recording | ![recording, dark](glass/shots/rec-dark.png) | ![recording, light](glass/shots/rec-light.png) |
| Transcribing | ![transcribing, dark](glass/shots/work-dark.png) | ![transcribing, light](glass/shots/work-light.png) |
| Live preview | ![live preview, dark](glass/shots/live-dark.png) | ![live preview, light](glass/shots/live-light.png) |

These come from a static page ([glass/preview.html](glass/preview.html)) that feeds mocked Tauri events to the real overlay component. The page imitates the glass with a CSS `backdrop-filter`. The native glass view itself is not in these pictures.

## What changed

- Native glass. The overlay window stays transparent. The React page reports where its card is, and a native view follows it: `NSGlassEffectView` on macOS 26, `NSVisualEffectView` (HUD material) on older systems. The code is in [src-tauri/src/overlay_glass.rs](src-tauri/src/overlay_glass.rs).
- Accent from the wallpaper. The app shrinks the current wallpaper to 48 px with `sips`, sorts pixels into 24 hue bins weighted by chroma, and picks the strongest bin. Each bin keeps its mean as a vector, so red does not average out to cyan. Greyscale wallpapers give no accent. Wallpapers in Desktop, Documents and Downloads are skipped, because opening them would raise the system permission prompt. It is a Rust port of the same algorithm used in the author's nvkv terminal. A unit test covers the hue picker.
- Simpler overlay. Nine symmetric level bars in the accent colour, no left icon, no cancel button (Escape still cancels). "Transcribing" uses the same bars. The live text uses the same style. The card fades in over 180 ms and respects `prefers-reduced-motion`. The recording pill is 116 px wide.
- Smaller fixes. Headless runs (`--transcribe-file`) write to `handy-cli.log`, so their log rotation no longer swaps `handy.log` under the running app. They also start without a Dock icon. Updater artifacts are off and the bundle target is the macOS app only.

The diff against v0.10.3 touches six files: `RecordingOverlay.tsx`, `RecordingOverlay.css`, `overlay_glass.rs` (new), `overlay.rs`, `lib.rs` and `tauri.conf.json`.

## How it fits together

```
wallpaper --sips 48px--> hue picker (Rust) --"overlay-accent"--> overlay page (React)
                                                                      |
mic level events --------------------------------------------------> bars + text
                                                                      |
                                              "overlay-glass" (x, y, w, h, radius, alpha)
                                                                      v
                                    native glass view placed under the webview (Rust, main thread)
```

## Build

You need Rust (stable), [Bun](https://bun.sh) and the model setup from [BUILD.md](BUILD.md).

```bash
bun install
CMAKE_POLICY_VERSION_MINIMUM=3.5 bun run tauri build --bundles app
mkdir -p glass/out && cp -R src-tauri/target/release/bundle/macos/Handy.app glass/out/Handy.app
```

Install and roll back (macOS):

```bash
glass/install.sh     # quits Handy, keeps the original in glass/backup/, installs the fork, signs it, starts it
glass/rollback.sh    # puts the original back
```

`install.sh` turns the upstream updater off, because an update would replace the fork. It signs ad hoc unless `HANDY_SIGN_ID` names a certificate. After an ad hoc signature macOS asks for Microphone, Accessibility and Input Monitoring again.

I did not rebuild the app from this copy of the tree. The overlay was built from the original working tree. The Rust unit test was not run here.

## Benchmark

`bench/` holds the scripts and reports from the speech-recognition and text-cleanup comparison that picked the models I use with Handy. The audio, reference texts and transcripts are private, so the scripts need your own recordings. Reports: [bench/REPORT.md](bench/REPORT.md) (overnight run, 2026-09-26) and [bench/REAL_BENCH.md](bench/REAL_BENCH.md) (39 real dictations, 40.6 min, 5407 words).

Best results, from those reports. WER is word error rate with filler sounds ignored. The reference text was written by Gemini models from the audio, so Gemini scores may be slightly high.

Recognition on 39 real recordings (lower WER is better):

| Engine | WER | English terms found | Where |
|---|---|---|---|
| ElevenLabs Scribe v2 | 5.0% | 278/302 | cloud |
| Gemini 3.1 Flash-Lite | 6.5% | 270/302 | cloud |
| Deepgram Nova-3 (ru, keyterms) | 10.2% | 176/302 | cloud |
| GigaAM v4 E2E-RNNT Q8_0 | 10.7% | 167/302 | local, 51 min of audio in 25.0 s |
| GigaAM v3 E2E-CTC Q8_0 | 12.2% | 121/302 | local, 51 min of audio in 29.8 s |
| Whisper Large v3 Turbo | 12.7% | 204/302 | local |

Recognition on 5 recordings (about 2 minutes), overnight run: Whisper Large v3 Turbo with 43 custom words and one sample sentence as a hint reached 6.8% WER. The earlier setup scored 7.1%. The hint also moved the periods score from 31% to 65%.

Text cleanup with a local LLM on 26 test cases:

| Model and prompt | Passed | Median latency | RAM |
|---|---|---|---|
| gemma3:4b + prompt v6, temperature 0.2 | 93% | 1.9 s | ~3.7 GB |
| qwen3:4b-instruct + prompt v3 | 87% | 1.6 s | ~3 GB |
| gemma3:12b + prompt v3 | 85% | 7.4 s | 9 GB, swap 5 GB |

qwen3:4b changed meaning in some cases (npm became pip, 128 became 32). gemma3:12b was too slow and pushed the system into swap. The reports have the full tables.

`bench/src/` has the dictation pipeline the benchmarks measure (`handy-gemini`, `handy-stream`, `handy-net`), and `bench/tests/` has its tests. To run them, copy the three scripts to `~/.local/bin` and the files from `bench/config.example/` to `~/.config/handy-bench/`, then run `python3 -m unittest discover -s tests` in `bench/`. I ran this in a scratch home directory: 50 tests, all passed. The cloud providers need API keys in the environment or in `~/.config/handy-bench/keys.env`. The default proxy address in the scripts is a local one and you will want your own.

## What I did

I wanted a recording overlay that looks like it belongs on macOS and follows my wallpaper, so I forked Handy and rewrote the overlay: the glass view, the wallpaper hue picker, the simplified bars and the install and rollback scripts. I also ran the benchmarks above to choose a recognition model and a cleanup model for my own dictation. I worked with Claude Code: I set the goals, checked the results and hunted the bugs, and the agent wrote most of the code.
