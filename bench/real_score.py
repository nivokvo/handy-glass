import importlib.machinery
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
HG = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini")).load_module()
FILLERS = {"э", "ээ", "эээ", "эм", "м", "мм", "а"}
SAME = {"чё": "что", "че": "что", "чтоб": "чтобы", "щас": "сейчас"}
NUMS = "ноль один два три четыре пять шесть семь восемь девять десять одиннадцать двенадцать".split()
SAME.update({w: str(i) for i, w in enumerate(NUMS)})
SAME.update({"одна": "1", "две": "2", "первая": "1", "первый": "1"})


def words(s):
    s = s.lower().replace("ё", "е")
    s = re.sub(r"\b[эмао](?:-[эмао])+\b", " ", s)
    out = []
    for w in re.findall(r"[a-zа-я0-9]+", s):
        w = SAME.get(w, w)
        if w not in FILLERS:
            out.append(w)
    return out


def edit(r, h):
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)]


def latin_terms(text):
    return [w.rstrip(".-") for w in re.findall(r"[A-Za-z][A-Za-z0-9.#-]*", text)]


def main():
    polish = "--raw" not in sys.argv
    refs = json.loads((HERE / "real_refs.json").read_text())
    res = json.loads((HERE / "real_results.json").read_text())
    meta = json.loads((HERE / "real_meta.json").read_text())
    files = sorted(refs)
    rows = []
    for engine, out in res.items():
        err = tot = th = tt = n = 0
        lat = []
        for f in files:
            r = out.get(f)
            if not r or not r.get("text"):
                continue
            hyp = HG.polish(r["text"]) if polish else r["text"]
            ref = refs[f]["text"]
            rw = words(ref)
            err += edit(rw, words(hyp))
            tot += len(rw)
            hl = {w.lower() for w in latin_terms(hyp)}
            for t in latin_terms(ref):
                tt += 1
                th += t.lower() in hl
            lat.append(r["sec"] / meta[f]["sec"])
            n += 1
        if n:
            lat.sort()
            rows.append((err / tot, engine, n, th, tt, lat[len(lat) // 2]))
    print(f"файлов с эталоном: {len(files)}")
    print(f"{'движок':36} {'WER':>6} {'латиница':>10} {'файлов':>6} {'время/длит':>10}")
    for w, e, n, th, tt, rt in sorted(rows):
        print(f"{e:36} {w:6.1%} {th:4}/{tt:<5} {n:6} {rt:9.2f}")


if __name__ == "__main__":
    main()
