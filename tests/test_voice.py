"""Recording and speech with stand-ins for pw-record, RHVoice-test and pw-play."""

import os
import queue
import tempfile
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

from voice_demo import audio
from voice_demo.audio import Recorder, Speaker, has_microphone, speakable, split_sentences

PROGRAMS = {
    "pw-record": "import sys,time\nwhile 1: sys.stdout.buffer.write(b'\\x00\\x10'*1600); sys.stdout.flush(); time.sleep(.01)",
    # -p VOICE -o FILE, the text comes on stdin
    "RHVoice-test": "import sys\ntext=sys.stdin.read()\nif 'fail' in text: sys.exit('no such voice')\n"
                    "open(sys.argv[4],'w').write(text)",
    "wpctl": "import os; print('  * media.class = \"' + os.environ['SOURCE_CLASS'] + '\"')",
    "pw-play": "import sys,time\nif 'silence' in sys.argv[1]: time.sleep(30)\ntext=open(sys.argv[1]).read()\ntime.sleep(30 if 'long' in text else 0)\n"
               "open(sys.argv[1]+'.said','a').write(text+'|')",
}


class SentenceTest(unittest.TestCase):
    def test_only_complete_sentences_are_taken(self):
        self.assertEqual(split_sentences("Привіт! Зараз 9.30. Далі"), (["Привіт!", "Зараз 9.30."], "Далі"))
        self.assertEqual(split_sentences("Немає кінця"), ([], "Немає кінця"))
        self.assertEqual(split_sentences("Рядок\n\nДругий. "), (["Рядок", "Другий."], ""))

    def test_markdown_signs_are_not_read(self):
        self.assertEqual(speakable("**Так**, `це` _він_"), "Так, це він")


class AudioTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name, code in PROGRAMS.items():
            path = self.folder / name
            path.write_text("#!/usr/bin/env python3\n" + code)
            path.chmod(0o755)
        path = mock.patch.dict(os.environ, PATH=f"{self.folder}:{os.environ['PATH']}")
        path.start()
        self.addCleanup(path.stop)
        self.events = queue.Queue()

    def speaker(self, wake=0):
        seconds = mock.patch.object(audio, "WAKE_SECONDS", wake)
        seconds.start()
        self.addCleanup(seconds.stop)
        speaker = Speaker(self.folder, "natalia", lambda *event: self.events.put(event))
        self.addCleanup(speaker.rest)
        return speaker

    def test_loudspeaker_output_is_not_a_microphone(self):
        for kind, expected in (("Audio/Sink", False), ("Audio/Source", True), ("Audio/Source/Virtual", True)):
            with mock.patch.dict(os.environ, SOURCE_CLASS=kind):
                self.assertEqual(has_microphone(), expected, kind)

    def test_recording_is_a_wav_for_the_model(self):
        blocks = queue.Queue()
        recorder = Recorder(lambda: blocks.put(1))
        for _ in range(3):
            blocks.get(timeout=5)
        recorder.finish(self.folder / "r.wav")
        self.assertEqual((recorder.level, recorder.peak), (4096, 4096))
        with wave.open(str(self.folder / "r.wav")) as file:
            self.assertEqual((file.getnchannels(), file.getsampwidth(), file.getframerate()), (1, 2, 16000))
            self.assertGreaterEqual(file.getnframes(), 4800)

    def test_sentences_are_spoken_in_order(self):
        speaker = self.speaker()
        for text in ("Один.", "***", "Два."):
            speaker.say(text)
        self.assertEqual([self.events.get(timeout=5) for _ in range(3)],
                         [("speaking", "Один."), ("speaking", "Два."), ("silent", "")])
        self.assertEqual((self.folder / "speech.wav.said").read_text(), "Один.|Два.|")

    def test_silence_plays_before_the_first_word_only(self):
        speaker = self.speaker(wake=0.6)
        start = time.monotonic()
        speaker.say("Один.")
        silence = speaker.silence
        self.events.get(timeout=5)
        self.assertGreaterEqual(time.monotonic() - start, 0.6)
        self.assertIsNone(silence.poll())
        self.events.get(timeout=5)
        start = time.monotonic()
        speaker.say("Два.")
        self.events.get(timeout=5)
        self.assertLess(time.monotonic() - start, 0.5)
        self.assertIs(speaker.silence, silence)
        speaker.rest()
        self.assertIsNotNone(silence.poll())

    def test_stop_ends_the_sentence_and_skips_the_rest(self):
        speaker = self.speaker()
        speaker.say("long")
        speaker.say("next")
        self.assertEqual(self.events.get(timeout=5), ("speaking", "long"))
        start = time.monotonic()
        speaker.stop()
        self.assertEqual(self.events.get(timeout=5), ("silent", ""))
        self.assertLess(time.monotonic() - start, 3)
        speaker.say("again")
        self.assertEqual(self.events.get(timeout=5), ("speaking", "again"))

    def test_a_failing_program_is_reported(self):
        self.speaker().say("fail")
        self.assertEqual(self.events.get(timeout=5), ("problem", "RHVoice-test: no such voice"))
        self.assertEqual(self.events.get(timeout=5), ("silent", ""))


if __name__ == "__main__":
    unittest.main()
