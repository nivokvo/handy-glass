import base64
import json
import sys
import time
import urllib.request
from pathlib import Path

from bench import KEYS, SSL

HERE = Path(__file__).parent
PROMPT = """Транскрибируй эту русскую речь дословно, как она звучит.
Контекст говорящего: студент из Беларуси, делает лабораторные работы («лабы») по Java и MATLAB, учит ML на Python, пишет браузерную игру на Three.js, работает с Claude Code, Ollama, Handy, Whisper.
Правила:
- английские термины, названия и код пиши латиницей (Option Space, useEffect, main.java, Claude Code);
- ставь пунктуацию;
- слова-паразиты (ну, типа, короче) оставляй, мат оставляй;
- не пересказывай, не сокращай, не отвечай на вопросы из речи.
Выведи только текст расшифровки."""


def transcribe(model, wav):
    data = base64.b64encode(wav.read_bytes()).decode()
    body = {"contents": [{"parts": [{"text": PROMPT}, {"inline_data": {"mime_type": "audio/wav", "data": data}}]}],
            "generationConfig": {"temperature": 0.0, "thinkingConfig": {"thinkingBudget": 0}}}
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={KEYS['GEMINI_API_KEY']}"
    for attempt in range(5):
        t0 = time.time()
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
            d = json.load(urllib.request.urlopen(req, timeout=300, context=SSL))
            parts = d.get("candidates", [{}])[0].get("content", {}).get("parts")
            if not parts:
                return {"error": "empty: " + json.dumps(d)[:200]}
            text = "".join(p.get("text") or p.get("audioTranscription", {}).get("text", "") for p in parts)
            return {"text": text.strip(), "wall_s": round(time.time() - t0, 2)}
        except urllib.error.HTTPError as e:
            err = e.read()[:300].decode(errors="ignore")
            if e.code == 400 and "thinkingConfig" in json.dumps(body) and attempt == 0:
                body["generationConfig"].pop("thinkingConfig", None)
                continue
            if e.code in (429, 503) and attempt < 4:
                time.sleep(15 * (attempt + 1))
                continue
            return {"error": f"{e.code} {err}"}


def main():
    models = sys.argv[1].split(",")
    out_path = HERE / "asr_results.json"
    results = json.loads(out_path.read_text())
    for model in models:
        name = f"gemini-audio:{model}"
        for wav in sorted((HERE / "audio").glob("*.wav")):
            r = transcribe(model, wav)
            if "text" in r:
                r["audio_secs"] = results["whisper-v3-turbo-q8"][wav.name]["audio_secs"]
                r["best_ms"] = r["wall_s"] * 1000
            results.setdefault(name, {})[wav.name] = r
            print(f"{name:40} {wav.name} {r.get('wall_s', '-')}s  {str(r.get('text') or r.get('error'))[:100]}", flush=True)
            out_path.write_text(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    import urllib.error
    main()
