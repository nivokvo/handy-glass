import importlib.machinery
import json
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
HG = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini")).load_module()
CFG = HG.load_config()
CONTEXT = (HG.CONF / "context.txt").read_text()
OUT = HERE / "rewrite_results.json"
FILES = ["r009", "r010", "r014", "r029", "r032", "r043", "r048", "r049", "r055", "r057", "r058"]


def mistral_chat(model, prompt):
    body = {"model": model, "temperature": 0.2, "messages": [{"role": "user", "content": prompt}]}
    for attempt in range(6):
        p = subprocess.run(["curl", "-sS", "-m", "120", "https://api.mistral.ai/v1/chat/completions",
                            "-H", f"Authorization: Bearer {CFG['keys']['MISTRAL_API_KEY']}",
                            "-H", "Content-Type: application/json", "-d", json.dumps(body)],
                           capture_output=True, text=True)
        d = json.loads(p.stdout or "{}")
        if d.get("raw_status_code") == 429 or "Rate limit" in p.stdout:
            time.sleep(15 * (attempt + 1))
            continue
        return d["choices"][0]["message"]["content"].strip()
    raise RuntimeError("mistral 429")


def main():
    models = sys.argv[1].split(",")
    res = json.loads((HERE / "real_results.json").read_text())
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    for model in models:
        for f in FILES:
            if out.get(model, {}).get(f, {}).get("text"):
                continue
            transcript = HG.polish(res["elevenlabs:scribe_v2"][f + ".wav"]["text"])
            prompt = (HG.CONF / "prompt.txt").read_text().replace("${context}", CONTEXT).replace("${transcript}", transcript)
            t0 = time.time()
            text = err = None
            for attempt in range(4):
                try:
                    if model.startswith("mistral:"):
                        text = mistral_chat(model[8:], prompt)
                    else:
                        text = HG.gemini(model, prompt, None, CFG["key"], 120)
                    break
                except Exception as e:
                    err = f"{type(e).__name__}: {e}"
                    if getattr(e, "code", None) == 429 and "PerDay" in (getattr(e, "body", "") or ""):
                        break
                    time.sleep(20 * (attempt + 1))
            out = json.loads(OUT.read_text()) if OUT.exists() else {}
            out.setdefault(model, {})[f] = {"text": text or "", "sec": round(time.time() - t0, 1), "err": None if text else err}
            OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
            print(f"{model:24} {f} {time.time() - t0:5.1f}s {(text or err)[:70]}", flush=True)


if __name__ == "__main__":
    main()
