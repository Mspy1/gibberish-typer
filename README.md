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

- Click **Start typing** and focus a text field in another app during the
  three-second countdown. Click **Cancel start**, press **Esc** in the window,
  or press the global shortcut to cancel the countdown.
- Press **F8** from another app to start immediately, even with the window
  minimized. Press it again or click **Stop typing** to finish the current word
  and stop. Use the shortcut to stop without moving focus away from your text
  field. The window shows the active shortcut and typing status.
- Adjust **Typing speed** from **50 to 350 WPM** during or before typing. Use
  the slider or focus it and use the arrow keys. The default is **200 WPM**.
- The **Minimize** button sends the window to the taskbar. Focus a text field
  in another app and use the hotkey as usual.
- **Exit** stops typing immediately and quits.

## Custom hotkey

    python gibberish_typer.py --hotkey F9

Accepts `F1`–`F24`, case-insensitive. Invalid values print an error and exit
with code 2.

## Troubleshooting

- **The hotkey changes the status but no text appears:** make sure an editable
  field has focus. Windows can block simulated typing into apps running with
  higher privileges. Try a regular, non-elevated app such as Notepad.
- **The GUI cannot open:** the app falls back to console mode. Use the same
  hotkey to toggle typing and Ctrl+C in the terminal to quit.

## License

MIT — see [LICENSE](LICENSE).
