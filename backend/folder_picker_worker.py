"""独立子进程入口：弹出 macOS 文件夹对话框（由 folder_picker 调用）。"""
from __future__ import annotations

import sys


def main() -> int:
    prompt = sys.argv[1] if len(sys.argv) > 1 else "请选择文件夹"
    default = sys.argv[2] if len(sys.argv) > 2 else ""
    try:
        from backend.folder_picker import pick_folder_mac_in_process

        path, cancelled, warnings = pick_folder_mac_in_process(
            prompt=prompt,
            default_path=default or None,
        )
    except Exception as exc:
        print(f"__ERROR__:{exc}", flush=True)
        return 1

    if cancelled:
        print("__CANCELLED__", flush=True)
        return 0
    if path:
        print(path, flush=True)
        return 0
    msg = warnings[0] if warnings else "未选择文件夹"
    print(f"__ERROR__:{msg}", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
