"""Regression tests for the terminal light patterns and their CLI entry points."""

from unittest.mock import Mock, call

import pytest

from will_it_python import police_lights as lights

MODES = [
    ("emergency", lights.emgy, 0.35),
    ("traffic-stop", lights.traffic_stop, 0.6),
    ("pursuit", lights.pursuit, 0.2),
    ("code-3", lights.code3, 0.25),
    ("cruise", lights.cruise, 0.8),
]


@pytest.mark.parametrize(
    ("mode", "cycle"),
    [
        ("emergency", "LR"),
        ("traffic-stop", "LR"),
        ("pursuit", "B-"),
        ("code-3", "LRLRLR"),
        ("cruise", "LR"),
        ("unknown", "LR"),
        ("", "LR"),
    ],
)
def test_pattern_repeats(mode, cycle):
    states = {
        "L": (True, False),
        "R": (False, True),
        "B": (True, True),
        "-": (False, False),
    }
    expected = [states[char] for char in cycle]
    frames = [lights.get_pattern(mode, i) for i in range(24)]
    assert frames == expected * (24 // len(cycle))


@pytest.mark.parametrize(("mode", "entry_point", "speed"), MODES)
def test_mode_and_shortcut(mode, entry_point, speed, monkeypatch):
    assert lights.get_mode_speed(mode) == speed
    simulate = Mock()
    monkeypatch.setattr(lights, "simulate_lights", simulate)
    monkeypatch.setattr("sys.argv", ["police_lights", "--mode", mode])
    assert lights.main() == 0
    simulate.assert_called_once_with(duration=10.0, speed=None, mode=mode)
    simulate.reset_mock()
    monkeypatch.setattr("sys.argv", ["lights", "-d", "1.5", "-s", "0.1"])
    assert entry_point() == 0
    simulate.assert_called_once_with(duration=1.5, speed=0.1, mode=mode)


def test_cli_defaults(monkeypatch):
    assert lights.get_mode_speed("unknown") == 0.5
    simulate = Mock()
    monkeypatch.setattr(lights, "simulate_lights", simulate)
    monkeypatch.setattr("sys.argv", ["police_lights"])
    assert lights.main() == 0
    simulate.assert_called_once_with(duration=10.0, speed=None, mode="emergency")


def test_unknown_cli_mode(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["police_lights", "-m", "unknown"])
    with pytest.raises(SystemExit) as exc:
        lights.main()
    assert exc.value.code != 0
    assert "invalid choice" in capsys.readouterr().err


@pytest.mark.parametrize(("arg", "value"), [("duration", "0"), ("speed", "-1")])
def test_nonpositive_timing(arg, value, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["police_lights", f"--{arg}", value])
    assert lights.main() == 1
    assert f"{arg} must be positive" in capsys.readouterr().err


def test_render_frame():
    red = f"{lights.RED_BG}{' ' * 10}{lights.RESET}"
    dark = "   ....   "
    assert lights.draw_light(lights.BLUE_BG, False) == dark
    frame = lights.draw_lights(True, False, "cruise").splitlines()
    assert len(frame) == 6
    assert frame[2] == f"║{red}║     ║{dark}║"
    assert frame[-1].strip() == "Mode: CRUISE"


def test_two_frames_clear_once(monkeypatch, capsys):
    clock = Mock()
    clock.time.side_effect = [0, 0, 1, 2]
    monkeypatch.setattr(lights, "time", clock)
    lights.simulate_lights(duration=2, mode="cruise")
    output = capsys.readouterr().out
    assert clock.sleep.call_args_list == [call(0.8), call(0.8)]
    assert output.startswith(lights.HIDE_CURSOR)
    assert output.count(lights.CLEAR_LINE) == 6
    assert output.index(lights.RED_BG) < output.index(lights.CLEAR_LINE)
    assert output.index(lights.CLEAR_LINE) < output.index(lights.BLUE_BG)
    assert output.index(lights.BLUE_BG) < output.index(lights.SHOW_CURSOR)


def test_interrupt_restores_cursor(monkeypatch, capsys):
    clock = Mock()
    clock.time.return_value = 0
    clock.sleep.side_effect = KeyboardInterrupt
    monkeypatch.setattr(lights, "time", clock)
    lights.simulate_lights(speed=0.1)
    clock.sleep.assert_called_once_with(0.1)
    assert lights.SHOW_CURSOR in capsys.readouterr().out
