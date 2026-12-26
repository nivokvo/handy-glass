"""Live stream (src/handy-gemini LiveSession, src/handy-stream): Deepgram messages, chunking, fallback, timeouts.
No network: the Deepgram socket is replaced by a fake."""
import importlib.machinery
import threading
import time
import types
import unittest
from unittest import mock
import tempfile
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
hg = importlib.machinery.SourceFileLoader("hg_test", str(SRC / "handy-gemini")).load_module()
hg.log = lambda msg: None


def results(text, start, dur, final=True, speech_final=False, from_finalize=False):
    words = text.split()
    step = dur / max(len(words), 1)
    return {"type": "Results", "is_final": final, "speech_final": speech_final, "from_finalize": from_finalize,
            "start": start, "duration": dur,
            "channel": {"alternatives": [{"transcript": text, "words": [
                {"word": w.lower(), "punctuated_word": w, "start": start + i * step, "end": start + (i + 1) * step}
                for i, w in enumerate(words)]}]}}


def bare_stream(on_final=None):
    """A DeepgramLive without its socket thread."""
    s = object.__new__(hg.DeepgramLive)
    s.cfg, s.lang, s.on_final, s.on_interim = {}, "ru", on_final, None
    s.finals, s.words, s.covered, s.last, s.error, s.ws, s.closing = [], [], 0.0, threading.Event(), None, None, False
    return s


class FakeLive:
    """Stands in for DeepgramLive: messages are pushed by the test, stop() answers with the scripted last phrase."""
    instances = []
    last_phrase = None      # message sent on stop(); None: Deepgram never answers
    fail = None             # exception set as the socket error at start

    def __init__(self, cfg, lang, on_final=None):
        self.__dict__.update(vars(bare_stream(on_final)))
        self.lang, self.error = lang, FakeLive.fail
        if self.error:
            self.last.set()
        FakeLive.instances.append(self)

    on_message = hg.DeepgramLive.on_message
    text_between = hg.DeepgramLive.text_between

    def feed(self, pcm):
        pass

    def stop(self):
        if FakeLive.last_phrase is not None and not self.error and self.lang == "ru":
            self.on_message(FakeLive.last_phrase)

    def close(self):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self.saved = {k: getattr(hg, k) for k in ("DeepgramLive", "clean", "transcribe_long")}
        FakeLive.instances, FakeLive.last_phrase, FakeLive.fail = [], None, None
        hg.DeepgramLive = FakeLive
        self.cleaned = []

        def fake_clean(cfg, text, context, source, app="", alt=None, **kw):
            self.cleaned.append((text, alt))
            return text.upper(), source + "+clean:fake"
        hg.clean = fake_clean
        self.cfg = dict(hg.DEFAULTS, keys={}, key="", stream_languages=["ru", "multi"], stream_final_sec=0.3, stream_batch="", stream_chunk_words=8, stream_voxtral="",
                        stream_wait_sec=0.5, stream_local="")

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(hg, k, v)

    def session(self):
        return hg.live_session(self.cfg, context="", fallback=True)


class TestMessages(unittest.TestCase):
    def test_final_phrase_words_and_finalize(self):
        got = []
        s = bare_stream(lambda m, t: got.append(t))
        s.on_message(results("Привет мир", 0.0, 1.0, final=False))          # interim: ignored
        s.on_message({"type": "Metadata"})
        s.on_message(results("Привет мир.", 0.0, 1.2, speech_final=True))
        self.assertEqual(s.finals, [("Привет мир.", 0.0, 1.2)])
        self.assertEqual([w for _, w in s.words], ["Привет", "мир."])
        self.assertAlmostEqual(s.covered, 1.2)
        self.assertEqual(got, ["Привет мир."])
        self.assertFalse(s.last.is_set())
        s.on_message(results("", 1.2, 0.3, from_finalize=True))             # empty last phrase still ends it
        self.assertTrue(s.last.is_set())
        self.assertEqual(len(s.finals), 1)

    def test_text_between_waits_and_slices(self):
        s = bare_stream()
        s.on_message(results("one two", 0.0, 2.0))
        threading.Timer(0.1, lambda: s.on_message(results("three four", 2.0, 2.0))).start()
        t = time.time()
        self.assertEqual(s.text_between(1.5, 4.0, 2.0), "two three four")
        self.assertLess(time.time() - t, 1.0)
        self.assertEqual(s.text_between(0, 1.0, 0.1), "one")

    def test_injected_failure_env(self):
        import os
        os.environ["HANDY_BENCH_FAIL_STREAM"] = "1"
        try:
            s = bare_stream()
            s.audio = None
            hg.DeepgramLive.run(s)
            self.assertIsInstance(s.error, ConnectionError)
            self.assertTrue(s.last.is_set())
        finally:
            del os.environ["HANDY_BENCH_FAIL_STREAM"]


class TestSplice(unittest.TestCase):
    def test_adds_words_heard_after_the_snapshot(self):
        got = hg.splice("Запусти рич анализ по", ("Запусти reach analyze по", "x+clean:m"), "Запусти рич анализ по запросу наушники.")
        self.assertEqual(got, "Запусти reach analyze по запросу наушники.")

    def test_revised_last_word_is_not_doubled(self):
        got = hg.splice("один два три четы", ("Один, два, три, четы.", "x+clean:m"), "один два три четыре пять")
        self.assertEqual(got, "Один, два, три, четы. Пять.")

    def test_rewritten_phrase_or_uncleaned_snapshot_is_refused(self):
        self.assertIsNone(hg.splice("совсем другое тут было", ("x", "y+clean:m"), "ничего общего с этим"))
        self.assertIsNone(hg.splice("раз два", ("раз два", "deepgram-live"), "раз два три"))


class TestSession(Base):
    def test_chunks_cleaned_during_speech_with_other_socket(self):
        s = self.session()
        main, multi = FakeLive.instances
        multi.on_message(results("ein zwei drei vier fünf sechs sieben acht", 0.0, 4.0))
        main.on_message(results("раз два три четыре пять шесть семь восемь.", 0.0, 4.0, speech_final=True))
        main.on_message(results("коротко.", 4.0, 1.0, speech_final=True))   # < 8 words: waits for more
        self.assertEqual(len(s.chunks), 1)
        FakeLive.last_phrase = results("хвост", 5.0, 0.5, from_finalize=True)
        multi.on_message(results("tail", 4.0, 1.5, from_finalize=True))
        text = s.finish()
        self.assertEqual(text, "РАЗ ДВА ТРИ ЧЕТЫРЕ ПЯТЬ ШЕСТЬ СЕМЬ ВОСЕМЬ. КОРОТКО. ХВОСТ.")
        # chunks are cleaned in threads: order of self.cleaned is not fixed
        alts = sorted(c[1] for c in self.cleaned[:2])
        self.assertEqual(alts, [["ein zwei drei vier fünf sechs sieben acht."], ["tail."]])  # the tail takes every later word of multi
        self.assertFalse(s.fallback)
        self.assertIn("live:deepgram", s.source)

    def test_local_gigaam_goes_last_in_merge(self):
        self.cfg["stream_local"] = "giga"
        saved = hg.local_asr
        hg.local_asr = lambda wav, model, timeout=300: "раз два три четыре пять шесть семь восемь"
        try:
            s = self.session()
            main, multi = FakeLive.instances
            multi.on_message(results("ein zwei drei vier fünf sechs sieben acht", 0.0, 4.0))
            main.on_message(results("раз два три четыре пять шесть семь восемь.", 0.0, 4.0, speech_final=True))
            s.chunks[0][1].result(timeout=5)
            alt = [a for t, a in self.cleaned if t.lower().startswith("раз")][-1]
            self.assertEqual(alt, ["ein zwei drei vier fünf sechs sieben acht.", "Раз два три четыре пять шесть семь восемь."])
        finally:
            hg.local_asr = saved

    def test_speculative_cleanup_covers_the_tail(self):
        def clean_once(cfg, text, context, source, app="", alt=None, **kw):
            if self.cleaned:
                time.sleep(3)                               # the real tail cleanup is too late
            self.cleaned.append(text)
            return text.upper(), source + "+clean:fake"
        hg.clean = clean_once
        s = self.session()
        main = FakeLive.instances[0]
        main.on_message(results("раз два три четыре пять шесть семь восемь", 0.0, 3.0, final=False))
        time.sleep(0.1)
        FakeLive.last_phrase = results("раз два три четыре пять шесть семь восемь девять", 0.0, 3.5, from_finalize=True)
        self.assertEqual(s.finish(), "РАЗ ДВА ТРИ ЧЕТЫРЕ ПЯТЬ ШЕСТЬ СЕМЬ ВОСЕМЬ. Девять.")
        self.assertIn("spec", s.source)

    def test_slow_cleanup_gives_raw_text_in_time(self):
        hg.clean = lambda *a, **kw: (time.sleep(3), ("never", "x"))[1]
        s = self.session()
        FakeLive.last_phrase = results("медленная чистка тут", 0.0, 2.0, from_finalize=True)
        t = time.time()
        text = s.finish()
        self.assertLess(time.time() - t, 1.0)
        self.assertEqual(text, "Медленная чистка тут.")  # clean_fast() of the raw phrase
        self.assertIn("late", s.source)

    def test_socket_error_falls_back_to_old_path(self):
        FakeLive.fail = ConnectionError("down")
        hg.transcribe_long = lambda cfg, wav, context, handy: ("старый путь", "faithful:x", [])
        s = self.session()
        s.feed(b"\0\0" * 1600)
        self.assertEqual(s.finish(), "СТАРЫЙ ПУТЬ")
        self.assertTrue(s.fallback)

    def test_no_last_phrase_times_out_to_old_path(self):
        hg.transcribe_long = lambda cfg, wav, context, handy: ("из файла", "faithful:x", [])
        s = self.session()                                    # last_phrase None: Deepgram never answers
        t = time.time()
        self.assertEqual(s.finish(), "ИЗ ФАЙЛА")
        self.assertGreaterEqual(time.time() - t, 0.3)
        self.assertTrue(s.fallback)

    def test_no_fallback_returns_none(self):
        FakeLive.fail = ConnectionError("down")
        s = hg.live_session(self.cfg, context="", fallback=False)
        self.assertIsNone(s.finish())


class TestDaemon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hs = importlib.machinery.SourceFileLoader("hs_test", str(SRC / "handy-stream")).load_module()

    def test_sibling_and_private_defaults(self):
        self.assertEqual(Path(self.hs.HG.__file__).resolve(), SRC / "handy-gemini")
        self.assertFalse(self.hs.HG.DEFAULTS["clean_screen"])

    def test_cli_selection(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(hg, "HOME", Path(tmp)), mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(hg.handy_binary(), "/Applications/Handy.app/Contents/MacOS/handy")
            cli = Path(tmp) / "Applications/HandyCLI.app/Contents/MacOS/handy"
            cli.parent.mkdir(parents=True)
            cli.touch()
            cli.chmod(0o700)
            self.assertEqual(hg.handy_binary(), str(cli))
            with mock.patch.dict("os.environ", HANDY_BIN="custom"):
                self.assertEqual(hg.handy_binary(), "custom")

    def test_log_replacement_and_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "handy.log"
            log.write_text("stale event\n")
            stream = self.hs.follow(log)
            self.addCleanup(stream.close)
            self.assertIsNone(next(stream))
            log.rename(log.with_suffix(".old"))
            self.assertIsNone(next(stream))
            log.write_text("longer replacement event\n")
            self.assertEqual(next(stream), "longer replacement event\n")
            log.write_text("new\n")
            self.assertEqual(next(stream), "new\n")

    def test_missing_log_on_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "missing.log"
            stream = self.hs.follow(log)
            self.addCleanup(stream.close)
            self.assertIsNone(next(stream))
            log.write_text("first\n")
            self.assertEqual(next(stream), "first\n")

    def test_cancel_and_idle_timeout_revoke_paste(self):
        hs = self.hs
        for line, age in [("Initiating operation cancellation", 0), (None, 901)]:
            s = types.SimpleNamespace(stopped=None, taken=False, gave_up=False, lock=threading.Lock(),
                                      t0=time.time()-age, stop=mock.Mock())
            with mock.patch.object(hs, "session", s), mock.patch.object(hs, "follow", return_value=[line]):
                hs.watch()
                s.stop.assert_called_once()
                self.assertTrue(s.gave_up)
                self.assertEqual(hs.take(0), {})

    def test_mic_problem(self):
        import array
        mp = self.hs.mic_problem
        self.assertEqual(mp(array.array("h", [5] * 32000), 1.0), "")                 # too early to judge
        self.assertIn("denied", mp(array.array("h", [0] * 32000), 2.0))
        self.assertIn("throttled", mp(array.array("h", [5] * 8000), 2.0))
        self.assertEqual(mp(array.array("h", [5] * 32000), 2.0), "")

    def test_warm_session_reused_once_and_dropped_when_old_or_dead(self):
        hs, made = self.hs, []
        fresh = lambda fallback: made.append(1) or types.SimpleNamespace(main=types.SimpleNamespace(error=None), close=lambda: None)
        saved = getattr(hs.HG, "live_session", None)
        hs.HG.live_session = fresh
        try:
            hs.prewarm()
            w = hs.warm[1]
            self.assertIs(hs.live_session(), w)                                       # the warm one, once
            self.assertIsNot(hs.live_session(), w)
            hs.prewarm(); hs.warm = (time.time() - hs.WARM_SEC - 1, hs.warm[1])
            self.assertIsNot(hs.live_session(), w)                                    # too old
            hs.prewarm(); hs.warm[1].main.error = ConnectionError()
            self.assertIsNone(hs.live_session().main.error)                           # dead socket: a new one
        finally:
            hs.HG.live_session, hs.warm = saved, None

    def test_take_once(self):
        s = types.SimpleNamespace(stopped=time.time(), taken=False, done=threading.Event(),
                                  result={"text": "x", "pasted": True}, lock=threading.Lock(), gave_up=False)
        s.done.set()
        self.hs.session = s
        self.assertEqual(self.hs.take(0.1)["text"], "x")
        self.assertEqual(self.hs.take(0.1), {})                                       # never the same text twice
        self.hs.session = types.SimpleNamespace(stopped=None, taken=False, done=threading.Event(),
                                                lock=threading.Lock(), gave_up=False)
        self.assertEqual(self.hs.take(0.1), {})                                       # still recording
        self.assertTrue(self.hs.session.gave_up)                  # so its late finish() must not paste a second copy


if __name__ == "__main__":
    unittest.main()
