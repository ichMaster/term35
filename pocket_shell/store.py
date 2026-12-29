"""Conversations and settings on disk. No GTK in this module.

A conversation is a file of JSON lines, one message per line:
  {"role": "user", "text": "...", "time": 1798558034}
  {"role": "model", "text": "...", "time": 1798558060, "model": "Gemma 4 E2B", "stopped": true}
Lines are added at once, so closing the window or losing power costs at most the
answer that is being written.
"""

import json
import os
import time
from pathlib import Path

DATA = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "pocket-shell/conversations"
SETTINGS = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "pocket-shell/settings.json"
TITLE_LENGTH = 80


class Conversation:
    def __init__(self, path, messages=()):
        self.path = path
        self.messages = list(messages)

    @classmethod
    def new(cls, folder=DATA):
        """The file appears with the first message."""
        name = time.strftime("%Y-%m-%d-%H%M%S")
        path, number = folder / f"{name}.jsonl", 1
        while path.exists():
            number += 1
            path = folder / f"{name}-{number}.jsonl"
        return cls(path)

    @classmethod
    def read(cls, path):
        messages = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                message = json.loads(line)
                if message["role"] in ("user", "model") and isinstance(message["text"], str):
                    messages.append(message)
            except (ValueError, KeyError, TypeError):
                continue            # a line cut off by a power loss
        return cls(path, messages)

    def add(self, role, text, **details):
        self.messages.append({"role": role, "text": text, "time": int(time.time()), **details})
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(self.path, "a", encoding="utf-8") as file:
            file.write(self._line(self.messages[-1]))

    def drop_last(self):
        """Take back a message that the model did not accept."""
        self.messages.pop()
        if self.messages:
            self.path.write_text("".join(map(self._line, self.messages)), encoding="utf-8")
        else:
            self.path.unlink(missing_ok=True)

    @staticmethod
    def _line(message):
        return json.dumps(message, ensure_ascii=False) + "\n"

    def history(self):
        """For the model: only questions that have an answer."""
        pairs = zip(self.messages, self.messages[1:])
        return [{"role": message["role"], "content": message["text"]}
                for question, answer in pairs if (question["role"], answer["role"]) == ("user", "model")
                for message in (question, answer)]

    def title(self):
        text = next((message["text"] for message in self.messages if message["role"] == "user"), "")
        return " ".join(text[:4 * TITLE_LENGTH].split())[:TITLE_LENGTH]

    def changed(self):
        return self.messages[-1].get("time", 0)


def conversations(folder=DATA):
    """All saved conversations, the latest first."""
    found = []
    for path in folder.glob("*.jsonl"):
        try:
            conversation = Conversation.read(path)
        except OSError:
            continue
        if conversation.messages:
            found.append(conversation)
    return sorted(found, key=Conversation.changed, reverse=True)


class Settings(dict):
    def __init__(self, path=SETTINGS, **defaults):
        super().__init__(defaults)
        self.path = path
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            saved = {}
        if isinstance(saved, dict):
            self.update({name: value for name, value in saved.items()
                         if name in defaults and type(value) is type(defaults[name])})

    def save(self, **changes):
        self.update(changes)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        except OSError:
            pass                    # the change then lasts until the window is closed
