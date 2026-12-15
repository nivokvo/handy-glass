import json
import re
import sys
import time
import ssl
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
URL = "http://localhost:11434/v1/chat/completions"
try:
    import certifi
    SSL = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL = ssl.create_default_context()
KEYS = {}
for line in (Path.home() / ".config/handy-bench/keys.env").read_text().splitlines() if (Path.home() / ".config/handy-bench/keys.env").exists() else []:
    if "=" in line:
        k, v = line.split("=", 1)
        KEYS[k.strip()] = v.strip()
PROVIDERS = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY", {}),
    "or": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY", {"reasoning": {"effort": "none", "exclude": True}}),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", "GEMINI_API_KEY", {"reasoning_effort": "none"}),
}


def call(model, prompt, raw):
    prefix, _, name = model.partition("/")
    if prefix in PROVIDERS:
        url, key_name, extra = PROVIDERS[prefix]
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {KEYS[key_name]}", "User-Agent": "handy-bench/1.0"}
    else:
        url, name, extra, headers = URL, model, {"reasoning_effort": "none"}, {"Content-Type": "application/json"}
    body = {"model": name, "messages": [{"role": "user", "content": prompt.replace("${output}", raw)}], **extra}
    for attempt in range(6):
        req = urllib.request.Request(url, json.dumps(body).encode(), headers)
        t0 = time.time()
        try:
            out = json.load(urllib.request.urlopen(req, timeout=180, context=SSL))["choices"][0]["message"]["content"].strip()
            return out, time.time() - t0
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503) or attempt == 5:
                raise
            time.sleep(10 * (attempt + 1))


def norm(s):
    return s.lower().replace("ё", "е")


def cyr_ratio(s):
    letters = [c for c in s if c.isalpha()]
    return sum("а" <= c.lower() <= "я" or c.lower() == "ё" for c in letters) / max(len(letters), 1)


def check(case, out):
    fails = []
    o = norm(out)
    for pat in case.get("must", []):
        if not re.search(norm(pat), o):
            fails.append(f"потеряно: {pat}")
    for pat in case.get("not", []):
        if re.search(norm(pat), o):
            fails.append(f"осталось: {pat}")
    ratio = len(out) / len(case["raw"])
    if ratio < case.get("min_ratio", 0.6):
        fails.append(f"сократила текст ({ratio:.2f}x)")
    if ratio > case.get("max_ratio", 1.35):
        fails.append(f"дописала лишнее ({ratio:.2f}x)")
    en = r"\b(the|is|was|did|not|and|it|to|of|with|this|that|you|i|my|has|have)\b"
    if len(re.findall(en, o)) >= len(re.findall(en, norm(case["raw"]))) + 3 or cyr_ratio(out) < 0.2 <= cyr_ratio(case["raw"]) - 0.5:
        fails.append(f"перевела (кириллица {cyr_ratio(out):.0%})")
    if re.match(r"^(вот|исправленн|конечно|here|sure)", o) or "<transcript" in o:
        fails.append("мусор/преамбула")
    soft = list(case.get("soft", []))
    soft_hits = sum(bool(re.search(norm(p), o)) for p in soft)
    for pat in case.get("soft_not", []):
        soft.append(pat)
        soft_hits += not re.search(norm(pat), o)
    return fails, soft_hits, len(soft)


def summary(results, tag):
    print("\nИТОГ", tag)
    for model in dict.fromkeys(x["model"] for x in results):
        r = [x for x in results if x["model"] == model]
        ok = sum(not x["fails"] for x in r)
        sh = sum(x["soft"][0] for x in r)
        st = sum(x["soft"][1] for x in r)
        secs = sorted(x["sec"] for x in r)
        print(f"{model:22} pass {ok}/{len(r)} ({ok/len(r):.0%})  soft {sh}/{st}  median {secs[len(secs)//2]:.1f}s  max {secs[-1]:.1f}s")


def rescore(paths):
    cases = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text())}
    for p in paths:
        results = json.loads(Path(p).read_text())
        for x in results:
            fails, sh, st = check(dict(cases[x["id"]]), x["out"])
            x["fails"], x["soft"] = fails, [sh, st]
        Path(p).write_text(json.dumps(results, ensure_ascii=False, indent=1))
        summary(results, Path(p).stem)


def main():
    if sys.argv[1] == "--rescore":
        return rescore(sys.argv[2:])
    models = sys.argv[1].split(",")
    prompt_file = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.home() / "Documents/handy-cleanup-prompt.txt"
    reps = int(sys.argv[3]) if len(sys.argv) > 3 else 2
    tag = sys.argv[4] if len(sys.argv) > 4 else prompt_file.stem
    prompt = prompt_file.read_text()
    cases = json.loads((HERE / "cases.json").read_text())
    results = []
    for model in models:
        call(model, prompt, "тест")
        for case in cases:
            for rep in range(reps):
                out, dt = call(model, prompt, case["raw"])
                fails, sh, st = check(case, out)
                results.append({"model": model, "id": case["id"], "cat": case["cat"], "rep": rep,
                                "out": out, "sec": round(dt, 2), "fails": fails, "soft": [sh, st]})
                print(f"{model:22} {case['id']:20} {'OK ' if not fails else 'FAIL'} {dt:4.1f}s {'; '.join(fails)}", flush=True)
    out_path = HERE / f"results_{tag}.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=1))
    summary(results, tag)

if __name__ == "__main__":
    main()
