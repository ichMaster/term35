#!/bin/sh
# Started by Sway (bar block in ~/.config/sway/config).
# GTK asks xdg-desktop-portal for settings at startup. The portal is started by
# D-Bus and needs the display address; without it the request runs into a
# timeout and the bar stays invisible for about half a minute.
dbus-update-activation-environment --systemd WAYLAND_DISPLAY SWAYSOCK XDG_CURRENT_DESKTOP=sway
# Sway runs this script again on every reload; end the layout indicator that the
# previous bar left behind.
pkill -f 'waybar/layout\.sh'
pkill -f 'swaymsg -t subscribe -m \["input"\]'
exec waybar "$@"
