"""Compact Windows desktop interface for Gibberish Typer."""

import ctypes
from ctypes import wintypes
from math import isqrt
import os
from queue import SimpleQueue
from time import monotonic
import tkinter as tk
from tkinter import ttk


BG = "#111318"
SURFACE = "#191D25"
BORDER = "#2E3542"
TEXT = "#F0F2FA"
MUTED = "#A7AFC0"
ACCENT = "#A8B8FF"
INK = "#171E3B"
SPEED_STEP = 5


def enable_dpi_awareness():
    if os.name == "nt":
        ctypes.windll.user32.SetProcessDPIAware()


class _GuiThreadInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("flags", wintypes.DWORD),
        ("active", wintypes.HWND), ("focus", wintypes.HWND),
        ("capture", wintypes.HWND), ("menu_owner", wintypes.HWND),
        ("move_size", wintypes.HWND), ("caret", wintypes.HWND),
        ("caret_rect", wintypes.RECT),
    ]


class WindowsForeground:
    """Reject our own window, the desktop, and the taskbar as typing targets."""

    def __init__(self):
        user32 = ctypes.windll.user32
        self._foreground = user32.GetForegroundWindow
        self._foreground.restype = wintypes.HWND
        self._window_process = user32.GetWindowThreadProcessId
        self._window_process.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        self._class_name = user32.GetClassNameW
        self._class_name.argtypes = (wintypes.HWND, wintypes.LPWSTR, ctypes.c_int)
        self._thread_info = user32.GetGUIThreadInfo
        self._thread_info.argtypes = (wintypes.DWORD, ctypes.POINTER(_GuiThreadInfo))
        self._pid = os.getpid()
        self._target = None

    def _candidate(self):
        window = self._foreground()
        process = wintypes.DWORD()
        if not window:
            return None
        thread = self._window_process(window, ctypes.byref(process))
        if not thread or process.value == self._pid:
            return None
        name = ctypes.create_unicode_buffer(64)
        self._class_name(window, name, len(name))
        if name.value in {"", "Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}:
            return None
        info = _GuiThreadInfo(size=ctypes.sizeof(_GuiThreadInfo))
        # GUITHREADINFO flags for menu, move/size, system menu and popup menu modes.
        if not self._thread_info(thread, ctypes.byref(info)) or not info.focus or info.flags & 0x1E:
            return None
        return window, process.value, info.focus

    def capture(self):
        self._target = self._candidate()
        return self._target is not None

    def matches(self):
        return self._target is not None and self._candidate() == self._target


def prepare_caption(root, controller):
    """Darken the native caption and keep mouse controls from stealing typing focus."""
    if os.name != "nt":
        return
    root.update_idletasks()
    user32 = ctypes.windll.user32
    ancestor = user32.GetAncestor
    ancestor.argtypes = (wintypes.HWND, wintypes.UINT)
    ancestor.restype = wintypes.HWND
    window = ancestor(root.winfo_id(), 2)  # GA_ROOT
    dark = wintypes.BOOL(True)
    set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
    set_attribute.argtypes = (wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    set_attribute(window, 20, ctypes.byref(dark), ctypes.sizeof(dark))
    for attribute, color in ((35, BG), (36, TEXT)):  # Caption and text COLORREFs
        red, green, blue = bytes.fromhex(color[1:])
        value = wintypes.DWORD(red | green << 8 | blue << 16)
        set_attribute(window, attribute, ctypes.byref(value), ctypes.sizeof(value))

    native = ctypes.windll.comctl32
    proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT,
                                 ctypes.c_size_t, ctypes.c_ssize_t, ctypes.c_size_t, ctypes.c_size_t)
    native.DefSubclassProc.argtypes = (wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t)
    native.DefSubclassProc.restype = ctypes.c_ssize_t
    native.SetWindowSubclass.argtypes = (wintypes.HWND, proc_type, ctypes.c_size_t, ctypes.c_size_t)
    native.RemoveWindowSubclass.argtypes = (wintypes.HWND, proc_type, ctypes.c_size_t)

    @proc_type
    def window_proc(hwnd, message, wparam, lparam, _identifier, _ref_data):
        # WM_MOUSEACTIVATE, HTCLIENT, MA_NOACTIVATE (the click is still delivered).
        if message == 0x21 and lparam & 0xFFFF == 1 and controller.state != "idle":
            return 3
        if message == 0x82:  # WM_NCDESTROY
            native.RemoveWindowSubclass(hwnd, window_proc, 1)
        return native.DefSubclassProc(hwnd, message, wparam, lparam)

    if native.SetWindowSubclass(window, window_proc, 1, 0):
        root._caption_proc = window_proc  # Keep the native callback alive until window destruction.


class TyperTheme:
    def __init__(self, root):
        self.root = root
        self.scale = root.winfo_fpixels("1i") / 96
        self.style = ttk.Style(root)
        self.style.theme_use("clam")
        self.style.configure(".", background=BG, foreground=TEXT)
        self.images = []
        self.panel("Card.TFrame", SURFACE, BORDER, 10)
        self.panel("Badge.TFrame", "#252C42", "#303955", 8)
        self.button("Secondary.TButton")
        self.style.configure("Card.Secondary.TButton", background=SURFACE)
        self.style.configure("App.TLabel", background=BG, foreground=TEXT, font=("Segoe UI", 10))
        self.style.configure("Title.App.TLabel", font=("Segoe UI", 22, "bold"))
        self.style.configure("Muted.App.TLabel", foreground=MUTED)
        self.style.configure("Card.TLabel", background=SURFACE, foreground=TEXT, font=("Segoe UI", 10))
        self.style.configure("Value.Card.TLabel", foreground=ACCENT, font=("Segoe UI", 11, "bold"))
        self.style.configure("Small.Card.TLabel", foreground=MUTED, font=("Segoe UI", 9))
        self.style.configure("Key.TLabel", background="#252C42", foreground=ACCENT,
                             font=("Segoe UI", 9, "bold"))
        self.style.configure("Typer.Horizontal.TScale", background=SURFACE)

        icon = self.rounded_image(32, 8, ACCENT)
        for x, y, width in ((8, 8, 16), (8, 14, 12), (8, 20, 16)):
            icon.put(INK, to=(x, y, x + width, y + 3))
        root.iconphoto(True, icon)

    def px(self, value):
        return round(value * self.scale)

    def rounded_image(self, size, radius, fill, border=None):
        image = tk.PhotoImage(master=self.root, width=size, height=size)
        self.images.append(image)
        for y in range(size):
            edge = max(radius - y - 1, y - (size - radius), 0)
            inset = radius - isqrt(radius * radius - edge * edge) if edge else 0
            image.put(border or fill, to=(inset, y, size - inset, y + 1))
            if border and 0 < y < size - 1:
                image.put(fill, to=(inset + 1, y, size - inset - 1, y + 1))
        return image

    def rounded_element(self, name, radius, fill, border, variants=()):
        radius = self.px(radius)
        size = radius * 2 + 3
        skin = self.rounded_image(size, radius, fill, border)
        states = [(state, self.rounded_image(size, radius, color, outline))
                  for state, color, outline in variants]
        self.style.element_create(name, "image", skin, *states, border=radius,
                                  padding=0, sticky="nsew")

    def panel(self, style, fill, border, radius):
        element = style + ".body"
        self.rounded_element(element, radius, fill, border)
        self.style.layout(style, [(element, {"sticky": "nsew"})])

    def button(self, style):
        element = style + ".body"
        hover, pressed = "#252C3B", "#141824"
        self.rounded_element(element, 10, SURFACE, BORDER, (
            ("disabled", SURFACE, BORDER),
            (("pressed", "focus"), pressed, TEXT),
            (("active", "focus"), hover, TEXT),
            ("focus", SURFACE, TEXT),
            ("pressed", pressed, BORDER),
            ("active", hover, BORDER),
        ))
        self.style.layout(style, [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": ""}),
            ]}),
        ]})])
        self.style.configure(style, foreground=TEXT, font=("Segoe UI", 9, "bold"),
                             padding=(self.px(14), self.px(7)))
        self.style.map(style, foreground=[("disabled", MUTED)])

    def slider(self):
        track_height = self.px(5)
        track = tk.PhotoImage(master=self.root, width=1, height=track_height)
        track.put(BORDER, to=(0, 0, 1, track_height))
        self.images.append(track)
        self.style.element_create("Typer.Scale.trough", "image", track, sticky="ew")
        thumb_size = self.px(16)
        thumb = self.rounded_image(thumb_size, thumb_size // 2, ACCENT)
        hover = self.rounded_image(thumb_size, thumb_size // 2, "#D0D9FF")
        pressed = self.rounded_image(thumb_size, thumb_size // 2, "#8E9FEA")
        self.style.element_create("Typer.Scale.slider", "image", thumb,
                                  ("pressed", pressed), ("active", hover), ("focus", hover))
        self.style.layout("Typer.Horizontal.TScale", [("Typer.Scale.trough", {
            "sticky": "ew", "children": [("Typer.Scale.slider", {"side": "left"})],
        })])
        return track


class TyperWindow:
    POLL_MS = 40

    def __init__(self, root, controller, key_name, can_type):
        self.root = root
        self.controller = controller
        self.can_type = can_type
        self._hotkeys = SimpleQueue()
        self.editing_shortcut = False
        self._presentation = None
        self._transition = monotonic()
        self._last_dot_color = None
        self._theme = TyperTheme(root)
        px = self._theme.px

        root.title("Gibberish Typer")
        root.configure(background=BG)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", root.quit)

        body = tk.Frame(root, background=BG)
        body.pack(fill="both", expand=True, padx=px(24), pady=px(22))
        body.columnconfigure(0, weight=1, minsize=px(352))
        heading = tk.Frame(body, background=BG)
        heading.grid(row=0, column=0, sticky="ew")
        ttk.Label(heading, text="Gibberish Typer", style="Title.App.TLabel").pack(side="left")
        indicator = ttk.Frame(heading, style="Badge.TFrame", padding=(px(8), px(4)))
        indicator.pack(side="right", padx=(px(12), 0))
        self._dot = tk.Canvas(indicator, width=px(8), height=px(8),
                              background="#252C42", highlightthickness=0)
        self._dot.pack(side="left", padx=(0, px(5)))
        self._dot_id = self._dot.create_oval(0, 0, px(7), px(7), fill=MUTED, outline="")
        self.status = ttk.Label(indicator, style="Key.TLabel", width=9, anchor="center")
        self.status.pack(side="left")

        self.hint = ttk.Label(body, style="Muted.App.TLabel")
        self.hint.grid(row=1, column=0, sticky="w", pady=(px(4), px(19)))

        card = ttk.Frame(body, style="Card.TFrame", padding=(px(15), px(12)))
        card.grid(row=2, column=0, sticky="ew")
        card.columnconfigure(0, weight=1)
        ttk.Label(card, text="Typing speed", style="Card.TLabel").grid(row=0, column=0, sticky="w")
        self.speed_text = ttk.Label(card, style="Value.Card.TLabel")
        self.speed_text.grid(row=0, column=1, sticky="e")
        self._track = self._theme.slider()
        self.slider = ttk.Scale(
            card, style="Typer.Horizontal.TScale", from_=controller.MIN_WPM,
            to=controller.MAX_WPM, length=px(280), takefocus=True
        )
        self.slider.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(10), px(4)))
        self.slider.set(controller.DEFAULT_WPM)
        self.slider.configure(command=self._set_speed)
        self.slider.bind("<Configure>", lambda event: self._draw_track())
        self.slider.bind("<FocusIn>", lambda event: self._draw_track())
        self.slider.bind("<FocusOut>", lambda event: self._draw_track())
        self.slider.bind("<Button-1>", self._press_slider)
        self.slider.bind("<B1-Motion>", self._seek_slider)
        self.slider.bind("<ButtonRelease-1>", self._release_slider)
        for key, offset in (("Left", -SPEED_STEP), ("Down", -SPEED_STEP),
                            ("Right", SPEED_STEP), ("Up", SPEED_STEP),
                            ("Home", -controller.MAX_WPM), ("End", controller.MAX_WPM)):
            self.slider.bind(f"<{key}>", lambda event, step=offset: self._step_speed(step))
        for col, bound, alignment in ((0, controller.MIN_WPM, "w"), (1, controller.MAX_WPM, "e")):
            ttk.Label(card, text=f"{bound} WPM", style="Small.Card.TLabel").grid(
                row=2, column=col, sticky=alignment
            )
        self._set_speed(controller.DEFAULT_WPM)

        shortcuts = ttk.Frame(body, style="Card.TFrame", padding=(px(15), px(8)))
        shortcuts.grid(row=3, column=0, sticky="ew", pady=(px(13), px(12)))
        ttk.Label(shortcuts, text="Global shortcut", style="Card.TLabel").pack(side="left", pady=px(5))
        self.change = ttk.Button(shortcuts, text="Change…", style="Card.Secondary.TButton")
        self.change.pack(side="right")
        keycap = ttk.Frame(shortcuts, style="Badge.TFrame", padding=(px(7), px(3)))
        keycap.pack(side="right", padx=px(8))
        self.shortcut = ttk.Label(keycap, text=key_name, style="Key.TLabel")
        self.shortcut.pack()
        stats = ttk.Frame(body, style="Card.TFrame", padding=(px(15), px(10)))
        stats.grid(row=4, column=0, sticky="ew", pady=(0, px(12)))
        self._stat_values = []
        for column, label in enumerate(("Words sent", "Elapsed", "Measured WPM")):
            stats.columnconfigure(column, weight=1, uniform="session-stat")
            ttk.Label(stats, text=label, style="Small.Card.TLabel").grid(
                row=0, column=column, sticky="w"
            )
            value = ttk.Label(stats, style="Value.Card.TLabel")
            value.grid(row=1, column=column, sticky="w", pady=(px(3), 0))
            self._stat_values.append(value)
        self._last_stats = None
        footer = tk.Frame(body, background=BG)
        footer.grid(row=5, column=0, sticky="ew")
        self.exit = ttk.Button(footer, text="Exit", style="Secondary.TButton", command=root.quit)
        self.exit.pack(side="right")
        self.minimize = ttk.Button(footer, text="Minimize", style="Secondary.TButton", command=root.iconify)
        self.minimize.pack(side="right", padx=(0, px(6)))
        self.update_status()

    def post_hotkey(self):
        """The listener thread queues an intent without making any Tcl calls."""
        if not self.editing_shortcut:
            self._hotkeys.put(None)

    def set_shortcut(self, label):
        self.shortcut.configure(text=label)
        self._presentation = None
        self._render()

    def _step_speed(self, step):
        self.slider.set(self._speed + step)
        return "break"

    def _press_slider(self, event):
        self.slider.focus_set()
        self.slider.state(("pressed",))
        return self._seek_slider(event)

    def _seek_slider(self, event):
        thumb = self._theme.px(16)
        travel = max(1, self.slider.winfo_width() - thumb)
        fraction = (event.x - thumb / 2) / travel
        low, high = self.controller.MIN_WPM, self.controller.MAX_WPM
        speed = round((low + (high - low) * fraction) / SPEED_STEP) * SPEED_STEP
        self.slider.set(speed)
        return "break"

    def _release_slider(self, event):
        self.slider.state(("!pressed",))
        return self._seek_slider(event)

    def _set_speed(self, value):
        speed = round(float(value) / SPEED_STEP) * SPEED_STEP
        self._speed = speed
        self.controller.set_speed(speed)
        self.speed_text.configure(text=f"{speed} WPM")
        self._draw_track()

    def _draw_track(self):
        width = self.slider.winfo_width()
        if width <= 1:
            return
        height = self._track.height()
        self._track.configure(width=width)
        self._track.put(MUTED if self.slider.instate(("focus",)) else BORDER, to=(0, 0, width, height))
        fraction = (self._speed - self.controller.MIN_WPM) / (self.controller.MAX_WPM - self.controller.MIN_WPM)
        thumb = self._theme.px(16)
        filled = round(thumb / 2 + (width - thumb) * fraction)
        self._track.put(ACCENT, to=(0, 0, filled, height))

    def update_status(self):
        while not self._hotkeys.empty():
            self._hotkeys.get_nowait()
            if self.editing_shortcut:
                continue
            if self.controller.state != "idle":
                self.controller.finish_word()
            elif self.can_type():
                self.controller.toggle()
        self._render()

    def _render(self):
        state = self.controller.state
        words, elapsed = self.controller.session_stats
        minutes, seconds = divmod(int(elapsed), 60)
        measured = str(round(words * 60 / elapsed)) if words and elapsed >= 1 else "—"
        if (stats := (str(words), f"{minutes:02d}:{seconds:02d}", measured)) != self._last_stats:
            for label, value in zip(self._stat_values, stats):
                label.configure(text=value)
            self._last_stats = stats
        if state == "typing":
            presentation = ("Typing", "Press the shortcut again to stop.")
        elif state == "finishing":
            presentation = ("Finishing", "Completing the current word.")
        else:
            presentation = ("Ready", "Focus a text field, then press the shortcut.")
        if presentation != self._presentation:
            label, hint = presentation
            if self._presentation is not None and label != self._presentation[0]:
                self._transition = monotonic()
            self._presentation = presentation
            self.status.configure(text=label)
            self.hint.configure(text=hint)
            self.change.state(("!disabled",) if state == "idle" else ("disabled",))

        elapsed = monotonic() - self._transition
        color = MUTED if presentation[0] == "Ready" else ACCENT
        if color == ACCENT and elapsed < 0.16:
            # Briefly brighten the dot on a state transition, then ease to its resting color.
            weight = 1 - max(0, elapsed) / 0.16
            color = f"#{round(168 + 40 * weight):02x}{round(184 + 33 * weight):02x}ff"
        if color != self._last_dot_color:
            self._dot.itemconfigure(self._dot_id, fill=color)
            self._last_dot_color = color
