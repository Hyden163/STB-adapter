"""提取分镜描述的默认保存位置。"""

from pathlib import Path

import ui_server


def test_description_saves_beside_keynote(tmp_path: Path):
    key = tmp_path / "分镜.key"
    key.write_bytes(b"not a real keynote")
    out = ui_server.description_output_path(str(key))
    assert out == key.resolve().parent / "提取分镜描述.rtf"
    assert out.parent == key.resolve().parent
