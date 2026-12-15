import importlib.machinery
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
HG = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini")).load_module()
CFG = HG.load_config()
CONTEXT = (HG.CONF / os.environ.get("CONTEXT_FILE", "context.txt")).read_text()
FAITHFUL = (HG.CONF / os.environ.get("FAITHFUL_FILE", "faithful.txt")).read_text().replace("${context}", CONTEXT)
HANDY = "/Applications/Handy.app/Contents/MacOS/handy"
RESULTS = HERE / "real_results.json"

LOCAL = {
    "nemotron": "handy-computer/nemotron-3.5-asr-streaming-0.6b-gguf/nemotron-3.5-asr-streaming-0.6b-Q8_0.gguf",
    "whisper-turbo": "handy-computer/whisper-large-v3-turbo-gguf/whisper-large-v3-turbo-Q8_0.gguf",
    "parakeet-v3": "handy-computer/parakeet-tdt-0.6b-v3-gguf/parakeet-tdt-0.6b-v3-Q8_0.gguf",
    "canary-v2": "handy-computer/canary-1b-v2-gguf/canary-1b-v2-Q5_K_M.gguf",
    "gigaam-e2e-rnnt": "handy-computer/gigaam-v3-e2e-rnnt-gguf/gigaam-v3-e2e-rnnt-Q8_0.gguf",
    "gigaam-e2e-ctc": "handy-computer/gigaam-v3-e2e-ctc-gguf/gigaam-v3-e2e-ctc-Q8_0.gguf",
    "parakeet-ultra": "handy-computer/parakeet-ultra-gguf/parakeet-ultra-Q8_0.gguf",
    "qwen3-asr-1.7b": "handy-computer/Qwen3-ASR-1.7B-gguf/Qwen3-ASR-1.7B-Q5_K_M.gguf",
    "voxtral-4b-rt": "handy-computer/Voxtral-Mini-4B-Realtime-2602-gguf/Voxtral-Mini-4B-Realtime-2602-Q5_K_M.gguf",
}


def local(model_id, wav):
    p = subprocess.run([HANDY, "--transcribe-file", str(wav), "--model", model_id, "--json"],
                       capture_output=True, text=True, timeout=1200)
    for line in reversed(p.stdout.strip().splitlines()):
        if line.startswith("{"):
            return json.loads(line).get("text", "")
    raise RuntimeError((p.stderr or p.stdout)[-300:])


def engine(name):
    if name in LOCAL:
        return lambda wav: local(LOCAL[name], wav)
    provider, model = name.split(":", 1)
    if provider == "gemini-vocab":
        terms = ", ".join(HG.vocab())
        prompt = FAITHFUL.replace("Правила:", f"Слова и термины, которые часто встречаются в его речи: {terms}.\n\nПравила:")
        return lambda wav: HG.gemini(model, prompt, wav, CFG["key"], 60)
    if provider.startswith("gemini-"):
        return lambda wav: HG.gemini(model, FAITHFUL, wav, CFG["key"], 60)
    if provider in ("deepgram", "speechmatics", "groq"):
        import stt_providers
        env, fn = stt_providers.PROVIDERS[provider]
        return lambda wav: fn(wav, CFG["keys"][env], model)
    if provider == "mistral-chat":
        import stt_providers
        return lambda wav: stt_providers.mistral_chat(wav, CFG["keys"]["MISTRAL_API_KEY"], FAITHFUL, model)
    return lambda wav: HG.run_provider(name, CFG, FAITHFUL, wav) if provider != "raw" else None


def main():
    names = sys.argv[1].split(",")
    only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
    res = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
    for name in names:
        fn = engine(name)
        for wav in sorted((HERE / "audio_real").glob("*.wav")):
            if only and wav.stem not in only:
                continue
            if res.get(name, {}).get(wav.name, {}).get("text"):
                continue
            t0 = time.time()
            try:
                text, err = fn(wav), None
            except Exception as e:
                text, err = "", f"{type(e).__name__}: {str(e)[:200]}"
            res = json.loads(RESULTS.read_text()) if RESULTS.exists() else {}
            res.setdefault(name, {})[wav.name] = {"text": text, "sec": round(time.time() - t0, 2), "err": err}
            RESULTS.write_text(json.dumps(res, ensure_ascii=False, indent=1))
            print(f"{name:28} {wav.name} {time.time() - t0:6.1f}s {err or text[:80]}", flush=True)


if __name__ == "__main__":
    main()
