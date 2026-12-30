import re
import unittest
from pathlib import Path

from pocket_shell.keys import KEYS


class KeysTest(unittest.TestCase):
    def test_the_page_and_the_document_have_the_same_shortcuts(self):
        document = (Path(__file__).parent.parent / "docs" / "KEYBINDINGS.md").read_text(encoding="utf-8")
        section = document.split("## Pocket Shell\n")[1].split("\n## ")[0]
        shown = " ".join(key for _heading, keys in KEYS for key, _action in keys)
        shortcut = r"Ctrl\+[A-Z↑↓]"
        # Ctrl+K opens the page; its title names the key.
        self.assertEqual(set(re.findall(shortcut, shown)) | {"Ctrl+K"}, set(re.findall(shortcut, section)))


if __name__ == "__main__":
    unittest.main()
