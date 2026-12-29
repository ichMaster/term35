import queue
import sys
import unittest
from pathlib import Path

from pocket_shell.backend import WorkerBackend

FAKE = [sys.executable, str(Path(__file__).with_name("fake_worker.py"))]


class WorkerBackendTest(unittest.TestCase):
    def setUp(self):
        self.events = queue.Queue()
        self.backend = WorkerBackend(FAKE, "fake")
        self.backend.start(lambda kind, data: self.events.put((kind, data)))
        self.addCleanup(self.backend.close)
        self.assertEqual(self.next(), ("ready", {"model": "fake", "limit": 100}))

    def next(self):
        return self.events.get(timeout=5)

    def answer(self):
        text = ""
        while True:
            kind, data = self.next()
            if kind != "text":
                return text, kind, data
            text += data["text"]

    def test_answer_arrives_in_pieces_and_keeps_ukrainian_text(self):
        self.backend.send("Привіт, їжак і ґанок")
        text, kind, data = self.answer()
        self.assertEqual((text, kind, data["stopped"]), ("Привіт, їжак і ґанок ", "done", False))

    def test_newlines_in_a_message_do_not_split_the_command(self):
        self.backend.send("one\ntwo")
        self.assertEqual(self.answer()[0], "one two ")

    def test_stop_ends_the_answer_and_the_next_one_works(self):
        self.backend.send("word " * 200)
        self.assertEqual(self.next()[0], "text")
        self.backend.stop()
        text, kind, data = self.answer()
        self.assertEqual((kind, data["stopped"]), ("done", True))
        self.assertLess(len(text), 500)
        self.backend.send("again")
        self.assertEqual(self.answer()[0], "again ")

    def test_recording_comes_back_as_text(self):
        self.backend.transcribe(Path("/tmp/запис.wav"), "Ukrainian")
        self.assertEqual(self.next(), ("transcript", {"text": "Ukrainian: /tmp/запис.wav", "stopped": False}))

    def test_crash_is_reported_and_later_calls_are_harmless(self):
        self.backend.send("crash")
        kind, data = self.next()
        self.assertEqual(kind, "closed")
        self.assertIn("3", data["message"])
        self.backend.send("x")
        self.backend.stop()

    def test_close_ends_the_process_without_an_event(self):
        self.backend.close()
        self.assertIsNotNone(self.backend._process.returncode)
        self.assertTrue(self.events.empty())


if __name__ == "__main__":
    unittest.main()
