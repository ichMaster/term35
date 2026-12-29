"""The model process with a stand-in for the litert_lm library."""

import io
import json
import sys
import threading
import types
import unittest
from unittest import mock

from pocket_shell import gemma_worker
from pocket_shell.gemma_worker import Worker


class Conversation:
    """Answers with the number of messages it knows. Like LiteRT-LM 0.21, it stays
    silent for ever once it was cancelled. A word is a token."""

    def __init__(self, messages=(), **_options):
        self.messages = list(messages)
        self.cancelled = threading.Event()
        self.token_count = 0

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def send_message(self, _message):
        pass

    def send_message_stream(self, message):
        self.messages.append(message)
        if self.cancelled.is_set():
            return
        if message == "broken":
            raise RuntimeError("no answer")
        self.token_count = sum(len(str(m["content"] if isinstance(m, dict) else m).split()) for m in self.messages)
        yield f"{len(self.messages)} messages"
        if message == "long":
            self.cancelled.wait(5)

    def cancel_process(self):
        self.cancelled.set()


LIBRARY = types.SimpleNamespace(
    set_min_log_severity=lambda _level: None, LogSeverity=types.SimpleNamespace(ERROR=0),
    Backend=types.SimpleNamespace(CPU=lambda **_: None), ThinkingConfig=lambda **_: None,
    SamplerConfig=lambda **_: None,
    Engine=lambda *_, **__: types.SimpleNamespace(create_conversation=Conversation, tokenize=str.split))


class WorkerTest(unittest.TestCase):
    def setUp(self):
        with mock.patch.dict(sys.modules, litert_lm=LIBRARY):
            self.out = io.StringIO()
            self.worker = Worker("model", self.out, system="be brief", audio=True)

    def ask(self, text, stop=False):
        start = len(self.out.getvalue())
        self.worker.send(text)
        while stop and '"text"' not in self.out.getvalue()[start:]:
            pass
        if stop:
            self.worker.stop()
        self.worker.answer.join(5)
        return [json.loads(line) for line in self.out.getvalue()[start:].splitlines()]

    def test_the_conversation_goes_on_after_a_stop(self):
        self.assertEqual(self.ask("long", stop=True)[-1],
                         {"event": "done", "stopped": True, "tokens": 3, "cut": False})
        # system, "long", its partial answer, and the new question
        self.assertEqual(self.ask("next"), [{"event": "text", "text": "4 messages"},
                                            {"event": "done", "stopped": False, "tokens": 6, "cut": False}])

    def test_a_command_right_after_the_last_event_is_accepted(self):
        reported = threading.Event()

        class SlowPipe(io.StringIO):
            def write(self, line):
                super().write(line)
                if '"transcript"' in line:
                    reported.set()
                    threading.Event().wait(0.2)     # the thread of the answer still runs

        self.worker.out = SlowPipe()
        self.worker.transcribe("/r.wav", "Ukrainian")
        reported.wait(5)
        self.worker.transcribe("/r.wav", "Ukrainian")
        self.worker.answer.join(5)
        self.assertNotIn("error", self.worker.out.getvalue())
        self.assertEqual(self.worker.out.getvalue().count("transcript"), 2)

    def test_a_new_conversation_forgets_the_history(self):
        self.ask("long", stop=True)
        self.worker.new()
        self.assertEqual(self.ask("next")[0]["text"], "2 messages")

    def pairs(self, count, words):
        return [{"role": role, "content": f"{n} " + "w " * (words - 1)}
                for n in range(count) for role in ("user", "model")]

    def test_an_earlier_conversation_goes_on(self):
        self.worker.new(self.pairs(2, 5))
        self.assertEqual(self.ask("next")[0]["text"], "6 messages")

    def test_the_oldest_messages_are_left_out_when_the_context_is_full(self):
        self.worker.new(self.pairs(10, 200))
        events = self.ask("next")
        self.assertEqual(events[0], {"event": "forgot", "messages": 6})
        # system, 14 of 20 messages, and the new question
        self.assertEqual(events[1]["text"], "16 messages")
        self.assertEqual(self.worker.history[0]["content"][0], "3")

    def test_a_full_chat_is_cut_to_half_so_that_this_happens_rarely(self):
        self.worker.new(self.pairs(7, 200))
        self.assertEqual(self.ask("next")[0]["event"], "text")
        self.assertEqual(self.ask("w " * 500)[0], {"event": "forgot", "messages": 6})
        self.assertEqual(self.ask("next")[0]["event"], "text")

    def test_a_message_that_cannot_fit_is_refused(self):
        self.ask("first")
        event, = self.ask("w " * 3400)
        self.assertEqual((event["event"], event["too_long"]), ("error", True))
        self.assertIn("3408 tokens, 3286 fit", event["message"])
        self.assertEqual(self.ask("next")[0]["text"], "3 messages")

    def test_an_answer_cut_by_the_end_of_the_context_is_marked(self):
        self.worker.chat = chat = self.worker.conversation()

        def answer(_message):
            chat.token_count = gemma_worker.CONTEXT_TOKENS
            yield "half"

        chat.send_message_stream = answer
        self.assertTrue(self.ask("next")[-1]["cut"])

    def test_after_an_error_the_conversation_goes_on(self):
        self.ask("first")
        self.assertEqual(self.ask("broken")[-1], {"event": "error", "message": "RuntimeError: no answer"})
        self.assertEqual(self.ask("next")[0]["text"], "4 messages")

    def test_recording_is_recognised_outside_the_chat(self):
        self.worker.transcribe("/r.wav", "Ukrainian")
        self.worker.answer.join(5)
        self.assertIn('{"event": "transcript", "stopped": false, "text": "1 messages"}', self.out.getvalue())
        self.assertEqual(self.ask("next")[0]["text"], "2 messages")


if __name__ == "__main__":
    unittest.main()
