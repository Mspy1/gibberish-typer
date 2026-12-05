# gibberish-typer

Types randomly generated, pronounceable gibberish into whatever text field
currently has focus on Windows. Press a global hotkey (F8 by default) to start
typing at ~200 WPM with human-like randomized delays; press it again and the
in-progress word finishes before typing stops.

## Windows download

Download **GibberishTyper.exe** from the [latest GitHub release](https://github.com/Mspy1/gibberish-typer/releases/latest)
and double-click it on **Windows 10 or 11 (x64)**. The executable is portable and
does not require a Python installation.

## Run from source

On Windows with Python 3.8 or newer:

```powershell
python -m pip install pynput
python gibberish_typer.py
```

## Usage

- Click **Start typing** and focus a text field in another app during the
  three-second countdown. Click **Cancel start**, press **Esc** in the window,
  or press the global shortcut to cancel the countdown.
- Press **F8** from another app to start immediately, even with the window
  minimized. Press it again or click **Stop typing** to finish the current word
  and stop. Use the shortcut to stop without moving focus away from your text
  field. The window shows the active shortcut and typing status.
- Adjust **Typing speed** from **50 to 350 WPM** during or before typing. Use
  the slider or focus it and use the arrow keys. The default is **200 WPM**.
- If focus leaves the target while the app is typing, typing stops rather than
  continuing in a different app. Focus the new target and start again.
- The **Minimize** button sends the window to the taskbar. Focus a text field
  in another app and use the hotkey as usual.
- **Exit** stops typing immediately and quits.

## Custom hotkey

```powershell
.\GibberishTyper.exe --hotkey F9
# Or, from source:
python gibberish_typer.py --hotkey F9
```

Accepts `F1`–`F24`, case-insensitive. Invalid values print an error and exit
with code 2.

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
