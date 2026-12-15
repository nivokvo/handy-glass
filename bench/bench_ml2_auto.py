"""GigaAM Multilingual-v2 straight through transcribe.cpp, language auto vs ru (Handy always forces ru).
Run with a venv that has transcribe-cpp: <venv>/bin/python -I bench_ml2_auto.py"""
import json, time, wave, array, glob, os
from pathlib import Path
import transcribe_cpp as t

HERE = Path(__file__).parent
MODEL = glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--handy-computer--gigaam-multilingual-v2-e2e-rnnt-gguf/snapshots/*/*Q8_0.gguf"))[0]
RES = HERE / "real_results.json"
m = t.Model(MODEL)
s = m.session()
res = json.loads(RES.read_text())
for lang in ("auto", "ru"):
    key = f"gigaam-ml2-{lang}-direct"
    for wav in sorted((HERE / "audio_real").glob("*.wav")):
        if wav.name in res.get(key, {}):
            continue
        w = wave.open(str(wav)); assert w.getframerate() == 16000 and w.getnchannels() == 1 and w.getsampwidth() == 2
        pcm = array.array("f", (x / 32768 for x in array.array("h", w.readframes(w.getnframes()))))
        t0 = time.time(); r = s.run(pcm, language=lang); sec = round(time.time() - t0, 2)
        res.setdefault(key, {})[wav.name] = {"text": r.text, "sec": sec, "err": None}
        RES.write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(key, wav.name, sec, r.text[:70], flush=True)
print("DONE")
