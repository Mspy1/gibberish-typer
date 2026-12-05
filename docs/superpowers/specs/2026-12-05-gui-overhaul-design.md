# Gibberish Typer desktop overhaul

Approved in conversation. Retain Tkinter with a custom skin: this preserves the one-dependency install and the existing Windows desktop workflow. A Qt migration offers more built-in styling options but adds a substantial dependency for a single compact window.

- About 400 × 310 logical pixels with native window chrome, a 24 px inset, 16 px section gaps, and 10 px corner radii. Use Segoe UI, with a 22 pt title and 9–10 pt controls. The window sizes to content, including scaled fonts and padding.
- Near-black `#111318` background, charcoal `#191D25` surfaces, subtle `#2E3542` outlines, and periwinkle `#A8B8FF` accent. Keep a clear visual order: title/status, speed control, Start/Stop, shortcut and window actions. Distinguish hover, pressed, and keyboard-focus states; animate state transitions briefly.
- The speed slider covers 50–350 WPM in 5 WPM steps, defaults to 200 WPM, and changes timing live without removing randomness. Display the selected shortcut as a keycap.
- Start gives users three seconds to focus a text field. Cancel or press the hotkey during countdown to cancel. With no eligible foreground window at the deadline, return to Ready. The global shortcut starts immediately while another application is focused. Stop finishes the current word; Exit stops promptly. Keep Minimize and console fallback.
- Inspect the rendered Windows app and exercise the controls, keyboard navigation, focus handoff, and 100%, 150%, and 200% layout scaling. Verify the existing CLI and publish the reviewed result to GitHub.
