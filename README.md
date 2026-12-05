# gibberish-typer

Types randomly generated, pronounceable gibberish into whatever text field
currently has focus on Windows. Press and release the global shortcut (F8 by
default) to start typing; use it again to finish the current word and stop.

## Windows download

Download **GibberishTyper.exe** from the [latest GitHub release](https://github.com/Mspy1/gibberish-typer/releases/latest)
and double-click it on **Windows 10 or 11 (x64)**. The executable is portable and
does not require a Python installation.

## Run from source

On Windows with Python 3.8 or newer, clone the repository if you do not already
have a checkout:

```cmd
git clone https://github.com/Mspy1/gibberish-typer.git
cd gibberish-typer
```

If you already have a checkout, enter its folder and update it with
`git pull --ff-only origin main`. You can also [download the source ZIP](https://github.com/Mspy1/gibberish-typer/archive/refs/heads/main.zip),
extract it, and open a terminal in the extracted folder.

From the folder containing **`gibberish_typer.py`**:

```cmd
python -m pip install pynput==1.8.2
python .\gibberish_typer.py
```

Use the script name with the underscore and `.py` extension. `python gibberish-typer`
points Python at the repository folder and does not launch the app.

## Usage

- Focus a text field in another app and use the shortcut shown in the window.
  It works even when Gibberish Typer is minimized. Use it again to finish the
  current word and stop.
- Adjust **Typing speed** from **50 to 350 WPM** during or before typing. Use
  the slider or focus it and use the arrow keys. The default is **200 WPM**,
  measured in generated words per minute, including pauses.
- The session panel shows **Words sent**, **Elapsed**, and **Measured WPM**.
  It counts complete words, shows the average after the first second, and
  keeps the last session visible until you start another.
- If focus leaves the target while the app is typing, typing stops rather than
  continuing in a different app. Focus the new target and start again.
- The **Minimize** button sends the window to the taskbar. Focus a text field
  in another app and use the hotkey as usual.
- **Exit** stops typing immediately and quits.

## Custom hotkey

Click **Change…** next to **Global shortcut** while idle. Enter a function key
(`F1`–`F24`) or a simultaneous two-key combination such as `Ctrl+F8`, `Alt+K`,
or `F7+F8`. A letter or digit must be paired with a modifier or function key.
The app remembers your choice. Hold both keys together, then release them to
toggle typing.

Use `--hotkey` to override the saved shortcut for one launch:

```powershell
.\GibberishTyper.exe --hotkey Ctrl+F9
# Or, from source:
python gibberish_typer.py --hotkey Ctrl+F9
```

Shortcut names are case-insensitive. Invalid CLI values exit with code 2.

## Troubleshooting

- **The hotkey changes the status but no text appears:** make sure an editable
  field has focus. Windows can block simulated typing into apps running with
  higher privileges. Try a regular, non-elevated app such as Notepad.
- **The GUI cannot open when running from source:** the app falls back to console
  mode. Use the same hotkey to toggle and Ctrl+C in the terminal to quit.

## Build the Windows executable

From a Windows x64 Python 3.14 environment:

```powershell
python -m pip install pynput==1.8.2 pyinstaller==6.22.3
.\build-windows.ps1
```

The build writes `dist\GibberishTyper.exe`. To rebuild against a modified
`pynput`, install that build of the library in the same environment before
running the script. The release includes third-party notices and the bundled
`pynput` source.

## License

MIT — see [LICENSE](LICENSE).
