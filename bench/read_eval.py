import json, re, sys, time, importlib.machinery, importlib.util
from pathlib import Path
from asr_eval import wer
HERE = Path(__file__).parent
KEYS = {
 "r01_lab": ["лаб", "java", "main\\.java", "лямбд", "стрим", "четверг"],
 "r02_ml": ["cs2\\.ipynb", "accuracy", "keras", "winrate", "train_test_split|train test split", "standardscaler", "всем датасет"],
 "r03_voxel": ["three\\.js", "fps", "render distance", "chunkmesher\\.ts", "worldworker\\.ts", "vitest", "tsc"],
 "r04_tools": ["handy", "gemini", "whisper", "keys\\.env", "groq", "403|четыреста три", "cerebras", "openrouter", "429|четыреста двадцать девять"],
 "r05_matlab": ["matlab", "symbolic math toolbox", "signal processing", "trapz", "diff", "grid on", "legend", "lab3_variant7\\.m", "study/matlab"],
 "r06_rant": ["cannot find symbol", "count", "main", "42|сорок два", "for", "област\\w* видимости"],
 "r07_braindump": ["курсов", "cs2", "рунге", "numpy", "pandas", "scikit-learn"],
 "r08_reach": ["reach analyze", "ozon\\.by", "wildberries\\.by", "reviewsvariantmode", "byn|белорусск"],
}
refs = {r["id"]: r["text"] for r in json.loads((HERE / "reading_set.json").read_text())}
res = json.loads((HERE / "asr_results_audio_read.json").read_text())
print(f"{'модель':34} {'WER':>6} {'термины':>8}  медиана")
rows = []
for m, files in res.items():
    if len(files) < len(refs): continue
    e = n = kh = kt = 0; lat = []
    for rid, ref in refs.items():
        r = files[f"{rid}.wav"]; t = r.get("text") or ""
        a, b = wer(ref, t); e += a; n += b
        low = t.lower().replace("ё", "е")
        kt += len(KEYS[rid]); kh += sum(bool(re.search(k, low)) for k in KEYS[rid])
        lat.append(r.get("best_ms", 0) / 1000)
    lat.sort(); rows.append((e / n, m, kh, kt, lat[len(lat) // 2]))
for w, m, kh, kt, l in sorted(rows):
    print(f"{m:34} {w:6.1%} {kh:3}/{kt:<4}  {l:.1f}s")
