"""Speech from the microphone as text, recognised by the language model. No GTK in
this module; all methods are to be called from one thread."""

import time

from .audio import LIMIT_SECONDS, Recorder, has_microphone, write_wav

NO_SOUND_SECONDS = 8
LANGUAGES = ("Ukrainian", "English")


class Dictation:
    """The recording is cut into pieces of 10-20 s in pauses between words, and each is
    recognised while the dictation goes on.

    later(function)                   calls it soon in the thread of the window
    after(seconds, function, *args)   calls it there after a time
    on_sound()                        ten times a second while recording
    on_text(text)                     a recognised piece
    on_end(problem)                   everything is recognised, or it was cancelled;
                                      problem is a text or None
    """

    def __init__(self, model, folder, later, after, on_sound, on_text, on_end):
        self.model = model
        self.folder = folder
        self.later, self.after = later, after
        self.on_sound, self.on_text, self.on_end = on_sound, on_text, on_end
        self.language = LANGUAGES[0]
        self.recorder = None
        self.pieces = []            # recordings for the model, oldest first
        self.transcribing = False   # it works on pieces[0]
        self.running = False
        self.cancelled = False
        self.problem = None

    def start(self):
        """Returns a problem or None."""
        if not has_microphone():
            return "No microphone. Ctrl+B opens the list of headphones."
        try:
            self.recorder = Recorder(lambda: self.later(self._on_block))
        except OSError as error:
            return f"pw-record: {error.strerror}"
        self.running = True
        self.cancelled = False
        self.problem = None
        self.after(NO_SOUND_SECONDS, self._check_sound, self.recorder)
        return None

    def finish(self):
        """The end of the dictation. The rest is recognised, then comes on_end."""
        recorder = self._end_recording()
        if not recorder.peak:
            self.problem = "The recording is silent."
        while piece := recorder.next_piece(final=True):
            self._add(piece)
        self._check_end()

    def cancel(self, problem=None):
        self.problem = problem
        self.cancelled = True
        if self.recorder:
            self._end_recording()
        while len(self.pieces) > self.transcribing:
            self.pieces.pop().unlink(missing_ok=True)
        if self.transcribing:
            self.model.stop()       # on_transcript follows
        self._check_end()

    def on_transcript(self, text, stopped=False):
        """For the transcript event of the model."""
        self.transcribing = False
        self.pieces.pop(0).unlink(missing_ok=True)
        if text and not stopped and not self.cancelled:
            self.on_text(text)
        self._next()
        self._check_end()

    def on_error(self, message):
        """For an error event of the model during a dictation."""
        self.transcribing = False
        self.cancel(message)

    def _on_block(self):
        if self.recorder:
            if piece := self.recorder.next_piece():
                self._add(piece)
            self.on_sound()
            if self.recorder.seconds() >= LIMIT_SECONDS:
                self.finish()

    def _check_sound(self, recorder):
        if recorder is self.recorder and not recorder.peak:
            self.cancel("The microphone gives no sound.")

    def _end_recording(self):
        recorder, self.recorder = self.recorder, None
        recorder.finish()
        return recorder

    def _add(self, data):
        path = self.folder / f"piece-{time.monotonic_ns()}.wav"
        write_wav(path, data)
        self.pieces.append(path)
        self._next()

    def _next(self):
        if self.pieces and not self.transcribing:
            self.transcribing = True
            self.model.transcribe(self.pieces[0], self.language)

    def _check_end(self):
        if self.running and not self.recorder and not self.pieces:
            self.running = False
            self.on_end(self.problem)
