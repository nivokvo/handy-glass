import json
import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).parent
DB = Path.home() / "Library/Application Support/com.pais.handy/history.db"


def words(s):
    s = s.lower().replace("ё", "е")
    return re.findall(r"[a-zа-я0-9_]+", s)


def wer(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            cur = min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
            prev, d[j] = d[j], cur
    return d[len(h)] / max(len(r), 1)


def main():
    script = json.loads((HERE / "asr_script.json").read_text())
    n = len(script)
    con = sqlite3.connect(DB)
    rows = con.execute("select transcription_text from transcription_history order by id desc limit ?", (n,)).fetchall()
    hyps = [r[0] for r in reversed(rows)]
    if len(hyps) < n:
        sys.exit(f"В истории только {len(hyps)} записей, нужно {n}")
    total_w, total_k, hit_k = 0, 0, 0
    for i, (item, hyp) in enumerate(zip(script, hyps), 1):
        w = wer(item["text"], hyp)
        low = hyp.lower().replace("ё", "е")
        missed = [k for k in item["keys"] if not re.search(k.replace("ё", "е"), low)]
        total_w += w
        total_k += len(item["keys"])
        hit_k += len(item["keys"]) - len(missed)
        print(f"{i:2}. WER {w:.0%}  термины {len(item['keys']) - len(missed)}/{len(item['keys'])}")
        print(f"    эталон: {item['text']}")
        print(f"    Handy:  {hyp}")
        if missed:
            print(f"    мимо:   {', '.join(missed)}")
    print(f"\nСредний WER {total_w / n:.0%}, термины {hit_k}/{total_k} ({hit_k / total_k:.0%})")


if __name__ == "__main__":
    main()
