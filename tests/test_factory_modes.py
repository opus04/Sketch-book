"""로봇 공장이 모드(게임/과제/질문/검증)에 따라 다르게 그려지는지 검사한다.

헤드리스(QT_QPA_PLATFORM=offscreen)로 실제 QPainter 렌더링까지 확인하고,
모드별 이미지가 실제로 달라지는지(픽셀 해시)도 본다.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HAS_QT = importlib.util.find_spec("PySide6") is not None
_APP = None


def _app():
    global _APP
    from PySide6.QtWidgets import QApplication

    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def _render(mode: str, t: float = 6.4, size: tuple[int, int] = (420, 360)) -> str:
    """장면을 한 프레임 그려 픽셀 해시를 돌려준다."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QImage, QPainter

    from sketchbook.ui.factory import FactoryScene

    scene = FactoryScene()
    scene.set_mode(mode)
    scene.t = t
    image = QImage(size[0], size[1], QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    scene.paint(painter, QRectF(0, 0, size[0], size[1]))
    painter.end()
    return hashlib.sha1(bytes(image.constBits())).hexdigest()


# --- 편성 --------------------------------------------------------------------
def test_every_mode_has_robots_and_drones() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.factory import FactoryScene

    scene = FactoryScene()
    for mode in ("game", "study", "question", "verifying"):
        scene.set_mode(mode)
        info = scene.describe()
        assert info["mode"] == mode
        assert 4 <= info["walkers"] <= 6, info
        assert 1 <= info["drones"] <= 2, info
        assert 0 <= info["collab"] <= 6, info


def test_each_mode_carries_its_own_tools() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.factory import FactoryScene

    scene = FactoryScene()

    scene.set_mode("game")
    game = set(scene.describe()["carrying"])
    assert {"target", "shield", "holo"} <= game, game
    assert scene.describe()["scanning_drones"] >= 1

    scene.set_mode("study")
    study = set(scene.describe()["carrying"])
    assert {"wrench", "magnifier", "code", "doc"} <= study, study
    assert "target" not in study

    scene.set_mode("question")
    question = set(scene.describe()["carrying"])
    assert "bubble" in question and "chip" in question, question

    scene.set_mode("verifying")
    assert len(scene.collab) >= 4
    sides = {bot.side for bot in scene.collab}
    assert sides == {-1, 1}


def test_mode_aliases_follow_panel_and_stage_names() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.factory import normalize_mode, stage_mode

    assert normalize_mode("game") == "game"
    assert normalize_mode("study") == "study"
    assert normalize_mode("task") == "study"
    assert normalize_mode("free") == "question"
    assert normalize_mode(None) == "game"
    assert stage_mode("review") == "verifying"
    assert stage_mode("merge") == "verifying"
    assert stage_mode("self") == "verifying"
    assert stage_mode("analyze") is None
    assert stage_mode("done") is None


# --- 그리기 ------------------------------------------------------------------
def test_modes_render_different_factories() -> None:
    if not HAS_QT:
        return
    _app()
    hashes = {mode: _render(mode) for mode in ("game", "study", "question", "verifying")}
    assert len(set(hashes.values())) == len(hashes), hashes


def test_factory_animation_changes_frame_over_time() -> None:
    if not HAS_QT:
        return
    _app()
    first = _render("game", t=1.0)
    later = _render("game", t=3.5)
    assert first != later


def test_scene_advance_and_paint_small_sizes() -> None:
    if not HAS_QT:
        return
    _app()
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QPainter, QPixmap

    from sketchbook.ui.factory import FactoryScene

    scene = FactoryScene()
    for mode in ("game", "study", "question", "verifying"):
        scene.set_mode(mode)
        before = scene.t
        scene.advance(0.1)
        assert scene.t > before
        for w, h in ((200, 120), (420, 360), (640, 520)):
            pixmap = QPixmap(w, h)
            pixmap.fill()
            painter = QPainter(pixmap)
            scene.paint(painter, QRectF(0, 0, w, h))
            painter.end()
            assert not pixmap.isNull()


# --- 화면 연결 ----------------------------------------------------------------
def test_chat_switches_factory_mode_by_stage() -> None:
    if not HAS_QT:
        return
    _app()
    from sketchbook.ui.chat import ChatArea

    chat = ChatArea()
    chat.resize(420, 380)
    assert chat.set_factory_mode("study") == "study"
    assert chat.set_factory_stage("review") == "verifying"
    assert chat.set_factory_stage("merge") == "verifying"
    assert chat.set_factory_stage("done") == "study"  # 단계가 끝나면 패널 모드로 복귀
    assert chat.set_factory_mode("free") == "question"


def test_panel_mode_drives_factory() -> None:
    if not HAS_QT:
        return
    import tempfile
    from pathlib import Path

    _app()
    from sketchbook.config import Config
    from sketchbook.ui.panel import AnalysisPanel

    cfg = Config(base_dir=Path(tempfile.mkdtemp(prefix="sk-factory-")))
    cfg.prefs["opacity"] = 1.0
    panel = AnalysisPanel(cfg, [])
    assert panel.chat.factory_mode == "game"
    panel.set_mode("study")
    assert panel.chat.factory_mode == "study"
    panel.set_mode("free")
    assert panel.chat.factory_mode == "question"
    # 분석 단계 신호가 들어오면 검증(협업) 동작으로
    assert panel.set_factory_stage("review") == "verifying"
    assert panel.set_factory_stage("analyze") == "question"
