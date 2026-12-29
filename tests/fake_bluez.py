"""A stand-in for the BlueZ service, for test_bluetooth.py. Uses python3-dbus."""

import sys

import dbus
import dbus.mainloop.glib
import dbus.service
from gi.repository import GLib

PROPERTIES = "org.freedesktop.DBus.Properties"
MANAGER = "org.freedesktop.DBus.ObjectManager"
ADAPTER, DEVICE = "org.bluez.Adapter1", "org.bluez.Device1"
nodes = {}
agent = None


class Fail(dbus.DBusException):
    def __init__(self, name, text):
        super().__init__(text, name="org.bluez.Error." + name)


class Node(dbus.service.Object):
    def __init__(self, bus, path, interface, values):
        super().__init__(bus, path)
        self.path, self.interface, self.values = path, interface, values
        nodes[path] = self
        root.InterfacesAdded(path, {interface: values})

    def put(self, **values):
        self.values.update(values)
        self.PropertiesChanged(self.interface, values, [])

    @dbus.service.method(PROPERTIES, "s", "a{sv}")
    def GetAll(self, _interface):
        return self.values

    @dbus.service.method(PROPERTIES, "ssv")
    def Set(self, _interface, name, value):
        self.put(**{str(name): value})

    @dbus.service.signal(PROPERTIES, "sa{sv}as")
    def PropertiesChanged(self, interface, changed, invalidated):
        pass


class Adapter(Node):
    @dbus.service.method(ADAPTER)
    def StartDiscovery(self):
        if not self.values["Powered"]:
            raise Fail("NotReady", "Resource Not Ready")
        self.put(Discovering=True)
        for number, (name, icon) in enumerate((("AirPods", "audio-headset"), ("Keys", "input-keyboard"),
                                               ("Refuses", "phone"), (None, None))):
            path = f"/org/bluez/hci0/dev_{number}"
            if path not in nodes:
                values = {"Address": f"00:00:00:00:00:0{number}", "Paired": False, "Connected": False,
                          "Trusted": False}
                if name:
                    values.update(Name=name, Icon=icon)
                Device(self.connection, path, DEVICE, values)

    @dbus.service.method(ADAPTER)
    def StopDiscovery(self):
        self.put(Discovering=False)

    @dbus.service.method(ADAPTER, "o")
    def RemoveDevice(self, path):
        nodes.pop(path).remove_from_connection()
        root.InterfacesRemoved(path, [DEVICE])


class Device(Node):
    @dbus.service.method(DEVICE, async_callbacks=("ok", "failed"))
    def Pair(self, ok, failed):
        def finish(*_):
            self.put(Paired=True)
            ok()
        if nodes["/org/bluez/hci0"].values["Discovering"]:
            failed(Fail("InProgress", "still searching"))
        elif self.values["Name"] == "Refuses":
            failed(Fail("AuthenticationFailed", "Authentication Failed"))
        elif self.values["Name"] == "Keys":
            agent.DisplayPasskey(dbus.ObjectPath(self.path), dbus.UInt32(1234), dbus.UInt16(0),
                                 dbus_interface="org.bluez.Agent1", reply_handler=finish, error_handler=failed)
        else:
            # A second device asks at the same time; the page must refuse it.
            agent.RequestAuthorization(dbus.ObjectPath("/org/bluez/hci0/dev_2"), dbus_interface="org.bluez.Agent1",
                                       reply_handler=lambda: failed(Fail("Failed", "stranger accepted")),
                                       error_handler=lambda error: finish() if error.get_dbus_name() ==
                                       "org.bluez.Error.Rejected" else failed(error))

    @dbus.service.method(DEVICE)
    def Connect(self):
        if not (self.values["Paired"] and self.values["Trusted"]):
            raise Fail("Failed", "not paired and trusted")
        self.put(Connected=True)

    @dbus.service.method(DEVICE)
    def Disconnect(self):
        self.put(Connected=False)


class Agents(dbus.service.Object):
    @dbus.service.method("org.bluez.AgentManager1", "os", sender_keyword="sender")
    def RegisterAgent(self, path, _capability, sender):
        global agent
        agent = bus.get_object(sender, path, introspect=False)


class Root(dbus.service.Object):
    @dbus.service.method(MANAGER, out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self):
        return dbus.Dictionary({dbus.ObjectPath(p): {n.interface: n.values} for p, n in nodes.items()},
                               signature="oa{sa{sv}}")

    @dbus.service.signal(MANAGER, "oa{sa{sv}}")
    def InterfacesAdded(self, path, interfaces):
        pass

    @dbus.service.signal(MANAGER, "oas")
    def InterfacesRemoved(self, path, interfaces):
        pass


dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus = dbus.bus.BusConnection(sys.argv[1])
root = Root(bus, "/")
Agents(bus, "/org/bluez")
Adapter(bus, "/org/bluez/hci0", ADAPTER, {"Powered": False, "Discovering": False})
name = dbus.service.BusName("org.bluez", bus)
print("ready", flush=True)
GLib.MainLoop().run()
