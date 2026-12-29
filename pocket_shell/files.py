"""Text files as part of a message. No GTK in this module."""

import os
import re
from pathlib import Path

# About 2000 tokens of Ukrainian text: half of what the model can hold, and it needs
# 20 s to read them.
LIMIT = 6000
# A file in a message, as made by as_message()
BLOCK = re.compile(r"^(`{3,})\n(.*?\n)\1$\n?", re.MULTILINE | re.DOTALL)


def listing(folder):
    """Folders first, then files, without hidden ones: (path, is_folder, size)."""
    found = []
    with os.scandir(folder) as entries:
        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                is_folder = entry.is_dir()
                found.append((Path(entry.path), is_folder, 0 if is_folder else entry.stat().st_size))
            except OSError:
                continue            # for example a link that leads nowhere
    return sorted(found, key=lambda entry: (not entry[1], entry[0].name.lower()))


def read_text(path, limit=LIMIT):
    """The text of a file and whether it was cut. Raises ValueError if it is not text."""
    with open(path, "rb") as file:
        data = file.read(4 * limit + 4)
    if b"\0" in data:
        raise ValueError("not a text file")
    whole = len(data) <= 4 * limit
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        if whole or error.start < len(data) - 4:
            raise ValueError("not a UTF-8 text file") from None
        text = data[:error.start].decode("utf-8-sig")       # the last letter was cut in two
    text = text.replace("\r\n", "\n")
    if len(text) <= limit:
        return text, not whole
    text = text[:limit]
    end = text.rfind("\n") + 1
    return text[:end] if end > limit // 2 else text, True


def as_message(name, text, cut=False):
    """The text between lines of backticks, more of them than the text has in a row."""
    longest = max(map(len, re.findall("`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"File {name}{', only its beginning' if cut else ''}:\n{fence}\n{text.rstrip()}\n{fence}\n"


def size_words(size):
    if size < 1024:
        return f"{size} B"
    return f"{size / 1024:.0f} KB" if size < 1024 ** 2 else f"{size / 1024 ** 2:.0f} MB"
