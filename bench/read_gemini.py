import json, sys, time, importlib.machinery, importlib.util
from pathlib import Path
loader = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini"))
spec = importlib.util.spec_from_loader("hg", loader); hg = importlib.util.module_from_spec(spec); loader.exec_module(hg)
cfg = hg.load_config(); ctx = (hg.CONF / "context.txt").read_text()
prompt_file = sys.argv[2] if len(sys.argv) > 2 else "faithful.txt"
prompt = (hg.CONF / prompt_file).read_text().replace("${context}", ctx)
tag = sys.argv[3] if len(sys.argv) > 3 else ""
p = Path("asr_results_audio_read.json"); res = json.loads(p.read_text())
for model in sys.argv[1].split(","):
    name = f"gemini:{model}{tag}"
    for wav in sorted(Path("audio_read").glob("*.wav")):
        for attempt in range(4):
            t0 = time.time()
            try:
                text = hg.strip_hesitations(hg.gemini(model, prompt, wav, cfg["key"], 90)); break
            except Exception as e:
                text = ""; print("ERR", e); time.sleep(15)
        res.setdefault(name, {})[wav.name] = {"text": text, "best_ms": (time.time() - t0) * 1000}
        p.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(name, wav.name, f"{time.time()-t0:.1f}s", flush=True)
