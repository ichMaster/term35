import tempfile
import unittest
from pathlib import Path
from unittest import mock

from pocket_shell import dictation
from pocket_shell.dictation import Dictation


class FakeRecorder:
    def __init__(self, on_block):
        self.on_block = on_block
        self.levels, self.peak, self.waiting, self.rest = [], 0, [], []

    def seconds(self):
        return len(self.levels) / 10

    def next_piece(self, final=False):
        return self.waiting.pop(0) if self.waiting else self.rest.pop(0) if final and self.rest else None

    def finish(self):
        self.finished = True

    def hear(self, *pieces):
        self.levels.append(900)
        self.peak = 900
        self.waiting += pieces
        self.on_block()


class DictationTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name, value in (("Recorder", FakeRecorder), ("has_microphone", lambda: True)):
            patch = mock.patch.object(dictation, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.model = mock.Mock()
        self.texts, self.ends, self.timers = [], [], []
        self.dictation = Dictation(self.model, self.folder, lambda function: function(),
                                   lambda _seconds, *call: self.timers.append(call), lambda: None,
                                   self.texts.append, self.ends.append)
        self.assertIsNone(self.dictation.start())
        self.recorder = self.dictation.recorder

    def test_pieces_are_recognised_one_after_another(self):
        self.recorder.hear(b"11", b"22")
        self.assertEqual(self.model.transcribe.call_count, 1)
        self.dictation.on_transcript("one")
        self.assertEqual(self.model.transcribe.call_count, 1)
        self.recorder.hear()
        self.assertEqual(self.model.transcribe.call_args.args[1], "Ukrainian")
        self.assertEqual(self.model.transcribe.call_count, 2)
        self.recorder.rest = [b"33"]
        self.dictation.finish()
        self.dictation.on_transcript("two")
        self.assertEqual(self.ends, [])
        self.dictation.on_transcript("three")
        self.assertEqual((self.texts, self.ends), (["one", "two", "three"], [None]))
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_cancel_waits_for_the_model_and_drops_the_text(self):
        self.recorder.hear(b"11")
        self.recorder.hear(b"22")
        self.dictation.cancel()
        self.model.stop.assert_called_once()
        self.assertEqual(self.ends, [])
        self.dictation.on_transcript("late", stopped=False)
        self.assertEqual((self.texts, self.ends), ([], [None]))
        self.assertEqual(self.model.transcribe.call_count, 1)
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_a_cancel_without_work_ends_at_once(self):
        self.dictation.cancel()
        self.assertEqual(self.ends, [None])
        self.model.stop.assert_not_called()

    def test_problems(self):
        self.dictation.finish()
        self.assertEqual(self.ends, ["The recording is silent."])
        self.dictation.start()
        function, *arguments = self.timers[-1]
        function(*arguments)
        self.assertEqual(self.ends[1:], ["The microphone gives no sound."])
        self.dictation.start()
        self.dictation.recorder.hear(b"11", b"22")
        self.dictation.on_error("broken")
        self.assertEqual(self.ends[2:], ["broken"])
        self.assertEqual(list(self.folder.iterdir()), [])

    def test_the_timer_of_an_earlier_recording_changes_nothing(self):
        self.dictation.cancel()
        self.dictation.start()
        function, *arguments = self.timers[0]
        function(*arguments)
        self.assertTrue(self.dictation.running)

    def test_the_longest_dictation_ends_by_itself(self):
        self.recorder.levels = [900] * (dictation.LIMIT_SECONDS * 10)
        self.recorder.hear()
        self.assertIsNone(self.dictation.recorder)

    def test_without_a_microphone_it_does_not_start(self):
        self.dictation.cancel()
        with mock.patch.object(dictation, "has_microphone", lambda: False):
            self.assertIn("No microphone", self.dictation.start())
        self.assertFalse(self.dictation.running)


if __name__ == "__main__":
    unittest.main()
