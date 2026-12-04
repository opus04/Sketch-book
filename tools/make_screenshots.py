"""문서용 스크린샷 생성 (헤드리스 렌더링).

    python tools/make_screenshots.py

`assets/screenshots/` 에 패널·플로팅 아이콘·설정 창 이미지를 만든다.
실제 윈도우 없이도(QT_QPA_PLATFORM=offscreen) 같은 UI 를 그대로 렌더링한다.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SKETCHBOOK_HOME", tempfile.mkdtemp(prefix="sk-"))
os.environ.setdefault("SKETCHBOOK_ASSETS", str(ROOT / "assets"))

from PySide6.QtGui import QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from PIL import Image, ImageDraw  # noqa: E402

from sketchbook.actions import ActionRouter  # noqa: E402
from sketchbook.config import Config  # noqa: E402
from sketchbook.crosscheck import AnalysisResult  # noqa: E402
from sketchbook.prompts import ReviewVerdict  # noqa: E402
from sketchbook.ui.panel import AnalysisPanel  # noqa: E402
from sketchbook.ui.settings_dialog import SettingsDialog  # noqa: E402
from sketchbook.ui.floating_icon import FloatingIcon  # noqa: E402
from sketchbook.theme import base_qss  # noqa: E402
from sketchbook.version import APP_NAME, __version__  # noqa: E402

OUT = ROOT / "assets" / "screenshots"


def fake_game_screen(width: int = 640, height: int = 360):
    """말풍선 썸네일용 가짜 게임 화면."""
    img = Image.new("RGB", (width, height), (24, 26, 34))
    d = ImageDraw.Draw(img)
    for i in range(height):
        d.line([(0, i), (width, i)], fill=(24 + i // 8, 26 + i // 10, 36 + i // 7))
    d.rectangle([0, height - 70, width, height], fill=(18, 20, 27))
    d.rectangle([24, 24, 210, 66], fill=(38, 42, 56))
    d.text((36, 38), "12 : 9   ROUND 3", fill=(232, 220, 200))
    d.ellipse([width // 2 - 90, height // 2 - 90, width // 2 + 90, height // 2 + 90], outline=(90, 96, 120), width=2)
    for i, x in enumerate([70, 130, 190, 250, 310]):
        d.rectangle([x, height - 52, x + 44, height - 16], fill=(46, 52, 68))
        d.text((x + 8, height - 40), f"P{i + 1}", fill=(200, 206, 226))
    return img


def pil_to_pixmap(img: Image.Image) -> QPixmap:
    from io import BytesIO

    buf = BytesIO()
    img.save(buf, "PNG")
    pm = QPixmap()
    pm.loadFromData(buf.getvalue(), "PNG")
    return pm


def sample_result() -> AnalysisResult:
    return AnalysisResult(
        mode="game",
        question="이 상황에서 뭐 해야 해?",
        final=(
            "지금은 킬 차 3으로 앞서지만 힐이 없어서 한 번 물리면 판이 뒤집힐 수 있어.\n"
            "- **먼저 물러나기**: 맵 오른쪽 벽 뒤로 붙어서 힐 팩 하나 챙겨.\n"
            "- **궁은 아껴 두기**: 상대 오멘이 들어올 때 쓰면 이득이 커.\n"
            "- **시야 확보**: 아군 정찰이 12시 방향을 보고 있어. 혼자 먼저 들어가지 마.\n"
            "다음에 볼 것: 라운드 종료 30초 전, 상대 궁 남았는지 확인."
        ),
        draft="1차 분석 초안",
        verdicts=[
            ReviewVerdict("GPT", "결정", "AGREE", 92, "수치 일치", ""),
            ReviewVerdict("Claude", "결정", "PARTIAL", 78, "힐 팩 위치 보완", ""),
        ],
        confidence=88,
        engines=["Gemini", "GPT", "Claude"],
        cross_verified=True,
        elapsed=3.4,
        screen_meta="1560x878",
    )


def flatten(pixmap: QPixmap, top: str = "#0A0F1E", bottom: str = "#161F3A", margin: int = 18) -> Image.Image:
    """투명 창을 검푸른 밤 배경 위에 평평하게 얹는다(미리보기용)."""
    from PySide6.QtGui import QImage

    width = pixmap.width() + margin * 2
    height = pixmap.height() + margin * 2
    base = Image.new("RGBA", (width, height))
    d = ImageDraw.Draw(base)
    c1 = tuple(int(top[i : i + 2], 16) for i in (1, 3, 5))
    c2 = tuple(int(bottom[i : i + 2], 16) for i in (1, 3, 5))
    for y in range(height):
        t = y / max(1, height - 1)
        d.line([(0, y), (width, y)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(3)) + (255,))
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    layer = Image.frombytes("RGBA", (image.width(), image.height()), bytes(image.constBits()), "raw", "BGRA")
    base.alpha_composite(layer, (margin, margin))
    return base


def greeting_result() -> AnalysisResult:
    """빈 화면에서 처음 만났을 때의 짧은 인사 말풍선."""
    return AnalysisResult(
        mode="game",
        question="",
        final=(
            "화면을 찍어서 물어보면 바로 분석해 줄게.\n"
            "- **게임**: 지금 상황에서 뭘 할지\n"
            "- **과제**: 오류·요약·풀이 힌트\n"
            "아래에 질문을 적고 분석을 누르면 돼."
        ),
        engines=["Gemini"],
        elapsed=0.9,
        confidence=0,
    )


def _working_panel(app, cfg, router, mode: str, stage: str | None, stage_text: str, question: str):
    """작업 중 화면 하나(모드별 로봇 공장 동작)."""
    panel = AnalysisPanel(cfg, router.specs())
    panel.set_mode(mode)
    panel.set_status("Gemini 무료 · GPT · Claude · 교차 검증 켜짐" if stage else "Gemini 무료 · 자체 검증")
    panel.set_hotkey_hint("Ctrl+Shift+A")
    panel.add_user(question, pil_to_pixmap(fake_game_screen()))
    panel.start_typing(stage_text)
    panel.set_busy(True)
    panel.set_factory_stage(stage or "analyze")
    # 배경 애니메이션이 완전히 켜진 상태로 고정
    panel.chat._backdrop.scene.t = 6.4  # noqa: SLF001
    panel.chat._backdrop.intensity = 1.0  # noqa: SLF001
    panel.chat._backdrop.update()
    app.processEvents()
    panel.chat._scroll_bottom()  # noqa: SLF001
    panel.repaint()
    app.processEvents()
    return panel


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(base_qss())

    cfg = Config(base_dir=Path(os.environ["SKETCHBOOK_HOME"]))
    cfg.prefs.update({"opacity": 1.0, "mode": "game"})
    router = ActionRouter(notes_file=Path(os.environ["SKETCHBOOK_HOME"]) / "notes.md")

    # 1) 평소(결과 말풍선)
    panel = AnalysisPanel(cfg, router.specs())
    panel.move(0, 0)
    panel.show()
    panel.set_status("Gemini 무료 · GPT · Claude · 교차 검증 켜짐")
    panel.set_hotkey_hint("Ctrl+Shift+A")
    panel.chat.add_system(f"{APP_NAME} {__version__}")
    panel.add_user("이 상황에서 뭐 해야 해?", pil_to_pixmap(fake_game_screen()))
    panel.add_result(sample_result())
    app.processEvents()
    panel.chat._scroll_bottom()  # noqa: SLF001 - 마지막 말풍선이 보이게
    panel.repaint()
    app.processEvents()
    flatten(panel.grab()).save(str(OUT / "panel.png"))
    print("wrote", OUT / "panel.png")
    # 앱 이름(Will)을 따른 대표 스크린샷
    flatten(panel.grab()).save(str(OUT / "panel_will.png"))
    print("wrote", OUT / "panel_will.png")

    # 2) 작업 중 — 모드별 로봇 동작
    shots = [
        ("game", "analyze", "Gemini가 화면을 읽는 중", "이 상황에서 뭐 해야 해?", "panel_working_game.png"),
        ("study", "analyze", "Gemini가 코드를 읽는 중", "이 오류 왜 나는 거야?", "panel_working_study.png"),
        ("free", "analyze", "화면에서 답을 찾는 중", "화면에 있는 이거 설명해 줘", "panel_working_question.png"),
        ("game", "review", "GPT가 1차 분석을 검토하는 중", "이 상황에서 뭐 해야 해?", "panel_working_verify.png"),
    ]
    for mode, stage, text, question, filename in shots:
        p = _working_panel(app, cfg, router, mode, stage, text, question)
        flatten(p.grab()).save(str(OUT / filename))
        print("wrote", OUT / filename)

    # README 호환용 대표 이미지(게임 모드)
    flatten(_working_panel(app, cfg, router, "game", "analyze", "Gemini가 화면을 읽는 중", "이 상황에서 뭐 해야 해?").grab()).save(
        str(OUT / "panel_working.png")
    )
    print("wrote", OUT / "panel_working.png")

    # 3) 플로팅 아이콘
    icon = FloatingIcon(cfg)
    icon.show()
    app.processEvents()
    flatten(icon.grab(), margin=10).save(str(OUT / "floating_icon.png"))
    print("wrote", OUT / "floating_icon.png")

    # 4) 설정 창
    dialog = SettingsDialog(cfg)
    dialog.show()
    app.processEvents()
    flatten(dialog.grab(), margin=10).save(str(OUT / "settings.png"))
    print("wrote", OUT / "settings.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
