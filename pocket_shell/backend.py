"""Connection between the window and a language model.

The window knows only the Backend class below. A second model (Claude through
the Agent SDK) is added by writing another subclass; the window stays the same.
This module does not import GTK, so it can be tested without a display.
"""

import json
import os
import subprocess
import threading
from pathlib import Path


class Backend:
    """One conversation with one model.

    Events are passed to on_event(kind, data), called from another thread:
      ready   the model can answer; data: model, limit (context size in tokens)
      text    a piece of the answer; data: text
      done    the answer is complete; data: stopped, tokens (context used),
              cut (the context was full before the answer was complete)
      forgot  the conversation became too long and the model no longer sees its
              oldest messages; data: messages (how many)
      transcript  the text of a recording; data: text, stopped
      error   the request failed, the backend still works; data: message,
              too_long (true if the message does not fit and was not accepted)
      closed  the backend ended and cannot be used any more; data: message
    """

    name = ""

    def start(self, on_event):
        raise NotImplementedError

    def send(self, text):
        raise NotImplementedError

    def transcribe(self, path, language):
        """Turn a recording (WAV, up to 30 s) into text, outside the conversation."""
        raise NotImplementedError

    def stop(self):
        """Interrupt the current answer. A done or transcript event follows."""
        raise NotImplementedError

    def new_conversation(self, history=()):
        """Forget the conversation. `history` is an earlier one to go on with:
        {"role": "user" or "model", "content": text} in turn."""
        raise NotImplementedError

    def close(self):
        raise NotImplementedError


class WorkerBackend(Backend):
    """A model that runs in its own process.

    Commands go to the process as JSON lines on stdin, events come back as JSON
    lines on stdout. The process ends when its stdin closes, so it cannot stay
    behind if the window crashes.
    """

    def __init__(self, command, name):
        self.command = command
        self.name = name
        self._process = None
        self._closing = False

    def start(self, on_event):
        self._process = subprocess.Popen(
            self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, encoding="utf-8", bufsize=1)
        threading.Thread(target=self._read, args=(on_event,), daemon=True).start()

    def _read(self, on_event):
        for line in self._process.stdout:
            try:
                data = json.loads(line)
                kind = data.pop("event")
            except (ValueError, KeyError, TypeError, AttributeError):
                continue  # not one of our events
            on_event(kind, data)
        code = self._process.wait()
        if not self._closing:
            on_event("closed", {"message": f"model process ended (code {code})"})

    def _command(self, name, **data):
        try:
            self._process.stdin.write(json.dumps({"command": name, **data}, ensure_ascii=False) + "\n")
            self._process.stdin.flush()
        except (OSError, ValueError):
            pass  # the process has ended; _read reports it

    def send(self, text):
        self._command("send", text=text)

    def transcribe(self, path, language):
        self._command("transcribe", path=str(path), language=language)

    def stop(self):
        self._command("stop")

    def new_conversation(self, history=()):
        self._command("new", history=list(history))

    def close(self):
        if self._process is None:
            return
        self._closing = True
        try:
            self._process.stdin.close()
        except OSError:
            pass
        try:
            self._process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()


def gemma(*options):
    """Gemma 4 E2B on this device, installed in ~/llm (see docs/CHANGELOG.md).
    Options go to gemma_worker.py: --audio, --system TEXT."""
    python = os.environ.get("POCKET_SHELL_PYTHON", str(Path.home() / "llm/venv/bin/python"))
    model = os.environ.get("POCKET_SHELL_MODEL", str(Path.home() / "llm/models/gemma-4-E2B-it.litertlm"))
    worker = str(Path(__file__).with_name("gemma_worker.py"))
    return WorkerBackend([python, worker, model, *options], "Gemma 4 E2B")
