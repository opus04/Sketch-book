"""모델 답변을 Qt 말풍선용 HTML 로 바꾸는 아주 작은 마크다운 렌더러.

지원: **굵게**, *기울임*, `코드`, "- " 목록, "1." 목록, "#" 제목, [링크](url).
Qt 라벨이 허용하는 태그만 쓴다. 입력은 항상 이스케이프해 안전하게 만든다.
"""

from __future__ import annotations

import html
import re

_META_LINE = re.compile(r"^\s*(VERDICT|CONFIDENCE|NOTES?)\s*[:：]", re.IGNORECASE)

# 검푸른 테마: 코드 스팬·링크·목록 점 색
CODE_BG = "#1B2A4C"
CODE_INK = "#A9C6FF"
LINK_INK = "#8FB4FF"
BULLET_INK = "#6E8FCB"


def strip_meta(text: str) -> str:
    """검증 형식 꼬리표 줄을 표시용에서 걷어 낸다."""
    lines = [line for line in (text or "").splitlines() if not _META_LINE.match(line)]
    return "\n".join(lines).strip()


def _escape(text: str) -> str:
    return html.escape(text, quote=False)


def _inline(text: str) -> str:
    out = _escape(text)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"(?<![\*\w])\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", out)
    out = re.sub(
        r"`([^`\n]+)`",
        rf'<span style="background:{CODE_BG}; color:{CODE_INK};">&nbsp;\1&nbsp;</span>',
        out,
    )
    out = re.sub(
        r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)",
        lambda m: f'<a href="{html.escape(m.group(2), quote=True)}" style="color:#8A6E4B;">{m.group(1)}</a>',
        out,
    )
    return out


def to_html(text: str) -> str:
    """답변 텍스트 → QLabel rich text."""
    body = strip_meta((text or "").strip())
    if not body:
        return ""
    blocks: list[str] = []
    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            blocks.append("<div style='height:6px'></div>")
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if heading:
            blocks.append(
                f"<div style='margin-top:8px; margin-bottom:2px;'>"
                f"<span style='font-size:14px; font-weight:700;'>{_inline(heading.group(2))}</span></div>"
            )
            continue
        bullet = re.match(r"^[-*•]\s+(.*)$", stripped)
        if bullet:
            blocks.append(
                "<div style='margin-left:1px; margin-bottom:4px;'>"
                f"<span style='color:{BULLET_INK};'>•</span>&nbsp;" + _inline(bullet.group(1)) + "</div>"
            )
            continue
        numbered = re.match(r"^(\d+)[.)]\s+(.*)$", stripped)
        if numbered:
            blocks.append(
                f"<div style='margin-bottom:4px;'><span style='color:{BULLET_INK};'>{numbered.group(1)}.</span>&nbsp;"
                + _inline(numbered.group(2))
                + "</div>"
            )
            continue
        blocks.append(f"<div>{_inline(stripped)}</div>")
    return "".join(blocks)


def to_plain(text: str) -> str:
    """복사용: 마크다운 기호만 걷어 낸 평문."""
    body = strip_meta((text or "").strip())
    body = re.sub(r"[`*_]", "", body)
    body = re.sub(r"^\s*#{1,6}\s*", "", body, flags=re.MULTILINE)
    return body.strip()


def first_sentence(text: str, limit: int = 80) -> str:
    """첫 줄(요약)을 우선 쓰고, 없으면 첫 문장을 쓴다."""
    plain = to_plain(text)
    first_line = ""
    for line in plain.splitlines():
        cleaned = re.sub(r"^\s*[-*•\d.]+\s*", "", line).strip()
        if cleaned:
            first_line = cleaned
            break
    body = first_line or re.sub(r"\s+", " ", plain).strip()
    if len(body) <= limit:
        return body
    cut = re.split(r"(?<=[.!?。])\s", body)[0]
    if len(cut) <= limit:
        return cut
    return body[:limit].rstrip() + "…"
