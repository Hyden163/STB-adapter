import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.export.html_export import export_storyboard_html
from backend.models import Shot, StoryboardHeader
from backend.style.cinema_theme import CINEMA_THEME_CSS
from backend.style.fetch_theme import DEFAULT_THEME, fetch_theme_css


def test_default_theme_is_cinema_dark():
    assert "--bg-deep" in DEFAULT_THEME
    assert CINEMA_THEME_CSS in DEFAULT_THEME


def test_fetch_theme_empty_uses_cinema():
    css, warnings = fetch_theme_css(None)
    assert "--primary: #d4a574" in css
    assert not warnings


def test_export_storyboard_html_cinema_markup(tmp_path):
    art = tmp_path / "01.png"
    art.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
        b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x01\x01\x01\x00\x18\xdd\x8d\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    shots = [Shot(shot_number=1, text="测试镜头描述")]
    index = {1: art}
    theme, _ = fetch_theme_css(None)
    out = export_storyboard_html(
        tmp_path / "job",
        shots,
        index,
        theme_css=theme,
        job_id="test01",
        header=StoryboardHeader(title="测试片", client="客户甲"),
    )
    html = out.read_text(encoding="utf-8")
    assert "/styles.css" in html
    assert "preview-grid" in html
    assert "preview-card film-frame" in html
    assert "分镜单 · 模版预览" in html
    assert "客户甲" in html
    assert "SHOT01" in html or "preview-label-shots" in html
