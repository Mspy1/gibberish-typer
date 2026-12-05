"""gibberish-typer: types randomly generated, pronounceable gibberish on Windows."""

import argparse
import argparse
import random
import re
import sys
import threading
import time

from pynput import keyboard

CONSONANTS = "bcdfghjklmnprstv"
VOWELS = "aeiou"
CODAS = "lrnsmnd"

DEFAULT_HOTKEY = "F8"
_HOTKEY_RE = re.compile(r"[Ff]([1-9]|1[0-9]|2[0-4])")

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


def parse_hotkey(name):
    """Map ``"F8"`` (case-insensitive, ``F1``..``F24``) to a ``keyboard.Key``.

    Raises ``ValueError`` for anything else.
    """
    match = _HOTKEY_RE.fullmatch(str(name).strip())
    if match is None:
        raise ValueError(f"invalid hotkey: {name!r}; use F1..F24")
    key = getattr(keyboard.Key, "f" + match.group(1), None)
    if key is None:
        raise ValueError(f"invalid hotkey: {name!r}; use F1..F24")
    return key


class PynputTyper:
    """Types characters into the focused window via ``pynput``."""

    def __init__(self):
        self._controller = keyboard.Controller()

    def type_char(self, ch):
        self._controller.type(ch)


def _run_console(controller, hotkey_string):
    listener = keyboard.GlobalHotKeys({hotkey_string: controller.toggle})
    listener.start()
    print("Gibberish Typer is running.")
    print("Press the hotkey to start/stop typing; press Ctrl+C to quit.")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        controller.stop()
        listener.stop()


def _run_gui(tk, controller, hotkey_string):
    root = tk.Tk()
    root.title("Gibberish Typer")
    root.geometry("260x130+120+120")
    root.resizable(False, False)

    status = tk.Label(root, text="Idle", width=30, height=2)
    status.pack(padx=12, pady=(12, 6))

    def on_toggle():
        state = controller.toggle()
        root.after(0, lambda: status.config(text="Typing…" if state == "typing" else "Idle"))

    listener = keyboard.GlobalHotKeys({hotkey_string: on_toggle})
    listener.start()

    def quit_app():
        controller.stop()
        listener.stop()
        root.destroy()

    buttons = tk.Frame(root)
    buttons.pack(pady=8)
    tk.Button(buttons, text="Minimize", width=10,
              command=root.iconify).pack(side="left", padx=5)
    tk.Button(buttons, text="Exit", width=10,
              command=quit_app).pack(side="left", padx=5)

    root.protocol("WM_DELETE_WINDOW", quit_app)
    root.mainloop()


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="gibberish-typer",
        description="Types randomly generated gibberish into the focused text field.",
    )
    parser.add_argument(
        "--hotkey",
        default=DEFAULT_HOTKEY,
        metavar="KEY",
        help="function key that toggles typing, F1..F24 (default: %(default)s)",
    )
    args = parser.parse_args(argv)

    try:
        key = parse_hotkey(args.hotkey)
    except ValueError as exc:
        print(f"gibberish-typer: {exc}", file=sys.stderr)
        return 2

    controller = TypingController(GibberishGenerator(), PynputTyper())
    hotkey_string = "<{}>".format(key.name.lower())

    try:
        import tkinter as tk
    except ImportError:
        tk = None

    if tk is None:
        _run_console(controller, hotkey_string)
    else:
        _run_gui(tk, controller, hotkey_string)
    return 0


if __name__ == "__main__":
    sys.exit(main())

