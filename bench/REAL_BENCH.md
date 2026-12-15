# Benchmark on real dictations (2026-09-26, extended through 2026-12-10)

Data: 39 recordings from the author's Handy history, 40.6 min, 5407 words (university labs, ML, game dev, setting up voice input). The recordings and transcripts are private and not in this repo.
Reference text: Gemini 3.7 / 3.6 / 3.5 Flash listened to the audio and reconciled 4 machine transcripts (`make_refs.py`).
Scoring: `real_score.py`. WER ignores filler sounds and normalises numbers. "Latin terms" is how many of the English terms in the reference made it into the text.
The reference was made by Gemini models, so Gemini may score slightly high.

| Engine | WER | Latin terms | Time / audio length |
|---|---|---|---|
| ElevenLabs Scribe v2 (cloud) | 5.0% | 279/302 | 0.08 |
| Gemini 3.1 Flash-Lite (cloud) | 6.6% | 269/302 | 0.11 |
| Mistral Voxtral Mini (cloud) | 11.1% | 204/302 | 0.04 |
| Gemini 3.5 Flash-Lite (cloud) | 11.5% | 210/297 | 0.38 |
| Whisper Large v3 Turbo (Handy, local) | 12.7% | 205/302 | 0.08 |
| Parakeet TDT 0.6B v3 (Handy) | 14.7% | 126/302 | 0.12 |
| whisper-large-v3-turbo-russian-codeswitch (HF, CPU, 27 files) | 15.1% | 52/179 | 0.56 |
| Qwen3-ASR 1.7B (Handy) | 19.2% | 76/188 | 0.26 |
| Nemotron Streaming 3.5 (Handy, Live) | 22.5% | 64/302 | 0.04 |
| Voxtral Mini 4B Realtime (Handy, 3 files) | 25.4% | 11/29 | 1.39 |
| Canary 1B v2 (Handy) | 28.7% | 93/224 | 0.09 |
| GigaAM v3 E2E RNN-T (Handy) | 34.2% | 81/241 | 0.08 |

Empty or truncated text on long recordings: Canary (over 40 s), Qwen3-ASR, GigaAM (over 60 s). Voxtral Realtime is slower than real time and sometimes writes Spanish.

Experiments with the Gemini prompt ("faithful"):
- a context block about the author's game project: 6.8% and 258 terms, plus one hallucination ("у меня на завтра"). Rolled back.
- the vocabulary list right in the prompt: 7.0% and 261 terms. Not adopted.

Rewrite (the cleanup hotkey): the model chain was extended to 3.8-flash, 3.7-flash, 3.6-flash, 3.5-flash, 3.1-flash-lite.
Each flash model allows 20 requests a day. Gemma 4 (26B/31B) through the API took 55+ s per answer and returned 500 errors, so it is not usable.

## Check on 2026-12-05

| What | Result |
|---|---|
| ElevenLabs scribe_v3 (13 recordings, 12 min) | WER 7.5% against 5.2% for scribe_v2 on the same files, Latin terms 78/106 against 100/106, time 0.29 of the length against 0.085. Staying on scribe_v2. Caveat: scribe_v2 took part in building the reference. |
| GigaAM v3 E2E-CTC (Handy, all 39) | WER 12.2% (Whisper Turbo 12.7%), Latin terms 121/302 against 204/302. In the app it is 6-10 times faster than Turbo: 3.7 s against 24.7 s on 395 s of audio, 0.34 s against 3.3 s on 35 s. It became Handy's local model. |
| WAV vs FLAC vs Opus to ElevenLabs (395 s) | 11.8 / 9.7 / 9.3 s. Opus takes 2.5 s to encode, FLAC 0.1 s and is lossless. The script sends FLAC. |
| Gemini through a proxy | Works (2.4 s on 35 s). Without the proxy it returned "User location is not supported", which broke the fallback path. |
| Long recording in parallel chunks (split on pauses with ffmpeg silencedetect) | 60 s chunks: 384 / 261 / 337 s of audio in 6.5 / 3.9 / 9.3 s instead of 10-16 s, but WER is worse on all three long references: 5.2% / 4.7% / 5.5% against 4.5% / 4.4% / 3.4%. 120 s chunks: 395 s in 8.0 s against about 9.7 s whole, a small gain. Not adopted: accuracy matters more than a few seconds. |

## Extra engines, 2026-12-05 (evening), same 39 recordings

| Engine | WER | Latin terms | Time / length |
|---|---|---|---|
| ElevenLabs Scribe v2 | 5.0% | 278/302 | 0.08 |
| Gemini 3.1 Flash-Lite | 6.5% | 270/302 | 0.11 |
| Deepgram Nova-3 (ru, keyterms) | 10.2% | 176/302 | 0.14 |
| GigaAM v3 E2E-CTC (local) | 12.2% | 121/302 | 0.07 |
| Parakeet Ultra (local) | 12.5% | 147/302 | 0.03 |
| Whisper Large v3 Turbo (local) | 12.7% | 204/302 | 0.08 |
| Speechmatics Enhanced | 21.8% | 90/302 | 0.21 |
| Groq Whisper Large v3 | 26.7% | 197/302 | 0.13 |
| Gemini 3.5 Transcribe | only 10 recordings before the free-tier limit (429), see below | | 0.27 |

Gemini 3.8 Flash timed out (30 s) on one recording. Gemini Omni 1.2 Flash hit the free-tier quota (429) at once.
On the same 10 recordings: Scribe v2 5.0% (Latin terms 95/107), Gemini 3.1 Flash-Lite 6.0% (98/107), Gemini 3.5 Transcribe 8.2% (61/107).
Result: ElevenLabs Scribe v2 stays first, Gemini 3.1 Flash-Lite is the cloud fallback, GigaAM is the local one (faster and a bit more accurate than Parakeet Ultra on Russian; Parakeet Ultra is the fastest at 0.03, but both are weaker on Latin terms).

## GigaAM v4 (2026-12-10), same 39 recordings

Run through Handy 0.10.3 (`bench_v4.py`; v4 does not load in 0.10.1: `stt.gigaam.encoder.n_heads missing`). Both models were timed with the same binary on Metal, recognition time only: `results/v4_timing.json`.

| Engine | WER | Latin terms | Speed (51 min of audio) |
|---|---|---|---|
| ElevenLabs Scribe v2 | 5.0% | 278/302 | cloud, 0.08 of the length |
| Deepgram Nova-3 (ru, keyterms) | 10.2% | 176/302 | cloud, 0.14 of the length |
| GigaAM v4 E2E-RNNT Q8_0 | 10.7% | 167/302 | 25.0 s (x123), a 384 s recording in 2.8 s |
| GigaAM v3 E2E-CTC Q8_0 | 12.2% | 121/302 | 29.8 s (x103), a 384 s recording in 3.7 s |

v4 is 12% more accurate than v3 (relative), clearly better on English terms (+46) and a bit faster. It almost caught up with Deepgram. ElevenLabs is far ahead.

## GigaAM v4 in the live pipeline (2026-12-10)

Handy was updated to 0.10.3 (the handy-glass fork rebuilt) and Handy's model became GigaAM v4 E2E-RNNT. In `handy-gemini`, every finished phrase (and the guessed tail) also goes to GigaAM v4 through `handy --transcribe-file` (about 0.2-0.3 s a phrase). Its text is the last one in the merge that the cleanup model sees. At every disputed spot the cleanup model chooses between Deepgram ru, Deepgram multi, Voxtral live and GigaAM.

Stream test bench, 39 recordings (not included in this repo), judged by a DeepSeek model against the reference:

| Setup | Meaning errors | p50 after stop |
|---|---|---|
| Deepgram + Voxtral (before) | 125 | 0.85 s |
| + GigaAM v4 | 116 | 0.85 s |

Per recording: better 14, worse 7, equal 18. A moderate gain, and latency did not grow.

## GigaAM Multilingual-v2 (2026-12-10)

Through Handy 0.10.3 (`bench_v4.py`), Q8_0, 789 MB, same 39 recordings.

| Model | WER | Latin terms | 51 min of audio | 384 s recording |
|---|---|---|---|---|
| GigaAM v4 e2e-rnnt | 10.7% | 167/302 | 25.0 s (x123) | 2.8 s |
| GigaAM v3 e2e-ctc | 12.2% | 121/302 | 29.8 s (x103) | 3.7 s |
| GigaAM Multilingual-v2 | 13.0% | 40/302 | 69.6 s (x44) | 8.5 s |

Handy always passes the model a language (selected_language ru; with auto it detects the language itself and also passes ru).
With the ru hint the model writes English terms in Cyrillic ("опшен спейс", "транскрипшен"). The model's own auto mode (the one its authors measured) cannot be switched on through Handy.

Directly through transcribe.cpp (`bench_ml2_auto.py`, pip transcribe-cpp 0.6.0, same Q8):

| Language | WER | Latin terms | 51 min of audio |
|---|---|---|---|
| auto | 10.5% | 152/302 | 72 s |
| ru (as in Handy; 39 of 45 texts matched word for word) | 13.0% | 39/302 | 74 s |

Result: in auto mode the quality matches v4 (10.5 against 10.7%, terms 152 against 167), but it is 3 times slower, and Handy cannot enable it without changing the fork. Staying on v4.
