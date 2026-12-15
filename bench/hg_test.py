import importlib.machinery, importlib.util, json, sys, time
from pathlib import Path
loader = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini"))
spec = importlib.util.spec_from_loader("hg", loader); hg = importlib.util.module_from_spec(spec); loader.exec_module(hg)
cfg = hg.load_config(); conf = hg.CONF
mode, model = sys.argv[1], sys.argv[2]
files = sys.argv[3].split(",") if len(sys.argv) > 3 else None
prompt = (conf / f"{mode}.txt").read_text().replace("${context}", (conf / "context.txt").read_text())
res_path = Path("asr_results.json"); res = json.loads(res_path.read_text())
name = f"hg-{mode}:{model}"
for wav in sorted(Path("audio").glob("*.wav")):
    if files and wav.name not in files: continue
    for attempt in range(4):
        t0 = time.time()
        try:
            text = hg.gemini(model, prompt, wav, cfg["key"], 120); break
        except Exception as e:
            text = f"ERR {e}"; time.sleep(20)
    dt = time.time() - t0
    res.setdefault(name, {})[wav.name] = {"text": text, "best_ms": dt * 1000, "audio_secs": res["whisper-v3-turbo-q8"][wav.name]["audio_secs"]}
    res_path.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"{wav.name} {dt:.1f}s :: {text[:200]}", flush=True)
