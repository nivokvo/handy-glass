import json, shutil, sqlite3, subprocess, sys
from pathlib import Path
from asr_eval import wer
HERE = Path(__file__).parent
DB = Path.home() / "Library/Application Support/com.pais.handy/history.db"
refs = json.loads((HERE / "reading_set.json").read_text())
n = len(refs)
rows = sqlite3.connect(DB).execute("select file_name from transcription_history order by id desc limit ?", (n,)).fetchall()
files = [r[0] for r in reversed(rows)]
out = HERE / "audio_read"; out.mkdir(exist_ok=True)
for ref, f in zip(refs, files):
    shutil.copy(DB.parent / "recordings" / f, out / f"{ref['id']}.wav")
print("скопировано", len(files), "записей в audio_read/")
