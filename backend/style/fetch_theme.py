from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

from backend.style.cinema_theme import CINEMA_THEME_CSS

DEFAULT_THEME = CINEMA_THEME_CSS


def _theme_with_accent(primary: str) -> str:
    """在影院暗色基底上叠加用户站点主题色（仅 primary / cta）。"""
    safe = primary.strip()
    if not re.match(r"^#[0-9A-Fa-f]{3,8}$", safe):
        safe = "#d4a574"
    return (
        CINEMA_THEME_CSS
        + f"\n:root {{ --primary: {safe}; --primary-hover: {safe}; --cta: {safe}; }}\n"
    )


def _is_safe_url(url: str) -> tuple[bool, str]:
    try:
        parsed = urlparse(url)
    except Exception:
        return False, "无效的 URL"
    if parsed.scheme not in ("http", "https"):
        return False, "仅支持 http/https"
    host = parsed.hostname
    if not host:
        return False, "缺少主机名"
    if host in ("localhost", "127.0.0.1", "::1"):
        return False, "不允许访问本机地址"
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                return False, "不允许访问内网地址"
    except socket.gaierror:
        return False, "无法解析域名"
    return True, ""


def _extract_color_from_meta(soup: BeautifulSoup) -> str | None:
    meta = soup.find("meta", attrs={"name": "theme-color"})
    if meta and meta.get("content"):
        return meta["content"].strip()
    return None


def fetch_theme_css(url: str | None, timeout: float = 10.0) -> tuple[str, list[str]]:
    warnings: list[str] = []
    if not url or not url.strip():
        return DEFAULT_THEME, warnings

    url = url.strip()
    ok, reason = _is_safe_url(url)
    if not ok:
        warnings.append(f"风格网址不可用: {reason}，已使用默认影院主题")
        return DEFAULT_THEME, warnings

    try:
        with httpx.Client(follow_redirects=True, timeout=timeout) as client:
            resp = client.get(
                url,
                headers={"User-Agent": "STB-Adapter/1.0 (local theme fetch)"},
            )
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
    except Exception as e:
        warnings.append(f"无法抓取风格网址: {e}，已使用默认影院主题")
        return DEFAULT_THEME, warnings

    primary = _extract_color_from_meta(soup) or "#d4a574"
    warnings.append("已应用影院暗色主题，并从风格网址提取强调色")
    return _theme_with_accent(primary), warnings
