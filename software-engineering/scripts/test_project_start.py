"""验证只有构想、单独成稿和正式建库三种交付边界。"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import document_quality as quality

SKILL = Path(__file__).resolve().parents[1]
CHECK = SKILL / "scripts" / "check_templates.py"
INTRO = SKILL / "references" / "软件工程" / "文档" / "项目介绍"
A1 = """# 1 书架项目介绍

本项目处于构想阶段，以下为预期体验。

## 1.1 项目背景与目标

读者希望把已有书单带到新设备，省去逐条录入的工作。

## 1.2 使用场景

| 场景 | 用户操作 | 验证方法 |
| --- | --- | --- |
| 换设备 | 读入一份书单 | 核对同名书和排列顺序 |

### 1.2.1 拟验收场景

输入甲、乙、甲，预期三条书名原序出现。

## 1.3 优势与限制

拟一次读入整份清单。文件不完整时需保留原书架。

## 1.4 核心概念

| 概念 | 含义与区别 |
| --- | --- |
| 书单 | 带顺序的一组书名，可含重名 |
"""
A2 = """# 1 运行与部署

## 1.1 适用条件与影响

目前尚无可运行版本，以下是首版的验证安排。

## 1.2 执行前检查

- 准备一份 UTF-8 编码的三行书单。
- 留存一份不同的原始书架副本。

## 1.3 执行步骤

启动入口未确定，暂不提供命令。

## 1.4 结果验证

- 对照输入核验三行顺序。
- 读取中断后检查原内容仍可打开。

## 1.5 停止与回退

没有已部署实例。试用期间要能保留和恢复原书架。

## 1.6 证据与验证状态

已核对项目目录，当前只有立项材料。
"""
A3 = """# 1 产品路标

## 1.1 功能清单

| 功能 | 用户可见结果 | 当前状态 | 版本归属 | 依据与验收 |
| --- | --- | --- | --- | --- |
| 读入书单 | 同名书保留 | 候选 | 未排期 | [预期场景](A1-项目介绍.md) |

## 1.2 后续计划

先核对空文件是否应保留旧书架。
"""
A4 = """# 1 版本历史

## 1.1 当前基线

- 尚无开发版本号。
- 暂无可供试用的构建。

## 1.2 正式发布

尚无已发布版本。
"""
GLOSSARY = """# 1 术语表

对照书单与文件的编码要求，判断样本是否适用。

| 术语 | 口径 | 含义与适用边界 | 定义依据 | 设计中的用法 |
| --- | --- | --- | --- | --- |
| 书单 | 项目 | 按原序读取的书名 | [范围](A-立项/A1-项目介绍.md) | [重名](A-立项/A3-产品路标.md) |
| UTF-8 | 行业 | 书单使用的字符编码 | [RFC 3629](https://www.rfc-editor.org/rfc/rfc3629) | [样本](A-立项/A2-运行与部署.md) |
"""


class StartTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_check(self, *args, body=None, error=None):
        result = subprocess.run([sys.executable, "-B", CHECK, *args], cwd=self.root,
                                text=True, capture_output=True, input=body)
        self.assertEqual(1 if error else 0, result.returncode, result.stdout + result.stderr)
        if error:
            self.assertIn(error, result.stderr)

    def test_meeting_draft_does_not_initialize_project(self):
        self.run_check("--document", "-", body="# 1 交接预览\n\n只核对未完事项。\n\n- 原始编号须保留。\n")
        self.assertEqual([], list(self.root.iterdir()))

    def test_single_page_is_not_a_complete_library(self):
        f = self.root / "项目介绍.md"
        f.write_text(A1, encoding="utf-8")
        args = ("--document", f, "--template", INTRO / "项目介绍模板.md")
        self.run_check(*args)
        self.run_check("--project-docs", self.root, error="缺少总索引")
        self.assertEqual([f], list(self.root.iterdir()))
        f.write_text(A1.replace("验证方法", "实现方式"), encoding="utf-8")
        self.run_check(*args, error="验证方法")

    def test_introduction_uses_topic_headings_and_allows_questions_in_prose(self):
        args = ("--document", "-", "--template", INTRO / "项目介绍模板.md")
        page = A1.replace("读者希望", "怎样避免漏掉同名书？读者希望")
        self.run_check(*args, body=page)
        for heading, question in (("项目背景与目标", "为什么做这个项目"),
                                  ("使用场景", "可以做什么"),
                                  ("核心概念", "需要理解的概念")):
            with self.subTest(heading=heading):
                self.run_check(*args, body=page.replace(heading, question), error=heading)

    def test_release_status_needs_no_inspection_log(self):
        args = ("--document", "-", "--template", INTRO / "版本历史模板.md")
        self.run_check(*args, body=A4)
        unknown = A4.replace("尚无已发布版本。", "发布状态待核实，缺少发行渠道的发布记录。")
        self.run_check(*args, body=unknown)
        table = "| 版本 | 发布日期 | 主要变化 | 发布说明 |\n| --- | --- | --- | --- |"
        self.run_check(*args, body=A4.replace("尚无已发布版本。", table), error="删除空表")

    def write_library(self):
        project = self.root / "A-立项"
        (project / "release").mkdir(parents=True)
        pages = {"A1-项目介绍": A1, "A2-运行与部署": A2, "A3-产品路标": A3, "A4-版本历史": A4}
        index = "# 1 书架立项\n\n从[术语表](0-术语表.md)或[地图](文档地图.canvas)了解本次规划。\n\n"
        labels = ("判断书单是否适用", "准备首版验证样本", "查看候选范围", "确认是否已经发布")
        cards = []
        for i, (name, content) in enumerate(pages.items()):
            target = f"A-立项/{name}.md"
            (self.root / target).write_text(content, encoding="utf-8")
            index += f"- [{name}]({target})　{labels[i]}\n"
            cards.append(dict(id=str(i), type="file", file=target, x=0, y=i*240, height=200, width=380))
        (self.root / "0-索引.md").write_text(index + "\n尚无开发记录，暂未排期。\n", encoding="utf-8")
        (self.root / "0-术语表.md").write_text(GLOSSARY, encoding="utf-8")
        (self.root / "文档地图.canvas").write_text(json.dumps({"nodes": cards, "edges": []}), encoding="utf-8")
        return project

    def test_planning_without_a_build_or_release(self):
        project = self.write_library()
        args = ("--project-docs", self.root)
        self.run_check(*args)
        self.assertFalse(list((project / "release").iterdir()))
        (project / "A3-产品路标.md").write_text(A3.replace("候选", "已发布"), encoding="utf-8")
        self.run_check(*args, error="单版说明")
        (project / "A3-产品路标.md").write_text(A3, encoding="utf-8")
        (project / "A2-运行与部署.md").unlink()
        self.run_check(*args, error="缺少立项文档")

    def test_vault_requires_both_the_root_map_and_its_index_entry(self):
        self.write_library()
        index = self.root / "0-索引.md"
        board = self.root / "文档地图.canvas"
        original = index.read_text(encoding="utf-8")
        index.write_text(original.replace("或[地图](文档地图.canvas)", ""), encoding="utf-8")
        self.run_check("--project-docs", self.root, error="总索引须链接 文档地图.canvas")
        board.rename(self.root / "备选.canvas")
        self.run_check("--project-docs", self.root, error="缺少文档地图 文档地图.canvas")
        index.write_text(original, encoding="utf-8")
        issues = [issue for issue in quality.vault(self.root) if board.name in issue]
        self.assertEqual(len(issues), 1, issues)

    def test_index_requires_a_visible_link_to_the_map(self):
        self.write_library()
        index = self.root / "0-索引.md"
        original = index.read_text(encoding="utf-8")
        link = "[地图](文档地图.canvas)"
        for entry in ("[地图](./文档地图.canvas)", "[地图](%E6%96%87档地图.canvas)", "[地图](<文档地图.canvas>)",
                      '[地图](文档地图.canvas "查看路线")', "[[文档地图.canvas]]",
                      "[[文档地图.canvas|阅读地图]]", r"[[文档地图.canvas\|地图]]"):
            with self.subTest(entry=entry):
                index.write_text(original.replace(link, entry), encoding="utf-8")
                self.assertEqual([], quality.vault(self.root))
        for entry in ("文档地图.canvas", "!" + link, "\\" + link, f"`{link}`", "<!-- [[文档地图.canvas]] -->",
                      "%%" + link + "%%", "[地图](https://example.org/文档地图.canvas)", "[ ](文档地图.canvas)",
                      "![[文档地图.canvas]]", "[[文档地图.canvas| ]]",
                      "[地图](文档地图.canvas#过时)", "[[另一张图.canvas|文档地图.canvas]]",
                      "\n\n```md\n" + link + "\n```\n\n"):
            with self.subTest(entry=entry):
                index.write_text(original.replace(link, entry), encoding="utf-8")
                self.assertIn("总索引须链接 文档地图.canvas", quality.vault(self.root))

    def test_project_index_uses_the_same_visible_links_for_chapters(self):
        self.write_library()
        index = self.root / "0-索引.md"
        original = index.read_text(encoding="utf-8")
        link = "[A1-项目介绍](A-立项/A1-项目介绍.md)"
        for hidden in ("<!-- " + link + " -->", "%%" + link + "%%", "\\" + link):
            with self.subTest(hidden=hidden):
                index.write_text(original.replace(link, hidden), encoding="utf-8")
                self.run_check("--project-docs", self.root, error="未链接 A1-项目介绍.md")

    def test_project_docs_checks_the_map_after_a_heading_rename(self):
        self.write_library()
        board = self.root / "文档地图.canvas"
        data = json.loads(board.read_text(encoding="utf-8"))
        data["nodes"][0]["subpath"] = "#1.2%20使用场景"
        board.write_text(json.dumps(data), encoding="utf-8")
        self.run_check("--project-docs", self.root)
        data["nodes"][0]["subpath"] = "#1.2%20过时标题"
        board.write_text(json.dumps(data), encoding="utf-8")
        self.run_check("--project-docs", self.root, error="卡片中的标题不存在 1.2 过时标题")

    def test_title_change_is_checked_in_single_page_library_and_outline(self):
        project = self.write_library()
        page = project / "A1-项目介绍.md"
        args = ("--document", "-", "--template", INTRO / "项目介绍模板.md")
        body = '---\n# 备注\nother:\n  title: 关联资料\ntitle: "1 书架项目介绍"\n---\n' + A1
        for old in (False, True):
            with self.subTest(old=old):
                content = body.replace("书架项目介绍", "旧标题", 1) if old else body
                page.write_text(content, encoding="utf-8")
                error = "YAML title" if old else None
                self.run_check(*args, body=content, error=error)
                self.run_check("--project-docs", self.root, error=error)
                result = subprocess.run([sys.executable, "-B", SKILL / "scripts/document_quality.py",
                                         self.root, "--outline"], text=True, capture_output=True)
                self.assertEqual(int(old), result.returncode, result.stderr)
                self.assertIn("1 书架项目介绍", result.stdout)
                self.assertNotIn("关联资料", result.stdout)
                if old:
                    self.assertRegex(result.stderr, r"A1-项目介绍\.md:5: .*1 旧标题.*1 书架项目介绍")

    def test_templates_are_independent_of_stack_guides(self):
        """新项目尚未选栈时，通用模板应能独立检查。"""
        with TemporaryDirectory() as work:
            root = Path(work) / "skill"
            shutil.copytree(SKILL, root, ignore=shutil.ignore_patterns(
                "技术栈", "node_modules", "__pycache__", ".git"))
            result = subprocess.run(
                [sys.executable, "-B", str(root / "scripts" / CHECK.name)],
                cwd=work, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_published_start_guides(self):
        guides = SKILL / "references" / "项目启动与演进"
        for name in ("从想法到首版", "项目文档编写顺序", "首版交付与长期维护", "方法来源与验证"):
            path = guides / f"{name}.md"
            with self.subTest(path=path):
                self.assertEqual([], quality.metrics(path.read_text(encoding="utf-8"), path.name)[2])
