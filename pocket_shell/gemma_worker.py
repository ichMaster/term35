"""Model process: runs Gemma with LiteRT-LM. Started by backend.WorkerBackend.

Runs with the Python of ~/llm/venv, not with the system Python of the window.
Commands on stdin:  send (text), stop, new (history); with --audio also transcribe (path, language)
Events on stdout:   ready, text, done, forgot, transcript, error (see backend.Backend)
"""

import argparse
import glob
import json
import os
import sys
import tempfile
import threading
import wave

CONTEXT_TOKENS = 4096
ANSWER_TOKENS = 800         # kept free for an answer; a longer one goes on while there is space
MESSAGE_TOKENS = 8          # what the chat template adds to a message, rounded up
SYSTEM = ("You are an assistant on a handheld computer with a small screen. "
          "Answer briefly, in the language of the user's message.")


def private_stdout():
    """Keep stdout for events only; library messages go to stderr."""
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    return out


class Worker:
    def __init__(self, model, out, system=SYSTEM, audio=False):
        import litert_lm
        self.lib = litert_lm
        self.out = out
        self.system = system
        self.lock = threading.Lock()
        self.current = None                 # conversation that is generating now
        self.current_lock = threading.Lock()
        self.stopping = threading.Event()
        self.answer = None                  # thread of the latest answer
        self.working = False                # it has not reported its end yet
        litert_lm.set_min_log_severity(litert_lm.LogSeverity.ERROR)
        cpu = litert_lm.Backend.CPU(thread_count=4)
        self.engine = litert_lm.Engine(
            model, backend=cpu, audio_backend=cpu if audio else None, max_num_tokens=CONTEXT_TOKENS)
        # The weights are read from the SD card only when they are first used.
        # Use them once now, so that "ready" means the next answer starts quickly.
        with self.conversation(max_output_tokens=1) as warm_up:
            warm_up.send_message("Hi")
        if audio:
            self.warm_up_audio()
        self.history = []
        self.chat = None                    # made from the history when it is needed
        self.emit("ready", model=os.path.basename(model), limit=CONTEXT_TOKENS)

    def conversation(self, history=(), **options):
        # With the settings of the library (temperature 1) Ukrainian answers had
        # invented words and letters of other alphabets.
        options.setdefault("sampler_config", self.lib.SamplerConfig(top_k=40, top_p=0.9, temperature=0.3))
        return self.engine.create_conversation(
            messages=[{"role": "system", "content": self.system}, *history],
            thinking_config=self.lib.ThinkingConfig(enable_thinking=False), **options)

    def warm_up_audio(self):
        with tempfile.NamedTemporaryFile(suffix=".wav") as file:
            with wave.open(file, "wb") as silence:
                silence.setparams((1, 2, 16000, 0, "NONE", None))
                silence.writeframes(bytes(32000))
            file.flush()
            with self.engine.create_conversation(max_output_tokens=1) as warm_up:
                warm_up.send_message(self.speech(file.name, "Ukrainian"))

    @staticmethod
    def speech(path, language):
        # Without the last sentence the model leaves out spoken requests such as
        # "tell me", as if they were meant for it.
        return {"role": "user", "content": [
            {"type": "audio", "path": path},
            {"type": "text", "text": f"Transcribe the following speech segment in {language} into {language} "
                                     "text. Only output the transcription, with no newlines. Write down "
                                     "every word until the end of the recording, including questions and "
                                     "requests; do not answer them."}]}

    def emit(self, event, **data):
        with self.lock:
            self.out.write(json.dumps({"event": event, **data}, ensure_ascii=False) + "\n")
            self.out.flush()

    def emit_last(self, event, **data):
        """The last event of an answer. The next command may come right after it."""
        self.working = False
        self.emit(event, **data)

    def run(self, work, *args):
        if self.working:
            self.emit("error", message="the previous answer is not finished")
            return
        if self.answer is not None:
            self.answer.join()
        self.working = True
        self.stopping.clear()
        self.answer = threading.Thread(target=work, args=args, daemon=True)
        self.answer.start()

    def send(self, text):
        self.run(self.generate, text)

    def transcribe(self, path, language):
        self.run(self.recognise, path, language)

    def stream(self, conversation, message, on_text):
        """Pass on the pieces of one answer. Returns the error, if there was one."""
        with self.current_lock:
            self.current = conversation
        try:
            for chunk in conversation.send_message_stream(message):
                if self.stopping.is_set():
                    conversation.cancel_process()  # then read the stream to its end
                elif str(chunk):
                    on_text(str(chunk))
        except Exception as error:  # the library reports a cancelled answer this way too
            if not self.stopping.is_set():
                return error
        finally:
            with self.current_lock:
                self.current = None
        return None

    def size(self, text):
        return len(self.engine.tokenize(text)) + MESSAGE_TOKENS

    def end_chat(self):
        if self.chat is not None:
            self.chat.__exit__(None, None, None)
            self.chat = None

    def make_room(self, text):
        """Have a chat in which the text and an answer fit. If the history is too long,
        leave out its oldest questions with their answers. Returns False if the text
        alone is too long."""
        needed = self.size(text) + ANSWER_TOKENS
        space = CONTEXT_TOKENS - self.size(self.system) - needed
        if space < 0:
            self.emit_last("error", too_long=True, message=(
                f"The message is too long for the model: {self.size(text)} tokens, "
                f"{self.size(text) + space} fit."))
            return False
        if self.chat is not None:
            if self.chat.token_count + needed <= CONTEXT_TOKENS:
                return True
            # Leave out more than necessary. Otherwise the model would have to read the
            # whole history again before each of the next answers.
            space = min(space, CONTEXT_TOKENS // 2)
        self.end_chat()
        sizes = [self.size(message["content"]) for message in self.history]
        start = 0
        while sum(sizes[start:]) > space:
            start += 2
        if start:
            self.history = self.history[start:]
            self.emit("forgot", messages=start)
        self.chat = self.conversation(self.history)
        return True

    def generate(self, text):
        if not self.make_room(text):
            return
        pieces = []

        def on_text(piece):
            pieces.append(piece)
            self.emit("text", text=piece)

        error = self.stream(self.chat, text, on_text)
        tokens = self.chat.token_count
        if pieces:
            self.history += [{"role": "user", "content": text},
                             {"role": "model", "content": "".join(pieces)}]
        if error or self.stopping.is_set():
            # LiteRT-LM 0.21: a conversation that was cancelled once gives only empty
            # answers. Continue in a new one with the same history.
            self.end_chat()
        if error:
            self.emit_last("error", message=f"{type(error).__name__}: {error}")
        else:
            # At the end of the context the library ends the answer without an error.
            self.emit_last("done", stopped=self.stopping.is_set(), tokens=tokens, cut=tokens >= CONTEXT_TOKENS)

    def recognise(self, path, language):
        # In a conversation of its own, so that the recording and the instruction do
        # not take space in the chat.
        pieces = []
        likeliest_words = self.lib.SamplerConfig(top_k=1, top_p=1.0, temperature=1.0)
        with self.engine.create_conversation(
                max_output_tokens=400, sampler_config=likeliest_words) as conversation:
            error = self.stream(conversation, self.speech(path, language), pieces.append)
        if error:
            self.emit_last("error", message=f"{type(error).__name__}: {error}")
        else:
            self.emit_last("transcript", stopped=self.stopping.is_set(), text="".join(pieces).strip())

    def stop(self):
        if self.working:
            self.stopping.set()
            with self.current_lock:
                if self.current is not None:
                    self.current.cancel_process()

    def new(self, history=()):
        self.stop()
        if self.answer is not None:
            self.answer.join()
        self.history = list(history)
        self.end_chat()


def read_ahead(model):
    """Read the main weights file in one pass, faster than page by page."""
    for path in glob.glob(glob.escape(model) + "_*[0-9].xnnpack_cache"):
        with open(path, "rb", buffering=0) as file:
            while file.read(1 << 22):
                pass


def main():
    out = private_stdout()
    options = argparse.ArgumentParser()
    options.add_argument("model")
    options.add_argument("--system", default=SYSTEM)
    options.add_argument("--audio", action="store_true")
    options = options.parse_args()
    threading.Thread(target=read_ahead, args=(options.model,), daemon=True).start()
    worker = Worker(options.model, out, options.system, options.audio)
    for line in sys.stdin:
        message = json.loads(line)
        command = message.pop("command")
        if command in ("send", "stop", "new", "transcribe"):
            getattr(worker, command)(**message)
    os._exit(0)  # the window is gone; do not wait for a running answer


if __name__ == "__main__":
    main()
