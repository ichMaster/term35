"""The chat window (GTK 4, libadwaita)."""

import os
import subprocess

import gi

# Draw with the processor: on the Pi 5 the window then takes about a third of the
# memory and appears sooner than with the graphics driver. Must be set before GTK loads.
os.environ.setdefault("GSK_RENDERER", "cairo")

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import backend  # noqa: E402

APP_ID = "io.github.ichmaster.PocketShell"
CSS = """
window { background: #1c1c1c; }
textview, textview text { background: #1c1c1c; color: #d0d0d0; font-size: 15px; }
.input, .input text { background: #2a2a2a; color: #ffffff; }
.status { background: #2a2a2a; color: #b0b0b0; font-size: 12px; padding: 1px 6px; }
button { border-radius: 0; padding: 0 14px; min-height: 0; }
"""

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
        self.state = "loading"      # loading, ready, answering, closed
        self.waiting = False        # a message was sent before the model was ready
        self.context = ""

        self.status = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=["status"])

        self.view = Gtk.TextView(editable=False, cursor_visible=False, focusable=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=6, right_margin=6,
                                 top_margin=4, bottom_margin=4)
        self.text = self.view.get_buffer()
        self.text.create_tag("user", weight=Pango.Weight.BOLD, foreground="#7fb2e5", pixels_above_lines=6)
        self.text.create_tag("answer", pixels_above_lines=2)
        self.text.create_tag("note", foreground="#909090", style=Pango.Style.ITALIC)
        self.text.create_tag("error", foreground="#ff8080")
        self.scroll = Gtk.ScrolledWindow(vexpand=True, child=self.view,
                                         hscrollbar_policy=Gtk.PolicyType.NEVER)
        # Follow new text only while the end is visible, so that reading earlier
        # text is not interrupted by a running answer.
        self.follow = True
        adjustment = self.scroll.get_vadjustment()
        adjustment.connect("changed", self.on_text_grew)
        adjustment.connect("value-changed", self.on_scrolled)

        self.input = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, accepts_tab=False, hexpand=True,
                                  left_margin=6, right_margin=6, top_margin=4, bottom_margin=4,
                                  css_classes=["input"])
        input_scroll = Gtk.ScrolledWindow(child=self.input, propagate_natural_height=True,
                                          max_content_height=90, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.button = Gtk.Button(label="Send", focusable=False)
        self.button.connect("clicked", self.on_button)

        bottom = Gtk.Box()
        bottom.append(input_scroll)
        bottom.append(self.button)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for part in (self.status, self.scroll, bottom):
            page.append(part)
        self.set_content(page)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)

        self.show_status()
        self.input.grab_focus()
        model.start(lambda kind, data: GLib.idle_add(self.on_event, kind, data))

    # Text and status

    def add(self, text, tag):
        self.text.insert_with_tags_by_name(self.text.get_end_iter(), text, tag)

    def start_line(self):
        end = self.text.get_end_iter()
        if not end.starts_line():
            self.text.insert(end, "\n")

    def note(self, text, tag="note"):
        self.start_line()
        self.add(text + "\n", tag)

    def show_status(self):
        words = {"loading": "loading, up to a minute after power-on", "ready": "ready",
                 "answering": "answering, Ctrl+C stops", "closed": "not running"}
        self.status.set_label("  |  ".join(filter(None, (self.model.name, words[self.state], self.context))))
        self.button.set_label("Stop" if self.state == "answering" else "Send")

    def on_scrolled(self, adjustment):
        self.follow = adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 4

    def on_text_grew(self, adjustment):
        if self.follow:
            adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())

    # Model events, already on the GTK thread

    def on_event(self, kind, data):
        if kind == "ready":
            self.limit = data["limit"]
            self.state = "answering" if self.waiting else "ready"
            self.waiting = False
        elif kind == "text":
            self.add(data["text"], "answer")
        elif kind == "done":
            self.start_line()
            if data["stopped"]:
                self.note("stopped")
            self.context = f"context {100 * data['tokens'] // self.limit}%"
            self.state = "ready"
        elif kind == "error":
            self.note(data["message"], "error")
            self.note("If this repeats, Ctrl+N starts a new conversation.")
            self.state = "ready"
        elif kind == "closed":
            self.note(data["message"], "error")
            self.state = "closed"
        self.show_status()
        return GLib.SOURCE_REMOVE

    # User actions

    def send(self):
        buffer = self.input.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), False).strip()
        if not text or self.state in ("answering", "closed") or self.waiting:
            return
        buffer.set_text("")
        self.follow = True
        self.start_line()
        self.add("> " + text + "\n", "user")
        self.model.send(text)
        if self.state == "loading":
            self.waiting = True
        else:
            self.state = "answering"
        self.show_status()

    def new_conversation(self):
        if self.state != "ready":
            return
        self.model.new_conversation()
        self.text.set_text("")
        self.context = ""
        self.show_status()

    def on_button(self, _button):
        if self.state == "answering":
            self.model.stop()
        else:
            self.send()
        self.input.grab_focus()

    def on_key(self, _controller, keyval, _keycode, state):
        ctrl = state & Gdk.ModifierType.CONTROL_MASK
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter) and not state & Gdk.ModifierType.SHIFT_MASK:
            self.send()
            return True
        if keyval in (Gdk.KEY_Page_Up, Gdk.KEY_Page_Down) or ctrl and keyval in (Gdk.KEY_Up, Gdk.KEY_Down):
            adjustment = self.scroll.get_vadjustment()
            step = adjustment.get_page_size() * (0.9 if not ctrl else 0.3)
            up = keyval in (Gdk.KEY_Page_Up, Gdk.KEY_Up)
            adjustment.set_value(adjustment.get_value() + (-step if up else step))
            return True
        if ctrl:
            letter = english_letter(keyval)
            if letter == "c" and self.state == "answering":
                self.model.stop()
                return True
            if letter == "n":
                self.new_conversation()
                return True
        return False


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
            self.window = Window(self, backend.gemma())
        else:
            # A second start switches to the open window. Sway does not give
            # focus to a window that asks for it, so ask Sway directly.
            subprocess.Popen(["swaymsg", "-q", f'[app_id="{APP_ID}"] focus'])
        self.window.present()

    def do_shutdown(self):
        if self.window is not None:
            self.window.model.close()
        Adw.Application.do_shutdown(self)


def main():
    return App().run()
