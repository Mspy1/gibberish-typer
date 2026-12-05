# gibberish-typer — design

Date: 2026-12-05
Status: approved by user (2026-12-05)

## Intent

A small Windows utility that types randomly generated, pronounceable gibberish
into whatever text field currently has focus. Useful for quickly filling forms,
test data entry, or demos. One global hotkey starts/stops typing; the tool lives
in the taskbar while idle.

## Goals

- Press **F8** (globally, even when the app is minimized/background) to start
  typing gibberish into the focused field; press **F8** again to finish the
  in-progress word and stop.
- Realistic typing cadence: ~200 WPM average with randomized per-keystroke
  delays and slightly longer pauses at word boundaries.
- Gibberish is generated continuously (syllable-based), never from a canned
  corpus; immediate word repeats are avoided.
- Tiny window with a **Minimize** button (runs minimized in the taskbar) and an
  **Exit** button.
- The hotkey is customizable via CLI flag (default F8).
- Simple, lightweight, reliable: one script, stdlib UI, minimal dependencies.

## Non-goals / anti-goals

- No tray icon, no config file, no hotkeys beyond the toggle.
- No macOS/Linux support requirements (Windows is the target; pynput happens to
  be cross-platform but only Windows behavior is promised).
- No multithreaded typing engine beyond one worker thread.
- No persistence of typed text, no history, no settings UI.

## Constraints

- Windows 10/11, Python 3.x (developed/tested on 3.15).
- Must work when another app has focus (global hotkey via OS hook, not window
  messages).
- Dependency budget: exactly one third-party package — `pynput`.
- UI: `tkinter` (stdlib).

## Approach

Chosen: **tkinter + pynput**. A global `GlobalHotKey` listener for F8 and
`Controller` for keystroke injection; a worker thread performs the typing with
per-keystroke `random` delays so the mainloop stays responsive.

Considered and rejected:

- **Pure ctypes (RegisterHotKey + SendInput, zero deps):** lighter in package
  count, but hand-rolled window-proc message pump and scan-code input are more
  fiddly and less robust across apps/keyboard layouts. Rejected for simplicity
  and reliability.
- **`keyboard` library:** also one dep, but its send path is less reliable for
  typed text into arbitrary fields than pynput's Controller; listener is
  fine either way. Rejected.

### Components

1. **Gibberish generator** (`GibberishGenerator`): syllable-based random text —
   consonant/vowel clusters forming 2–9 letter words, spaces between words,
   avoids repeating the immediately previous word. Pure function of `random`,
   no state beyond last word.
2. **Typing engine** (thread): types word by word; per-character delay sampled
   from ~35–90 ms (mean ≈ 60 ms → ~200 WPM at 5 chars/word); word-boundary
   pause slightly longer; occasional short micro-pauses between words.
3. **Toggle logic**: state machine IDLE → TYPING. Second F8 press sets a
   "finish word" flag; engine completes the current word, then returns to IDLE.
4. **GUI** (tkinter): status label (IDLE/TYPING), Minimize button
   (`iconify()` → taskbar), Exit button (`root.destroy()` + stop listeners).
5. **CLI**: `--hotkey <F1..F24>` to override the toggle key; default F8.

### Error handling / edge cases

- Invalid `--hotkey` value → clear error message, exit code 2.
- Rapid double-press of F8 → debounced by the state machine (idempotent).
- Exit while typing → engine stops promptly, listeners closed.
- If `tkinter` is unavailable → fall back to console-only operation (hotkey +
  Ctrl+C to quit), with a notice.

## Testing

- Unit tests (no display required, pynput mocked):
  - generator: charset, word lengths, spaces, no immediate repeat, randomness
    over many samples;
  - delay model: mean within ~200 WPM band, all delays in range;
  - toggle state machine: start, finish-word-then-stop, idempotent presses.
- Manual verification on Windows: F8 toggles typing into Notepad, works while
  minimized, Exit closes cleanly.

## Deliverables

- `gibberish_typer.py` (single-file app)
- `test_gibberish_typer.py` (pytest)
- `README.md` (install, usage, customization, troubleshooting)
- Public GitHub repo `Mspy1/gibberish-typer`
