import json
import sys
from pathlib import Path

from asr_eval import wer
from bench import call

HERE = Path(__file__).parent


def load_sets():
    asr = json.loads((HERE / "asr_results.json").read_text())["whisper-v3-turbo-q8"]
    refs = {k: v["text"] for k, v in json.loads((HERE / "asr_refs.json").read_text()).items() if not k.startswith("_")}
    items = [(f, asr[f]["text"], refs[f]) for f in refs]
    tts = json.loads((HERE / "asr_results_audio_tts.json").read_text())["whisper-v3-turbo-q8"]
    script = json.loads((HERE / "asr_script.json").read_text())
    items += [(f"tts_{i:02}.wav", tts[f"tts_{i:02}.wav"]["text"], s["text"]) for i, s in enumerate(script, 1)]
    return items


def main():
    models = sys.argv[1].split(",")
    prompts = sys.argv[2].split(",")
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    items = load_sets()
    raw_e = sum(wer(ref, raw)[0] for _, raw, ref in items)
    tot = sum(wer(ref, raw)[1] for _, raw, ref in items)
    print(f"{'Whisper без чистки':32} WER {raw_e / tot:.1%}")
    log = []
    for model in models:
        for p in prompts:
            prompt = (HERE / p).read_text()
            e = 0
            worse = []
            for rep in range(reps):
                for f, raw, ref in items:
                    out, _ = call(model, prompt, raw)
                    ew, _ = wer(ref, out)
                    e += ew
                    log.append({"model": model, "prompt": p, "file": f, "raw": raw, "out": out, "delta": ew - wer(ref, raw)[0]})
                    if ew - wer(ref, raw)[0] >= 3:
                        worse.append(f)
            print(f"{model + ' ' + p:32} WER {e / (tot * reps):.1%}   ухудшила >=3 слов: {len(worse)} {sorted(set(worse))}", flush=True)
    (HERE / "e2e_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
