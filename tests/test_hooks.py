from collections import UserDict
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "hooks"))

import generate_skill_index


class HookResilienceTests(unittest.TestCase):
    def test_generate_skill_index_normal_and_corrupt_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            docs_dir = root / "docs"
            site_dir = root / "site"
            web_dir = docs_dir / "hc-skill" / "web"
            web_dir.mkdir(parents=True)

            (root / "SKILL.md").write_text(
                "| 方向 | 入口 | 触发 |\n| --- | --- | --- |\n| Web | [Web](docs/hc-skill/web/index.md) | sql, xss |\n",
                encoding="utf-8",
            )
            (web_dir / "index.md").write_text(
                "# Web\n\n## 起手流程\n先看请求。\n\n| 知识域 | 文档 | 触发 |\n| --- | --- | --- |\n| SQL 注入 | [sql](sql.md) | union |\n",
                encoding="utf-8",
            )
            (web_dir / "sql.md").write_text(
                "---\ntitle: SQL 注入\n---\n# SQL 注入\n> 标签: sql\n\n核心内容。\n",
                encoding="utf-8",
            )
            # 写入一个非法 UTF-8 字节的损坏文件，验证钩子容错跳过
            (web_dir / "broken.md").write_bytes(b"\xff\xfe\xfd")

            generate_skill_index.on_post_build(
                UserDict({"docs_dir": str(docs_dir), "site_dir": str(site_dir), "use_directory_urls": True})
            )
            router = site_dir / "hc-skill" / "skill_router.json"
            bundle = site_dir / "hc-skill" / "bundles" / "web.json"
            self.assertTrue(router.is_file())
            self.assertTrue(bundle.is_file())
            bundle_data = json.loads(bundle.read_text(encoding="utf-8"))
            self.assertIn("sql", bundle_data)
            self.assertNotIn("broken", bundle_data)

            # 容错：缺失目录或空 config 不崩溃
            generate_skill_index.on_post_build({"docs_dir": str(root / "missing"), "site_dir": str(site_dir)})
            generate_skill_index.on_post_build({})


if __name__ == "__main__":
    unittest.main()
