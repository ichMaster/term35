#!/bin/sh
# Show or hide the on-screen keyboard. Called by the "kbd" button of the bar.
# Hiding ends the program, so it uses no memory and never opens by itself.
osk() { busctl --user "$1" sm.puri.OSK0 /sm/puri/OSK0 sm.puri.OSK0 "$2" $3 2>/dev/null; }

if [ "$(osk get-property Visible)" = "b true" ]; then
    exec pkill -x squeekboard
fi
if ! pgrep -x squeekboard > /dev/null; then
    # Own layouts: Ukrainian for terminal windows, which squeekboard does not have.
    export SQUEEKBOARD_KEYBOARDSDIR="$HOME/.local/share/squeekboard/keyboards"
    squeekboard-restyled > /dev/null 2>&1 &
fi
# The program needs a moment before it accepts the call.
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
    osk call SetVisible "b true" && exit 0
    sleep 0.2
done
