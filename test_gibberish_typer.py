# test_gibberish_typer.py
import random
from gibberish_typer import GibberishGenerator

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
