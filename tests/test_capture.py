"""화면 캡처·리사이즈·인코딩 테스트 (가짜 mss 사용)."""

from __future__ import annotations

import base64
import io

from PIL import Image

from sketchbook.capture import (
    Capture,
    CaptureError,
    available_monitors,
    capture_screen,
    encode_jpeg,
    resize_for_model,
)


class FakeShot:
    def __init__(self, width: int, height: int) -> None:
        self.size = (width, height)
        # BGRA 버퍼
        self.bgra = bytes([255, 200, 120, 255]) * (width * height)


class FakeMSS:
    def __init__(self) -> None:
        self.monitors = [
            {"left": 0, "top": 0, "width": 3840, "height": 1080},
            {"left": 0, "top": 0, "width": 1920, "height": 1080},
            {"left": 1920, "top": 0, "width": 1920, "height": 1080},
        ]
        self.grabbed: list[dict] = []

    def __enter__(self) -> "FakeMSS":
        return self

    def __exit__(self, *args) -> None:
        return None

    def mss(self) -> "FakeMSS":
        return self

    def grab(self, monitor: dict) -> FakeShot:
        self.grabbed.append(monitor)
        return FakeShot(monitor["width"], monitor["height"])


def test_resize_keeps_aspect_and_only_shrinks() -> None:
    image = Image.new("RGB", (1920, 1080), (10, 20, 30))
    small = resize_for_model(image, 960)
    assert small.size == (960, 540)
    same = resize_for_model(image, 3840)
    assert same.size == (1920, 1080)


def test_encode_jpeg_respects_quality_and_size() -> None:
    noise = Image.effect_noise((640, 360), 80).convert("RGB")
    data = encode_jpeg(noise, quality=85)
    assert data[:2] == b"\xff\xd8"  # JPEG SOI
    assert len(data) < 3_500_000


def test_capture_summary_and_data_url() -> None:
    image = Image.new("RGB", (800, 450), (30, 30, 30))
    jpeg = encode_jpeg(image, 80)
    capture = Capture(image=image, jpeg=jpeg, monitor=1, source_size=(1600, 900), captured_at=0.0)
    assert capture.data_url().startswith("data:image/jpeg;base64,")
    assert base64.b64decode(capture.b64)[:2] == b"\xff\xd8"
    assert "800x450" in capture.summary()
    assert abs(capture.scale - 0.5) < 1e-6


def test_capture_screen_downscales_and_picks_monitor() -> None:
    fake = FakeMSS()
    capture = capture_screen(monitor=2, max_side=960, quality=80, mss_module=fake)
    assert capture.image.size == (960, 540)
    assert capture.source_size == (1920, 1080)
    assert fake.grabbed[-1]["left"] == 1920


def test_capture_screen_falls_back_to_primary() -> None:
    fake = FakeMSS()
    capture = capture_screen(monitor=99, max_side=1280, quality=80, mss_module=fake)
    assert capture.monitor in (0, 1)


def test_available_monitors_labels() -> None:
    monitors = available_monitors(FakeMSS())
    assert monitors[0]["label"].startswith("모든 화면")
    assert monitors[1]["width"] == 1920
    assert monitors[0]["index"] == 0


def test_missing_mss_gives_korean_error() -> None:
    import sketchbook.capture as capture_module

    original = capture_module._import_mss
    try:
        capture_module._import_mss = lambda: (_ for _ in ()).throw(CaptureError("mss 없음 테스트"))
        try:
            capture_screen(mss_module=None)
        except CaptureError as exc:
            assert "테스트" in str(exc)
        else:
            raise AssertionError("CaptureError 가 필요합니다")
    finally:
        capture_module._import_mss = original


def test_jpeg_bytes_are_reproducible_in_size() -> None:
    image = Image.new("RGB", (1280, 720), (250, 246, 240))
    first = encode_jpeg(image, 85)
    second = encode_jpeg(image, 85)
    assert len(first) == len(second)
    decoded = Image.open(io.BytesIO(first))
    assert decoded.size == (1280, 720)
