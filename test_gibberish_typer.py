# test_gibberish_typer.py
import random
import pytest
from pynput import keyboard
from gibberish_typer import (GibberishGenerator, TypingController,
                             LETTER_DELAY_RANGE, SPACE_DELAY_RANGE,
                             EXTRA_PAUSE_RANGE, parse_hotkey)

def test_words_are_lowercase_letters_only():
    g = GibberishGenerator(seed=42)
    for _ in range(500):
        w = g.next_word()
        assert w.islower() and w.isalpha(), repr(w)

def test_word_lengths_are_two_to_nine():
    g = GibberishGenerator(seed=7)
    lengths = {len(g.next_word()) for _ in range(500)}
    assert min(lengths) >= 2 and max(lengths) <= 9

def test_no_immediate_repeats():
    g = GibberishGenerator(seed=1)
    prev = g.next_word()
    for _ in range(500):
        w = g.next_word()
        assert w != prev
        prev = w

def test_produces_variety():
    g = GibberishGenerator(seed=99)
    words = [g.next_word() for _ in range(300)]
    assert len(set(words)) > 150

# --- Task 2: TypingController ---

class RecordTyper:
    def __init__(self, on_char=None):
        self.chars = []
        self._on_char = on_char
    def type_char(self, ch):
        self.chars.append(ch)
        if self._on_char:
            self._on_char(len(self.chars))

def test_typed_text_is_words_separated_by_spaces():
    gen = GibberishGenerator(seed=5)
    rt = RecordTyper()
    ctrl = TypingController(gen, rt, rng=random.Random(5), sleep=lambda s: None)
    assert ctrl.toggle() == "typing"
    # let the worker finish one word + space, then stop
    import time
    deadline = time.time() + 5
    while "".join(rt.chars).count(" ") < 2 and time.time() < deadline:
        time.sleep(0.01)
    ctrl.stop()
    text = "".join(rt.chars)
    words = text.split(" ")
    assert len(words) >= 3
    assert all(w.isalpha() and 2 <= len(w) <= 9 for w in words[:-1] or words)

def test_finish_request_completes_current_word_then_stops():
    gen = GibberishGenerator(seed=5)
    first_word = gen.next_word()
    rt = RecordTyper()
    # Fresh same-seed generator so `first_word` is the word the controller types.
    ctrl = TypingController(GibberishGenerator(seed=5), rt, rng=random.Random(5), sleep=lambda s: None)
    # request finish as soon as the first word is half typed
    half = len(first_word) // 2
    rt._on_char = lambda n: ctrl.toggle() if n == half else None
    ctrl.toggle()
    import time
    deadline = time.time() + 5
    while rt._on_char and time.time() < deadline:
        time.sleep(0.01)
    time.sleep(0.2)
    text = "".join(rt.chars)
    assert text.startswith(first_word), text      # current word completed
    assert text.count(" ") <= 1                   # at most the trailing check space
    assert len(text) <= len(first_word) + 1

def test_idle_after_stop_and_restartable():
    gen = GibberishGenerator(seed=5)
    rt = RecordTyper()
    ctrl = TypingController(gen, rt, rng=random.Random(5), sleep=lambda s: None)
    assert ctrl.toggle() == "typing"
    ctrl.stop()
    import time
    deadline = time.time() + 5
    while ctrl.state != "idle" and time.time() < deadline:
        time.sleep(0.01)
    assert ctrl.state == "idle"
    assert ctrl.toggle() == "typing"   # restart works

# --- Task 3: hotkey parsing ---

def test_parse_hotkey_defaults_and_case_insensitive():
    assert parse_hotkey("F8") is keyboard.Key.f8
    assert parse_hotkey("f8") is keyboard.Key.f8
    assert parse_hotkey("F24") is keyboard.Key.f24

def test_parse_hotkey_invalid_raises():
    for bad in ["F0", "F25", "a", "", "ctrl", "F-8"]:
        with pytest.raises(ValueError):
            parse_hotkey(bad)
