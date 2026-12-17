#!/usr/bin/env python3
"""检查单文件 HTML 测试报告模板及按模板生成的成品。"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit


DEFAULT_TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "测试报告模板.html"
SECTIONS = ("conclusion", "results")
HEADING_PREFIX = re.compile(r"^\d+(?:\.\d+)*[.、]?(?:\s+|$)")
CASE_TABLE_ID = "case-results"
CASE_HEADERS = ("用例", "预期", "实际", "结果", "失败原因类型")
MODULE_HEADERS = ("模块", "预期行为", "核对依据")
COVERAGE_TABLE_ID = "out-of-scope"
COVERAGE_HEADERS = ("用例", "未覆盖原因与依据")
REQUIRED_EVIDENCE = frozenset(("用例", "结果", "完整预期", "本轮运行", "输入", "响应", "断言", "定位依据"))
RUN_REQUIRED_KEYS = frozenset(("run_id", "started_at", "time", "environment", "version", "test_mode", "participants", "data_premise", "execution_entry"))
PLACEHOLDER = re.compile(r"{{\s*[^{}\n]+\s*}}")


def normalized(value: str) -> str:
    return " ".join(value.split())


def parse_started_at(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("started_at must be a nonempty timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    except ValueError as exc:
        raise ValueError("started_at must be a valid ISO timestamp") from exc
    if parsed.utcoffset() is None:
        raise ValueError("started_at must include a timezone")
    return parsed


def display_time(value: datetime) -> str:
    """Preserve seconds, fractions and timezone in one derived display value."""
    return value.isoformat(sep=" ")


@dataclass
class Table:
    section: str = ""
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    sequence: list[dict] = field(default_factory=list)


class ReportParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.doctype = False
        self.language = ""
        self.charset = ""
        self.viewport = False
        self.ids: set[str] = set()
        self.duplicate_ids: set[str] = set()
        self.anchors: list[str] = []
        self.section_order: list[str] = []
        self.section_stack: list[str] = []
        self.tables: dict[str, Table] = {}
        self.anonymous_tables = 0
        self.table_stack: list[tuple[str, Table]] = []
        self.in_head = False
        self.in_body = False
        self.row: list[str] | None = None
        self.row_kinds: list[str] = []
        self.evidence_row = False
        self.cell_spans: list[str] = []
        self.cell: list[str] | None = None
        self.style_depth = 0
        self.style_text: list[str] = []
        self.script_text: list[str] = []
        self.scripts: list[str] = []
        self.in_script = False
        self.captures: list[tuple[str, str, str, list[str]]] = []
        self.title = ""
        self.h1: list[str] = []
        self.heading_path: list[int] = []
        self.acceptance = ""
        self.section_headings: dict[str, list[str]] = {}
        self.results_subheadings: list[str] = []
        self.metadata_attributes: dict[str, str | None] = {}
        self.metadata_text = ""
        self.verdict = ""
        self.summary = ""
        self.row_attributes: dict[str, str | None] = {}
        self.row_details = 0
        self.row_details_open = False
        self.row_summaries: list[str] = []
        self.in_details = False
        self.in_modules = False
        self.module_rows: list[list[str]] = []
        self.row_pre_values: list[str] = []
        self.row_headings: list[str] = []
        self.in_row_summary = False
        self.in_row_pre = False
        self.row_pre: list[str] = []
        self.resource_errors: list[str] = []

    def heading_text(self, tag: str, text: str) -> str:
        """Check the rendered sequence while retaining raw labels for evidence matching."""
        level = int(tag[1])
        if level > len(self.heading_path) + 1:
            self.resource_errors.append("标题层级不能跳级")
        self.heading_path = self.heading_path[:level] + [0] * max(0, level - len(self.heading_path))
        self.heading_path[-1] += 1
        number = ".".join(map(str, self.heading_path))
        title = text.removeprefix(number + " ")
        if title == text or not title or HEADING_PREFIX.match(title):
            self.resource_errors.append(f"{tag} 标题须以唯一的 {number} 开始，标题字段请省略章节序号")
        return title

    def handle_decl(self, declaration: str) -> None:
        if declaration.lower().strip() == "doctype html":
            self.doctype = True

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        identifier = values.get("id") or ""
        if identifier:
            if identifier in self.ids:
                self.duplicate_ids.add(identifier)
            self.ids.add(identifier)
        # 分模块表嵌在用例的折叠区内，不参与外层结果行计数。
        if tag == "table" and self.evidence_row:
            if (self.in_modules or self.module_rows or not self.in_details or
                    self.row_details != 1 or values.get("class") != "module-expectations"):
                self.resource_errors.append("分模块预期表须在第一个折叠栏内且只能出现一次")
            self.in_modules = True
        if self.in_modules:
            if tag == "tr":
                self.module_rows.append([])
            elif tag in ("th", "td") and self.module_rows:
                if (tag == "th") != (len(self.module_rows) == 1):
                    self.resource_errors.append("分模块预期须使用表头和数据单元格")
                self.module_rows[-1].append("")
            elif tag not in ("table", "thead", "tbody"):
                self.resource_errors.append("分模块预期仅允许结构化表格")
        elif tag == "html":
            self.language = values.get("lang") or ""
        elif tag == "meta":
            self.charset = values.get("charset") or self.charset
            self.viewport |= values.get("name", "").lower() == "viewport"
        elif tag == "section":
            self.section_stack.append(identifier)
            if identifier:
                self.section_order.append(identifier)
        elif tag == "table":
            if not identifier:
                self.anonymous_tables += 1
            self.table_stack.append((identifier, Table(section=self.section_stack[-1] if self.section_stack else "")))
        elif tag == "thead":
            self.in_head = True
        elif tag == "tbody":
            self.in_body = True
        elif tag == "tr" and self.table_stack:
            self.row = []
            self.row_kinds = []
            self.cell_spans = []
            self.evidence_row = "evidence-row" in (values.get("class") or "").split()
            self.row_attributes = values
            self.row_details = 0
            self.row_details_open = False
            self.row_summaries = []
            self.module_rows = []
            self.row_pre_values = []
            self.row_headings = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []
            self.row_kinds.append(tag)
            self.cell_spans.append(values.get("colspan") or "1")
        elif tag == "style":
            self.style_depth += 1
        elif tag == "script":
            self.in_script = True
            self.script_text = []

        if self.evidence_row and self.row is not None:
            if tag == "details":
                if self.in_details:
                    self.resource_errors.append("分模块预期与查看证据须独立展开")
                self.in_details = True
                self.row_details += 1
                self.row_details_open |= "open" in values
            elif tag == "summary":
                self.row_summaries.append("")
                self.in_row_summary = True
            elif tag == "pre":
                self.in_row_pre = True
                self.row_pre = []

        section = self.section_stack[-1] if self.section_stack else ""
        if (tag in ("h4", "h5", "h6") or (tag == "h1" and section)
                or (tag == "h2" and section not in SECTIONS) or (tag == "h3" and section != "results")):
            self.resource_errors.append("标题只能使用报告主标题、章节标题和用例结果下的三级标题")
        if tag == "p" and values.get("class") == "acceptance" and section == "conclusion":
            self.captures.append((tag, "acceptance", section, []))
        elif tag in ("title", "h1", "h2", "h3") or identifier in (
                "report-metadata", "report-verdict", "report-summary"):
            self.captures.append((tag, identifier, section, []))
        if identifier == "report-metadata":
            self.metadata_attributes = {key: values.get(key) for key in (
                "data-environment", "data-time", "data-run-id")}

        if tag == "a":
            href = values.get("href") or ""
            if href.startswith("#"):
                self.anchors.append(unquote(href[1:]))
            else:
                try:
                    parsed = urlsplit(href)
                    safe_href = (parsed.scheme == "https" and bool(parsed.hostname) and
                                 not parsed.username and not parsed.password and
                                 not any(ord(ch) < 33 or ord(ch) == 127 or ch in '\\<>"\'' for ch in href))
                except ValueError:
                    safe_href = False
                if not safe_href:
                    self.resource_errors.append("外部证据链接须为不含凭据的 HTTPS URL")
                if (values.get("class") != "evidence-link" or values.get("target") != "_blank"
                        or not {"noopener", "noreferrer"}.issubset((values.get("rel") or "").split())
                        or not self.evidence_row):
                    self.resource_errors.append("外部证据链接须位于原位证据并使用安全打开属性")
        # 允许自包含的展示增强；正文必须预先写入 HTML，不依赖脚本加载结果。
        if tag == "script" and (identifier != "report-controls-script" or "src" in values
                                or values.get("type", "text/javascript") != "text/javascript"):
            self.resource_errors.append("脚本只允许内联的 report-controls-script 展示增强，不得加载外部脚本或模块")
        if tag in ("iframe", "object", "embed", "video", "audio", "source"):
            self.resource_errors.append(f"包含 {tag} 元素；报告须独立显示且无需脚本")
        if tag == "link":
            self.resource_errors.append("包含 link 元素；样式须写在 HTML 内")
        if tag == "img":
            if not (values.get("src") or "").startswith("data:") or values.get("srcset"):
                self.resource_errors.append("图片须内嵌为 data URI，且不使用外部 srcset")
        if any(name.lower().startswith("on") for name, _ in attrs):
            self.resource_errors.append(f"{tag} 使用事件处理属性；报告不能依赖脚本")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag: str) -> None:
        if self.captures and self.captures[-1][0] == tag:
            _, identifier, section, captured = self.captures.pop()
            value = normalized("".join(captured))
            if tag in ("h1", "h2", "h3"):
                value = self.heading_text(tag, value)
            if tag == "title":
                self.title = value
            elif tag == "h1":
                self.h1.append(value)
            elif tag == "h2":
                self.section_headings.setdefault(section, []).append(value)
            elif tag == "h3" and self.evidence_row:
                self.row_headings.append(value)
            elif tag == "h3" and section == "results":
                self.results_subheadings.append(value)
            elif identifier == "acceptance":
                self.acceptance = value
            elif identifier == "report-metadata":
                self.metadata_text = value
            elif identifier == "report-verdict":
                self.verdict = value
            elif identifier == "report-summary":
                self.summary = value
        if self.in_modules:
            if tag == "table":
                self.in_modules = False
            return
        if tag == "details":
            self.in_details = False
        if tag in ("th", "td") and self.cell is not None and self.row is not None:
            value = "".join(self.cell)
            # Compare observations and failure reasons verbatim, even inside quoted JSON.
            raw = (tag == "td" and self.table_stack and self.table_stack[-1][0] == CASE_TABLE_ID
                   and not self.evidence_row and len(self.row) in (2, 4))
            self.row.append(value if raw else normalized(value))
            self.cell = None
        elif tag == "tr" and self.row is not None and self.table_stack:
            table = self.table_stack[-1][1]
            if self.in_head and self.row_kinds and all(kind == "th" for kind in self.row_kinds):
                table.headers = self.row
            elif self.evidence_row:
                if self.row_kinds != ["td"] or self.cell_spans != [str(len(CASE_HEADERS))]:
                    self.resource_errors.append("证据行须跨越结果表全部列")
                table.sequence.append({"kind": "evidence", "attrs": self.row_attributes,
                                       "details": self.row_details,
                                       "open": self.row_details_open,
                                       "summaries": self.row_summaries,
                                       "modules": self.module_rows,
                                       "pre_values": self.row_pre_values,
                                       "headings": self.row_headings})
            elif self.in_body or "td" in self.row_kinds:
                table.rows.append(self.row)
                table.sequence.append({"kind": "case", "attrs": self.row_attributes,
                                       "cells": self.row})
            self.row = None
            self.row_kinds = []
            self.evidence_row = False
        elif tag == "thead":
            self.in_head = False
        elif tag == "tbody":
            self.in_body = False
        elif tag == "table" and self.table_stack:
            identifier, table = self.table_stack.pop()
            if identifier:
                self.tables[identifier] = table
        elif tag == "section" and self.section_stack:
            self.section_stack.pop()
        elif tag == "style" and self.style_depth:
            self.style_depth -= 1
        elif tag == "script" and self.in_script:
            self.scripts.append("".join(self.script_text))
            self.in_script = False
        elif tag == "summary":
            self.in_row_summary = False
        elif tag == "pre" and self.in_row_pre:
            self.row_pre_values.append("".join(self.row_pre))
            self.in_row_pre = False

    def handle_data(self, data: str) -> None:
        for _, _, _, captured in self.captures:
            captured.append(data)
        if self.in_modules and self.module_rows and self.module_rows[-1]:
            self.module_rows[-1][-1] += data
        elif self.cell is not None:
            self.cell.append(data)
        if self.style_depth:
            self.style_text.append(data)
        if self.in_script:
            self.script_text.append(data)
        if self.evidence_row and self.in_row_summary:
            self.row_summaries[-1] += data
        if self.evidence_row and self.in_row_pre:
            self.row_pre.append(data)


def detail_metrics(parser: ReportParser) -> tuple[int, int]:
    """Count distinct case/module/coverage rows and prose, across all runs."""
    table = parser.tables.get(CASE_TABLE_ID, Table())
    coverage = parser.tables.get(COVERAGE_TABLE_ID, Table())
    visual = len(table.rows) + len(coverage.rows)
    prose = int(bool(parser.summary)) + int(bool(parser.acceptance))
    runs = set()
    for entry in table.sequence:
        if entry["kind"] == "case":
            runs.add(entry["attrs"].get("data-run") or parser.metadata_attributes.get("data-run-id"))
            continue
        visual += max(0, len(entry["modules"]) - 1)
        # Input, response, assertion and trace form one reproducible example.
        # The other blocks mirror the row or repeat the same run metadata.
        evidence = dict(zip(entry["headings"], entry["pre_values"]))
        if all(evidence.get(key, "").strip() for key in ("输入", "响应", "断言", "定位依据")):
            prose += 1
    return visual, visual + prose + len(runs - {None, ""})


def check_result_record(raw: str, case: dict | None, label: str) -> list[str]:
    if not case or case["kind"] != "case" or len(case["cells"]) != len(CASE_HEADERS):
        return [f"{label}: 结果证据缺少对应的完整用例行"]
    cells = case["cells"]
    run = case["attrs"].get("data-run")
    location = f"{label}: 用例 {run + '/' if run else ''}{cells[0]}"
    try:
        record = json.loads(raw)
    except ValueError:
        return [f"{location} 的结果证据不是有效 JSON"]
    if not isinstance(record, dict):
        return [f"{location} 的结果证据须为 JSON 对象"]
    return [f"{location} 的“{field}”与原位证据不一致"
            for field, value in zip(CASE_HEADERS[2:], cells[2:]) if record.get(field) != value]


def check_html(content: str, label: str, *, template_mode: bool) -> list[str]:
    parser = ReportParser()
    parser.feed(content)
    parser.close()
    errors: list[str] = []
    if not parser.doctype:
        errors.append(f"{label}: 缺少 HTML5 doctype")
    if parser.language.lower() != "zh-cn":
        errors.append(f"{label}: html 须声明 lang=zh-CN")
    if parser.charset.lower() != "utf-8":
        errors.append(f"{label}: 缺少 UTF-8 charset")
    if not parser.viewport:
        errors.append(f"{label}: 缺少 viewport 声明")
    errors.extend(f"{label}: 重复 id {identifier}" for identifier in sorted(parser.duplicate_ids))
    if len(parser.h1) != 1 or not parser.h1[0]:
        errors.append(f"{label}: 须有一个非空主标题")
    if not parser.title or len(parser.h1) == 1 and parser.title != parser.h1[0]:
        errors.append(f"{label}: 页面 title 与主标题须一致且非空")
    for identifier in SECTIONS:
        if identifier not in parser.section_order:
            errors.append(f"{label}: 缺少 section#{identifier}")
    if tuple(parser.section_order) != SECTIONS:
        errors.append(f"{label}: 章节只能依次为结论、用例结果")
    for identifier, heading in (("conclusion", "结论"), ("results", "用例结果")):
        if parser.section_headings.get(identifier) != [heading]:
            errors.append(f"{label}: section#{identifier} 标题须为 {heading}")
    if not parser.metadata_text or any(not value or not value.strip()
                                       for value in parser.metadata_attributes.values()) or len(parser.metadata_attributes) != 3:
        errors.append(f"{label}: 缺少环境、时间或运行编号元信息")
    table = parser.tables.get(CASE_TABLE_ID)
    if table is None:
        errors.append(f"{label}: 缺少 table#{CASE_TABLE_ID}")
    else:
        if tuple(table.headers) != CASE_HEADERS:
            errors.append(f"{label}: table#{CASE_TABLE_ID} 固定表头与测试报告模板不一致")
        if table.section != "results":
            errors.append(f"{label}: table#{CASE_TABLE_ID} 须位于 section#results")
    coverage = parser.tables.get(COVERAGE_TABLE_ID)
    if parser.anonymous_tables:
        errors.append(f"{label}: 报告表格须使用固定 ID")
    if any(identifier not in (CASE_TABLE_ID, COVERAGE_TABLE_ID) for identifier in parser.tables):
        errors.append(f"{label}: 报告仅允许用例结果和范围外未覆盖两张表")
    if coverage is not None:
        if tuple(coverage.headers) != COVERAGE_HEADERS or coverage.section != "results":
            errors.append(f"{label}: table#{COVERAGE_TABLE_ID} 表头或位置与模板不一致")
    if parser.results_subheadings != (["范围外未覆盖"] if coverage is not None else []):
        errors.append(f"{label}: 范围外未覆盖标题与表格须同时存在")
    errors.extend(f"{label}: {error}" for error in sorted(set(parser.resource_errors)))
    css = "\n".join(parser.style_text)
    if re.search(r"@import\b", css, re.I) or any(
        not match.group(1).strip(" \t\r\n\"'").startswith(("data:", "#"))
        for match in re.finditer(r"url\s*\(([^)]*)\)", css, re.I)
    ):
        errors.append(f"{label}: CSS 引用了外部资源；报告样式须自包含")
    approved_parser = ReportParser()
    approved_parser.feed(DEFAULT_TEMPLATE.read_text(encoding="utf-8"))
    approved_parser.close()
    if css != "\n".join(approved_parser.style_text):
        errors.append(f"{label}: 样式必须与已审查的 HTML 模板一致")
    if len(approved_parser.scripts) != 1 or len(parser.scripts) != 1 or parser.scripts[0] != approved_parser.scripts[0]:
        errors.append(f"{label}: 交互脚本必须与已审查的 HTML 模板一致")
    if not template_mode:
        visual, total = detail_metrics(parser)
        if not total or not total <= 5 * visual <= 4 * total:
            errors.append(f"{label}: 图表与列表 {visual}/{total}，须在 20%–80%")
        if PLACEHOLDER.search(content) or re.search(r"@@[a-z_]+", content):
            errors.append(f"{label}: 成品残留 {{变量}} 占位符")
        if parser.verdict not in ("成功", "失败"):
            errors.append(f"{label}: 结论须明确成功或失败")
        count_match = re.fullmatch(r"(?:(\d+) 轮，)?(\d+) 条用例，成功 (\d+)、失败 (\d+)。", parser.summary)
        if not count_match:
            errors.append(f"{label}: 结论缺少规范的用例统计")
        for anchor in parser.anchors:
            if not anchor or anchor not in parser.ids:
                errors.append(f"{label}: 本地锚点 #{anchor} 无目标")
        if table is not None:
            if not table.rows:
                errors.append(f"{label}: table#{CASE_TABLE_ID} 缺少数据行")
            elif any(len(row) != len(CASE_HEADERS) or any(not cell.strip() for cell in row) for row in table.rows):
                errors.append(f"{label}: table#{CASE_TABLE_ID} 存在空单元格或列数不匹配")
        if table is not None and table.rows:
            sequence = table.sequence
            if len(sequence) != 2 * len(table.rows) or any(
                    sequence[index]["kind"] != ("case" if index % 2 == 0 else "evidence")
                    for index in range(len(sequence))):
                errors.append(f"{label}: 每个用例后须紧跟一条原位证据行")
            run_ids: set[str] = set()
            with_runs = 0
            run_metadata: dict[str, dict] = {}
            for position, entry in enumerate(sequence):
                attrs = entry["attrs"]
                if "hidden" in attrs:
                    errors.append(f"{label}: 静态 HTML 须显示全部轮次用例和证据")
                if entry["kind"] == "evidence":
                    modules = entry["modules"]
                    if (len(modules) < 2 or tuple(modules[0]) != MODULE_HEADERS or
                            any(len(row) != len(MODULE_HEADERS) or not all(map(normalized, row))
                                for row in modules[1:]) or
                            len({normalized(row[0]) for row in modules[1:]}) != len(modules) - 1):
                        errors.append(f"{label}: 分模块预期须逐模块填写预期行为与核对依据，模块不能重复")
                    if (entry["details"] != 2 or entry["open"] or
                            entry["summaries"] != ["分模块预期", "查看证据"] or
                            len(entry["pre_values"]) < len(REQUIRED_EVIDENCE) or
                            any(not value.strip() for value in entry["pre_values"])):
                        errors.append(f"{label}: 原位证据须依次包含默认折叠的分模块预期和查看证据，记录非空")
                    headings = entry["headings"]
                    if (len(headings) != len(entry["pre_values"]) or len(headings) != len(set(headings))
                            or not REQUIRED_EVIDENCE.issubset(headings)):
                        errors.append(f"{label}: 原位证据缺少输入、响应、断言、定位依据或运行版本与入口")
                    elif "本轮运行" in headings:
                        preceding = sequence[position - 1] if position else None
                        errors.extend(check_result_record(entry["pre_values"][headings.index("结果")], preceding, label))
                        try:
                            details = json.loads(entry["pre_values"][headings.index("本轮运行")])
                            if not isinstance(details, dict) or not RUN_REQUIRED_KEYS.issubset(details):
                                raise ValueError("missing run metadata")
                            started = parse_started_at(details["started_at"])
                            if details["time"] != display_time(started):
                                raise ValueError("display time differs from started_at")
                            if (any(not isinstance(details[key], str) or not details[key].strip()
                                    for key in RUN_REQUIRED_KEYS - {"participants"}) or
                                    not isinstance(details["participants"], dict) or
                                    not details["participants"]):
                                raise ValueError("empty run metadata")
                            expected_run = (preceding["attrs"].get("data-run") or
                                            parser.metadata_attributes.get("data-run-id")) if preceding else None
                            if details["run_id"] != expected_run:
                                raise ValueError("run evidence differs from case")
                            run_metadata[str(details["run_id"])] = details
                        except (ValueError, KeyError, TypeError):
                            errors.append(f"{label}: 原位证据的运行版本、入口或时间与结构化记录不一致")
                else:
                    cells = entry["cells"]
                    if len(cells) != len(CASE_HEADERS):
                        continue
                    if attrs.get("data-result") != cells[3] or (attrs.get("data-reason") or "") != ("" if cells[4] == "—" else cells[4]):
                        errors.append(f"{label}: 用例结果和筛选属性不一致")
                    if attrs.get("data-run"):
                        with_runs += 1
                        run_ids.add(attrs["data-run"])
                        if not attrs.get("data-run-label"):
                            errors.append(f"{label}: 轮次缺少测试时间和环境标签")
                    if "data-score" in attrs:
                        try:
                            if not math.isfinite(float(attrs["data-score"] or "")):
                                raise ValueError()
                        except ValueError:
                            errors.append(f"{label}: data-score 须为有限数字")
            if with_runs not in (0, len(table.rows)):
                errors.append(f"{label}: 用例轮次属性须统一")
            if run_metadata:
                if with_runs and set(run_metadata) != run_ids:
                    errors.append(f"{label}: 运行证据的轮次编号与用例不一致")
                latest = run_metadata.get(parser.metadata_attributes.get("data-run-id") or "")
                if latest is None or parser.metadata_attributes.get("data-time") != latest["time"]:
                    errors.append(f"{label}: 报告时间与运行证据不一致")
            if count_match:
                declared_runs, declared_total, declared_success, declared_failure = count_match.groups()
                successes = sum(row[3] == "成功" for row in table.rows if len(row) == len(CASE_HEADERS))
                if (int(declared_total), int(declared_success), int(declared_failure)) != (
                        len(table.rows), successes, len(table.rows) - successes):
                    errors.append(f"{label}: 结论统计与用例结果不一致")
                if (declared_runs is None) != (with_runs == 0) or declared_runs and int(declared_runs) != len(run_ids):
                    errors.append(f"{label}: 结论轮次数与用例轮次不一致")
                expected_verdict = "成功" if successes == len(table.rows) else "失败"
                if parser.verdict != expected_verdict:
                    errors.append(f"{label}: 结论判定与用例结果不一致")
            for row in table.rows:
                if len(row) == len(CASE_HEADERS):
                    if row[3] not in ("成功", "失败"):
                        errors.append(f"{label}: 结果只允许成功、失败")
                    if (row[3] == "成功" and row[4] != "—") or (row[3] == "失败" and row[4] in ("", "—")):
                        errors.append(f"{label}: 失败原因类型与结果不一致")
        if coverage is not None:
            if not coverage.rows or any(len(row) != len(COVERAGE_HEADERS) or any(not cell for cell in row)
                                        for row in coverage.rows):
                errors.append(f"{label}: 范围外未覆盖表须逐例填写原因与依据")
            else:
                covered = {(entry["attrs"].get("data-run"), entry["cells"][0])
                           for entry in table.sequence if entry["kind"] == "case" and len(entry["cells"]) == len(CASE_HEADERS)} if table else set()
                coverage_ids: set[tuple[str | None, str]] = set()
                for entry in coverage.sequence:
                    key = (entry["attrs"].get("data-run"), entry["cells"][0])
                    if key in covered or key in coverage_ids:
                        errors.append(f"{label}: 范围外用例不得与已执行用例重叠或重复")
                    coverage_ids.add(key)
                    if "hidden" in entry["attrs"]:
                        errors.append(f"{label}: 静态 HTML 须显示全部范围外用例")
                    if table is not None and table.rows and bool(entry["attrs"].get("data-run")) != bool(table.sequence[0]["attrs"].get("data-run")):
                        errors.append(f"{label}: 范围外用例的轮次属性与结果表不一致")
                    if table is not None and table.rows and entry["attrs"].get("data-run") and entry["attrs"]["data-run"] not in run_ids:
                        errors.append(f"{label}: 范围外用例引用了不存在的轮次")
    return errors


def main() -> int:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE, help="HTML 测试报告模板路径")
    command.add_argument("--document", type=Path, help="按模板生成的 HTML 测试报告")
    args = command.parse_args()
    try:
        paths = [(args.template, True)]
        if args.document:
            paths.append((args.document, False))
        errors = [error for path, template_mode in paths
                  for error in check_html(path.read_text(encoding="utf-8"), str(path), template_mode=template_mode)]
    except (OSError, UnicodeError) as exc:
        print(f"HTML 报告检查无法读取文件：{exc}", file=sys.stderr)
        return 2
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("检查通过：HTML 测试报告模板" + ("及成品" if args.document else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
