"""根据 mkdocs.yml 的 nav 配置在构建后生成 site/contents/nav_data.json。"""

import json
import logging
import posixpath
from pathlib import Path
from urllib.parse import quote


LOGGER = logging.getLogger("mkdocs.plugins.contents")


def _nav_url(target, use_directory_urls):
    raw = str(target or "").strip()
    if not raw:
        return ""
    if raw.startswith(("http://", "https://", "/")):
        return raw

    relative = Path(raw)
    if relative.suffix.lower() == ".md":
        relative = relative.with_suffix("")
        if relative.name.lower() == "index":
            relative = relative.parent
        route = relative.as_posix().strip("/")
        if use_directory_urls:
            route = (route + "/") if route else ""
        else:
            route = (route + ".html") if route else "index.html"
    else:
        route = relative.as_posix().strip("/")

    url = posixpath.relpath(route, start="contents")
    if use_directory_urls and relative.suffix == "" and not url.endswith("/"):
        url += "/"
    return quote(url, safe="/.:_-")


def _convert_items(entries, use_directory_urls):
    items = []
    count = 0
    for entry in entries or []:
        if isinstance(entry, str):
            items.append(
                {
                    "title": "方向首页",
                    "url": _nav_url(entry, use_directory_urls),
                    "home": True,
                }
            )
            count += 1
        elif isinstance(entry, dict):
            for title, value in entry.items():
                if isinstance(value, str):
                    items.append(
                        {
                            "title": str(title),
                            "url": _nav_url(value, use_directory_urls),
                        }
                    )
                    count += 1
                elif isinstance(value, list):
                    children, sub_count = _convert_items(value, use_directory_urls)
                    items.append({"title": str(title), "children": children})
                    count += sub_count
    return items, count


def _build_sections(nav_config, use_directory_urls):
    sections = []
    for entry in nav_config or []:
        if isinstance(entry, str):
            sections.append(
                {
                    "title": "方向首页",
                    "items": [
                        {
                            "title": "方向首页",
                            "url": _nav_url(entry, use_directory_urls),
                            "home": True,
                        }
                    ],
                    "count": 1,
                }
            )
        elif isinstance(entry, dict):
            for title, value in entry.items():
                if isinstance(value, str):
                    sections.append(
                        {
                            "title": str(title),
                            "items": [
                                {
                                    "title": str(title),
                                    "url": _nav_url(value, use_directory_urls),
                                    "home": True,
                                }
                            ],
                            "count": 1,
                        }
                    )
                elif isinstance(value, list):
                    items, count = _convert_items(value, use_directory_urls)
                    sections.append(
                        {
                            "title": str(title),
                            "items": items,
                            "count": count,
                        }
                    )
    return sections


def on_post_build(config):
    """在 MkDocs 复制完静态文件后输出 site/contents/nav_data.json。"""
    nav_config = config.get("nav")
    if not nav_config:
        LOGGER.warning("mkdocs.yml 未定义 nav，跳过生成 contents/nav_data.json")
        return

    sections = _build_sections(nav_config, config.get("use_directory_urls", True))
    output = Path(config["site_dir"]) / "contents" / "nav_data.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps({"sections": sections}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    LOGGER.info("Generated contents nav index: %s sections", len(sections))
