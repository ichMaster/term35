#!/bin/bash
# Open the local LLM chat in its own terminal window (term35 project).
# If the chat is already open, switch to it: two copies of the model would
# take more than 3 GB of the 4 GB of memory.
# Started by ~/.local/share/applications/llm-chat.desktop

if [ "$1" != "--inside" ]; then
    swaymsg -q '[app_id="llm-chat"] focus' 2>/dev/null && exit 0
    exec foot --app-id=llm-chat --title="LLM chat" "$0" --inside
fi

echo "Loading Gemma 4 E2B..."
echo "The first answer after power-on can take up to a minute."
start=$SECONDS
# LiteRT-LM reads the weights from the SD card (about 24 MB/s) only when the
# first question arrives. Read them now, in the background, while the user types.
cat ~/llm/models/*[0-9].xnnpack_cache > /dev/null 2>&1 &
~/llm/venv/bin/litert-lm run ~/llm/models/gemma-4-E2B-it.litertlm --backend cpu
code=$?

# Keep the window open if the chat failed or ended at once, so that the error
# can be read. litert-lm can return 0 after an error, hence the time check.
if [ $code -ne 0 ] || [ $((SECONDS - start)) -lt 15 ]; then
    read -r -p "Chat ended (code $code). Press Enter to close."
fi
