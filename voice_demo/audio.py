"""Microphone and speech through PipeWire and RHVoice. No GTK in this module.

Callbacks run in other threads.
"""

import array
import queue
import re
import subprocess
import threading
import time
import wave

RATE = 16000                # what the model expects: 16 kHz, one channel
LIMIT_SECONDS = 29          # the model accepts up to 30 s
BLOCK = RATE * 2 // 10      # bytes in 0.1 s
WAKE_SECONDS = 1.5          # silence played before the first word


def has_microphone():
    """Without a microphone the system records what the loudspeaker plays, so ask
    first what the default source is."""
    try:
        found = subprocess.run(["wpctl", "inspect", "@DEFAULT_AUDIO_SOURCE@"], capture_output=True, text=True)
    except OSError:
        return False
    return 'media.class = "Audio/Source' in found.stdout


class Recorder:
    """Records from the default microphone. Calls on_block() ten times a second;
    `level` is the loudest sample of that block, `peak` of the whole recording."""

    def __init__(self, on_block):
        self.on_block = on_block
        self.data = bytearray()
        self.level = self.peak = 0
        # The role makes WirePlumber switch Bluetooth headphones to the profile
        # that has a microphone.
        self.process = subprocess.Popen(
            ["pw-record", "--raw", "--format", "s16", "--rate", str(RATE), "--channels", "1",
             "--media-role", "Communication", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        while len(block := self.process.stdout.read(BLOCK)) == BLOCK:
            self.data += block
            self.level = max(map(abs, array.array("h", block)))
            self.peak = max(self.peak, self.level)
            self.on_block()

    def seconds(self):
        return len(self.data) / 2 / RATE

    def finish(self, path=None):
        """Stop, and write the recording to `path` if one is given."""
        self.process.terminate()
        self.process.wait()
        self.thread.join()
        self.process.stdout.close()
        if path:
            with wave.open(str(path), "wb") as file:
                file.setparams((1, 2, RATE, 0, "NONE", None))
                file.writeframes(self.data[:LIMIT_SECONDS * RATE * 2])


def split_sentences(text):
    """Complete sentences of a text that is still growing, and the unfinished rest."""
    *complete, rest = re.split(r"(?<=[.!?…])\s+|\n+", text)
    return [part for part in complete if part.strip()], rest


def speakable(text):
    """Without Markdown signs, which would be read aloud."""
    return re.sub(r"[*_#`~|<>]", "", text).strip()


class Speaker:
    """Reads sentences aloud one after another.

    Bluetooth headphones lose the first moment of sound after a pause. Therefore
    silence is played from wake() to rest(), and speech is mixed into it.

    on_event("speaking", sentence)  before each sentence
    on_event("silent", "")          nothing is left to say
    on_event("problem", message)
    """

    def __init__(self, folder, voice, on_event):
        self.file = str(folder / "speech.wav")
        self.voice = voice
        self.on_event = on_event
        self.queue = queue.Queue()
        self.lock = threading.Lock()
        self.turn = 0               # raised by stop(); older sentences are skipped
        self.waiting = 0            # sentences not finished yet
        self.process = None
        self.silence = None         # the process that plays silence
        self.awake_at = 0
        self.silence_file = str(folder / "silence.wav")
        with wave.open(self.silence_file, "wb") as file:
            file.setparams((1, 2, 8000, 0, "NONE", None))
            file.writeframes(bytes(8000 * 2 * 180))
        threading.Thread(target=self._work, daemon=True).start()

    def wake(self):
        """Call early, when speech is expected soon."""
        if self.silence is None:
            try:
                self.silence = subprocess.Popen(["pw-play", self.silence_file], stdin=subprocess.DEVNULL,
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                return              # speech will report the missing program
            self.awake_at = time.monotonic()

    def rest(self):
        if self.silence is not None:
            self.silence.kill()
            self.silence.wait()
            self.silence = None

    def say(self, text):
        text = speakable(text)
        if any(sign.isalnum() for sign in text):
            self.wake()
            with self.lock:
                self.waiting += 1
                self.queue.put((self.turn, text))

    def stop(self):
        with self.lock:
            self.turn += 1
            if self.process and self.process.poll() is None:
                self.process.kill()

    def _work(self):
        while True:
            turn, text = self.queue.get()
            if (self._run(turn, ["RHVoice-test", "-p", self.voice, "-o", self.file], text)
                    and self._begin(turn, text)):
                self._run(turn, ["pw-play", self.file])
            with self.lock:
                self.waiting -= 1
                silent = not self.waiting
            if silent:
                self.on_event("silent", "")

    def _begin(self, turn, text):
        while turn == self.turn and time.monotonic() < self.awake_at + WAKE_SECONDS:
            time.sleep(0.02)
        if turn == self.turn:
            self.on_event("speaking", text)
            return True
        return False

    def _run(self, turn, command, text=""):
        try:
            with self.lock:
                if turn != self.turn:
                    return False
                self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                                stderr=subprocess.PIPE)
            errors = self.process.communicate(text.encode())[1]
        except OSError as error:
            self.on_event("problem", f"{command[0]}: {error.strerror}")
            return False
        if self.process.returncode and turn == self.turn:
            self.on_event("problem", f"{command[0]}: {errors.decode(errors='replace').strip()[-200:]}")
        return self.process.returncode == 0
