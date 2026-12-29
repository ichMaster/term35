#!/bin/sh
# Print the layout of the physical keyboard, "us" or "ua", now and after every
# change. Waybar's own sway/language module goes blank as soon as the on-screen
# keyboard connects, because that device has no layout name.
show() {
    swaymsg -t get_inputs | awk '
        /"identifier"/ { physical = /Pico_Keyboard/ }
        physical && /"xkb_active_layout_index"/ { gsub(/[^0-9]/, ""); print ($0 == 1 ? "ua" : "us"); exit }'
}
show
swaymsg -t subscribe -m '["input"]' | while read -r _; do show; done
