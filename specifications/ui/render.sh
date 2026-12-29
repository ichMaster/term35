#!/bin/bash
# Makes a PNG file from each screen in mockups.html, twice the real size. Needs Google Chrome on a Mac.
# Usage: ./render.sh [screen ...]    without names: all screens
cd "$(dirname "$0")" || exit 1
chrome="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

render() {
    rm -f "$1.png"
    "$chrome" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$work/$1" --window-size=512,384 \
        --force-device-scale-factor=2 --screenshot="$PWD/$1.png" "file://$PWD/mockups.html#$1" >/dev/null 2>&1 &
    local browser=$!
    for _ in $(seq 60); do sleep 0.5; [ -s "$1.png" ] && break; done
    sleep 1; kill "$browser" 2>/dev/null; wait "$browser" 2>/dev/null     # Chrome does not always end by itself
    [ -s "$1.png" ] || echo "not made: $1"
}

screens=("$@")
[ $# -gt 0 ] || screens=($(grep -o '<section class="screen" id="[a-z-]*"' mockups.html | cut -d'"' -f4))
for ((i = 0; i < ${#screens[@]}; i += 5)); do
    for screen in "${screens[@]:i:5}"; do render "$screen" & done
    wait
done
