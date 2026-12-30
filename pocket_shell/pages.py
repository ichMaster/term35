"""Full-screen pages next to the chat: saved conversations, files, headphones and voice, keys."""

import time
from pathlib import Path

from bluetooth_page import app as devices
from gi.repository import Gdk, GLib, Gtk, Pango

from . import files, store
from .keys import KEYS

ROWS = 200      # more would make the list slow; typing narrows it down


class ListPage(Gtk.Box):
    """A list with a title. Typing letters narrows it down."""

    title = nothing = ""

    def __init__(self, on_close):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.filter = ""
        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.MIDDLE)
        back = Gtk.Button(label="Back", focusable=False)
        back.connect("clicked", lambda _button: on_close())
        top = Gtk.Box(css_classes=["status"])
        top.append(self.status)
        top.append(back)
        self.list = Gtk.ListBox()
        self.list.connect("row-activated", lambda _list, row: self.choose(row.item))
        self.append(top)
        self.append(Gtk.ScrolledWindow(vexpand=True, child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER))

    # For the page that is made from this one

    def load(self):
        """Read the items from disk."""

    def rows(self):
        """(item, name, detail) of those that fit the filter"""
        raise NotImplementedError

    def choose(self, item):
        raise NotImplementedError

    # The list

    def open(self):
        self.filter = ""
        self.load()
        self.show_rows()

    def show_rows(self, position=0):
        self.list.remove_all()      # removes the placeholder as well
        self.list.set_placeholder(Gtk.Label(label=self.nothing, margin_top=60))
        rows = list(self.rows())
        for item, name, detail in rows[:ROWS]:
            self.list.append(self.row(item, name, detail))
        words = [self.title]
        if self.filter:
            words.append(f"with “{self.filter}”")
        if len(rows) > ROWS:
            words.append(f"(first {ROWS} of {len(rows)}, type to find)")
        self.status.set_label(" ".join(words))
        row = self.list.get_row_at_index(min(position, len(rows[:ROWS]) - 1)) if rows else None
        if row:
            self.list.select_row(row)
            row.grab_focus()

    def row(self, item, name, detail):
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(Gtk.Label(label=name, xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=["name"]))
        words.append(Gtk.Label(label=detail, xalign=0, ellipsize=Pango.EllipsizeMode.END,
                               css_classes=["detail"]))
        box = Gtk.Box(height_request=36)
        box.append(words)
        row = Gtk.ListBoxRow(child=box)
        row.item = item
        return row

    def on_key(self, _controller, keyval, _keycode, state):
        letter = chr(Gdk.keyval_to_unicode(keyval))
        if keyval == Gdk.KEY_BackSpace:
            if self.filter:
                self.filter = self.filter[:-1]
                self.show_rows()
            else:
                self.back()
            return True
        if letter.isprintable() and not state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK):
            self.filter += letter
            self.show_rows()
            return True
        return False

    def back(self):
        """Backspace without a filter."""


class ConversationsPage(ListPage):
    title = "Conversations"
    nothing = "No conversations."

    def __init__(self, on_open, on_delete, on_close):
        super().__init__(on_close)
        self.on_open, self.on_delete = on_open, on_delete
        self.sure = None            # the row that is deleted by the next press, and its timer
        self.items = []

    def load(self):
        self.items = store.conversations()

    def rows(self):
        needle = self.filter.lower()
        for item in self.items:
            if not needle or any(needle in message["text"].lower() for message in item.messages):
                when = time.strftime("%d.%m.%Y %H:%M", time.localtime(item.changed()))
                yield item, item.title(), f"{when}, {len(item.messages)} messages"

    def choose(self, item):
        self.on_open(item)

    def row(self, item, name, detail):
        row = super().row(item, name, detail)
        row.button = Gtk.Button(label="Delete", focusable=False, valign=Gtk.Align.CENTER)
        row.button.connect("clicked", lambda _button: self.ask(row))
        row.get_child().append(row.button)
        return row

    def ask(self, row):
        """Delete on the second press within three seconds."""
        sure, self.sure = self.sure, None
        if sure:
            GLib.source_remove(sure[1])
            sure[0].button.set_label("Delete")
        if sure and sure[0] is row:
            position = row.get_index()
            row.item.path.unlink(missing_ok=True)
            self.items.remove(row.item)
            self.on_delete(row.item)
            self.show_rows(position)
        else:
            row.button.set_label("Sure?")
            self.sure = row, GLib.timeout_add_seconds(3, self.calm)

    def calm(self):
        self.sure[0].button.set_label("Delete")
        self.sure = None
        return GLib.SOURCE_REMOVE

    def on_key(self, controller, keyval, keycode, state):
        row = self.list.get_selected_row()
        if keyval == Gdk.KEY_Delete and row:
            self.ask(row)
            return True
        return super().on_key(controller, keyval, keycode, state)


class FilesPage(ListPage):
    nothing = "Nothing here."

    def __init__(self, on_insert, on_close):
        super().__init__(on_close)
        self.on_insert = on_insert
        self.folder = Path.home()
        self.items = []

    @property
    def title(self):
        return str(self.folder).replace(str(Path.home()), "~", 1)

    def load(self):
        self.items = files.listing(self.folder)

    def rows(self):
        needle = self.filter.lower()
        if not needle and self.folder != self.folder.parent:
            yield self.folder.parent, "..", "folder above"
        for path, is_folder, size in self.items:
            if needle in path.name.lower():
                yield path, path.name, "folder" if is_folder else files.size_words(size)

    def choose(self, item):
        try:
            if item.is_dir():
                self.enter(item)
            else:
                text, cut = files.read_text(item)
                self.on_insert(files.as_message(item.name, text, cut))
        except OSError as error:
            self.status.set_label(f"{item.name}: {error.strerror}")
        except ValueError as error:
            self.status.set_label(f"{item.name}: {error}")

    def enter(self, folder):
        items = files.listing(folder)       # may fail; then the page stays as it is
        left, self.folder, self.items, self.filter = self.folder, folder, items, ""
        names = [path for path, *_ in items]
        # After going up, the folder just left is selected.
        self.show_rows(names.index(left) + 1 if left in names else 0)

    def back(self):
        self.choose(self.folder.parent)


class KeysPage(Gtk.Box):
    """All keys. The window carries out a shortcut that is pressed here."""

    def __init__(self, on_close):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        back = Gtk.Button(label="Back", focusable=False)
        back.connect("clicked", lambda _button: on_close())
        top = Gtk.Box(css_classes=["status"])
        top.append(Gtk.Label(label="Keys (Ctrl+K closes)", xalign=0, hexpand=True))
        top.append(back)
        table = Gtk.Grid(column_spacing=12, row_spacing=2, margin_start=8, margin_end=8, margin_bottom=8)
        line = 0
        for heading, keys in KEYS:
            table.attach(Gtk.Label(label=heading, xalign=0, margin_top=8, css_classes=["heading"]), 0, line, 2, 1)
            for line, (key, action) in enumerate(keys, line + 1):
                table.attach(Gtk.Label(label=key, xalign=0, yalign=0, css_classes=["key"]), 0, line, 1, 1)
                table.attach(Gtk.Label(label=action, xalign=0, wrap=True, hexpand=True), 1, line, 1, 1)
            line += 1
        self.scroll = Gtk.ScrolledWindow(vexpand=True, child=table, focusable=True, css_classes=["keys"],
                                         hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.append(top)
        self.append(self.scroll)

    def open(self):
        self.scroll.get_vadjustment().set_value(0)
        self.scroll.grab_focus()

    def on_key(self, _controller, keyval, _keycode, _state):
        pages = {Gdk.KEY_Up: -0.2, Gdk.KEY_Down: 0.2, Gdk.KEY_Page_Up: -0.9, Gdk.KEY_Page_Down: 0.9}
        if keyval not in pages:
            return False
        adjustment = self.scroll.get_vadjustment()
        adjustment.set_value(adjustment.get_value() + pages[keyval] * adjustment.get_page_size())
        return True


class SoundPage(Gtk.Box):
    """Reading aloud, the voice, the language of a dictation, and Bluetooth devices."""

    def __init__(self, on_reading, on_voice, on_language, on_headphones, on_close):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.on_headphones = on_headphones
        self.headphones = None      # name of the connected ones
        top = Gtk.Box(css_classes=["settings"])
        self.labels = []
        for action in (on_reading, on_voice, on_language, on_close):
            label = Gtk.Label(label="Back", justify=Gtk.Justification.CENTER)
            button = Gtk.Button(child=label, focusable=False, hexpand=action is not on_close)
            button.connect("clicked", lambda _button, action=action: action())
            self.labels.append(label)
            top.append(button)
        self.append(top)
        self.devices = None
        self.devices = devices.DevicesPage(self.on_change, self.reconnect)
        self.devices.set_vexpand(True)
        self.append(self.devices)
        self.on_change()            # headphones may be connected already

    def show_settings(self, settings):
        reading, voice, language, _back = self.labels
        reading.set_label(f"Read aloud: {'on' if settings['read_aloud'] else 'off'}\nCtrl+R")
        voice.set_label(f"Voice: {settings['voice'].capitalize()}\nCtrl+G")
        language.set_label(f"Dictation: {settings['dictation']}\nCtrl+L")

    @staticmethod
    def paired_headphones(bluetooth):
        return [d for d in bluetooth.devices() if d.paired and d.kind == "headphones"] if bluetooth else []

    def reconnect(self, bluetooth):
        """At the start: connect headphones that were paired before."""
        found = self.paired_headphones(bluetooth)
        if found and not any(d.connected for d in found):
            bluetooth.activate(found[0].path)

    def on_change(self):
        if self.devices is None:            # still being built
            return
        found = self.paired_headphones(self.devices.bluetooth)
        name = next((d.name for d in found if d.connected), None)
        if name != self.headphones:
            self.headphones = name
            self.on_headphones(name)

    def open(self):
        bluetooth = self.devices.bluetooth
        if bluetooth and not bluetooth.busy and not self.headphones:
            bluetooth.search()

    def close(self):
        bluetooth = self.devices.bluetooth
        if bluetooth and not bluetooth.busy:
            bluetooth.stop_search()

    def on_key(self, controller, keyval, keycode, state):
        return self.devices.on_key(controller, keyval, keycode, state)
