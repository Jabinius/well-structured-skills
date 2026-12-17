"""Regression cases for the project-wide publication rules."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import document_quality as qc
from check_templates import SKILL_ROOT, check_design_pages, check_document
from test_document_structures import MESSAGE


class QualityChecks(unittest.TestCase):
    def test_question_review_exposes_original_and_revised_prose(self):
        for text in ("如果两本书都叫《海风》，读者怎样借到想看的那一本？",
                     "读者怎样区分同名图书？\n举个例子，两位作者都写过名为《海风》的书。"):
            body = "# 1 调研\n导语\n## 1.1 调研问题\n" + text + "\n## 1.2 结论\n其他内容"
            self.assertEqual(["## 1.1 调研问题", *text.splitlines()],
                             list(qc.question_sections(body)))

    def test_question_review_includes_design_overview_for_manual_reading(self):
        for heading in ("# 概述", "# 1. 概述", "## 2.1 概述"):
            body = (heading + "\n读者可以预约已借出的书。\n\n预约后，系统会在图书归还时通知读者。"
                    "\n以预约《海风》为例。\n# 2 背景\n无关材料")
            self.assertEqual([heading, "读者可以预约已借出的书。", "预约后，系统会在图书归还时通知读者。",
                              "以预约《海风》为例。"], list(qc.question_sections(body)))

    def test_question_review_excludes_neighboring_titles_and_quoted_examples(self):
        body = "# 1 概述图\n无关\n~~~md\n# 2 概述\n示例\n~~~"
        self.assertEqual([], list(qc.question_sections(body)))

    def test_question_review_skips_code_and_preserves_subsections(self):
        body = ("~~~md\n## 1 调研问题\n~~~\n## 1.1 用户与问题\n### 1.1.1 场景\n需求"
                "\n## 1.2 目标\n无关\n## 1.3 研究问题与范围\n样本")
        self.assertEqual(["## 1.1 用户与问题", "### 1.1.1 场景", "需求",
                          "## 1.3 研究问题与范围", "样本"], list(qc.question_sections(body)))

    def test_opening_omits_external_context_and_preserves_visible_labels(self):
        md = ("---\ntitle: 路径提示\n---\n# 1 目录查找\n\n比较[逐条翻页](方法.md)和按名称查询。\n"
              "\n```txt\n# 示例\n```\n建议先试用名称查询。\n\n其他材料。\n## 1.1 附录")
        html = ('<main><h1>1 目录查找</h1><p>比较<a href="方法.md">逐条翻页</a>和按名称查询。</p>'
                '<p>建议先试用名称查询。</p><h2>1.1 附录</h2></main>')
        for body in (md, qc.html_body(html)[0]):
            self.assertEqual("1 目录查找\n比较逐条翻页和按名称查询。\n建议先试用名称查询。", qc.opening(body))

    def test_opening_accepts_direct_status_and_stops_before_next_section(self):
        body = "# 1 版本历史\n## 1.1 发布状态\n尚未发布。\n## 1.2 归档\n其他信息。"
        self.assertEqual("1 版本历史\n1.1 发布状态\n尚未发布。", qc.opening(body))

    def test_outline_keeps_visible_titles_in_order(self):
        md = "# 1 数据导出\n```sh\n# 示例注释\n```\n## 1.1 范围\n## 1.2 限制\n"
        html = "<main><h1>1 数据导出</h1><h2>1.1 范围</h2><h2>1.2 限制</h2></main>"
        for body in (md, qc.html_body(html)[0]):
            self.assertEqual(["1 数据导出", "  1.1 范围", "  1.2 限制"], qc.outline(body))

    def test_message_type_after_section_number(self):
        body = (MESSAGE.replace("# 目录消息协议", "# 1 目录消息协议")
                .replace("## 消息类型导图", "## 1.1 消息类型导图")
                .replace("## 目录服务", "## 1.2 目录服务")
                .replace("### 条目变更", "### 1.2.1 条目变更")
                .replace("#### entry.changed", "#### 1.2.1.1 entry.changed"))
        numeric = body.replace('"entry.changed"', '1001').replace("entry.changed", "1001")
        template = SKILL_ROOT / "references/软件工程/文档/消息协议/消息协议模板.md"
        command = [sys.executable, "-B", SKILL_ROOT / "scripts/check_templates.py",
                   "--document", "-", "--template", template]
        for text, error in (
            (body, None),
            (numeric, None),
            (numeric.replace("1.2.1.1 1001", "1.2.1.1 1.2.1.1 1001"), "唯一的 1.2.1.1"),
            (numeric.replace('"type": 1001', '"type": 1002'), "type 与正文 1001 不一致"),
        ):
            with self.subTest(error=error):
                result = subprocess.run(command, text=True, input=text, capture_output=True)
                self.assertEqual(result.returncode, int(bool(error)), result.stderr)
                if error:
                    self.assertIn(error, result.stderr)

        # The same numbering check runs in full libraries, without a template argument.
        self.assertEqual([], qc.metrics(numeric, "消息协议.md")[2])
        for broken in (numeric.replace("目录服务 → 调用方", "普通章节"),
                       numeric.replace("1001 — 条目已变更", "1001 条目已变更"),
                       numeric.replace("1001 — 条目已变更", "1001 —")):
            self.assertTrue(any("唯一的 1.2.1.1" in e for e in qc.metrics(broken, "说明.md")[2]))

    def test_title_numbering_includes_root_and_ignores_examples(self):
        body = """---
title: 1 交付
---
# 1 交付
## 1.1 处理
```sh
# comment
```
### 1.1.1 样本
- 对照
## 1.2 结论
下次使用原编号。
"""
        self.assertEqual((1, 3, []), qc.metrics(body, "notes"))
        for bad in ("# 交付", "# 1 1 交付", "# 2 交付", "### 1.1.1 处理", "## 1.3 结论"):
            before = "## 1.2 结论" if bad.endswith("结论") else "## 1.1 处理" if bad.endswith("处理") else "# 1 交付"
            self.assertTrue(qc.metrics(body.replace(before, bad), "notes")[2], bad)

    def test_frontmatter_title_uses_the_numbered_heading_and_ignores_examples(self):
        title = """1 读者的 "A#1" 与 B's"""
        text = "~~~md\n# 1 示例\n~~~\n# " + title + "\n\n正文。\n\n- 清单\n"
        for fields in (
            'title: ' + title + ' # 备注',
            """'title': '1 读者的 "A#1" 与 B''s' # 备注""",
            '"title": ' + json.dumps(title) + ' # 备注',
            'title: |- # 原文\n  ' + title + '\nstatus: 现行',
            'title: >-\n  ' + title.replace(" 与 ", "\n  与 "),
            'name: 自定义标题\nrelated:\n  title: 其他页面',
        ):
            with self.subTest(fields=fields):
                body = "---\n" + fields + "\n---\n" + text
                self.assertEqual((1, 3, []), qc.metrics(body, "说明.md"))
                self.assertEqual([title], qc.outline(body))
                self.assertEqual((1, 3, []), qc.metrics(body.replace("\n", "\r\n"), "说明.md"))

    def test_frontmatter_title_flags_empty_duplicate_and_mismatched_values(self):
        for fields in ("title:", "title: # 注释", 'title: ""', "title: 交付", "title: 1 旧名",
                       "title: 1 交付\ntitle: 1 交付", 'title: "1 交付', "  title: 1 旧标题",
                       "title: >-\n  1 旧标题", "title: |-\n  1\n  交付"):
            with self.subTest(fields=fields):
                body = f"---\n{fields}\n---\n# 1 交付\n\n正文。\n\n- 明细\n"
                visual, total, errors = qc.metrics(body, "交付.md")
                self.assertEqual((1, 2), (visual, total))
                self.assertEqual(1, len(errors), errors)
                self.assertRegex(errors[0], r"交付\.md:[23]: .*YAML title")
        body = "---\ntitle: 1 交付\n# 1 交付\n\n正文。\n\n- 明细\n"
        self.assertIn("结束标记", qc.metrics(body, "交付.md")[2][0])

    def test_visual_bounds_are_inclusive_without_rounding(self):
        for count, valid in [(0, False), (1, True), (4, True), (5, False)]:
            body = "# 1 流程\n" + "- 一项\n" * count + "\n事实。\n\n" * (5 - count)
            visual, total, errors = qc.metrics(body, "notes")
            self.assertEqual((count, 5, valid), (visual, total, not errors))
        self.assertTrue(qc.metrics("# 1 空页", "empty")[2])

    def test_tables_graphs_images_lists_and_navigation(self):
        body = """# 1 结果

一项观察分成
两行书写。

| 场景 | 影响 |
| --- | --- |
| 断网 | 查不到记录 |
| 超时 | 回查 |

1. 刷新页面

```mermaid
flowchart LR
A --> B
B --> C
```

![界面](sample.png)

重连后重新读取。

| 文档 | 解决的问题 |
| --- | --- |
| [报告](5-测试报告.html) | 哪里查结果？ |
"""
        self.assertEqual((6, 8, []), qc.metrics(body, "sample"))

    def glossary(self, verified, count=10):
        rows = ["| " + " | ".join(qc.HEADER) + " |", "| --- | --- | --- | --- | --- |"]
        for i in range(count):
            kind, origin = ("行业", "https://example.org/spec") if i < verified else ("项目", "spec.md")
            rows.append(f"| 术语{i} | {kind} | 业务定义 | [原文]({origin}) | [设计](usage.md) |")
        return "\n".join(rows)

    def test_glossary_bounds_require_explicit_source_and_unique_names(self):
        for amount, valid in [(0, False), (1, True), (5, True), (6, False)]:
            good, total, errors = qc.glossary(self.glossary(amount))
            self.assertEqual((amount, 10, valid), (good, total, not errors))
        body = self.glossary(2)
        for bad in (body.replace("术语1", "术语0"), body.replace("https://example.org/spec", "spec.md"),
                    body.replace("[设计](usage.md)", "有说明"), body.replace("定义依据", "备注")):
            self.assertTrue(qc.glossary(bad)[2])

    def test_html_ignores_decoration_but_keeps_observations_and_provenance(self):
        report = """<nav>导航</nav><main><h1 id="top">1 结果</h1><p>本次观察。</p>
<table><tr><th>场景</th><th>证据</th></tr>
<tr><td>查询</td><td><a href="raw.txt">证据</a></td></tr></table></main>"""
        body, parsed = qc.html_body(report)
        self.assertEqual((1, 2, []), qc.metrics(body, "report.html"))
        self.assertEqual(["raw.txt"], parsed.links)
        self.assertIn("top", parsed.ids)
        self.assertFalse(qc.html_body(report.replace("</main>", ""))[1].main)
        self.assertNotIn("结果", qc.html_body("<main></main><h1>1 结果</h1>")[0])

    def test_html_nested_cell_blocks_preserve_one_row_and_link(self):
        source = """<main><h1>1 验证</h1><p>核对记录。</p><table>
<tr><th><p>场景</p></th><th>证据</th></tr>
<tr><td><div>查询<p>重试</p>恢复</div></td>
<td><div><p>首次失败</p><ul><li>第 2 次成功</li><li><code>a|b</code></li></ul>
<pre><code>200</code></pre><p><a href="raw.txt">记录</a></p></div></td></tr>
</table></main>"""
        body, report = qc.html_body(source)
        self.assertIn(r"| 查询 重试 恢复 | 首次失败 第 2 次成功 `a\|b` `200` [记录](raw.txt) |", body)
        self.assertEqual(["raw.txt"], report.links)
        self.assertEqual([], check_document(body, "a.html"))
        self.assertEqual((1, 2, []), qc.metrics(body, "a.html"))

    def test_invisible_html_cannot_supply_or_hide_evidence(self):
        source = ('<main><table><tr><th>证据</th></tr><tr><td data-label="证据"><div>'
                  '<span hidden><br/><a href="old.md">旧证据</a></span>'
                  '<template><div>样例</div></template><script>let count = 1;</script>'
                  '<p><a href="raw.md">实测</a></p></div></td></tr></table></main>')
        body, parsed = qc.html_body(source, iteration=True)
        self.assertEqual("| [实测](raw.md) |", body.splitlines()[-1])
        self.assertEqual(["raw.md"], parsed.links)
        self.assertEqual([], parsed.errors)

    def test_html_table_spans_preserve_width_and_information_count(self):
        source = """<main><h1>1 日程</h1><p>核对时段。</p><table>
<tr><th>地点</th><th>日期</th><th>时段</th></tr>
<tr><td rowspan="2" colspan="2">合并项</td><td>早</td></tr>
<tr><td>晚</td></tr><tr><td>甲</td><td colspan="2">全天</td></tr>
</table></main>"""
        body, _ = qc.html_body(source)
        self.assertEqual([], check_document(body, "a.html"))
        self.assertIn("|  |  | 晚 |", body)
        self.assertEqual(1, body.count("合并项"))
        self.assertEqual((3, 4, []), qc.metrics(body, "a.html"))
        for bad in (source.replace(' rowspan="2"', ''), source.replace(' colspan="2"', ''),
                    source.replace('<td>早</td>', ''), source.replace('<td>甲</td>', '')):
            with self.subTest(bad=bad):
                issues = check_document(qc.html_body(bad)[0], "a.html")
                self.assertTrue(any("表头 3 列" in issue for issue in issues), issues)

    def test_html_rowspans_end_at_row_group_and_table_boundaries(self):
        head = "<tr><th>日期</th><th>时段</th></tr>"
        rows = """<tbody><tr><td rowspan="0">周一</td><td>早</td></tr>
<tr><td>晚</td></tr></tbody>"""
        good = f"<main><table>{head}{rows}{rows}</table><table>{head}{rows}</table></main>"
        self.assertEqual([], check_document(qc.html_body(good)[0], "a.html"))
        for bad in (good.replace('<td rowspan="0">周一</td>', '', 1),
                    "<main><table>" + head + "<tr><td>周二</td></tr></table></main>"):
            self.assertTrue(check_document(qc.html_body(bad)[0], "a.html"))
        self.assertTrue(check_document("| 日期 | 时段 |\n|---|---|\n| 周二 |", "a.md"))

    def test_canvas_file_links_edge_ends_and_heading_anchors(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            note = root / "规则.md"
            note.touch()
            board = root / "文档地图.canvas"
            graph = {"nodes": [{"id": "n", "type": "file", "file": note.name, "subpath": "#1 规则"},
                               {"id": "t", "type": "text", "text": "## 1.1 问题"}],
                     "edges": [{"id": "e", "fromNode": "t", "toNode": "n"}]}
            def verify():
                board.write_text(json.dumps(graph), encoding="utf-8")
                return qc.canvas_errors(root, board, {note: {"1 规则"}})
            self.assertFalse(verify())
            graph["nodes"][0]["subpath"] = "#旧标题"
            self.assertTrue(verify())
            graph["nodes"][0]["file"] = "旧文件.md"
            graph["edges"][0]["toNode"] = "gone"
            self.assertEqual(2, len(verify()))

    def test_vault_links_to_sources_inside_the_same_checkout(self):
        with TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / ".git").touch()  # 工作树中的 .git 可以是文件
            root = repo / "docs"
            root.mkdir()
            (repo / "src").mkdir()
            (repo / "src/OK.java").touch()
            (root / "0-索引.md").write_text(
                "# 1 查源文件\n\n[已有](../src/OK.java) [目录](../src/) [改名](../src/old.java)\n"
                "[网页](https://example.org/old.java) [其他仓库](../../old.java)\n- 核对版本\n",
                encoding="utf-8")
            (root / "report.html").write_text(
                '<main><h1>1 结果</h1><p><a href="../src/gone.xml">映射</a></p></main>', encoding="utf-8")
            issues = [e for e in qc.vault(root) if "仓库内引用" in e]
            self.assertEqual(2, len(issues))
            self.assertTrue(any("old.java" in e for e in issues))
            self.assertTrue(any("gone.xml" in e for e in issues))

    def test_design_must_name_the_goal(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "B-重要设计/B4-离线缓存.md"
            path.parent.mkdir()
            path.write_text("# 1 离线缓存", encoding="utf-8")
            self.assertTrue(any("可观察的目标" in e for e in check_design_pages(root, set())))


if __name__ == "__main__":
    unittest.main()
