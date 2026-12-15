import importlib.machinery, importlib.util, json, sys, time
from pathlib import Path
loader = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini"))
spec = importlib.util.spec_from_loader("hg", loader); hg = importlib.util.module_from_spec(spec); loader.exec_module(hg)
cfg = hg.load_config(); ctx = (hg.CONF / "context.txt").read_text()
res = json.loads(Path("asr_results.json").read_text())["hg-faithful:gemini-3.1-flash-lite"]
models = sys.argv[1].split(",")
for f in sys.argv[2].split(","):
    tr = res[f]["text"]
    for m in models:
        cfg["prompt_models"] = [m]
        t0 = time.time(); out, src = hg.rewrite(cfg, tr, ctx, "x")
        print(f"===== {f} {m} {time.time()-t0:.1f}s ({src})\n{out}\n", flush=True)
