import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
HANDY = "/Applications/Handy.app/Contents/MacOS/handy"

MODELS = {
    "whisper-v3-turbo-q8": "handy-computer/whisper-large-v3-turbo-gguf/whisper-large-v3-turbo-Q8_0.gguf",
    "whisper-v3-q8": "handy-computer/whisper-large-v3-gguf/whisper-large-v3-Q8_0.gguf",
    "qwen3-asr-1.7b-q5": "handy-computer/Qwen3-ASR-1.7B-gguf/Qwen3-ASR-1.7B-Q5_K_M.gguf",
    "qwen3-asr-1.7b-q8": "handy-computer/Qwen3-ASR-1.7B-gguf/Qwen3-ASR-1.7B-Q8_0.gguf",
    "gigaam-v3-rnnt": "handy-computer/gigaam-v3-e2e-rnnt-gguf/gigaam-v3-e2e-rnnt-Q8_0.gguf",
    "gigaam-v3-ctc": "handy-computer/gigaam-v3-e2e-ctc-gguf/gigaam-v3-e2e-ctc-Q8_0.gguf",
    "canary-1b-v2": "handy-computer/canary-1b-v2-gguf/canary-1b-v2-Q8_0.gguf",
    "parakeet-v3": "handy-computer/parakeet-tdt-0.6b-v3-gguf/parakeet-tdt-0.6b-v3-Q8_0.gguf",
    "nemotron-3.5": "handy-computer/nemotron-3.5-asr-streaming-0.6b-gguf/nemotron-3.5-asr-streaming-0.6b-Q8_0.gguf",
}


def transcribe(model_id, wav):
    t0 = time.time()
    p = subprocess.run([HANDY, "--transcribe-file", str(wav), "--model", model_id, "--json"],
                       capture_output=True, text=True, timeout=600)
    wall = time.time() - t0
    for line in reversed(p.stdout.strip().splitlines()):
        if line.startswith("{"):
            d = json.loads(line)
            d["wall_s"] = round(wall, 2)
            return d
    return {"error": (p.stderr or p.stdout)[-500:], "wall_s": round(wall, 2)}


def main():
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else list(MODELS)
    audio_dir = sys.argv[2] if len(sys.argv) > 2 else "audio"
    wavs = sorted((HERE / audio_dir).glob("*.wav"))
    out_path = HERE / ("asr_results.json" if audio_dir == "audio" else f"asr_results_{audio_dir}.json")
    results = json.loads(out_path.read_text()) if out_path.exists() else {}
    for name in names:
        for wav in wavs:
            r = transcribe(MODELS[name], wav)
            results.setdefault(name, {})[wav.name] = r
            text = r.get("text") or r.get("transcription") or r.get("error", "")
            print(f"{name:20} {wav.name} {r['wall_s']:5.1f}s  {str(text)[:90]}", flush=True)
            out_path.write_text(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
