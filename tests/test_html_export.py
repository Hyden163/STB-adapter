from pathlib import Path

from backend.export.html_export import export_storyboard_html
from backend.models import Shot, StoryboardHeader
from backend.style.cinema_theme import CINEMA_THEME_CSS
from backend.style.fetch_theme import DEFAULT_THEME, fetch_theme_css


def test_default_theme_is_cinema_dark(tmp_path: Path):
    css, warnings = fetch_theme_css(None)
    assert warnings == []
    assert css == DEFAULT_THEME
    assert "--bg-deep: #050506" in css
    assert "--font-display" in css


def test_export_storyboard_html_cinema_markup(tmp_path: Path):
    art = tmp_path / "01.png"
    art.write_bytes(b"\x89PNG\r\n\x1a\n")
    shots = [Shot(shot_number=1, text="测试描述")]
    index = {1: art}
    out = export_storyboard_html(
        tmp_path / "job",
        shots,
        index,
        theme_css=CINEMA_THEME_CSS,
        job_id="test01",
        header=StoryboardHeader(client="客户A", title="测试片", spot='30"', date="2026-05-22"),
    )
    html = out.read_text(encoding="utf-8")
    assert "film-frame" in html
    assert "Cinzel" in html
    assert "客户A" in html
    assert "测试片" in html
    assert "测试描述" in html
    assert "assets/01.png" in html
    assert "SHOT 01" in html
