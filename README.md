# gibberish-typer

Types randomly generated, pronounceable gibberish into whatever text field
currently has focus on Windows. Press a global hotkey (F8 by default) to start
typing at ~200 WPM with human-like randomized delays; press it again and the
in-progress word finishes before typing stops.

## Requirements

- Windows 10/11
- Python 3.8+
- One third-party dependency:

      pip install pynput

## Usage

    python gibberish_typer.py

- Press **F8** to start/stop typing into the focused text field. A second
  press lets the current word finish, then stops.
- The **Minimize** button hides the window to the taskbar; the global hotkey
  keeps working while any other app (or the taskbar) has focus.
- **Exit** quits.

## Custom hotkey

    python gibberish_typer.py --hotkey F9

Accepts `F1`–`F24`, case-insensitive. Invalid values print an error and exit
with code 2.

## Troubleshooting

- **Hotkey does not fire in some apps:** elevated (admin) windows do not
  receive hotkeys from a non-elevated process. Run your terminal as admin.
- **No tkinter:** the app falls back to console mode; press the hotkey to
  toggle and Ctrl+C to quit.

## License

MIT — see [LICENSE](LICENSE).
