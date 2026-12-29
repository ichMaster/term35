"""The window: one large button, the conversation as text, and the headphones page."""

import subprocess
import tempfile
import time
from pathlib import Path

from bluetooth_page import app as devices  # sets the GTK version and renderer
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from pocket_shell import backend

from .audio import LIMIT_SECONDS, Recorder, Speaker, has_microphone, split_sentences, write_wav

APP_ID = "io.github.ichmaster.VoiceDemo"
LANGUAGE = "Ukrainian"
VOICES = {"natalia": "Привіт! Я Наталія.", "marianna": "Привіт! Я Маріанна.",
          "anatol": "Привіт! Я Анатоль.", "volodymyr": "Привіт! Я Володимир."}
VOICE_FILE = Path(GLib.get_user_config_dir()) / "voice-demo" / "voice"     # the chosen one
SYSTEM = ("Ти голосовий помічник. Твою відповідь прочитають уголос. Відповідай українською, "
          "одним-трьома короткими реченнями, без списків, без форматування і без емодзі.")
NO_SOUND_SECONDS = 8
CSS = devices.CSS + """
textview, textview text { background: #1c1c1c; color: #d0d0d0; font-size: 15px; }
.talk { min-height: 52px; font-size: 17px; }
.recording { background: #8a2d2d; color: #ffffff; }
levelbar block { min-height: 8px; border-radius: 0; }
"""


def saved_voice():
    try:
        name = VOICE_FILE.read_text().strip()
    except OSError:
        name = ""
    return name if name in VOICES else next(iter(VOICES))


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Voice Demo", default_width=512, default_height=343)
        self.state = "loading"      # loading, ready, listening, recognising, answering, closed
        self.recorder = None
        self.headphones = None      # name of the connected ones
        self.unsaid = ""
        self.generating = False
        self.stopped = False
        self.folder = tempfile.TemporaryDirectory(prefix="voice-demo-", dir=GLib.get_user_runtime_dir())
        self.pieces = []            # recordings that wait for the model, oldest first
        self.texts = []             # what was recognised in this dictation
        self.transcribing = False
        self.tokens, self.limit = 0, 0      # context used, context size
        self.first_sound = False
        self.speaker = Speaker(Path(self.folder.name), saved_voice(),
                               lambda kind, text: GLib.idle_add(self.on_speaker, kind, text))

        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.switch = Gtk.Button(label="Headphones", focusable=False)
        self.switch.connect("clicked", lambda _button: self.toggle_page())
        top = Gtk.Box(css_classes=["status"])
        top.append(self.status)
        top.append(self.switch)

        self.view = Gtk.TextView(editable=False, cursor_visible=False, focusable=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=6, right_margin=6)
        self.text = self.view.get_buffer()
        self.text.create_tag("user", weight=Pango.Weight.BOLD, foreground="#7fb2e5", pixels_above_lines=6)
        self.text.create_tag("more", weight=Pango.Weight.BOLD, foreground="#7fb2e5")
        self.text.create_tag("answer", pixels_above_lines=2)
        self.text.create_tag("note", foreground="#909090", style=Pango.Style.ITALIC)
        self.text.create_tag("error", foreground="#ff8080")
        scroll = Gtk.ScrolledWindow(vexpand=True, child=self.view, hscrollbar_policy=Gtk.PolicyType.NEVER)
        adjustment = scroll.get_vadjustment()
        adjustment.connect("changed", lambda a: a.set_value(a.get_upper() - a.get_page_size()))
        self.meter = Gtk.LevelBar(max_value=1)
        self.button = Gtk.Button(focusable=False, hexpand=True, css_classes=["talk"])
        self.button.connect("clicked", lambda _button: self.press())
        self.voice_button = Gtk.Button(focusable=False)
        self.voice_button.connect("clicked", lambda _button: self.next_voice())
        self.show_voice()
        bottom = Gtk.Box()
        bottom.append(self.button)
        bottom.append(self.voice_button)
        talk = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for part in (scroll, self.meter, bottom):
            talk.append(part)

        self.pages = Gtk.Stack(vexpand=True)
        self.pages.add_named(talk, "talk")
        self.devices = devices.DevicesPage(self.on_devices, self.reconnect)
        self.pages.add_named(self.devices, "devices")
        whole = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        whole.append(top)
        whole.append(self.pages)
        self.set_child(whole)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)

        self.show_state("loading the model, up to a minute after power-on")
        self.model = backend.gemma("--audio", "--system", SYSTEM)
        self.model.start(lambda kind, data: GLib.idle_add(self.on_model, kind, data))
        self.on_devices()       # headphones may be connected already

    # Text and state

    def add(self, text, tag):
        end = self.text.get_end_iter()
        if tag not in ("answer", "more") and not end.starts_line():
            self.text.insert(end, "\n")
        self.text.insert_with_tags_by_name(self.text.get_end_iter(), text, tag)

    def show_state(self, words=None):
        words = words or {"ready": "ready", "listening": "listening", "recognising": "turning speech into text",
                          "answering": "answering", "closed": "the model is not running"}[self.state]
        self.status.set_label(f"{self.headphones or 'No headphones'}: {words}")
        self.button.set_label({"loading": "Please wait", "ready": "Talk (Space)", "closed": "Not running",
                               "listening": "Done (Space)"}.get(self.state, "Stop (Space)"))
        self.button.set_sensitive(self.state not in ("loading", "closed"))
        self.button.set_css_classes(["talk", "recording"] if self.state == "listening" else ["talk"])

    def get_ready(self):
        if self.recorder:
            self.end_recording()
        self.drop_pieces()
        self.speaker.rest()
        self.state = "ready"
        self.show_state()

    # Voice

    def show_voice(self):
        self.voice_button.set_label(f"Voice (V)\n{self.speaker.voice.capitalize()}")
        self.voice_button.get_child().set_justify(Gtk.Justification.CENTER)

    def next_voice(self):
        """Take the next voice, remember it, and let it introduce itself."""
        names = list(VOICES)
        self.speaker.voice = names[(names.index(self.speaker.voice) + 1) % len(names)]
        self.show_voice()
        try:
            VOICE_FILE.parent.mkdir(parents=True, exist_ok=True)
            VOICE_FILE.write_text(self.speaker.voice)
        except OSError as error:
            self.add(f"The voice is not saved: {error.strerror}\n", "error")
        if self.state == "ready":
            self.speaker.stop()
            self.speaker.say(VOICES[self.speaker.voice])

    # Headphones

    @staticmethod
    def paired_headphones(bluetooth):
        return [d for d in bluetooth.devices() if d.paired and d.kind == "headphones"] if bluetooth else []

    def reconnect(self, bluetooth):
        """At the start: connect headphones that were paired before. Runs while the
        devices page is still being built."""
        found = self.paired_headphones(bluetooth)
        if found and not any(d.connected for d in found):
            bluetooth.activate(found[0].path)

    def on_devices(self):
        if not hasattr(self, "model"):      # still building the window
            return
        name = next((d.name for d in self.paired_headphones(self.devices.bluetooth) if d.connected), None)
        if name != self.headphones:
            self.headphones = name
            self.show_state("loading the model" if self.state == "loading" else None)
            if name and self.pages.get_visible_child_name() == "devices":
                self.toggle_page()

    def toggle_page(self):
        bluetooth = self.devices.bluetooth
        opening = self.pages.get_visible_child_name() == "talk"
        self.pages.set_visible_child_name("devices" if opening else "talk")
        self.switch.set_label("Back" if opening else "Headphones")
        if bluetooth and not bluetooth.busy:
            if opening and not self.headphones:
                bluetooth.search()
            elif not opening:
                bluetooth.stop_search()

    # The conversation: listen, recognise, answer, speak

    def press(self):
        if self.state == "ready":
            self.listen()
        elif self.state == "listening":
            self.recognise()
        elif self.state in ("recognising", "answering"):
            self.stopped = True     # pieces of text may still be on the way
            self.speaker.stop()
            self.model.stop()

    def listen(self):
        if not has_microphone():
            self.add("No microphone. Press Headphones and connect them.\n", "error")
            return
        self.speaker.stop()         # a voice may be introducing itself
        self.speaker.rest()
        try:
            self.recorder = Recorder(lambda: GLib.idle_add(self.on_block))
        except OSError as error:
            self.add(f"pw-record: {error.strerror}\n", "error")
            return
        self.state = "listening"
        self.show_state("starting the microphone")
        self.prompted = self.stopped = False
        self.texts = []
        GLib.timeout_add_seconds(NO_SOUND_SECONDS, self.check_sound, self.recorder)

    def on_block(self):
        recorder = self.recorder
        if recorder is None:
            return
        self.meter.set_value(min(1, (recorder.levels[-1] / 32768) ** 0.5))
        # Headphones need a moment to switch the microphone on; until then the
        # recording has only zeros.
        if not self.prompted and (recorder.peak or recorder.seconds() > 2):
            self.prompted = True
        if self.prompted and len(recorder.levels) % 10 == 0 or recorder.levels[-1] == recorder.peak > 0:
            self.show_state("speak, {}:{:02}".format(*divmod(int(recorder.seconds()), 60)))
        if piece := recorder.next_piece():
            self.add_piece(piece)
        if recorder.seconds() >= LIMIT_SECONDS:
            self.recognise()

    def check_sound(self, recorder):
        if recorder is self.recorder and not recorder.peak:
            self.end_recording()
            self.add("The microphone gives no sound.\n", "error")
            self.get_ready()
        return GLib.SOURCE_REMOVE

    def end_recording(self):
        recorder, self.recorder = self.recorder, None
        recorder.finish()
        self.meter.set_value(0)
        return recorder

    def recognise(self):
        recorder = self.end_recording()
        if not recorder.peak:
            self.add("The recording is silent.\n", "error")
            self.get_ready()
            return
        self.spoken = recorder.seconds()
        self.state = "recognising"
        self.show_state()
        self.clock = time.monotonic()
        while piece := recorder.next_piece(final=True):
            self.add_piece(piece)
        if not self.pieces:
            self.answer()

    def add_piece(self, data):
        self.pieces.append(Path(self.folder.name) / f"piece-{time.monotonic_ns()}.wav")
        write_wav(self.pieces[-1], data)
        self.transcribe_next()

    def transcribe_next(self):
        if self.pieces and not self.transcribing:
            self.transcribing = True
            self.model.transcribe(self.pieces[0], LANGUAGE)

    def drop_pieces(self):
        while self.pieces:
            self.pieces.pop().unlink(missing_ok=True)

    def on_model(self, kind, data):
        if kind == "ready":
            self.limit = data["limit"]
            self.get_ready()
        elif kind == "transcript":
            self.on_transcript(data["text"], data["stopped"])
        elif kind == "text" and not self.stopped:
            self.add(data["text"], "answer")
            complete, self.unsaid = split_sentences(self.unsaid + data["text"])
            for sentence in complete:
                self.speaker.say(sentence)
        elif kind == "done":
            self.generating = False
            self.tokens = data["tokens"]
            if not self.stopped:
                self.speaker.say(self.unsaid)
            self.unsaid = ""
            self.finish_answer()
        elif kind == "error":
            self.generating = self.transcribing = False
            self.add(data["message"] + "\n", "error")
            self.speaker.stop()
            self.get_ready()
        elif kind == "closed":
            self.add(data["message"] + "\n", "error")
            self.get_ready()
            self.state = "closed"
            self.show_state()
        return GLib.SOURCE_REMOVE

    def on_transcript(self, text, stopped):
        self.transcribing = False
        if self.pieces:
            self.pieces.pop(0).unlink(missing_ok=True)
        if stopped or self.stopped:
            self.add("stopped\n", "note")
            self.get_ready()
            return
        if text:
            self.add(" " + text if self.texts else text, "more" if self.texts else "user")
            self.texts.append(text)
        if self.pieces:
            self.transcribe_next()
        elif self.state == "recognising":
            self.answer()

    def answer(self):
        text = " ".join(self.texts)
        if not text:
            self.add("No words recognised.\n", "note")
            self.get_ready()
            return
        now = time.monotonic()
        self.add(f"{self.spoken:.0f} s of speech, text ready {now - self.clock:.1f} s after Done\n", "note")
        # About two letters for a token is a careful estimate for Ukrainian.
        if self.tokens and self.tokens + len(text) // 2 + 500 > self.limit:
            self.add("The model starts a new conversation: the old one is full.\n", "note")
            self.model.new_conversation()
        self.clock = now
        self.first_sound = True
        self.stopped = False
        self.generating = True
        self.unsaid = ""
        self.state = "answering"
        self.show_state()
        self.speaker.wake()
        self.model.send(text)

    def on_speaker(self, kind, text):
        if kind == "problem":
            self.add(text + "\n", "error")
        elif kind == "speaking" and self.first_sound:
            self.first_sound = False
            self.show_state(f"voice started after {time.monotonic() - self.clock:.1f} s")
        elif kind == "silent" and self.state == "ready" and not self.speaker.waiting:
            self.speaker.rest()
        elif kind == "silent":
            self.finish_answer()
        return GLib.SOURCE_REMOVE

    def finish_answer(self):
        if self.state == "answering" and not self.generating and not self.speaker.waiting:
            self.add("\n", "answer")
            self.get_ready()

    # Keys and closing

    def on_key(self, controller, keyval, keycode, state):
        # The letter of the English layout, whichever layout is active.
        letter = self.get_display().translate_key(keycode, Gdk.ModifierType(0), 0)[1]
        on_devices = self.pages.get_visible_child_name() == "devices"
        if letter == Gdk.KEY_h or on_devices and keyval == Gdk.KEY_Escape:
            self.toggle_page()
            return True
        if on_devices:
            return self.devices.on_key(controller, keyval, keycode, state)
        if keyval in (Gdk.KEY_space, Gdk.KEY_Return):
            self.press()
            return True
        if letter == Gdk.KEY_v:
            self.next_voice()
            return True
        return False

    def shut_down(self):
        if self.recorder:
            self.end_recording()
        self.speaker.stop()
        self.speaker.rest()
        self.model.close()
        self.folder.cleanup()


class App(devices.App):
    css = CSS

    def __init__(self):
        Gtk.Application.__init__(self, application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = None

    def do_activate(self):
        if self.window is None:
            self.window = Window(self)
        else:
            subprocess.Popen(["swaymsg", "-q", f'[app_id="{APP_ID}"] focus'])
        self.window.present()

    def do_shutdown(self):
        if self.window is not None:
            self.window.shut_down()
        Gtk.Application.do_shutdown(self)


def main():
    return App().run()
