# HBEU-OSC 网络安全学习仓库

本仓库用于整理和维护网络安全方向的学习资料与实践内容，面向湖北工程学院开放原子社团（HBEU-OSC）的成员及其他网络安全学习者。内容以 CTF 入门和常见安全技术为主，帮助读者循序了解安全方向、搭建练习环境并通过动手实践巩固知识。

HBEU-OSC 是湖北工程学院的校园开源社团，倡导开放、协作、共享与贡献，致力于推广开源文化、开展技术交流并参与开源项目。社团介绍见 [HBEU-OSC GitHub 组织主页](https://github.com/HBEU-OSC/)。

## 仓库内容

- `docs/`：CTF 与网络安全学习文档，涵盖 MISC、Web、Crypto、Reverse、Pwn、AWD、AI 和区块链安全等方向，并包含环境配置、练习指引及工具导航。
- `docs/hc-writeup/`：比赛 WP 与投稿规范（见下方「比赛 WP 投稿」），含投稿模板与自动索引。
- `hooks/`：MkDocs 构建钩子，负责自动生成比赛 WP 索引（`writeups.json`）以及 Hello CTF 技能树路由索引（`hc-skill/skill_router.json` 与分片正文包）。
- `scripts/check_repo.py`：提交前与 CI 自检脚本，校验 `mkdocs.yml` 导航路径、WP 元数据与命名规范及敏感信息粗筛。
- `overrides/`：MkDocs Material 主题模板和站点页面覆写。
- `admin/`：用于编辑首页内容、文档和工具列表的本地管理面板。
- `mkdocs.yml`：站点构建与导航唯一配置源。

## 与 Hello-CTF 的关系

本仓库是在 [ProbiusOfficial/Hello-CTF](https://github.com/ProbiusOfficial/Hello-CTF) 基础上进行的二次创作。当前仓库保留并整理了上游项目中的部分 CTF 教程、站点样式和管理工具，后续将按 HBEU-OSC 网安方向的需要继续维护和扩展。

本项目与 Hello-CTF 上游分别维护；本地 Git 仓库已移除指向上游的远程地址，不会自动同步上游。二次创作过程中保留原项目的许可证与来源信息，使用或分发相关内容时请同时遵守仓库内许可证及内容自身的授权说明。HBEU-OSC 与 Hello-CTF 上游项目之间的关系以各自公开信息为准。

## 本地预览

需要 Python 环境。安装依赖后启动 MkDocs：

```bash
python -m pip install -r requirements.txt
python -m mkdocs serve
```

本地预览和静态构建都通过 Python 运行 MkDocs：

```bash
# 启动本地预览
python -m mkdocs serve

# 构建静态站点到 site/ 目录
python -m mkdocs build
```

浏览器访问 [http://127.0.0.1:8000](http://127.0.0.1:8000) 查看预览。

### 提交前自检

发起 PR 或推送到 `main` 前，建议本地运行一次自检与构建验证（GitHub Actions 也会自动执行同样检查）：

```bash
python scripts/check_repo.py
python -m mkdocs build
```

### 评论系统（Giscus）启用

站点已将评论系统抽离到 `mkdocs.yml` 的 `extra.giscus` 配置块中，默认关闭（`enabled: false`）。如需启用：

1. 在仓库设置中开启 **GitHub Discussions**，并前往 [giscus.app](https://giscus.app/zh-CN) 获取对应仓库的 `repo_id` 与 `category_id`；
2. 将两项 ID 填入 `mkdocs.yml` 的 `extra.giscus`，并将 `enabled` 改为 `true` 即可生效。

### 悬浮窗 AI 助手（BYOK）

站点通过 `docs/shell/ai-widget.js` 在全站右下角挂载了纯前端 AI 助教（零后端依赖）：

- **按需懒加载与安全防护（BYOK）**：平时仅挂载轻量悬浮入口，点击或按下 `Ctrl+/` 时才异步加载 `ai-widget.js`（异常不阻塞原站 JS）；支持 DeepSeek、硅基流动、智谱 GLM、OpenAI 与本机 Ollama 等**官方白名单接口**（禁止任意第三方自定义 URL），密钥默认**仅存内存**（可选仅当前标签页 `sessionStorage`，绝不写入 `localStorage`），支持一键清除密钥与全部对话；发送前在输入框上方实时展示上传内容范围，且「携带当前页」「站内检索」默认关闭。
- **智能省 Token 策略**：设置页支持「自动（默认，按提问复杂度、划词长度与对话深度实时伸缩）/ 省流 / 均衡 / 完整」四档切换；底层通过固定 System 前缀命中大模型官方 Prompt Cache 折扣、划词与短追问按需裁剪上下文、较早历史长代码块自动摘要以及相同快捷提问/划词解释的本页 0 Token 会话缓存复用，显著降低多轮对话开销。
- **站内知识感知与 Hello CTF 技能树**：已安装 `helloctf-skill`（13 个攻防方向、140+ 知识域），采用“先路由、再按需加载”机制自动匹配考点注入上下文；支持按需开启捕获划词所在章节与前后文语境、当前视口阅读段落及提问关键词上下文窗口，并结合 `search/search_index.json` 全站检索。
- **双模式独立窗口与快捷交互**：顶部「直答 / 互动教学（融入 GitHub `teach` skill 教学法：最近发展区校准、最小知识节拍、微靶出题与 Payload 反馈闭环）」为两个独立会话窗口，各自拥有独立的对话历史、多会话管理（支持新建会话自动保存旧会话，每模式最多保留 8 条于 `sessionStorage`、关页销毁，支持随时切换/行内重命名/删除）、欢迎卡片、输入草稿与引用条，切换互不串线；互动教学窗口支持一键融合全部互动对话、当前页教程大纲与直答窗口补充问答，由 AI 自适应提炼高密度学习笔记（含错题与避坑复盘、实战速查表、ASCII 攻击链流程图、自查清单）并导出 A4 矢量 PDF，也支持将不懂的内容划词或一键「转直答」送至直答窗口详解；支持完整 GFM Markdown 与 KaTeX 数学公式渲染、长代码块折叠、DeepSeek-R1 等思考模型折叠推理过程与流式智能吸底、悬浮窗四边自由缩放与右侧贴边分屏、`Ctrl+/` 快捷唤起、悬停重新生成/一键重试、正文划词工具条（「解释 / 出题 / 引用提问」、兼容触屏选词与 `Alt+A` 快捷键）、AI 回复内直接生成站内知识点快速跳转超链接，以及跨页保留对话历史。

## 比赛 WP 投稿

比赛结束后，欢迎把解题过程整理成 WP 投到站点「比赛 WP」栏目。要求如下。

**目录与命名**：`docs/hc-writeup/<年份>/<比赛名>/<题目>.md`，图片和附件放同级 `assets/`，文件名用英文小写加连字符（如 `ez-sql.md`）。

**Front matter**（列表页靠它收录）：

```yaml
---
title: "比赛名称 - 方向 - 题目名称"
type: writeup
date: 2026-01-01
authors: ["作者名"]
competition: "比赛名称"
category: "Web"
description: "一句话概括考点和思路"
comments: true
---
```

`type: writeup` 是收录开关，漏了不会出现在列表页；`date` 决定排序。

**正文结构**：题目信息 → 解题思路 → 分析与复现（命令和输出）→ 核心代码 → 结果验证 → 复盘与经验 → 参考资料。

**发布要求**：

- 以「别人能复现」为标准，环境、命令、脚本、结果写全；
- 删除真实 Flag、token、账号、公网地址等敏感信息；
- 遵守比赛公开规则，只对授权环境复现；
- 引用他人思路注明来源；代码 GPLv3、文档 CC BY-SA 4.0。

**投稿流程**：fork 仓库 → 新建分支 → 按规范添加文件 → 本地运行 `python scripts/check_repo.py` 与 `python -m mkdocs build` 自检 → 发起 Pull Request，审核合并后自动部署。模板见 [WP 投稿模板](docs/hc-writeup/template.md.txt)。

## 参与维护

欢迎 HBEU-OSC 社团成员和网络安全学习者补充资料、修正文档或改进工具。新增或改写内容时，请标明必要来源，并检查相关许可证与授权要求。
