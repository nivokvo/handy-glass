"""GigaAM v4 / Multilingual-v2 vs v3 on the 39 real recordings via a given Handy binary (needs Handy >= 0.10.3 for v4)."""
import json, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).parent
HANDY = sys.argv[1]
MODELS = {"gigaam-multilingual-v2": "handy-computer/gigaam-multilingual-v2-e2e-rnnt-gguf/gigaam-multilingual-v2-e2e-rnnt-Q8_0.gguf",
          "gigaam-v4-e2e-rnnt": "handy-computer/gigaam-v4-e2e-rnnt-gguf/gigaam-v4-e2e-rnnt-Q8_0.gguf",
          "gigaam-e2e-ctc": "handy-computer/gigaam-v3-e2e-ctc-gguf/gigaam-v3-e2e-ctc-Q8_0.gguf"}
RES, TIM = HERE / "real_results.json", HERE / "v4_timing.json"
tim = json.loads(TIM.read_text()) if TIM.exists() else {}
for name, mid in MODELS.items():
    for wav in sorted((HERE / "audio_real").glob("*.wav")):
        if wav.name in tim.get(name, {}):
            continue
        t0 = time.time()
        p = subprocess.run([HANDY, "--transcribe-file", str(wav), "--model", mid, "--json"], capture_output=True, text=True, timeout=1200)
        wall = time.time() - t0
        line = next((l for l in reversed(p.stdout.splitlines()) if l.startswith("{")), None)
        d = json.loads(line) if line else {}
        tim.setdefault(name, {})[wav.name] = {"audio": d.get("audio_secs"), "ms": (d.get("transcribe_ms") or [None])[0], "wall": round(wall, 2), "err": None if line else (p.stderr or p.stdout)[-200:]}
        TIM.write_text(json.dumps(tim, ensure_ascii=False, indent=1))
        if name != "gigaam-e2e-ctc":
            res = json.loads(RES.read_text())
            res.setdefault(name, {})[wav.name] = {"text": d.get("text", ""), "sec": round(wall, 2), "err": tim[name][wav.name]["err"]}
            RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(name, wav.name, round(wall, 1), (d.get("text") or tim[name][wav.name]["err"] or "")[:60], flush=True)
print("DONE")
