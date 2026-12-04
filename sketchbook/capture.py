"""화면 캡처 + 모델에 보낼 이미지 최적화.

- ``mss`` 로 현재 모니터를 빠르게 찍고(멀티모니터 지원),
- ``Pillow`` 로 긴 변 기준 축소 → JPEG 압축 → base64 로 만든다.
- 모델에 너무 큰 이미지를 보내면 느리고 비싸므로, 긴 변/용량 상한을 둔다.
"""

from __future__ import annotations

import base64
import io
import time
from dataclasses import dataclass
from typing import Any

from PIL import Image

# 모델에 보내는 이미지의 대략적인 상한 (Gemini/OpenAI/Claude 모두 여유 있게 받는 크기)
MAX_JPEG_BYTES = 3_500_000


class CaptureError(RuntimeError):
    """화면을 찍을 수 없을 때(라이브러리 없음, 권한, 모니터 없음 등)."""


@dataclass
class Capture:
    """캡처 결과 묶음."""

    image: Image.Image
    jpeg: bytes
    monitor: int
    source_size: tuple[int, int]
    captured_at: float
    mode: str = "image/jpeg"

    @property
    def b64(self) -> str:
        return base64.b64encode(self.jpeg).decode("ascii")

    @property
    def sent_size(self) -> tuple[int, int]:
        return self.image.size

    @property
    def scale(self) -> float:
        width = self.source_size[0] or 1
        return self.image.size[0] / width

    def data_url(self) -> str:
        return f"data:{self.mode};base64,{self.b64}"

    def summary(self) -> str:
        sw, sh = self.source_size
        w, h = self.image.size
        return f"{w}x{h} (원본 {sw}x{sh}, {len(self.jpeg) / 1024:.0f}KB)"


def _import_mss():
    try:
        import mss  # noqa: F401
    except Exception as exc:  # pragma: no cover - 환경 의존
        raise CaptureError(
            "화면 캡처 라이브러리(mss)를 불러오지 못했습니다. "
            "`pip install -r requirements.txt` 로 다시 설치해 주세요."
        ) from exc
    return mss


def available_monitors(mss_module: Any | None = None) -> list[dict]:
    """캡처 가능한 모니터 목록. index 0 은 '모든 화면'.

    mss 가 플랫폼 라이브러리를 못 찾는 등 환경 문제로 실패하면 CaptureError 로
    바꿔서 올린다(설정 창은 그때 '모니터 1~3' 기본 목록을 보여 준다).
    """
    mss_module = mss_module or _import_mss()
    try:
        with mss_module.mss() as sct:
            monitors = list(sct.monitors)
    except CaptureError:
        raise
    except Exception as exc:  # 환경 의존(라이브러리·권한·디스플레이 없음)
        raise CaptureError(f"모니터 목록을 읽지 못했습니다: {exc}") from exc
    result: list[dict] = []
    for index, mon in enumerate(monitors):
        label = "모든 화면" if index == 0 else f"모니터 {index}"
        result.append(
            {
                "index": index,
                "label": f"{label} ({mon['width']}x{mon['height']})",
                "width": mon["width"],
                "height": mon["height"],
                "left": mon["left"],
                "top": mon["top"],
            }
        )
    return result


def resize_for_model(image: Image.Image, max_side: int) -> Image.Image:
    """긴 변이 ``max_side`` 를 넘지 않도록 비율을 유지해 줄인다."""
    if max_side < 256:
        max_side = 256
    width, height = image.size
    longest = max(width, height)
    if longest <= max_side:
        return image
    ratio = max_side / float(longest)
    new_size = (max(1, int(round(width * ratio))), max(1, int(round(height * ratio))))
    return image.resize(new_size, Image.LANCZOS)


def encode_jpeg(image: Image.Image, quality: int = 85, max_bytes: int = MAX_JPEG_BYTES) -> bytes:
    """JPEG 로 인코딩하되 용량이 너무 크면 품질을 낮춰 다시 시도한다."""
    quality = max(40, min(95, int(quality)))
    if image.mode != "RGB":
        image = image.convert("RGB")
    data = b""
    current = quality
    for _ in range(4):
        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=current, optimize=True)
        data = buf.getvalue()
        if len(data) <= max_bytes:
            return data
        current = max(40, current - 15)
    return data


def _to_pil(shot: Any) -> Image.Image:
    """mss 의 BGRA 스크린샷을 PIL RGB 로."""
    return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


def capture_screen(
    monitor: int = 1,
    max_side: int = 1560,
    quality: int = 85,
    mss_module: Any | None = None,
) -> Capture:
    """현재 화면을 찍어 모델 전송용으로 최적화한다."""
    mss_module = mss_module or _import_mss()
    try:
        with mss_module.mss() as sct:
            monitors = list(sct.monitors)
            if not monitors:
                raise CaptureError("캡처할 모니터를 찾지 못했습니다.")
            index = monitor if 0 <= monitor < len(monitors) else 1
            if index >= len(monitors):
                index = 0 if len(monitors) == 1 else 1
            shot = sct.grab(monitors[index])
    except CaptureError:
        raise
    except Exception as exc:
        raise CaptureError(f"화면을 캡처하지 못했습니다: {exc}") from exc

    image = _to_pil(shot)
    source_size = image.size
    small = resize_for_model(image, max_side)
    jpeg = encode_jpeg(small, quality)
    return Capture(
        image=small,
        jpeg=jpeg,
        monitor=index,
        source_size=source_size,
        captured_at=time.time(),
    )


def save_capture(capture: Capture, path: str) -> None:
    """디버깅용: 마지막 캡처를 파일로 남긴다."""
    capture.image.save(path, "PNG")
