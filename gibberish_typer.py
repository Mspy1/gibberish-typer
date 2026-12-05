"""gibberish-typer: types randomly generated, pronounceable gibberish on Windows."""

import argparse
import os
from pathlib import Path
import random
import re
import sys
import tempfile
import threading
import time

from pynput import keyboard

CONSONANTS = "bcdfghjklmnprstv"
VOWELS = "aeiou"
CODAS = "lrnsmnd"

DEFAULT_HOTKEY = "F8"
_HOTKEY_RE = re.compile(r"[Ff]([1-9]|1[0-9]|2[0-4])")
_MODIFIERS = {
    "ctrl": ("Ctrl", "<ctrl>"),
    "alt": ("Alt", "<alt>"),
    "shift": ("Shift", "<shift>"),
    "win": ("Win", "<cmd>"),
}

# Relative timing weights; normalize each word to its WPM budget.
LETTER_WEIGHT_RANGE = (0.56, 1.44)
SPACE_WEIGHT_RANGE = (0.9, 1.9)
EXTRA_PAUSE_CHANCE = 0.30
EXTRA_PAUSE_WEIGHT_RANGE = (1, 3)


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

    def __init__(self, generator, typer, rng=None, sleep=None, clock=time.monotonic):
        self._generator = generator
        self._typer = typer
        self._rng = rng if rng is not None else random.Random()
        self._lock = threading.Lock()
        self._finish = threading.Event()
        self._abort = threading.Event()
        self._sleep = self._abort.wait if sleep is None else sleep
        self._clock = clock
        self._thread = None
        self._speed = self.DEFAULT_WPM
        self._session_words = 0
        self._session_start = None
        self._session_end = None

    @property
    def state(self):
        with self._lock:
            if self._thread is None:
                return "idle"
            return "finishing" if self._finish.is_set() else "typing"

    @property
    def session_stats(self):
        """Return complete words sent and seconds elapsed in the latest session."""
        with self._lock:
            if self._session_start is None:
                return 0, 0.0
            end = self._clock() if self._session_end is None else self._session_end
            return self._session_words, end - self._session_start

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
            self._session_words = 0
            self._session_start = self._clock()
            self._session_end = None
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

    def _pause(self, deadline, fraction):
        with self._lock:
            speed = self._speed
        deadline += fraction * 60 / speed
        remaining = deadline - self._clock()
        if remaining > 0:
            self._sleep(remaining)
        return deadline

    def _run(self):
        deadline = self._clock()
        try:
            while not self._finish.is_set():
                word = self._generator.next_word()
                if self._finish.is_set():
                    break
                now = self._clock()
                if now - deadline > 60 / self.MAX_WPM:
                    deadline = now  # Do not try to catch up after a long stall.
                letter_weights = [self._rng.uniform(*LETTER_WEIGHT_RANGE) for _ in word]
                space_weight = self._rng.uniform(*SPACE_WEIGHT_RANGE)
                if self._rng.random() < EXTRA_PAUSE_CHANCE:
                    space_weight += self._rng.uniform(*EXTRA_PAUSE_WEIGHT_RANGE)
                total_weight = sum(letter_weights) + space_weight
                for index, (ch, weight) in enumerate(zip(word, letter_weights), start=1):
                    if self._abort.is_set():
                        return
                    if self._typer.type_char(ch) is False:
                        return
                    if index == len(word):
                        with self._lock:
                            self._session_words += 1
                    deadline = self._pause(deadline, weight / total_weight)
                if self._finish.is_set():
                    break
                if self._typer.type_char(" ") is False:
                    return
                deadline = self._pause(deadline, space_weight / total_weight)
        except Exception as exc:
            print(f"gibberish-typer: typing stopped: {exc}", file=sys.stderr)
        finally:
            with self._lock:
                self._session_end = self._clock()
                self._thread = None


def parse_hotkey(name):
    """Return the display label and pynput expression for a supported shortcut."""
    tokens = [part.strip().lower() for part in str(name).split("+")]
    error = f"invalid hotkey: {name!r}; use F1..F24 or two keys such as Ctrl+F8 or Alt+K"
    if len(tokens) == 1 and not _HOTKEY_RE.fullmatch(tokens[0]):
        raise ValueError(error)
    if len(tokens) > 2 or len(set(tokens)) != len(tokens):
        raise ValueError(error)

    parts = []
    for token in tokens:
        if token in _MODIFIERS:
            parts.append(_MODIFIERS[token])
        elif _HOTKEY_RE.fullmatch(token) and hasattr(keyboard.Key, token):
            parts.append((token.upper(), f"<{token}>"))
        elif re.fullmatch(r"[a-z0-9]", token):
            parts.append((token.upper(), token))
        else:
            raise ValueError(error)
    if all(len(expression) == 1 for _, expression in parts):
        raise ValueError(error)
    labels, expressions = zip(*parts)
    return "+".join(labels), "+".join(expressions)


def load_shortcut(path):
    try:
        return parse_hotkey(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return parse_hotkey(DEFAULT_HOTKEY)


def save_shortcut(path, label):
    path.parent.mkdir(parents=True, exist_ok=True)
    file = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    temporary = Path(file.name)
    try:
        with file:
            file.write(label + "\n")
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class HotkeyListener(keyboard.Listener):
    """Keep the keyboard hook installed when the selected shortcut changes."""

    def __init__(self, expression, on_activate):
        self._binding_lock = threading.Lock()
        self._on_activate = on_activate
        self.set_shortcut(expression)
        super().__init__(on_press=self._press, on_release=self._release)

    def set_shortcut(self, expression):
        keys = set(keyboard.HotKey.parse(expression))
        with self._binding_lock:
            self._keys = keys
            self._pressed = set()
            self._armed = False

    def _press(self, key, injected=False):
        if key is not None and not injected:
            key = self.canonical(key)
            with self._binding_lock:
                if key in self._keys:
                    self._pressed.add(key)
                    self._armed |= self._pressed == self._keys

    def _release(self, key, injected=False):
        if key is not None and not injected:
            key = self.canonical(key)
            with self._binding_lock:
                self._pressed.discard(key)
                if self._armed and not self._pressed:
                    self._armed = False
                    # Wait for the modifier to lift before sending keystrokes.
                    self._on_activate()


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


def _run_console(controller, shortcut):
    key_name, expression = shortcut
    listener = HotkeyListener(expression, controller.toggle)
    listener.start()
    try:
        listener.wait()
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


def _run_gui(root, window, controller, shortcut, shortcut_path):
    from tkinter import messagebox, simpledialog

    def refresh_status():
        window.update_status()
        root.after(window.POLL_MS, refresh_status)

    listener = HotkeyListener(shortcut[1], window.post_hotkey)

    def change_shortcut():
        window.editing_shortcut = True
        try:
            value = simpledialog.askstring(
                "Change shortcut",
                "Enter F1–F24 or a two-key combination, e.g. Ctrl+F8 or Alt+K.",
                initialvalue=window.shortcut["text"], parent=root,
            )
            if value is None:
                return
            try:
                label, expression = parse_hotkey(value)
                save_shortcut(shortcut_path, label)
                listener.set_shortcut(expression)
            except (OSError, ValueError) as exc:
                messagebox.showerror("Could not change shortcut", str(exc), parent=root)
                return
            window.set_shortcut(label)
        finally:
            window.editing_shortcut = False

    window.change.configure(command=change_shortcut)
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
        metavar="KEY",
        help="override the saved shortcut (F1..F24 or a pair such as Ctrl+F8; default F8)",
    )
    args = parser.parse_args(argv)

    config_root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    shortcut_path = config_root / "GibberishTyper" / "shortcut.txt"
    try:
        shortcut = load_shortcut(shortcut_path) if args.hotkey is None else parse_hotkey(args.hotkey)
    except ValueError as exc:
        print(f"gibberish-typer: {exc}", file=sys.stderr)
        return 2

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
            window = TyperWindow(root, controller, shortcut[0], can_type)
            prepare_caption(root, controller)
            _run_gui(root, window, controller, shortcut, shortcut_path)
            return 0

    if getattr(sys, "frozen", False) and sys.stderr is None:
        raise RuntimeError(f"Gibberish Typer could not open its window: {gui_error}")
    print(f"gibberish-typer: GUI unavailable ({gui_error}); using console mode.", file=sys.stderr)
    controller = TypingController(GibberishGenerator(), PynputTyper())
    _run_console(controller, shortcut)
    return 0


if __name__ == "__main__":
    sys.exit(main())
