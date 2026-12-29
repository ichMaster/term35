"""Stands in for gemma_worker.py in tests: same protocol, no model."""

import json
import sys
import threading
import time

stop = threading.Event()


def emit(event, **data):
    print(json.dumps({"event": event, **data}, ensure_ascii=False), flush=True)


def answer(text):
    for word in text.split():
        if stop.is_set():
            break
        emit("text", text=word + " ")
        time.sleep(0.05)
    emit("done", stopped=stop.is_set(), tokens=len(text))


emit("ready", model="fake", limit=100)
print("a library message that is not an event", flush=True)
for line in sys.stdin:
    message = json.loads(line)
    if message["command"] == "send":
        if message["text"] == "crash":
            sys.exit(3)
        stop.clear()
        threading.Thread(target=answer, args=(message["text"],), daemon=True).start()
    elif message["command"] == "transcribe":
        emit("transcript", text=f"{message['language']}: {message['path']}", stopped=False)
    elif message["command"] == "stop":
        stop.set()
