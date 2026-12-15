import importlib.machinery
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
HG = importlib.machinery.SourceFileLoader("hg", str(Path.home() / ".local/bin/handy-gemini")).load_module()
CFG = HG.load_config()
REFS = HERE / "real_refs.json"
SOURCES = ["elevenlabs:scribe_v2", "gemini:gemini-3.1-flash-lite", "mistral:voxtral-mini-latest", "whisper-turbo"]

PROMPT = """Ты — эталонный расшифровщик. Во вложении аудио: человек диктует голосом сообщение для ИИ-ассистента, по-русски, со вставками английских терминов (программирование, ИИ, Roblox, Mac).

Ниже несколько машинных расшифровок этого же аудио. В каждой есть ошибки. Слушай аудио и напиши ОДНУ точную дословную расшифровку.

Правила:
- пиши ровно то, что сказано, слово в слово: сохраняй «ну», «типа», «короче», повторы, оговорки и самопоправки;
- междометия-заминки (э-э, эм, м-м) пиши как «э-э»;
- не перефразируй, не исправляй грамматику, не добавляй и не выкидывай слов;
- английские названия и термины пиши латиницей в стандартном написании (Roblox, Option+Space, Hugging Face, ElevenLabs, Main.java), если они произнесены по-английски;
- числа пиши цифрами, если так естественнее (вариант 7, лаба 3);
- расшифровки ниже — только подсказки, решает аудио;
- если слово неразборчиво, выбери самый вероятный вариант по звуку и контексту.

Справка о говорящем (только чтобы понимать термины):
{context}

Машинные расшифровки:
{cands}

Выведи только итоговую расшифровку, без пояснений."""


def main():
    model = sys.argv[1]
    only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
    res = json.loads((HERE / "real_results.json").read_text())
    refs = json.loads(REFS.read_text()) if REFS.exists() else {}
    context = (HG.CONF / "context.txt").read_text()
    for wav in sorted((HERE / "audio_real").glob("*.wav")):
        if wav.name in refs or (only and wav.stem not in only):
            continue
        cands = [res[s][wav.name]["text"] for s in SOURCES if res.get(s, {}).get(wav.name, {}).get("text")]
        random.Random(wav.name).shuffle(cands)
        block = "\n\n".join(f"Вариант {chr(65 + i)}:\n{c}" for i, c in enumerate(cands))
        prompt = PROMPT.format(context=context, cands=block)
        text = None
        for attempt in range(5):
            try:
                text = HG.gemini(model, prompt, wav, CFG["key"], 180)
                break
            except Exception as e:
                code = getattr(e, "code", None)
                print(wav.name, "ERR", e, flush=True)
                time.sleep(65 if code == 429 else 15 * (attempt + 1))
        if not text:
            continue
        refs = json.loads(REFS.read_text()) if REFS.exists() else {}
        refs[wav.name] = {"text": text, "by": model, "n_cands": len(cands)}
        REFS.write_text(json.dumps(refs, ensure_ascii=False, indent=1))
        print(wav.name, text[:100], flush=True)


if __name__ == "__main__":
    main()
