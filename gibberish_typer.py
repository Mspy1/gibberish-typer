"""gibberish-typer: types randomly generated, pronounceable gibberish on Windows."""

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

    DEFAULT_WPM = 200
    MIN_WPM = 50
    MAX_WPM = 350

    def __init__(self, generator, typer, rng=None, sleep=None):
        self._generator = generator
        self._typer = typer
        self._rng = rng if rng is not None else random.Random()
        self._lock = threading.Lock()
        self._finish = threading.Event()
        self._abort = threading.Event()
        self._sleep = self._abort.wait if sleep is None else sleep
        self._thread = None
        self._speed = self.DEFAULT_WPM

    @property
    def state(self):
        with self._lock:
            if self._thread is None:
                return "idle"
            return "finishing" if self._finish.is_set() else "typing"

    def set_speed(self, wpm):
        if not self.MIN_WPM <= wpm <= self.MAX_WPM:
            raise ValueError(f"typing speed must be between {self.MIN_WPM} and {self.MAX_WPM} WPM")
        with self._lock:
            self._speed = wpm

    def finish_word(self):
        with self._lock:
            if self._thread is not None:
                self._finish.set()

    def toggle(self):
        with self._lock:
            if self._thread is not None:
                self._finish.set()
                return "idle"
            self._finish.clear()
            self._abort.clear()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
            return "typing"

    def stop(self):
        """Abort typing and wait for any in-flight character to finish."""
        worker = self._request_abort()
        if worker is not None and worker is not threading.current_thread():
            worker.join()

    def _request_abort(self):
        with self._lock:
            self._finish.set()
            self._abort.set()
            return self._thread

    def _pause(self, delay_range):
        with self._lock:
            speed = self._speed
        self._sleep(self._rng.uniform(*delay_range) * self.DEFAULT_WPM / speed)

    def _run(self):
        try:
            while not self._finish.is_set():
                word = self._generator.next_word()
                if self._finish.is_set():
                    break
                for ch in word:
                    if self._abort.is_set():
                        return
                    if self._typer.type_char(ch) is False:
                        return
                    self._pause(LETTER_DELAY_RANGE)
                if self._finish.is_set():
                    break
                if self._typer.type_char(" ") is False:
                    return
                self._pause(SPACE_DELAY_RANGE)
                if not self._finish.is_set() and self._rng.random() < EXTRA_PAUSE_CHANCE:
                    self._pause(EXTRA_PAUSE_RANGE)
        except Exception as exc:
            print(f"gibberish-typer: typing stopped: {exc}", file=sys.stderr)
        finally:
            with self._lock:
                self._thread = None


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

    def __init__(self, can_type=None):
        self._controller = keyboard.Controller()
        self._can_type = can_type

    def type_char(self, ch):
        if self._can_type is not None and not self._can_type():
            return False
        self._controller.type(ch)
        return True


def _run_console(controller, hotkey_string):
    listener = keyboard.GlobalHotKeys({hotkey_string: controller.toggle})
    listener.start()
    try:
        listener.wait()
        key_name = hotkey_string[1:-1].upper()
        print(f"Gibberish Typer: press {key_name} to toggle typing, Ctrl+C to quit.")
        while listener.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        _stop_input(listener, controller)


def _stop_input(listener, controller):
    controller._request_abort()
    listener.stop()
    try:
        listener.join()
    finally:
        controller.stop()


def _run_gui(root, window, controller, hotkey_string):
    def refresh_status():
        window.update_status()
        root.after(window.POLL_MS, refresh_status)

    listener = keyboard.GlobalHotKeys({hotkey_string: window.post_hotkey})
    listener.start()
    try:
        listener.wait()
        refresh_status()
        root.mainloop()
    finally:
        try:
            _stop_input(listener, controller)
        finally:
            root.destroy()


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

    hotkey_string = "<{}>".format(key.name.lower())

    try:
        import tkinter as tk
        from gibberish_ui import TyperWindow, WindowsForeground, enable_dpi_awareness, prepare_caption
    except ImportError as exc:
        gui_error = exc
    else:
        enable_dpi_awareness()
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            gui_error = exc
        else:
            foreground = WindowsForeground() if sys.platform == "win32" else None
            can_type = foreground.capture if foreground else lambda: root.focus_get() is None
            input_guard = foreground.matches if foreground else None
            controller = TypingController(GibberishGenerator(), PynputTyper(input_guard))
            window = TyperWindow(root, controller, key.name.upper(), can_type)
            prepare_caption(root, controller)
            _run_gui(root, window, controller, hotkey_string)
            return 0

    if getattr(sys, "frozen", False) and sys.stderr is None:
        raise RuntimeError(f"Gibberish Typer could not open its window: {gui_error}")
    print(f"gibberish-typer: GUI unavailable ({gui_error}); using console mode.", file=sys.stderr)
    controller = TypingController(GibberishGenerator(), PynputTyper())
    _run_console(controller, hotkey_string)
    return 0


if __name__ == "__main__":
    sys.exit(main())
