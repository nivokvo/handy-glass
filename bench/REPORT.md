# Handy: overnight benchmark results (2026-09-26)

## Final setup

| Part | Choice |
|---|---|
| Speech recognition | Whisper Large v3 Turbo Q8 (0.9 GB) |
| Recognition hint | 43 custom words (the author's terms) plus one sample sentence with punctuation |
| Cleanup | `handy-gemma3` = gemma3:4b, temperature 0.2, context 4096 |
| Cleanup prompt | v6 "minimal edits" (`prompt_v6.txt`) |
| Memory unload | Handy after 2 minutes, Ollama after 2 minutes |
| Hotkeys | `Option+Space` gives the raw transcription. `Option+Shift+Space` adds cleanup. |

## Speech recognition on the author's voice (5 recordings, about 2 minutes)

The reference text was built by hand from agreement between several models, so the scores slightly favour the models that produced it.

| Model | WER | Terms | Periods | Speed |
|---|---|---|---|---|
| **Whisper Turbo + new custom words** | **6.8%** | 23/29 | 65% | 11x |
| Whisper Turbo (before) | 7.1% | 24/29 | 31% | 11x |
| GigaAM v3 CTC | 7.1% | 24/29 | 92% | 108x |
| GigaAM v3 RNN-T | 7.5% | 22/29 | 92% | 90x |
| Parakeet v3 | 7.5% | 24/29 | 127% | 50x |
| Whisper Large v3 | 8.2% | 23/29 | 112% | 6x |
| Canary 1B v2 | 11.9% | 20/29 | 146% | 28x |
| Qwen3-ASR 1.7B Q8 | 11.9% | 21/29 | 108% | 8x |
| Qwen3-ASR 1.7B Q5 | 13.3% | 19/29 | 104% | 7x |
| Nemotron 3.5 | 25.2% | 14/29 | 50% | 36x |

On 12 term-heavy phrases (a Russian TTS voice reading React, npm, MATLAB and similar terms), Whisper Turbo got 29–35 of 47 terms, while GigaAM and Parakeet got 17–19. GigaAM is 10x faster and punctuates better, but it writes English terms in Cyrillic. That is why Whisper Turbo stays.

Qwen3-ASR invents text: it wrote "потихоньку" instead of "я продиктую", "Аллаха" instead of "лама", and "что помог Челпшенспейс". It also fails on recordings of about 2 minutes. It has been removed.

## Cleanup (26 cases from the author's real tasks)

The cases are real dictations plus traps: questions, instructions, numbers, formulas, mat, terms and a long monologue.

| Model / prompt | Pass | Median latency | RAM |
|---|---|---|---|
| **gemma3:4b + v6, temperature 0.2 (4 repeats)** | **93%** | **1.9 s** | ~3.7 GB |
| gemma3:4b + v5 (4 repeats) | 93% | 1.9 s | ~3.7 GB |
| gemma3:4b + v3 | 87% | 2.6 s | ~3.7 GB |
| qwen3:4b-instruct + v3 | 87% | 1.6 s | ~3 GB |
| qwen3:4b-instruct + v2 (old) | 79% | 1.4 s | ~3 GB |
| gemma3:12b + v3 | 85% | 7.4 s | 9 GB, swap 5 GB |
| GigaChat3.1-10B-A1.8B + v3 | 67% | 1.0 s | 6.4 GB |
| Qwen3.5-4B + v3 | 65% | 3.4 s | ~3.4 GB |

Why each model was rejected:
- **qwen3:4b** changes meaning: it turns npm into pip, "удали" into "удалите", "лунка" into "луна", and 128 into 32.
- **gemma3:12b** is slow and pushes the system into swap.
- **GigaChat** mangles numbers and cuts text.
- **Qwen3.5** thinks by default, and with thinking off it is weak.

## Main takeaways

1. The biggest gain came from the Whisper hint, not from the LLM. The custom words plus the sample sentence doubled the punctuation and raised the number of recognised terms.
2. A 4B model cannot fix semantic recognition errors. For example, UCFID stays UCFID instead of becoming useEffect. It only adds punctuation, removes filler words and handles self-corrections. Sometimes it guesses a word wrong, for example "застранскребила" became "застряла". Overall WER after cleanup is 2 points worse, mostly because of the removed filler words.
3. Recommendation: use **`Option+Space` by default**, because it gives the most accurate text. Use **`Option+Shift+Space` for long, messy monologues** with filler words and self-corrections.
4. The "always answer in Russian, never translate" rule works. No translations appeared in any of the runs.

## Known remaining issues
- gemma sometimes turns "удали" into "удалите" (about 1 time in 4 on a command).
- Terms spelled letter by letter ("эм си пи") are not always recovered. Whisper usually writes MCP itself.
- After a reboot, the Ollama keep-alive of 2 minutes may not apply if Ollama starts before the LaunchAgent. In that case the default of 5 minutes applies.

## Files
The audio recordings, reference texts and `cases.json` are private and not in this repo, so the scripts need your own data.
- `cases.json`, `bench.py`: the cleanup tests. Run with `python3 bench.py handy-gemma3 prompt_v6.txt 2`.
- `asr_bench.py`, `asr_eval.py`, `asr_refs.json`, `audio/`, `audio_tts/`: the speech recognition tests.
- `e2e.py`: the full voice → Whisper → cleanup chain.
- `prompt_v2..v6.txt`: the prompt history.
- A LaunchAgent that sets OLLAMA_KEEP_ALIVE=2m (not included).
