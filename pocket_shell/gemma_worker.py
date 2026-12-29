"""Model process: runs Gemma with LiteRT-LM. Started by backend.WorkerBackend.

Runs with the Python of ~/llm/venv, not with the system Python of the window.
Commands on stdin:  send (text), stop, new
Events on stdout:   ready, text, done, error (see backend.Backend)
"""

import glob
import json
import os
import sys
import threading

CONTEXT_TOKENS = 4096
SYSTEM = ("You are an assistant on a handheld computer with a small screen. "
          "Answer briefly, in the language of the user's message.")


def private_stdout():
    """Keep stdout for events only; library messages go to stderr."""
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    return out


class Worker:
    def __init__(self, model, out):
        import litert_lm
        self.lib = litert_lm
        self.out = out
        self.lock = threading.Lock()
        self.stopping = threading.Event()
        self.answer = None
        litert_lm.set_min_log_severity(litert_lm.LogSeverity.ERROR)
        self.engine = litert_lm.Engine(
            model, backend=litert_lm.Backend.CPU(thread_count=4), max_num_tokens=CONTEXT_TOKENS)
        # The weights are read from the SD card only when they are first used.
        # Use them once now, so that "ready" means the next answer starts quickly.
        with self.conversation(max_output_tokens=1) as warm_up:
            warm_up.send_message("Hi")
        self.chat = self.conversation()
        self.emit("ready", model=os.path.basename(model), limit=CONTEXT_TOKENS)

    def conversation(self, **options):
        return self.engine.create_conversation(
            messages=[{"role": "system", "content": SYSTEM}],
            thinking_config=self.lib.ThinkingConfig(enable_thinking=False), **options)

    def emit(self, event, **data):
        with self.lock:
            self.out.write(json.dumps({"event": event, **data}, ensure_ascii=False) + "\n")
            self.out.flush()

    def busy(self):
        return self.answer is not None and self.answer.is_alive()

    def send(self, text):
        if self.busy():
            self.emit("error", message="the previous answer is not finished")
            return
        self.stopping.clear()
        self.answer = threading.Thread(target=self.generate, args=(text,), daemon=True)
        self.answer.start()

    def generate(self, text):
        try:
            for chunk in self.chat.send_message_stream(text):
                if self.stopping.is_set():
                    self.chat.cancel_process()  # then read the stream to its end
                elif str(chunk):
                    self.emit("text", text=str(chunk))
        except Exception as error:  # the library reports a cancelled answer this way too
            if not self.stopping.is_set():
                self.emit("error", message=f"{type(error).__name__}: {error}")
                return
        self.emit("done", stopped=self.stopping.is_set(), tokens=self.chat.token_count)

    def stop(self):
        if self.busy():
            self.stopping.set()
            self.chat.cancel_process()

    def new(self):
        self.stop()
        if self.answer is not None:
            self.answer.join()
        self.chat.__exit__(None, None, None)
        self.chat = self.conversation()


def read_ahead(model):
    """Read the main weights file in one pass, faster than page by page."""
    for path in glob.glob(glob.escape(model) + "_*[0-9].xnnpack_cache"):
        with open(path, "rb", buffering=0) as file:
            while file.read(1 << 22):
                pass


def main():
    out = private_stdout()
    model = sys.argv[1]
    threading.Thread(target=read_ahead, args=(model,), daemon=True).start()
    worker = Worker(model, out)
    for line in sys.stdin:
        message = json.loads(line)
        command = message.pop("command")
        if command in ("send", "stop", "new"):
            getattr(worker, command)(**message)
    os._exit(0)  # the window is gone; do not wait for a running answer


if __name__ == "__main__":
    main()
