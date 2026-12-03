"""HBEU-OSC-CTF 仓库自检脚本：校验 nav 路径、WP 元数据与命名、敏感信息粗筛。"""

import re
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
MKDOCS_YML = ROOT / "mkdocs.yml"
WRITEUP_DIR = DOCS_DIR / "hc-writeup"

FRONT_MATTER_RE = re.compile(r"\A\ufeff?---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.DOTALL)
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*\.md$")
REQUIRED_WP_FIELDS = ("title", "date", "authors", "competition", "category")
SECRET_PATTERNS = (
    ("私钥片段", re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----")),
    ("GitHub Token", re.compile(r"ghp_[A-Za-z0-9]{36}")),
    ("AWS Access Key", re.compile(r"AKIA[0-9A-Z]{16}")),
)


class MkDocsSafeLoader(yaml.SafeLoader):
    """兼容 mkdocs.yml 中 !!python/name: 标签的安全 YAML 加载器。"""


MkDocsSafeLoader.add_multi_constructor(
    "tag:yaml.org,2002:python/name:",
    lambda loader, suffix, node: f"python/name:{suffix}",
)


def _iter_nav_paths(nav_obj):
    if isinstance(nav_obj, str):
        yield nav_obj
    elif isinstance(nav_obj, list):
        for item in nav_obj:
            yield from _iter_nav_paths(item)
    elif isinstance(nav_obj, dict):
        for value in nav_obj.values():
            yield from _iter_nav_paths(value)


def check_nav(errors):
    config = yaml.load(MKDOCS_YML.read_text(encoding="utf-8"), Loader=MkDocsSafeLoader) or {}
    nav = config.get("nav") or []
    checked = 0
    for target in _iter_nav_paths(nav):
        if not isinstance(target, str) or not target.lower().endswith(".md"):
            continue
        checked += 1
        if not (DOCS_DIR / target).is_file():
            errors.append(f"[nav 缺失文件] mkdocs.yml 引用了不存在的文档: docs/{target}")
    return checked


def check_writeups(errors, warnings):
    checked = 0
    if not WRITEUP_DIR.is_dir():
        return checked
    for md_file in sorted(WRITEUP_DIR.rglob("*.md")):
        rel = md_file.relative_to(ROOT).as_posix()
        try:
            text = md_file.read_text(encoding="utf-8-sig")
        except OSError as exc:
            errors.append(f"[WP 读取失败] {rel}: {exc}")
            continue
        match = FRONT_MATTER_RE.match(text)
        if not match:
            continue
        try:
            meta = yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError as exc:
            errors.append(f"[WP 元数据解析失败] {rel}: {exc}")
            continue
        if not isinstance(meta, dict) or meta.get("type") != "writeup":
            continue

        checked += 1
        missing = []
        for field in REQUIRED_WP_FIELDS:
            val = meta.get(field)
            if field == "authors" and not val:
                val = meta.get("author")
            if not val:
                missing.append(field)
        if missing:
            errors.append(f"[WP 必填字段缺失] {rel}: 缺少 {', '.join(missing)}")

        if not SLUG_RE.match(md_file.name):
            warnings.append(f"[WP 命名建议] {rel}: 建议使用英文小写加连字符命名（如 ez-sql.md）")
    return checked


def check_secrets(warnings):
    scanned = 0
    for suffix in ("*.md", "*.txt", "*.py"):
        for path in sorted(DOCS_DIR.rglob(suffix)):
            scanned += 1
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            rel = path.relative_to(ROOT).as_posix()
            for label, pattern in SECRET_PATTERNS:
                if pattern.search(text):
                    warnings.append(f"[疑似敏感信息/{label}] {rel}")
    return scanned


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    errors = []
    warnings = []

    nav_count = check_nav(errors)
    wp_count = check_writeups(errors, warnings)
    secret_files = check_secrets(warnings)

    print(f"已检查 nav 文档路径: {nav_count} 项")
    print(f"已检查比赛 WP 文件: {wp_count} 篇")
    print(f"已扫描敏感信息文件: {secret_files} 个")

    if warnings:
        print(f"\n警告（{len(warnings)} 项，不阻断构建）：")
        for item in warnings:
            print(f"  - {item}")

    if errors:
        print(f"\n错误（{len(errors)} 项）：")
        for item in errors:
            print(f"  - {item}")
        sys.exit(1)

    print("\n仓库自检通过。")


if __name__ == "__main__":
    main()
