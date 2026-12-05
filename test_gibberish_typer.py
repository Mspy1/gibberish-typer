# test_gibberish_typer.py
import threading
import time
from types import SimpleNamespace

import pytest
from pynput import keyboard

import gibberish_typer
from gibberish_typer import GibberishGenerator, TypingController, parse_hotkey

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

class RecordTyper:
    def __init__(self, on_char=None):
        self.chars = []
        self._on_char = on_char
    def type_char(self, ch):
        self.chars.append(ch)
        if self._on_char:
            self._on_char(len(self.chars))

def test_typed_text_is_words_separated_by_spaces():
    words = iter(["bano", "tesa", "milo"])
    typer = RecordTyper()
    generator = SimpleNamespace(next_word=words.__next__)
    controller = TypingController(generator, typer, sleep=lambda _: None)
    # Stop partway through the third word; a hotkey stop must finish it.
    typer._on_char = lambda count: controller.toggle() if count == 11 else None
    controller.toggle()
    wait_until_idle(controller)

    assert "".join(typer.chars) == "bano tesa milo"

def test_finish_request_completes_current_word_then_stops():
    def request_finish_twice(count):
        if count == 2:
            controller.toggle()
            controller.toggle()

    typer = RecordTyper(request_finish_twice)
    generator = SimpleNamespace(next_word=lambda: "bano")
    controller = TypingController(generator, typer, sleep=lambda _: None)
    controller.toggle()
    wait_until_idle(controller)
    assert "".join(typer.chars) == "bano"

def test_idle_after_stop_and_restartable():
    gen = GibberishGenerator(seed=5)
    rt = RecordTyper()
    ctrl = TypingController(gen, rt, sleep=lambda _: None)
    assert ctrl.toggle() == "typing"
    ctrl.stop()
    assert ctrl.state == "idle"
    assert ctrl.toggle() == "typing"
    ctrl.stop()

def test_parse_hotkey_defaults_and_case_insensitive():
    assert parse_hotkey("F8") == ("F8", "<f8>")
    assert parse_hotkey("f8") == ("F8", "<f8>")
    assert parse_hotkey("F24") == ("F24", "<f24>")
    assert parse_hotkey("Ctrl + F9") == ("Ctrl+F9", "<ctrl>+<f9>")
    assert parse_hotkey("shift+j") == ("Shift+J", "<shift>+j")
    assert parse_hotkey("win+1") == ("Win+1", "<cmd>+1")

def test_parse_hotkey_invalid_raises():
    for bad in ["F0", "F25", "a", "", "ctrl", "F-8", "F8+F8", "A+B", "Ctrl+Alt+F8", "Ctrl++"]:
        with pytest.raises(ValueError):
            parse_hotkey(bad)


def wait_until_idle(controller):
    deadline = time.monotonic() + 2
    while controller.state != "idle" and time.monotonic() < deadline:
        time.sleep(0.001)
    assert controller.state == "idle"


def test_stop_aborts_rest_of_current_word():
    typer = RecordTyper()
    controller = TypingController(GibberishGenerator(seed=5), typer, sleep=lambda _: None)
    typer._on_char = lambda count: controller.stop() if count == 1 else None

    controller.toggle()
    wait_until_idle(controller)

    assert len(typer.chars) == 1


def test_finish_requested_before_first_character_types_nothing():
    selected = threading.Event()
    proceed = threading.Event()

    class PausedGenerator:
        def next_word(self):
            selected.set()
            proceed.wait(timeout=2)
            return "bano"

    typer = RecordTyper()
    controller = TypingController(PausedGenerator(), typer, sleep=lambda _: None)
    controller.toggle()
    try:
        assert selected.wait(timeout=2)
        controller.toggle()
    finally:
        proceed.set()
    wait_until_idle(controller)

    assert typer.chars == []


def test_typing_error_leaves_controller_idle_and_restartable(capsys):
    def fail_first_character(count):
        if count == 1:
            raise OSError("input unavailable")
        controller.stop()

    typer = RecordTyper(fail_first_character)
    controller = TypingController(GibberishGenerator(seed=5), typer, sleep=lambda _: None)
    controller.toggle()
    wait_until_idle(controller)

    assert "input unavailable" in capsys.readouterr().err
    assert controller.toggle() == "typing"
    wait_until_idle(controller)
    assert len(typer.chars) == 2


def test_console_fallback_when_tk_cannot_create_window(monkeypatch, capsys):
    tkinter = pytest.importorskip("tkinter")

    def fail_to_create_window():
        raise tkinter.TclError("no display")

    invoked = []
    monkeypatch.setattr(tkinter, "Tk", fail_to_create_window)
    monkeypatch.setattr(gibberish_typer, "_run_console",
                        lambda controller, hotkey: invoked.append(hotkey))

    assert gibberish_typer.main(["--hotkey", "f9"]) == 0
    assert invoked == [("F9", "<f9>")]
    assert "no display" in capsys.readouterr().err


def test_speed_changes_the_next_delay_during_an_active_word():
    delays = []
    clock = SimpleNamespace(now=0)

    def sleep(delay):
        delays.append(delay)
        clock.now += delay
        if len(delays) == 1:
            controller.set_speed(100)
        if len(delays) == 2:
            controller.stop()

    rng = SimpleNamespace(uniform=lambda low, high: (low + high) / 2, random=lambda: 1)
    controller = TypingController(
        SimpleNamespace(next_word=lambda: "bano"), RecordTyper(), rng=rng,
        sleep=sleep, clock=lambda: clock.now,
    )
    controller.toggle()
    wait_until_idle(controller)
    assert delays[1] == pytest.approx(2 * delays[0])


@pytest.mark.parametrize("wpm", [50, 200, 350])
def test_word_cadence_counts_words_and_compensates_for_overhead(wpm):
    clock = SimpleNamespace(now=0)
    words = iter(["ba", "galonusta", "tino"])
    starts = []
    word_start = True

    def send(ch):
        nonlocal word_start
        if word_start:
            starts.append(clock.now)
            if len(starts) == 3:
                controller.stop()
        word_start = ch == " "
        clock.now += 0.004

    def wait(delay):
        clock.now += delay + 0.006

    controller = TypingController(
        SimpleNamespace(next_word=words.__next__), SimpleNamespace(type_char=send),
        sleep=wait, clock=lambda: clock.now,
    )
    controller.set_speed(wpm)
    controller.toggle()
    wait_until_idle(controller)
    assert starts == pytest.approx([0, 60 / wpm, 120 / wpm], abs=0.0061)


def test_finish_word_is_observable_until_worker_stops():
    states = []

    def request_finish(count):
        if count == 1:
            controller.finish_word()
            states.append(controller.state)

    typer = RecordTyper(request_finish)
    controller = TypingController(
        SimpleNamespace(next_word=lambda: "bano"), typer, sleep=lambda _: None
    )
    controller.toggle()
    wait_until_idle(controller)
    assert states == ["finishing"]
    assert "".join(typer.chars) == "bano"


def test_hotkey_listener_rebinds_without_allowing_injected_keys():
    hits = []
    listener = gibberish_typer.HotkeyListener("<f8>", lambda: hits.append("activated"))
    listener._press(keyboard.Key.f8, True)
    assert hits == []
    listener._press(keyboard.Key.f8)
    listener._press(keyboard.Key.f8)
    assert hits == []
    listener._release(keyboard.Key.f8)
    assert hits == ["activated"]
    listener.set_shortcut("<ctrl>+<f9>")
    listener._press(keyboard.Key.f8)
    listener._press(keyboard.Key.f9)
    assert hits == ["activated"]
    listener._press(keyboard.Key.ctrl_l)
    assert hits == ["activated"]
    listener._release(keyboard.Key.f9)
    assert hits == ["activated"]
    listener._release(keyboard.Key.ctrl_l, True)
    assert hits == ["activated"]
    listener._release(keyboard.Key.ctrl_l)
    assert hits == ["activated", "activated"]
    listener._press(keyboard.Key.ctrl_l)
    listener._press(keyboard.Key.f9)
    listener._release(keyboard.Key.ctrl_l)
    listener._release(keyboard.Key.f9)
    assert hits == ["activated", "activated", "activated"]


def test_saved_shortcut_round_trips_and_rejects_invalid_values(tmp_path):
    path = tmp_path / "config" / "shortcut.txt"
    gibberish_typer.save_shortcut(path, "Ctrl+F9")
    assert gibberish_typer.load_shortcut(path) == ("Ctrl+F9", "<ctrl>+<f9>")
    path.write_text("F25", encoding="utf-8")
    assert gibberish_typer.load_shortcut(path) == ("F8", "<f8>")


@pytest.fixture
def desktop_window():
    tk = pytest.importorskip("tkinter")
    import gibberish_ui

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Windows desktop unavailable: {exc}")
    root.withdraw()
    target = SimpleNamespace(available=False)
    controller = TypingController(GibberishGenerator(seed=5), RecordTyper())
    window = gibberish_ui.TyperWindow(
        root, controller, "F24", lambda: target.available
    )
    yield window, controller, target
    controller.stop()
    root.destroy()


def test_shortcut_requires_an_external_target(desktop_window):
    window, controller, _ = desktop_window
    window.post_hotkey()
    window.update_status()
    assert controller.state == "idle"
    assert window.status["text"] == "Ready"


def test_shortcut_label_reflects_new_binding(desktop_window):
    window, _, _ = desktop_window
    window.set_shortcut("Ctrl+F9")
    assert window.shortcut["text"] == "Ctrl+F9"


def test_shortcut_starts_immediately_and_stops_typing(desktop_window):
    window, controller, target = desktop_window
    target.available = True
    window.post_hotkey()
    window.update_status()
    assert controller.state == "typing"
    assert window.status["text"] == "Typing"
    window.post_hotkey()
    window.update_status()
    wait_until_idle(controller)
    window.update_status()
    assert window.status["text"] == "Ready"


def test_speed_slider_snaps_and_updates_visible_value(desktop_window):
    window, _, _ = desktop_window
    window.slider.set(277)
    assert window.speed_text["text"] == "275 WPM"


def test_slider_drag_changes_speed_to_endpoints(desktop_window):
    window, _, _ = desktop_window
    window.root.deiconify()
    window.root.update_idletasks()
    slider = window.slider
    width = slider.winfo_width()
    y = slider.winfo_height() // 2
    slider.event_generate("<ButtonPress-1>", x=width // 2, y=y)
    assert window.speed_text["text"] == "200 WPM"
    slider.event_generate("<B1-Motion>", x=1, y=y)
    assert window.speed_text["text"] == "50 WPM"
    slider.event_generate("<ButtonRelease-1>", x=width - 1, y=y)
    assert window.speed_text["text"] == "350 WPM"


def test_worker_stops_when_its_typing_target_is_lost():
    attempted = []

    def type_char(ch):
        attempted.append(ch)
        if len(attempted) == 3:
            controller.stop()
        return len(attempted) == 1

    controller = TypingController(
        SimpleNamespace(next_word=lambda: "bano"),
        SimpleNamespace(type_char=type_char),
        sleep=lambda _: None,
    )
    controller.toggle()
    wait_until_idle(controller)
    assert attempted == ["b", "a"]


def test_shutdown_signals_worker_before_waiting_for_the_listener():
    controller = TypingController(GibberishGenerator(seed=5), RecordTyper())
    controller.toggle()
    observed = []
    listener = SimpleNamespace(stop=lambda: None,
                               join=lambda: observed.append(controller.state))
    gibberish_typer._stop_input(listener, controller)
    assert observed[0] in {"finishing", "idle"}


def test_session_stats_count_complete_words_and_freeze_when_stopped():
    clock = SimpleNamespace(now=10)
    emitted = []

    def send(ch):
        emitted.append(ch)
        clock.now += 0.5
        if len(emitted) == 2:
            controller.finish_word()

    controller = TypingController(
        SimpleNamespace(next_word=lambda: "bano"), SimpleNamespace(type_char=send),
        clock=lambda: clock.now, sleep=lambda _: None,
    )
    assert controller.session_stats == (0, 0.0)
    controller.toggle()
    wait_until_idle(controller)
    clock.now += 20
    assert emitted == list("bano")
    assert controller.session_stats == (1, 2.0)


def test_session_stats_reset_and_exclude_partial_words_after_target_loss():
    attempted = []

    def send(ch):
        attempted.append(ch)
        if len(attempted) == 4:
            controller.finish_word()
        return len(attempted) <= 5

    controller = TypingController(
        SimpleNamespace(next_word=lambda: "bano"), SimpleNamespace(type_char=send),
        sleep=lambda _: None,
    )
    controller.toggle()
    wait_until_idle(controller)
    assert controller.session_stats[0] == 1
    controller.toggle()
    wait_until_idle(controller)
    assert attempted == list("banoba")
    assert controller.session_stats[0] == 0
