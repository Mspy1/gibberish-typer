# Gibberish Typer GUI Overhaul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the approved compact dark Windows interface with live speed adjustment.

**Architecture:** Keep `gibberish_typer.py` as the CLI and typing engine. Put Tk widgets, Windows focus checks, and the GUI countdown in `gibberish_ui.py`.

**Tech Stack:** Python 3.8+, Tkinter/ttk, Win32 via ctypes, pynput.

**Spec:** [Desktop overhaul design](../specs/2026-12-05-gui-overhaul-design.md)

## Global Constraints

- Windows 10/11, one third-party runtime dependency (`pynput`).
- Preserve F1–F24 CLI validation, console fallback, and graceful stop versus immediate quit.

## Review Focus

- Focus has not left the app when Start expires: no typing.
- Pressing Cancel/global shortcut during the delay cannot leave an armed timer.
- A speed change during an active word applies to upcoming delays.
- Longest state text and F24 must fit at high DPI.
- Exit from countdown or active typing must shut down the worker and listener.

### Task 1: Cadence and worker state

- [x] Test the 200 WPM default, live speed changes, and finish-state transitions in `test_gibberish_typer.py`. Run the new tests and observe failure.
- [x] Add `TypingController.set_speed(wpm)`, `finish_word()`, and a `finishing` state. Scale letter, space, and extra waits by `200 / wpm`, without modifying their random distribution.
- [x] Run `python -m pytest -q`; commit verified engine changes.

### Task 2: Window and interactions

- [x] Add GUI integration tests for `TyperWindow` against a real Tk root with a controlled input backend. Check minimization and exit in the Windows smoke test.
- [x] Build `TyperWindow(root, controller, key_name, can_type)` with themed ttk controls, rounded skins, scaled spacing, countdown, and status updates. Marshal global hotkey events to the Tk thread.
- [x] Connect the window to the app entry point, retain console fallback, and update usage in `README.md`.
- [x] Launch the app, inspect screenshots and layout at three scales, exercise every control, and run the full suite.
- [ ] Publish the reviewed result to GitHub.
