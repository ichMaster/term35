"""The conversation as text: questions, formatted answers, notes."""

import time

from gi.repository import Gdk, GLib, Gtk, Pango

from . import files
from .markdown import Renderer

MARGIN = 6
TOUCHES = (Gdk.EventType.TOUCH_BEGIN, Gdk.EventType.TOUCH_UPDATE, Gdk.EventType.TOUCH_END,
           Gdk.EventType.BUTTON_PRESS, Gdk.EventType.BUTTON_RELEASE, Gdk.EventType.SCROLL)
FOLD_LINES = 4      # a longer file in a question is hidden behind one line
MONOSPACE = "monospace 12px"
# Later styles win over earlier ones.
STYLES = {
    "user": {"weight": Pango.Weight.BOLD, "foreground": "#7fb2e5", "pixels_above_lines": 6},
    "text": {"pixels_above_lines": 1},
    "paragraph": {"pixels_above_lines": 6},
    "heading1": {"weight": Pango.Weight.BOLD, "scale": 1.25, "foreground": "#ffffff", "pixels_above_lines": 8},
    "heading2": {"weight": Pango.Weight.BOLD, "scale": 1.12, "foreground": "#ffffff", "pixels_above_lines": 8},
    "heading3": {"weight": Pango.Weight.BOLD, "foreground": "#ffffff", "pixels_above_lines": 6},
    "quote": {"left_margin": MARGIN + 14, "foreground": "#a8a8a8", "style": Pango.Style.ITALIC},
    "code": {"font": MONOSPACE, "left_margin": MARGIN + 6, "foreground": "#e0e0e0",
             "paragraph_background": "#2a2a2a", "wrap_mode": Gtk.WrapMode.CHAR, "insert_hyphens": False},
    "table": {"font": MONOSPACE, "foreground": "#e0e0e0", "wrap_mode": Gtk.WrapMode.CHAR,
              "insert_hyphens": False},
    "note": {"foreground": "#909090", "style": Pango.Style.ITALIC},
    "error": {"foreground": "#ff8080", "pixels_above_lines": 4},
    "bold": {"weight": Pango.Weight.BOLD, "foreground": "#ffffff"},
    "italic": {"style": Pango.Style.ITALIC},
    "strike": {"strikethrough": True},
    "mono": {"family": "monospace", "scale": 0.87, "background": "#333333", "foreground": "#ffffff",
             "insert_hyphens": False},
    "link": {"underline": Pango.Underline.SINGLE, "foreground": "#8fc0f0"},
    "hidden": {"invisible": True},
}


class ChatView(Gtk.ScrolledWindow):
    def __init__(self):
        self.view = Gtk.TextView(editable=False, cursor_visible=False, focusable=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=MARGIN, right_margin=MARGIN,
                                 top_margin=4, bottom_margin=4)
        super().__init__(vexpand=True, child=self.view, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.text = self.view.get_buffer()
        for name, options in STYLES.items():
            self.text.create_tag(name, **options)
        end = self.text.get_end_iter()
        self.question_start = self.text.create_mark(None, end, True)
        self.tail = self.text.create_mark(None, end, True)
        # The line break after the last line is added with the next text. Otherwise
        # the small screen would always show an empty line at the end.
        self.owed = self.tail_owed = self.question_owed = ""
        self.renderer = None        # of the answer that is being written
        self.waiting_notes = []
        # Follow new text only while the end is visible, so that reading earlier
        # text is not interrupted by a running answer. Only the user can end this: GTK
        # moves the text too, when it measures the lines again.
        self.follow = True
        self.touched = 0            # when the user touched the text last
        self.jump = 0
        events = Gtk.EventControllerLegacy(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        events.connect("event", self._on_event)
        self.add_controller(events)
        adjustment = self.get_vadjustment()
        adjustment.connect("changed", self._on_text_grew)
        adjustment.connect("value-changed", self._on_scrolled)

    # Content

    def clear(self):
        self.text.set_text("")
        self.owed = ""
        self.renderer = None
        self.waiting_notes = []
        self.follow = True

    def question(self, text):
        self.question_owed = self.owed
        self.text.move_mark(self.question_start, self.text.get_end_iter())
        self.follow = True
        pieces, position = [("> ", ("user",))], 0
        for block in files.BLOCK.finditer(text):
            lines = block[2].count("\n")
            if lines > FOLD_LINES:
                pieces += [(text[position:block.start()], ("user",)),
                           (block[0].rstrip("\n") + "\n", ("code", "hidden")),
                           (f"[{lines} lines, Ctrl+E shows or hides them]\n", ("note",))]
                position = block.end()
        pieces.append((text[position:].rstrip("\n") + "\n", ("user",)))
        self._insert([piece for piece in pieces if piece[0] != "\n"])

    def take_back_question(self):
        self.text.delete(self.text.get_iter_at_mark(self.question_start), self.text.get_end_iter())
        self.owed = self.question_owed

    def answer(self, text):
        """The next piece of an answer. Complete lines are formatted, the last one is
        shown as plain text until it is complete."""
        if self.renderer is None:
            self.renderer = Renderer(self._columns())
            self._keep_tail()
        pieces = self.renderer.feed(text)
        if "\n" in text:
            self._drop_tail()
            self._insert(pieces)
            self._keep_tail()
            text = self.renderer.rest
        self._insert([(text, ("paragraph" if self.renderer.gap else "text",))])

    def end_answer(self):
        if self.renderer is not None:
            self._drop_tail()
            self._insert(self.renderer.finish())
            self.renderer = None
        notes, self.waiting_notes = self.waiting_notes, []
        for note in notes:
            self.note(*note)

    def note(self, text, style="note"):
        if self.renderer is None:
            self._insert([(text + "\n", (style,))])
        else:
            self.waiting_notes.append((text, style))

    def show_hidden(self):
        """Show or hide the text of files in questions."""
        tag = self.text.get_tag_table().lookup("hidden")
        tag.set_property("invisible", not tag.get_property("invisible"))

    def _drop_tail(self):
        self.text.delete(self.text.get_iter_at_mark(self.tail), self.text.get_end_iter())
        self.owed = self.tail_owed

    def _keep_tail(self):
        self.text.move_mark(self.tail, self.text.get_end_iter())
        self.tail_owed = self.owed

    def _insert(self, pieces):
        for text, styles in pieces:
            if not text:
                continue
            if self.owed:
                self.text.insert(self.text.get_end_iter(), self.owed)
            self.owed = ""
            if text.endswith("\n") and "hidden" not in styles:     # hide its line break as well
                text, self.owed = text[:-1], "\n"
            self.text.insert_with_tags(self.text.get_end_iter(), text, *map(self._tag, styles))

    def _tag(self, style):
        if isinstance(style, str):
            return self.text.get_tag_table().lookup(style)
        _item, level, marker = style
        name = f"item {level} {marker}"
        tag = self.text.get_tag_table().lookup(name)
        if tag is None:
            # The second line of an item starts below the text of the first one.
            hang = self.view.create_pango_layout(marker).get_pixel_size()[0]
            tag = self.text.create_tag(name, left_margin=MARGIN + 4 + 14 * level, indent=-hang,
                                       pixels_above_lines=2)
        return tag

    def _columns(self):
        """Characters of a table that fit into the width."""
        layout = self.view.create_pango_layout("0" * 20)
        layout.set_font_description(Pango.FontDescription.from_string(MONOSPACE))
        width = (self.view.get_width() or 512) - 2 * MARGIN - 8
        return max(20, int(width * 20 / layout.get_pixel_size()[0]))

    # Scrolling

    def scroll(self, pages):
        adjustment = self.get_vadjustment()
        adjustment.set_value(adjustment.get_value() + pages * adjustment.get_page_size())
        self.follow = self._at_end(adjustment)

    @staticmethod
    def _at_end(adjustment):
        return adjustment.get_value() + adjustment.get_page_size() >= adjustment.get_upper() - 4

    def _on_event(self, _controller, event):
        if event.get_event_type() in TOUCHES:
            self.touched = time.monotonic()
        return False

    def _on_scrolled(self, adjustment):
        if time.monotonic() < self.touched + 2:     # the text moves on after a swipe
            self.follow = self._at_end(adjustment)

    def _on_text_grew(self, _adjustment):
        if self.follow and self.view.get_height():      # not before the window has its size
            self._go_to_end()
            if not self.jump:       # once more, after GTK has measured all lines
                self.jump = GLib.idle_add(self._jump)

    def _jump(self):
        self.jump = 0
        if self.follow:
            self._go_to_end()
        return GLib.SOURCE_REMOVE

    def _go_to_end(self):
        adjustment = self.get_vadjustment()
        adjustment.set_value(adjustment.get_upper() - adjustment.get_page_size())
