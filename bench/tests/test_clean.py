"""Чистка: локальный проход после стопа, склейка кусков, отказ от модели там, где она не успевает."""
import importlib.machinery
import re
import time
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src" / "handy-gemini"
hg = importlib.machinery.SourceFileLoader("hg", str(SRC)).load_module()


def words(text):
    return re.findall(r"[a-zа-яё0-9]+", (text or "").lower())


def missing(raw, final):
    """Слова финала, которых нет в сыром тексте (то же, что rewrite в bench/e2e.py)."""
    have = {}
    for w in words(raw):
        have[w] = have.get(w, 0) + 1
    out = []
    for w in words(final):
        if have.get(w):
            have[w] -= 1
        else:
            out.append(w)
    return out


CFG = {"clean": True, "clean_min_words": 6, "clean_skip_words": 25, "clean_prompt": "clean.txt",
       "clean_screen": False,
       "clean_chunk_words": 350, "clean_hedge_sec": 0.6, "clean_timeout": 25, "key": "",
       "keys": {}, "clean_chain": ["deepseek:deepseek-ai/DeepSeek-V4.1-Flash-1017"]}


class CleanFast(unittest.TestCase):
    def test_fillers_go(self):
        got = hg.clean_fast("Ну, короче, я тут, типа, посмотрел, и как бы он быстрее. Э, а лимиты какие?")
        for filler in ("ну", "короче", "типа", "как бы", "э"):
            self.assertNotIn(filler, words(got), got)
        for keep in ("посмотрел", "быстрее", "лимиты", "какие"):
            self.assertIn(keep, words(got), got)

    def test_filler_that_is_the_meaning_stays(self):
        self.assertIn("типа", words(hg.clean_fast("Тут типа данных не хватает.")))
        self.assertIn("вот", words(hg.clean_fast("Вот этот файл возьми.")))
        self.assertIn("значит", words(hg.clean_fast("Это значит, что всё ок.")))
        got = hg.clean_fast("Объяви переменную типа int и структуру типа string.")
        self.assertEqual(words(got).count("типа"), 2, got)

    def test_tipa_as_filler_goes(self):
        for raw in ("Типа, я посмотрел код.", "Типа я посмотрел код.", "Я, типа, посмотрел код.",
                    "Я посмотрел, типа код.", "Я типа, посмотрел код."):
            got = hg.clean_fast(raw)
            self.assertNotIn("типа", words(got), (raw, got))
            self.assertIn("посмотрел", words(got), (raw, got))

    def test_self_correction_keeps_the_final_version(self):
        got = hg.clean_fast("Встречаемся в пятницу, нет, в субботу.")
        self.assertIn("субботу", words(got))
        self.assertNotIn("пятницу", words(got), got)
        got = hg.clean_fast("Кофе в два, точнее в три.")
        self.assertIn("три", words(got))
        self.assertNotIn("два", words(got), got)

    def test_short_answer_with_нет_is_not_a_correction(self):
        got = hg.clean_fast("Да, нет, я не пойду.")
        self.assertIn("нет", words(got), got)
        self.assertIn("не", words(got), got)

    def test_stutter_and_repeat(self):
        self.assertEqual(words(hg.clean_fast("Это это работает.")), ["это", "работает"])
        self.assertEqual(words(hg.clean_fast("на, на этот файл")), ["на", "этот", "файл"])

    def test_no_new_words(self):
        """Стиль Wispr: слова говорящего остаются, значит финал не содержит слов, которых не было в сыром тексте."""
        for raw in ("Ну, короче, я тут типа посмотрел на этот, ну, River API, и как бы он быстрее, чем Gemini.",
                    "В пятницу, нет, в субботу, э-э, всё будет.",
                    "Сделай так, чтобы первое — он по умолчанию стоял, второе — если он лёг, то Gemini.",
                    "Тут типа данных не хватает, вот этот файл возьми."):
            self.assertEqual(missing(raw, hg.clean_fast(raw)), [], raw)

    def test_length_stays_close_to_input(self):
        raw = ("Ну, короче, я тут типа посмотрел на этот, ну, River API, и как бы, я думаю, он, ну, быстрее, "
               "чем Gemini. Э, сделай так, чтобы, ну, первое — он по умолчанию стоял, второе — если он лёг, то Gemini.")
        got = hg.clean_fast(raw)
        ratio = len(words(got)) / len(words(raw))
        self.assertGreaterEqual(ratio, 0.7, got)
        self.assertLessEqual(ratio, 1.05, got)

    def test_dictation_is_cleaned_not_executed(self):
        raw = "Напиши скрипт на Python, который печатает привет. Ну, и объясни, зачем."
        got = hg.clean_fast(raw)
        self.assertTrue(got.startswith("Напиши скрипт"), got)
        self.assertIn("объясни", words(got), got)

    def test_short_clean_text_comes_back_unchanged(self):
        self.assertEqual(hg.clean_fast("Сегодня встреча в три."), "Сегодня встреча в три.")

    def test_empty_and_blank(self):
        self.assertEqual(hg.clean_fast(""), "")
        self.assertEqual(hg.clean_fast("   "), "   ")

    def test_capital_and_final_period(self):
        self.assertEqual(hg.clean_fast("привет как дела"), "Привет как дела.")

    def test_replacements_from_config(self):
        self.assertIn("Option+Shift+Space", hg.clean_fast("Нажми option shift пробел и проверь."))
        self.assertIn("ElevenLabs", hg.clean_fast("Это 11 лабс отвечает медленно."))

    def test_term_spelling_from_vocabulary(self):
        self.assertIn("Main.java", hg.clean_fast("у меня просто один файл main.java и всё."))
        self.assertIn("API", hg.clean_fast("проверь api на ошибки."))
        self.assertEqual(missing("у меня просто один файл main.java и всё.", hg.clean_fast("у меня просто один файл main.java и всё.")), [])

    def test_hesitation_inside_sentence(self):
        self.assertNotIn("э", words(hg.clean_fast("Это, э-э, работает.")))


class CleanAfterStop(unittest.TestCase):
    def test_no_model_call_after_stop(self):
        """После стопа модель звать нельзя: её 0.5-3 с не влезают в 0.5 с на стадию."""
        def boom(*a, **kw):
            raise AssertionError("clean() позвал модель после стопа")

        old = hg.clean_chunk
        hg.clean_chunk = boom
        try:
            t0 = time.monotonic()
            got, src = hg.clean(CFG, "Ну, короче, я тут типа посмотрел на этот River API.", "ctx", "gemini")
            spent = time.monotonic() - t0
        finally:
            hg.clean_chunk = old
        self.assertTrue(src.endswith("+fast"), src)
        self.assertIn("посмотрел", words(got), got)
        self.assertLess(spent, 0.1)

    def test_short_text_skips_model_even_in_background(self):
        def boom(*a, **kw):
            raise AssertionError("короткий текст не должен идти в модель")

        old = hg.clean_chunk
        hg.clean_chunk = boom
        try:
            got, src = hg.clean(CFG, "Ну вот, готово.", "ctx", "gemini", background=True)
        finally:
            hg.clean_chunk = old
        self.assertTrue(src.endswith("+fast"), src)

    def test_phrase_cleaned_during_speech_comes_from_cache(self):
        """Спекулятивная чистка: фразу почистили на паузе, на стопе она не изменилась — берём готовое."""
        hg._CLEANED.clear()
        try:
            hg.remember("Ну, короче, это работает.", "Это работает.")
            got, src = hg.clean(CFG, "Ну, короче, это работает.", "ctx", "gemini")
            self.assertEqual(got, "Это работает.")
            self.assertTrue(src.endswith("+cached"), src)
        finally:
            hg._CLEANED.clear()

    def test_short_clean_phrase_is_not_sent_to_model(self):
        """Короткая фраза без паразитов: модели нечего делать, только clean_fast."""
        def boom(*a, **kw):
            raise AssertionError("чистую короткую фразу отправили в модель")

        old = hg.clean_chunk
        hg.clean_chunk = boom
        try:
            got, src = hg.clean(CFG, "Сегодня встреча в три часа дня.", "ctx", "gemini", background=True)
        finally:
            hg.clean_chunk = old
        self.assertTrue(src.endswith("+fast"), src)
        self.assertEqual(got, "Сегодня встреча в три часа дня.")

    def test_noisy_short_phrase_does_go_to_model(self):
        self.assertTrue(hg.noisy("Ну, короче, это работает."))
        self.assertFalse(hg.noisy("Сегодня встреча в три часа дня."))

    def test_clean_off_returns_raw(self):
        got, src = hg.clean(dict(CFG, clean=False), "ну, короче", "ctx", "gemini")
        self.assertEqual((got, src), ("ну, короче", "gemini"))

    def test_background_model_failure_falls_back_to_fast_text(self):
        def dead(*a, **kw):
            return "сырой кусок", "fast"

        old = hg.clean_chunk
        hg.clean_chunk = dead
        try:
            got, src = hg.clean(CFG, "Это довольно длинный кусок текста, ну, для чистки моделью.", "ctx", "gemini",
                                background=True)
        finally:
            hg.clean_chunk = old
        self.assertEqual(src, "gemini+fast")
        self.assertEqual(got, "сырой кусок")


class JoinChunks(unittest.TestCase):
    def test_boundary_word_is_said_once(self):
        self.assertEqual(hg.join_cleaned(["Я пошёл в", "в магазин."]), "Я пошёл в магазин.")
        self.assertEqual(hg.join_cleaned(["Он сказал что", "что это работает."]), "Он сказал что это работает.")

    def test_repeated_word_after_full_stop_stays(self):
        self.assertEqual(hg.join_cleaned(["Я пошёл в магазин.", "Магазин закрыт."]), "Я пошёл в магазин. Магазин закрыт.")

    def test_nothing_lost_at_boundaries(self):
        text = "Первое правило проверяет вход. Второе правило проверяет выход. Третье правило пишет лог."
        chunks = hg.split_chunks(text, 3)
        cleaned = [hg.clean_fast(c) for c in chunks]
        self.assertEqual(len(cleaned), 3, chunks)
        joined = hg.join_cleaned(cleaned)
        self.assertEqual(sorted(words(joined)), sorted(words(text)), joined)
        self.assertEqual(missing(text, joined), [])

    def test_empty_parts_ignored(self):
        self.assertEqual(hg.join_cleaned(["", "  ", "Один."]), "Один.")
        self.assertEqual(hg.join_cleaned([]), "")

    def test_punctuation_at_the_seam_does_not_eat_the_word(self):
        self.assertEqual(hg.join_cleaned(["Первое, что важно.", "Важно слушать."]), "Первое, что важно. Важно слушать.")


class TestUnheardTerms(unittest.TestCase):
    def test_term_nobody_heard_is_rejected(self):
        orig = hg.vocab
        hg.vocab = lambda: ["TikTok", "Ollama"]
        try:
            self.assertEqual(hg.unheard_terms("Давай я на TikTok чуть больше", ["Давай я надиктую чуть больше"]), ["TikTok"])
            self.assertEqual(hg.unheard_terms("поставь Ollama", ["поставь ollama"]), [])
            out = hg.guard_terms("Давай я надиктую чуть больше", None, ("Давай я на TikTok чуть больше.", "groq"))
            self.assertEqual(out[1], "fast")
            self.assertNotIn("TikTok", out[0])
        finally:
            hg.vocab = orig


class TestFuseGigaam(unittest.TestCase):
    def test_lost_first_word_comes_back(self):
        self.assertEqual(hg.fuse_gigaam("Понял насчет 1-го. Можешь ну попроще объяснить.",
                                        "Не понял насчёт первого, э-э, можешь, ну, по-проще объяснить?"),
                         "Не понял насчет 1-го. Можешь ну попроще объяснить.")

    def test_fillers_in_head_are_dropped(self):
        self.assertEqual(hg.fuse_gigaam("Давай сделаем это сейчас.", "Э-э, ну, слушай, давай сделаем это сейчас."),
                         "Слушай, давай сделаем это сейчас.")

    def test_same_start_changes_nothing(self):
        t = "Сука, тут же я четко. Прямо сказал, не понял насчет 1-го."
        self.assertEqual(hg.fuse_gigaam(t, "Сука, ну тут же я чётко прямо сказал: «Не понял» насчёт первого»."), t)

    def test_latin_first_word_keeps_its_case(self):
        self.assertEqual(hg.fuse_gigaam("Claude Code упал опять.", "Слушай, Claude Code упал опять."),
                         "Слушай, Claude Code упал опять.")

    def test_decimal_from_gigaam(self):
        self.assertEqual(hg.fuse_gigaam("включался примерно за 0 7 секунд", "включался примерно за 0,7 секунд"),
                         "включался примерно за 0,7 секунд")

    def test_unrelated_texts_change_nothing(self):
        self.assertEqual(hg.fuse_gigaam("раз два три", "совсем другое тут было сказано"), "раз два три")


if __name__ == "__main__":
    unittest.main()
