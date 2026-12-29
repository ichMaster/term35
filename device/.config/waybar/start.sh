#!/bin/sh
# Started by Sway (bar block in ~/.config/sway/config).
# GTK asks xdg-desktop-portal for settings at startup. The portal is started by
# D-Bus and needs the display address; without it the request runs into a
# timeout and the bar stays invisible for about half a minute.
dbus-update-activation-environment --systemd WAYLAND_DISPLAY SWAYSOCK XDG_CURRENT_DESKTOP=sway
exec waybar "$@"
