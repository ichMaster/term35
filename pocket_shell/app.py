"""The window (GTK 4, libadwaita): the chat, and pages that cover it."""

import subprocess
import tempfile
from pathlib import Path

import gi
from bluetooth_page import app as devices  # sets the GTK version and the renderer

gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import backend  # noqa: E402
from .audio import VOICES, Speaker  # noqa: E402
from .chat_view import ChatView  # noqa: E402
from .dictation import LANGUAGES, Dictation  # noqa: E402
from .markdown import SpokenText  # noqa: E402
from .pages import ConversationsPage, FilesPage, KeysPage, SoundPage  # noqa: E402
from .store import Conversation, Settings  # noqa: E402

APP_ID = "io.github.ichmaster.PocketShell"
CSS = devices.CSS + """
textview, textview text { background: #1c1c1c; color: #d0d0d0; font-size: 15px; }
.input, .input text { background: #2a2a2a; color: #ffffff; }
.bar { background: #2a2a2a; color: #b0b0b0; font-size: 12px; padding-left: 6px; }
.bar button { min-height: 24px; padding: 0 9px; font-size: 12px; font-weight: normal; }
.settings button { font-size: 12px; padding: 0 8px; min-height: 40px; }
.bottom button { padding: 0 12px; }
.recording { background: #8a2d2d; color: #ffffff; }
.keys { font-size: 14px; }
.keys .key { color: #ffffff; }
.keys .heading { color: #8fb8e0; font-size: 13px; }
levelbar block { min-height: 5px; border-radius: 0; }
"""
HELP = ("Enter sends, Shift+Enter starts a new line, Ctrl+C stops.\n"
        "Ctrl+T talk, Ctrl+L its language, Ctrl+R read aloud, Ctrl+B sound.\n"
        "Ctrl+N new conversation, Ctrl+O earlier ones, Ctrl+F text from a file.\n"
        "Ctrl+K or the Keys button shows all keys at any time.")
# Letters on the same key in the Ukrainian and the English layout.
SAME_KEY = dict(zip("йцукенгшщзфівапролдячсмить", "qwertyuiopasdfghjklzxcvbnm"))


def english_letter(keyval):
    """The letter for a shortcut, whichever layout is active. The key code cannot be
    used for this: the on-screen keyboard has codes of its own."""
    letter = chr(Gdk.keyval_to_unicode(keyval)).lower()
    return SAME_KEY.get(letter, letter)


class Window(Adw.ApplicationWindow):
    def __init__(self, app, model):
        super().__init__(application=app, title="Pocket Shell", default_width=512, default_height=343)
        self.model = model
        self.state = "loading"      # loading, ready, answering, listening, recognising, closed
        self.waiting = False        # a message was sent before the model was ready
        self.limit = self.tokens = 0    # context size, context used
        self.conversation = Conversation.new()
        self.answer = ""            # the one that is being written
        self.stopping = False
        self.sentences = []         # of the latest answer, for reading aloud
        self.spoken = SpokenText()
        self.send_after = False     # send the dictated text at once
        self.settings = Settings(read_aloud=True, voice=next(iter(VOICES)), dictation=LANGUAGES[0])
        if self.settings["voice"] not in VOICES:
            self.settings["voice"] = next(iter(VOICES))
        if self.settings["dictation"] not in LANGUAGES:
            self.settings["dictation"] = LANGUAGES[0]
        self.folder = tempfile.TemporaryDirectory(prefix="pocket-shell-", dir=GLib.get_user_runtime_dir())
        folder = Path(self.folder.name)
        self.speaker = Speaker(folder, self.settings["voice"],
                               lambda kind, text: GLib.idle_add(self.on_speaker, kind, text))
        self.dictation = Dictation(model, folder, GLib.idle_add, GLib.timeout_add_seconds,
                                   self.on_sound, self.insert, self.on_dictated)
        self.dictation.language = self.settings["dictation"]

        self.build()
        self.hint_timer = 0
        self.show_state()
        self.chat.note(HELP)
        self.input.grab_focus()
        model.start(lambda kind, data: GLib.idle_add(self.on_model, kind, data))

    def build(self):
        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        bar = Gtk.Box(css_classes=["bar"])
        bar.append(self.status)
        for label, action in (("New", self.new_conversation), ("Chats", lambda: self.show_page("chats")),
                              ("File", lambda: self.show_page("files")), ("Sound", lambda: self.show_page("sound")),
                              ("Keys", lambda: self.show_page("keys"))):
            bar.append(self.make_button(label, action))

        self.chat = ChatView()
        self.meter = Gtk.LevelBar(max_value=1, visible=False)
        self.input = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, hexpand=True,
                                  left_margin=6, right_margin=6, top_margin=4, bottom_margin=4,
                                  css_classes=["input"])
        self.input.get_buffer().connect("changed", lambda _buffer: GLib.timeout_add(50, self.fit_input))
        input_scroll = Gtk.ScrolledWindow(child=self.input, propagate_natural_height=True, max_content_height=90,
                                          hscrollbar_policy=Gtk.PolicyType.NEVER,
                                          vscrollbar_policy=Gtk.PolicyType.EXTERNAL)
        self.talk_button = self.make_button("Talk", self.talk)
        self.button = self.make_button("Send", self.press)
        bottom = Gtk.Box(css_classes=["bottom"])
        for part in (input_scroll, self.talk_button, self.button):
            bottom.append(part)
        chat = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for part in (bar, self.chat, self.meter, bottom):
            chat.append(part)

        self.pages = Gtk.Stack()
        self.pages.add_named(chat, "chat")
        self.others = {
            "chats": ConversationsPage(self.open_conversation, self.on_deleted, self.close_page),
            "files": FilesPage(self.insert_file, self.close_page),
            "sound": SoundPage(self.toggle_reading, self.next_voice, self.next_language, self.on_headphones,
                               self.close_page),
            "keys": KeysPage(self.close_page),
        }
        for name, page in self.others.items():
            self.pages.add_named(page, name)
        self.others["sound"].show_settings(self.settings)
        self.set_content(self.pages)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)

    @staticmethod
    def make_button(label, action):
        button = Gtk.Button(label=label, focusable=False)
        button.connect("clicked", lambda _button: action())
        return button

    # Status

    def show_state(self):
        if self.state == "listening":
            minutes, seconds = divmod(int(self.dictation.recorder.seconds()), 60)
            words = f"speak {self.dictation.language}, {minutes}:{seconds:02}"
        elif self.state == "answering" and self.stopping:
            words = "stopping"
        elif self.state == "answering":
            words = "answering, Ctrl+C stops" if self.answer else "reading the message"
        elif self.state == "ready" and self.speaker.waiting:
            words = "speaking, Ctrl+C stops"
        else:
            words = {"loading": "loading, up to a minute after power-on", "ready": "ready",
                     "recognising": "turning speech into text", "closed": "not running"}[self.state]
        parts = [self.model.name, words]
        if self.tokens:
            parts.append(f"context {100 * self.tokens // self.limit}%")
        if not self.hint_timer:
            self.status.set_label(" | ".join(parts))
        listening = self.state == "listening"
        self.meter.set_visible(listening)
        self.talk_button.set_label("Done" if listening else "Talk")
        self.talk_button.set_css_classes(["recording"] if listening else [])
        self.talk_button.set_sensitive(self.state in ("ready", "listening"))
        self.button.set_label("Stop" if self.state in ("answering", "recognising") else "Send")

    def hint(self, text):
        """Show a text in place of the state for a moment."""
        if self.hint_timer:
            GLib.source_remove(self.hint_timer)
        self.status.set_label(text)
        self.hint_timer = GLib.timeout_add_seconds(3, self.end_hint)

    def end_hint(self):
        self.hint_timer = 0
        self.show_state()
        return GLib.SOURCE_REMOVE

    def busy(self):
        if self.state in ("answering", "listening", "recognising") or self.waiting:
            self.hint("Please stop first: Ctrl+C")
            return True
        return False

    # Pages

    def show_page(self, name):
        if name == "chats" and self.busy():
            return
        try:
            self.others[name].open()
        except OSError as error:            # the folder is gone
            self.hint(f"{error.filename}: {error.strerror}")
            return
        self.pages.set_visible_child_name(name)

    def close_page(self):
        page = self.others.get(self.pages.get_visible_child_name())
        if isinstance(page, SoundPage):
            page.close()
        self.pages.set_visible_child_name("chat")
        self.input.grab_focus()

    # Conversations

    def start_conversation(self, conversation):
        self.speaker.stop()
        self.conversation = conversation
        self.model.new_conversation(conversation.history())
        self.tokens = 0
        self.sentences = []
        self.chat.clear()

    def new_conversation(self):
        if self.busy() or self.state == "closed":
            return
        self.start_conversation(Conversation.new())
        self.chat.note(HELP)
        self.show_state()
        self.input.grab_focus()

    def open_conversation(self, conversation):
        self.start_conversation(conversation)
        for message in conversation.messages:
            if message["role"] == "user":
                self.chat.question(message["text"])
                continue
            self.chat.answer(message["text"])
            self.end_answer_view(message)
            spoken = SpokenText()
            self.sentences = spoken.feed(message["text"]) + spoken.finish()
        self.show_state()
        self.close_page()

    def on_deleted(self, conversation):
        if conversation.path == self.conversation.path:
            self.new_conversation()

    # Questions and answers

    def insert(self, text):
        """At the cursor, apart from the word before it."""
        buffer = self.input.get_buffer()
        cursor = buffer.get_iter_at_mark(buffer.get_insert())
        if not cursor.starts_line():
            before = cursor.copy()
            before.backward_char()
            if not before.get_char().isspace():
                text = " " + text
        buffer.insert_at_cursor(text)

    def insert_file(self, text):
        buffer = self.input.get_buffer()
        if not buffer.get_iter_at_mark(buffer.get_insert()).starts_line():
            buffer.insert_at_cursor("\n")
        buffer.insert_at_cursor(text)
        self.close_page()

    def fit_input(self):
        """GTK 4.18 goes on scrolling by the old height after the input has grown, which
        leaves empty space below the text."""
        adjustment, height = self.input.get_vadjustment(), self.input.get_height()
        if adjustment.get_page_size() != height:
            adjustment.set_page_size(height)
            adjustment.set_value(min(adjustment.get_value(), adjustment.get_upper() - height))
        self.input.scroll_mark_onscreen(self.input.get_buffer().get_insert())
        return GLib.SOURCE_REMOVE

    def press(self):
        """The button next to the input."""
        if self.state in ("answering", "recognising"):
            self.stop()
        else:
            self.send()
        self.input.grab_focus()

    def send(self):
        if self.state == "listening":
            self.send_after = True
            self.end_dictation()
            return
        buffer = self.input.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False).strip()
        if not text or self.waiting or self.state not in ("ready", "loading"):
            return
        buffer.set_text("")
        self.speaker.stop()
        if not self.conversation.messages:
            self.chat.clear()               # the list of keys
        self.chat.question(text)
        try:
            self.conversation.add("user", text)
        except OSError as error:
            self.chat.note(f"The conversation is not saved: {error.strerror}", "error")
        self.answer = ""
        self.stopping = False
        self.sentences = []
        self.spoken = SpokenText()
        self.model.send(text)
        if self.state == "loading":
            self.waiting = True
        else:
            self.state = "answering"
            if self.settings["read_aloud"]:
                self.speaker.wake()
        self.show_state()

    def stop(self):
        """Returns False if there is nothing to stop."""
        if self.state == "answering":
            self.stopping = True
            self.model.stop()
        elif self.state in ("listening", "recognising"):
            self.send_after = False
            self.dictation.cancel()
        elif not self.speaker.waiting:
            return False
        self.speaker.stop()
        self.show_state()
        return True

    def on_model(self, kind, data):
        if kind == "ready":
            self.limit = data["limit"]
            self.state = "answering" if self.waiting else "ready"
            self.waiting = False
        elif kind == "text":
            self.answer += data["text"]
            self.chat.answer(data["text"])
            self.read(self.spoken.feed(data["text"]))
        elif kind == "forgot":
            self.chat.note(f"The conversation is long: the model no longer sees {data['messages']} "
                           "of its earlier messages.")
        elif kind == "transcript":
            self.dictation.on_transcript(data["text"], data["stopped"])
        elif kind == "done":
            self.tokens = data["tokens"]
            self.end_answer(stopped=data["stopped"], cut=data.get("cut", False))
        elif kind == "error" and self.dictation.running:
            self.dictation.on_error(data["message"])
        elif kind == "error":
            self.on_error(data)
        elif kind == "closed":
            if self.state == "answering" or self.waiting:
                self.end_answer(stopped=True)
            self.dictation.cancel()
            self.dictation.on_error(None)       # no transcript will follow
            self.chat.note(data["message"], "error")
            self.state = "closed"
        self.show_state()
        return GLib.SOURCE_REMOVE

    def end_answer(self, **details):
        """Show and save the answer, also an incomplete one."""
        details = {name: value for name, value in details.items() if value}
        self.read(self.spoken.finish())
        self.end_answer_view(details)
        if self.answer:
            try:
                self.conversation.add("model", self.answer, model=self.model.name, **details)
            except OSError as error:
                self.chat.note(f"The answer is not saved: {error.strerror}", "error")
        self.answer = ""
        self.state = "ready"
        if not self.speaker.waiting:
            self.speaker.rest()

    def end_answer_view(self, details):
        self.chat.end_answer()
        if details.get("stopped"):
            self.chat.note("stopped")
        elif details.get("cut"):
            self.chat.note("The answer ends here: the model has no more space for this conversation.")

    def on_error(self, data):
        if data.get("too_long"):
            text = self.conversation.messages[-1]["text"]
            self.conversation.drop_last()
            self.chat.take_back_question()
            self.input.get_buffer().set_text(text)
        self.end_answer(stopped=bool(self.answer))
        self.chat.note(data["message"], "error")
        if not data.get("too_long"):
            self.chat.note("If this repeats, Ctrl+N starts a new conversation.")

    # Reading aloud

    def read(self, sentences):
        self.sentences += sentences
        if self.settings["read_aloud"] and not self.stopping:
            for sentence in sentences:
                self.speaker.say(sentence)

    def toggle_reading(self):
        """On: read the latest answer from its beginning, and the next ones."""
        self.settings.save(read_aloud=not self.settings["read_aloud"])
        self.speaker.stop()
        if self.settings["read_aloud"] and not self.stopping:
            for sentence in self.sentences:
                self.speaker.say(sentence)
        self.others["sound"].show_settings(self.settings)
        self.hint(f"Read aloud: {'on' if self.settings['read_aloud'] else 'off'}")

    def next_voice(self):
        """Take the next voice, remember it, and let it introduce itself."""
        names = list(VOICES)
        voice = names[(names.index(self.settings["voice"]) + 1) % len(names)]
        self.settings.save(voice=voice)
        self.speaker.voice = voice
        self.others["sound"].show_settings(self.settings)
        self.hint(f"Voice: {voice.capitalize()}")
        if self.state in ("loading", "ready"):
            self.speaker.stop()
            self.speaker.say(VOICES[voice])

    def on_speaker(self, kind, text):
        if kind == "problem":
            self.speaker.stop()
            self.chat.note(text, "error")
        elif kind == "silent" and self.state != "answering" and not self.speaker.waiting:
            self.speaker.rest()
        self.show_state()
        return GLib.SOURCE_REMOVE

    def on_headphones(self, name):
        if self.pages.get_visible_child_name() == "sound" and name:
            self.close_page()
        if hasattr(self, "hint_timer"):     # the window is complete
            self.hint(f"{name} connected" if name else "Headphones disconnected")

    # Dictation

    def next_language(self):
        """For the pieces of a dictation that are not recognised yet, and the next ones."""
        language = LANGUAGES[(LANGUAGES.index(self.dictation.language) + 1) % len(LANGUAGES)]
        self.settings.save(dictation=language)
        self.dictation.language = language
        self.others["sound"].show_settings(self.settings)
        self.hint(f"Dictation: {language}")

    def talk(self):
        if self.state == "listening":
            self.end_dictation()
        elif self.state == "ready":
            self.speaker.stop()
            self.speaker.rest()
            self.send_after = False
            if problem := self.dictation.start():
                self.chat.note(problem, "error")
            else:
                self.state = "listening"
                self.show_state()
        self.input.grab_focus()

    def end_dictation(self):
        self.state = "recognising"
        self.dictation.finish()
        self.show_state()

    def on_sound(self):
        recorder = self.dictation.recorder
        self.meter.set_value(min(1, (recorder.levels[-1] / 32768) ** 0.5))
        if len(recorder.levels) % 10 == 0:
            self.show_state()

    def on_dictated(self, problem):
        self.state = "ready"
        if problem:
            self.chat.note(problem, "error")
        elif self.send_after:
            self.send()
        self.show_state()

    # Keys and closing

    def on_key(self, controller, keyval, keycode, state):
        ctrl = state & Gdk.ModifierType.CONTROL_MASK
        letter = english_letter(keyval) if ctrl else ""
        page = self.pages.get_visible_child_name()
        if page == "keys" and letter.isalpha() and letter != "k":
            self.close_page()               # a shortcut found in the list works at once
            page = "chat"
        shortcuts = {"r": self.toggle_reading, "g": self.next_voice, "l": self.next_language}
        opens = {"o": "chats", "f": "files", "b": "sound", "k": "keys"}
        if letter in shortcuts:
            shortcuts[letter]()
            return True
        if letter in opens and opens[letter] != page:
            if page != "chat":
                self.close_page()
            self.show_page(opens[letter])
            return True
        if page != "chat":
            if letter in opens or keyval == Gdk.KEY_Escape:
                self.close_page()
                return True
            return self.others[page].on_key(controller, keyval, keycode, state)
        return self.on_chat_key(keyval, state, ctrl, letter)

    def on_chat_key(self, keyval, state, ctrl, letter):
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not state & Gdk.ModifierType.SHIFT_MASK:
            self.send()
            return True
        if keyval in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down) or ctrl and keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            self.chat.scroll((-1 if keyval in (Gdk.KEY_Page_Up, Gdk.KEY_Up) else 1) * (0.3 if ctrl else 0.9))
            return True
        if letter == "c":
            return self.stop()              # otherwise the usual copy
        actions = {"n": self.new_conversation, "t": self.talk, "e": self.chat.show_hidden}
        if letter in actions:
            actions[letter]()
            return True
        return False

    def shut_down(self):
        if self.answer:
            self.end_answer(stopped=True)
        if self.dictation.recorder:
            self.dictation.cancel()
        self.speaker.stop()
        self.speaker.rest()
        self.model.close()
        self.folder.cleanup()


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.get_style_manager().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        if self.window is None:
            self.window = Window(self, backend.gemma("--audio"))
        else:
            # A second start switches to the open window. Sway does not give
            # focus to a window that asks for it, so ask Sway directly.
            subprocess.Popen(["swaymsg", "-q", f'[app_id="{APP_ID}"] focus'])
        self.window.present()

    def do_shutdown(self):
        if self.window is not None:
            self.window.shut_down()
        Adw.Application.do_shutdown(self)


def main():
    return App().run()
