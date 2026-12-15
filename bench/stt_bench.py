import json
import sys
import time
from pathlib import Path

from stt_providers import PROVIDERS, keys

HERE = Path(__file__).parent


def run(names, audio_dir, results_file):
    k = keys()
    path = HERE / results_file
    res = json.loads(path.read_text()) if path.exists() else {}
    for name in names:
        key_name, fn = PROVIDERS[name]
        if key_name not in k:
            print(f"{name}: нет ключа {key_name}, пропускаю")
            continue
        for wav in sorted((HERE / audio_dir).glob("*.wav")):
            t0 = time.time()
            try:
                text = fn(wav, k[key_name])
            except Exception as e:
                text = ""
                print(f"{name} {wav.name} ERR {e}")
            r = {"text": text, "best_ms": (time.time() - t0) * 1000}
            prev = res.get(f"stt:{name}", {}).get(wav.name, {})
            if "audio_secs" in prev:
                r["audio_secs"] = prev["audio_secs"]
            res.setdefault(f"stt:{name}", {})[wav.name] = r
            path.write_text(json.dumps(res, ensure_ascii=False, indent=1))
            print(f"{name:13} {wav.name:24} {time.time() - t0:5.1f}s  {text[:90]}", flush=True)


if __name__ == "__main__":
    names = sys.argv[1].split(",") if len(sys.argv) > 1 else list(PROVIDERS)
    run(names, "audio_read", "asr_results_audio_read.json")
