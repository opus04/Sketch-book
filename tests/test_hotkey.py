"""전역 단축키 파싱 테스트 (OS 등록은 윈도우에서만)."""

from __future__ import annotations

from sketchbook.hotkey import MOD_ALT, MOD_CONTROL, MOD_SHIFT, hotkey_label, parse_hotkey


def test_parse_ctrl_shift_a() -> None:
    mods, vk = parse_hotkey("ctrl+shift+a")
    assert mods == MOD_CONTROL | MOD_SHIFT
    assert vk == ord("A")


def test_parse_alt_and_function_key() -> None:
    mods, vk = parse_hotkey("Alt+F4")
    assert mods == MOD_ALT
    assert vk == 0x73


def test_parse_space_and_case_insensitive() -> None:
    _, vk = parse_hotkey("CTRL+ALT+SPACE")
    assert vk == 0x20


def test_parse_invalid_raises() -> None:
    for bad in ("", "ctrl+", "ctrl+shift+?"):
        try:
            parse_hotkey(bad)
        except ValueError:
            continue
        raise AssertionError(f"{bad!r} 는 ValueError 여야 합니다")


def test_label_is_pretty() -> None:
    assert hotkey_label("ctrl+shift+a") == "Ctrl+Shift+A"
    assert hotkey_label("alt+f4") == "Alt+F4"
