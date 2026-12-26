# HandyStream on macOS

I wanted the last pause in a dictation to feel like the end of the task. Long recordings were the worst case. Waiting for the whole file to be processed *after* speaking made that pause grow with the length of the recording.

HandyStream moves recognition and some cleanup into the time spent speaking. The overlay still belongs to Handy. The companion watches for recording events and opens its own capture stream.

## Who pastes the text?

| Event | Decision |
| --- | --- |
| A recording starts | Start a live session. Reuse a healthy prewarmed connection at most once. |
| The audio is silent or arrives too slowly | Discard the live result. The file-based path can use Handy’s recording. |
| Live text is ready | For the transcription binding, the daemon can paste early. Its response records whether it already pasted. |
| The paste script claims the result | One caller gets the result. A second request gets an empty response. |
| The wait expires | Give up the live paste. A late reply must not paste over the file-based result. |
| Cancellation arrives during capture | Stop capture and discard that session. |

A subtle failure happened outside the speech model. Headless file transcription and the desktop app could rotate the same log. A watcher could end up reading the old file forever. File transcription now prefers an executable in `~/Applications/HandyCLI.app`, with the regular Handy bundle as fallback. `HANDY_BIN` overrides both. The watcher also checks file identity, handles a temporarily missing log and keeps its timeout checks running during quiet periods.

## Run the tests

From the repository root, with Python 3.14 and a POSIX shell, run the following in a temporary home. The tests use fake recognizers and synthetic events. They do not start a microphone session or require provider credentials.

```sh
(
  set -eu
  export HOME="$(mktemp -d)"
  mkdir -p "$HOME/.config/handy-bench" "$HOME/Library/Logs"
  cp bench/config.example/*.txt "$HOME/.config/handy-bench/"
  python3 -B -m unittest discover -s bench/tests
)
```

The [launcher build script](src/handy-stream-app/build.sh) accepts two output paths. To test packaging without installing or registering a login item, run this on macOS with the command line tools installed.

```sh
(
  set -eu
  export HOME="$(mktemp -d)"
  bash bench/src/handy-stream-app/build.sh "$HOME/Test App.app" "$HOME/agent.plist"
  plutil -lint "$HOME/agent.plist"
  codesign --verify "$HOME/Test App.app"
)
```

## Boundaries of this snapshot

The launcher expects the python.org 3.14 framework and the companion scripts together in `~/.local/bin`. The app wrapper gives macOS a microphone permission target. Early paste also needs Accessibility. The example configuration is enough for the tests. Live use additionally depends on FFmpeg, provider configuration, prompts and the local networking setup.

The optional stream sends audio to speech services. Text cleanup can also send text to a model. Terminal context defaults to off. Keep it off for sensitive work. The local HTTP handoff assumes a trusted machine. The offline tests do not check microphone permissions, real speech accuracy or end-to-end latency.
