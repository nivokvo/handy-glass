import difflib
import json
import re
import sys
import time
from pathlib import Path

from bench import call

HERE = Path(__file__).parent
FILLERS = {"э", "ээ", "эээ", "ну", "вот", "типа", "короче", "как", "бы", "то", "есть", "так", "сказать", "блядь", "блять", "а", "и"}
WANTED = {"лобу": "лабу", "лоба": "лаба", "лаву": "лабу", "лапу": "лабу"}


def toks(s):
    return [w for w in re.findall(r"[a-zа-я0-9]+", s.lower().replace("ё", "е"))]


def changes(raw, out):
    a, b = toks(raw), toks(out)
    subs, dels, ins = [], [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        ra = [w for w in a[i1:i2] if w not in FILLERS]
        rb = [w for w in b[j1:j2] if w not in FILLERS]
        if op == "replace" and ra and rb:
            subs.append(" ".join(a[i1:i2]) + " → " + " ".join(b[j1:j2]))
        elif ra and not rb:
            dels.append(" ".join(ra))
        elif rb and not ra:
            ins.append(" ".join(rb))
    return subs, dels, ins, len(a)


def main():
    models = sys.argv[1].split(",")
    prompts = sys.argv[2].split(",")
    asr = json.loads((HERE / "asr_results.json").read_text())["whisper-v3-turbo-q8"]
    texts = [(f, v["text"]) for f, v in sorted(asr.items())]
    report = []
    for model in models:
        for p in prompts:
            prompt = (HERE / p).read_text()
            n_words = n_changed = 0
            lat = []
            for f, raw in texts:
                t0 = time.time()
                out, _ = call(model, prompt, raw)
                lat.append(time.time() - t0)
                subs, dels, ins, n = changes(raw, out)
                changed = sum(len(x.split()) for x in dels + ins) + sum(len(x.split(" → ")[0].split()) for x in subs)
                n_words += n
                n_changed += changed
                report.append({"model": model, "prompt": p, "file": f, "subs": subs, "dels": dels, "ins": ins, "out": out})
            lat.sort()
            print(f"{model:28} {p:22} изменено {n_changed / n_words:5.1%} слов  медиана {lat[len(lat) // 2]:.1f}s  макс {lat[-1]:.1f}s", flush=True)
    (HERE / "faithful_log.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
