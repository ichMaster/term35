"""The window: one list of devices, sized for a finger, usable from the keyboard."""

import os
import subprocess

import gi

# Draw with the processor: on the Pi 5 the window then takes about a third of the
# memory and appears sooner than with the graphics driver. Must be set before GTK loads.
os.environ.setdefault("GSK_RENDERER", "cairo")

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from .bluez import Bluetooth  # noqa: E402

APP_ID = "io.github.ichmaster.Bluetooth"
CSS = """
window, list { background: #1c1c1c; color: #d0d0d0; }
row { padding: 5px 8px; border-bottom: 1px solid #2a2a2a; }
row:selected { background: #2d5b8a; color: #ffffff; }
.name { font-size: 15px; }
.detail { font-size: 12px; color: #a0a0a0; }
.on { color: #8fd08f; }
row:selected .detail { color: #ffffff; }
.status { background: #2a2a2a; color: #d0d0d0; font-size: 13px; padding: 0 8px; }
button { border-radius: 0; padding: 0 12px; min-height: 34px; }
"""


class Row(Gtk.ListBoxRow):
    def __init__(self, path, forget):
        super().__init__()
        self.path = path
        self.device = None
        self.sure = 0
        self.name = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=["name"])
        self.detail = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, css_classes=["detail"])
        self.button = Gtk.Button(label="Forget", focusable=False, valign=Gtk.Align.CENTER)
        self.button.connect("clicked", lambda _button: self.ask())
        self.forget = forget
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        words.append(self.name)
        words.append(self.detail)
        box = Gtk.Box(height_request=36)
        box.append(words)
        box.append(self.button)
        self.set_child(box)

    def ask(self):
        """Forget on the second press within three seconds."""
        if not self.device.paired:
            return
        if self.sure:
            GLib.source_remove(self.sure)
            self.calm()
            self.forget(self.path)
        else:
            self.button.set_label("Sure?")
            self.sure = GLib.timeout_add_seconds(3, self.calm)

    def calm(self):
        self.sure = 0
        self.button.set_label("Forget")
        return GLib.SOURCE_REMOVE

    def show_device(self, device, busy):
        self.device = device
        self.name.set_label(device.name)
        if busy:
            state = "please wait"
        elif device.connected:
            state = "connected, press to disconnect"
        elif device.paired:
            state = "paired, press to connect"
        else:
            state = "new, press to pair"
        self.detail.set_label(f"{device.kind}: {state}")
        self.detail.set_css_classes(["detail", "on"] if device.connected else ["detail"])
        self.button.set_visible(device.paired)


class DevicesPage(Gtk.Box):
    """The device list with its own status line. `on_change()` is called after every
    change of a device; `begin(bluetooth)` replaces the search at the start."""

    def __init__(self, on_change=None, begin=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.on_change = on_change
        self.rows = {}
        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.button = Gtk.Button(focusable=False)
        self.button.connect("clicked", lambda _button: self.toggle_search())
        top = Gtk.Box(css_classes=["status"])
        top.append(self.status)
        top.append(self.button)

        self.list = Gtk.ListBox()
        self.list.connect("row-activated", lambda _list, row: self.bluetooth.activate(row.path))
        self.list.set_placeholder(Gtk.Label(
            label="No devices yet. AirPods: open the case, then\n"
                  "double-tap its front (AirPods 4, Pro 3)\n"
                  "or hold the button on its back (older ones)\n"
                  "until the light flashes white.",
            justify=Gtk.Justification.CENTER, margin_top=60))
        self.append(top)
        self.append(Gtk.ScrolledWindow(vexpand=True, child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER))

        self.bluetooth = None
        try:
            self.bluetooth = Bluetooth(self.refresh, self.status.set_label)
        except GLib.Error as error:
            self.status.set_label(f"Bluetooth service: {error.message}")
            self.button.set_visible(False)
            return
        self.status.set_label("Bluetooth")
        self.refresh()
        self.bluetooth.start(lambda: begin(self.bluetooth) if begin else self.bluetooth.search())

    def refresh(self):
        if not self.bluetooth:
            return
        self.button.set_label("Stop search" if self.bluetooth.searching() else "Search")
        devices = self.bluetooth.devices()
        for path in set(self.rows) - {d.path for d in devices}:
            self.list.remove(self.rows.pop(path))
        for position, device in enumerate(devices):
            row = self.rows.get(device.path)
            if row is None:
                row = self.rows[device.path] = Row(device.path, self.bluetooth.forget)
                self.list.insert(row, position)
            elif row.get_index() != position:
                self.list.remove(row)
                self.list.insert(row, position)
            row.show_device(device, self.bluetooth.busy == device.path)
        if self.rows and not self.list.get_selected_row():
            first = self.list.get_row_at_index(0)
            self.list.select_row(first)
            first.grab_focus()
        if self.on_change:
            self.on_change()

    def toggle_search(self):
        if self.bluetooth.searching():
            self.bluetooth.stop_search()
        elif not self.bluetooth.busy:
            self.status.set_label("Bluetooth")
            self.bluetooth.search()

    def on_key(self, _controller, keyval, keycode, _state):
        """For a key controller of the window."""
        row = self.list.get_selected_row()
        if keyval in (Gdk.KEY_Delete, Gdk.KEY_BackSpace) and row:
            row.ask()
            return True
        # The letter of the English layout, whichever layout is active.
        if self.bluetooth and self.get_display().translate_key(keycode, Gdk.ModifierType(0), 0)[1] == Gdk.KEY_s:
            self.toggle_search()
            return True
        return False


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Bluetooth", default_width=512, default_height=343)
        page = DevicesPage()
        self.set_child(page)
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", page.on_key)
        self.add_controller(keys)


class App(Gtk.Application):
    css = CSS

    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.window = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
        css = Gtk.CssProvider()
        css.load_from_string(self.css)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        if self.window is None:
            self.window = Window(self)
        else:
            # Sway does not give focus to a window that asks for it.
            subprocess.Popen(["swaymsg", "-q", f'[app_id="{APP_ID}"] focus'])
        self.window.present()


def main():
    return App().run()
