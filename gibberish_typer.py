"""gibberish-typer: types randomly generated, pronounceable gibberish on Windows."""

import random
import threading
import time

CONSONANTS = "bcdfghjklmnprstv"
VOWELS = "aeiou"
CODAS = "lrnsmnd"

# Typing cadence in seconds. Mean letter delay 0.050 s plus word-boundary
# costs average out to roughly 200 WPM (~16.7 characters per second).
LETTER_DELAY_RANGE = (0.028, 0.072)
SPACE_DELAY_RANGE = (0.045, 0.095)
EXTRA_PAUSE_CHANCE = 0.30
EXTRA_PAUSE_RANGE = (0.050, 0.150)


class GibberishGenerator:
    """Generates pronounceable gibberish words one at a time.

    Words are built from 1-3 random syllables (onset consonant + vowel +
    optional coda), so they read like real words without coming from a
    dictionary. Only the immediately previous word is remembered, to avoid
    back-to-back repeats.
    """

    def __init__(self, seed=None):
        self._rng = random.Random(seed)
        self._last_word = ""

    def next_word(self):
        rng = self._rng
        while True:
            syllable_count = rng.randint(1, 3)
            parts = []
            for i in range(syllable_count):
                if not (i == 0 and rng.random() < 0.30):
                    parts.append(rng.choice(CONSONANTS))
                parts.append(rng.choice(VOWELS))
                if rng.random() < 0.30:
                    parts.append(rng.choice(CODAS))
            candidate = "".join(parts)
            if 2 <= len(candidate) <= 9 and candidate != self._last_word:
                self._last_word = candidate
                return candidate


class TypingController:
    """Types gibberish into a ``typer`` on a background worker thread.

    ``typer`` needs a single method ``type_char(ch)``. ``rng`` and ``sleep``
    are injectable so tests can run deterministically and fast.

    ``toggle()`` starts typing when idle; when already typing it requests a
    finish: the worker completes the in-progress word, then stops.
    """

    def __init__(self, generator, typer, rng=None, sleep=time.sleep):
        self._generator = generator
        self._typer = typer
        self._rng = rng if rng is not None else random.Random()
        self._sleep = sleep
        self._state = "idle"
        self._finish = False
        self._thread = None

    @property
    def state(self):
        return self._state

    def toggle(self):
        if self._state == "idle":
            self._finish = False
            self._state = "typing"
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
            return "typing"
        self._finish = True
        return "idle"

    def stop(self):
        self._finish = True

    def _run(self):
        while not self._finish:
            word = self._generator.next_word()
            for ch in word:
                self._typer.type_char(ch)
                self._sleep(self._rng.uniform(*LETTER_DELAY_RANGE))
            if self._finish:
                break
            self._typer.type_char(" ")
            self._sleep(self._rng.uniform(*SPACE_DELAY_RANGE))
            if self._finish:
                break
            if self._rng.random() < EXTRA_PAUSE_CHANCE:
                self._sleep(self._rng.uniform(*EXTRA_PAUSE_RANGE))
        self._state = "idle"
