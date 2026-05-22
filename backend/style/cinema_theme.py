"""STB Adapter / 分镜脚本 — 共享影院暗色主题 CSS 变量（与 frontend/styles.css 一致）。"""

CINEMA_THEME_CSS = """
:root {
  --bg-deep: #050506;
  --bg: #0a0a0c;
  --bg-elevated: #141418;
  --bg-card: #1a1a1f;
  --bg-input: #0f0f12;
  --primary: #d4a574;
  --primary-hover: #e8c9a0;
  --primary-dim: rgba(212, 165, 116, 0.15);
  --accent: #ca8a04;
  --cta: #e8b84a;
  --cta-hover: #f5d06a;
  --text: #f4f4f5;
  --text-muted: #a1a1aa;
  --text-dim: #71717a;
  --border: rgba(212, 165, 116, 0.22);
  --border-input: rgba(255, 255, 255, 0.12);
  --letterbox: #000000;
  --shadow-sm: 0 2px 8px rgba(0, 0, 0, 0.45);
  --shadow-md: 0 12px 40px rgba(0, 0, 0, 0.55);
  --radius: 4px;
  --radius-lg: 6px;
  --font-display: "Cinzel", "Noto Sans SC", serif;
  --font-body: "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
  --font-mono: "IBM Plex Mono", ui-monospace, monospace;
  color-scheme: dark;
}
"""
