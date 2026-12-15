import json
import sys
import time
from pathlib import Path

from faster_whisper import WhisperModel

HERE = Path(__file__).parent
RESULTS = HERE / "real_results.json"
name = sys.argv[1]
path = sys.argv[2]
model = WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=8)
for wav in sorted((HERE / "audio_real").glob("*.wav")):
    t0 = time.time()
    segs, _ = model.transcribe(str(wav), language="ru", beam_size=5, vad_filter=True)
    text = " ".join(s.text.strip() for s in segs)
    res = json.loads(RESULTS.read_text())
    res.setdefault(name, {})[wav.name] = {"text": text, "sec": round(time.time() - t0, 2), "err": None}
    RESULTS.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"{name} {wav.name} {time.time() - t0:6.1f}s {text[:80]}", flush=True)
