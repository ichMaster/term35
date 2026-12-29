"""Bluetooth devices through BlueZ on the system D-Bus. No GTK in this module."""

from collections import namedtuple

from gi.repository import Gio, GLib

BLUEZ = "org.bluez"
ADAPTER = "org.bluez.Adapter1"
DEVICE = "org.bluez.Device1"
AGENT_PATH = "/io/github/ichmaster/Bluetooth/agent"
SEARCH_SECONDS = 60

AGENT_XML = """
<node><interface name="org.bluez.Agent1">
  <method name="Release"/>
  <method name="Cancel"/>
  <method name="RequestPinCode"><arg type="o" direction="in"/><arg type="s" direction="out"/></method>
  <method name="RequestPasskey"><arg type="o" direction="in"/><arg type="u" direction="out"/></method>
  <method name="DisplayPinCode"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
  <method name="DisplayPasskey">
    <arg type="o" direction="in"/><arg type="u" direction="in"/><arg type="q" direction="in"/></method>
  <method name="RequestConfirmation"><arg type="o" direction="in"/><arg type="u" direction="in"/></method>
  <method name="RequestAuthorization"><arg type="o" direction="in"/></method>
  <method name="AuthorizeService"><arg type="o" direction="in"/><arg type="s" direction="in"/></method>
</interface></node>
"""

KINDS = {"audio-headset": "headphones", "audio-headphones": "headphones", "audio-card": "speaker",
         "input-keyboard": "keyboard", "input-mouse": "mouse", "input-gaming": "game controller",
         "phone": "phone", "computer": "computer"}

Device = namedtuple("Device", "path name kind paired connected")


def explain(error, name):
    """Plain words for the BlueZ errors that happen in normal use."""
    remote = Gio.DBusError.get_remote_error(error) or ""
    text = error.message.split(": ", 1)[-1] if remote else error.message
    short = remote.rsplit(".", 1)[-1]
    if short in ("AuthenticationFailed", "AuthenticationRejected", "AuthenticationCanceled"):
        return f"{name} refused pairing. Put it in pairing mode and try again."
    if short in ("ConnectionAttemptFailed", "AuthenticationTimeout", "NoReply") or "page-timeout" in text:
        return f"{name} does not answer. Is it on, close, and in pairing mode?"
    if "profile-unavailable" in text:
        return f"{name}: the sound service is not ready for it. Try again."
    return f"{name}: {text}"


class Bluetooth:
    """`changed()` is called when devices or the state change, `message(text)` with
    something to show. Both run on the GLib main loop."""

    def __init__(self, changed, message):
        self.changed = changed
        self.message = message
        self.busy = None            # path of the device that is being connected
        self.order = {}             # path -> number, so that rows never move
        self.timer = 0
        self.manager = Gio.DBusObjectManagerClient.new_for_bus_sync(
            Gio.BusType.SYSTEM, Gio.DBusObjectManagerClientFlags.NONE, BLUEZ, "/", None, None, None)
        self.bus = self.manager.get_connection()
        for signal in ("object-added", "object-removed", "interface-added", "interface-removed",
                       "interface-proxy-properties-changed"):
            self.manager.connect(signal, lambda *_: self.changed())
        info = Gio.DBusNodeInfo.new_for_xml(AGENT_XML).interfaces[0]
        self.bus.register_object(AGENT_PATH, info, self.on_agent, None, None)

    # State

    def proxy(self, path, interface):
        return self.manager.get_interface(path, interface)

    def adapter(self):
        for item in self.manager.get_objects():
            found = item.get_interface(ADAPTER)
            if found:
                return found
        return None

    @staticmethod
    def value(proxy, name, default=None):
        found = proxy.get_cached_property(name) if proxy else None
        return default if found is None else found.unpack()

    def powered(self):
        return self.value(self.adapter(), "Powered", False)

    def searching(self):
        return self.value(self.adapter(), "Discovering", False)

    def devices(self):
        found = []
        for item in self.manager.get_objects():
            proxy = item.get_interface(DEVICE)
            if not proxy:
                continue
            paired = self.value(proxy, "Paired", False)
            name = self.value(proxy, "Name")
            # Devices without a name are mostly the changing addresses that
            # phones and headphones broadcast; they cannot be told apart.
            if not name and not paired:
                continue
            path = proxy.get_object_path()
            self.order.setdefault(path, len(self.order))
            found.append(Device(path, name or self.value(proxy, "Address", "?"),
                                KINDS.get(self.value(proxy, "Icon", ""), "device"),
                                paired, self.value(proxy, "Connected", False)))
        return sorted(found, key=lambda d: (not d.paired, self.order[d.path]))

    def device(self, path):
        return next((d for d in self.devices() if d.path == path), None)

    # Calls

    def call(self, proxy, method, done, args=None, seconds=30):
        def finished(source, result):
            try:
                source.call_finish(result)
            except GLib.Error as error:
                done(error)
            else:
                done(None)
        proxy.call(method, args, Gio.DBusCallFlags.NONE, seconds * 1000, None, finished)

    def set(self, path, interface, name, value, done):
        def finished(bus, result):
            try:
                bus.call_finish(result)
            except GLib.Error as error:
                done(error)
            else:
                done(None)
        self.bus.call(BLUEZ, path, "org.freedesktop.DBus.Properties", "Set",
                      GLib.Variant("(ssv)", (interface, name, value)), None,
                      Gio.DBusCallFlags.NONE, 10000, None, finished)

    # Actions

    def start(self, then):
        """Register for pairing, switch the adapter on, then call `then`."""
        adapter = self.adapter()
        if not adapter:
            self.message("No Bluetooth adapter found.")
            return
        # DisplayOnly: headphones pair without a question, and a keyboard gets a
        # code to type.
        self.bus.call(BLUEZ, "/org/bluez", "org.bluez.AgentManager1", "RegisterAgent",
                      GLib.Variant("(os)", (AGENT_PATH, "DisplayOnly")), None,
                      Gio.DBusCallFlags.NONE, 10000, None, self.on_registered)
        if self.powered():
            then()
        else:
            self.set(adapter.get_object_path(), ADAPTER, "Powered", GLib.Variant("b", True),
                     lambda error: self.message(f"Bluetooth stays off: {error.message}") if error
                     else then())

    def on_registered(self, bus, result):
        try:
            bus.call_finish(result)
        except GLib.Error as error:
            self.message(f"Pairing is not available: {error.message}")

    def search(self):
        def started(error):
            if error and "InProgress" not in (Gio.DBusError.get_remote_error(error) or ""):
                self.message(f"Search failed: {error.message}")
            self.changed()
        self.stop_timer()
        self.timer = GLib.timeout_add_seconds(SEARCH_SECONDS, self.on_time)
        self.call(self.adapter(), "StartDiscovery", started)

    def on_time(self):
        self.timer = 0
        self.stop_search()
        return GLib.SOURCE_REMOVE

    def stop_timer(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def stop_search(self, then=None):
        self.stop_timer()
        if self.searching():
            self.call(self.adapter(), "StopDiscovery", lambda _error: then and then())
        elif then:
            then()

    def activate(self, path):
        """Pair, connect or disconnect, whichever is next for this device."""
        device = self.device(path)
        if not device or self.busy:
            return
        self.busy = path
        proxy = self.proxy(path, DEVICE)

        def end(error):
            self.busy = None
            if error and "AlreadyConnected" not in (Gio.DBusError.get_remote_error(error) or ""):
                self.message(explain(error, device.name))
            else:
                self.message(f"{device.name}: {'disconnected' if device.connected else 'connected'}")
            self.changed()

        def connect(error=None):
            if error and "AlreadyExists" not in (Gio.DBusError.get_remote_error(error) or ""):
                end(error)
                return
            self.message(f"{device.name}: connecting")
            self.call(proxy, "Connect", end, seconds=40)

        def paired(error):
            if error:
                connect(error)
                return
            # Trusted devices may connect again by themselves later.
            self.set(path, DEVICE, "Trusted", GLib.Variant("b", True), lambda _error: connect())

        def begin():
            if device.connected:
                self.call(proxy, "Disconnect", end)
            elif device.paired:
                connect()
            else:
                self.message(f"{device.name}: pairing")
                self.call(proxy, "Pair", paired, seconds=60)

        # A running search takes radio time and makes connecting fail more often.
        self.stop_search(begin)
        self.changed()

    def forget(self, path):
        device = self.device(path)
        if not device or not device.paired or self.busy:
            return
        self.call(self.adapter(), "RemoveDevice",
                  lambda error: self.message(explain(error, device.name) if error
                                             else f"{device.name}: forgotten"),
                  GLib.Variant("(o)", (path,)))

    # Pairing questions from BlueZ

    def on_agent(self, _bus, _sender, _path, _interface, method, args, invocation):
        args = args.unpack()
        if method in ("Release", "Cancel"):
            invocation.return_value(None)
        elif not args or args[0] != self.busy:
            # Only the device chosen on the screen may pair.
            invocation.return_dbus_error("org.bluez.Error.Rejected", "not requested here")
        elif method in ("DisplayPinCode", "DisplayPasskey"):
            code = args[1] if method == "DisplayPinCode" else f"{args[1]:06d}"
            self.message(f"Type {code} on the device, then Enter")
            invocation.return_value(None)
        elif method == "RequestPinCode":
            invocation.return_value(GLib.Variant("(s)", ("0000",)))     # old headsets
        elif method == "RequestPasskey":
            invocation.return_value(GLib.Variant("(u)", (0,)))
        else:
            invocation.return_value(None)
