"""Sketchbook 아이콘 생성기.

`assets/source/robot_app_icon.jpg`(사용자가 준 로봇 아이콘)에서 바깥 검은 여백을
잘라 내고 둥근 사각형 알파 마스크를 씌워 다음 파일을 만든다.

  assets/app_icon.png        1024x1024 (투명 모서리)
  assets/app_icon_{512,256,128,64}.png
  assets/app_icon.ico        16/24/32/48/64/128/256 멀티 사이즈
  assets/robot_face.png      256x256 (헤더 아바타용 얼굴 크롭, 원형 알파)

Qt 없이 Pillow 만으로 동작한다.  실행:  python tools/make_icon.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SOURCE = ASSETS / "source" / "robot_app_icon.jpg"
FACE_SOURCE = ASSETS / "source" / "robot_face.jpg"

# 아이콘 사각형의 모서리 곡률 (한 변 대비). 원본에서 측정한 값.
CORNER_RATIO = 0.222
# 검은 여백을 남기지 않도록 살짝 안쪽으로 마스킹
INSET_RATIO = 0.006


def _square_crop(img: Image.Image, threshold: int = 30) -> Image.Image:
    """검은 배경 위 아이콘의 실제 경계를 찾아 정사각형으로 잘라 낸다."""
    gray = img.convert("L")
    mask = gray.point(lambda v: 255 if v > threshold else 0)
    bbox = mask.getbbox()
    if bbox is None:
        return img
    x0, y0, x1, y1 = bbox
    side = min(x1 - x0, y1 - y0)
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    left = int(round(cx - side / 2))
    top = int(round(cy - side / 2))
    return img.crop((left, top, left + side, top + side))


def rounded_mask(size: int, radius_ratio: float, ss: int = 4) -> Image.Image:
    """부드러운 둥근 사각형 알파 마스크(L)."""
    s = size * ss
    mask = Image.new("L", (s, s), 0)
    d = ImageDraw.Draw(mask)
    r = int(s * radius_ratio)
    inset = s * INSET_RATIO
    d.rounded_rectangle([inset, inset, s - 1 - inset, s - 1 - inset], radius=r, fill=255)
    return mask.resize((size, size), Image.LANCZOS)


def build_app_icon(size: int = 1024) -> Image.Image:
    src = Image.open(SOURCE).convert("RGB")
    square = _square_crop(src).resize((size, size), Image.LANCZOS)
    out = square.convert("RGBA")
    out.putalpha(rounded_mask(size, CORNER_RATIO))
    # 둥근 모서리 가장자리의 어두운 테두리를 아주 살짝 부드럽게
    alpha = out.getchannel("A").filter(ImageFilter.GaussianBlur(0.6))
    out.putalpha(alpha)
    return out


def build_face(size: int = 256) -> Image.Image:
    """헤더 아바타용: 로봇 얼굴만 원형으로."""
    src = Image.open(FACE_SOURCE).convert("RGB").resize((size, size), Image.LANCZOS)
    out = src.convert("RGBA")
    mask = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size * 4 - 1, size * 4 - 1], fill=255)
    out.putalpha(mask.resize((size, size), Image.LANCZOS))
    return out


def main() -> int:
    if not SOURCE.exists():
        print(f"원본 이미지가 없습니다: {SOURCE}", file=sys.stderr)
        return 1
    ASSETS.mkdir(parents=True, exist_ok=True)

    big = build_app_icon(1024)
    for name, size in {
        "app_icon.png": 1024,
        "app_icon_512.png": 512,
        "app_icon_256.png": 256,
        "app_icon_128.png": 128,
        "app_icon_64.png": 64,
    }.items():
        img = big if size == 1024 else big.resize((size, size), Image.LANCZOS)
        img.save(ASSETS / name, "PNG", optimize=True)
        print(f"wrote assets/{name}")

    ico = ASSETS / "app_icon.ico"
    big.save(
        ico,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"wrote assets/app_icon.ico ({ico.stat().st_size // 1024} KB)")

    face = build_face(256)
    face.save(ASSETS / "robot_face.png", "PNG", optimize=True)
    print("wrote assets/robot_face.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
