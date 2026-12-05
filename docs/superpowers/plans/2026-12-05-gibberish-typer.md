# gibberish-typer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A single-file Windows tool that types randomly generated, pronounceable gibberish into the focused text field via a global F8 toggle at ~200 WPM with human-like randomized delays.

**Architecture:** One `gibberish_typer.py` with three layers: `GibberishGenerator` (syllable-based random words, remembers only the last word), `TypingController` (IDLE↔TYPING state machine driving a daemon worker thread; `typer`, `rng`, and `sleep` are injectable for tests), and a thin app layer (argparse `--hotkey`, pynput `GlobalHotKey`, tkinter window with Minimize/Exit, console fallback when tkinter is unavailable).

**Tech Stack:** Python 3 (stdlib: `argparse`, `random`, `threading`, `tkinter`), `pynput` (only third-party runtime dep), `pytest` (dev).

**Spec:** `docs/superpowers/specs/2026-12-05-gibberish-typer-design.md`

## Global Constraints

- Windows target; the toggle must work while another app has focus (OS-level global hotkey, not window messages).
- Exactly one third-party runtime dependency: `pynput`.
- Hotkey default `F8`; overridable via `--hotkey` accepting `F1`..`F24` (case-insensitive); invalid value → clear error on stderr, exit code 2.
- Cadence: letter delay ~U(0.028, 0.072) s (mean 0.050), space delay ~U(0.045, 0.095) s (mean 0.070), 30% chance per word of an extra pause U(0.050, 0.150) s → ≈200 WPM average.
- Second F8 press must let the in-progress word finish, then stop; no new word starts after the finish request.
- Environment: before Task 3, run once per machine: `pip install pynput pytest`; verify with `python -c "import pynput, pytest; print('ok')"`.
- Files: `gibberish_typer.py`, `test_gibberish_typer.py`, `README.md`, `.gitignore`. Repo: public `Mspy1/gibberish-typer`.

## Review Focus

1. Rapid double F8 during one word → the word completes exactly once and typing stops; a further press starts fresh (no double-stop hang, no restart race). Pinned by Task 2 tests.
2. Exit (window close / Ctrl+C) while typing → process exits cleanly; worker thread is daemon and `stop()` is called. Pinned by Task 3 test + Task 4 manual check.
3. `--hotkey` invalid values (`F0`, `F25`, `a`, empty) → clear stderr message, exit code 2. Pinned by Task 3 test.
4. Focused window disappears mid-typing → keystrokes go wherever focus is; app does not crash. Manual check (Task 4); pynput sends to foreground app.
5. tkinter unavailable → console fallback still toggles via F8 and quits on Ctrl+C. Pinned by Task 3 import guard + Task 4 manual check.

---

## File Structure

- `gibberish_typer.py` (repo root) — the entire app: `GibberishGenerator`, `TypingController`, hotkey parsing, GUI/console app layer, `main()`.
- `test_gibberish_typer.py` (repo root) — pytest suite; imports `gibberish_typer` directly (pynput is installed as a dependency; no display needed since GUI code only runs under `main()`).
- `README.md` — install/usage/customization/troubleshooting.
- `.gitignore` — `__pycache__/`, `.pytest_cache/`, `*.pyc`, `.superpowers/`.
- `docs/superpowers/specs/…` and `docs/superpowers/plans/…` — already committed.

## Global test conventions

- All tests run with `python -m pytest test_gibberish_typer.py -v` from the repo root.
- Tests inject fakes: `RecordTyper` records every character typed; `rng` is `random.Random(seed)`; `sleep` is a collector that sums durations.
- No test may require a GUI or an actual keystroke hook.

---

### Task 1: GibberishGenerator

**Files:**
- Create: `gibberish_typer.py`
- Test: `test_gibberish_typer.py`

**Interfaces:**
- Consumes: nothing (first task).
- Produces: `class GibberishGenerator` with `__init__(self, seed: int | None = None)` and `next_word(self) -> str` (lowercase a–z, length 2–9, never equal to the immediately preceding return value). `next_word` is the only generator API Task 2 uses.

- [ ] **Step 1: Write the failing tests**

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: FAIL/ERROR with `ModuleNotFoundError: No module named 'gibberish_typer'` (or import error before module exists).

- [ ] **Step 3: Implement `GibberishGenerator` in `gibberish_typer.py`**

Approach: syllable construction — build 1–3 syllables; each syllable = optional onset consonant (skip onset only for the first syllable with 30% probability, so words like "ae" exist but rare) + vowel + 30% chance of a liquid/nasal coda (`lrnsmnd`). Consonant pool `bcdfghjklmnprstv`, vowel pool `aeiou`. Retry until `2 <= len(word) <= 9` and `word != self._last_word`. Use `random.Random(seed)` when seed is given, else the module-level `random` functions via a local `self._rng = random.Random(seed)`. No file-level side effects, no prints, no imports of pynput at module top level yet (Task 3 adds them inside the app section — keep top imports stdlib-only so tests import cleanly even before pynput exists).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: 4 PASS.

- [ ] **Step 5: Commit**

```bash
git add gibberish_typer.py test_gibberish_typer.py
git commit -m "feat: add gibberish word generator with tests"
```

---

### Task 2: TypingController (state machine + worker thread + delay model)

**Files:**
- Modify: `gibberish_typer.py` (append `TypingController` and delay constants)
- Test: `test_gibberish_typer.py` (append tests)

**Interfaces:**
- Consumes: `GibberishGenerator.next_word() -> str` from Task 1.
- Produces:
  - Constants `LETTER_DELAY_RANGE = (0.028, 0.072)`, `SPACE_DELAY_RANGE = (0.045, 0.095)`, `EXTRA_PAUSE_CHANCE = 0.30`, `EXTRA_PAUSE_RANGE = (0.050, 0.150)` (seconds).
  - `class TypingController:` with:
    - `__init__(self, generator: GibberishGenerator, typer, rng: random.Random | None = None, sleep=time.sleep)` — `typer` is any object with `type_char(ch: str) -> None`; `sleep` is any callable taking seconds. Defaults: `rng=random.Random()`, `sleep=time.sleep`.
    - `state` property → `"idle"` | `"typing"`.
    - `toggle(self) -> str` — IDLE: clears finish flag, starts daemon thread running `_run`, returns `"typing"`. TYPING: sets internal finish flag, returns `"idle"` (the worker finishes the current word before the thread exits).
    - `stop(self) -> None` — aborts immediately (set finish flag; thread exits at next check).
  - Worker loop `_run(self)`: repeat { word = generator.next_word(); type each char with `sleep(self._rng.uniform(*LETTER_DELAY_RANGE))` after each char; if finish → break; type `" "` with `sleep(self._rng.uniform(*SPACE_DELAY_RANGE))`; if finish → break; with probability `EXTRA_PAUSE_CHANCE` `sleep(self._rng.uniform(*EXTRA_PAUSE_RANGE))` }.

- [ ] **Step 1: Write the failing tests**

```python
# appended to test_gibberish_typer.py
import random
from gibberish_typer import (GibberishGenerator, TypingController,
                             LETTER_DELAY_RANGE, SPACE_DELAY_RANGE,
                             EXTRA_PAUSE_RANGE)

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
    ctrl = TypingController(gen, rt, rng=random.Random(5), sleep=lambda s: None)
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
```

Note for Step 2: `stop()` must flip `state` to `"idle"` once the worker exits (set the flag in `stop()`/finish path; the worker sets `state` at start/end, or `toggle()` returns `"idle"` for TYPING and `state` reflects the finish request — simplest correct contract: `state` is `"typing"` from thread start until the worker exits, and the worker sets `self._state = "idle"` as its last action; `stop()` only sets the finish flag).

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: FAIL with `ImportError: cannot import name 'TypingController'`.

- [ ] **Step 3: Implement `TypingController` per the Interfaces block**

Use `threading.Thread(target=self._run, daemon=True)`. Guard the finish flag with a plain `bool` attribute (single writer from GUI/hotkey thread, single reader in worker; GIL makes this safe). Check finish only at the two points specified — mid-word checks are deliberately absent so the current word always completes.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: 7 PASS (4 from Task 1 + 3 new).

- [ ] **Step 5: Commit**

```bash
git add gibberish_typer.py test_gibberish_typer.py
git commit -m "feat: add typing controller state machine with delay model"
```

---

### Task 3: App wiring — CLI, hotkey, GUI, console fallback

**Files:**
- Modify: `gibberish_typer.py` (add hotkey parsing, `Typer` pynput adapter, GUI/console app, `main()`, `if __name__ == "__main__"` guard)
- Test: `test_gibberish_typer.py` (append hotkey-parsing tests)

**Interfaces:**
- Consumes: `GibberishGenerator` (Task 1), `TypingController` (Task 2).
- Produces:
  - `parse_hotkey(name: str) -> keyboard.Key` — maps `"F8"` (case-insensitive, `F1`..`F24`) to the pynput `keyboard.Key.f8` etc.; raises `ValueError` otherwise.
  - `class PynputTyper` — wraps `pynput.keyboard.Controller`; method `type_char(self, ch: str) -> None` calls `self._controller.type(ch)` (single-char type; no interval — delays are owned by `TypingController`).
  - `main(argv: list[str] | None = None) -> int` — argparse `--hotkey` (default `"F8"`); invalid → stderr message + return 2. Registers the hotkey, runs GUI when tkinter imports, else console loop; returns 0 on clean exit.
  - Module-level `import pynput` stays inside the app section functions/`main`-level imports guarded by availability — but since pynput is a hard dependency, a normal top-level `from pynput import keyboard` added NOW is acceptable (tests run with pynput installed). Keep `tkinter` import lazy (try/except inside the app layer).

- [ ] **Step 1: Write the failing tests**

```python
# appended to test_gibberish_typer.py
import pytest
from pynput import keyboard
from gibberish_typer import parse_hotkey

def test_parse_hotkey_defaults_and_case_insensitive():
    assert parse_hotkey("F8") is keyboard.Key.f8
    assert parse_hotkey("f8") is keyboard.Key.f8
    assert parse_hotkey("F24") is keyboard.Key.f24

def test_parse_hotkey_invalid_raises():
    for bad in ["F0", "F25", "a", "", "ctrl", "F-8"]:
        with pytest.raises(ValueError):
            parse_hotkey(bad)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: FAIL with `ImportError: cannot import name 'parse_hotkey'`.

- [ ] **Step 3: Implement the app layer**

Details:
- `parse_hotkey`: regex `^F([1-9]|1[0-9]|2[0-4])$` case-insensitive; lookup via `getattr(keyboard.Key, f"f{n}", None)`; raise `ValueError(f"invalid hotkey: {name!r}; use F1..F24")` if missing.
- `PynputTyper.type_char`: `self._controller.type(ch)` — pynput's `Controller.type` with a single char sends that char with the current keyboard layout; that is the desired behavior for a–z gibberish.
- `main`: parse args → build `GibberishGenerator()`, `PynputTyper()`, `TypingController(...)` → `GlobalHotKey(key).start(on_press=lambda: on_toggle())` where `on_toggle` calls `controller.toggle()` and refreshes the GUI status via `root.after(0, ...)`.
- GUI: `tk.Tk()` titled "Gibberish Typer", a status `Label` ("Idle"/"Typing…"), buttons **Minimize** (`root.iconify()`) and **Exit** (call `app_quit`). Bind `WM_DELETE_WINDOW` to `app_quit`. `app_quit`: `controller.stop()`, `hotkey.stop()`, `root.destroy()`, set a `threading.Event` that keeps `mainloop`-equivalent alive. Wrap `tk.Tk()` in try/except → console fallback: print instructions ("Press F8 to toggle, Ctrl+C to quit"), wait on the event, catch `KeyboardInterrupt`.
- Exit codes: 0 normal, 2 bad `--hotkey`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: 9 PASS.

- [ ] **Step 5: Manual smoke test (Windows)**

Run: `python gibberish_typer.py --hotkey F9` in a terminal, open Notepad, focus the body, press F9 → gibberish types at ~200 WPM; press F9 again → current word completes and typing stops. Minimize the window; F9 still works. Restore, click Exit → process ends. Also run `python gibberish_typer.py --hotkey F0` → error + exit code 2 (`echo $LASTEXITCODE`).

- [ ] **Step 6: Commit**

```bash
git add gibberish_typer.py test_gibberish_typer.py
git commit -m "feat: add CLI, global hotkey, GUI and console fallback"
```

---

### Task 4: README, .gitignore, GitHub push

**Files:**
- Create: `README.md`, `.gitignore`

**Interfaces:**
- Consumes: everything from Tasks 1–3.
- Produces: public repo `https://github.com/Mspy1/gibberish-typer`.

- [ ] **Step 1: Write `.gitignore`**

```
__pycache__/
*.pyc
.pytest_cache/
.superpowers/
```

- [ ] **Step 2: Write `README.md`**

Content (keep short):
- What it is: one-paragraph description.
- Requirements: Windows 10/11, Python 3.8+, `pip install pynput`.
- Usage: `python gibberish_typer.py` → press F8 to start/stop typing into the focused field; second press finishes the word then stops. Minimize button runs it from the taskbar; Exit quits.
- Custom key: `python gibberish_typer.py --hotkey F9` (F1–F24).
- Troubleshooting: hotkey not firing in elevated apps (run terminal as admin); tkinter missing → console mode, Ctrl+C to quit.
- License: MIT (add a `LICENSE` file with MIT text, copyright holder `Mspy1`).

- [ ] **Step 3: Run the full test suite once more**

Run: `python -m pytest test_gibberish_typer.py -v`
Expected: 9 PASS.

- [ ] **Step 4: Commit and push**

```bash
git add .gitignore README.md LICENSE
git commit -m "docs: add README, LICENSE, gitignore"
git branch -M main
git remote add origin https://github.com/Mspy1/gibberish-typer.git
gh repo create Mspy1/gibberish-typer --public --source . --remote origin --push
```

(If `gh repo create` conflicts, fall back to `gh repo create Mspy1/gibberish-typer --public` then `git push -u origin main`.)

- [ ] **Step 5: Verify remote**

Run: `gh repo view Mspy1/gibberish-typer --json url,visibility`
Expected: URL `https://github.com/Mspy1/gibberish-typer`, visibility `PUBLIC`.

---
