import os
import tempfile
import unittest
from pathlib import Path

from pocket_shell.store import Conversation, Settings, conversations


class StoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "conversations"

    def test_a_conversation_comes_back(self):
        saved = Conversation.new(self.folder)
        self.assertFalse(saved.path.exists())
        saved.add("user", "Привіт\nдва рядки")
        saved.add("model", "Вітаю", model="Gemma", stopped=True)
        found, = conversations(self.folder)
        self.assertEqual(found.messages, saved.messages)
        self.assertEqual(found.title(), "Привіт два рядки")
        self.assertEqual(found.history(), [{"role": "user", "content": "Привіт\nдва рядки"},
                                           {"role": "model", "content": "Вітаю"}])
        self.assertEqual(os.stat(self.folder).st_mode & 0o077, 0)

    def test_the_latest_is_first_and_names_do_not_collide(self):
        first, second = Conversation.new(self.folder), None
        first.add("user", "one")
        second = Conversation.new(self.folder)
        second.add("user", "two")
        self.assertNotEqual(first.path, second.path)
        first.messages[0]["time"] = 5
        first.path.write_text(first._line(first.messages[0]))
        self.assertEqual([c.title() for c in conversations(self.folder)], ["two", "one"])

    def test_damaged_files_do_not_hide_the_others(self):
        good = Conversation.new(self.folder)
        good.add("user", "question")
        with open(good.path, "a") as file:
            file.write('{"role": "model", "te')
        (self.folder / "empty.jsonl").write_text("")
        (self.folder / "strange.jsonl").write_text('[1]\n{"role": "x", "text": 5}\n')
        found, = conversations(self.folder)
        self.assertEqual(len(found.messages), 1)

    def test_a_question_without_an_answer_is_not_sent_to_the_model(self):
        saved = Conversation.new(self.folder)
        for role, text in (("user", "lost"), ("user", "asked"), ("model", "answer"), ("user", "last")):
            saved.add(role, text)
        self.assertEqual([m["content"] for m in saved.history()], ["asked", "answer"])

    def test_a_refused_message_is_taken_back(self):
        saved = Conversation.new(self.folder)
        saved.add("user", "a")
        saved.add("user", "too long")
        saved.drop_last()
        self.assertEqual(len(Conversation.read(saved.path).messages), 1)
        saved.drop_last()
        self.assertFalse(saved.path.exists())

    def test_no_folder_means_no_conversations(self):
        self.assertEqual(conversations(self.folder), [])

    def test_settings(self):
        path = self.folder / "settings.json"
        settings = Settings(path, voice="natalia", read_aloud=True)
        settings.save(voice="anatol", read_aloud=False)
        self.assertEqual(Settings(path, voice="natalia", read_aloud=True), {"voice": "anatol", "read_aloud": False})
        path.write_text('{"voice": 5, "other": 1}')
        self.assertEqual(Settings(path, voice="natalia"), {"voice": "natalia"})
        path.write_text("broken")
        self.assertEqual(Settings(path, voice="natalia"), {"voice": "natalia"})


if __name__ == "__main__":
    unittest.main()
