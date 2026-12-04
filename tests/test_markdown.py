"""마크다운 → 말풍선 HTML 변환 테스트 (이스케이프 포함)."""

from __future__ import annotations

from sketchbook.markdown_lite import first_sentence, strip_meta, to_html, to_plain


def test_bold_and_bullets() -> None:
    html = to_html("**요약**\n- 첫째\n- 둘째")
    assert "<b>요약</b>" in html
    assert html.count("•") == 2


def test_heading_and_numbered() -> None:
    html = to_html("## 제목\n1. 하나\n2. 둘")
    assert "제목" in html
    assert "font-weight:700" in html
    assert "1." in html and "2." in html


def test_code_span() -> None:
    html = to_html("오류는 `IndexError` 입니다")
    assert "IndexError" in html
    assert "background:#F1E8DA" in html


def test_html_is_escaped() -> None:
    html = to_html("<script>alert(1)</script> & <b>x</b>")
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&amp;" in html


def test_link_conversion() -> None:
    html = to_html("[문서](https://example.com/a?b=1)")
    assert 'href="https://example.com/a?b=1"' in html
    assert ">문서<" in html


def test_meta_lines_are_hidden() -> None:
    text = "VERDICT: AGREE\nCONFIDENCE: 90\n본문입니다."
    assert strip_meta(text) == "본문입니다."
    assert "VERDICT" not in to_html(text)


def test_to_plain_strips_markdown() -> None:
    assert to_plain("**굵게** 와 `코드`") == "굵게 와 코드"


def test_first_sentence_truncates() -> None:
    long = (
        "첫 문장입니다. 두 번째 문장은 여기 있고 조금 더 길게 이어집니다. "
        "세 번째 문장도 있고 네 번째 문장까지 있습니다."
    )
    assert first_sentence(long, limit=40) == "첫 문장입니다."
    assert first_sentence("가" * 200, limit=50).endswith("…")


def test_empty_input() -> None:
    assert to_html("") == ""
    assert to_plain("") == ""
