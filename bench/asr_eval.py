import json
import re
from pathlib import Path

HERE = Path(__file__).parent
FILLERS = {"э", "ээ", "эээ", "ну"}
SAME = {"чё": "что", "че": "что", "чтоб": "чтобы", "2": "две", "lama": "лама", "llama": "лама"}


def words(s):
    s = s.lower().replace("ё", "е").replace("э-э-э", " ").replace("э-э", " ")
    out = []
    for w in re.findall(r"[a-zа-я0-9]+", s):
        w = SAME.get(w, w)
        if w not in FILLERS:
            out.append(w)
    return out


def wer(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)], len(r)


def main():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "tts":
        script = json.loads((HERE / "asr_script.json").read_text())
        refs = {f"tts_{i:02}.wav": item for i, item in enumerate(script, 1)}
        res = json.loads((HERE / "asr_results_audio_tts.json").read_text())
    else:
        refs = {k: v for k, v in json.loads((HERE / "asr_refs.json").read_text()).items() if not k.startswith("_")}
        res = json.loads((HERE / "asr_results.json").read_text())
    rows = []
    for model, files in res.items():
        err = tot = keys = keys_hit = 0
        punct_h = punct_r = 0
        audio = ms = 0.0
        for f, ref in refs.items():
            r = files.get(f)
            if not r or "text" not in r:
                break
            e, n = wer(ref["text"], r["text"])
            err, tot = err + e, tot + n
            low = r["text"].lower().replace("ё", "е")
            keys += len(ref["keys"])
            keys_hit += sum(bool(re.search(k, low)) for k in ref["keys"])
            punct_h += len(re.findall(r"[.?!]", r["text"]))
            punct_r += len(re.findall(r"[.?!]", ref["text"]))
            audio += r["audio_secs"]
            ms += r["best_ms"]
        else:
            rows.append((err / tot, model, keys_hit, keys, punct_h / punct_r, audio / (ms / 1000)))
    print(f"{'модель':22} {'WER':>5} {'термины':>9} {'точки':>6} {'скорость':>9}")
    for w, m, kh, k, p, rtf in sorted(rows):
        print(f"{m:22} {w:5.1%} {kh:4}/{k:<4} {p:6.0%} {rtf:7.0f}x")


if __name__ == "__main__":
    main()
