# Gibberish Typer

## Run and verify

- Work from this repo root on Windows. Install `pynput` and `pytest` with `python -m pip install pynput pytest`; `pynput` is the only direct third-party runtime dependency. The UI uses stdlib Tkinter.
- Run `python gibberish_typer.py --hotkey F9` for a source smoke test. `python gibberish_typer.py --hotkey F25` must report an error to stderr and exit 2. Testing CLI output from the windowed EXE is misleading because it has no console.
- Run `python -m pytest -q`; isolate a case with `python -m pytest -q test_gibberish_typer.py::test_slider_drag_changes_speed_to_endpoints`. The `desktop_window` fixture needs a usable Tk desktop and skips otherwise. It uses a recording typer, so passing tests do not prove Windows input delivery.
- The hotkey listener ignores injected keys and fires when all shortcut keys are released, so held modifiers do not affect typing. Test the callback separately, or use a physical keypress for end-to-end verification. Close previous instances before a typing smoke test.

## Boundaries that matter

- `gibberish_typer.py` is both the source and frozen entry point. It owns CLI parsing, the typing worker, and listener lifecycle. GUI startup imports `gibberish_ui.py` lazily so the source CLI can fall back to console mode when Tk cannot start.
- Keep Tk calls on the GUI thread: the listener queues through `TyperWindow.post_hotkey()` and the Tk timer drains through `update_status()`. The Windows GUI pins the foreground window and focused control at start; a rejected character ends the worker. Stop finishes a word, while Exit signals abort before joining the listener.

## Windows release

- Follow the pinned build setup in `README.md` using Windows x64 Python 3.14. `.\build-windows.ps1` creates `dist\GibberishTyper.exe`; `-Python` selects the build interpreter and `-OutputDirectory` can keep the artifact outside the checkout. Preserve the Win32 backend hidden imports when changing packaging.
- Test the built EXE from a directory without source files before uploading it. Publish the EXE as a GitHub Release asset alongside third-party notices and the matching `pynput` source; `dist/` is ignored.
