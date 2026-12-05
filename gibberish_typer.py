"""gibberish-typer: types randomly generated, pronounceable gibberish on Windows."""

import random

CONSONANTS = "bcdfghjklmnprstv"
VOWELS = "aeiou"
CODAS = "lrnsmnd"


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
