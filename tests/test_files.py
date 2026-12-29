import tempfile
import unittest
from pathlib import Path

from pocket_shell.files import BLOCK, as_message, listing, read_text, size_words


class FilesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def file(self, data, name="a.txt"):
        path = self.folder / name
        path.write_bytes(data)
        return path

    def test_folders_come_first_and_hidden_files_are_left_out(self):
        for name in ("b.txt", "A.txt", ".hidden"):
            self.file(b"12", name)
        (self.folder / "z").mkdir()
        (self.folder / "broken").symlink_to("nowhere")
        self.assertEqual([(path.name, *rest) for path, *rest in listing(self.folder)],
                         [("z", True, 0), ("A.txt", False, 2), ("b.txt", False, 2)])

    def test_text(self):
        self.assertEqual(read_text(self.file("\ufeffрядок\r\nдва".encode())), ("рядок\nдва", False))
        self.assertEqual(read_text(self.file(b"")), ("", False))

    def test_a_long_text_ends_with_a_whole_line(self):
        self.assertEqual(read_text(self.file(b"12345678\n" * 10), 40), ("12345678\n" * 4, True))
        self.assertEqual(read_text(self.file("ї".encode() * 500), 40), ("ї" * 40, True))
        # four bytes a letter, and the last one is cut in two
        self.assertEqual(read_text(self.file(b"a" + "𝄞".encode() * 100), 40), ("a" + "𝄞" * 39, True))

    def test_other_files_are_refused(self):
        for data in (b"\x89PNG\0\0", "привіт".encode("cp1251")):
            with self.assertRaises(ValueError):
                read_text(self.file(data))

    def test_the_text_can_be_found_in_the_message(self):
        for text in ("a\nb\n", "```\ncode\n```\n", "x"):
            message = "Look:\n" + as_message("n.md", text) + "What is it?"
            block, = BLOCK.finditer(message)
            self.assertEqual(block[2].rstrip(), text.rstrip())
            self.assertEqual(message[block.end():], "What is it?")
        self.assertTrue(as_message("n", "a", cut=True).startswith("File n, only its beginning:\n"))

    def test_sizes(self):
        self.assertEqual([size_words(n) for n in (5, 2048, 3 << 20)], ["5 B", "2 KB", "3 MB"])


if __name__ == "__main__":
    unittest.main()
