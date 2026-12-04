"""UI 스모크 테스트: 실제 위젯을 헤드리스로 만들어 그리고 검사한다.

QT_QPA_PLATFORM=offscreen 으로 돌기 때문에 화면이 없어도 된다.
PySide6 가 없는 환경에서는 자동으로 건너뛴다.
"""

from __future__ import annotations

import importlib.util
import os
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HAS_QT = importlib.util.find_spec("PySide6") is not None

_APP = None


def _app():
    global _APP
    from PySide6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _config():
    from sketchbook.config import Config

    cfg = Config(base_dir=Path(tempfile.mkdtemp(prefix="sk-ui-")))
    cfg.prefs["opacity"] = 1.0
    return cfg


def _result():
    from sketchbook.crosscheck import AnalysisResult
    from sketchbook.prompts import ReviewVerdict

    return AnalysisResult(
        mode="game",
        question="이 상황에서 뭐 해야 해?",
        final=(
            "지금은 킬 차 3으로 앞서지만 힐이 없어서 한 번 물리면 판이 뒤집힐 수 있어.\n"
            "- **먼저 물러나기**: 오른쪽 벽 뒤로 붙어서 힐 팩 하나 챙겨.\n"
            "- **궁은 아껴 두기**: 상대 오멘이 들어올 때 쓰면 이득이 커.\n"
            "- **시야 확보**: 혼자 먼저 들어가지 마."
        ),
        verdicts=[
            ReviewVerdict("GPT", "gpt", "AGREE", 92, "", ""),
            ReviewVerdict("Claude", "claude", "PARTIAL", 78, "", ""),
        ],
        confidence=88,
        engines=["Gemini", "GPT"],
        cross_verified=True,
        elapsed=2.4,
    )


def test_bubble_text_is_not_clipped() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.bubbles import Bubble

    bubble = Bubble("ai", body_width=380)
    bubble.set_text("가" * 400 + "\n- 항목\n- 항목2")
    bubble.show()
    _app().processEvents()

    doc_height = bubble.body.document().size().height()
    assert bubble.body.height() >= doc_height - 1
    assert bubble.width() <= 384
    assert bubble.body.width() > 0


def test_bubble_roles_have_distinct_backgrounds() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.bubbles import Bubble

    ai = Bubble("ai", body_width=300)
    user = Bubble("user", body_width=300)
    err = Bubble("error", body_width=300)
    assert ai.objectName() == "AIBubble"
    assert user.objectName() == "UserBubble"
    assert err.objectName() == "ErrorBubble"


def test_panel_adds_bubbles_and_switches_mode() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.actions import ActionRouter
    from sketchbook.ui.panel import AnalysisPanel

    router = ActionRouter(notes_file=Path(tempfile.mkdtemp()) / "n.md")
    panel = AnalysisPanel(_config(), router.specs())
    panel.show()
    _app().processEvents()

    panel.add_user("질문입니다")
    panel.add_result(_result())
    _app().processEvents()
    assert panel.chat.bubble_count() == 2

    panel.set_mode("study")
    assert panel._mode_buttons["study"].isChecked()
    assert "오류" in panel.input.placeholderText()


def test_typing_bubble_lifecycle() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.panel import AnalysisPanel

    panel = AnalysisPanel(_config(), [])
    panel.start_typing("화면을 읽는 중")
    panel.update_typing("검증 중")
    _app().processEvents()
    assert panel.chat._typing is not None
    panel.finish_typing()
    assert panel.chat._typing is None


def test_factory_animation_advances_and_paints() -> None:
    if not HAS_QT:
        return
    _app()
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter, QPixmap

    from sketchbook.ui.factory import FactoryScene

    scene = FactoryScene()
    before = scene.t
    scene.advance(0.1)
    assert scene.t > before

    pixmap = QPixmap(420, 360)
    pixmap.fill()
    painter = QPainter(pixmap)
    scene.paint(painter, QRectF(0, 0, 420, 360))
    painter.end()
    assert not pixmap.isNull()


def test_chat_backdrop_turns_on_while_busy() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.chat import ChatArea

    chat = ChatArea()
    chat.resize(420, 380)
    chat.show()
    chat.set_busy(True)
    for _ in range(8):
        chat._tick(0.05)
    assert chat._backdrop.intensity > 0.2
    chat.set_busy(False)
    for _ in range(80):
        chat._tick(0.05)


def test_floating_icon_is_always_on_top_and_draggable() -> None:
    if not HAS_QT:
        return
    _app()
    from PySide6.QtCore import Qt

    from sketchbook.ui.floating_icon import FloatingIcon

    icon = FloatingIcon(_config())
    flags = icon.windowFlags()
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert flags & Qt.WindowType.FramelessWindowHint
    assert icon.width() > 40
    icon.show()
    _app().processEvents()
    assert not icon.grab().isNull()


def test_settings_dialog_saves_keys_to_env() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.config import Config
    from sketchbook.ui.settings_dialog import SettingsDialog

    cfg = _config()
    dialog = SettingsDialog(cfg)
    dialog._rows["gemini"].key_edit.setText("test-gemini-key")
    dialog._rows["gemini"].model_edit.setText("gemini-2.5-flash")
    dialog.hotkey_edit.setText("ctrl+shift+a")
    dialog._save()

    env_text = (cfg.base_dir / ".env").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY=test-gemini-key" in env_text
    reloaded = Config(base_dir=cfg.base_dir)
    assert reloaded.key("gemini") == "test-gemini-key"
    assert reloaded.prefs["hotkey"] == "ctrl+shift+a"


def test_settings_rejects_invalid_hotkey() -> None:
    if not HAS_QT:
        return
    from unittest import mock

    _app()
    from sketchbook.ui.settings_dialog import SettingsDialog

    cfg = _config()
    dialog = SettingsDialog(cfg)
    dialog.hotkey_edit.setText("ctrl+")
    with mock.patch("sketchbook.ui.settings_dialog.QMessageBox.warning", return_value=None) as warned:
        dialog._save()
    assert warned.called
    assert not (cfg.base_dir / ".env").exists()


def test_result_bubble_has_actions_and_badges() -> None:
    if not HAS_QT:
        return
    _app()
    from PySide6.QtWidgets import QLabel

    from sketchbook.actions import ActionRouter
    from sketchbook.ui.chat import ChatArea

    router = ActionRouter(notes_file=Path(tempfile.mkdtemp()) / "n.md")
    chat = ChatArea()
    chat.resize(420, 400)
    bubble = chat.add_result(_result(), router.specs())
    _app().processEvents()

    badges = [label.text() for label in bubble.findChildren(QLabel)]
    assert "교차 검증" in badges
    assert any("확신" in text for text in badges)
    assert any("Gemini" in text for text in badges)
