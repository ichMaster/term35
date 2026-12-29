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
LIMIT_SECONDS = 300         # of one dictation; its text must fit into the context of the model
BLOCK = RATE * 2 // 10      # bytes in 0.1 s
# The model accepts up to 30 s at a time, so a dictation is cut into pieces. In blocks:
PIECE_MIN, PIECE_MAX = 100, 200
PAUSE = 3
SILENT = 150                # a piece without a louder sample than this has no speech
WAKE_SECONDS = 1.5          # silence played before the first word
# Ukrainian voices of RHVoice with their greetings, and for each the voice that reads
# English words, if the package rhvoice-english is installed.
VOICES = {"natalia": "Привіт! Я Наталія.", "marianna": "Привіт! Я Маріанна.",
          "anatol": "Привіт! Я Анатоль.", "volodymyr": "Привіт! Я Володимир."}
ENGLISH_VOICES = {"natalia": "slt", "marianna": "clb", "anatol": "bdl", "volodymyr": "alan"}


def has_microphone():
    """Without a microphone the system records what the loudspeaker plays, so ask
    first what the default source is."""
    try:
        found = subprocess.run(["wpctl", "inspect", "@DEFAULT_AUDIO_SOURCE@"], capture_output=True, text=True)
    except OSError:
        return False
    return 'media.class = "Audio/Source' in found.stdout


def find_cut(levels):
    """Where to end a piece, given the loudness of its blocks: in the first pause after
    10 s, or at the quietest moment if 20 s pass without one. 0 means: not yet."""
    levels = levels[:PIECE_MAX]
    for end in range(PIECE_MIN, len(levels) + 1):
        if max(levels[end - PAUSE:end]) < 0.08 * max(levels[:end]):
            return end - 1
    if len(levels) < PIECE_MAX:
        return 0
    return 1 + min(range(PIECE_MIN, PIECE_MAX - 2), key=lambda start: sum(levels[start:start + 3]))


def write_wav(path, data):
    """A recording for the model, with a second of silence at its end. Without it, when a
    recording ends within a word, the model goes on with the text of its instruction."""
    with wave.open(str(path), "wb") as file:
        file.setparams((1, 2, RATE, 0, "NONE", None))
        file.writeframes(data + bytes(RATE * 2))


class Recorder:
    """Records from the default microphone. Calls on_block() ten times a second;
    `levels` has the loudest sample of each block, `peak` of the whole recording."""

    def __init__(self, on_block):
        self.on_block = on_block
        self.data = bytearray()
        self.levels = []
        self.peak = 0
        self.taken = 0              # blocks that next_piece() has returned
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
            self.levels.append(max(map(abs, array.array("h", block))))
            self.peak = max(self.peak, self.levels[-1])
            self.on_block()

    def seconds(self):
        return len(self.levels) / 10

    def next_piece(self, final=False):
        """Sound that is ready for the model, or None. `final` also returns the rest;
        call it again until it returns None. Pieces without speech are left out."""
        while True:
            waiting = self.levels[self.taken:]
            size = find_cut(waiting) or (len(waiting) if final else 0)
            if not size:
                return None
            start, self.taken = self.taken, self.taken + size
            if max(waiting[:size]) > max(SILENT, 0.05 * self.peak):
                return bytes(self.data[start * BLOCK:self.taken * BLOCK])

    def finish(self):
        self.process.terminate()
        self.process.wait()
        self.thread.join()
        self.process.stdout.close()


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
        if self.silence is None or self.silence.poll() is not None:     # the file has an end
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
            voices = "+".join(filter(None, (self.voice, ENGLISH_VOICES.get(self.voice))))
            if (self._run(turn, ["RHVoice-test", "-p", voices, "-o", self.file], text)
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
