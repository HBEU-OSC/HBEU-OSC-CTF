"""构建时解析 SKILL.md 与 docs/hc-skill/ 生成前端 AI 技能树路由表与分片正文包。"""

from collections.abc import Mapping
import json
import logging
import re
from pathlib import Path


LOGGER = logging.getLogger("mkdocs.plugins.skill_index")
FRONT_MATTER_RE = re.compile(r"\A\ufeff?---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)
DIR_ROW_RE = re.compile(
    r"^\|\s*([^|]+?)\s*\|\s*\[[^\]]+\]\(docs/hc-skill/([^/]+)/index\.md\)\s*\|\s*([^|]+?)\s*\|"
)
DOMAIN_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+\.md)\)")

MAX_GUIDE_CHARS = 600
MAX_CONTENT_CHARS = 3500


def _strip_front_matter(text):
    match = FRONT_MATTER_RE.match(text)
    return text[match.end():].lstrip() if match else text


def _extract_heading_and_summary(body):
    title = ""
    summary = ""
    tags = ""
    for line in body.splitlines():
        s = line.strip()
        if not s:
            continue
        if not title and s.startswith("# "):
            title = s[2:].strip()
            continue
        if s.startswith(">"):
            quote = s.lstrip(">").strip()
            if not summary:
                summary = quote
            tag_match = re.search(r"标签[:：]\s*(.+)", quote)
            if tag_match:
                tags = re.sub(r"[*_`]", "", tag_match.group(1)).strip()
            continue
        if title and not summary and not s.startswith(("#", "|", "```", "---")):
            summary = s
            break
    return title, summary, tags


def _extract_guide(index_body):
    """提取方向首页中的通用起手流程/常见利用链作为方向级引导摘要。"""
    chunks = []
    capture = False
    for line in index_body.splitlines():
        s = line.strip()
        if s.startswith("## "):
            heading = s[3:].strip()
            capture = any(k in heading for k in ("起手", "流程", "利用链", "思路", "方法", "原则", "总览"))
            if capture:
                chunks.append(s)
            continue
        if capture:
            chunks.append(line.rstrip())
    text = "\n".join(chunks).strip()
    if len(text) > MAX_GUIDE_CHARS:
        text = text[:MAX_GUIDE_CHARS].rstrip() + "\n…"
    return text


def _page_url(rel_posix, use_directory_urls):
    route = rel_posix.removesuffix(".md")
    if route.endswith("/index"):
        route = route[: -len("/index")]
    if use_directory_urls:
        return route.strip("/") + "/"
    return route.strip("/") + ".html"


def _parse_directions(skill_md_path):
    directions = []
    if not skill_md_path.is_file():
        return directions
    try:
        content = skill_md_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        LOGGER.warning("读取 %s 失败，跳过方向解析：%s", skill_md_path, exc)
        return directions
    for line in content.splitlines():
        match = DIR_ROW_RE.match(line.strip())
        if not match:
            continue
        label = match.group(1).strip()
        dir_id = match.group(2).strip()
        triggers = match.group(3).strip()
        if not dir_id or ".." in dir_id:
            continue
        directions.append(
            {
                "id": dir_id,
                "label": label,
                "triggers": triggers,
            }
        )
    return directions


def on_post_build(config):
    """生成 site/hc-skill/skill_router.json 与 site/hc-skill/bundles/<dir>.json。"""
    try:
        if not isinstance(config, Mapping) or not config.get("docs_dir") or not config.get("site_dir"):
            LOGGER.warning("缺少有效 docs_dir 或 site_dir，跳过生成技能树索引")
            return
        docs_dir = Path(config["docs_dir"])
        site_dir = Path(config["site_dir"])
        root_dir = docs_dir.parent
        skill_root = docs_dir / "hc-skill"
        if not skill_root.is_dir():
            return

        use_dir_urls = config.get("use_directory_urls", True)
        directions = _parse_directions(root_dir / "SKILL.md")
        if not directions:
            for sub in sorted(skill_root.iterdir()):
                if sub.is_dir() and (sub / "index.md").is_file():
                    directions.append({"id": sub.name, "label": sub.name.upper(), "triggers": ""})

        domains = []
        out_skill_dir = site_dir / "hc-skill"
        bundles_dir = out_skill_dir / "bundles"
        bundles_dir.mkdir(parents=True, exist_ok=True)

        for d in directions:
            dir_id = d["id"]
            if not dir_id or ".." in dir_id:
                continue
            dir_path = skill_root / dir_id
            index_md = dir_path / "index.md"
            if not index_md.is_file():
                continue

            try:
                index_raw = index_md.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as exc:
                LOGGER.warning("读取 %s 失败，已跳过：%s", index_md, exc)
                continue
            index_body = _strip_front_matter(index_raw)
            d["url"] = _page_url(f"hc-skill/{dir_id}/index.md", use_dir_urls)
            d["guide"] = _extract_guide(index_body)

            table_meta = {}
            for line in index_body.splitlines():
                row_m = DOMAIN_ROW_RE.match(line.strip())
                if not row_m:
                    continue
                row_name = row_m.group(1).strip()
                cell_links = row_m.group(2).strip()
                row_triggers = row_m.group(3).strip()
                if row_name in ("知识域", "---") or set(row_name) <= {"-", ":"}:
                    continue
                links = MD_LINK_RE.findall(cell_links)
                for link_text, href in links:
                    slug = Path(href).stem
                    if slug == "index" or "/" in href:
                        continue
                    display_title = row_name if len(links) == 1 else f"{row_name}({link_text})"
                    table_meta[slug] = {
                        "title": display_title,
                        "triggers": row_triggers,
                    }

            bundle = {}
            for md_file in sorted(dir_path.glob("*.md")):
                if md_file.name.lower() == "index.md":
                    continue
                slug = md_file.stem
                try:
                    raw_md = md_file.read_text(encoding="utf-8-sig")
                except (OSError, UnicodeDecodeError) as exc:
                    LOGGER.warning("读取 %s 失败，已跳过：%s", md_file, exc)
                    continue
                body = _strip_front_matter(raw_md).strip()
                heading, summary, tags = _extract_heading_and_summary(body)
                meta = table_meta.get(slug, {})
                title = meta.get("title") or heading or slug
                triggers = meta.get("triggers") or summary
                url = _page_url(f"hc-skill/{dir_id}/{md_file.name}", use_dir_urls)

                domains.append(
                    {
                        "id": f"{dir_id}/{slug}",
                        "dir": dir_id,
                        "slug": slug,
                        "title": title,
                        "triggers": triggers,
                        "tags": tags,
                        "url": url,
                    }
                )

                clipped = body if len(body) <= MAX_CONTENT_CHARS else body[:MAX_CONTENT_CHARS].rstrip() + "\n…"
                bundle[slug] = {
                    "title": title,
                    "url": url,
                    "content": clipped,
                }

            (bundles_dir / f"{dir_id}.json").write_text(
                json.dumps(bundle, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8",
            )

        router_payload = {
            "name": "helloctf-skill",
            "directions": directions,
            "domains": domains,
        }
        (out_skill_dir / "skill_router.json").write_text(
            json.dumps(router_payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        LOGGER.info(
            "Generated helloctf-skill index: %s directions, %s domains",
            len(directions),
            len(domains),
        )
    except Exception as exc:
        LOGGER.warning("生成技能树索引时出现异常，已跳过：%s", exc)
